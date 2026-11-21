#!/usr/bin/env python3
"""receipts 契约断言集（M0-G1-2）—— 蓝图 ㊴/㉓ 的可执行判据。

用法：
    python tests/test_eval_receipts.py          # 全部
    python tests/test_eval_receipts.py -v
    python tests/test_eval_receipts.py -k Writeback

分组（对应蓝图 docs/超越SOTA蓝图-v3.5.0-设计.md）：
  T-Contract  必填字段：12 字段缺一即报，报错收齐不截断
  T-Anchor    版本锚点：LongMemEval v1/v2 日期命中 schema 锚点表，错版必红
  T-Asterisk  星号注记：holder 缺版本/分母口径 → 必须带非空 asterisk
  T-Writeback 审计判不可得 → 回写队列生成（㉓「本行回写撤轴」触发器 / ㊴ 判据）：
              条目字段齐全、幂等不重复、未登记数据集拒绝静默回写；关键串
              （type/action/north_star_row/trigger_refs/reason）漂移必红、
              缺 dataset/action 身份键的行必炸（异 schema 混入=账不平）
  T-Schema    单源防漂移：schema.json 与 receipts.py 常量互证（queue/action/refs）；
              版本锚点与批次审计表互证（锚点值必须在对应数据集的审计行/节有
              独立实测留痕，完整 token 命中）
  T-FetchGate fetch_batch2 --check 的回写断言红路径（登记表 north_star_row
              必同串：漂移/漏登记/缺行名键 → exit 1；队列留痕行 trigger_refs
              漂移 → exit 1）+ 门红约定形态组：队列非 dict 行 / UNAVAILABLE 与
              扩展字段缺带 / 契约加载失败 / 下载网络错 → 约定 ❌ + exit 1 不许
              裸异常；审计表钉定清单↔PINNED 逐行断言红绿路径（执行抄本↔判定源
              两边逐字一致的机器断言）；一批两脚本同款断言的红路径另见
              TestBatch1AuditPinGate；入库样张本机路径守门见 TestCommittedSamples
"""
from __future__ import annotations

import contextlib
import http.client
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))

from evals import receipts  # noqa: E402


def _full_record(**over) -> dict:
    """一份全字段合法的 receipts 样张（对齐 schema.json 必填清单）。"""
    record = {
        "schema_version": 1,
        "suite": "retrieval",
        "dataset": "longmemeval-s",
        "dataset_version": "2024-10-14",
        "dataset_sha256": "a" * 64,
        "commit": "0da869e",
        "hardware": "dev-machine",
        "mode": "fts",
        "answering_model": "zero-llm",
        "created_utc": "2026-11-12T00:00:00Z",
        "metrics": {"hit@5": 0.98},
        "caliber_notes": "金证据子集分母；abstention 单列",
    }
    record.update(over)
    return record


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-receipts-t-"))
        self.queue = self.tmp / "writeback_queue.jsonl"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestContract(Base):
    """T-Contract 必填字段。"""

    def test_full_record_passes(self):
        self.assertEqual(receipts.validate_receipts(_full_record()), [])

    def test_each_required_field_missing_is_reported(self):
        required = receipts.load_schema()["receipts"]["required"]
        self.assertEqual(len(required), 12)
        for field in required:
            record = _full_record()
            del record[field]
            errors = receipts.validate_receipts(record)
            self.assertTrue(any(field in e for e in errors),
                            f"缺 {field} 未被报：{errors}")

    def test_empty_string_and_empty_metrics_rejected(self):
        for bad in (_full_record(commit=""), _full_record(metrics={})):
            errors = receipts.validate_receipts(bad)
            self.assertTrue(errors)

    def test_all_errors_collected_not_first_only(self):
        record = _full_record()
        del record["commit"]
        del record["hardware"]
        errors = receipts.validate_receipts(record)
        self.assertEqual(len(errors), 2)   # 收齐再报，不遇错即停（缺字段不重复计格式错）

    def test_sha256_format_enforced_from_schema(self):
        # 格式模式单源自 schema.json["receipts"]["formats"]：64 位十六进制。
        for bad in ("0" * 63, "g" * 64, "a" * 64 + "\n"):
            errors = receipts.validate_receipts(_full_record(dataset_sha256=bad))
            self.assertTrue(any("dataset_sha256" in e for e in errors), errors)

    def test_commit_accepts_short_and_full_hash_rejects_other(self):
        self.assertEqual(receipts.validate_receipts(_full_record(commit="0da869e")), [])
        self.assertEqual(
            receipts.validate_receipts(_full_record(commit="0" * 40)), [])
        for bad in ("main", "0da86", "0" * 41):
            errors = receipts.validate_receipts(_full_record(commit=bad))
            self.assertTrue(any("commit" in e for e in errors), errors)

    def test_formats_spec_is_single_sourced_from_schema(self):
        # 防漂移：格式清单只许在 schema.json 定义（漏定义=少一道校验）。
        formats = receipts.load_schema()["receipts"]["formats"]
        self.assertEqual(set(formats), {"dataset_sha256", "commit"})


