"""dream —— 睡眠引擎（M3-G1-1：蓝图 §3 异步档 + 上限表⑧ sleep-time 轴的机制层）。

四门是「会话内」的时间结构；蓝图不变量 8 在请求路径外另立一档——睡眠引擎
（异步深化）。本模块是那一档的机制层：**五作业 + 幂等 + lease + 断点续跑 +
事件驱动增量触发（作业消费账本增量）**。

五作业的口径（对表 §3 架构图异步档枚举「深度整合/建网/去重/聚类/技能蒸馏/
画像修订/配置提案」七项）：**建网**已由 rel 触发器寄生账本自动产边（rel.ensure
+ rel.replay，M2 归属）；**配置提案**被 ㉝ 明文定为「睡眠引擎第六作业」（propose-
only，M8 批）——七减二，五作业 = JOBS 的五个名字，与 M3 里程碑行「dream 五作业」
对表。

M9-G1-2 在本注册表上加**注册位**：技能健康对账（skill-health，门④ 增量面）
经 register_skill_health() 动态并入 JOBS——未注册的进程里注册表仍是五作业
（test_dream 的「五作业」名单钉子逐字节不动），注册后与五作业同权同纪律
（due/run/lease/断点续跑全走既有主入口，零新机制）。对账单源 = skill_health.
recompute（M9-G1-1 机制层）；该班写面在其自家两张私有表（skill_event/
skill_health——「只记账不裁决」，非 dream 的 dream_state/dream_queue），
提案仍走 dream_queue，propose-only 红线不破。

机制契约（tests/test_dream.py 逐条钉住；⑧ 的量化门 evals/dream-delta 双档属
评测工作项，不在本批）：
  · **事件驱动增量触发**：每作业一个 rowid 水位（dream_state），`due()` 回答
    「账本有没有未消费的增量」——触发方（插件/serve/人手）据此决定拉不拉起
    本模块（增量不在场就不跑，空跑零写入）。水位是**基线制**：首次运行只立
    基线不回填——全史回填各有归宿（rel.replay / store.replay_pending），dream
    从装上之日起只对增量负责。
  · **幂等**：提案身份 = 确定性 key（作业+kind+主语[+动作签名/成员]，sha1 口径
    paths.fingerprint）→ INSERT OR IGNORE；同窗重放零新行（「幂等 diff 为空」）。
    计数型作业（consolidate/distill/profile）的事件口径查**全史**而非 chunk 窗口
    ——提案在计数达阈的第一个 chunk 出现，与 chunk 切分无关（kill 续跑与整跑
    同结果的根基）。
  · **lease**：与四门共用 proclock「gate」进程锁——写面同一 eco.db，单写入方
    不变量 2（四门/迁移/dream 是同一位写者排队，不是第二把锁）；OS 字节锁
    进程死自解。争用方得 {ok:false, locked:true, holder}，零写入退出。
  · **断点续跑**：作业按 chunk（默认 200 行账本增量）分事务推进，提案与水位
    **同事务提交**——kill 后状态恰好停格在最后提交的 chunk 末尾，下一班从水位
    继续；未提交 chunk 整体回滚重做（OR IGNORE 使重做无害）。
  · **propose-only**：dream 不写记忆条目、不写 rel、不写四门账（不新增 ACTIONS
    枚举——R4 CHECK 世代纪律不许旁路）。产出全部落 dream_queue 提案队列，
    claim-once 消费（claim/complete）；生效权在四门与人审（⑧ 整合归门①、
    ⑨ 合并裁决归门④ 的 merge_candidate、⑬ 人审 inbox、⑭ 门③ 槽位人审）。

已知边界（如实写明，接线随批）：
  · 队列的消费端（门④ merge_candidate 读取、门③ 槽位人审面）与触发器接线
    （插件/serve 调 due/run）属后继批——cli.py 不在本项 files[]；
  · claim/complete 的锁语义豁免（显式声明，不是遗漏）：消费原语**不取
    proclock「gate」锁**——它们是单语句原子操作（圈行/回执各一条 UPDATE，
    并发领班行集不相交由语句级原子保证），而消费端可能已在持锁的班内被
    调用，再取 gate 锁会被 already-held-in-process 误挡。代价即异常契约：
    **表缺席**（消费接线先于首班 run 调 claim——ensure 建表在 run 锁内）与
    与门班并发写 eco.db 的 SQLITE_BUSY 都**原样抛出**（sqlite3.Error，不
    捕获、不降级）——接线批的调用方负责先拉首班、捕获与重试（run 的
    「locked 载荷」口径不适用于这里）；
  · claimed 僵尸界：claim 后消费端崩溃 → 行永久停在 claimed（无超时/
    reclaim/僵尸回收——本批只有 claim-once 原语），该提案被队列静默漏掉；
    claim_id + claimed_at 已在场，回收属接线批的工作项；
  · done 行无界增长：done 永不复领也**无轮换/上限/归档**——长生命周期根上
    dream_queue 单调膨胀（claimed_at/claim 字段已备好审计口径，保留策略挂
    接线批登记）；
  · 首班接线 trap：due() 对 baseline-pending **不算 due**（基线前没有欠的
    增量）——触发方若只在 due 非空时拉班，基线永不立、dream 永远沉睡；
    接线必须**无条件拉起首班**（run 的基线班只写水位，不回填全史）；
  · 配置面未开（阈值常量在下方，开 eco.toml 键须 config._ALIASES 登记、与
    读取点同批——config.py 不在本项 files[]）。例外：dedup 带阈值直接复用
    既有 MERGE_THRESHOLD 键（与门① 同阈值，不另立第二份）；
  · dedup/cluster 的窗口是 chunk 内的 touched 集（跨 chunk 不聚合）——带枚举
    对提案召回是欠采不是误报（阈值不变，宁缺勿滥）；计数型作业无此界；
  · 带枚举 O(touched×条目数)：PairIndex 的倒排只服务门① 的 argmax 场景，
    带枚举的倒排优化挂 bench 批；
  · ② 的嵌入后台填充挂 eco[vec] 批（embed 接线不在本项 files[]）——本模块
    不给「向量可用」的假旗标，也不把它算进五作业。
"""
from __future__ import annotations

