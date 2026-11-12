"""ledger —— 账本（eco.db）单写入层：四门账 + 注入账 + 成本账。

设计取舍：
  - **一张表一列趋势，不做通用 KV**。因为 GUI 要按 `action` 聚合算"最后一次真实动作"，
    通用 KV 会让每个视图自己写一遍聚合（正是"双口径漂移"的来源）。
  - **`idle` 与真实动作分开统计**：旧项目的病就是 `quota_log` 246 行 idle 把 52 行
    extrude 淹了，导致"门在跑"看起来像"门在工作"。`effective()` 只数真实动作。
  - 每张门表都有 `gate` 概念：本实现用表名承载（gate_log/quota_log/distill_log/review_log），
    保持与既有库同名，便于迁移与 GUI 复用。

**只读打开**走 `paths.connect_ro`（mode=ro），GUI 与体检绝不升级为写锁。
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from . import config as _config, paths

GATES = {
    "gate1": {"table": "gate_log", "name": "门① 写入整合",
              "effective": ("ADD", "UPDATE", "SUPERSEDE", "MERGE", "EXTRUDE", "REFER"),
              "label": "ADD"},
    "gate2": {"table": "quota_log", "name": "门② 配额巩固",
              "effective": ("promote", "extrude", "extrude-manual", "rollback"),
              "label": "promote"},
    "gate3": {"table": "distill_log", "name": "门③ 画像蒸馏",
              "effective": ("promote", "demote", "merge"),
              "label": "promote"},
    "gate4": {"table": "review_log", "name": "门④ 复核降级",
              "effective": ("demote", "archive", "merge_candidate", "verify"),
              "label": "demote"},
}

_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS gate_log(
        ts TEXT, fingerprint TEXT, action TEXT, target TEXT, note TEXT)""",
    """CREATE TABLE IF NOT EXISTS quota_log(
        ts TEXT, action TEXT, slug TEXT, l1_preview TEXT, reason TEXT)""",
    """CREATE TABLE IF NOT EXISTS distill_log(
        ts TEXT, action TEXT, target TEXT, note TEXT)""",
    """CREATE TABLE IF NOT EXISTS review_log(
        ts TEXT, action TEXT, slug TEXT, reason TEXT)""",
    """CREATE TABLE IF NOT EXISTS inject_event(
        ts TEXT, session TEXT, source TEXT, form TEXT, items INTEGER,
        chars INTEGER, ids TEXT, tokens INTEGER)""",
    """CREATE TABLE IF NOT EXISTS hit(
        ts TEXT, id TEXT, kind TEXT, query TEXT)""",
    """CREATE TABLE IF NOT EXISTS candidate(
        fp TEXT PRIMARY KEY, id TEXT, kind TEXT, scope TEXT,
        text TEXT, session TEXT, first_seen TEXT)""",
    """CREATE TABLE IF NOT EXISTS event(
        ts TEXT, kind TEXT, target TEXT, detail TEXT)""",
    """CREATE TABLE IF NOT EXISTS pack(
        id TEXT PRIMARY KEY, version TEXT, kind TEXT, mode TEXT,
        enabled INTEGER, hash TEXT, provenance TEXT, path TEXT,
        installed_at TEXT, updated_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS cost(
        ts TEXT, session TEXT, tools_schema INTEGER, system_prompt INTEGER,
        catalog INTEGER, injected_msgs INTEGER, injected_chars INTEGER,
        eco_msgs INTEGER, eco_chars INTEGER)""",
    # 多生态圈（设计文档 §6）：跨圈命中账。routed 圈的会话里命中了另一圈
    # （挂载圈）的条目 → 一行。append-only，无淘汰——它是"驯化晋升"与
    # 宇宙泡"泡间桥接"的唯一数据源。
    """CREATE TABLE IF NOT EXISTS circle_hit(
        ts TEXT, routed TEXT, scope TEXT, id TEXT, via TEXT)""",
]

_INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_hit_id ON hit(id)",
    "CREATE INDEX IF NOT EXISTS ix_hit_ts ON hit(ts)",
    "CREATE INDEX IF NOT EXISTS ix_inject_ts ON inject_event(ts)",
    "CREATE INDEX IF NOT EXISTS ix_event_ts ON event(ts)",
]

