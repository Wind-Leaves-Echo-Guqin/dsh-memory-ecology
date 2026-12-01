"""curriculum —— 盲区探测器 + 覆盖缺口课程生成（M7-G1-2，蓝图 §4㊼ 自动课程）。

蓝图 §4㊼（等级 B）：覆盖缺口驱动的课程：盲区探测器（零命中查询聚类/悬而
未决问题账/过期断言清单）→课程任务生成（⑱ 通道）→回访断言闭合；机制行：
盲区表由睡眠引擎维护；课程任务=候选任务行 claim-once。证明口径：
evals/curriculum（冻结盲区集→任务生成→补全后 gap 集召回提升，闭合率 ≥50%）
——冻结盲区集 v1 在 ``evals/corpora/curriculum/``（freeze_protocol §1，
manifest status=frozen + recipe_version 对账，漂移拒跑）。

两件事对齐证明口径的两半：
  · ``detect()``   盲区探测器：三源只读投影（每源独立、一源缺席其余照常）——
      1) **零命中查询聚类**：curriculum_query 尝试账里的查询逐条对**当前宇宙**
         复探（retrieve.search）——零命中判定不看历史结果，看现在：历史零命中
         后来被补全命中是常态，「回访断言闭合」正是靠这个可判定。零命中者按
         相似度带并查集成簇（阈值与 dream 聚类带同带 0.72——候选带不是裁决）；
         ≥ MIN_CLUSTER 成簇才算盲区（单发零命中是噪声，宁缺勿滥）。纯符号/
         kana 的 no-terms 伪零（retrieve 早退自证）不算零命中——那是查询形态
         问题，不是记忆覆盖缺口；
      2) **悬而未决账**：handoff.report 投影里未到终态（contracted/prepared/
         in-progress）的任务——立了契没结果就是没解决的账（handoff 四步是
         ⑱ 通道的账面真相，投影零并行存储）；
      3) **过期断言清单**：active 条目的 last_verified（缺位退 last_seen）
         早于 STALE_DAYS 窗口或缺失/不可解析——age 解析走 paths.days_between
         单源（门④ 同源语义：缺失按超期计，不猜第二份口径）。
  · ``generate()`` 课程任务生成：盲区 → 候选任务行落 dream_queue（job=
    "curriculum"），**claim-once 消费走 dream.claim/complete**——队列侧原语
    M3-G1-1 已落（dream.py「㊼ 候选任务行 claim-once 的队列侧先声」），本
    模块不重复造第二套领班。key 全内容派生（无时间戳）+ INSERT OR IGNORE
    ——同窗重放零新行（dream._emit 同款幂等纪律）。

propose-only 红线（同 dream）：本模块不写记忆条目、不写 rel、不写四门账
——唯一写面是私有尝试表 curriculum_query（record_query）与 dream_queue 候选
行（generate，持 proclock「gate」写者锁——与四门/dream 同一位写者排队，
单写入方不变量 2；被挡零写入退出）。生效权在消费方（领班经 dream.claim
领走后按 ⑱ 通道执行，回访断言的写入归消费方）。

已知边界（如实登记，接线随批）：
  · 零命中查询的**尝试写入点**（cli cmd_search / serve 检索路径调
    record_query）属后继接线批（cli.py/serve.py 不在本项 files[]）——当前
    生产检索路径还不落 curriculum_query 行，生产根上零命中源为空（fail-open：
    其余两源照常出盲区）；评测沙盒经 record_query 直接种入尝试账。
  · 盲区表的睡眠引擎维护接线（dream 作业/触发方调 detect）同属后继批——
    detect() 是纯读投影，睡眠引擎可直接调；generate() 是唯一的队列写面。
  · 阈值常量未开配置面（同 dream：开 eco.toml 键须 config._ALIASES 登记、
    与读取点同批——config.py 不在本项 files[]）。
  · 零命中复探是 O(去重查询数×检索)：探测器跑在睡眠档（请求路径外），不进
    热路径；尝试账无上限增长的长生命周期根，窗口/归档策略挂接线批登记
    （ledger.prune_hit 同款问题，先如实留账）。
"""
from __future__ import annotations