import sqlite3

from . import config, paths, proclock, similarity, store

JOBS = ("consolidate", "dedup", "cluster", "distill", "profile")

_CONSOLIDATE_MIN = 3            # 同主语 gate1 全史动作数阈值（⑧ 深度整合提案）
_DREAM_CLUSTER_THRESHOLD = 0.72  # 聚类带（低于门① merge 带——候选带不是裁决）
_DREAM_DISTILL_MIN = 2          # procedural 条目全史动作数阈值（⑬ 蒸馏提案）
_CHUNK = 200                    # 每事务推进的账本行数（断点续跑的粒度）

# 作业 → 消费的账本增量面 (gate, actions)；actions 空元组 = 该 gate 全部动作。
# 增量面窄是刻意的：五作业各管一段事件流（dedup/cluster 同吃新条目流但阈值
# 分档——精确/merge 带归 dedup、聚类带归 cluster），提案语义见各自函数注。
_CONCERN = {
    "consolidate": ("gate1", ()),
    "dedup": ("gate1", ("ADD", "MERGE")),
    "cluster": ("gate1", ("ADD", "MERGE")),
    "distill": ("gate1", ("ADD", "UPDATE")),
    "profile": ("gate3", ()),
}

# dream 私有面（提案工作台，不是账——账只有 ledger_events 一张，R4 纪律）：
#   dream_state  每作业消费水位（rowid）——增量触发的「事件」与续跑的「断点」
#                同一份账；ts = 该作业最后一次推进时刻（观测面）。
#   dream_queue  提案队列。key = 确定性提案身份（幂等的载体，主键）；status
#                三态 pending→claimed→done（claim-once 消费，claim_id 领班凭据）。
_DREAM_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS dream_state(
        job TEXT PRIMARY KEY, last_rowid INTEGER NOT NULL, ts TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS dream_queue(
        key TEXT PRIMARY KEY, job TEXT NOT NULL, kind TEXT NOT NULL,
        subject_id TEXT NOT NULL DEFAULT '', target TEXT NOT NULL DEFAULT '',
        evidence TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending',
        created_at TEXT NOT NULL, claimed_at TEXT NOT NULL DEFAULT '',
        claim TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_dream_queue_job ON dream_queue(job, status)",
)


def ensure(conn) -> bool:
    """dream 私有面建表（幂等；store._ensure_candidate_stage 同款纪律）。

    为什么不进 ledger._SCHEMA：dream 表是提案工作台不是账，且 ledger.py 不在
    本项 files[]——随本模块在首次写路径惰性补建（「先原语后接线」同节奏）。
    失败返回 False：调用方如实报 unavailable，绝不带病写。
    """
    try:
        for stmt in _DREAM_SCHEMA:
            conn.execute(stmt)
        conn.commit()
        return True
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        return False


def _max_rowid(conn) -> int:
    return int(conn.execute("SELECT coalesce(max(rowid), 0) FROM ledger_events")
               .fetchone()[0] or 0)


def watermarks(conn) -> dict:
    """每作业消费水位（rowid）。表缺席/只读失败 → {}（未立基线）。只读、绝不抛。"""
    if conn is None:
        return {}
    try:
        return {r[0]: int(r[1]) for r in
                conn.execute("SELECT job, last_rowid FROM dream_state")}
    except sqlite3.Error:
        return {}


def _select_jobs(jobs):
    """作业名单归一：None = 全部已注册作业（五作业 + 已注册的 M9 注册位）；
    未知作业名返回错误载荷（不猜）。"""
    if jobs is None:
        return list(JOBS)
    if isinstance(jobs, str):
        jobs = [jobs]
    unknown = [j for j in jobs if j not in JOBS]
    if unknown:
        return {"ok": False, "error": "unknown-job", "unknown": unknown}
    # 保 JOBS 规范序去重——作业次序是行为的一部分（同输入恒同输出）。
    want = set(jobs)
    return [j for j in JOBS if j in want]


def due(conn, jobs=None) -> dict:
    """触发器查询：账本增量在不在场（事件驱动的「事件」= 水位差）。

    只读、绝不抛：conn None / 表缺席 / 查询失败 → 空闲口径（due=[]）——触发方
    为查询失败付的代价最多是「这班不跑」，绝不是崩。未立基线的作业报
    ``baseline-pending`` 且**不算 due**：基线前没有「欠的增量」（全史不是
    dream 的账，见模块 docstring）。
    """
    want = _select_jobs(jobs)
    if isinstance(want, dict):
        return want
    out = {"ok": True, "due": [], "jobs": {}, "max_rowid": 0}
    if conn is None:
        out["reason"] = "no-ledger"
        return out
    try:
        out["max_rowid"] = mx = _max_rowid(conn)
        have = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name='dream_state'").fetchone()
        rows = {} if have is None else {
            r[0]: int(r[1]) for r in
            conn.execute("SELECT job, last_rowid FROM dream_state")}
    except sqlite3.Error as exc:
        return {"ok": False, "due": [], "jobs": {}, "max_rowid": 0,
                "reason": str(exc)[:120]}
    for job in want:
        wm = rows.get(job)
        if wm is None:
            out["jobs"][job] = {"state": "baseline-pending", "behind": 0}
            continue
        behind = max(0, mx - wm)
        out["jobs"][job] = {"state": "due" if behind else "idle",
                            "behind": behind, "watermark": wm}
        if behind:
            out["due"].append(job)
    return out


def run(root, jobs=None, chunk: int | None = None, progress=None) -> dict:
    """跑一班睡眠（主入口）：持 lease → 逐作业消费账本增量 → 提案入队。

    返回 {ok, ran, idle, jobs:{作业: {scanned/matched/emitted/chunks/watermark}},
    emitted}；被挡（另一写者在场）→ {ok:false, locked:true, holder, reason}，
    **零写入**退出——ensure 在锁内，被挡方到不了任何写路径（观测面：health 的
    gate_lock 沿用既有口径即可看见 dream 持锁）。`progress` 每 chunk 提交后
    回调一次（{job, chunk, scanned, emitted, watermark}）——serve 的进度观测与
    测试的 kill 注入共用同一道缝（回调里 os._exit 即真实 kill：状态停在最后
    提交的 chunk 末尾）。作业失败（异常）→ 回滚该作业、记账 errors、其余作业
    照跑；未消费增量留待下一班（断点续跑的作业粒度）。
    """
    want = _select_jobs(jobs)
    if isinstance(want, dict):
        return want
    if getattr(root, "readonly", False):
        return root.readonly_payload()
    step = max(1, int(chunk or _CHUNK))
    lock = proclock.acquire(root.path, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress"}
    # fail-open 降级必须可见（proclock「锁是保险不是闸门」纪律的回执侧）：
    # 锁目录只读等环境故障放行了本班，班次载荷要如实带 degraded 旗。
    degraded = lock.get("degraded")
    try:
        conn = root.connect()
        try:
            if not ensure(conn):
                out = {"ok": False, "error": "dream-tables-unavailable"}
                if degraded:
                    out["degraded"] = degraded
                return out
            snap: dict = {}          # 条目真相快照（惰性、每班一次，见 _items_of）
            jobs_out: dict = {}
            ran: list[str] = []
            idle: list[str] = []
            errors: list[dict] = []
            total = 0
            for job in want:
                try:
                    row = conn.execute(
                        "SELECT last_rowid FROM dream_state WHERE job=?",
                        (job,)).fetchone()
                except sqlite3.Error as exc:
                    errors.append({"job": job, "why": str(exc)[:160]})
                    continue
                if row is None:
                    # 基线制：首见作业只立水位不回填全史（模块 docstring）。
                    mx = _max_rowid(conn)
                    conn.execute("INSERT INTO dream_state(job, last_rowid, ts) "
                                 "VALUES (?,?,?)", (job, mx, paths.now()))
                    conn.commit()
                    jobs_out[job] = {"baseline": mx, "scanned": 0, "matched": 0,
                                     "emitted": 0, "chunks": 0, "watermark": mx}
                    idle.append(job)
                    continue
                try:
                    stat = _consume(conn, root, job, int(row[0]), step, snap,
                                    progress)
                except Exception as exc:  # noqa: BLE001 - 作业失败不断整班
                    try:
                        conn.rollback()
                    except sqlite3.Error:
                        pass
                    errors.append({"job": job, "why": "%s: %s"
                                   % (type(exc).__name__, str(exc)[:160])})
                    continue
                jobs_out[job] = stat
                total += stat["emitted"]
                (ran if stat["scanned"] else idle).append(job)
            out = {"ok": not errors, "ran": ran, "idle": idle, "jobs": jobs_out,
                   "emitted": total}
            if degraded:
                out["degraded"] = degraded
            if errors:
                out["errors"] = errors
            return out
        finally:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    finally:
        proclock.release(root.path, "gate")


def _consume(conn, root, job: str, wm: int, chunk: int, snap: dict,
             progress) -> dict:
    """单作业的增量消费主循环：逐 chunk 取行 → 作业提案 → 入队+推水位 → 提交。

    提案与水位**同事务**提交（断点续跑的原子性根基）；progress 在提交**后**
    调——回调里 kill 得到的状态 = 「chunk 已落、后续未做」。
    """
    gate, actions = _CONCERN[job]
    stat = {"scanned": 0, "matched": 0, "emitted": 0, "chunks": 0, "watermark": wm}
    while True:
        rows = conn.execute(
            "SELECT rowid, gate, action, target, subject_id, note FROM ledger_events "
            "WHERE rowid > ? ORDER BY rowid LIMIT ?", (wm, chunk)).fetchall()
        if not rows:
            break
        sel = [r for r in rows
               if r[1] == gate and (not actions or r[2] in actions)
               and str(r[4] or "").strip()]
        props = _JOB_IMPL[job](conn, root, sel, snap) if sel else []
        stat["emitted"] += _emit(conn, job, props)
        wm = int(rows[-1][0])
        conn.execute("UPDATE dream_state SET last_rowid=?, ts=? WHERE job=?",
                     (wm, paths.now(), job))
        conn.commit()
        stat["scanned"] += len(rows)
        stat["matched"] += len(sel)
        stat["chunks"] += 1
        stat["watermark"] = wm
        if progress is not None:
            progress({"job": job, "chunk": stat["chunks"],
                      "scanned": stat["scanned"], "emitted": stat["emitted"],
                      "watermark": wm})
    return stat


def _emit(conn, job: str, props: list) -> int:
    """提案入队（幂等入口）：确定性 key 主键 + INSERT OR IGNORE。返回**实插**行数
    （被幂等挡下的不计——「同窗重放零新行」的计量口径）。"""
    n = 0
    for p in props:
        cur = conn.execute(
            "INSERT OR IGNORE INTO dream_queue(key, job, kind, subject_id, target, "
            "evidence, status, created_at) VALUES (?,?,?,?,?,?,'pending',?)",
            (p["key"], job, p["kind"], str(p.get("subject_id", ""))[:80],
             str(p.get("target", ""))[:200], str(p.get("evidence", ""))[:400],
             paths.now()))
        n += int(cur.rowcount or 0)
    return n


# ── 作业实现（纯函数段：账本增量 → 提案清单；确定性，同输入恒同输出）────
#
# 共同纪律：只提案不裁决（生效权在门/人审）；key 全部内容派生（不含时间戳
# ——同窗重放同 key，OR IGNORE 幂等；kill 续跑与整跑同结果的根基）。

def _items_of(snap: dict, root) -> dict:
    """条目真相快照（惰性、每班一次）：active 条目按名索引。

    dream 在快照上作业——快照过期只会让提案欠采（阈值不变、宁缺勿滥）；
    生效权在门，门复核时用的是门自己的新真相。
    """
    if "items" not in snap:
        snap["items"] = {it["name"]: it for it in root.items()
                         if it.get("status") == "active"}
    return snap["items"]


def _touched(rows: list, items: dict) -> list[str]:
    """窗口增量触及且在快照在场的主语，按首次触及序去重。"""
    out: list[str] = []
    for _rid, _gate, _action, _target, subject, _note in rows:
        if subject in items and subject not in out:
            out.append(subject)
    return out


def _key(*parts: str) -> str:
    """提案身份（sha1 over NUL-separated parts，paths.fingerprint 同口径）。"""
    return paths.fingerprint(*parts)


def _pair(a: str, b: str, why: str) -> dict:
    """去重合并提案（⑨ 的裁决对象是「对」——门④ merge_candidate 的对接位）。"""
    lo, hi = sorted((a, b))
    return {"kind": "merge_candidate", "subject_id": lo, "target": hi,
            "evidence": why, "key": _pair_key(lo, hi)}


def _pair_key(a: str, b: str) -> str:
    return _key("dedup", "merge_candidate", *sorted((a, b)))


def _band_pairs(items: dict, touch: list, threshold: float) -> list:
    """窗口 touched × 全部在场条目的带内配对枚举（确定性：双方按名序）。

    返回 [(a, b, score)]，a∈touch、score ≥ threshold，按 (-score, a, b) 排序
    （并列先到先得与门① 同口径）。**逐圈隔离**：跨 scope 的对不枚举——同一
    句话在两个圈里是两条独立记忆（store.candidate_fp 的 scope 口径、门① 的
    scope_index 分区同源；gates 有跨圈泄漏事故史）。O(touched×条目数)——已知
    边界见模块 docstring（PairIndex 的倒排只服务 argmax，带枚举需要全量对）。
    """
    out = []
    for a in touch:
        body = items[a]["body"]
        scope_a = items[a].get("scope") or "global"
        for b in sorted(items):
            if b == a or (items[b].get("scope") or "global") != scope_a:
                continue
            s = similarity.ratio(body, items[b]["body"])
            if s >= threshold:
                out.append((a, b, s))
    out.sort(key=lambda p: (-p[2], p[0], p[1]))
    return out


def _job_consolidate(conn, root, rows: list, snap: dict) -> list:
    """深度整合提案（⑧ 机制层·§3 异步档「深度整合」）：门① 是会话内快整合，
    同一主语在全史被动作触及 ≥ _CONSOLIDATE_MIN 次 → 值得异步深化一轮。
    全史计数（不数窗口）→ chunk 切分无关；key = 主语 → 每主语至多一提案
    （再次达新高不重复提——深化不是增量活，重提属门① 的 UPDATE 流）。
    宇宙过滤与 distill 同口径：快照不在场的主语（已删/非条目主语）不计数
    ——全史计数只对在世条目出提案。"""
    items = _items_of(snap, root)
    per: dict[str, list[str]] = {}
    for _rid, _gate, action, _target, subject, _note in rows:
        if subject not in items:
            continue
        per.setdefault(subject, []).append(action)
    out = []
    for s in sorted(per):
        total = int(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate1' AND subject_id=?",
            (s,)).fetchone()[0] or 0)
        if total < _CONSOLIDATE_MIN:
            continue
        out.append({"kind": "deep-consolidate", "subject_id": s, "target": s,
                    "evidence": "events=%d window=%d actions=%s"
                                % (total, len(per[s]),
                                   ",".join(sorted(set(per[s])))[:120]),
                    "key": _key("consolidate", "deep-consolidate", s)})
    return out


def _job_dedup(conn, root, rows: list, snap: dict) -> list:
    """去重候选带（⑨ 四段流水线前两段·机制层）：第一段指纹精确档（fm.fp /
    candidate_fp 与门① 同口径，含 scope）；第二段零 LLM 相似带（阈值 = 门①
    的 MERGE_THRESHOLD，不另立第二份）。产出 merge_candidate 提案——裁决权
    在门④，dream 只把「对」摆上台面。"""
    items = _items_of(snap, root)
    touch = _touched(rows, items)
    if not touch:
        return []
    threshold = float(config.get(root.path, "MERGE_THRESHOLD",
                                 config.MERGE_THRESHOLD))
    out, seen = [], set()
    # 第一段：指纹精确档（含 scope 口径与门① 同源；链式展开同文组）
    by_fp: dict[str, list[str]] = {}
    for name in touch:
        it = items[name]
        fp = str(it["fm"].get("fp") or "") or store.candidate_fp(
            it.get("scope") or "global", it["body"], store.BODY_MAX)[0]
        by_fp.setdefault(fp, []).append(name)
    for fp in sorted(by_fp):
        names = sorted(by_fp[fp])
        for a, b in zip(names, names[1:]):
            k = _pair_key(a, b)
            if k in seen:
                continue
            seen.add(k)
            out.append(_pair(a, b, "exact-fp=%s" % fp[:16]))
    # 第二段：相似带（窗口 touched ∪ 稳定池；精确档已占的对不再重复提）
    for a, b, s in _band_pairs(items, touch, threshold):
        k = _pair_key(a, b)
        if k in seen:
            continue
        seen.add(k)
        out.append(_pair(a, b, "band=%.3f" % s))
    return out


def _job_cluster(conn, root, rows: list, snap: dict) -> list:
    """聚类提案（⑨ 第三段·零 LLM）：窗口 touched 集上的贪心单链聚类
    （ngram 特征，阈值低于 merge 带——候选带不是裁决）。簇 ≥2 出一个
    cluster 提案（成员 + 簇内最高凝聚度入 evidence）。只聚窗口内新条目——
    touched↔稳定池的带归 dedup 的对粒度提案，簇粒度不跨出窗口（欠采边界见
    模块 docstring）。"""
    items = _items_of(snap, root)
    touch = _touched(rows, items)
    if len(touch) < 2:
        return []
    pairs = [(a, b, s) for a, b, s in
             _band_pairs(items, touch, _DREAM_CLUSTER_THRESHOLD)
             if b in set(touch)]
    parent = {n: n for n in touch}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, _s in pairs:               # 分数序并入（并列由排序键钉死）
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups: dict[str, list[str]] = {}
    for n in touch:
        groups.setdefault(find(n), []).append(n)
    out = []
    for root_name in sorted(groups):
        members = sorted(groups[root_name])
        if len(members) < 2:
            continue
        # 凝聚度 = **本簇成员对**的最高分：pairs 在单链并入后两端必同簇，
        # 归簇过滤 find(a)==root_name 即足够（成员 ≥2 的簇必有 ≥1 条内部对，
        # max 不会空）——不能用全窗最大值冒充簇内凝聚度（评审修复：双簇窗口
        # 曾两簇 evidence 都写全窗最大值）。
        cohesion = max(s for a, _b, s in pairs if find(a) == root_name)
        target = ",".join(members)
        if len(target) > 200:
            continue   # 成员串超限：拦腰截断会截出残名（消费端无法对账），
                       # 整簇拒提——宁缺勿滥，与带枚举欠采同纪律。
        out.append({"kind": "cluster", "subject_id": members[0],
                    "target": target,
                    "evidence": "members=%d cohesion=%.3f"
                                % (len(members), cohesion),
                    "key": _key("cluster", "cluster", *members)})
    return out


def _job_distill(conn, root, rows: list, snap: dict) -> list:
    """技能蒸馏提案（⑬ 机制层·propose-only）：procedural 条目在全史被动作
    触及 ≥ _DREAM_DISTILL_MIN 次 → 值得蒸馏成 skill（触发边界/步骤挖掘与
    review inbox 属后续批，本批只出候选）。key = 主语 → 每主语至多一提案。"""
    items = _items_of(snap, root)
    per: dict[str, int] = {}
    for _rid, _gate, _action, _target, subject, _note in rows:
        it = items.get(subject)
        if it is None or it.get("type") != "procedural":
            continue
        per[subject] = per.get(subject, 0) + 1
    out = []
    for s in sorted(per):
        total = int(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate1' AND subject_id=?",
            (s,)).fetchone()[0] or 0)
        if total < _DREAM_DISTILL_MIN:
            continue
        out.append({"kind": "skill", "subject_id": s, "target": s,
                    "evidence": "occurrences=%d window=%d" % (total, per[s]),
                    "key": _key("distill", "skill", s)})
    return out


