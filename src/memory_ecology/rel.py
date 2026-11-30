"""rel —— 双时态关系图（蓝图 §4③「双时态 rel 图（五边 valid_at/invalid_at）+
时点真值查询」；R9 §3「图即存储，不是图数据库」的落表）。

三条设计取舍（先读这个，别再重新发明）：
  1. **账本的物化视图，不是第二真相源**（蓝图 V2「rel/hit_agg/向量缓存/目录
     视图皆为账本派生物」；R9 §3.3 原文）。边的唯一事实源是 ledger_events 的
     既有动作账行：gates 的动作**零改动**（只落它本来就要落的账行），产边由
     两只手完成——①`ensure()` 一次性把 AFTER INSERT 触发器建进 eco.db（触发器
     随库文件持久，此后**任何进程**落 SUPERSEDE/RESTORE/REFER 账行都自动产边，
     含不 import 本模块的旧版代码/裸 SQL 写方——「写入点全部寄生在现有动作上、
     不新增任何'需要单独跑'的建网任务」，R9 §3.2 纪律）；②`replay()` 从账行
     重放重建**有账行的两类边**（superseded_by/corroborates——对触发器缺席期
     写入的存量补齐 + 「重放→逐位一致」的验收判据本体；手工三类边无账行，
     replay 原位保留不抹）。两路径是**同一套解析口径的两份执行体**（SQL 版固化在触发
     器里、Python 版在 _parse_supersede/_parse_refer），改动必须两边同步——
     不分叉由 tests/test_rel_bi_temporal.py 的重放一致性断言钉住（结构同
     hit_agg 的「触发器增量 + 回退聚合」双执行体）。
  2. **双时态三列，各自语义钉死**：
       ts         记账时间（transaction time）——账行 ts 原样（"何时记的账"）；
       valid_at   有效时间起点（valid time）——"现实中关系/事实何时开始成立"；
                  superseded_by 边取 supersede 的 invalid_from（"端口上周就换
                  了，今天才记"两类时间分离可查；defaulted 与否不影响取值，
                  那笔账在 evidence 存的账行原文里可溯源）；
       invalid_at 有效时间终点，''=仍然成立——superseded_by 边由 RESTORE 落
                  （回滚日）：有效时间轴上"取代关系"从此刻起不再成立，时点
                  查询在回滚日之后重新判真。
     时点真值查询（true_at / store.items_true_at）**只走有效时间轴**，记账
     时间绝不混入判据；交易时间轴（"as_of 时我们信什么"）留 ts 列给后续
     消费方，本模块不预支。
  3. **kind 不烘 CHECK 约束**：五边枚举 KINDS 是全仓唯一事实源，但只在
     Python 侧（record()）校验——ledger_events 的 CHECK 世代教训（枚举烘死
     在 CREATE TABLE 里，SQLite 不改既有表约束，老库加枚举值即永久
     IntegrityError）不重演；触发器写入的是字面量，不受此影响。
  4. **evidence 粒度对 R9 拍板 #3 的偏离（留账，2026-11-30 组修批评审必改
     #1）**：拍板 #3（R9 §5 拍板结果）裁决 evidence=「行号+摘要双列（JSON
     两字段）」，实现为**单列 TEXT 存账行 note 原文**（_REL_TABLE 与两个产
     边触发器同此口径）——原文即对账锚点本身：与 ledger_events.note 逐字
     节一致，对账不需先回查账本再解行号（行号是间接锚，且账行行号对消费方
     无独立语义）；摘要是有损的，原文无损且同样人读——单列原文对拍板两个
     目的（可对账+人读）严格占优，故不回改双列。触发器/replay 两执行体只
     经手账行内容（new.note / 行值），存原文零额外解析面，是这条偏离的
     实现面理由。

五边（方向沿用既有库词汇，不自造同义词；账源映射如实登记——有账行的三类
已自动接线，其余两类当前无可解析的账行，record() 先立原语防各造各的词）：
    superseded_by  取代（src=旧条目，dst=新条目；与 detail frontmatter 的
                   superseded_by 同词同向）。账源 gate1 SUPERSEDE +
                   RESTORE（落 invalid_at）。
    corroborates   印证（src=条目，dst=印证会话）。账源 gate1 REFER（"重复
                   印证"=occurrences 的同源账，R9 §3.1）——上限表④ access
                   因子的**写入面**数据源（读取面仍是 hit_agg，④ salience
                   合成两源时各取各的）。
    derived_from   演化（src=新，dst=来源）。R9 吸收 evolved_from 写入点——
                   该字段在本库不存在（grep 零命中），无账行可解析。
    merged_into    合并（src=旧，dst=新）。同上；gate1 的同源合并落 UPDATE
                   账行，但候选侧没有条目 id（note 的 from= 是候选文件名），
                   提不出第二端点。
    contradicts    矛盾（双向成对）。同上（QUARANTINE 账行的 note 是自由
                   文本，提不出对方 id）。

接线边界（如实写明）：ensure()/replay() 在生产写路径的常驻调用点（reconcile
尾部 / root.connect）不在本项文件清单（只许动 rel/store/tests）——本项交付
模块+机制+契约测试，常驻接线随后继批次落地（sea 模块「先原语后接线」同款
节奏）；对库跑过一次 ensure 后即永久具备自动产边能力。`depose` 动作在本库
不存在（grep 全仓零命中）；门④ demote/archive 是单端节点状态迁移（无第二
端点），不落边——节点活性由 status/fate 承载，rel 只承载条目间关系。
"""
from __future__ import annotations