class TestAnchor(Base):
    """T-Anchor 版本锚点（钉 2）。"""

    def test_anchor_hit_passes(self):
        self.assertEqual(receipts.validate_receipts(_full_record()), [])

    def test_anchor_miss_fails(self):
        errors = receipts.validate_receipts(_full_record(dataset_version="2025-99-99"))
        self.assertTrue(any("未命中锚点" in e for e in errors), errors)

    def test_unanchored_dataset_free_form_version(self):
        record = _full_record(dataset="someset", dataset_version="r2.1")
        self.assertEqual(receipts.validate_receipts(record), [])

    def test_schema_version_mismatch_reported(self):
        errors = receipts.validate_receipts(_full_record(schema_version=99))
        self.assertTrue(any("schema_version" in e for e in errors), errors)


class TestAsterisk(Base):
    """T-Asterisk 星号注记（对表带星号）。"""

    def test_holder_with_version_and_denominator_needs_no_asterisk(self):
        record = _full_record(holder={
            "name": "hindsight", "score": 0.946,
            "dataset_version": "2024-10-14", "denominator": "全集"})
        self.assertEqual(receipts.validate_receipts(record), [])

    def test_holder_without_version_requires_asterisk(self):
        record = _full_record(holder={"name": "ai-memory", "score": 0.951})
        errors = receipts.validate_receipts(record)
        self.assertTrue(any("asterisk" in e for e in errors), errors)
        record["asterisk"] = "holder 数据集版本与分母口径未公开——对表带星号"
        self.assertEqual(receipts.validate_receipts(record), [])

    def test_empty_asterisk_does_not_count(self):
        record = _full_record(holder={"name": "ai-memory", "score": 0.951},
                              asterisk="")
        self.assertTrue(any("asterisk" in e for e in
                            receipts.validate_receipts(record)))