def _job_profile(conn, root, rows: list, snap: dict) -> list:
    """画像槽位提案（⑭ 机制层·propose-only）：门③ 增量（promote/demote/merge）
    逐主语 → profile 槽位提案；动作签名 = 全史 distinct action（chunk 切分
    无关）——签名变了才出新提案（同签名重放被幂等挡下）。人审生效（门③
    schema 填槽的提案通道）。"""
    per: dict[str, set] = {}
    for _rid, _gate, action, _target, subject, _note in rows:
        per.setdefault(subject, set()).add(action)
    out = []
    for s in sorted(per):
        acts = set(per[s])
        try:
            for (a,) in conn.execute(
                    "SELECT DISTINCT action FROM ledger_events "
                    "WHERE gate='gate3' AND subject_id=?", (s,)):
                acts.add(str(a or ""))
        except sqlite3.Error:
            # 全史签名查不了就退窗口签名——窗口签名偏窄，同主语后续会再出
            # **不同 key** 的提案（幂等不挡：这是多发不是欠采，重放窗口签名
            # 同 key 才被挡；人审面对同主语提案去重）。
            pass
        sig = ",".join(sorted(acts))
        out.append({"kind": "profile-slot", "subject_id": s, "target": s,
                    "evidence": "actions=%s" % sig[:160],
                    "key": _key("profile", "profile-slot", s, sig)})
    return out


