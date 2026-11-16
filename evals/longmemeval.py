"""longmemeval —— LongMemEval-S 套件（蓝图 ① 主张轴：零 LLM 金证据子集 hit@5）。

语料（一批审计钉定，evals/datasets/audit_batch1.md §1）：
  - ``longmemeval_s_cleaned.json``（S 档 500 题 haystack，官方 2025-09 清洗版）；
    ``longmemeval_oracle.json``（金证据口径对照，v1/cleaned 逐字节同物）。
  pinned 清单单源 = ``fetch_longmemeval.py::PINNED``（本模块只读不抄，双源必漂移）。

口径（蓝图 §4 ① 协议三钉 + harness_judge 共享判定）：
  - 记忆单元 = **session**（官方 retrieval 口径支持 turn/session 两档，本套件取
    session 档）；每条 entry = 一题 haystack 里的一条会话（题内 session id 有
    跨题复用，entry id 加题序前缀保证全局唯一），scope = question_id——检索
    宇宙严格等于该题官方 haystack。
  - **钉 1 · 分母协议**：hit@5 在金证据子集计 = 非 abstention 的 470 题
    （official 口径：retrieval eval skip 30 个 ``_abs`` 题——它们指涉不存在事件、
    无 ground truth 位置）；abstention 30 题单列 abstention accuracy（零 LLM
    空结果代理，见 harness_judge.abstained）——两个指标永不混算。
  - **钉 2 · 版本锚点**：dataset_version=2024-10-14（schema.json anchors），
    dataset_sha256=S 语料现场复算；对表 holder=ai-memory 0.951（FTS 组件级零
    LLM hit@5），holder 版本与分母口径未公开 → receipts 带 asterisk 星号注记。
  - **钉 3 · 机制归因**：本套件出引擎混合默认路径（mode=实跑自证，FTS core
    词面单通道——异常降级 scan 时回执照实报，不硬钉）；+vec/+graph 档的
    消融阶梯由后继批次按同口径补齐，不在本档虚报。
  - **降档协议**（蓝图 §4 ① / §5 M1）：hit@5 < 0.98 时测量值照发 receipts，
    降档协议文本写入 receipts 的 downgrade_protocol 字段与 caliber_notes——
    北极星表目标回写由人按 §6.10 执行（代码不改蓝图）。

数据缺位 fail-closed：语料缺失/sha 不符 → RuntimeError 带下载指引，绝不拿未
校验语料出数（pinned 纪律）。
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from evals import harness_judge as hj  # noqa: E402

SUITE = "longmemeval-s"
DATASET = "longmemeval-s"
DATASET_VERSION = "2024-10-14"          # schema.json version_anchors 唯一允许值
TARGET_HIT5 = 0.98                      # 蓝图 ① 主张轴目标（未达 → 降档协议）
HOLDER = {"name": "ai-memory", "metric": "hit@5", "score": 0.951,
          "dataset_version": None, "denominator": None}

DATA_DIR = REPO / "data" / "evals" / "longmemeval"
CORPUS = "longmemeval_s_cleaned.json"
ORACLE = "longmemeval_oracle.json"
PINNED_SCRIPT = REPO / "evals" / "datasets" / "fetch_longmemeval.py"


def require_data() -> dict:
    """pinned 校验（size+sha256）→ {"corpus": Path, "oracle": Path}。fail-closed。"""
    pins = hj.pinned_manifest(PINNED_SCRIPT)
    ok, bad = hj.verify_pinned(DATA_DIR, pins)
    if bad:
        raise RuntimeError(
            "LongMemEval-S pinned 语料不可用（不拿未校验语料出数）：\n  - "
            + "\n  - ".join(bad)
            + "\n  先跑：python evals/datasets/fetch_longmemeval.py "
              "(--mirror https://hf-mirror.com)")
    return {"corpus": DATA_DIR / CORPUS, "oracle": DATA_DIR / ORACLE}


def load_questions(limit: int | None = None) -> list[dict]:
    """S 语料 → 500 题（官方字段：question/haystack_sessions/answer_session_ids）。
    limit 仅开发自验用（前 N 题），receipts 如实记档位。"""
    corpus = require_data()["corpus"]
    with corpus.open("r", encoding="utf-8") as fh:
        questions = json.load(fh)
    return questions[:limit] if limit else questions


# ── 种沙盒 ───────────────────────────────────────────────────────────

def _init_root(root: Path) -> None:
    """自证建根（与 tools/eval.py init_root 同款 cli_main 进程内模式）。"""
    from memory_ecology import cli
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))


def seed(root: Path, questions: list[dict]) -> int:
    """每题 haystack 的每条会话 → 一条 detail entry（scope=question_id）。

    正文含会话时间戳头 + 逐轮 role: content——时间戳是记忆系统存储的一部分
    （temporal-reasoning 题的日期词面也来自它）。created 统一 backdate：本套件
    判定走词面检索，不消费时间字段（口径注记随行）。返回条目数。
    """
    from memory_ecology import paths, store
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    detail_dir = Path(root) / "memories" / "detail"
    n = 0
    for qi, q in enumerate(questions):
        seen: dict[str, int] = {}
        for sid, date, session in zip(q["haystack_session_ids"],
                                      q["haystack_dates"],
                                      q["haystack_sessions"]):
            body = "[%s]\n%s" % (date, hj.render_dialogue(session))
            # 题内 sid 重复（实测 13 条，均非金证据）：第 2 次出现加 -rN 后缀，
            # 不让同 id 在索引重建里被后写覆盖掉一条语料。
            seen[sid] = seen.get(sid, 0) + 1
            entry_id = "lme%04d-%s" % (qi, sid)
            if seen[sid] > 1:
                entry_id += "-r%d" % seen[sid]
            fm = hj.entry_fm(entry_id, q["question_id"], body,
                             created=created, source="eval-seed:longmemeval-s")
            paths.write_atomic(detail_dir / (fm["id"] + ".md"),
                               store.dump_frontmatter(fm, body))
            n += 1
    return n


def _load(root: Path) -> list[dict]:
    from memory_ecology import store
    return store.load_detail(Path(root) / "memories" / "detail")


def _idx_items(items: list[dict]) -> list[dict]:
    """load_detail 行形（fm.id 在 frontmatter 里）→ fts_index 条目形（顶层
    id/kind/scope/body，test_fts_index.py corpus() 同款）——rebuild 按 id 去重
    排序，不映射会整库塌成 1 行、检索静默假空。"""
    return [{"id": (it["fm"].get("id") or it["name"]),
             "kind": it.get("type") or "semantic",
             "scope": it.get("scope") or "global",
             "body": it["body"]} for it in items]


# ── 跑分 ─────────────────────────────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """套件主入口（tools/eval.py 外部套件分发契约，M1-G4-2 授权改动）。

    root=全新种子沙盒（既有 .eco 根拒绝，同 tools/eval.py 护栏）；out_dir=
    receipts 落盘目录；limit=开发自验题数（None=全集 500）。返回回执摘要 dict：
    suite / n_items / n_passed / n_failed / scores / receipts_path（+record 全文）。
    """
    root = Path(root)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——拒绝把合成条目混进"
                           "既有记忆（同 tools/eval.py 护栏）" % root)
    commit = hj.commit_probe()                       # fail-fast：commit 必填
    questions = load_questions(limit)
    t0 = time.perf_counter()
    _init_root(root)
    n_entries = seed(root, questions)
    items = _load(root)
    ingest_s = round(time.perf_counter() - t0, 1)

    # FTS core 档：删表重放建索引；检索走引擎混合默认路径（词面单通道）
    from memory_ecology import fts_index, paths
    db = Path(root) / "eco.db"
    # 连接 try/finally 收口（同 ablation.py:471-487）：自证中途抛不泄漏
    # 连接——Windows 下被锁 eco.db 会让 atexit rmtree 静默失败、沙盒残留。
    conn_w = paths.connect(db)
    try:
        n_index = fts_index.rebuild(conn_w, _idx_items(items))
    finally:
        conn_w.close()
    conn = paths.connect_ro(db)

    gold_of = {q["question_id"]: {"lme%04d-%s" % (qi, sid)
                                  for sid in q["answer_session_ids"]}
               for qi, q in enumerate(questions)}
    try:
        cold = _pass(questions, gold_of, items, conn)
        _pass(questions, gold_of, items, conn)       # 预热（不计，同 eval.py）
        warm = _pass(questions, gold_of, items, conn)
    finally:
        conn.close()

    ev_rows = [r for r in warm if not r["abs"]]
    abs_rows = [r for r in warm if r["abs"]]
    hit5 = sum(1 for r in ev_rows if r["hit5"])
    hit1 = sum(1 for r in ev_rows if r["hit1"])
    abst_acc = sum(1 for r in abs_rows if r["abstain"])
    scores = {
        "hit@5": hj.pct(hit5, len(ev_rows)),
        "hit@1": hj.pct(hit1, len(ev_rows)),
        "abstention_accuracy": hj.pct(abst_acc, len(abs_rows)),
    }
    receipts = _receipts(commit, questions, scores, ev_rows, abs_rows,
                         n_entries, n_index, ingest_s, cold, warm, limit)
    out = hj.write_receipt(receipts, Path(out_dir), SUITE)
    _report(scores, len(ev_rows), len(abs_rows), n_entries, out)
    return {"suite": SUITE, "n_items": len(ev_rows), "n_passed": hit5,
            "n_failed": len(ev_rows) - hit5, "scores": scores,
            "receipts_path": str(out), "record": receipts}


def _pass(questions: list[dict], gold_of: dict, items: list[dict],
          conn) -> list[dict]:
    """一遍全题：原题直查 → 引擎混合默认路径（scope=question_id）→ 判定。"""
    from memory_ecology import retrieve
    rows = []
    for q in questions:
        meta: dict = {}
        t0 = time.perf_counter()
        hits = retrieve.search(items, q["question"], limit=hj.HIT_K * 8,
                               scope=q["question_id"], conn=conn, meta=meta)
        ms = (time.perf_counter() - t0) * 1000.0
        ids = [h["id"] for h in hits]
        top1 = hits[0]["score"] if hits else None
        is_abs = q["question_id"].endswith("_abs")
        gold = gold_of[q["question_id"]]
        rows.append({
            "task": q["question_id"], "type": q["question_type"], "abs": is_abs,
            "hit1": (not is_abs) and hj.hit_in_top(ids, gold, 1),
            "hit5": (not is_abs) and hj.hit_in_top(ids, gold, hj.HIT_K),
            "abstain": is_abs and hj.abstained(top1),
            "rank": _gold_rank(ids, gold), "ms": round(ms, 3),
            "backend": meta.get("backend", ""), "degraded": meta.get("degraded"),
        })
    return rows


def _gold_rank(ids: list[str], gold: set[str]) -> int | None:
    for i, ident in enumerate(ids, 1):
        if ident in gold:
            return i
    return None


# ── receipts ─────────────────────────────────────────────────────────

def _receipts(commit: dict, questions: list[dict], scores: dict,
              ev_rows: list[dict], abs_rows: list[dict], n_entries: int,
              n_index: int, ingest_s: float, cold: list[dict],
              warm: list[dict], limit: int | None) -> dict:
    data = require_data()
    by_type = Counter(r["type"] for r in ev_rows)
    hit5_by_type = Counter(r["type"] for r in ev_rows if r["hit5"])
    degraded = sum(1 for r in warm if r.get("degraded"))
    hit5 = scores["hit@5"]
    notes = (
        "零 LLM 合成替身口径（dataset 真实、answering=脚本判定替身）：记忆单元"
        "=session（官方 retrieval 口径 session 档），原题直查，scope=question_id"
        "（检索宇宙=该题官方 haystack）；金证据子集分母=%d（官方口径 skip %d 个 "
        "_abs abstention 题，单列 abstention accuracy=空结果代理（检索零命中"
        "判 abstain，judge=%s）；hit@5=%s（目标 %.2f%s）；"
        "消融阶梯本档=FTS core（+vec/+graph 由后继批次补齐）；对表 holder="
        "ai-memory 0.951（FTS 组件级零 LLM hit@5，holder 数据集版本与分母口径"
        "未公开——对表带星号）；条目库=%d（session 级），ingest=%ss，FTS 索引 "
        "%d 行；limit=%s；降级查询 %d 次"
        % (len(ev_rows), len(abs_rows), hj.JUDGE_VERSION,
           hj._fmt(hit5), TARGET_HIT5,
           "，未达→降档协议" if hit5 is not None and hit5 < TARGET_HIT5
           else "，达标",
           n_entries, ingest_s, n_index, limit, degraded)
    )
    # mode 实跑自证（评审必改，与 tools/eval.py build_receipts 对称）：逐题
    # 收 meta["backend"] 推导，不硬钉 "fts"——FTS 通道异常静默降级 scan 时
    # 回执照实报 scan/mixed，绝不谎报档位。
    rec = hj.base_record(suite=SUITE, dataset=DATASET,
                         dataset_version=DATASET_VERSION,
                         dataset_sha=hj.dataset_sha256(data["corpus"]),
                         mode=hj.mode_from_rows(cold, warm),
                         caliber_notes=notes, commit=commit)
    rec["metrics"] = {
        "hit@5": scores["hit@5"],
        "hit@1": scores["hit@1"],
        "abstention_accuracy": scores["abstention_accuracy"],
        "cold_ms_median": hj.ms_median(cold),
        "warm_ms_median": hj.ms_median(warm),
        "questions": len(questions),
        "gold_evidence_questions": len(ev_rows),
        "abstention_questions": len(abs_rows),
        "memory_units": n_entries,
        "fts_index_rows": n_index,
        "ingest_seconds": ingest_s,
        "hit@5_by_type": {t: hj.pct(hit5_by_type.get(t, 0), n)
                          for t, n in sorted(by_type.items())},
    }
    rec["holder"] = dict(HOLDER)
    rec["asterisk"] = ("holder（ai-memory 0.951）数据集版本与分母口径未公开——"
                       "对表带星号（蓝图 §4 ① 钉 2 / 北极星表 r3）")
    rec["dataset_sha256_oracle"] = hj.dataset_sha256(data["oracle"])
    rec["dataset_unit_note"] = "session（官方 GRANULARITY=session 档）"
    if hit5 is not None and hit5 < TARGET_HIT5:
        rec["downgrade_protocol"] = _downgrade_text(hit5, hit5_by_type, by_type)
    return rec


def _downgrade_text(hit5: float, hit5_by_type: Counter,
                    by_type: Counter) -> str:
    """降档协议文本（蓝图 §4 ① 降档协议 / §5 M1：测量值照发，目标回写为挑战值
    +差距分析）。回写动作=本段文本随 receipts 入账；北极星表目标行由人按 §6.10
    改（代码不自动改设计文档）。"""
    gaps = "；".join("%s %s(%d/%d)" % (t, hj._fmt(hj.pct(hit5_by_type.get(t, 0), n)),
                                      hit5_by_type.get(t, 0), n)
                     for t, n in sorted(by_type.items()))
    return ("降档协议触发：hit@5=%s < 0.98——测量值照发 receipts，主张值 0.98 回写"
            "为挑战值。差距分析：FTS core 档未接向量/图通道（+vec/+graph 消融档由"
            "后继批次补齐，机制归因阶梯未完）；分能力差距：%s。"
            % (hj._fmt(hit5), gaps))


def _report(scores: dict, n_ev: int, n_abs: int, n_entries: int, out: Path) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
        pass
    print("套件 %s：%d 金证据题 + %d abstention 题（条目库 %d）"
          % (SUITE, n_ev, n_abs, n_entries))
    print("  hit@5=%s hit@1=%s abstention_accuracy=%s"
          % (hj._fmt(scores["hit@5"]), hj._fmt(scores["hit@1"]),
             hj._fmt(scores["abstention_accuracy"])))
    print("  receipts → %s" % out)
