"""ledger —— 账本（eco.db）单写入层：统一事件账 + 注入账 + 成本账。

设计取舍：
  - **五账一形（R4，蓝图 §5 M2a）**：gate_log/quota_log/distill_log/review_log/event
    五张异构账收敛为一张 `ledger_events`（ts/gate/action/target/subject_id/note/
    evidence/chain）——五账查询全走这张物理单表；旧五表名降为**同列兼容视图**
    （裸 SQL 读方与旧种子不用改，见 _LEGACY_VIEWS）。
  - **一张表一列趋势，不做通用 KV**。因为 GUI 要按 `action` 聚合算"最后一次真实动作"，
    通用 KV 会让每个视图自己写一遍聚合（正是"双口径漂移"的来源）。
  - **`idle` 与真实动作分开统计**：旧项目的病就是 `quota_log` 246 行 idle 把 52 行
    extrude 淹了，导致"门在跑"看起来像"门在工作"。`effective()` 只数真实动作。
  - 每张门账都有 `gate` 概念：R4 后由 `ledger_events.gate` 列承载（gate1..gate4/sys），
    旧表名只活在兼容视图里，便于迁移与 GUI 复用。
  - **哈希链审计账（M5-G3-1，上限表·⑯）**：`ledger.log` 每写一行 `ledger_events`，
    顺带把**实际落库行**读回、串进 sha256 链（prev=链上最后一环），落专账
    `ledger_chain(event_rowid, chain)`——链哈希占专账的 **chain 列**（蓝图⑯
    机制行已随 M5-G3 评审必改修正为「审计链=ledger_chain 专账」）。此 chain
    列与统一账的 `chain` 列**同名异义**：后者是 M1-G1-1 的事件链指针
    （SUPERSEDE→RESTORE 前后环、handoff 前驱节点），值形态被
    test_r4_ledger/test_handoff 钉死，不能复用——防篡改链落专账同名列，两链
    并行不混。验证走 `verify_chain()`：入链段任一
    bit 翻转必红（账行内容/链值/账行被删三形）；未入链段（迁移裸 SQL、审计行
    落败缺口）如实注记不计红；无钥链可被持库写权者整体重算（rebase）——如实
    注记，不防持钥恶意者。fail-open：审计行落不上不阻断账写，缺口在 verify
    的 uncovered 里现身，绝不静默吞成「已入链」。

**只读打开**走 `paths.connect_ro`（mode=ro），GUI 与体检绝不升级为写锁。
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from . import config as _config, paths

GATES = {
    # spec["table"] 自 R4 起只是兼容视图名（_LEGACY_VIEWS），不再是查询入口——
    # 查询一律按本 dict 的键（=ledger_events.gate 列值）过滤统一表。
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

# ── R4 五账一形（蓝图 §5 M2a）：统一账表 ────────────────────────────
# 五账的公共骨架是"什么时候、哪道账、干了什么、作用于谁、凭据是什么"，统一形态
# 把它钉成八列：
#   gate       账名（gate1..gate4/sys；sys=系统事件账，即旧 event 表）
#   action     动作枚举（ACTIONS；CHECK 约束在落账时即拒未知动作——旧 runner
#              「正则猜动作」的口径被枚举钉死，M2a「runner 零正则」的地基）
#   target     人读目标（条目名/路径/圈 id）
#   subject_id 动作作用于的条目机器 id（条目名/slug；⑩ 溯源 join 用）
#   note       人读备注（各账旧 note/reason/detail 列）
#   evidence   结构化凭据（门② 的 L1 预览对账凭据就落这里；⑩ evidence 地基）
#   chain      事件链指针（SUPERSEDE→RESTORE 这类前后环；随 migrate-ledger
#              一次性迁移重建，本项先占列）。防篡改哈希链**不落本列**——值
#              形态被 test_r4_ledger/test_handoff 钉死，防篡改链落 ledger_chain
#              专账的同名 chain 列（模块 docstring「哈希链审计账」，M5-G3-1）。
# 物理表是普通 rowid 表——⑩「溯源到账本行号级」的地基（rowid 即行号）。
# 枚举是全仓唯一事实源：GATES[].effective ⊆ ACTIONS[gate]（test_r4_ledger 钉住）。
ACTIONS = {
    "gate1": ("ADD", "UPDATE", "SUPERSEDE", "MERGE", "EXTRUDE", "REFER",
              "RESCOPE", "RESTORE", "QUARANTINE", "SELFCHECK_OK", "idle"),
    "gate2": ("promote", "extrude", "extrude-manual", "rollback", "idle"),
    "gate3": ("promote", "demote", "merge", "candidate", "rejected", "skip", "idle"),
    "gate4": ("demote", "archive", "merge_candidate", "verify", "bring_back", "revive"),
    # sys 账（旧 event 表）的 kind 同样枚举化：全仓 12 个写入点逐一收录；
    # 新增 kind 必须显式改这份枚举，不是随手写个新串。
    "sys": ("init", "pack.install", "pack.enable", "pack.disable",
            "gate1.pending-read-failed", "prune", "gate.lock-blocked",
            "gate.lock-stale-cleared", "gate.lock-degraded",
            "circle.attach", "circle.detach", "circles.write",
            # Handoff 四步（M4-G1-1，蓝图⑱「四步全落 rel+账本」）：每步一行
            # sys 账，subject_id=任务 id、target=执行会话；步间唯一性与顺序
            # 由 ux_ledger_handoff_step 唯一索引 + handoff._land 的前驱检查
            # 承担（Report 是账行+rel 边的只读投影，无第二真相源）。
            "handoff.contract", "handoff.prepare", "handoff.ack",
            "handoff.outcome",
            # PII 注入面掩码关闭留痕（V7/⑯，M5-G1-1；裁决授权 dwfq-a347df60-2）：
            # 安全相关状态变化必须进审计账——掩码关了而账本面无账即审计漏洞。
            # 老库 CHECK 世代冻结落不进本 kind（handoff 同款边界）：写入侧
            # try/except 吸收、accounting 旗标兜底（inject._account），注入绝不
            # 因审计行炸掉。
            "pii.mask-off"),
}

# CHECK 一条式：每个账门一个 (gate, action∈枚举) 析取支——未知 (gate, action)
# 组合 INSERT 即拒（sqlite3.IntegrityError）。直接写统一表与走兼容视图写行
# 是同一约束：视图的 INSTEAD OF 触发器最终也落到这张表。
_LEDGER_EVENTS_CHECK = " OR ".join(
    "(gate='%s' AND action IN (%s))" % (g, ",".join("'%s'" % a for a in acts))
    for g, acts in ACTIONS.items())

# 旧五表 → 兼容视图（同名、**同列序同列集**、 WHERE gate=? 投影）+ INSTEAD OF
# INSERT 触发器把直接插旧表名的行也路由进统一表（CHECK 一视同仁）。仓库里既有
# 裸 SQL 读方（gates 的取代统计与 reconcile 对账、cli health 计数、demo 工具、
# 既有测试的种子与读回）不经本模块——视图保住它们的行为，它们不用跟着改。
# 旧 gate_log.fingerprint（(action,target) 的派生哈希）可由 action+target 重算、
# 全仓无读方（grep 实证），统一形态由 subject_id（条目名）承担机器可查身份。
# **老库注意**：五账还是实体表的旧库上，同名视图建不出来、INSTEAD OF 触发器也
# 不能建在表上——显式迁移（`eco migrate-ledger`，蓝图 M2a）之前该库保持旧形态：
# 新落账进 ledger_events、旧表冻结（不隐式升级、不自动搬数，root.py 的迁移纪律）。
_LEGACY_VIEWS = {
    "gate_log": ("gate1",
                 "SELECT ts, subject_id AS fingerprint, action, target, note "
                 "FROM ledger_events WHERE gate='gate1'",
                 "INSERT INTO ledger_events(ts, gate, action, target, subject_id, note) "
                 "VALUES (COALESCE(NEW.ts,''), 'gate1', COALESCE(NEW.action,''), "
                 "COALESCE(NEW.target,''), COALESCE(NEW.target,''), COALESCE(NEW.note,''))"),
    "quota_log": ("gate2",
                  "SELECT ts, action, subject_id AS slug, evidence AS l1_preview, "
                  "note AS reason FROM ledger_events WHERE gate='gate2'",
                  "INSERT INTO ledger_events(ts, gate, action, target, subject_id, "
                  "evidence, note) VALUES (COALESCE(NEW.ts,''), 'gate2', "
                  "COALESCE(NEW.action,''), '', COALESCE(NEW.slug,''), "
                  "COALESCE(NEW.l1_preview,''), COALESCE(NEW.reason,''))"),
    "distill_log": ("gate3",
                    "SELECT ts, action, target, note "
                    "FROM ledger_events WHERE gate='gate3'",
                    "INSERT INTO ledger_events(ts, gate, action, target, subject_id, note) "
                    "VALUES (COALESCE(NEW.ts,''), 'gate3', COALESCE(NEW.action,''), "
                    "COALESCE(NEW.target,''), COALESCE(NEW.target,''), COALESCE(NEW.note,''))"),
    "review_log": ("gate4",
                   "SELECT ts, action, subject_id AS slug, note AS reason "
                   "FROM ledger_events WHERE gate='gate4'",
                   "INSERT INTO ledger_events(ts, gate, action, target, subject_id, note) "
                   "VALUES (COALESCE(NEW.ts,''), 'gate4', COALESCE(NEW.action,''), '', "
                   "COALESCE(NEW.slug,''), COALESCE(NEW.reason,''))"),
    "event": ("sys",
              "SELECT ts, action AS kind, target, note AS detail "
              "FROM ledger_events WHERE gate='sys'",
              "INSERT INTO ledger_events(ts, gate, action, target, note) "
              "VALUES (COALESCE(NEW.ts,''), 'sys', COALESCE(NEW.kind,''), "
              "COALESCE(NEW.target,''), COALESCE(NEW.detail,''))"),
}

_SCHEMA = [
    # R4 统一事件账（五账一形）：DDL 在下方 _LEDGER_EVENTS_SCHEMA 组装——
    # CHECK 的动作枚举以 ACTIONS 为唯一事实源，不在这里手抄第二份。
    """CREATE TABLE IF NOT EXISTS inject_event(
        ts TEXT, session TEXT, source TEXT, form TEXT, items INTEGER,
        chars INTEGER, ids TEXT, tokens INTEGER)""",
    """CREATE TABLE IF NOT EXISTS hit(
        ts TEXT, id TEXT, kind TEXT, query TEXT)""",
    """CREATE TABLE IF NOT EXISTS candidate(
        fp TEXT PRIMARY KEY, id TEXT, kind TEXT, scope TEXT,
        text TEXT, session TEXT, first_seen TEXT)""",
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
    # 候选消费归集（M1-G4-3 接线前收口 ③，裁决 2026-11-15 方案②）：已消费
    # 候选文件的指纹集——replay_pending 的 presence 判据由此免于全读历史
    # .done/.rejected（原地改名后无界累积）。fp 口径与 candidate_stage/candidate
    # 同源（candidate_fp），consumed_at = mark_consumed 归集时点（replay 覆盖
    # 对账用）。写入唯一入口 = store.mark_consumed(conn=...)（归集先提交、
    # 改名后行——「已改名必已归集」）；fail-open（无 conn）不记不建副作用。
    # 剪枝边界（评审必改登记；函数侧同文见 store.replay_pending docstring）：
    # 本表 append-only、无 DELETE，行数随消费史单调增长（上界 = 已消费候选的
    # 去重指纹总数；200k 行探针实测全表读 ~62ms/次——replay 窄扫的成本源，
    # 已挂进「有暂存行」门）。**不许**按龄单删（挂进 _auto_prune 之类）：
    # 窄扫不读历史文件，指纹先离开表 = 该 fp 的暂存行重投被补写复活。合法
    # 剪枝只有一种——与「把 .done/.rejected 文件搬出 pending 树」同批、
    # **先搬文件后删指纹**（表多留是宁滥勿缺，在场判据超覆盖无害）。
    """CREATE TABLE IF NOT EXISTS candidate_consumed(
        fp TEXT PRIMARY KEY, consumed_at TEXT NOT NULL)""",
    # 一次性水位账（评审必改 S_eff=83，CHECK 世代缺口的收口）：**无 CHECK 的
    # 专表**，name 承载标记语义、每库每名至多一行（PRIMARY KEY）。为什么不落
    # ledger_events：其 CHECK 由 ACTIONS 构造烘进 CREATE TABLE（SQLite 不改
    # 既有表约束、_migrate 只补列不重建），凡 R4..2dd7ed5 代码创建的库 CHECK
    # 冻结在 12 动作世代——新 kind 的 INSERT 永久 IntegrityError（13d7566 的
    # sys 账水位「replay.backfill-done」老库端到端实测：全扫/回填照常、水位
    # 永不落地且异常被吞）。一次性标记落这里：新表随 open_rw 的 CREATE IF NOT
    # EXISTS 在既有库上补建，无世代问题；当前唯一写入点 = store.replay_pending
    # 的升级水位（窄扫资格凭据，语义见该 docstring）。
    """CREATE TABLE IF NOT EXISTS watermark(
        name TEXT PRIMARY KEY, ts TEXT NOT NULL)""",
]

_LEDGER_EVENTS_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS ledger_events(
        ts TEXT NOT NULL, gate TEXT NOT NULL, action TEXT NOT NULL,
        target TEXT NOT NULL DEFAULT '', subject_id TEXT NOT NULL DEFAULT '',
        note TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '',
        chain TEXT NOT NULL DEFAULT '',
        CHECK (%s))""" % _LEDGER_EVENTS_CHECK,
]