import sqlite3
import time

from . import dream, handoff, paths, proclock, retrieve, similarity

# ── 常量（配置面未开——见模块 docstring 已知边界）────────────────────

JOB = "curriculum"          # dream_queue.job 的课程命名空间（消费方 dream.claim(job=JOB)）
TASK_KIND = "curriculum-task"
STALE_DAYS = 90             # 过期断言窗口（天）：last_verified 早于今 90 天=过期
MIN_CLUSTER = 2             # 零命中查询成簇下限：单发零命中是噪声，不进盲区
CLUSTER_THRESHOLD = 0.72    # 查询聚类带（与 dream._DREAM_CLUSTER_THRESHOLD 同带——候选带不是裁决）
PROBE_LIMIT = 8             # 零命中复探窗口：空排名=零命中，8 名足够判定
_TASK_CAPS = (80, 200, 400)  # dream_queue 三列截断口径（dream._emit 同形——subject/target/evidence）

# curriculum 私有面（不是账——R4 纪律：账只有 ledger_events 一张）：
#   curriculum_query  查询尝试账（零命中盲区的原料）。只记尝试不记结果：
#                     零命中判定以 detect() 对当前宇宙的复探为准。
_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS curriculum_query(
        ts TEXT NOT NULL, query TEXT NOT NULL, session TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_curriculum_query_q ON curriculum_query(query)",
)


def ensure(conn) -> bool:
    """curriculum_query 建表（幂等）。失败返回 False：调用方如实报
    unavailable，绝不带病写（dream.ensure/kinds.ensure_claims 同款契约）。

    事务边界：表已在场零写入；真要补建时只在调用方不在事务内才 commit
    （kinds.ensure_claims 的 own 形态——调用方事务里的未提交工作不被本
    函数提前固化）。
    """
    if conn is None:
        return False
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='curriculum_query'").fetchone():
            return True
        own = not conn.in_transaction
        for stmt in _SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


def record_query(conn, query: str, session: str = "") -> dict:
    """记一条查询尝试（零命中盲区的原料；cli/serve 检索路径的写入挂点属
    后继接线批——模块 docstring 已知边界）。

    只记尝试不记结果：零命中判定以 detect() 对**当前宇宙**的复探为准，不
    信历史结果（历史零命中后来被补全命中是常态——闭合判定正是靠这个）。
    空查询不记（无词面可聚类）。fail-open：表建不上/写入失败返回 ok:False
    不抛——尝试账是遥测，坏了不许挡检索路径（dream.stats 观测面同纪律）；
    事务边界归调用方（ledger.log 同契约），record 自身不 commit。
    """
    q = str(query or "").strip()
    if not q:
        return {"ok": False, "reason": "empty-query"}
    if conn is None:
        return {"ok": False, "reason": "no-ledger"}
    if not ensure(conn):
        return {"ok": False, "reason": "unavailable"}
    try:
        conn.execute("INSERT INTO curriculum_query(ts, query, session) "
                     "VALUES (?,?,?)", (paths.now(), q, str(session or "")))
    except sqlite3.Error as exc:
        return {"ok": False, "reason": str(exc)[:120]}
    return {"ok": True, "query": q, "session": str(session or "")}


def _unique_queries(conn) -> tuple[list[dict], bool]:
    """尝试账 → 去重查询清单（按首次尝试序，确定性）。(清单, 账可用)。"""
    if conn is None:
        return [], False
    try:
        rows = conn.execute(
            "SELECT query, COUNT(*) AS n FROM curriculum_query "
            "GROUP BY query ORDER BY MIN(rowid)").fetchall()
    except sqlite3.Error:
        return [], False   # 表缺席/只读锁：零命中源缺席，其余两源照常（fail-open）
    return [{"query": str(r[0] or ""), "attempts": int(r[1] or 0)} for r in rows], True