import sqlite3

KINDS = ("superseded_by", "derived_from", "merged_into", "contradicts", "corroborates")

# 有账行的两类边（触发器/replay 的账源，见模块 docstring 1）——record() 拒收：
# 账行是它们的唯一事实源，手工落边会在 replay 的 DELETE 后无账行可重建、静默
# 丢失（2026-11-16 评审 correctness/robustness 双探针复现）。
LEDGER_BACKED_KINDS = ("superseded_by", "corroborates")

_REL_TABLE = """CREATE TABLE IF NOT EXISTS rel(
    kind TEXT NOT NULL,
    src TEXT NOT NULL,
    dst TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL DEFAULT '',
    valid_at TEXT NOT NULL DEFAULT '',
    invalid_at TEXT NOT NULL DEFAULT '',
    evidence TEXT NOT NULL DEFAULT '',
    PRIMARY KEY(kind, src, dst, ts))"""

# 三个产边触发器（与 _parse_supersede/_parse_refer 同口径，见模块 docstring 1）。
# WHEN 守卫把"账行形态不符"挡在触发器体之外——解析不出边就不产边（绝不猜），
# replay 对同一行按同样口径跳过并计数。
_TRIGGERS = (
    # SUPERSEDE 账行 → superseded_by 边：dst=note 的 by= 段（账行格式
    # gates.supersede："by=<id> reason=<r> invalid_from=<d>[ (defaulted)]"——
    # reason 文本恰好含标记串的病态输入会取错段，evidence 存账行原文可对账，
    # 已知边界见 _parse_supersede 注）。
    """CREATE TRIGGER IF NOT EXISTS rel_gate1_supersede_ins
AFTER INSERT ON ledger_events
WHEN new.gate='gate1' AND new.action='SUPERSEDE' AND new.subject_id<>''
 AND substr(new.note,1,3)='by=' AND instr(new.note,' reason=')>4
 AND instr(new.note,'invalid_from=')>0
BEGIN
    INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, invalid_at, evidence)
    VALUES ('superseded_by', new.subject_id,
            substr(new.note, 4, instr(new.note,' reason=') - 4),
            new.ts,
            substr(new.note, instr(new.note,'invalid_from=') + 13, 10),
            '', new.note);
END""",
    # RESTORE 账行 → 该条目全部未失效的 superseded_by 边落 invalid_at=回滚日。
    """CREATE TRIGGER IF NOT EXISTS rel_gate1_restore_ins
AFTER INSERT ON ledger_events
WHEN new.gate='gate1' AND new.action='RESTORE' AND new.subject_id<>''
BEGIN
    UPDATE rel SET invalid_at=substr(new.ts,1,10)
    WHERE kind='superseded_by' AND src=new.subject_id AND invalid_at='';
END""",
    # REFER 账行（gates 门① dup 分支："重复印证 session=<s>"）→ corroborates 边。
    """CREATE TRIGGER IF NOT EXISTS rel_gate1_refer_ins
AFTER INSERT ON ledger_events
WHEN new.gate='gate1' AND new.action='REFER' AND new.subject_id<>''
 AND substr(new.note,1,length('重复印证 session='))='重复印证 session='
BEGIN
    INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, invalid_at, evidence)
    VALUES ('corroborates', new.subject_id,
            substr(new.note, length('重复印证 session=') + 1),
            new.ts, substr(new.ts,1,10), '', new.note);
END""",
)


