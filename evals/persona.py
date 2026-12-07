#!/usr/bin/env python3
"""evals.persona —— ⑭ 工作区画像 eval（M7-G2-1）。蓝图 §4⑭（行 449-467）/
上限表·⑭；registry ⑭ 命令 = ``python tools/eval.py --suite persona``（本套件
经 M7-G2-1 授权自注册进 tools/eval.py._EXTERNAL_SUITE_MODULES；机制层
src/memory_ecology/persona.py）。

验收口径（挂上限表 ⑭ 判据，上一轮反馈钉定）：

    装配 p50 ≤50ms（同轴对表 supermemory）+ 字段 provenance 100%
    （→memory id→账本行）+ 正确性 ≥90%（冻结问答集）+ diff 时间线。

四轴的实测落点（机制层 persona.py，语义见其模块 docstring）：
  1. **延迟轴**：门③ 蒸馏全批落 USER.md 后 rebuild 建档 → assemble 只读
     profile.json 派生缓存（同轴口径 = 一次调用返回装配好的画像 dict，
     supermemory profile API ~50ms 是该形状的 holder 自宣数，**版本/分母
     口径未公开——对表带星号**，见 record.asterisk）；门③ 增量后 rebuild
     (full=False) 只重装脏 (peer, project) 键（增量性逐键断言）。
  2. **provenance 轴**：逐字段值回放链（值 → memory id → detail 条目文件
     + gate1 ADD 账行 + gate3 promote 账行，rowid 级 SELECT 复核）——
     100% 判据 = 全部字段值全链可回放（机制层的构造性保证：不成链不进
     字段，本 eval 独立复核，不信任缓存自述）。confidence + 矛盾旗标
     （contradiction.detect 单源信号）同账断言。
  3. **schema 自扩展轴**：缺口 trait（核心槽配不进）→ 睡眠引擎 profile
     作业提案（dream._job_profile，propose-only）→ persona.review 人审
     approve → 扩展字段生效 → 下一轮 rebuild 填进新槽；reject 路径 =
     拒绝名单存证 + 提案键不复活（幂等重放零新提案）。dream 首班基线
     trap（基线前不回填，dream docstring 已知边界）由 eval 先拉基线班
     处理——基线班先于全部 gate3 事件，后续增量全部可消费。
  4. **键空间轴**：alice/bob × proj-x/proj-y 四键画像互不串键（跨键
     泄漏逐负面断言）；⑥ ACL 联动 = assemble subject 经 root.acl_allows
     fail-closed（deny 命中拒 / 无 allow 拒 / allow 命中放）。**归属变更
     探针**（评审必改 2026-11-23 判据同步）：FACTS 的 peer 打标都在 distill
     之前——归属变更通道（gate1 UPDATE）此前被门③ 行顺带带进脏集，探不
     到增量水位的盲区；段⑩ 在 distill **之后**改 peer 归属，增量 rebuild
     必须新旧两键都重装（旧键摘除、新键落值）。

**正确性口径（内部冻结档）**：冻结问答集 v1 = 模块字面量（evals.ENTRIES /
evals.curriculum ENTRIES 同款纪律；corpora 协议冻结未落，留账后继批——
按协议 §0 试跑口径出数，不据此宣称 ⑭「冻结集」全项达成）。判定零 LLM：
问句答值 = assemble 键的槽位值文本，判据 = gold 词面（retrieve.terms 单源
token 集）⊆ 槽位值词面（负面行 = gold 词面 ∩ 画像全文 = ∅）。语料即
事实集（每事实 2 会话投递过门①、peer 归属走 gate1 UPDATE 账行——
deposit 管线 peer 键未接线的留账路径，见 persona.py docstring 键空间轴）。

红线（同 evals/skills / tools/eval.py）：既有 .eco 根拒绝；commit fail-fast；
receipts 契约单源 evals/schema.json，不过校验不落地；回执轮换
RECEIPTS_KEEP。**limit 不消费**：语料=冻结小集，无切片语义——limit 非
None 显式 ValueError（不假装修剪），正式口径恒跑全量。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    dream, gates, ledger, paths, persona, retrieve, root as rootmod,
    similarity, store)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/skills.py 同款：dev 直跑时宿主 MEMORY_ECOLOGY_*
# 旗标会把相似度/分词带位拖出实测标定档 → 词面判定漂 → 判据口径漂）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

REVIEWER = "评审席"                        # 人审替身（review 语义断言面）
REVIEW_NOTE = "画像 schema 扩展审（M7-G2-1 eval）"
REJECT_NOTE = "核心槽已覆盖/无画像价值（扩展否决面）"
BENCH_ITERS = 200                         # 装配延迟采样数（p50/p95 同一采样集）

# ── 冻结语料 v1（模块字面量内部冻结档；改内容 = bump 版本重出判据）────
CORPUS_VERSION = "persona-qa/1"

# 事实集：(peer, project, 文本)。每事实两会话投递（门① 判稳 occ≥2∧sess≥2
# → 候选 corroborate=2 → 当轮交叉印证晋升）。F8 是核心槽缺口（schema 自
# 扩展轴的提案源）；F4/F5 是同槽值矛盾对（矛盾旗标轴；ratio<0.6 走门③
# 追加路径，值信号 debug-port:8080/9090 由 contradiction.detect 单源判定）。
FACTS = [
    ("alice", "proj-x", "用户alice偏好深色主题的编辑器配色"),
    ("alice", "proj-x", "alice在开发dsh-memory-ecology记忆库项目"),
    ("alice", "proj-x", "alice names her cat nian-gao and feeds her at nine"),
    ("alice", "proj-y", "alice的桌面环境是Windows加GitBash终端"),
    ("alice", "proj-y", "alice runs the debugger on debug-port:8080 behind vpn"),
    ("alice", "proj-y", "alice moved the debug-port:9090 listener to vpn only"),
    ("bob", "proj-x", "bob要求提交前必须先跑全量测试"),
    ("bob", "proj-y", "bob喜欢用QQbot查看夜间消息"),
]
CAT_FACT = FACTS[2][2]                    # 缺口事实（提案→人审→扩展→填槽的全链主角）
# 增量批事实（脏 peer 增量重装 + diff 时间线的第二笔；只归属 bob|proj-y）
INCR_FACT = ("bob", "proj-y", "bob偏好把周会压缩到十五分钟以内")

# 冻结问答集 v1：正行 = (peer, project, slot, gold)；gold 词面必须出现在该
# 槽装配值里（slot=None = 全字段搜——扩展槽名由人审生成，登记时未知）。
# 负行 = (peer, project, gold)：gold 词面绝不许出现在该键画像全文里（串键
# 即错）。正确性 = 全部行判定通过占比 ≥ TH_QA_ACCURACY。
QA_SET = [
    {"peer": "alice", "project": "proj-x", "slot": "preference",
     "gold": "用户alice偏好深色主题的编辑器配色"},
    {"peer": "alice", "project": "proj-x", "slot": "project",
     "gold": "alice在开发dsh-memory-ecology记忆库项目"},
    {"peer": "alice", "project": "proj-x", "slot": None,
     "gold": CAT_FACT},
    {"peer": "alice", "project": "proj-y", "slot": "environment",
     "gold": "alice的桌面环境是Windows加GitBash终端"},
    {"peer": "alice", "project": "proj-y", "slot": "environment",
     "gold": "alice runs the debugger on debug-port:8080 behind vpn"},
    {"peer": "bob", "project": "proj-x", "slot": "constraint",
     "gold": "bob要求提交前必须先跑全量测试"},
    {"peer": "bob", "project": "proj-y", "slot": "preference",
     "gold": "bob喜欢用QQbot查看夜间消息"},
    {"peer": "bob", "project": "proj-y", "slot": "preference",
     "gold": INCR_FACT[2]},
    {"peer": "alice", "project": "proj-x", "slot": None, "negative": True,
     "gold": "bob要求提交前必须先跑全量测试"},
    {"peer": "bob", "project": "proj-y", "slot": None, "negative": True,
     "gold": "alice在开发dsh-memory-ecology记忆库项目"},
]
GATE3_MAX_PROMOTE_RUNS = 6                # 门③ 批上限兜底（每轮 ≤DISTILL_MAX_PROMOTE）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────
CRITERIA_VERSION = "persona-workspace-profile/2"
TH_ASSEMBLE_P50_MS = 50.0                 # 装配 p50 上限（同轴对表 supermemory ~50ms）
TH_QA_ACCURACY = 0.90                     # 冻结问答集正确性下限


def _corpus_sha() -> str:
    """冻结问答集/事实集的语料锚（sha256 over 规范 JSON——模块字面量档的
    dataset_sha256 契约口径，64 位十六进制）。"""
    blob = json.dumps({"facts": FACTS, "incr": INCR_FACT, "qa": QA_SET},
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ── 语料装填（门① 真实管线 + peer 归属账行）─────────────────────────

def _deposit_all(root, facts) -> int:
    """事实集 → 门① 投递管线（每事实两会话；deposit_durable 单行持久）。"""
    pipe = store.WritePipeline(root.path)
    n = 0
    try:
        for peer, project, text in facts:
            for s in ("eval-s1", "eval-s2"):
                r = pipe.deposit_durable(project, "semantic", text, session=s)
                if not r.get("ok"):
                    raise RuntimeError("投递失败：%s" % r)
                n += 1
    finally:
        pipe.close()
    return n


def _stamp_peer(root, facts) -> int:
    """peer 归属：deposit 管线不传 peer 键（接线留账，persona.py docstring
    键空间轴）——按正文对号把 `peer` 键写进 detail fm，**归属变更落 gate1
    UPDATE 账行**（可审计；persona 溯源链的归属凭据即此账行）。"""
    conn = root.connect()
    stamped = 0
    try:
        wanted = {paths.norm_text(t)[:40]: peer for peer, _p, t in facts}
        for it in root.items():
            peer = wanted.get(paths.norm_text(it["body"])[:40])
            if peer is None or (it["fm"] or {}).get("peer") == peer:
                continue
            fm = dict(it["fm"])
            fm["peer"] = peer
            root.write_item(it["name"], fm, it["body"])
            ledger.gate_log(conn, "UPDATE", it["name"], "peer-stamp=%s" % peer)
            stamped += 1
        conn.commit()
    finally:
        conn.close()
    return stamped


def _distill_all(root) -> int:
    """门③ 蒸馏到收敛：DISTILL_MAX_PROMOTE 每轮限 3（config 缺省），观察态
    候选 corroborate=2 当轮可晋升——循环到零晋升（幂等收敛），轮数超兜底
    即 fail-fast（不假装收敛）。"""
    promoted = 0
    for _ in range(GATE3_MAX_PROMOTE_RUNS):
        d = gates.distill(root)
        if not d.get("ok"):
            raise RuntimeError("门③ 蒸馏失败：%s" % d)
        promoted += int(d.get("promoted") or 0)
        if not d.get("promoted"):
            break
    else:
        raise RuntimeError("门③ %d 轮未收敛（批上限每轮截流？）"
                           % GATE3_MAX_PROMOTE_RUNS)
    return promoted


# ── 判据复核（不信任缓存自述，逐项独立回放）─────────────────────────

def _verify_provenance(root) -> tuple[int, int, list[str]]:
    """provenance 100% 复核：读 profile.json，逐字段值回放链——
    memory_id → detail 文件在场 ∧ gate1 ADD 账行（rowid 级）∧
    distill_rowid（在场时）→ gate3 promote 账行。返回 (通过数, 总数, 违例)。"""
    cache = json.loads(paths.read_text(persona.profile_path(root)))
    conn = ledger.open_ro(root.path / "eco.db")
    total, okc, bad = 0, 0, []
    try:
        for key, prof in sorted((cache.get("profiles") or {}).items()):
            for slot, f in sorted((prof.get("fields") or {}).items()):
                for v in f.get("values") or []:
                    total += 1
                    pv = v.get("provenance") or {}
                    mid = str(pv.get("memory_id") or "")
                    good = bool(mid) and \
                        (root.path / "memories" / "detail" / (mid + ".md")).is_file()
                    if good:
                        row = conn.execute(
                            "SELECT 1 FROM ledger_events WHERE rowid=? AND "
                            "gate='gate1' AND action='ADD' AND subject_id=?",
                            (pv.get("ledger_rowid"), mid)).fetchone()
                        good = row is not None
                    if good and pv.get("distill_rowid") is not None:
                        row = conn.execute(
                            "SELECT 1 FROM ledger_events WHERE rowid=? AND "
                            "gate='gate3' AND action='promote'",
                            (pv.get("distill_rowid"),)).fetchone()
                        good = row is not None
                    okc += bool(good)
                    if not good:
                        bad.append("%s/%s/%s" % (key, slot, mid or "?"))
    finally:
        conn.close()
    return okc, total, bad


def _slot_terms(root, peer, project, slot) -> set:
    """一个键（slot=None = 全字段）装配值的词面并集（retrieve.terms 单源）。"""
    a = persona.assemble(root, peer, project)
    texts = []
    for s, f in sorted((a.get("fields") or {}).items()):
        if slot is None or s == slot:
            texts += [v.get("value") or "" for v in f.get("values") or []]
    out: set = set()
    for t in texts:
        out.update(retrieve.terms(t))
    return out


def _bench_assemble(root, iters: int) -> list[dict]:
    """装配延迟采样（warm cache；同轴口径见模块 docstring 延迟轴）。"""
    rows = []
    for _ in range(iters):
        t0 = time.perf_counter()
        r = persona.assemble(root, "alice", "proj-x")
        rows.append({"ms": (time.perf_counter() - t0) * 1000,
                     "ok": bool(r.get("ok"))})
    if not all(r["ok"] for r in rows):
        raise RuntimeError("装配采样里有非 ok 回执——warm 口径失效")
    return rows


# ── 主跑 ─────────────────────────────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑭ 工作区画像 eval 的编程入口（分发契约同 evals.skills.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/deposit/distill/review
      是就地写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-persona-<stamp>.json）。
    - ``limit``：**不消费**（冻结小集无切片语义）——非 None 显式 ValueError。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/distill/"
                           "review（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件语料=冻结小集，无 limit 切片语义；正式口径恒跑"
                         "全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    corpus_sha = _corpus_sha()

    main = rootmod.init_root(root / "main")
    # dream 首班基线（基线 trap，见模块 docstring schema 自扩展轴）：先于全部
    # gate3 事件立基线，后续门③ 增量才进 profile 作业的可见窗。
    b = dream.run(main)
    if not b.get("ok"):
        raise RuntimeError("dream 基线班失败：%s" % b)

    # ── 1) 语料装填（门① 管线 + peer 归属账行）→ 门③ 蒸馏收敛 → 冷建档 ──
    _deposit_all(main, FACTS)
    ig = gates.integrate(main)
    if not ig.get("ok") or not ig.get("new"):
        raise RuntimeError("门① 整合失败：%s" % ig)
    _stamp_peer(main, FACTS)
    promoted = _distill_all(main)
    r_cold = persona.rebuild(main)
    if not r_cold.get("ok") or not r_cold.get("cold"):
        raise RuntimeError("冷建档失败：%s" % r_cold)
    keys_cold = sorted(r_cold["rebuilt"])

    # ── 2) 键空间轴：四键在场 + 串键负面 + 冷档无缓存回执 ────────────────
    want_keys = sorted({persona.key_of(p, j) for p, j, _t in FACTS})
    keyspace_pass = keys_cold == want_keys
    a_ax = persona.assemble(main, "alice", "proj-x")
    a_bx = persona.assemble(main, "bob", "proj-x")
    # 串键负面：alice|proj-x 有 preference 无 constraint，bob|proj-x 反之
    cross_leak_pass = (
        "constraint" not in (a_ax.get("fields") or {})
        and "preference" in (a_ax.get("fields") or {})
        and "constraint" in (a_bx.get("fields") or {})
        and "preference" not in (a_bx.get("fields") or {}))
    no_cache = persona.assemble(root / "empty-sibling", "x", "y")   # 未建档根
    no_cache_pass = no_cache.get("reason") == "no-cache"

    # ── 3) provenance 100%（独立回放）+ 矛盾旗标 + 缺口清单 ────────────
    okc, total, bad = _verify_provenance(main)
    provenance_ratio = (okc / total) if total else None
    provenance_pass = total > 0 and okc == total
    a_ay = persona.assemble(main, "alice", "proj-y")
    env = (a_ay.get("fields") or {}).get("environment") or {}
    contradiction_pass = bool(env.get("contradicted")) and \
        any(c.get("signal") == "value" for c in env.get("contradictions") or [])
    unmatched_cat = [u for u in a_ax.get("unmatched") or []
                     if u.get("trait") == paths.norm_text(CAT_FACT)]
    unmatched_pass = len(unmatched_cat) == 1

    # ── 4) 延迟轴：warm assemble p50/p95（BENCH_ITERS 采样）────────────
    samples = _bench_assemble(main, BENCH_ITERS)
    p50 = round(statistics.median(s["ms"] for s in samples), 3)
    p95 = round(sorted(s["ms"] for s in samples)[int(0.95 * len(samples)) - 1], 3)
    latency_pass = p50 <= TH_ASSEMBLE_P50_MS

    # ── 5) 派生物可重建（V2）：删缓存 → full 重建 → 字段逐键一致 ────────
    before = json.loads(paths.read_text(persona.profile_path(main)))
    persona.profile_path(main).unlink()
    r_re = persona.rebuild(main, full=True)
    after = json.loads(paths.read_text(persona.profile_path(main)))
    rebuildable_pass = r_re.get("ok") and r_re.get("cold") and all(
        (before["profiles"].get(k) or {}).get("fields")
        == (after["profiles"].get(k) or {}).get("fields")
        for k in want_keys) and \
        sorted((after.get("profiles") or {})) == want_keys

    # ── 6) 脏 peer 增量重装 + diff 时间线 ────────────────────────────────
    ax_before = json.dumps(a_ax.get("fields"), sort_keys=True)
    pipe = store.WritePipeline(main.path)
    for s in ("eval-incr-1", "eval-incr-2"):
        rr = pipe.deposit_durable(INCR_FACT[1], "semantic", INCR_FACT[2],
                                  session=s)
        if not rr.get("ok"):
            raise RuntimeError("增量投递失败：%s" % rr)
    pipe.close()
    gates.integrate(main)
    _stamp_peer(main, [INCR_FACT])
    _distill_all(main)
    r_inc = persona.rebuild(main)
    a_bx2 = persona.assemble(main, "bob", "proj-y")
    ax_after = json.dumps(persona.assemble(main, "alice", "proj-x").get("fields"),
                          sort_keys=True)
    incremental_pass = (r_inc.get("ok") and not r_inc.get("cold")
                        and r_inc.get("rebuilt") == ["bob|proj-y"]
                        and ax_before == ax_after)
    timeline = a_bx2.get("timeline") or []
    timeline_pass = (len(timeline) >= 2          # 冷档 add + 增量批 add
                     and all(e.get("changes") for e in timeline)
                     and any(c.get("op") == "add"
                             for e in timeline for c in e.get("changes") or []))

    # ── 7) schema 自扩展：睡眠引擎提案 → 人审 → 生效；否决键不复活 ──────
    d_run = dream.run(main, jobs=["profile"])
    if not d_run.get("ok"):
        raise RuntimeError("dream profile 班失败：%s" % d_run)
    conn = ledger.open_ro(main.path / "eco.db")
    try:
        pending = [dict(zip(("key", "subject_id", "kind"), r)) for r in
                   conn.execute("SELECT key, subject_id, kind FROM dream_queue "
                                "WHERE job='profile' AND status='pending' "
                                "ORDER BY rowid")]
    finally:
        conn.close()
    approved_key, approved_field, rejected_n = "", "", 0
    for row in pending:
        trait = persona._trait_of_proposal(main.path, row)
        approve = trait == paths.norm_text(CAT_FACT)
        rv = persona.review(main, "approve" if approve else "reject",
                            reviewer=REVIEWER,
                            note=REVIEW_NOTE if approve else REJECT_NOTE)
        if not rv.get("ok") or not rv.get("processed"):
            raise RuntimeError("人审消费失败：%s" % rv)
        if approve:
            approved_key = row["key"]
            approved_field = str(rv.get("field") or "")
        else:
            rejected_n += 1
    extension_pass = bool(approved_key) and bool(approved_field) \
        and (persona.load_schema(main).get(approved_field) or {}).get("extension")
    if extension_pass:
        persona.rebuild(main)
        a_ax3 = persona.assemble(main, "alice", "proj-x")
        filled = (a_ax3.get("fields") or {}).get(approved_field) or {}
        extension_pass = (approved_field in (a_ax3.get("fields") or {})
                          and not a_ax3.get("unmatched")
                          and any(v.get("value") == paths.norm_text(CAT_FACT)
                                  for v in filled.get("values") or []))
    # 否决键不复活：提案幂等键（INSERT OR IGNORE）+ 拒绝名单存证
    d_again = dream.run(main, jobs=["profile"])
    conn = ledger.open_ro(main.path / "eco.db")
    try:
        pending_again = conn.execute(
            "SELECT count(*) FROM dream_queue WHERE job='profile' AND "
            "status='pending'").fetchone()[0]
    finally:
        conn.close()
    schema_doc = json.loads(paths.read_text(persona.schema_path(main)))
    reject_pass = (rejected_n >= 1 and int(pending_again) == 0
                   and len(schema_doc.get("rejected") or {}) == rejected_n
                   and int(d_again.get("jobs", {}).get("profile", {})
                           .get("emitted") or 0) == 0)

    # ── 8) 正确性 ≥90%（冻结问答集；零 LLM 词面判定）────────────────────
    qa_rows, hits = [], 0
    for qa in QA_SET:
        got = _slot_terms(main, qa["peer"], qa["project"], qa.get("slot"))
        want = set(retrieve.terms(qa["gold"]))
        if qa.get("negative"):
            good = not (want & got)
        else:
            good = want <= got
        hits += bool(good)
        qa_rows.append({"peer": qa["peer"], "project": qa["project"],
                        "slot": qa.get("slot"), "negative": bool(qa.get("negative")),
                        "pass": good})
    qa_total = len(QA_SET)
    qa_accuracy = hits / qa_total if qa_total else None
    qa_pass = qa_accuracy is not None and qa_accuracy >= TH_QA_ACCURACY

    # ── 9) ⑥ ACL 联动（deny 命中拒 / 无 allow 拒 / allow 命中放）────────
    rootmod.write_acl(main, [
        {"subject": "guest", "actions": ["read"], "effect": "deny"},
        {"subject": "alice-user", "actions": ["read"], "effect": "allow"},
    ])
    acl_deny = persona.assemble(main, "bob", "proj-x", subject="guest")
    acl_anon = persona.assemble(main, "bob", "proj-x", subject=None)
    acl_allow = persona.assemble(main, "bob", "proj-x", subject="alice-user")
    acl_pass = (acl_deny.get("denied") is True and acl_anon.get("denied") is True
                and acl_allow.get("ok") is True
                and bool((acl_allow.get("fields") or {}).get("constraint")))

    # ── 10) 归属变更探针（评审必改 2026-11-23 判据同步，见模块 docstring
    # 键空间轴）：distill **之后**改 peer 归属（gate1 UPDATE 账行，与段①的
    # distill 前打标不同路径）——增量 rebuild 必须新旧两键都重装（旧键摘除、
    # 新键落值）；盲区形态 = idle/旧键永驻/新键 no-profile，三者任一即红。
    _stamp_peer(main, [("alice2", "proj-x", FACTS[0][2])])
    r_attr = persona.rebuild(main)
    # 段⑨ 已写 ACL（显式声明模式、匿名默认拒）——探针读面带 allow 主语
    a_a2x = persona.assemble(main, "alice2", "proj-x", subject="alice-user")
    a_ax4 = persona.assemble(main, "alice", "proj-x", subject="alice-user")
    moved_val = paths.norm_text(FACTS[0][2])
    attribution_pass = (
        r_attr.get("ok") and not r_attr.get("cold")
        and {"alice|proj-x", "alice2|proj-x"} <= set(r_attr.get("rebuilt") or [])
        and any(v.get("value") == moved_val
                for f in (a_a2x.get("fields") or {}).values()
                for v in f.get("values") or [])
        and not any(v.get("value") == moved_val
                    for f in (a_ax4.get("fields") or {}).values()
                    for v in f.get("values") or []))

    # ── 判据（挂上限表 ⑭ 判据）──────────────────────────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "assemble_p50_ms": p50,
        "assemble_p50_ms_threshold": TH_ASSEMBLE_P50_MS,
        "latency_pass": latency_pass,
        "provenance_ratio": provenance_ratio,
        "provenance_pass": provenance_pass,
        "qa_accuracy": round(qa_accuracy, 4) if qa_accuracy is not None else None,
        "qa_accuracy_threshold": TH_QA_ACCURACY,
        "qa_pass": qa_pass,
        "keyspace_pass": keyspace_pass,
        "cross_leak_pass": cross_leak_pass,
        "no_cache_hint_pass": no_cache_pass,
        "contradiction_flag_pass": contradiction_pass,
        "unmatched_gap_pass": unmatched_pass,
        "rebuildable_pass": rebuildable_pass,
        "incremental_dirty_peer_pass": incremental_pass,
        "diff_timeline_pass": timeline_pass,
        "schema_extension_pass": extension_pass,
        "reject_no_revive_pass": reject_pass,
        "acl_pass": acl_pass,
        "attribution_update_pass": attribution_pass,
        "internal_caliber": {
            "supermemory_peer_ms": 50,
            "peer_axis": "同轴=一次调用返回装配好的画像（supermemory profile API "
                         "自宣 ~50ms；本面 assemble=缓存读面同形状操作）",
            "peer_asterisk": "holder 版本/分母口径未公开——对表带星号",
            "qa_freeze": "冻结问答集 v1=模块字面量（evals.ENTRIES/curriculum "
                         "ENTRIES 同款纪律；corpora 协议冻结未落，留账后继批——"
                         "协议 §0 试跑口径，不据此宣称冻结集全项达成）",
            "qa_judge": "零 LLM 词面判定（retrieve.terms 单源 token 集包含/相斥）",
            "peer_write_face": "deposit 管线 peer 键未接线——peer 归属走 detail fm "
                               "`peer` 键 + gate1 UPDATE 账行（persona.py 键空间轴留账）",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "⑭ 工作区画像口径（M7-G2-1，%s；语料 %s corpus_sha=%s）：机制层 src/"
        "memory_ecology/persona.py（门③ schema 填槽=CORE_SLOTS 规则词面+llm "
        "可选兜底；profile.json 派生缓存 .eco/persona/，FS 真相=USER.md+候选+"
        "账本，V2 派生物可重建；脏 peer 增量重装=gate3 rowid 水位制，只重装"
        "增量归属到的 (peer, project) 键；provenance 构造性保证=不成链不进字段；"
        "矛盾旗标=contradiction.detect 单源信号；schema 自扩展=睡眠引擎 profile "
        "作业提案（dream._job_profile，propose-only）→ persona.review 人审生效 "
        "→ schema.json 扩展字段；per-peer × per-project 二维键 key_of；⑥ ACL "
        "联动=assemble 走 root.acl_allows fail-closed）。判据：装配 p50 ≤%.0fms"
        "（同轴对表 supermemory ~50ms，holder 版本/分母未公开带星号）+provenance "
        "100%%（%d/%d 字段值全链独立回放：memory id→detail 文件+gate1 ADD 行"
        "+gate3 promote 行）+正确性 ≥%.0f%%（冻结问答集 v1=%d 行，模块字面量"
        "试跑口径，corpora 冻结留账）+diff 时间线（冷档 add+增量批 add 逐键断言）"
        "+机制断言（键空间四键不串键/无缓存如实回执/派生物可重建/脏键恰一/"
        "扩展槽填槽/否决键不复活/ACL deny·匿名拒·allow 放/归属变更探针——"
        "distill 后 gate1 UPDATE 改 peer，增量 rebuild 新旧两键都重装，评审必改 "
        "2026-11-23 判据同步）。limit 不消费（无"
        "切片语义）。合成替身口径：dataset_placeholder=true + "
        "answering_model_placeholder=true（判定零 LLM）。"
        % (CRITERIA_VERSION, CORPUS_VERSION, corpus_sha[:12],
           TH_ASSEMBLE_P50_MS, okc, total, TH_QA_ACCURACY * 100, qa_total))

    record = harness_judge.base_record(
        suite="persona", dataset="persona", dataset_version=CORPUS_VERSION,
        dataset_sha=corpus_sha,
        mode="persona:%s" % similarity.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结问答集模块字面量口径
    record["asterisk"] = ("supermemory profile API ~50ms 为上限表⑭ holder 自宣"
                          "数，版本/分母口径未公开——对表带星号")
    record["peer_table"] = [{                     # 同轴对表行（上限表·⑭）
        "holder": "supermemory profile API", "value_ms": 50,
        "axis": "装配（一次调用返回装配好的画像）", "ours_ms": p50,
        "source": "上限表·⑭", "asterisk": True}]
    record["metrics"] = {
        "assemble_p50_ms": p50,
        "assemble_p95_ms": p95,
        "cold_rebuild_ms": r_cold.get("elapsed_ms"),
        "incremental_rebuild_ms": r_inc.get("elapsed_ms"),
        "provenance_ratio": provenance_ratio,
        "qa_accuracy": round(qa_accuracy, 4) if qa_accuracy is not None else None,
        "profile_keys": len(keys_cold),
    }
    record["criteria"] = criteria
    record["provenance"] = {"ok": okc, "total": total, "bad": bad[:20]}
    record["qa_table"] = qa_rows
    record["rebuild"] = {"cold": r_cold, "rebuildable_check": r_re,
                         "incremental": r_inc}
    record["schema_extension"] = {"approved_key": approved_key,
                                  "field": approved_field,
                                  "rejected": rejected_n,
                                  "pending_after_replay": int(pending_again)}
    record["mechanism"] = {
        "keyspace_pass": keyspace_pass, "cross_leak_pass": cross_leak_pass,
        "no_cache_hint_pass": no_cache_pass,
        "contradiction_flag_pass": contradiction_pass,
        "unmatched_gap_pass": unmatched_pass,
        "rebuildable_pass": rebuildable_pass,
        "incremental_dirty_peer_pass": incremental_pass,
        "diff_timeline_pass": timeline_pass,
        "schema_extension_pass": extension_pass,
        "reject_no_revive_pass": reject_pass, "acl_pass": acl_pass,
        "attribution_update_pass": attribution_pass,
        "gate3_promoted": promoted,
    }
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "persona")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """QA 表 → markdown（人工可读档；evals.skills.render_markdown 同款纪律）。"""
    lines = ["| peer | project | slot | 负面 | 判定 |", "|---|---|---|---|---|"]
    for r in record["qa_table"]:
        lines.append("| %s | %s | %s | %s | %s |" % (
            r["peer"], r["project"], r["slot"] or "*",
            "是" if r["negative"] else "否", "✓" if r["pass"] else "✗"))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/skills.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/persona.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-persona-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