# ── 哈希链审计账（M5-G3-1，上限表·⑯）────────────────────────────────
# ledger.log 每写一行 ledger_events 就读回**实际落库行**（哈希钉的是库里的
# 字节，不是写侧意图——触发器/列默认值改了内容也逃不掉），串进 sha256 链：
#
#     chain_N = sha256( chain_{N-1} \0 rowid_N \0 八列文本 \0 连接 )
#
# 首环 prev=genesis（空串）。rowid 入哈希：同内容同行序的两行不共享链值，
# 删行后 rowid 被复用也会撞上旧链值必红。chain_{N-1} 恒为 64 位 hex、rowid
# 恒为数字，两个 \0 定界符无歧义；内容里即便出现 \0 也只是字节串拼接——
# 哈希绑定的是落库字节本身，拆分歧义不影响翻转检测。
#
# **为什么落专账而不写 ledger_events.chain 列**：那列是 M1-G1-1 预占的事件链
# 指针（cli._ledger_chain_rebuild 写前驱 rowid、handoff._land 写前驱节点），
# 值形态被 test_r4_ledger/test_handoff 钉死——同名异义两链并行，各管各的。
# **范围**：只罩 ledger_events（治理账本体）。hit/inject_event/cost 等
# 遥测账不入链——量级与造证价值不成比例（inject_event 每请求一行）。
# 兼容视图路由（log(conn, "gate_log", …)）仓库内无调用方（grep 实证）；
# 裸 SQL/migrate-ledger 的直插绕过本钩子 → verify_chain 的 uncovered 如实
# 注记，不假装在链上。
# **代际与演进**：表随 open_rw 的 CREATE IF NOT EXISTS 在老库补建（watermark
# 同款，无 CHECK 世代问题——本表无动作枚举可烘）；_CHAIN_COLS 按名钉死八列，
# 未来 ledger_events 追加列不改变旧链值的重算输入（列演进≠全链翻红）。
# **已知边界**（如实登记）：①ledger_events 无 INTEGER PRIMARY KEY，VACUUM
# 可能重排 rowid——仓库内无 VACUUM 调用点（grep 实证），运维手工 VACUUM 后
# verify 会报整段 orphaned/uncovered（红给运维看，方向安全）；②migrate-ledger
# 的 chain 重建（cli._ledger_chain_rebuild）会 UPDATE 已入链行的 chain 列 →
# verify 必红——升级窗口里「先写新账后迁旧账」的已知形态，verify 给出
# broken_at 行号供人工核对，不做静默豁免。
_LEDGER_CHAIN_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS ledger_chain(
        event_rowid INTEGER PRIMARY KEY, chain TEXT NOT NULL)""",
]

# 链哈希覆盖的列（按名钉死，见上「代际与演进」）；与 test_r4_ledger 的八列
# 字段集同源，但独立成常量——字段集统一是那边的验收口径，这里是哈希输入，
# 两处钉的是同一物理列集，不互为引用免得互相牵动。
_CHAIN_COLS = ("ts", "gate", "action", "target", "subject_id",
               "note", "evidence", "chain")
_CHAIN_GENESIS = ""          # 首环 prev：链表为空即从空串起链

# verify 输出恒带的如实注记（蓝图⑯「不防持钥恶意者，rebase 如实注记」）：
# 常量结构化进返回值，让注记不可能被调用方"忘掉"。
_REBASE_NOTE = ("无钥哈希链：持库写权者可整体重算（rebase）伪造连续链——"
                "本账防损坏、留篡改造证，不防持钥恶意者（上限表·⑯ 如实注记）")


_INDEXES = [
    "CREATE INDEX IF NOT EXISTS ix_hit_id ON hit(id)",
    "CREATE INDEX IF NOT EXISTS ix_hit_ts ON hit(ts)",
    "CREATE INDEX IF NOT EXISTS ix_inject_ts ON inject_event(ts)",
    # 旧 ix_event_ts（event 表）随五账一形取消——last_event 走统一表的
    # (gate, ts) 索引；老库上残留的旧索引无害，不做删索引的隐式升级。
    "CREATE INDEX IF NOT EXISTS ix_ledger_events_gate_ts ON ledger_events(gate, ts)",
    # Handoff 四步的唯一约束（M4-G1-1，蓝图⑱「claim 唯一性=ledger 唯一约束
    # +proclock」的账本半边）：每任务每步至多一行，第二步 INSERT 即
    # IntegrityError——跨进程同样成立（SQLite 唯一索引是库级裁判，不是
    # check-then-act 的进程内约定；proclock 那半边属 claim-once 原语工作项）。
    # 部分索引只罩 handoff 四动作，其余 sys 账行不受影响；IF NOT EXISTS 随
    # open_rw 在老库上补建（老库 CHECK 世代冻结、本就落不进这些 kind，索引
    # 只是在位不生效——handoff 模块 docstring 登记这条世代边界）。
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_ledger_handoff_step "
    "ON ledger_events(subject_id, action) WHERE gate='sys' AND action IN "
    "('handoff.contract','handoff.prepare','handoff.ack','handoff.outcome')",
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


def _ensure_unified_views(conn) -> None:
    """把旧五表名立成兼容视图 + INSTEAD OF INSERT 触发器（幂等；见 _LEGACY_VIEWS）。

    名字已被实体表占用（老库）→ 整组跳过：视图建不出来、INSTEAD OF 触发器也
    不能建在表上，该库保持旧形态等显式迁移，绝不隐式改结构。视图在而配套触发器
    缺 → 只补触发器：正常路径造不出这个降级态（DDL 与建视图同事务提交、崩溃即
    回滚），外部手工 DROP 等意外能造出——裸 SQL 直插旧表名的写面（_LEGACY_VIEWS
    注的承诺）全靠 <name>_ins 路由，缺触发器即每次重开报 OperationalError 且永不
    自愈，幂等必须把触发器这半边也管住。
    """
    for name, (_gate, select, ins) in _LEGACY_VIEWS.items():
        row = conn.execute("SELECT type FROM sqlite_master WHERE name=?", (name,)).fetchone()
        if row is None:
            conn.execute("CREATE VIEW %s AS %s" % (name, select))
            conn.execute("CREATE TRIGGER %s_ins INSTEAD OF INSERT ON %s BEGIN %s; END"
                         % (name, name, ins))
        elif row[0] == "view":
            # 幂等的另一半：视图名的存在不代表配套触发器也在——缺即重建。
            conn.execute("CREATE TRIGGER IF NOT EXISTS %s_ins INSTEAD OF INSERT ON %s "
                         "BEGIN %s; END" % (name, name, ins))
        # else：还是实体表（老库）——迁移前保持旧形态，不隐式改结构


def open_rw(db: Path) -> sqlite3.Connection:
    """**唯一写入口**。建表 + 索引幂等 + 向前迁移 + 五账一形（R4）+ 哈希链账
    （M5-G3-1，ledger_chain 随 CREATE IF NOT EXISTS 在老库补建）。"""
    conn = paths.connect(db)
    for stmt in _SCHEMA + _LEDGER_EVENTS_SCHEMA + _LEDGER_CHAIN_SCHEMA:
        conn.execute(stmt)
    for stmt in _INDEXES:
        conn.execute(stmt)
    _migrate(conn)
    _ensure_hit_agg(conn)
    _ensure_unified_views(conn)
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
# Cursor 对象，复用省掉这笔；log 自写自取——审计钩子的账行读回与链行落账
# 也走它（M5-G3-1），仍与调用方的读游标互不干扰）。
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


def _chain_hash(prev_chain: str, rowid: int, values) -> str:
    """链哈希本体（写侧入链与 verify_chain 重算共用，口径只有这一份）。"""
    import hashlib
    h = hashlib.sha256()
    h.update(prev_chain.encode("utf-8"))
    h.update(b"\x00%s\x00" % str(rowid).encode("ascii"))
    h.update("\x00".join(str(v) for v in values).encode("utf-8"))
    return h.hexdigest()


def _chain_append(cur, rowid: int) -> None:
    """账行入链（M5-G3-1，log 的审计钩子本体）。

    读回**实际落库行**（哈希钉库里的字节，不是写侧 dict——列默认值/触发器
    改了内容也逃不掉）→ 取链上最后一环 → 落 ledger_chain。全程走 log 的独占
    cursor，行不落账不入；调用方（log）的事务 commit 时账行与链行同生同死，
    无「账在链缺」的崩溃窗口。调用方已包 try/except：钩子内不再吞——但
    read-back 万一不见行（理论上 INSERT 成功 rowid 即在，防御性兜底）直接
    返回，宁缺不入不猜。
    """
    cur.execute("SELECT %s FROM ledger_events WHERE rowid=?"
                % ",".join(_CHAIN_COLS), (rowid,))
    landed = cur.fetchone()
    if landed is None:
        return
    cur.execute("SELECT chain FROM ledger_chain "
                "ORDER BY event_rowid DESC LIMIT 1")
    prev = cur.fetchone()
    cur.execute("INSERT INTO ledger_chain(event_rowid, chain) VALUES (?,?)",
                (rowid, _chain_hash(prev[0] if prev else _CHAIN_GENESIS,
                                    rowid, tuple(landed))))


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
    if table == "ledger_events":
        # 哈希链审计账钩子（M5-G3-1）：账行已成（lastrowid 已定），链行落
        # 同一连接同一事务，随调用方 commit 同生同死。fail-open：钩子任何
        # 一步 sqlite 失败（老库链表缺失/磁盘满等）都不阻断账写——缺口由
        # verify_chain 的 uncovered 注记现身，绝不静默吞成「已入链」。
        try:
            rid = entry[1].lastrowid
            if rid is not None:
                _chain_append(entry[1], rid)
        except sqlite3.Error:
            pass


# 五账落账助手（R4）：签名不变、行形统一——全部落 ledger_events，八列字段集
# 一致（不落的列置空串）。各账旧列 → 统一列的映射：
#   gate_log    fingerprint →（可重算，弃）；target → target/subject_id；note → note
#   quota_log   slug → subject_id；l1_preview → evidence；reason → note
#   distill_log target → target/subject_id；note → note
#   review_log  slug → subject_id；reason → note
#   event       kind → action；detail → note
# 未知动作不被这里拦截——CHECK 在 execute 时拒（sqlite3.IntegrityError），
# 枚举只有 ACTIONS 一份，不做第二道 Python 白名单（双源即漂移）。

def gate_log(conn, action: str, target: str, note: str = "") -> None:
    """门① 落账 → ledger_events(gate='gate1')。"""
    log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "gate1", "action": action, "target": target,
        "subject_id": target, "note": note[:500], "evidence": "", "chain": "",
    })


def quota_log(conn, action: str, slug: str = "", preview: str = "", reason: str = "") -> None:
    """门② 落账 → ledger_events(gate='gate2')。l1_preview 是 reconcile 对账
    的凭据（截 80 字符的旧口径不变），落 evidence 列。"""
    log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "gate2", "action": action, "target": "",
        "subject_id": slug, "note": reason[:400], "evidence": preview[:80],
        "chain": "",
    })


def distill_log(conn, action: str, target: str = "", note: str = "") -> None:
    """门③ 落账 → ledger_events(gate='gate3')。"""
    log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "gate3", "action": action, "target": target,
        "subject_id": target, "note": note[:400], "evidence": "", "chain": "",
    })


def review_log(conn, action: str, slug: str = "", reason: str = "") -> None:
    """门④ 落账 → ledger_events(gate='gate4')。"""
    log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "gate4", "action": action, "target": "",
        "subject_id": slug, "note": reason[:400], "evidence": "", "chain": "",
    })


def event(conn, kind: str, target: str = "", detail: str = "") -> None:
    """系统事件落账 → ledger_events(gate='sys')；kind 进 action 列（枚举内）。"""
    log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "sys", "action": kind, "target": target,
        "subject_id": "", "note": detail[:500], "evidence": "", "chain": "",
    })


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
    """最近一条指定 kind 的系统事件（health 报「上次被锁挡」用）。

    **只读、绝不抛**：账本打不开/表不存在 → None（health 对 None 就是不报，
    与 hit_stats 的口径一致）。没有匹配行也返回 None。
    """
    if conn is None:
        return None
    try:
        # 同秒并列取**后写入**的行（rowid 降序）——与旧 event 表带 ix_event_ts 的
        # 计划一致（test_regressions 的锁挡/读失败用例断言"最近一次"）。
        rows = conn.execute(
            "SELECT ts, target, note FROM ledger_events "
            "WHERE gate='sys' AND action=? ORDER BY ts DESC, rowid DESC LIMIT 1",
            (kind,)).fetchall()
    except Exception:  # noqa: BLE001 - sqlite3.Error 及任何库级异常
        return None
    if not rows:
        return None
    ts, target, detail = rows[0]
    return {"ts": str(ts or ""), "target": str(target or ""),
            "detail": str(detail or "")}


# ── 读侧：哈希链验证（M5-G3-1，上限表·⑯）────────────────────────────

def verify_chain(conn) -> dict:
    """重放 ledger_chain 哈希链，账实对表（蓝图⑯证明口径：链验证必红）。

    **必红三形**（ok=False，broken_at 给出首个坏点行号）：
      1. 入链账行内容被改（任一 bit）——重算哈希 ≠ 存的链值；
      2. 链值本身被改——同上（相邻下环会连带红：它的 prev 就是本环存值，
         逐环独立核对而不是从坏点停止，多处翻红各自现身）；
      3. 账行被物理删除而链行还在（orphaned）——append-only 账的红灯，
         rowid 复用也逃不掉（复用行撞上被删行的旧链值）。
    **注记两形**（ok=True，绝不假装在链上）：
      · 未入链段（uncovered/uncovered_from）——迁移裸 SQL 直插、审计行落败
        缺口、建账前的历史行；段外照常入链（写侧 prev=链上最后一环，与
        重算口径同源）。
      · 链表整段缺失（covered=0）——老库从未入链：如实报 0 覆盖。
    **rebase 如实注记**（rebase_note，恒在）：无钥链对「持库写权者重算整链」
    不设防——本账防损坏、留篡改造证，不防持钥恶意者（上限表·⑯）。

    **只读、绝不抛**：conn 不可用/表不可读 → ok=False + reason——「不可验证」
    不冒充「验证通过」（与 last_event 的 health 口径不同向：那边 fail-open
    为不误报，这边 fail-closed 为不漏报）。逐环核对从**存值**续链（prev=
    存的链值），坏点之后的环各自独立对表，第一处翻红即停在 broken_at，
    broken 计数给全貌。
    """
    out = {"ok": True, "covered": 0, "uncovered": 0, "orphaned": 0, "broken": 0,
           "genesis": None, "head": None, "uncovered_from": None,
           "broken_at": None, "reason": "", "rebase_note": _REBASE_NOTE}
    if conn is None:
        out["ok"] = False
        out["reason"] = "conn 不可用——账本不可验证不是验证通过"
        return out
    try:
        prev = _CHAIN_GENESIS
        cols = ",".join("e." + c for c in _CHAIN_COLS)
        has_chain = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='ledger_chain'").fetchone() is not None
        # 链表不在场（老库/未经 open_rw 的连接）→ 全量注记为未入链：如实报
        # 0 覆盖，不误报红也不冒充已验（docstring「注记两形」）。
        rows = conn.execute(
            ("SELECT e.rowid, %s, c.chain FROM ledger_events e "
             "LEFT JOIN ledger_chain c ON c.event_rowid = e.rowid "
             "ORDER BY e.rowid" if has_chain else
             "SELECT e.rowid, %s, NULL FROM ledger_events e "
             "ORDER BY e.rowid") % cols)
        # 流式重放（账随量爬升，fetchall 不必要）；孤儿核查在走完后另行查。
        for r in rows:
            rid, stored = r[0], r[-1]
            if stored is None:
                # 未入链：不进重算（写侧 prev 本就取自链上最后一环，段外
                # 行不影响续链），如实计数。
                out["uncovered"] += 1
                if out["uncovered_from"] is None:
                    out["uncovered_from"] = rid
                continue
            out["covered"] += 1
            if out["genesis"] is None:
                out["genesis"] = rid
            out["head"] = rid
            expected = _chain_hash(prev, rid, tuple(r[1:-1]))
            if str(stored) != expected:
                out["broken"] += 1
                if out["broken_at"] is None:
                    out["broken_at"] = rid
                    out["ok"] = False
                    out["reason"] = ("rowid %s 链哈希不匹配——账行内容或链值"
                                     "在入链后被改动" % rid)
            prev = str(stored)
        # 孤儿链行：账行没了链行还在（或 VACUUM 重排 rowid）——方向安全地红。
        # 链表不在场则无孤儿可言。
        if has_chain:
            orow = conn.execute(
                "SELECT count(*), min(c.event_rowid) FROM ledger_chain c "
                "LEFT JOIN ledger_events e ON e.rowid = c.event_rowid "
                "WHERE e.rowid IS NULL").fetchone()
            out["orphaned"] = int(orow[0] or 0)
            if out["orphaned"]:
                out["ok"] = False
                # broken_at 取**最小坏点**：删中段账行是双重损伤（孤儿链行 +
                # 后环 prev 缺失），两个信号都红，首个坏点取小者。
                orphan_min = orow[1]
                if out["broken_at"] is None or (orphan_min is not None
                                                and orphan_min < out["broken_at"]):
                    out["broken_at"] = orphan_min
                if not out["reason"]:
                    out["reason"] = ("链行 %s 无对应账行——append-only 账行被物理"
                                     "删除（或 VACUUM 重排 rowid）" % orphan_min)
    except sqlite3.Error as exc:
        out["ok"] = False
        out["reason"] = "账本不可读（%s）" % str(exc)[:120]
    return out


# ── 读侧：四门实况（GUI G2 的唯一数据源）─────────────────────────────

def needs_migrate(conn) -> bool:
    """库是否仍是旧五表形态（R4 迁移窗口标记，评审必改）。

    判据与 cli._migrate_form 同一个 sqlite_master 查询：五张旧账名里任一仍以
    **实体表**存在即未迁移——迁移后它们是同名兼容视图（_ensure_unified_views）。
    旧表名清单直接复用 _ACCOUNT_GATE 的键（table→gate 映射本就只收这五张），
    不另立第二份名单。用途：gate_status/health 在**旧形态库**上输出带
    `needs_migrate: true`，让「迁移窗口里四门读侧全零」（账行还在旧表、
    ledger_events 尚空）与「门真死」可区分。只读、绝不抛：conn 不可用 →
    False（conn 打不开另有「账本不可读」口径单独报，与此标记无关）。
    """
    if conn is None:
        return False
    try:
        for table in _ACCOUNT_GATE:
            row = conn.execute("SELECT type FROM sqlite_master WHERE name=?",
                               (table,)).fetchone()
            if row is not None and str(row[0]) == "table":
                return True
    except sqlite3.Error:
        return False
    return False


def gate_status(conn, stale_days: float | None = None) -> dict:
    """每门：累计有效动作 / 最后一次真实动作 / 距今天数 / 是否空转。

    **判据写在代码里，不写进文档**（C6）：`effective == 0` 或 `age > stale_days`
    → `dead=True`。GUI 只负责把它画成红色。**旧形态库**（未迁移）额外带
    `needs_migrate: true`（needs_migrate(conn)）——迁移窗口里旧账行还在旧表、
    ledger_events 尚空，四门读侧全零是「待迁移」不是「真死」，调用方按这个
    标记分流提示。键按形态**条件出现**：统一形态的库不带这个键——health 的
    输出被 sa 契约 golden 逐字节钉住（tests/test_sa_contract.py golden[4]），
    无差别加键 = 每台新库都假红；缺键即「已迁移/新形态」，语义无损。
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
        # R4：查询走统一事件表，按 gate 列过滤（spec["table"] 现在只是兼容
        # 视图名，不再是查询入口——五账查询全走 ledger_events 单表）。
        try:
            total = int(conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate=?",
                (key,)).fetchone()[0] or 0)
        except sqlite3.Error:
            total = 0
        marks = ",".join("?" * len(spec["effective"]))
        eff, last_ts, last_action = 0, "", ""
        try:
            row = conn.execute(
                "SELECT count(*), max(ts) FROM ledger_events "
                "WHERE gate=? AND action IN (%s)" % marks,
                (key, *spec["effective"])).fetchone()
            eff = int(row[0] or 0)
            last_ts = row[1] or ""
            if last_ts:
                # 同秒并列（paths.now() 秒级记忆）的打破口径 = 旧行为：老 quota_log
                # 无索引、走扫描序（rowid 升序），test_core::test_healthy_gate 钉住
                # "同秒先 promote 后 extrude → last_action 是 promote"——rowid 显式
                # 升序把这条口径从「看查询计划心情」变成确定性行为。
                row2 = conn.execute(
                    "SELECT action FROM ledger_events "
                    "WHERE gate=? AND action IN (%s) ORDER BY ts DESC, rowid LIMIT 1"
                    % (marks,), (key, *spec["effective"])).fetchone()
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
                "SELECT count(*) FROM ledger_events WHERE gate=? AND action=?",
                (key, label)).fetchone()[0] or 0)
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
    # 旧形态库才带迁移窗口标记（见 docstring：sa 契约 golden 逐字节钉住 health
    # 的 gates 对象，统一形态不得多键）。
    if needs_migrate(conn):
        out["needs_migrate"] = True
    return out