def ensure(conn) -> bool:
    """建 rel 表 + 三个产边触发器（幂等）。连接打不开/只读 → False（读侧
    fail-open 的前提：ensure 不在场时查询照常返回空值，绝不抛）。

    触发器 DDL 要求 ledger_events 已在场——正常路径是 open_rw 之后的连接；
    裸库上表能建成而触发器建不成（部分成功），重跑本函数补齐（幂等）。"""
    if conn is None:
        return False
    try:
        conn.execute(_REL_TABLE)
        for ddl in _TRIGGERS:
            conn.execute(ddl)
        return True
    except sqlite3.Error:
        return False


def record(conn, kind: str, src, dst, ts: str = "", valid_at: str = "",
           invalid_at: str = "", evidence: str = "") -> bool:
    """手工落一条边——**仅限**触发器字面量之外的三类边（derived_from/
    merged_into/contradicts；动作接线属后继批次，调用点在 gates）。

    kind 不在 KINDS / 端点为空 → ValueError（fail-closed：错边宁可不落，
    落了就是 trace 里的假关系）；有账行的两类（superseded_by/corroborates，
    LEDGER_BACKED_KINDS）同样 ValueError——它们的事实源是动作账行，手工落
    边会在 replay 的 DELETE 后无账行可重建、静默丢失（2026-11-16 评审）。
    幂等：同 (kind,src,dst,ts) 重入 OR IGNORE。
    事务边界归调用方（不 commit——与账本行同批提交，fts_index.upsert 同契约）。
    → 落成 True；conn 不可用 / ensure 失败 → False（失败必须上浮：通过校验的
    好边无声丢失即假交付，2026-11-16 评审——调用方必须检查返回值）。
    """
    k = str(kind or "")
    if k not in KINDS:
        raise ValueError("rel.record: kind %r 不在 KINDS 枚举内（%s）"
                         % (kind, "|".join(KINDS)))
    if k in LEDGER_BACKED_KINDS:
        raise ValueError("rel.record: kind %r 有账行（账行是唯一事实源，手工落边"
                         "会被 replay 清掉且无账行可重建）——只许经动作账行产边"
                         % k)
    s, d = str(src or "").strip(), str(dst or "").strip()
    if not s or not d:
        raise ValueError("rel.record: 边端点为空（kind=%r src=%r dst=%r）"
                         % (kind, src, dst))
    if conn is None or not ensure(conn):
        return False
    if not ts:
        from . import paths
        ts = paths.now()
    conn.execute("INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, "
                 "invalid_at, evidence) VALUES (?,?,?,?,?,?,?)",
                 (k, s, d, str(ts or ""), str(valid_at or ""),
                  str(invalid_at or ""), str(evidence or "")))
    return True


# ── 重放重建（「删 rel → 重放 → 逐位一致」的本体）────────────────────

def _parse_supersede(note: str):
    """SUPERSEDE 账行 note → (dst, valid_at)；形态不符 → None（绝不猜）。

    与触发器 rel_gate1_supersede_ins 的 SQL 解析**逐段同口径**（两份执行体，
    改任一侧必须同步另一侧——重放一致性断言钉住不分叉）。标记串取**首次
    出现**：reason 文本里恰好含 ' invalid_from=' 的病态输入会取错段——触发器
    侧 SQL 拿不到 rinstr（版本分界），两侧行为必须一致，故 Python 版同用
    find（首次）；evidence 存账行原文，错段可对账可溯源。"""
    if not note.startswith("by="):
        return None
    r = note.find(" reason=")
    if r < 4:
        return None
    k = note.find("invalid_from=")
    if k < 0:
        return None
    return note[3:r], note[k + 13:k + 23]


def _parse_refer(note: str):
    """REFER 账行 note（"重复印证 session=<s>"）→ 会话 id；形态不符 → None。"""
    prefix = "重复印证 session="
    if not note.startswith(prefix):
        return None
    return note[len(prefix):]