_JOB_IMPL = {
    "consolidate": _job_consolidate,
    "dedup": _job_dedup,
    "cluster": _job_cluster,
    "distill": _job_distill,
    "profile": _job_profile,
}


# ── M9-G1-2 注册位：技能健康对账（skill-health）───────────────────────
#
# 注册位不是第六个静态作业：M3-G1-1 的契约面（tests/test_dream.py）把
# 「五作业 = JOBS 的五个名字」逐字钉死，静态并入即翻钉——注册制让未注册
# 进程保持五作业原面（GROUPS 逐文件子进程隔离，注册不跨进程泄漏），
# 注册后与五作业同权同纪律（due/run/lease/断点续跑全走既有主入口）。
# 生产接线（cli/serve 启动班前调 register_skill_health + due() 触发）属
# 后继批——cli.py 不在本项 files[]。

_SKILL_HEALTH_JOB = "skill-health"
# 门④ 全部动作做增量面（actions 空元组 = 该 gate 全部动作，_CONCERN 同款）：
# 复核门承载技能失效裁决与审计的账面（demote/archive 等带主语裁决行——
# skill_event 的 invalidate 信号来源面），也是 skill-stale 提案的人审归属门
# ——增量面窄是刻意的（_CONCERN 注同款纪律）。如实登记空档（2026-11-28
# 评审必改⑥）：verify 不触发本作业——全库复核零降级路径的 verify 落空主语
# （gates.py review_log(conn, "verify", "", …)），_consume 的 sel 过滤要求
# 主语非空（增量面下沿）——门④ 行「带主语才醒班」，选门④理由只对带主语
# 的裁决行成立。
_SKILL_HEALTH_CONCERN = ("gate4", ())


