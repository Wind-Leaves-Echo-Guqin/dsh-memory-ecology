#!/usr/bin/env python3
"""beam_longsession —— 10M-token 会话评测入口（蓝图 ㉓ 规模上限 · M1-G4-3）。

上限表 ㉓ 的「10M-token 会话摄取」证明口径（docs/超越SOTA蓝图-v3.5.0-设计.md
§4㉓ / §6 硬约束表行 1078）：BEAM 官方 fixtures 可得则用官方，否则自造标注
「BEAM-style 合成」**永不与真分对表**（蓝图行 1003）；M0 审计判不可得 → 本行
北极星表回写撤轴（触发器在 --writeback，见下）。规模曲线与斜率断言由
tools/bench.py 的 scale_curve/fts_query 系 target 承担，本文件不重复第二份口径。

语料两路（M0 审计 evals/datasets/audit_batch2.md §4 的落地）：
  1. **官方 BEAM 10M**：audit 判**可得**（GitHub in-repo `chats/10M/` +
     HF `Mohammadta/BEAM-10M`，HEAD 200 实测；CC BY-SA 4.0）——但 10M 档
     ≈531 MiB 超二批预算帽未取，取数随 ㉓ bench 批另立（audit §5/§6）。
     在架位置约定 `<repo>/data/evals/beam/chats/10M/`（--fixtures 可指他处）；
     到货后本入口走官方语料，同协议才对表。
  2. **BEAM-style 合成**（官方 fixtures 缺席时的常态路径，本批默认）：话题域取
     官方 topics.json 在架锚点（data/evals/batch2/beam_10M_topics.json，
     sha256 钉在 audit §4），输出 JSON 带 `corpus="beam-style-synth"` 与
     `comparable_to_real_scores=false` 双旗标——红线：合成替身永不与真分对表。

「北极星回写触发器」：蓝图 §6.10——改蓝图永远人工+留痕，代码不自动改文档。
本入口把触发路径接通到唯一口径 evals/receipts.writeback_unavailable("beam")，
但**只在 --writeback 显式传入时触发**；且今日审计口径是「可得，不撤轴」
（audit_batch2 §4），此时触发与审计账面相抵（fetch_batch2.py --check 必红）
——触发器只在审计翻判（如上游下架/license 变更）后由人使用。

集成出数（依赖 M1-G2 各项模块 API，块内组装）：
  WritePipeline 缓冲摄取（账本先行+md 批 flush，store.py）→ 暂存排空+md 行数
  对账（零丢失常态自证；崩溃注入归 tests/test_write_pipeline.py）→
  fts_index.rebuild 全量词面索引 → retrieve.search 混合检索出针题 hit@5 与
  零命中拒答（BEAM-style 探测题口径：检索命中，非 LLM 答题）。

token 口径注记：合成语料按「中文 1 字 ≈ 1 token」近似锚定（BEAM 官方 token
计数随其 fixtures 到货批校准）；本入口报 `tokens_chars`，不虚报 token 数。

红线（同 bench.py / eval.py，机制保证不靠自觉）：进程启动即摘宿主根指针；
DSH_HOME 指进临时沙盒；atexit 双保险清理。

用法：
    python evals/beam_longsession.py                    # 合成 10M-token 会话并摄取出数
    python evals/beam_longsession.py --tokens 2000000   # 缩档（自验/CI 用）
    python evals/beam_longsession.py --fixtures <dir>   # 官方 chats 目录（在架时走官方路）
    python evals/beam_longsession.py --vec              # 附带向量档回填+KNN（伪嵌入，量纲=管线）
    python evals/beam_longsession.py --writeback        # 审计翻判后显式触发回写留痕（幂等）
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import io
import json
import os
import random
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

from memory_ecology import fts_index, paths, retrieve, store  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND")

SEED = 20261114               # 固定随机种子（可重复）
TOKENS_DEFAULT = 10_000_000   # 10M-token 档（BEAM 10M 会话锚）
ITEM_CHARS = 500              # 每条目正文字符（BODY_MAX=800 上限档内）
N_PROBES = 50                 # 针题数（探测题：每针 = 唯一标签 + 命中断言）
PROBE_K = 5                   # hit@5 口径
VEC_K = 10                    # --vec 的 KNN 取数
VEC_DIM = 64                  # --vec 的伪嵌入维度
VEC_QUERY_ROUNDS = 15         # --vec 的 KNN 计时查询数

TOPICS_ANCHOR = REPO / "data" / "evals" / "batch2" / "beam_10M_topics.json"
DEFAULT_FIXTURES_DIR = REPO / "data" / "evals" / "beam" / "chats" / "10M"

RUN_BASE: Path | None = None

_POOL = ("记忆", "目录", "会话", "检索", "配置", "插件", "沙盒", "候选", "条目",
         "整合", "配额", "蒸馏", "复核", "账本", "指纹", "归档", "命中", "预算",
         "圈层", "路由", "物化", "降级", "印证", "观察", "交叉", "稳定", "事实",
         "正文", "摘要", "注入")


def _setup_run_base() -> None:
    """临时沙盒 + 摘宿主根指针（红线 1/2，bench._setup_run_base 同款）。"""
    global RUN_BASE
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-beam-run-"))
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(lambda: shutil.rmtree(RUN_BASE, ignore_errors=True))


# ── 语料 ─────────────────────────────────────────────────────────────

def _needle(k: int) -> str:
    """针题标签：2 字中文、整体落 retrieve.terms 的词法区间且不与 _POOL 词相撞
    （bench._SCALE_TAG_BASE 注同款教训——越界字符会让查询分词产出空、静默零
    命中；取 U+9FA0..U+9FFF 尾段已赋值区，96×96=9216 个 ≥ 针题数）。"""
    return chr(0x9FA0 + k // 96) + chr(0x9FA0 + k % 96)


def _load_topic_titles() -> list[str]:
    """官方 topics.json 在架锚点的话题标题（合成语料的话题域；缺席 → 空表，
    语料退化为 _POOL 背景——锚点缺席如实反映在输出 JSON）。"""
    try:
        topics = json.loads(TOPICS_ANCHOR.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(t.get("title") or "") for t in topics if isinstance(t, dict)]


def _synth_items(tokens: int) -> tuple[list[dict], list[tuple[str, str]]]:
    """BEAM-style 合成会话：`tokens` 字符 → 每条 500 字符的候选条目；每
    n/N_PROBES 条埋一个唯一针题标签。返回 (条目列表, 探测题 [(查询, 期望id)])。"""
    titles = _load_topic_titles()
    n = max(1, tokens // ITEM_CHARS)
    probe_every = max(1, n // N_PROBES)
    items: list[dict] = []
    probes: list[tuple[str, str]] = []
    for i in range(n):
        rng = random.Random(SEED + i)
        is_probe = (i % probe_every == 0) and len(probes) < N_PROBES
        parts: list[str] = []
        if is_probe:
            nd = _needle(len(probes))
            parts.append("%s、%s：本条含针题锚点。" % (nd, rng.choice(_POOL)))
        while sum(len(p) for p in parts) < ITEM_CHARS:
            topic = titles[i % len(titles)] if titles else rng.choice(_POOL)
            parts.append("%s：%s、%s。" % (topic[:20], rng.choice(_POOL),
                                           "、".join(rng.choice(_POOL)
                                                     for _ in range(12))))
        body = "".join(parts)[:ITEM_CHARS]
        ident = "d-%06d" % i
        # fm.id 与 load_detail 行形对齐：hybrid 融合的 by_id 映射键取
        # fm.get("id") or name（retrieve.py:289）——两键皆缺会把全部条目塌到
        # 同一映射键，FTS 候选被宇宙过滤静默清零（首轮实测 hit@5=0.0 的根因）。
        items.append({"id": ident, "body": body, "kind": "semantic",
                      "scope": "global",
                      "fm": {"id": ident, "fate": "retained"}})
        if is_probe:
            probes.append((_needle(len(probes)), ident))
    return items, probes


def _fixture_items(fixdir: Path, tokens: int) -> tuple[list[dict], list[tuple[str, str]]]:
    """官方 BEAM fixtures 摄取：chats/10M/*.json 的字符串值递归抽取、按
    ITEM_CHARS 分片成候选条目（≤tokens 字符帽）。探测题取前 N_PROBES 条的
    最长词面 token 作查询（不改官方语料原文——针题注入只属合成路；最长
    token 可能多条目命中，hit@5 按期望 id ∈ top-k 判，不要求 top-1）。"""
    files = sorted(Path(fixdir).glob("*.json"))
    if not files:
        raise FileNotFoundError("官方 fixtures 目录无 chats json：%s" % fixdir)
    budget = [tokens]

    def walk(node) -> None:
        if budget[0] <= 0:
            return
        if isinstance(node, str):
            texts.append(node[:budget[0]])
            budget[0] -= len(node)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    texts: list[str] = []
    for f in files:
        walk(json.loads(paths.read_text(f, strict=True)))
        if budget[0] <= 0:
            break
    items: list[dict] = []
    probes: list[tuple[str, str]] = []
    raw = "".join(texts)
    n = min(len(raw) // ITEM_CHARS, max(1, tokens // ITEM_CHARS))
    for i in range(n):
        ident = "d-%06d" % i
        body = raw[i * ITEM_CHARS:(i + 1) * ITEM_CHARS]
        items.append({"id": ident, "body": body, "kind": "semantic",
                      "scope": "global",
                      "fm": {"id": ident, "fate": "retained"}})   # 同 _synth_items 注
        if i < N_PROBES:
            ts = retrieve.terms(body)
            if ts:
                probes.append((max(ts, key=len), ident))
    return items, probes


# ── 摄取与出数 ───────────────────────────────────────────────────────

def _ingest(root: Path, items: list[dict]) -> dict:
    """WritePipeline 缓冲摄取（账本先行+md 批 flush）→ 零丢失常态自证：
    暂存表排空 ∧ pending md 行数 == 条目数。返回摄取段计时。"""
    from memory_ecology import ledger
    pipe = store.WritePipeline(root)
    t0 = time.perf_counter()
    # try/finally 收口（评审必改 minor：摄取被拒 raise 曾跳过 flush/close——
    # close 幂等（store.py:844-856，with 语句出口同款），Windows 下被锁库会让
    # atexit rmtree 静默失败、临时沙盒残留；同 ablation.py:471-487 / 本仓
    # longmemeval_v2.py conn_w 先例）。
    try:
        for it in items:
            r = pipe.deposit("global", it["kind"], it["body"], "beam-synth")
            if not r.get("ok"):
                raise RuntimeError("摄取被拒（%s）：%s" % (it["id"], r))
        pipe.flush()
        deposit_s = time.perf_counter() - t0
    finally:
        pipe.close()
    conn = ledger.open_ro(root / "eco.db")
    try:
        staged = int(conn.execute(
            "SELECT count(*) FROM candidate_stage").fetchone()[0])
    finally:
        conn.close()
    md_lines = sum(len(store.candidate_lines(f))
                   for f in sorted((root / "memories" / "pending").rglob("*.md")))
    if staged != 0 or md_lines != len(items):
        raise RuntimeError("零丢失对账失败：暂存行=%d、md 行=%d ≠ 条目 %d"
                           % (staged, md_lines, len(items)))
    return {"deposit_s": round(deposit_s, 3),
            "deposit_rows_s": round(len(items) / deposit_s, 1) if deposit_s else 0.0}


def _fts_and_probe(root: Path, items: list[dict],
                   probes: list[tuple[str, str]]) -> dict:
    """全量词面索引重建 + 混合检索针题出数：hit@5（期望 id ∈ top-k 的检索命中
    口径）与零命中拒答（语法域内、语料外的标签查询 → 0 命中 = 正确拒答）；
    查询延迟 p50。"""
    conn = paths.connect(root / "eco.db")
    try:
        t0 = time.perf_counter()
        fts_index.rebuild(conn, items)
        fts_s = time.perf_counter() - t0
        hits = 0
        lat: list[float] = []
        by_id = {it["id"]: it["body"] for it in items}
        for q, expected in probes:
            t1 = time.perf_counter()
            res = retrieve.search(items, q, limit=PROBE_K, conn=conn)
            lat.append((time.perf_counter() - t1) * 1000.0)
            q_tok = retrieve.terms(q)[0]
            if expected in {r["id"] for r in res} and q_tok in by_id[expected]:
                hits += 1
        absent_res = fts_index.search(conn, _needle(N_PROBES + 7), limit=PROBE_K)
    finally:
        conn.close()
    return {"fts_rebuild_s": round(fts_s, 3),
            "probe_count": len(probes),
            "probe_hit_at_%d" % PROBE_K: round(hits / max(1, len(probes)), 3),
            "absent_query_hits": len(absent_res),
            "query_p50_ms": round(statistics.median(lat), 3) if lat else 0.0}


def _vec_optional(root: Path, items: list[dict]) -> dict:
    """--vec：伪嵌入回填（计时区外预生成，量纲=账本/vec0 写入管线）+ KNN
    p50——core 档旗标语义不变（extra 缺席 → 本段如实报 unavailable）。"""
    import array
    import zlib
    from memory_ecology import similarity
    probe = similarity.vec_probe()
    if not probe["available"]:
        return {"vec": "unavailable", "vec_reason": probe["reason"]}
    cache = {it["body"]: array.array(
        "f", (random.Random(zlib.crc32(it["body"].encode("utf-8"))).uniform(-1, 1)
              for _ in range(VEC_DIM))) for it in items}

    def embed(texts: list[str]) -> list:
        return [cache[t] for t in texts]

    t0 = time.perf_counter()
    stats = similarity.vec_backfill(root, embed, items=items)
    backfill_s = time.perf_counter() - t0
    xs = []
    for j in range(VEC_QUERY_ROUNDS):
        q = [random.Random(SEED + j).uniform(-1, 1) for _ in range(VEC_DIM)]
        t1 = time.perf_counter()
        similarity.vec_query(root, q, k=VEC_K)
        xs.append((time.perf_counter() - t1) * 1000.0)
    return {"vec": "ok", "vec_dim": VEC_DIM,
            "vec_backfill_s": round(backfill_s, 3),
            "vec_rate_per_s": stats.get("rate_per_s"),
            "vec_query_p50_ms": round(statistics.median(xs), 3)}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - 管道/pythonw 下可能没有 reconfigure
            pass
    ap = argparse.ArgumentParser(
        description="10M-token 会话评测入口（BEAM 官方 fixtures / BEAM-style 合成）")
    ap.add_argument("--tokens", type=int, default=TOKENS_DEFAULT,
                    help="会话 token（字符）总量；默认 10M（BEAM 10M 锚）")
    ap.add_argument("--fixtures", type=str, default="",
                    help="官方 BEAM chats 目录（缺省查 %s）" % DEFAULT_FIXTURES_DIR)
    ap.add_argument("--out", type=str, default="",
                    help="结果 JSON 另存路径（缺省只打 stdout）")
    ap.add_argument("--vec", action="store_true",
                    help="附带向量档回填+KNN（伪嵌入，量纲=管线吞吐）")
    ap.add_argument("--writeback", action="store_true",
                    help="审计翻判 fixtures 不可得后，显式触发北极星回写留痕"
                         "（幂等；今日审计判可得——见模块 docstring）")
    args = ap.parse_args(argv)
    if args.tokens < 1000:
        ap.error("--tokens 需 ≥1000（缩档自验也别空转）")

    _setup_run_base()
    root = RUN_BASE / "root"
    # init 返回码 fail-fast（同 longmemeval._init_root 口径，评审必改）：不查
    # exit code 时 init 失败会在摄取段以 no such table 延迟炸出、报因错位。
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        code = cli_main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))

    fixdir = Path(args.fixtures) if args.fixtures else DEFAULT_FIXTURES_DIR
    official = fixdir.is_dir() and any(fixdir.glob("*.json"))
    if official:
        items, probes = _fixture_items(fixdir, args.tokens)
        corpus = "beam-official"
        comparable = True    # 同协议才对表（license/审计口径随 fixtures 批复核）
    else:
        items, probes = _synth_items(args.tokens)
        corpus = "beam-style-synth"
        comparable = False   # 红线：合成替身永不与真分对表（蓝图行 1003）

    print("▶ 摄取 %d 条（%s，%d 字符）…" % (len(items), corpus, len(items) * ITEM_CHARS),
          file=sys.stderr, flush=True)
    out = {"entry": "evals/beam_longsession.py", "glyph": "㉓",
           "corpus": corpus,
           "fixtures_dir": str(fixdir),
           "fixtures_present": official,
           "audit_verdict": "audit_batch2 §4：BEAM fixtures 可得（10M 档未取，"
                            "取数随 ㉓ bench 批另立）",
           "comparable_to_real_scores": comparable,
           "topics_anchor_present": TOPICS_ANCHOR.is_file(),
           "tokens_chars": len(items) * ITEM_CHARS,
           "token_note": "合成语料按中文 1 字 ≈ 1 token 近似锚定；官方 fixtures "
                         "到货后按 BEAM 官方 token 计数校准",
           "items": len(items)}
    out.update(_ingest(root, items))
    out.update(_fts_and_probe(root, items, probes))
    if args.vec:
        out.update(_vec_optional(root, items))

    if args.writeback:
        if official:
            out["writeback"] = "refused：官方 fixtures 在架，无「不可得」事实可回写"
        else:
            from evals import receipts   # noqa: E402  (契约单源 evals/schema.json)
            out["writeback"] = receipts.writeback_unavailable(
                "beam",
                "beam_longsession 运行时实测官方 fixtures 缺席（%s 无 chats json）"
                "且 --writeback 显式触发；留痕与审计口径一致性由 fetch_batch2.py "
                "--check 断言" % fixdir)
    else:
        out["writeback"] = "not-triggered（--writeback 未传；审计判可得，不撤轴）"

    text = json.dumps(out, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("结果另存：%s" % args.out, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