# 旧账表名 → 统一账名（action_counts 的入参兼容：GUI 旧调用传的是旧表名）。
_ACCOUNT_GATE = {"gate_log": "gate1", "quota_log": "gate2", "distill_log": "gate3",
                 "review_log": "gate4", "event": "sys"}


def action_counts(conn, table: str) -> dict:
    """action → 计数（旧项目的 `idle` 淹没问题在 GUI 侧用 effective 过滤解决）。

    `table` 收旧账表名（也直接收 'gate1'..'/sys'）——R4 后没有第二张账表可数，
    一律折到 ledger_events 的 gate 过滤上。
    """
    if conn is None:
        return {}
    try:
        return {r[0]: int(r[1]) for r in
                conn.execute("SELECT action, count(*) FROM ledger_events "
                             "WHERE gate=? GROUP BY action",
                             (_ACCOUNT_GATE.get(table, table),))}
    except sqlite3.Error:
        return {}


# ── 读侧：注入观测（G3）──────────────────────────────────────────────

def inject_summary(conn, limit_days: float = 14.0) -> dict:
    """按 source 聚合注入：条数/字符/token；再算 dead_rate 与 reload_rate。

    两个反馈量的定义（写死在代码里，避免各处口径漂移）：
      - `dead_rate`  = 注入过的 id 里，之后从未被 `hit` 或 `load` 命中的比例
      - `reload_rate`= 注入过的 id 里，之后**又被 load/search 拉回**的比例
    两个比例的**分母只统计最近 limit_days 天的注入**（ts 水位；与输出里
    `window_days` 一致）——归档窗口内 inject_event 只增不删，窗口外由
    `prune_inject_event()`（同模块）删行；窗口内 ids 全表逐行 split 仍会随
    账量爬升（GUI 健康面板轮询的就是这条，v3.4.2 热点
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


def prune_inject_event(conn, keep_days: int = 180) -> int:
    """`inject_event` 注入账归档（同 hit/circle_hit 口径）。inject_event 只增
    不删，而 inject_summary 的 ids 全表逐行 split 会随账本无界爬升（见本模块
    inject_summary 注）；M1-G3 起 serve 常驻面又把写入频率从"每次 spawn 一行"
    推高到"逐请求一行"——不归档就是下一个 circle_hit。sqlite3.Error 向上抛、
    窗口走本地水位（口径见 prune_hit）。"""
    if conn is None or keep_days <= 0:
        return 0
    from datetime import datetime, timedelta
    watermark = (datetime.now() - timedelta(days=keep_days)).isoformat(timespec="seconds")
    cur = conn.execute("DELETE FROM inject_event WHERE substr(ts,1,19) < ?", (watermark,))
    conn.commit()
    return int(cur.rowcount or 0)