def _job_skill_health(conn, root, rows: list, snap: dict) -> list:
    """技能健康对账班（M9-G1-2·propose-only）：账本增量只是「何时醒」的钟
    （本实现不读 rows——对账本体是**状态驱动**的全量重算，重复醒来被幂等
    收敛）。对账单源 = skill_health.recompute（M9-G1-1 机制层：skill_event
    增量 → 滑动窗效用分 → 基线比对 → stale 判定 → skill_health 投影 diff，
    「只记账不裁决」）——conn 传入、事务边界归本班 chunk：投影行与提案、
    水位**同事务**提交，kill 回滚重做由投影幂等兜底（recompute 可重入安全
    ——其 docstring 明示「调用方若在 gate 班内调用（四门/dream 编排），锁由
    调用方持有」，本班正是那个编排位）。

    产出 = stale 技能的 skill-stale 提案（sunset 人审候选——M9-G1-1 已知
    边界「stale 的消费面属后继批」的队列落点；生效权在人审，dream 不碰
    skill md——零物理删除红线同源；只认每技能**最新窗**的 stale 行——
    旧窗 stale+末窗恢复不重提，瞬态 dip 不被技能级 key 占坑，
    2026-11-28 评审必改①）。key = 作业+kind+**技能**（技能级收敛
    ——2026-11-27 评审必改④：原 key 含 since/until，until 锚随日平移使
    stale 提案逐窗逐日重复入队且 done 行无清理；技能级 key 下一个技能至多
    一份提案在队/已裁，OR IGNORE 挡复发重提——复发证据走 skill_health.
    health() 读面，不靠队列堆窗）。**技能级 key = 终身一次性语义，消费面
    必须显式接住**（2026-11-27 评审第二轮④登记、第三轮④升格硬前置）：
    done/rejected 终态后同技能复发永不重提——人审拒绝即永久静默。接线批
    （stale 人审 sunset 消费面）落地的**硬前置（不得顺延）**：须实现
    **显式再武装口子**（人审拒绝后同技能复发可重提的路径，如消费面清除/
    翻新队列行）——未实现再武装口子的消费面不得接线（永久静默不是可接线
    形态），不得静默依赖队列堆窗或无界重扫。硬前置的守卫钉已立
    （2026-11-28 评审必改④）：bench 靶与唤醒面耦合两项在 tests/
    test_skill_health_registry.py TestWiringHardPrerequisites 可拦，再武装
    口子属消费面存在后的验收项。until 锚 = **当日末尾**（次日 00:00，
    paths.today() 日粒度取日）：同日内是常量——同日重放同窗序列，recompute
    幂等契约「同增量+同窗口序列」不破，kill 续跑与整跑同结果；锚当日
    00:00 的 off-by-one 已收口（半开窗 (D-7, D 00:00] 把当天产生的增量
    ——正是本班的对账对象——整窗排除，2026-11-27 评审必改①）。锚不可
    解析时原样下传（recompute fail-closed:until-unparseable → 本作业抛，
    水位原地）。对账没跑成（ok:False）→ 抛（run 的作业失败契约回滚本
    作业）——绝不带病推进水位把增量静默吞掉。"""
    from datetime import datetime, timedelta   # 惰性（仓库惯例，paths 同款）
    from . import skill_health   # 惰性（仓库惯例）：M9-G1-1 机制层
    today = paths.today()
    try:
        anchor = (datetime.fromisoformat(today)
                  + timedelta(days=1)).isoformat(timespec="seconds")
    except ValueError:
        anchor = today     # 不可解析锚原样下传——recompute fail-closed 收口
    rec = skill_health.recompute(root, conn=conn, until=anchor)
    if not rec.get("ok"):
        raise RuntimeError("skill-health-recompute:%s"
                           % str(rec.get("reason", ""))[:120])
    out: list = []
    # 提案只认每技能**最新窗**的 stale 行（2026-11-28 评审必改①）：rec["rows"]
    # 是全部有账窗的行，旧窗 stale 行若也出提案，一次瞬态 dip+恢复即被技能级
    # key 的 OR IGNORE 永久占坑——此后真衰减永不重提；且与 health().stale_now
    # 读面（按每技能最新窗判）语义互相矛盾。取每技能 (until, since) 最大行
    # （窗界串已归一、字典序=时刻序，health() 读面同款判据）再判 stale：
    # 末窗恢复 → 零提案，瞬态 dip 不再占坑，真衰减照常可提。
    latest: dict[str, dict] = {}
    for row in rec["rows"]:
        cur = latest.get(row["skill_id"])
        if cur is None or (row["until"], row["since"]) > (
                cur["until"], cur["since"]):
            latest[row["skill_id"]] = row
    for sid in sorted(latest):
        row = latest[sid]
        if not row["stale"]:
            continue
        out.append({"kind": "skill-stale", "subject_id": sid,
                    "target": row["until"],
                    "evidence": "utility=%.4f baseline=%.4f consecutive=%d"
                                % (row["utility"], row["baseline"],
                                   row["consecutive"]),
                    "key": _key("skill-health", "skill-stale", sid)})
    return out