# hit 汇总表（v3.4.2 · 热点 hit_stats_groupby_growth）：目录排序/检索加权/四门的
# "使用证据"都要 id→(次数, 最近时间)，旧实现每次读命令对 hit 全表 GROUP BY——
# hit 180 天才 prune 且无自动调度（无界增长），20 万行实测 585ms/次、每次
# search/catalog/circles/materialize 都交一遍。汇总表由**触发器**增量维护：
# 触发器活在库文件里，任何进程（含旧版代码）写 hit 都会同步，读路径从
# O(hit 行数) 降到 O(条目数)（几百行，<1ms）。口径与
# `SELECT id, count(*), max(ts) FROM hit GROUP BY id` 严格一致。
_HIT_AGG_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS hit_agg(
        id TEXT PRIMARY KEY, hits INTEGER NOT NULL, max_ts TEXT NOT NULL)""",
    # 插入：先 UPDATE（行已在 → 计数 +1、max_ts 取水位），再 INSERT OR IGNORE
    # （行不在 → 落 1）。不用 UPSERT：触发器内的 UPSERT 要 SQLite ≥3.35，老库
    # 系统 sqlite 可能更老——与 _migrate 的"向前兼容"同一口味。
    """CREATE TRIGGER IF NOT EXISTS hit_agg_ins AFTER INSERT ON hit BEGIN
        UPDATE hit_agg SET hits = hits + 1, max_ts = max(max_ts, new.ts)
          WHERE id = new.id;
        INSERT OR IGNORE INTO hit_agg(id, hits, max_ts) VALUES (new.id, 1, new.ts);
    END""",
    # 删除：计数 -1，归零即删汇总行——hit_agg 严格等于"对活行 GROUP BY"，
    # 不积死 id。prune_hit 只删最旧行，永远碰不到某 id 的最新行 → max_ts 不陈旧。
    """CREATE TRIGGER IF NOT EXISTS hit_agg_del AFTER DELETE ON hit BEGIN
        UPDATE hit_agg SET hits = hits - 1 WHERE id = old.id;
        DELETE FROM hit_agg WHERE id = old.id AND hits <= 0;
    END""",
]


def _migrate(conn) -> None:
    """给已有库补列（**向前兼容**：老库不能因为加了一列就打不开）。

    只做 `ALTER TABLE ADD COLUMN`（可加不可删、不动既有数据）；失败即忽略——
    补列失败最多是"新字段读不到"，不该让整个账本变成不可用。
    """
    want = {
        "cost": [("eco_msgs", "INTEGER"), ("eco_chars", "INTEGER")],
        "inject_event": [("tokens", "INTEGER")],
    }
    for table, cols in want.items():
        try:
            have = {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}
        except sqlite3.Error:
            continue
        if not have:
            continue
        for name, typ in cols:
            if name in have:
                continue
            try:
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, typ))
            except sqlite3.Error:
                pass


def _ensure_hit_agg(conn) -> None:
    """建 hit_agg + 触发器 + 一次性回填（幂等；建不成不挡写——读侧退回全表聚合）。

    建表/触发器/回填必须**同事务**：触发器生效到回填完成之间，其它进程写 hit
    会被回填的 GROUP BY 重复计数（本包就是多进程并发设计——proclock/WAL）。
    老库第一次走写路径时补建（一次性 O(hit 行数)，正是旧读路径那一次的价钱）。
    """
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name='hit_agg'").fetchone():
        return
    own = not conn.in_transaction
    try:
        if own:
            conn.execute("BEGIN IMMEDIATE")
        for stmt in _HIT_AGG_SCHEMA:
            conn.execute(stmt)
        conn.execute("INSERT INTO hit_agg(id, hits, max_ts) "
                     "SELECT id, count(*), max(ts) FROM hit GROUP BY id")
        if own:
            conn.commit()
    except sqlite3.Error:
        if own:
            if conn.in_transaction:
                conn.rollback()
        else:
            # 不在自己开的事务里就不能吞：半建的表/触发器还挂在调用方的事务里，
            # 吞掉等于让调用方把半成品 commit 进去。当前唯一调用点 open_rw
            # 调本函数时不在事务内（own=True），这条是为潜伏形态上锁。
            raise


def open_rw(db: Path) -> sqlite3.Connection:
    """**唯一写入口**。建表 + 索引幂等 + 向前迁移。"""
    conn = paths.connect(db)
    for stmt in _SCHEMA:
        conn.execute(stmt)
    for stmt in _INDEXES:
        conn.execute(stmt)
    _migrate(conn)
    _ensure_hit_agg(conn)
    conn.commit()
    return conn


def open_ro(db: Path):
    """只读打开（GUI/体检/自检）。库不存在返回 None，绝不创建。"""
    conn = paths.connect_ro(db)
    if conn is None:
        return None
    try:
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        pass
    return conn


# 写行计划缓存（v3.4.2 热点 ledger_log_pragma_per_row）。旧实现每插一行先
# PRAGMA table_info 查列名——门① 每候选 1-2 行 gate_log、门④ 每条目一行，
# 500 候选一轮 ≈500+ 次 PRAGMA。schema 只在 open_rw 的建表/_migrate 时变，
# 而那都在本连接首次写行之前，所以同一连接内列名不变，按连接查一次即够；
# 二轮把剩下的每行纯 Python 开销也收掉——行键过滤（列表推导）与 INSERT 串
# 现拼（两次 join + 一次 %）都只取决于 (连接, 表, 行键集)，而真实调用方
# （gate_log/quota_log/…/cli 落账）的行键集是常量，于是连 SQL 带取值器一起
# 按行键元组缓存，每行只剩两次 dict 查 + 一次 C 层 itemgetter 取值 + execute。
# 实测（1e3 行/批取中位，本机）：0.0109（逐行 PRAGMA）→ 0.0046（仅列名缓存）
# → 0.0037 ms/行；同口径结构下界 = 预拼 SQL 裸 execute 0.0013 + bench 行构造
# 0.0017 ≈ 0.003 ms/行，已贴近。
# 键必须是连接而不是表名：同进程会同时开多个库（生产根/沙盒/测试），同名表
# 的 schema 可以不同（老库 _migrate 前的形态）。sqlite3.Connection 是 C 类型：
# 不能挂属性、也不支持弱引用（实测），所以用 id(conn) 作键、值里**强引用连接**
# 把 id 钉住——对象活着 id 就不会复用，杜绝旧连接的缓存串到新连接上。
# 上限 64 设防长驻进程无界增长；超限整体清空（下次 miss 多查一次 PRAGMA，
# 只慢不对）。线程安全同 paths._TS_MEMO 口径：GIL 下 dict 读写原子，最坏是
# 重复算一次；cursor 按连接缓存一个由 log 独占（Connection.execute 每次现建
# Cursor 对象，复用省掉这笔；log 只写不取，与调用方的读游标互不干扰）。
# 「同一连接不存在并发写线程」这条不变式**两层钉死**：①设计层——单写入方
# （__init__.py 不变量 2：一个根同时只有一个写者，进程内写路径都在同一线程
# 顺序调 log）；②机制层——sqlite3.connect 默认 check_same_thread=True，跨线程
# 用连接直接 ProgrammingError（paths.connect 未放宽此项），进程间并发由
# WAL/busy_timeout/proclock 承担。若未来要在多线程共享同一连接，必须先把
# 本缓存的独占 cursor 改成线程局部并重审这条注释，不得静默依赖。
_LOG_PLAN: dict = {}
_LOG_PLAN_LIMIT = 64

# log/PRAGMA 的表名以 %s 拼进 SQL（ledger.py 写行与列名探测两处）——**白名单
# 口径**：只放行本包写路径实际使用的形态（小写蛇形标识符）。表名只来自本模块
# 与调用方的字面量，这道闸把拼接注入面钉死；校验只在 (连接,表) 缓存 miss 时
# 做一次，热路径零成本。
_TABLE_NAME_RE = re.compile(r"^[a-z_][a-z0-9_]*$")


def log(conn, table: str, row: dict) -> None:
    """按表名写一行（列名即 dict 键）。缺列用空串补齐——**永不因为字段演进丢行**。

    列名/INSERT 串/取值器走连接级缓存（见 _LOG_PLAN 注，v3.4.2 热点
    ledger_log_pragma_per_row）：schema 只会在 open_rw 的建表/_migrate 时变，
    而那都在本连接首次写行之前，缓存不会陈旧（跨进程补列只影响别的进程的
    连接，本进程的行键本就不含新列）。
    """
    entry = _LOG_PLAN.get(id(conn))
    if entry is None or entry[0] is not conn:
        if len(_LOG_PLAN) >= _LOG_PLAN_LIMIT:
            _LOG_PLAN.clear()
        entry = _LOG_PLAN[id(conn)] = (conn, conn.cursor(), {})
    tables = entry[2]
    tp = tables.get(table)
    if tp is None:
        if not _TABLE_NAME_RE.match(table):
            raise ValueError("ledger.log: 表名 %r 不在 ^[a-z_][a-z0-9_]*$ 白名单口径内"
                             "（表名以 %%s 拼进 SQL，只放行小写蛇形字面量）" % (table,))
        # PRAGMA 一次/连接/表；空列（表不存在）不入缓存——表随后被建出来时，
        # 下次照常查得到列名（round-1 行为检查 5 钉住这条）。
        cols = [r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)]
        tp = (cols, {})
        if cols:
            tables[table] = tp
    cols, plans = tp
    kt = tuple(row)
    plan = plans.get(kt)
    if plan is None:
        known = tuple(k for k in kt if k in cols)
        if not known:
            # 缺列用空串补齐（契约原文）；表不存在时 cols 为空 → 下一行
            # known[0] 处 IndexError，与逐行 PRAGMA 版同一位置同一异常。
            kt = known = tuple(cols[:1])
            row = {known[0]: ""}
        sql = "INSERT INTO %s(%s) VALUES (%s)" % (
            table, ",".join(known), ",".join("?" * len(known)))
        plan = (sql, None, known)
        if len(known) > 1:
            # 惰性 import（仓库惯例，见 paths.fingerprint）：itemgetter 只在
            # 建计划时用一次；多列时 C 层一次取整行值，快过逐键列表推导。
            from operator import itemgetter
            plan = (sql, itemgetter(*known), known)
        plans[kt] = plan
    sql, getter, known = plan
    entry[1].execute(sql, getter(row) if getter is not None
                     else [row[k] for k in known])


def gate_log(conn, action: str, target: str, note: str = "") -> None:
    log(conn, "gate_log", {
        "ts": paths.now(),
        "fingerprint": paths.fingerprint(action, target)[:40],
        "action": action, "target": target, "note": note[:500],
    })


def quota_log(conn, action: str, slug: str = "", preview: str = "", reason: str = "") -> None:
    log(conn, "quota_log", {
        "ts": paths.now(), "action": action, "slug": slug,
        "l1_preview": preview[:80], "reason": reason[:400],
    })


def distill_log(conn, action: str, target: str = "", note: str = "") -> None:
    log(conn, "distill_log", {"ts": paths.now(), "action": action,
                              "target": target, "note": note[:400]})


def review_log(conn, action: str, slug: str = "", reason: str = "") -> None:
    log(conn, "review_log", {"ts": paths.now(), "action": action,
                             "slug": slug, "reason": reason[:400]})


def event(conn, kind: str, target: str = "", detail: str = "") -> None:
    log(conn, "event", {"ts": paths.now(), "kind": kind,
                        "target": target, "detail": detail[:500]})


def circle_hit_log(conn, routed: str, scope: str, ids: list, via: str) -> int:
    """跨圈命中落账（设计文档 §6）。`ids` 上限 20 行/次——search 的 limit
    本来就 ≤20，这里再兜一层底。**只增不改**。返回写入行数。"""
    if conn is None or not ids:
        return 0
    n = 0
    for i in ids[:20]:
        log(conn, "circle_hit", {
            "ts": paths.now(), "routed": str(routed or "")[:40],
            "scope": str(scope or "")[:40], "id": str(i)[:80],
            "via": str(via or "")[:16]})
        n += 1
    return n


def last_event(conn, kind: str) -> dict | None:
    """最近一条指定 kind 的 event（health 报「上次被锁挡」用）。

    **只读、绝不抛**：账本打不开/表不存在 → None（health 对 None 就是不报，
    与 hit_stats 的口径一致）。没有匹配行也返回 None。
    """
    if conn is None:
        return None
    try:
        rows = conn.execute(
            "SELECT ts, target, detail FROM event WHERE kind=? "
            "ORDER BY ts DESC LIMIT 1", (kind,)).fetchall()
    except Exception:  # noqa: BLE001 - sqlite3.Error 及任何库级异常
        return None
    if not rows:
        return None
    ts, target, detail = rows[0]
    return {"ts": str(ts or ""), "target": str(target or ""),
            "detail": str(detail or "")}


# ── 读侧：四门实况（GUI G2 的唯一数据源）─────────────────────────────

def gate_status(conn, stale_days: float | None = None) -> dict:
    """每门：累计有效动作 / 最后一次真实动作 / 距今天数 / 是否空转。

    **判据写在代码里，不写进文档**（C6）：`effective == 0` 或 `age > stale_days`
    → `dead=True`。GUI 只负责把它画成红色。
    """
    if stale_days is None:
        stale_days = _config.effective_gate_stale_days()
    out = {"gates": [], "stale_days": stale_days, "dead_count": 0}
    if conn is None:
        for key, spec in GATES.items():
            out["gates"].append({
                "gate": key, "name": spec["name"], "total": 0, "effective": 0,
                "expected_count": 0, "last_action": "", "last_ts": "", "age_days": None,
                "dead": True, "kind": "dead",
                "reason": "账本不可读（库不存在或只读打开失败）",
                "expect": spec["label"],
            })
            out["dead_count"] += 1
        return out
    for key, spec in GATES.items():
        table = spec["table"]
        try:
            total = conn.execute("SELECT count(*) FROM %s" % table).fetchone()[0]
        except sqlite3.Error:
            total = 0
        marks = ",".join("?" * len(spec["effective"]))
        eff, last_ts, last_action = 0, "", ""
        try:
            row = conn.execute(
                "SELECT count(*), max(ts) FROM %s WHERE action IN (%s)" % (table, marks),
                list(spec["effective"])).fetchone()
            eff = int(row[0] or 0)
            last_ts = row[1] or ""
            if last_ts:
                row2 = conn.execute(
                    "SELECT action FROM %s WHERE action IN (%s) ORDER BY ts DESC LIMIT 1"
                    % (table, marks), list(spec["effective"])).fetchone()
                last_action = (row2[0] if row2 else "") or ""
        except sqlite3.Error:
            pass
        age = paths.days_between(last_ts) if last_ts else None
        # **期望动作的计数**：门② 的真正判据不是"有没有动作"，而是"有没有成功提升过条目"。
        # 旧库的真实形态是 52 次挤出 / 0 次提升 —— L1 是个净流出系统；只看 effective>0
        # 会把这种"一直在挤出、从来没提升"的病态判成健康。
        label = spec["label"]
        try:
            expect_n = int(conn.execute(
                "SELECT count(*) FROM %s WHERE action=?" % table, (label,)).fetchone()[0] or 0)
        except sqlite3.Error:
            expect_n = 0
        dead = eff == 0 or age is None or age > stale_days or expect_n == 0
        # **两级红灯**（A2A G2 的硬要求）：两种红的处置完全不同，不能混成一句话。
        #   idle-spin = 账本有行但全是 idle/自检 → **进程活着、没产出**（查判据/输入）
        #   dead      = 一行都没有 → **根本没跑**（查调度/进程）
        kind = "ok"
        reason = ""
        if eff == 0:
            kind = "idle-spin" if total > 0 else "dead"
            reason = ("进程在跑但从未产出有效动作（账本 %d 行全是心跳/自检）" % total
                      if total > 0 else "账本里一行都没有——这一门从未运行过")
        elif expect_n == 0:
            # 有动作但**从来没有过期望的那一种**（门②的 promote / 门③的 promote）
            kind = "starved"
            reason = ("有动作（%d 条）但从未成功 %s —— 动作类型分布不对称，"
                      "多半是判据在真实数据下不可满足" % (eff, label))
        elif age is None:
            kind = "dead"
            reason = "最后一次动作时间不可解析"
        elif age > stale_days:
            kind = "stale"
            reason = "最后有效动作距今 %.1f 天（阈值 %.0f）" % (age, stale_days)
        out["gates"].append({
            "gate": key, "name": spec["name"], "total": total, "effective": eff,
            "expected_count": expect_n, "last_action": last_action, "last_ts": last_ts,
            "age_days": None if age is None else round(age, 2),
            "dead": bool(dead), "kind": kind, "reason": reason,
            "expect": label,
        })
        if dead:
            out["dead_count"] += 1
    return out


def action_counts(conn, table: str) -> dict:
    """action → 计数（旧项目的 `idle` 淹没问题在 GUI 侧用 effective 过滤解决）。"""
    if conn is None:
        return {}
    try:
        return {r[0]: int(r[1]) for r in
                conn.execute("SELECT action, count(*) FROM %s GROUP BY action" % table)}
    except sqlite3.Error:
        return {}


# ── 读侧：注入观测（G3）──────────────────────────────────────────────

def inject_summary(conn, limit_days: float = 14.0) -> dict:
    """按 source 聚合注入：条数/字符/token；再算 dead_rate 与 reload_rate。

    两个反馈量的定义（写死在代码里，避免各处口径漂移）：
      - `dead_rate`  = 注入过的 id 里，之后从未被 `hit` 或 `load` 命中的比例
      - `reload_rate`= 注入过的 id 里，之后**又被 load/search 拉回**的比例
    两个比例的**分母只统计最近 limit_days 天的注入**（ts 水位；与输出里
    `window_days` 一致）——inject_event 只增不删，ids 全表逐行 split 会随
    账本无界爬升（GUI 健康面板轮询的就是这条，v3.4.2 热点
    health_double_read_detail）。limit_days 传 0/None 关水位（全量口径）。
    """
    out = {"sources": [], "total_events": 0, "dead_rate": None, "reload_rate": None,
           "window_days": limit_days, "recent": []}
    if conn is None:
        return out
    try:
        rows = conn.execute(
            "SELECT source, count(*), sum(chars), sum(items), sum(coalesce(tokens,0)) "
            "FROM inject_event GROUP BY source ORDER BY 2 DESC").fetchall()
    except sqlite3.Error:
        return out
    for r in rows:
        out["sources"].append({
            "source": r[0] or "unknown", "events": int(r[1] or 0),
            "chars": int(r[2] or 0), "items": int(r[3] or 0),
            "tokens": int(r[4] or 0),
            "avg_chars": round((r[2] or 0) / max(1, r[1] or 1), 1),
        })
        out["total_events"] += int(r[1] or 0)
    ids, hits = set(), set()
    try:
        # ts 是本地 ISO 秒级串（paths.now 口径），字典序即时间序；水位在
        # Python 侧算好再下发——sqlite 的 datetime('now') 是 UTC，与本地时
        # 间戳错一个时区。
        if limit_days:
            from datetime import datetime, timedelta
            watermark = (datetime.now() - timedelta(days=limit_days)).isoformat(
                timespec="seconds")
            cur = conn.execute("SELECT ids FROM inject_event "
                               "WHERE ids IS NOT NULL AND ts >= ?", (watermark,))
        else:
            cur = conn.execute("SELECT ids FROM inject_event WHERE ids IS NOT NULL")
        for (blob,) in cur:
            for i in str(blob or "").split(","):
                i = i.strip()
                if i:
                    ids.add(i)
        # hit 侧读汇总表 hit_agg（触发器维护，口径与回退同 retrieve.hit_stats）：
        # DISTINCT 全表扫随 hit 行数爬升（180 天无 prune），汇总表只有条目数行。
        try:
            hit_rows = conn.execute("SELECT id FROM hit_agg")
        except sqlite3.Error:
            hit_rows = conn.execute("SELECT DISTINCT id FROM hit")
        for (i,) in hit_rows:
            hits.add(i)
    except sqlite3.Error:
        pass
    if ids:
        out["dead_rate"] = round(len(ids - hits) / len(ids), 4)
        out["reload_rate"] = round(len(ids & hits) / len(ids), 4)
    try:
        for r in conn.execute(
                "SELECT ts, source, form, items, chars FROM inject_event "
                "ORDER BY ts DESC LIMIT 30"):
            out["recent"].append({"ts": r[0], "source": r[1], "form": r[2],
                                  "items": r[3], "chars": r[4]})
    except sqlite3.Error:
        pass
    return out


def cost_summary(conn, limit: int = 10) -> dict:
    """最近 N 次成本快照（G6 与 tools/measure.py 共读同一批行）。

    同时给出**全量**与**本插件（eco_）**两套数：
      · 全量 = 这个会话里所有注入源（time-context / skill-catalog / subagent …）
      · eco_ = 只有本插件自己的注入
    KPI（≤3 条 / ≤1,200 字符）**只对 eco_ 成立**——把所有来源都算进 KPI 会让
    "超标"变成常态误报，告警一响就没人看了。
    """
    out = {"rows": [], "eco_legacy_rows": 0}
    if conn is None:
        return out
    cols = [r[1] for r in conn.execute("PRAGMA table_info(cost)")]
    has_split = "eco_msgs" in cols and "eco_chars" in cols
    if not has_split:
        out["eco_legacy_rows"] = 1
    try:
        for r in conn.execute(
                "SELECT ts, session, tools_schema, system_prompt, catalog, "
                "injected_msgs, injected_chars"
                + (", eco_msgs, eco_chars" if has_split else ", NULL, NULL")
                + " FROM cost ORDER BY ts DESC LIMIT ?", (limit,)):
            out["rows"].append(dict(zip(
                ("ts", "session", "tools_schema", "system_prompt", "catalog",
                 "injected_msgs", "injected_chars", "eco_msgs", "eco_chars"), tuple(r))))
    except sqlite3.Error:
        pass
    return out


def prune_hit(conn, keep_days: int = 180) -> int:
    """`hit` 表归档：删掉超过 keep_days 的行。

    **这不是"物理删除记忆"**（红线 1 只禁删记忆条目）；hit 是遥测，无界增长会让
    目录排序查询变慢（旧项目已知边界 7）。返回删除行数，调用方必须记账。
    sqlite3.Error **向上抛、不吞**：吞掉会让 `_auto_prune` 把失败记成"今天已
    归档"（水位照写、24h 不重试），且失败与 0 行不可区分。

    窗口口径与 inject_summary 一致：ts 是本地 ISO 秒级串（paths.now 口径），
    字典序即时间序；水位在 **Python 侧本地时间**算好再下发——sqlite 的
    julianday('now') 是 UTC，与本地时间戳错一个时区（归档窗口随时区漂移）。
    """
    if conn is None or keep_days <= 0:
        return 0
    from datetime import datetime, timedelta
    watermark = (datetime.now() - timedelta(days=keep_days)).isoformat(timespec="seconds")
    cur = conn.execute("DELETE FROM hit WHERE substr(ts,1,19) < ?", (watermark,))
    conn.commit()
    return int(cur.rowcount or 0)


def prune_circle_hit(conn, keep_days: int = 180) -> int:
    """`circle_hit` 跨圈命中账归档（同 hit 口径——二轮安全测试：60 次检索
    刷出 1204 行且 prune 不覆盖它，高频会话可无界刷爆 eco.db）。
    sqlite3.Error 向上抛、窗口走本地水位（口径见 prune_hit）。"""
    if conn is None or keep_days <= 0:
        return 0
    from datetime import datetime, timedelta
    watermark = (datetime.now() - timedelta(days=keep_days)).isoformat(timespec="seconds")
    cur = conn.execute("DELETE FROM circle_hit WHERE substr(ts,1,19) < ?", (watermark,))
    conn.commit()
    return int(cur.rowcount or 0)