def replay(conn) -> dict:
    """重放重建：清掉有账行的两类边（superseded_by/corroborates）→ 从
    ledger_events 动作账行重放重建（幂等）。

    只清这两类：手工边（derived_from/merged_into/contradicts，rel.record 落）
    没有账行可重放，DELETE 全表会把它们永久抹掉（2026-11-16 评审：record 1 条
    derived_from 后 replay 曾 1→0）——原位保留，等接线批次给它们落账源。
    处理序 = **纯 rowid（账行插入序）**，绝不按 ts 排：触发器增量态按写入序
    演化（RESTORE 触发器 UPDATE 的是"此刻已在场"的边），倒填 ts 的账行
    （RESTORE 补记了一个早于 SUPERSEDE 记账时间的 ts，插入序在后）按 ts 排
    会被重放到 SUPERSEDE 之前、UPDATE 扑空——invalid_at 丢失、fingerprint
    与触发器增量态分叉、out['restores']=0（2026-11-16 评审 robustness #2，
    倒填用例钉住）。ledger_events 只追加不删行（账本纪律），rowid 即插入序。
    解析不了/形态不符的账行跳过并计数（与触发器 WHEN 守卫同口径，绝不猜）。
    触发器在场时本函数结果 = 触发器增量态（重放前后 fingerprint 逐位一致
    ——验收判据，测试钉住）。
    错误契约与 fts_index.rebuild 同款、**全段对称**：sqlite3.Error 向上抛
    （静默 no-op = 假绿）——开头 SELECT 曾吞错返回全零 dict、写侧 DELETE
    却 raise，同一函数两种契约（2026-11-16 评审 robustness：只读连接探针
    复现），接线进 reconcile 尾部前统一为都上抛；仅 conn=None（调用方显式
    无连接）返回全零 dict。事务口径同 fts_index.rebuild：调用方无未提交事务
    时自管 BEGIN IMMEDIATE/commit；有则并入调用方事务、不 commit。返回
    {edges, superseded_by, corroborates, restores, skipped}。
    规模界（如实登记，2026-11-30 组修批评审 robustness）：开头一次 fetchall
    把全部 gate1 SUPERSEDE/RESTORE/REFER 账行（SELECT 无 LIMIT）拉进内存，
    账本只增不减、内存占用随账行数线性增长。可接受的前提如实：replay 是
    低频对账操作（触发器缺席期存量补齐 + 「重放→逐位一致」验收，不在热
    路径），行宽=账行 note 原文（本函数不放大、不复制正文）。接线批若把
    replay 接进 reconcile 常驻且账本规模失控，再改游标分批——须先解决
    DELETE→重放的事务一致性（现全段单事务内完成，分批会把中间态暴露给并
    发读者）。
    """
    out = {"edges": 0, "superseded_by": 0, "corroborates": 0,
           "restores": 0, "skipped": 0}
    if conn is None:
        return out
    rows = conn.execute(
        "SELECT ts, action, subject_id, note FROM ledger_events "
        "WHERE gate='gate1' AND action IN ('SUPERSEDE','RESTORE','REFER') "
        "ORDER BY rowid").fetchall()
    ensure(conn)
    own = not conn.in_transaction
    try:
        if own:
            conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM rel WHERE kind IN "
                     "('superseded_by', 'corroborates')")
        for ts, action, subject, note in rows:
            ts, subject, note = str(ts or ""), str(subject or ""), str(note or "")
            if not subject:
                continue
            if action == "SUPERSEDE":
                parsed = _parse_supersede(note)
                if parsed is None:
                    out["skipped"] += 1
                    continue
                conn.execute(
                    "INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, "
                    "invalid_at, evidence) VALUES (?,?,?,?,?,?,?)",
                    ("superseded_by", subject, parsed[0], ts, parsed[1], "", note))
                out["superseded_by"] += 1
            elif action == "RESTORE":
                cur = conn.execute(
                    "UPDATE rel SET invalid_at=? "
                    "WHERE kind='superseded_by' AND src=? AND invalid_at=''",
                    (ts[:10], subject))
                out["restores"] += int(cur.rowcount or 0)
            elif action == "REFER":
                sess = _parse_refer(note)
                if sess is None:
                    out["skipped"] += 1
                    continue
                conn.execute(
                    "INSERT OR IGNORE INTO rel(kind, src, dst, ts, valid_at, "
                    "invalid_at, evidence) VALUES (?,?,?,?,?,?,?)",
                    ("corroborates", subject, sess, ts, ts[:10], "", note))
                out["corroborates"] += 1
        if own:
            conn.commit()
    except BaseException:
        if own and conn.in_transaction:
            conn.rollback()
        raise
    out["edges"] = count(conn)
    return out


# ── 查询（读侧 fail-open：连接/表任何一步读不动 → 空值，绝不抛）────────