def register_skill_health() -> dict:
    """把「技能健康对账」作业注册进本注册表（M9-G1-2；幂等）。

    重复注册零改动（already 旗如实回执）——注册一次后进程内即永久在册
    （JOBS 追加尾位，_select_jobs 的规范序纪律：作业次序是行为的一部分）。
    校验走 _CONCERN 契约面：gate/action 必须在 ledger.ACTIONS 枚举内——
    未知增量面宁拒注也不注册一个哑作业（名单进 JOBS 就是行为）。"""
    global JOBS
    if _SKILL_HEALTH_JOB in JOBS:
        return {"ok": True, "already": True, "jobs": list(JOBS)}
    from . import ledger   # 惰性（仓库惯例）：注册时校验才需要
    gate, actions = _SKILL_HEALTH_CONCERN
    if gate not in ledger.ACTIONS:
        return {"ok": False, "error": "unknown-gate", "gate": gate}
    bad = [a for a in actions if a not in ledger.ACTIONS[gate]]
    if bad:
        return {"ok": False, "error": "unknown-action", "unknown": bad}
    JOBS = JOBS + (_SKILL_HEALTH_JOB,)
    _CONCERN[_SKILL_HEALTH_JOB] = (gate, actions)
    _JOB_IMPL[_SKILL_HEALTH_JOB] = _job_skill_health
    return {"ok": True, "jobs": list(JOBS)}


