"""halumem —— HaluMem 套件（蓝图 ① 挑战轴：HaluMem ≥82）。

语料（一批审计钉定，evals/datasets/audit_batch1.md §3）：官方 HF
``IAAR-Shanghai/HaluMem`` 的 HaluMem-Medium.jsonl（20 用户 / 3,467 QA / 14,948
金记忆点，~160k tokens/user；① 挑战轴主档）。**license CC-BY-NC-ND-4.0**：
原始数据只落 /data/（.gitignore 已盖）、绝不入库，receipts 只发 sha256+指标。
pinned 清单单源 = ``fetch_halumem.py::PINNED``。

三任务的操作级口径（论文 arXiv 2511.03506 的 extraction/updating/QA 三操作，
零 LLM 合成替身档如实标注，对表 leaderboard 口径随行注记）：
  - **Memory QA（真实系统指标）**：每题检索该用户的会话库（scope=user uuid，
    58-82 条/session），金证据 = evidence.memory_content 逐字对应的金记忆点
    **所在 session 集**（跨 session 重复点金集含全部重复 session，见
    gold_sessions；4,651 条 evidence 实测 100% 可精确回位）；hit@5 与 hit@1 在
    有金证据的 2,639 题上计。Memory Boundary 题（828 题，evidence 空、答案
    "Unknown"）单列 abstention accuracy——空结果代理同 S 套件，不与 hit 混算。
  - **Memory Extraction（词面复原上界代理）**：零 LLM 无抽取行为，只测**存储
    完整性**：金记忆点被其源 session 正文词面覆盖（harness_judge.covered，
    tau=0.6）计 captured——这是 verbatim 存储档的 recall 上界（R 向），不是
    抽取质量；Target P/Acc./F1 需 LLM 抽取，如实记 null 不编造。≥82 判据
    挂在完整轴：capture 率对表 leaderboard Memory Extraction F1 列
    （MemOS 79.70% Medium / 82.11% Long，官方 GitHub README）。
  - **Memory Updating**：update 型金记忆点的 original_memories 溯源覆盖
    （旧点也在库中被同一会话链覆盖）——覆盖率如实报；overwrite 语义需 LLM
    判定，不虚报。

数据缺位 fail-closed：语料缺失/sha 不符 → RuntimeError 带下载指引。
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from evals import harness_judge as hj  # noqa: E402

SUITE = "halumem"
DATASET = "halumem"
DATASET_VERSION = "2025-11-06"          # HF lastModified（audit_batch1.md §0 实测；无锚点表项）
TARGET_SCORE = 0.82                     # 蓝图 ① 挑战轴：HaluMem ≥82
HOLDER = {"name": "MemOS", "metric": "memory_extraction_f1", "score": 0.7970,
          "dataset_version": "HaluMem-Medium", "denominator": "14,948 memory points"}
# holder 版本/分母口径公开（leaderboard 表自带），故本套件 receipts 不触发
# schema asterisk_rule——holder 注记仍随行。

DATA_DIR = REPO / "data" / "evals" / "halumem"
CORPUS = "HaluMem-Medium.jsonl"
PINNED_SCRIPT = REPO / "evals" / "datasets" / "fetch_halumem.py"


def require_data() -> Path:
    """pinned 校验 → 语料 Path。fail-closed（NC/ND 红线：只发 sha+指标）。"""
    pins = hj.pinned_manifest(PINNED_SCRIPT)
    ok, bad = hj.verify_pinned(DATA_DIR, pins)
    if bad:
        raise RuntimeError(
            "HaluMem pinned 语料不可用（不拿未校验语料出数）：\n  - "
            + "\n  - ".join(bad)
            + "\n  先跑：python evals/datasets/fetch_halumem.py "
              "(--mirror https://hf-mirror.com)")
    return DATA_DIR / CORPUS


def load_users(limit: int | None = None) -> list[dict]:
    """Medium 档 → 20 用户记录（uuid/persona_info/sessions）。limit=用户数
    （开发自验用），receipts 如实记档位。"""
    corpus = require_data()
    users = [json.loads(line) for line in
             corpus.open("r", encoding="utf-8") if line.strip()]
    return users[:limit] if limit else users


# ── 种沙盒 ───────────────────────────────────────────────────────────

def seed(root: Path, users: list[dict]) -> int:
    """每用户每 session → 一条 detail entry（scope=user uuid）。

    正文含 session 起止时间头 + 逐轮 role: content（timestamp 是记忆存储的一
    部分）。created 统一 backdate：判定走词面检索，不消费时间字段（口径注记
    随行）。返回条目数。
    """
    from memory_ecology import paths, store
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    detail_dir = Path(root) / "memories" / "detail"
    n = 0
    for ui, u in enumerate(users):
        for si, s in enumerate(u["sessions"]):
            body = "[%s ~ %s]\n%s" % (s.get("start_time", ""), s.get("end_time", ""),
                                      hj.render_dialogue(s.get("dialogue")))
            fm = hj.entry_fm("hmu%d-%03d" % (ui, si), u["uuid"], body,
                             created=created, source="eval-seed:halumem")
            paths.write_atomic(detail_dir / (fm["id"] + ".md"),
                               store.dump_frontmatter(fm, body))
            n += 1
    return n


# ── 金证据回位 ───────────────────────────────────────────────────────

def gold_sessions(u: dict) -> tuple[dict, dict]:
    """用户 → (题→金 session 序号集, 记忆点文本→session 序号集)。

    evidence.memory_content 与金记忆点逐字对应（4,651/4,651 实测精确回位）；
    跨 session 重复记忆点（Medium 档实测 14,948 点仅 14,876 唯一）金集取
    **全部**含该记忆点的 session（first-wins 会把重复点静默错位到首个
    session，惩罚上限 ~0.3%）；Boundary 题 evidence 空 → 金集为空集
    （abstention 单列，不进 hit 分母）。
    """
    mp_home: dict[str, set[int]] = {}
    for si, s in enumerate(u["sessions"]):
        for mp in s.get("memory_points") or []:
            mp_home.setdefault(mp["memory_content"], set()).add(si)
    gold_of: dict[int, set[int]] = {}
    for si, s in enumerate(u["sessions"]):
        for qi, q in enumerate(s.get("questions") or []):
            gold = set()
            for ev in (q.get("evidence") or []):
                gold |= mp_home.get(ev["memory_content"], set())
            gold_of[(si, qi)] = gold
    return gold_of, mp_home


# ── 跑分 ─────────────────────────────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """套件主入口（tools/eval.py 外部套件分发契约，M1-G4-2 授权改动）。"""
    root = Path(root)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——拒绝把合成条目混进"
                           "既有记忆（同 tools/eval.py 护栏）" % root)
    commit = hj.commit_probe()
    users = load_users(limit)
    t0 = time.perf_counter()
    _init_root(root)
    n_entries = seed(root, users)
    from memory_ecology import store
    items = store.load_detail(Path(root) / "memories" / "detail")
    ingest_s = round(time.perf_counter() - t0, 1)

    from memory_ecology import fts_index, paths
    db = Path(root) / "eco.db"
    # 连接 try/finally 收口（同 ablation.py:471-487）：自证中途抛不泄漏连接——
    # Windows 下被锁 eco.db 会让 atexit rmtree 静默失败、临时沙盒残留。
    conn_w = paths.connect(db)
    try:
        n_index = fts_index.rebuild(conn_w, _idx_items(items))
    finally:
        conn_w.close()
    conn = paths.connect_ro(db)

    from memory_ecology import retrieve
    ids_of = _ids_of(users)
    gold_of_all = {u["uuid"]: gold_sessions(u)[0] for u in users}
    cold, warm = [], []
    try:
        for tier in range(3):            # cold → 预热 → warm（同 eval.py 纪律）
            rows = []
            for ui, u in enumerate(users):
                scope = u["uuid"]
                gold_of = gold_of_all[scope]
                for (si, qi), gold in sorted(gold_of.items()):
                    q = u["sessions"][si]["questions"][qi]
                    meta: dict = {}
                    t1 = time.perf_counter()
                    hits = retrieve.search(items, q["question"], limit=hj.HIT_K * 8,
                                           scope=scope, conn=conn, meta=meta)
                    ms = (time.perf_counter() - t1) * 1000.0
                    ids = [h["id"] for h in hits]
                    gold_ids = {ids_of[(ui, g)] for g in gold}
                    is_abs = not (q.get("evidence") or [])
                    rows.append({
                        "task": "%s:%s:%s" % (u["uuid"][:8], si, qi),
                        "type": q.get("question_type", ""), "abs": is_abs,
                        "hit1": (not is_abs) and hj.hit_in_top(ids, gold_ids, 1),
                        "hit5": (not is_abs) and hj.hit_in_top(ids, gold_ids, hj.HIT_K),
                        "abstain": is_abs and hj.abstained(hits[0]["score"] if hits else None),
                        "ms": round(ms, 3),
                        # 降级账逐题收口（评审必改，同 longmemeval._pass）：协议级
                        # 断裂点（降级/通道失败）须可归因，不静默计入命中分母。
                        "backend": meta.get("backend"),
                        "degraded": meta.get("degraded"),
                    })
            if tier == 0:
                cold = rows
            elif tier == 2:
                warm = rows
    finally:
        conn.close()

    stats = {"hit5": sum(1 for r in warm if not r["abs"] and r["hit5"]),
             "hit1": sum(1 for r in warm if not r["abs"] and r["hit1"]),
             "n_ev": sum(1 for r in warm if not r["abs"]),
             "abs": sum(1 for r in warm if r["abs"]),
             "abs_ok": sum(1 for r in warm if r["abs"] and r["abstain"])}
    cap, upd = _extraction_update(users)

    scores = {
        "hit@5": hj.pct(stats["hit5"], stats["n_ev"]),
        "hit@1": hj.pct(stats["hit1"], stats["n_ev"]),
        "abstention_accuracy": hj.pct(stats["abs_ok"], stats["abs"]),
        "memory_capture_rate": hj.pct(cap["captured"], cap["total"]),
    }
    receipts = _receipts(commit, users, scores, stats, cap, upd, n_entries,
                         n_index, ingest_s, cold, warm, limit)
    out = hj.write_receipt(receipts, Path(out_dir), SUITE)
    _report(scores, stats, n_entries, out)
    return {"suite": SUITE, "n_items": stats["n_ev"], "n_passed": stats["hit5"],
            "n_failed": stats["n_ev"] - stats["hit5"], "scores": scores,
            "receipts_path": str(out), "record": receipts}


def _init_root(root: Path) -> None:
    """自证建根（与 tools/eval.py init_root 同款 cli_main 进程内模式）。"""
    import contextlib
    import io
    from memory_ecology import cli
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        code = cli.main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))


def _ids_of(users: list[dict]) -> dict:
    """(用户序, session 序) → entry id（与 seed 同一命名函数，单一事实源）。"""
    return {(ui, si): "hmu%d-%03d" % (ui, si)
            for ui, u in enumerate(users)
            for si, s in enumerate(u["sessions"])}


def _extraction_update(users: list[dict]) -> tuple[Counter, Counter]:
    """extraction/update 两轴的词面覆盖统计（verbatim 存储档的复原上界）。

    capture：金记忆点被其源 session 正文覆盖（covered tau）计 captured——
    这是 dataset×存储档的完整率上界，不是抽取质量（口径注记随行）。
    update：update 型金点的 original_memories 溯源覆盖（旧点也在库中被同一
    会话链覆盖），只报覆盖率、不报 overwrite 语义（需 LLM 判定）。
    """
    cap: Counter = Counter()
    upd: Counter = Counter()
    for u in users:
        for s in u["sessions"]:
            body = hj.render_dialogue(s.get("dialogue"))
            for mp in s.get("memory_points") or []:
                cap["total"] += 1
                if hj.covered(mp["memory_content"], body):
                    cap["captured"] += 1
                if str(mp.get("is_update", "")).lower() == "true":
                    for old in mp.get("original_memories") or []:
                        upd["pairs"] += 1
                        if hj.covered(str(old), body):
                            upd["covered"] += 1
    return cap, upd


def _idx_items(items: list[dict]) -> list[dict]:
    """load_detail 行形 → fts_index 条目形（顶层 id/kind/scope/body；同
    longmemeval._idx_items 的坑：不映射整库塌成 1 行、检索假空）。"""
    return [{"id": (it["fm"].get("id") or it["name"]),
             "kind": it.get("type") or "semantic",
             "scope": it.get("scope") or "global",
             "body": it["body"]} for it in items]


# ── receipts ─────────────────────────────────────────────────────────

def _receipts(commit: dict, users: list[dict], scores: dict, stats: dict,
              cap: Counter, upd: Counter, n_entries: int, n_index: int,
              ingest_s: float, cold: list[dict], warm: list[dict],
              limit: int | None) -> dict:
    corpus = require_data()
    by_type = Counter(r["type"] for r in warm if not r["abs"])
    hit5_by_type = Counter(r["type"] for r in warm
                           if not r["abs"] and r["hit5"])
    cap_rate = scores["memory_capture_rate"]
    degraded = hj.degraded_count(warm)
    notes = (
        "零 LLM 合成替身口径（dataset 真实、answering=脚本判定替身；Medium 主档"
        "，Long 档未入本批）：Memory QA=检索该用户会话库（scope=user uuid），"
        "金证据=evidence.memory_content 逐字回位金记忆点所在 session 集（重复点"
        "金集含全部重复 session，4,651/4,651 实测），hit@5 在 %d 题有金证据分母"
        "上计；Memory Boundary %d 题（evidence "
        "空）单列 abstention accuracy=空结果代理（同 S 套件，judge=%s）——两指标"
        "永不混算；Memory Extraction=零 LLM 无抽取行为，只出 verbatim 存储档的"
        "词面复原上界（covered tau=%.1f）=%s，Target P/Acc./F1 需 LLM 抽取如实"
        "记 null；≥82 判据挂 capture 率对表 leaderboard Memory Extraction F1 列"
        "（MemOS 79.70%% Medium / 82.11%% Long，arXiv 2511.03506）；Memory "
        "Updating=update 型金点 original_memories 溯源覆盖 %s（overwrite 语义"
        "需 LLM 判定不虚报）；条目库=%d（session 级），ingest=%ss，FTS 索引 %d "
        "行；limit=%s（用户数）；降级查询 %d 次；license CC-BY-NC-ND-4.0：数据"
        "不入库，receipts 只发 sha256+指标"
        % (stats["n_ev"], stats["abs"], hj.JUDGE_VERSION, hj.CAPTURE_TAU,
           hj._fmt(cap_rate), hj._fmt(hj.pct(upd["covered"], upd["pairs"])),
           n_entries, ingest_s, n_index, limit, degraded)
    )
    # mode 实跑自证（评审必改，与 tools/eval.py build_receipts 对称）：逐题收
    # meta["backend"] 推导，不硬钉 "fts"——FTS 通道异常静默降级 scan 时回执
    # 照实报 scan/mixed，绝不谎报档位。
    rec = hj.base_record(suite=SUITE, dataset=DATASET,
                         dataset_version=DATASET_VERSION,
                         dataset_sha=hj.dataset_sha256(corpus),
                         mode=hj.mode_from_rows(cold, warm),
                         caliber_notes=notes, commit=commit)
    rec["metrics"] = {
        "hit@5": scores["hit@5"],
        "hit@1": scores["hit@1"],
        "abstention_accuracy": scores["abstention_accuracy"],
        "memory_capture_rate": cap_rate,
        "target_memory_extraction_f1": TARGET_SCORE,
        "memory_extraction_f1": None,        # 需 LLM 抽取——如实 null 不编造
        "update_trace_coverage": hj.pct(upd["covered"], upd["pairs"]),
        "cold_ms_median": hj.ms_median(cold),
        "warm_ms_median": hj.ms_median(warm),
        "questions": len(warm),
        "gold_evidence_questions": stats["n_ev"],
        "abstention_questions": stats["abs"],
        "memory_points": cap["total"],
        "memory_units": n_entries,
        "fts_index_rows": n_index,
        "ingest_seconds": ingest_s,
        "hit@5_by_type": {t: hj.pct(hit5_by_type.get(t, 0), n)
                          for t, n in sorted(by_type.items())},
    }
    rec["holder"] = dict(HOLDER)
    rec["dataset_unit_note"] = "session（20 用户 × 58-82 sessions，Medium 档）"
    if cap_rate is not None and cap_rate < TARGET_SCORE:
        rec["challenge_note"] = (
            "挑战轴 ≥82 未达（capture 率 %s < %.2f；判据挂词面复原上界代理，"
            "leaderboard F1 口径需 LLM 抽取接入后重测）"
            % (hj._fmt(cap_rate), TARGET_SCORE))
    return rec


def _report(scores: dict, stats: dict, n_entries: int, out: Path) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
        pass
    print("套件 %s：%d 金证据题 + %d Boundary 题（条目库 %d）"
          % (SUITE, stats["n_ev"], stats["abs"], n_entries))
    print("  hit@5=%s hit@1=%s abstention_accuracy=%s memory_capture_rate=%s"
          % (hj._fmt(scores["hit@5"]), hj._fmt(scores["hit@1"]),
             hj._fmt(scores["abstention_accuracy"]),
             hj._fmt(scores["memory_capture_rate"])))
    print("  receipts → %s" % out)
