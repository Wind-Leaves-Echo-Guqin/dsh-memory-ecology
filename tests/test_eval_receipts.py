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
              条目字段齐全、幂等不重复、未登记数据集拒绝静默回写
  T-Schema    单源防漂移：schema.json 与 receipts.py 常量互证（queue/action/refs）
"""
from __future__ import annotations

import json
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
        self.assertEqual(schema["version_anchors"]["longmemeval-v2"], ["2025-03-04"])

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