# ── 队列消费原语（claim-once；㊼ 候选任务行 claim-once 的队列侧先声）──────

# 领班凭据的进程内序号（itertools.count 是 C 层原子自增）。**必须补**：
# paths.stamp_ms 的「毫秒+pid」在同进程两次快调里会撞（两次 claim 间隔 <1ms
# 即同 id）——撞了之后第二个领班的 SELECT（WHERE claim=? AND status='claimed'）
# 会把第一班的行当成自己的领走账读回来，claim-once 从机制层破产（评审实测：
# test_claim_complete_lifecycle 的 c2 顶回 c1 的 2 行）。序号保进程内唯一，
# 跨进程由 stamp_ms 里的 pid 分野。
_CLAIM_SEQ = None


def _new_claim_id() -> str:
    global _CLAIM_SEQ
    if _CLAIM_SEQ is None:
        import itertools
        _CLAIM_SEQ = itertools.count(1)
    return "%s-%06d" % (paths.stamp_ms(), next(_CLAIM_SEQ))


def claim(conn, job: str | None = None, limit: int = 16,
          claim_id: str | None = None) -> dict:
    """claim-once 领走提案：单条 UPDATE 原子圈行（pending → claimed），两个
    并发领班拿到的行集不相交（SQLite 语句级原子）；claim_id 缺省 = 毫秒时间
    戳+pid+进程内序号（见 _new_claim_id），显式传入的 claim_id **一经使用
    （含已 done）即拒绝**——回读 SELECT 按 claim 圈行，复用会读回他人领走
    的账（claim-once 从凭据侧破产），故先查后圈。`job` 可选过滤。只读连接
    上 UPDATE 会抛 → 由调用方契约保证可写连接（与 run 的 root.connect 同
    源）。锁语义豁免与异常契约（表缺席/SQLITE_BUSY 原样抛出）见模块
    docstring 已知边界。"""
    if conn is None:
        return {"ok": False, "reason": "no-ledger", "claim": "", "count": 0,
                "items": []}
    claim_id = claim_id or _new_claim_id()
    if conn.execute("SELECT 1 FROM dream_queue WHERE claim=? LIMIT 1",
                    (claim_id,)).fetchone():
        return {"ok": False, "reason": "claim-id-reused", "claim": claim_id,
                "count": 0, "items": []}
    # 参数序按 SQL 文本序排（SET 两个占位符在最前、子查询的过滤/limit 在后）
    params = [paths.now(), claim_id]
    cond = "status='pending'"
    if job:
        cond += " AND job=?"
        params.append(job)
    params.append(max(1, int(limit)))
    conn.execute("UPDATE dream_queue SET status='claimed', claimed_at=?, claim=? "
                 "WHERE rowid IN (SELECT rowid FROM dream_queue WHERE %s "
                 "ORDER BY rowid LIMIT ?)" % cond, params)
    rows = conn.execute(
        "SELECT key, job, kind, subject_id, target, evidence FROM dream_queue "
        "WHERE claim=? AND status='claimed'", (claim_id,)).fetchall()
    conn.commit()
    return {"ok": True, "claim": claim_id, "count": len(rows),
            "items": [dict(zip(("key", "job", "kind", "subject_id", "target",
                                "evidence"), r)) for r in rows]}