def true_at(conn, ident: str, at: str) -> bool:
    """时点真值（蓝图③「时点真值查询」）：条目 `ident` 的正文事实在时点
    `at`（YYYY-MM-DD，与 valid_at/invalid_at 同粒度，字典序即时间序）是否成立。

    判据只走有效时间轴：存在 superseded_by 边 src=ident 且 valid_at≤at 且
    （invalid_at='' 或 >at）→ False（已被取代、取代关系此际仍成立）；其余一律
    True——**fail-open**：无边/表不在场/连接不可用都不判假（取代事实由 rel
    独家承载，没有图数据 = 没有被取代的记录；绝不把"图不知道"当"假"）。
    invalid_from 当天起算失效（与 frontmatter 的 invalid_from 语义一致：
    "从何时起不再成立"）。
    """
    if conn is None:
        return True
    try:
        hit = conn.execute(
            "SELECT 1 FROM rel WHERE kind='superseded_by' AND src=? "
            "AND valid_at<>'' AND valid_at<=? AND (invalid_at='' OR invalid_at>?) "
            "LIMIT 1",
            (str(ident or ""), str(at or ""), str(at or ""))).fetchone()
    except sqlite3.Error:
        return True
    return hit is None


def access(conn) -> dict:
    """④ access 因子的**写入面**数据源：id → 被印证次数（corroborates 出度）。

    一条 REFER 账行（同一事实被另一会话重复写入）= 一次写入面 access；读取
    面 access 仍是 hit_agg（retrieve.hit_stats）——④ 的 salience 合成两源时
    各取各的，不互替。读不动 → {}。"""
    if conn is None:
        return {}
    try:
        return {r[0]: int(r[1]) for r in conn.execute(
            "SELECT src, count(*) FROM rel WHERE kind='corroborates' GROUP BY src")}
    except sqlite3.Error:
        return {}


def trace(conn, ident: str, limit: int = 200) -> dict:
    """一个条目的来龙去脉（R9 §3.2 `memory_trace` 的数据源）：
    {"up": [...], "down": [...]}——up=指向它的边（dst=ident：取代它的新版本、
    印证它的会话），down=它发出的边（src=ident）。每条边
    {kind, other, ts, valid_at, invalid_at, evidence}。limit 收口与
    graphsearch._clip 同语义（2026-11-30 评审：max(1, int(limit)) 把 0=调用方
    明说要空钳成 1 条，是静默变形）——≤0 → 空，正数 = 前 limit 条。
    只读、绝不抛：读败/坏 limit（非数值，int() 在 try 内，二轮评审 2026-11-30——
    CLI 面 type=int 已挡、编程面曾 ValueError 裸抛）一律空账。"""
    out: dict = {"up": [], "down": []}
    ident = str(ident or "").strip()
    if conn is None or not ident:
        return out
    try:
        n = int(limit)
        if n <= 0:
            return out
        for kind, src, dst, ts, va, ia, ev in conn.execute(
                "SELECT kind, src, dst, ts, valid_at, invalid_at, evidence "
                "FROM rel WHERE dst=? OR src=? ORDER BY ts LIMIT ?",
                (ident, ident, n)):
            edge = {"kind": kind, "other": src if dst == ident else dst,
                    "ts": ts, "valid_at": va, "invalid_at": ia, "evidence": ev}
            (out["up"] if dst == ident else out["down"]).append(edge)
    except (sqlite3.Error, ValueError, TypeError):
        return {"up": [], "down": []}
    return out


def fingerprint(conn) -> str:
    """rel 全表逐行哈希（sha256，(kind,src,dst,ts) 序）——「删表→重放→逐位
    一致」的对账判据（fts_index.fingerprint 同款口径）。表不存在/读不动 → ""。"""
    if conn is None:
        return ""
    import hashlib
    h = hashlib.sha256()
    try:
        for row in conn.execute(
                "SELECT kind, src, dst, ts, valid_at, invalid_at, evidence "
                "FROM rel ORDER BY kind, src, dst, ts"):
            for v in row:
                h.update(str(v).encode("utf-8", "replace"))
                h.update(b"\x00")
    except sqlite3.Error:
        return ""
    return h.hexdigest()


def count(conn) -> int:
    """rel 行数（health/体检口径）。读不动 → 0。"""
    if conn is None:
        return 0
    try:
        return int(conn.execute("SELECT count(*) FROM rel").fetchone()[0] or 0)
    except sqlite3.Error:
        return 0