class TestWriteback(Base):
    """T-Writeback 审计判不可得 → 回写队列（㉓/㊴）。"""

    def test_unavailable_dataset_generates_queue_entry(self):
        entry = receipts.writeback_unavailable(
            "beam", "BEAM 官方 fixtures 不可得（license+下载源失效）",
            queue_path=self.queue, now="2026-11-12T00:00:00Z")
        self.assertEqual(entry["action"], "撤轴")
        self.assertIn("㉓", entry["trigger_refs"])
        self.assertIn("㊴", entry["trigger_refs"])
        self.assertIn("规模上限", entry["north_star_row"])   # ㉓：本行回写撤轴
        lines = self.queue.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0]), entry)

    def test_queue_entry_fields_complete_per_schema(self):
        entry = receipts.writeback_unavailable(
            "longmemeval-v2", "下载源失效", queue_path=self.queue, now="2026-11-12T00:00:00Z")
        required = receipts.load_schema()["writeback"]["required"]
        for field in required:
            self.assertIn(field, entry, f"回写条目缺 {field}")
        self.assertEqual(entry["audit_batch"], 2)          # §5 M0：V2 走二批审计
        self.assertIn("LongMemEval-V2", entry["north_star_row"])

    def test_idempotent_no_duplicate_rows(self):
        receipts.writeback_unavailable("beam", "不可得", queue_path=self.queue)
        again = receipts.writeback_unavailable("beam", "不可得", queue_path=self.queue)
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)
        self.assertEqual(again["dataset"], "beam")         # 返回既有条目而非新建

    def test_dedup_hits_committed_ledger_rows_with_extra_fields(self):
        # 入库的历史留痕行（M0-G2 二批审计首条）可带审计扩展字段
        # （placeholder/evidence）——查重键是 schema 的 dataset+action，扩展字段
        # 不碍幂等：重放触发器不得再落第二份留痕（异 schema 双轨曾实测同事件
        # 落两份，归一后必须仍幂等）。
        ledger = {
            "type": "north_star_writeback", "action": "撤轴", "dataset": "locomo-v2",
            "audit_batch": 2, "north_star_row": "北极星表·① 次要参照行（LoCoMo-v2）",
            "trigger_refs": ["㉓", "㊴"], "reason": "官方再校准版不存在",
            "created_utc": "2026-11-12", "placeholder": "locomo-style-synth",
            "evidence": "https://github.com/snap-research/locomo",
        }
        self.queue.write_text(
            json.dumps(ledger, ensure_ascii=False) + "\n", encoding="utf-8")
        entry = receipts.writeback_unavailable(
            "locomo-v2", "官方再校准版不存在", queue_path=self.queue)
        self.assertEqual(entry, ledger)                    # 幂等返回既有条目
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)

    def test_dedup_hit_with_drifted_north_star_row_raises(self):
        # 查重命中但关键串漂移 → 显式报账不平（评审必改）：登记表行名改了而
        # 队列还是旧行时，幂等不许静默返回陈旧条目（无痕丢掉新口径）。
        self.queue.write_text(json.dumps({
            "type": "north_star_writeback", "action": "撤轴", "dataset": "locomo-v2",
            "audit_batch": 2, "north_star_row": "北极星表·旧行名（已漂移）",
            "trigger_refs": ["㉓", "㊴"], "reason": "官方再校准版不存在",
            "created_utc": "2026-11-12",
        }, ensure_ascii=False) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            receipts.writeback_unavailable(
                "locomo-v2", "官方再校准版不存在", queue_path=self.queue)
        self.assertIn("north_star_row", str(cm.exception))
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)  # 不追加第二行

    def test_dedup_hit_with_drifted_reason_raises(self):
        # 同上，漂移字段换成 reason（行名一致、理由陈旧同样算账不平）。
        self.queue.write_text(json.dumps({
            "type": "north_star_writeback", "action": "撤轴", "dataset": "beam",
            "audit_batch": 2,
            "north_star_row": receipts.DATASETS["beam"]["north_star_row"],
            "trigger_refs": ["㉓", "㊴"], "reason": "旧理由（已漂移）",
            "created_utc": "2026-11-12",
        }, ensure_ascii=False) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            receipts.writeback_unavailable("beam", "新理由", queue_path=self.queue)
        self.assertIn("reason", str(cm.exception))
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)

    def test_dedup_hit_with_drifted_trigger_refs_raises(self):
        # 评审必改：trigger_refs 此前不在比对清单——既有行带陈旧引用时幂等静默
        # 返回陈旧留痕（行名/理由一致也一样）。引用清单漂移同样报账不平。
        self.queue.write_text(json.dumps({
            "type": "north_star_writeback", "action": "撤轴", "dataset": "beam",
            "audit_batch": 2,
            "north_star_row": receipts.DATASETS["beam"]["north_star_row"],
            "trigger_refs": ["陈旧引用"], "reason": "不可得",
            "created_utc": "2026-11-12",
        }, ensure_ascii=False) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            receipts.writeback_unavailable("beam", "不可得", queue_path=self.queue)
        self.assertIn("trigger_refs", str(cm.exception))
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)  # 不追加第二行

    def test_dedup_row_missing_identity_keys_raises(self):
        # 评审必改：注释承诺「键对不上=账不平不该靠漏判遮」此前没兑现——缺
        # dataset/action 身份键的行混进队列（外来写入者/手改）时查重静默落空、
        # 无痕追加第二行。升格为断言：触发回写即炸，宁停不凑。
        self.queue.write_text('{"foo": "bar"}\n', encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            receipts.writeback_unavailable("beam", "不可得", queue_path=self.queue)
        self.assertIn("dataset/action", str(cm.exception))
        self.assertEqual(len(receipts.read_writeback_queue(self.queue)), 1)  # 不追加

    def test_unregistered_dataset_without_row_refused(self):
        with self.assertRaises(ValueError):
            receipts.writeback_unavailable("mystery-set", "不可得", queue_path=self.queue)
        self.assertFalse(self.queue.exists())              # 拒绝静默回写

    def test_unregistered_dataset_with_explicit_row_allowed(self):
        entry = receipts.writeback_unavailable(
            "mystery-set", "不可得", row="自定义北极星行", queue_path=self.queue)
        self.assertEqual(entry["north_star_row"], "自定义北极星行")

    def test_registered_dataset_row_override(self):
        entry = receipts.writeback_unavailable(
            "halumem", "不可得", row="覆盖行", queue_path=self.queue)
        self.assertEqual(entry["north_star_row"], "覆盖行")
        self.assertEqual(entry["audit_batch"], 1)

    def test_read_missing_queue_returns_empty(self):
        self.assertEqual(receipts.read_writeback_queue(self.tmp / "nope.jsonl"), [])

    def test_bad_line_raises_with_path_and_lineno(self):
        self.queue.write_text('{"ok": 1}\nnot-json\n', encoding="utf-8")
        with self.assertRaises(ValueError) as cm:
            receipts.read_writeback_queue(self.queue)
        self.assertIn(str(self.queue), str(cm.exception))
        self.assertIn(":2", str(cm.exception))     # 坏行定位到行号

    def test_unreadable_queue_not_swallowed_as_missing(self):
        d = self.tmp / "as-dir"
        d.mkdir()                                   # 目录当队列文件 → 读必炸
        with self.assertRaises(OSError):
            receipts.read_writeback_queue(d)        # 不可读 ≠ 不存在，不许吞

    def test_concurrent_appends_no_interleaved_lines(self):
        import threading
        errs: list[Exception] = []

        def fire(i: int) -> None:
            try:
                receipts.writeback_unavailable(
                    "set-%d" % i, "不可得", row="行%d" % i, queue_path=self.queue)
            except Exception as exc:  # noqa: BLE001 - 收集后统一断言
                errs.append(exc)

        threads = [threading.Thread(target=fire, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errs, [])
        lines = self.queue.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 8)             # 进程内锁：行不穿插不截断不丢
        for line in lines:
            json.loads(line)                        # 每行都可独立解析


class TestSchema(Base):
    """T-Schema 单源防漂移：schema.json 与 receipts.py 互证。"""

    def test_schema_loads_and_version_anchors_present(self):
        schema = receipts.load_schema()
        self.assertEqual(schema["version_anchors"]["longmemeval-s"], ["2024-10-14"])
        # 评审必改（audit_batch1.md §2「与蓝图钉 2 的差异」）：旧值 2025-03-04 与
        # 审计实测（官方发布 2026-05-12，arXiv 2605.12493）矛盾——按实测修正，
        # 月级口径 2026-05（同表 §0）两档精度都收，旧值不再放行。
        self.assertEqual(schema["version_anchors"]["longmemeval-v2"],
                         ["2026-05-12", "2026-05"])

    # schema dataset id → audit_batch1.md §0 一览表行名（也是该数据集专属节的
    # 标题词）。评审必改（验收口径收紧）：旧断言对整份审计表 assertIn 子串匹配，
    # 两个漏洞——① 锚点值落在**其他数据集**的行/注释里也算过（无「对应数据集
    # 行的实测留痕」约束力）；② 月级锚点被更精确日期蕴含（"2026-05" ⊂
    # "2026-05-12"，无独立约束力）。修后：留痕范围收窄到该数据集自己的
    # §0 行 + 专属节，且锚点值必须以完整 token 命中（前后不贴数字/短横数字，
    # 月级锚点不许靠日级日期蕴含放行）。二批数据集暂无版本锚点；新增锚点
    # 随对应审计表扩本映射。
    AUDIT1_DATASET_NAMES = {
        "longmemeval-s": "LongMemEval-S",
        "longmemeval-v2": "LongMemEval-V2",
    }

    def test_version_anchors_are_traced_in_audit_tables(self):
        # 锚点↔审计表互证（评审必改的同类静默漂移）：每个锚点值必须在**该数据
        # 集**的审计留痕（§0 一览表行 + 专属节）里有独立实测留痕——单方改 schema
        # 或审计表一侧、或把锚点挪进别人的行，本测试必红。当前两数据集的版本
        # 实测都载于一批审计表（v2 判定提前一批落账，audit_batch1.md §2）。
        schema = receipts.load_schema()
        audit1 = (REPO / "evals" / "datasets" / "audit_batch1.md").read_text(
            encoding="utf-8")
        lines = audit1.splitlines()
        for dataset, dates in schema["version_anchors"].items():
            if not isinstance(dates, list):        # anchor_note 等注记键跳过
                continue
            name = self.AUDIT1_DATASET_NAMES.get(dataset)
            self.assertIsNotNone(
                name, "schema 锚点数据集 %r 未登记 AUDIT1_DATASET_NAMES 映射"
                      "（新增锚点须同步扩映射）" % dataset)
            # §0 一览表行：第一个含行名的表行（一行表即一览表条目，钉定清单
            # 等后续表行都在专属节内，不影响「先命中即一览行」）
            table_row = next((ln for ln in lines
                              if ln.startswith("|") and name in ln), None)
            self.assertIsNotNone(
                table_row, "%s 在 audit_batch1.md §0 一览表无行（审计表单方漂移）"
                % name)
            # 专属节：标题含行名的节（标题行起、下一 "## " 标题前）
            start = next(i for i, ln in enumerate(lines)
                         if ln.startswith("## ") and name in ln)
            end = next((i for i in range(start + 1, len(lines))
                        if lines[i].startswith("## ")), len(lines))
            scope = table_row + "\n" + "\n".join(lines[start:end])
            for date in dates:
                # 完整 token 命中：前不贴数字、后不贴数字或「-数字」——
                # "2026-05-12" 不算 "2026-05" 的留痕（月级锚点须独立留痕）
                pat = re.compile(r"(?<!\d)%s(?!\d|-\d)" % re.escape(date))
                self.assertRegex(
                    scope, pat,
                    "%s 锚点 %s 在 audit_batch1.md 的本数据集留痕（一览行+%d 节）"
                    "无独立实测记录（锚点与审计表单方漂移）" % (dataset, date, start))

    def test_writeback_spec_matches_constants(self):
        schema = receipts.load_schema()["writeback"]
        self.assertEqual(schema["action"], "撤轴")
        self.assertEqual(schema["trigger_refs"], ["㉓", "㊴"])
        self.assertEqual(schema["queue_file"],
                         "receipts/writeback_queue.jsonl")
        self.assertEqual(receipts.DEFAULT_QUEUE_PATH.name, "writeback_queue.jsonl")

    def test_datasets_registry_covers_two_audit_batches(self):
        batches = {info["batch"] for info in receipts.DATASETS.values()}
        self.assertEqual(batches, {1, 2})                  # 一批承重 + 二批次要


class TestCommittedSamples(unittest.TestCase):
    """入库样张守门（评审必改）：eval.py 落盘回执无条件带本机临时根真实路径
    （tools/eval.py build_receipts 的 sandbox_root），入库样张（.gitignore 逃出
    receipts-* 通配的 sample-*.json）靠 commit 前手工把 sandbox_root 替换为占位
    串——纯人工步骤此前零强制，忘剥离即带用户名路径入库且无测试拦截。断言：
    sandbox_root 必须是 <…> 占位串形态（同 sample-smoke-synth-tier-all.json 的
    「已剥离」约定），全文不含盘符/UNC 本机路径。矩阵基数样张（schema=
    eco-matrix-receipt/1，test_isolation_matrix/test_leak_matrix 的钉定账）是
    确定性契约面，由固定 axes 字典算出、从不落本机路径，本无 sandbox_root
    字段——反向钉死「不许带」（真跑回执冒充矩阵账即红）；盘符/UNC 全文
    扫描对两类样张一律生效。"""

    LOCAL_PATH_RE = re.compile(r"[A-Za-z]:[\\/]|\\\\")   # 盘符路径 / UNC 路径
    URL_SCHEME_RE = re.compile(r"\w+://")   # URL scheme（https:// 的 "s:/" 撞盘符模式）

    def test_samples_have_no_local_paths(self):
        samples = sorted((REPO / "evals" / "receipts").glob("sample-*.json"))
        for path in samples:
            text = path.read_text(encoding="utf-8")
            record = json.loads(text)          # 样张本身必须是合法 receipts JSON
            if record.get("schema") == "eco-matrix-receipt/1":
                self.assertNotIn("sandbox_root", record, path.name)
            else:
                self.assertIn("sandbox_root", record, path.name)
                self.assertTrue(
                    str(record["sandbox_root"]).startswith("<"),
                    "%s：sandbox_root 未剥离为 <…> 占位串（.gitignore 剥离约定）：%r"
                    % (path.name, record["sandbox_root"]))
            # 先剥 URL scheme 前缀再搜（评审必改：原正则对任何带 http(s):// 的
            # 样张都会被 "s:/" 错杀——剥的是 scheme，file:// 内嵌的盘符路径仍拦）。
            m = self.LOCAL_PATH_RE.search(self.URL_SCHEME_RE.sub("", text))
            self.assertIsNone(
                m, "%s：入库样张含本机路径 %r（commit 前未剥离）"
                % (path.name, m.group(0) if m else ""))

    def test_local_path_regex_scope(self):
        # 守门正则口径自证：URL 不误判（fail-closed 不许变错杀），本机路径必拦。
        def hit(t: str) -> str | None:
            m = self.LOCAL_PATH_RE.search(self.URL_SCHEME_RE.sub("", t))
            return m.group(0) if m else None

        self.assertIsNone(
            hit("来源 https://huggingface.co/datasets/x 的 LFS oid；见 "
                "http://example.com/a?page=2&q=C"))
        self.assertEqual(hit("file:///C:/Users/qy160/x.json"), "C:/")
        self.assertEqual(hit(r"C:\Users\qy160\AppData\Local\Temp"), "C:\\")
        self.assertIsNotNone(hit(r"\\server\share\eco"))   # UNC 必拦


def _load_fetch_batch2():
    """spec 直载 evals/datasets/fetch_batch2.py（无包形态脚本，同
    test_bench_guardrail 直载 bench.py 的做法）；其内部 receipts 登记表是
    独立实例——测试内变异不外溢到顶部包导入的 evals.receipts。"""
    spec = importlib.util.spec_from_file_location(
        "eco_fetch_batch2", REPO / "evals" / "datasets" / "fetch_batch2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestFetchBatch2Gate(Base):
    """T-FetchGate fetch_batch2 --check 的 DATASETS↔UNAVAILABLE 前置断言红路径。

    绿路径已由 --check 实跑覆盖（run_tests eval-batch2 组，exit 0「四处一致」）；
    此处把红路径也锁进回归：只改登记表一处（评审预言的静默漂移场景）必红，
    静默漂移无处遁形。
    """

    @classmethod
    def setUpClass(cls):
        cls.fb2 = _load_fetch_batch2()

    def _check(self) -> tuple[int, str]:
        """离线跑 check()（sha256 + 回写断言全流程），回 (退出码, stderr 全文)。"""
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = self.fb2.check(self.fb2.DEFAULT_DEST)
        return rc, err.getvalue()

    def test_registry_row_drift_turns_check_red(self):
        reg = self.fb2.receipts.DATASETS["locomo-v2"]
        orig = reg["north_star_row"]
        reg["north_star_row"] = "北极星表·单方漂移行"
        try:
            rc, err = self._check()
        finally:
            reg["north_star_row"] = orig
        self.assertEqual(rc, 1)
        self.assertIn("north_star_row", err)
        self.assertIn("两处口径不一致", err)
        self.assertIn("单方漂移行", err)     # 登记表漂移串回显
        self.assertIn("LoCoMo-v2", err)      # UNAVAILABLE 原串回显

    def test_registry_missing_entry_turns_check_red(self):
        # 红路径②：登记表漏登记 → 判不可得项指不到登记表行，同样必红
        # （拒绝静默回写在登记表侧的镜像）。断言先于文件缺失报错执行，
        # 数据未下载的新克隆同样锁得住本红路径。
        entry = self.fb2.receipts.DATASETS.pop("locomo-v2")
        try:
            rc, err = self._check()
        finally:
            self.fb2.receipts.DATASETS["locomo-v2"] = entry
        self.assertEqual(rc, 1)
        self.assertIn("未登记进 evals/receipts.DATASETS", err)

    def test_registry_entry_missing_row_key_turns_check_red(self):
        # 红路径③：登记表条目在而 north_star_row 键缺失/被改名 → 干净 ❌ exit 1，
        # 不许裸 KeyError（门红必须以约定文案呈现；评审实测此前是 traceback 且
        # 无测试覆盖该形状）。
        reg = self.fb2.receipts.DATASETS["locomo-v2"]
        orig = reg.pop("north_star_row")
        try:
            rc, err = self._check()
        finally:
            reg["north_star_row"] = orig
        self.assertEqual(rc, 1)
        self.assertIn("缺 north_star_row", err)

    def test_queue_row_drifted_trigger_refs_turns_check_red(self):
        # 红路径④：队列留痕行的 trigger_refs 与脚本口径不一致 → exit 1（评审
        # 必改：该字段此前两道闸都无比对——幂等吞陈旧引用、--check 放行）。
        # 队列换到临时文件（patch 模块常量，finally 还原），行按 UNAVAILABLE
        # 逐字装配、只漂移 trigger_refs，证明红的正是该字段。
        meta = self.fb2.UNAVAILABLE["locomo-v2"]
        row = {"type": meta["type"], "action": meta["action"], "dataset": "locomo-v2",
               "audit_batch": self.fb2.BATCH, "north_star_row": meta["north_star_row"],
               "trigger_refs": ["陈旧引用"], "reason": meta["reason"],
               "created_utc": "2026-11-12"}
        self.queue.write_text(json.dumps(row, ensure_ascii=False) + "\n",
                              encoding="utf-8")
        orig = self.fb2.WRITEBACK_QUEUE
        self.fb2.WRITEBACK_QUEUE = self.queue
        try:
            rc, err = self._check()
        finally:
            self.fb2.WRITEBACK_QUEUE = orig
        self.assertEqual(rc, 1)
        self.assertIn("trigger_refs", err)
        self.assertIn("与本脚本口径不一致", err)

    # ── 评审必改（S_eff=88）补口：门红一律约定 ❌ 呈现，不许裸异常 ──────────

    def test_queue_row_non_dict_json_turns_check_red(self):
        # 合法 JSON 但非 dict 的队列行（security 探针 [1,2]）此前在 row.get 处
        # 裸 AttributeError——isinstance 守卫后走约定 ❌ + exit 1，与
        # evals/receipts.py 非 dict 行（isinstance+ValueError）先例同款。
        self.queue.write_text("[1, 2]\n", encoding="utf-8")
        orig = self.fb2.WRITEBACK_QUEUE
        self.fb2.WRITEBACK_QUEUE = self.queue
        try:
            rc, err = self._check()
        finally:
            self.fb2.WRITEBACK_QUEUE = orig
        self.assertEqual(rc, 1)
        self.assertIn("非对象", err)
        self.assertIn("第 1 行", err)
        self.assertNotIn("Traceback", err)

    def test_unavailable_entry_missing_required_field_turns_check_red(self):
        # UNAVAILABLE 条目缺五必带字段之一（type/action/north_star_row/
        # trigger_refs/reason）此前在比对处裸 KeyError——自查前置后走约定 ❌。
        meta = self.fb2.UNAVAILABLE["locomo-v2"]
        orig = meta.pop("reason")
        try:
            rc, err = self._check()
        finally:
            meta["reason"] = orig
        self.assertEqual(rc, 1)
        self.assertIn("缺必带字段", err)
        self.assertIn("reason", err)
        self.assertNotIn("Traceback", err)

    def test_row_extended_field_missing_from_meta_turns_check_red(self):
        # 留痕行带扩展字段（placeholder/evidence）而脚本侧 UNAVAILABLE 未带：
        # 此前裸 KeyError，约定 ❌ 呈现。
        meta = self.fb2.UNAVAILABLE["locomo-v2"]
        orig = meta.pop("placeholder")
        row = dict(meta)
        row.update({"dataset": "locomo-v2", "audit_batch": self.fb2.BATCH,
                    "created_utc": "2026-11-12", "placeholder": "漂移占位"})
        self.queue.write_text(json.dumps(row, ensure_ascii=False) + "\n",
                              encoding="utf-8")
        q_orig = self.fb2.WRITEBACK_QUEUE
        self.fb2.WRITEBACK_QUEUE = self.queue
        try:
            rc, err = self._check()
        finally:
            self.fb2.WRITEBACK_QUEUE = q_orig
            meta["placeholder"] = orig
        self.assertEqual(rc, 1)
        self.assertIn("扩展字段", err)
        self.assertIn("placeholder", err)
        self.assertNotIn("Traceback", err)

    def test_contract_load_failure_is_conventional_gate_red(self):
        # evals/receipts.py 缺失/损坏时模块级 receipts = _load_receipts() 在
        # import 期裸炸（--help/--check 全 traceback）。硬失败方向保留（契约
        # 损坏不 fail-open），但门红走约定形态：❌「契约加载失败」+ exit 1。
        orig = self.fb2.REPO
        self.fb2.REPO = self.tmp          # 临时目录下无 evals/receipts.py
        err, out = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                with self.assertRaises(SystemExit) as cm:
                    self.fb2._load_receipts()
        finally:
            self.fb2.REPO = orig
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("契约加载失败", err.getvalue())
        self.assertIn("receipts.py", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())

    def test_fetch_network_failure_is_conventional_gate_red(self):
        # urlopen 超时/DNS 失败（OSError 族）此前裸 traceback + 隐式 exit 1，
        # 不在模块 docstring 退出码契约内——约定化：❌ + exit 1，.part 不泄漏。
        def boom(url, timeout=0):
            raise TimeoutError("simulated: urlopen 超时")

        orig = self.fb2.urllib.request.urlopen
        self.fb2.urllib.request.urlopen = boom
        dest = self.tmp / "batch2-fetch"
        try:
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                rc = self.fb2.fetch(dest, "https://mirror.invalid")
        finally:
            self.fb2.urllib.request.urlopen = orig
        self.assertEqual(rc, 1)
        self.assertIn("下载失败", err.getvalue())
        self.assertIn("locomo10.json", err.getvalue())     # 第一个 pin 即红
        self.assertNotIn("Traceback", err.getvalue())
        self.assertEqual(list(dest.glob("*.part-*")), [])  # 半截文件不泄漏

    def test_fetch_mid_body_drop_is_conventional_gate_red(self):
        # 传输中途断流（http.client.IncompleteRead，非 OSError 子类）同样约定化。
        class _BrokenResp:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self, _n):
                raise http.client.IncompleteRead(b"partial", 100)

        orig = self.fb2.urllib.request.urlopen

        def open_broken(url, timeout=0):
            return _BrokenResp()

        self.fb2.urllib.request.urlopen = open_broken
        dest = self.tmp / "batch2-fetch-drop"
        try:
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                rc = self.fb2.fetch(dest, "https://mirror.invalid")
        finally:
            self.fb2.urllib.request.urlopen = orig
        self.assertEqual(rc, 1)
        self.assertIn("下载失败", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertEqual(list(dest.glob("*.part-*")), [])

    # ── 审计表钉定清单 ↔ PINNED 逐行机器断言（评审必改：此前「执行抄本逐字
    #    一致」只有注释约定，单方改一侧 --check 依旧绿）──────────────────────

    def test_audit_pin_table_reparse_matches_pinned(self):
        # 绿路径：真实审计表（audit_batch2.md）钉定清单 7 行重解析后与 PINNED
        # 逐行一致。
        self.assertEqual(self.fb2._assert_audit_pins(), 0)

    def test_audit_pin_drift_turns_check_red(self):
        # 红路径①：执行抄本单方漂移（只改 PINNED 一侧）→ 审计表断言必红。
        pin = self.fb2.PINNED["locomo10.json"]
        orig_sha, orig_size = pin["sha256"], pin["size"]
        pin["sha256"], pin["size"] = "0" * 64, orig_size + 1
        try:
            rc, err = self._check()
        finally:
            pin["sha256"], pin["size"] = orig_sha, orig_size
        self.assertEqual(rc, 1)
        self.assertIn("审计表断言失败", err)
        self.assertIn("locomo10.json", err)
        self.assertIn("以审计表为单源改齐", err)

    def test_audit_table_extra_row_turns_check_red(self):
        # 红路径②：判定源单方新增钉定行而抄本未抄 → 双向断言必红（本脚本是
        # audit_batch2.md 唯一的 pinned 执行抄本）。
        audit = self.fb2.AUDIT_MD.read_text(encoding="utf-8")
        tmp_md = self.tmp / "audit_batch2.md"
        tmp_md.write_text(
            audit + "\n| 文件 | size (B) | sha256 | 用途 |\n|---|---|---|---|\n"
            "| `ghost.json` | 1 | `%s` | 幽灵钉定行 |\n" % ("a" * 64),
            encoding="utf-8")
        orig = self.fb2.AUDIT_MD
        self.fb2.AUDIT_MD = tmp_md
        try:
            rc, err = self._check()
        finally:
            self.fb2.AUDIT_MD = orig
        self.assertEqual(rc, 1)
        self.assertIn("未抄", err)
        self.assertIn("ghost.json", err)


def _load_fetch_batch1(script: str):
    """spec 直载一批 pinned 脚本（fetch_longmemeval / fetch_halumem，无包形态，
    同 _load_fetch_batch2 的做法）。"""
    spec = importlib.util.spec_from_file_location(
        "eco_" + script[:-3], REPO / "evals" / "datasets" / script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestBatch1AuditPinGate(unittest.TestCase):
    """一批两脚本 _assert_audit_pins 的红路径（评审必改：与二批 T-FetchGate 的
    drift 口径同款补齐——此前只有 --check 绿路径，单改审计表 size/sha、删行或
    单改脚本 PINNED 一侧都无回归锁定）。一批断言是单向的（两脚本共分
    audit_batch1.md 一张钉定清单，各断言自己那一半，脚本 docstring 写明），
    故红路径=同名行缺失 / size/sha 两侧不一致；二批独有的「幽灵行」反向路径
    不适用。"""

    SCRIPTS = ("fetch_longmemeval.py", "fetch_halumem.py")

    def _pins_rc(self, mod) -> tuple[int, str]:
        err, out = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = mod._assert_audit_pins()
        return rc, err.getvalue()

    def test_green_reparse_matches_pinned(self):
        for script in self.SCRIPTS:
            with self.subTest(mod=script):
                self.assertEqual(self._pins_rc(_load_fetch_batch1(script))[0], 0)

    def test_audit_side_sha_drift_and_missing_row_red(self):
        for script in self.SCRIPTS:
            with self.subTest(mod=script):
                mod = _load_fetch_batch1(script)
                orig = mod.AUDIT_MD
                pin_name = next(iter(mod.PINNED))
                sha = mod.PINNED[pin_name]["sha256"]
                with tempfile.TemporaryDirectory(prefix="eco-b1-audit-") as td:
                    tmp_md = Path(td) / "audit_batch1.md"
                    try:
                        text = orig.read_text(encoding="utf-8")
                        self.assertIn(sha, text)
                        # 红路径①：审计表单方漂移（sha 改一位）→ mismatch 红
                        tmp_md.write_text(text.replace(sha, "b" * 64),
                                          encoding="utf-8")
                        mod.AUDIT_MD = tmp_md
                        rc, err = self._pins_rc(mod)
                        self.assertEqual(rc, 1)
                        self.assertIn("审计表断言失败", err)
                        self.assertIn(pin_name, err)
                        self.assertIn("以审计表为单源改齐", err)
                        # 红路径②：钉定清单同名行被删/被改名 → 「无同名行」红
                        # （只删表格行，正文提及不动）
                        dropped = "\n".join(
                            l for l in text.splitlines()
                            if not (l.lstrip().startswith("|") and pin_name in l))
                        self.assertNotEqual(dropped, text)
                        tmp_md.write_text(dropped + "\n", encoding="utf-8")
                        rc, err = self._pins_rc(mod)
                        self.assertEqual(rc, 1)
                        self.assertIn("无同名行", err)
                    finally:
                        mod.AUDIT_MD = orig

    def test_pinned_side_drift_red(self):
        for script in self.SCRIPTS:
            with self.subTest(mod=script):
                mod = _load_fetch_batch1(script)
                pin_name = next(iter(mod.PINNED))
                pin = mod.PINNED[pin_name]
                orig_sha = pin["sha256"]
                pin["sha256"] = "c" * 64
                try:
                    rc, err = self._pins_rc(mod)
                finally:
                    pin["sha256"] = orig_sha
                self.assertEqual(rc, 1)
                self.assertIn("审计表断言失败", err)
                self.assertIn(pin_name, err)
                self.assertIn("以审计表为单源改齐", err)
                self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