def complete(conn, claim_id: str) -> int:
    """消费完成回执：claimed → done（按 claim_id 整批）。返回行数。锁语义
    豁免与异常契约同 claim（模块 docstring 已知边界）。"""
    if conn is None or not claim_id:
        return 0
    cur = conn.execute("UPDATE dream_queue SET status='done' "
                       "WHERE claim=? AND status='claimed'", (claim_id,))
    conn.commit()
    return int(cur.rowcount or 0)


def stats(conn) -> dict:
    """队列观测（health/后续接线用）：每作业 status 计数 + 消费水位。

    只读、绝不抛：表缺席/查询失败按 0 行口径（与 ledger.gate_status 的
    fail-open 同纪律——观测面坏了不挡班）。
    """
    out = {"ok": True, "jobs": {}, "total": 0, "watermarks": watermarks(conn)}
    if conn is None:
        out["ok"] = False
        out["reason"] = "no-ledger"
        return out
    try:
        have = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name='dream_queue'").fetchone()
        if have is None:
            return out
        for r in conn.execute("SELECT job, status, count(*) FROM dream_queue "
                              "GROUP BY job, status"):
            job = out["jobs"].setdefault(str(r[0]), {})
            job[str(r[1])] = int(r[2] or 0)
            out["total"] += int(r[2] or 0)
    except sqlite3.Error as exc:
        out["ok"] = False
        out["reason"] = str(exc)[:120]
    return out