def _cluster(queries: list[dict], threshold: float) -> list[list[dict]]:
    """零命中查询并查集聚类（相似度带 ≥ threshold 联通；确定性：成员按
    首次尝试序进并查集，簇内成员保持该序——同输入恒同输出）。

    O(n²) 对全量零命中查询：睡眠档量级（查询去重后数百以内）可承受；
    倒排优化挂 bench 批（dream._band_pairs 的带枚举同款已知边界）。
    """
    n = len(queries)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(n):
        for j in range(i + 1, n):
            if similarity.ratio(queries[i]["query"],
                                queries[j]["query"]) >= threshold:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)   # 小序号做根：簇序=首次尝试序
    groups: dict[int, list[dict]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(queries[i])
    # 簇间按首成员首次尝试序输出（dict 按 find 根序天然保序）
    return [g for _, g in sorted(groups.items(), key=lambda kv: kv[0])]


def _now_date(now: float) -> str:
    """now 纪元秒 → 本地日期串（paths.today() 同口径——门④ age 判定的
    newer 侧；显式 now 是测试缝，缺省 time.time()）。"""
    return time.strftime("%Y-%m-%d", time.localtime(now))


def detect(root, *, now: float | None = None, conn=None,
           stale_days: int = STALE_DAYS, min_cluster: int = MIN_CLUSTER,
           threshold: float = CLUSTER_THRESHOLD) -> dict:
    """盲区探测器：三源只读投影，返回盲区行清单 + 观测计数。

    - ``now``：显式时刻（纪元秒；测试缝——缺省当前时刻）。零命中复探与
      过期窗口共用同一时刻，相对年龄与墙钟无关（tests/test_coord 教训：
      判据不啃秒精度墙钟余量）。
    - ``conn``：显式账本连接（只读即可；睡眠引擎班内已持连接时复用），
      缺省 root.connect_ro()。curriculum_query 与 handoff 投影都走它。
    - 盲区行形：``{id, source, subject_id, label, probe, evidence}``——
      id 是确定性盲区身份（内容派生）；probe 仅零命中源携带（=簇代表查询，
      闭合复探用）；悬而未决/过期两源的闭合判定在协议/条目状态侧，不靠
      检索探针。行内另带私有键 ``_sig``（key 派生签名）与 ``_members``
      （零命中簇成员——评测/消费方对账用，不进队列列）。

    只读：本函数零写入（propose-only 红线）；读不动按缺席口径如实计数，
    不猜不编。

    连接账（2026-11-23 评审必改）：自开的 ``root.connect_ro()`` 走
    try/finally close（否则语句缓存把句柄钉到进程退出，Windows 上宿主
    的 rmtree 静默败（ignore_errors=True）——沙盒目录滞留，%TEMP% 实测 645
    个 eco-eval-run-* 残留；词面注：这里不写该调用的 ASCII 括号形态，
    test_core 红线钉子扫 src 是文本级，评审必改 2026-11-26 收裸调用面后
    注释示例同算命中）；显式传入的 ``conn`` 归调用方管，不动。
    **db-less 根**（paths.connect_ro 对不存在 eco.db 返回 None——新初始化
    未跑过门班的根恰是此形态，本模块 docstring 自述纯读投影可直接调）：
    None 不 close、按缺席口径计数（attempts/handoff 双 available=False，
    其余两源照常）——own_conn finally close 曾 AttributeError 崩掉整班
    （except 只兜 sqlite3.Error；2026-11-23 第4次评审必改①，probe 实测）。
    """
    now = time.time() if now is None else float(now)
    items = root.items()
    own_conn = conn is None
    if own_conn:
        conn = root.connect_ro()
    try:
        return _detect_inner(root, conn, items, now, stale_days,
                             min_cluster, threshold)
    finally:
        if own_conn and conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def _detect_inner(root, conn, items, now, stale_days,
                  min_cluster, threshold) -> dict:
    """detect 的探测体（连接账由 detect 管理——本函数不管连接生死）。"""
    out: list[dict] = []
    counts = {"attempts_rows": 0, "unique_queries": 0, "zero_hit_queries": 0,
              "zero_hit_singletons": 0, "clusters": 0, "no_terms_queries": 0,
              "open_tasks": 0, "stale": 0, "stale_unparseable": 0}

    # ── 源 1：零命中查询聚类 ────────────────────────────────────────
    uniq, attempts_ok = _unique_queries(conn)
    counts["unique_queries"] = len(uniq)
    counts["attempts_rows"] = sum(u["attempts"] for u in uniq)
    zero: list[dict] = []
    for u in uniq:
        q = u["query"].strip()
        if not q:
            continue
        meta: dict = {}
        hits = retrieve.search(items, q, limit=PROBE_LIMIT, meta=meta)
        if hits:
            continue
        if str(meta.get("reason") or "").startswith("no-terms"):
            # 纯符号/kana 伪零（retrieve no-terms 早退）：查询形态问题，
            # 不是记忆覆盖缺口——计数留观测，不进盲区。
            counts["no_terms_queries"] += 1
            continue
        zero.append({"query": q, "attempts": u["attempts"]})
    counts["zero_hit_queries"] = len(zero)
    for members in _cluster(zero, threshold):
        if len(members) < min_cluster:
            counts["zero_hit_singletons"] += len(members)
            continue
        counts["clusters"] += 1
        # 簇代表 = 尝试数最多的成员（max 并列取首个——首次尝试序，确定性）
        rep = max(members, key=lambda m: m["attempts"])["query"]
        sig = paths.fingerprint(*sorted(m["query"] for m in members))
        bs_id = "zhit-" + sig[:12]
        out.append({
            "id": bs_id, "source": "zero-hit", "subject_id": bs_id,
            "label": rep, "probe": rep,
            "evidence": ("queries=%d attempts=%d members=%s"
                         % (len(members), sum(m["attempts"] for m in members),
                            ";".join(m["query"] for m in members)))[:400],
            "_sig": sig, "_members": [m["query"] for m in members],
        })

    # ── 源 2：悬而未决账（⑱ handoff 投影，未到终态的任务）──────────
    handoff_available = conn is not None   # db-less 根：源 2 同缺席口径（真源
    try:                                    # 在 eco.db；handoff.report(None)
        tasks = handoff.report(conn)["tasks"]   # 空投影自身 fail-open）
    except Exception:   # noqa: BLE001 - 投影读不动按缺席口径（handoff.report 自身
        tasks = []      # 已 fail-open，这里兜的是 root 形异常——不猜不编）；
        # 缺席必须可见（源 1 attempts_available 同口径，2026-11-23 第2次评审
        # 必改①：整吞无可见位=零命中源缺席时三源实际只剩两源对调用方失明）：
        handoff_available = False
    for t in tasks:
        status = str(t.get("status") or "")
        if status == "closed" or not status:
            continue
        counts["open_tasks"] += 1
        task = str(t.get("task") or "")
        bs_id = ("otask-" + task)[:80]
        out.append({
            "id": bs_id, "source": "open-task", "subject_id": bs_id,
            "label": task, "probe": "",
            "evidence": ("status=%s from=%s summary=%s"
                         % (status, str(t.get("from_session") or ""),
                            str(t.get("summary") or "")))[:400],
            "_sig": paths.fingerprint(task), "_members": [],
        })

    # ── 源 3：过期断言清单（active 条目 last_verified 超窗）─────────
    newer = _now_date(now)
    for it in items:
        fm = it.get("fm") or {}
        if (it.get("status") or "active") != "active":
            continue
        if (fm.get("fate") or "") in ("superseded", "archived"):
            continue
        verified = (fm.get("last_verified") or fm.get("last_seen")
                    or fm.get("created") or "")
        age = paths.days_between(str(verified), newer)
        if age is None or age > stale_days:
            # age None（缺失/不可解析）与门④ 同口径按超期计——不猜第二份
            stale_name = str(it.get("name") or "")
            counts["stale"] += 1
            if age is None:
                counts["stale_unparseable"] += 1
            bs_id = ("stale-" + stale_name)[:80]
            out.append({
                "id": bs_id, "source": "stale", "subject_id": bs_id,
                "label": stale_name, "probe": "",
                "evidence": ("last_verified=%s age=%s threshold=%dd"
                             % (str(verified) or "(缺失)",
                                "不可解析" if age is None else "%.0fd" % age,
                                stale_days))[:400],
                "_sig": paths.fingerprint(stale_name, str(verified)),
                "_members": [],
            })

    out.sort(key=lambda b: (b["source"], b["id"]))   # 确定性输出序
    return {"ok": True, "now": now, "attempts_available": attempts_ok,
            "handoff_available": handoff_available,
            "blindspots": out, "counts": counts}


def _task_key(bs: dict) -> str:
    """候选任务行身份（全内容派生，无时间戳——同窗重放同 key，OR IGNORE
    幂等；dream._key 同口径）：课程前缀 + 盲区身份 + 内容签名。过期断言的
    签名带 last_verified（回访刷新后同条目再过期会出新任务而非复用旧行）。"""
    return paths.fingerprint(JOB, TASK_KIND, bs["id"], bs["_sig"])


def generate(root, *, limit: int | None = None, now: float | None = None) -> dict:
    """盲区 → 候选任务行（dream_queue，job="curriculum"；propose-only）。

    每个盲区一行：kind=TASK_KIND、subject_id=盲区 id、target=label、
    evidence=证据摘要（截断口径 dream._emit 同形 80/200/400）。幂等：key
    全内容派生 + INSERT OR IGNORE，同窗重放零新行——返回的 emitted 只计
    **实插**行数（被幂等挡下的不计）。``limit`` 缺省 None=全量；给值时按
    detect 的确定性输出序取前 limit 行。

    **写者锁**：与四门/dream 同一位写者排队（单写入方不变量 2）——持
    proclock「gate」锁入班，被挡（另一写者在场）→ {ok:false, locked:true,
    holder}，**零写入**退出（dream.run 同款载荷与纪律）；探测（纯读）在
    锁外先行，被挡班的探测结果不入队。propose-only 红线（同 dream）：不写
    记忆条目、不写 rel、不写四门账；生效权在消费方（dream.claim 领走 →
    ⑱ 通道执行 → 回访断言闭合）。dream 表建不上返回 ok:False 不带病写
    （dream.ensure 同款契约，ensure 在锁内——dream.run 同序）。
    """
    rep = detect(root, now=now)
    rows = list(rep["blindspots"])
    if limit is not None:
        rows = rows[:max(0, int(limit))]
    empty = {"detected": len(rep["blindspots"]), "emitted": 0,
             "counts": rep["counts"]}
    if getattr(root, "readonly", False):
        return {**empty, "ok": False, "reason": "readonly-root"}
    lock = proclock.acquire(root.path, "gate")
    if not lock.get("ok"):
        return {**empty, "ok": False, "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress"}
    try:
        conn = root.connect()
        try:
            if not dream.ensure(conn):
                return {**empty, "ok": False, "reason": "dream-unavailable"}
            emitted = 0
            for bs in rows:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO dream_queue(key, job, kind, "
                    "subject_id, target, evidence, status, created_at) "
                    "VALUES (?,?,?,?,?,?,'pending',?)",
                    (_task_key(bs), JOB, TASK_KIND,
                     str(bs["subject_id"])[:_TASK_CAPS[0]],
                     str(bs["label"])[:_TASK_CAPS[1]],
                     str(bs["evidence"])[:_TASK_CAPS[2]], paths.now()))
                emitted += int(cur.rowcount or 0)
            pending = int(conn.execute(
                "SELECT COUNT(*) FROM dream_queue WHERE job=? "
                "AND status='pending'", (JOB,)).fetchone()[0] or 0)
            conn.commit()
        finally:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    finally:
        proclock.release(root.path, "gate")
    return {"ok": True, "detected": len(rep["blindspots"]), "emitted": emitted,
            "pending": pending, "rows": [{k: b[k] for k in
                                          ("id", "source", "subject_id", "label",
                                           "probe", "evidence")} for b in rows],
            "counts": rep["counts"]}
