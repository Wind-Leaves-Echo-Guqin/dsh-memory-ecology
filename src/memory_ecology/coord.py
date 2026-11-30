"""coord —— 多 agent 协调原语（M4-G2-1，蓝图㉟「五原语共享一个账本+一把锁」）。

五原语 = lease(TTL)/signal(回执)/checkpoint/watcher(mtime 签名)/action+claim-once
handoff。第五原语（handoff）已在 M4-G1-1 落成（handoff.py，claim-once 走
ux_ledger_handoff_step 唯一索引），本模块只做其余四原语，不重复造交接协议。

## 共享账本（一张 coord 表，四原语各占 kind 分区）

  kind       状态机                      判据
  lease      granted→released/reclaimed  TTL 租约（跨 agent 长互斥）；
             过期接管 = granted→granted（chain 留 takeover 与前主）
  signal     sent→received               回执送达（claim-once，回执恰一份）
  checkpoint saved                       断点续跑（崩溃后新连接读回）
  watcher    watching                    mtime 签名（size:mtime_ns）变更比对

**状态账，不是审计流**（评审必改的取舍，如实登记）：每 (kind,name) 至多一行
（PRIMARY KEY），状态列即当前真相，chain/ts 留**最近一次迁移**的凭据（接管
链/时刻）。曾考虑 append-only 账行流，探针否决：released 后旧 granted 行仍
在表里，部分唯一索引无法区分「在期」与「历史」，恰一兜底退化为纯读后写；
状态账让每次迁移都能写成**条件 UPDATE**（WHERE 带前置状态/token/到期判定，
rowcount 即裁决）——SQLite 写锁序串行化写语句，条件不满足者 rowcount=0，
恰一由库层裁判而非进程内约定（跨进程成立，与 handoff「唯一索引当裁判」
同一哲学：让判官离现场最近）。代价是迁移史只留最近一笔——协调原语的
调用方（编排层）自留过程账，本表只回答「现在谁持有/送到没有/断点在哪」。

**为什么不落 ledger_events**：ledger.py 不在本项 files[]，sys 账的 CHECK 世代
冻结（ledger.ACTIONS 注：新增 kind 必须显式改枚举；SQLite 不改既有表约束，
老库加枚举值即永久 IntegrityError——watermark/dream 的专表决策同一依据）。
coord 表是**无 CHECK 的模块专表**（watermark 同款），随本模块 ensure() 幂等
补建，老库无世代问题。

## 共享锁（一把，两层泛化）

  · **临界区锁**：四原语的每一次状态迁移都在同一把 proclock「coord」字节锁
    的临界区内完成（proclock 泛化：同机制、新守卫名）。**不共用「gate」名**，
    理由如实登记：coord 的临界区只碰 coord 一张私有表，与门班/dream 班的写面
    不相交；共用 gate 名会把两边互相变成阻塞源（dream 班持锁期间所有协调
    原语拒绝服务）。eco.db 文件级并发安全仍由 WAL + busy_timeout + 短事务
    承担，不变量 2（单写入方排队）管的是四门/dream 的多步写序列，这里没有
    跨表多步序列。
  · **长互斥**：lease 本身就是「泛化后的锁」——proclock 管进程内临界区
    （OS 字节锁、进程死自解），lease 管跨 agent 的长互斥（TTL 保持有者崩溃
    后资源自解，过期接管/回收走账）。锁语义从「进程在场」泛化到「TTL 在期」。

fail-open 兜底：锁目录只读等环境故障时 proclock 放行并带 degraded——此时
迁移的**条件 UPDATE**（状态前置/token/到期判定进 WHERE）仍由 SQLite 写锁序
仲裁，竞态败方 rowcount=0 → {ok:False}；无历史的首次立租走 INSERT，撞
PRIMARY KEY 即败方（IntegrityError → {ok:False}）。双主/双回执在锁与语句
两层都到不了「都成功」。

## 读写分界（评审必改）

  - **写 = root**：迁移函数收 Root（临界区锁要 root.path），每函数自带
    完整事务（commit 在锁内，rollback 兜异常）——与 dream.run 同契约。
  - **读 = conn**：投影函数收连接（只 SELECT，绝不写库、不取锁），
    只读连接（root.connect_ro）照常可跑；表缺席 fail-open 返回
    found:False，绝不抛（handoff.report 同口径）。

已知边界（如实登记，不硬凑）：
  - TTL 口径 = **秒精度**本地 ISO 串（paths.now 同源），字典序即时间序；
    expires_at = 立租时刻 + ttl 秒。亚秒级 TTL 不承诺（秒精度截断）。
  - lease_acquire/reclaim/signal_send 收可选 ``now``（ISO 串）——TTL/时刻
    判定的显式测试缝，生产调用方不传（默认 paths.now()）；格式不同源时
    比较行为未定义，调用方自负。
  - **顺序检查是读后写**：临界区内单写者下无窗口；锁 fail-open 降级时由
    条件 UPDATE 的 rowcount 兜「恰一」，兜不住的乱序（如先 receive 后
    send）按状态机返回 ok:False——机制层不替编排层兜底（handoff 同纪律）。
  - **无内建淘汰**（grep "DELETE FROM" = 0 实证，M4-G2 组修第3轮登记）：coord 是
    状态账，released/received/reclaimed/checkpoint/watcher 行按 (kind,name)
    实例数永久累积，且 _name 不截断——账行生命周期（清库/归档）归调用方
    （编排层），机制层不替编排层定淘汰策略。
  - **自由文本不经 PII 网关**：signal payload 与 checkpoint data 直落
    coord.data 列（≤2000 截断），不经 pii.write_reject（handoff evidence/
    note 同款已知边界，见 CHANGELOG M4-G1 三轮③b）——敏感正文 eco.db 直
    读可见，调用方自行脱敏后再落账。
  - 四场景验收套（上限表㉟判据）在 tests/test_coord.py：争用互斥恰一成功 /
    送达 / 过期接管 / 崩溃回收。
"""
from __future__ import annotations

import os
import sqlite3

from . import paths, proclock

# proclock 守卫名（「一把锁」）：四原语全部迁移共用；guard 文件
# <root>/.eco/locks/coord.guard 永不删除（proclock 纪律）。
LOCK_NAME = "coord"

# 内容列截断口径（payload/快照/签名入 data 列；与 handoff evidence 同级——
# 全文归调用方工件，coord 账只留投影所需的截断原文）。
_DATA_MAX = 2000


# ── 共享账本（建表；PRIMARY KEY=实例身份=INSERT 撞名的兜底裁判）────────

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS coord(
        kind TEXT NOT NULL, name TEXT NOT NULL, state TEXT NOT NULL,
        owner TEXT NOT NULL DEFAULT '', token TEXT NOT NULL DEFAULT '',
        expires_at TEXT NOT NULL DEFAULT '', data TEXT NOT NULL DEFAULT '',
        chain TEXT NOT NULL DEFAULT '', ts TEXT NOT NULL,
        PRIMARY KEY(kind, name))""",
)


def ensure(conn) -> bool:
    """coord 表建表（幂等；dream.ensure/store._ensure_candidate_stage 同款
    纪律）。失败返回 False：调用方如实报 unavailable，绝不带病写。"""
    try:
        for stmt in _SCHEMA:
            conn.execute(stmt)
        conn.commit()
        return True
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        return False


# ── 内部件：校验 / 读行 / 迁移 / 临界区 ──────────────────────────────

def _name(x) -> str:
    """原语实例名的统一拼法（读写两侧同一函数；**不截断**——handoff._tid
    同一教训：截断必然造成读写分叉）。空名 fail-closed。"""
    n = str(x or "").strip()
    if not n:
        raise ValueError("coord: 原语实例名不能为空")
    return n


def _who(x, fn: str) -> str:
    """持有者/发送者/接收者 id：协调语义要求可归因（恰一/送达的账面凭据），
    空者 fail-closed。同不截断口径。"""
    w = str(x or "").strip()
    if not w:
        raise ValueError("coord.%s: owner 不能为空（协调事件必须可归因）" % fn)
    return w


def _ttl(ttl_s) -> float:
    t = float(ttl_s)
    if not t > 0:
        raise ValueError("coord.lease_acquire: ttl 必须为正（秒精度口径，"
                         "got %r）" % (ttl_s,))
    return t


def _expires(base_ts: str, ttl: float) -> str:
    """到期时刻 = 基准时刻 + ttl（本地 ISO 秒精度串，与 paths.now 同源——
    字典序即时间序）。基准串不同源时 ValueError 上浮（不猜格式）。"""
    from datetime import datetime, timedelta
    return (datetime.fromisoformat(base_ts)
            + timedelta(seconds=ttl)).isoformat(timespec="seconds")


def _token(name: str, owner: str, ts: str) -> str:
    """持有凭据（释放的产权证明）：sha1 指纹 + 进程熵——同一秒同主重复立租
    也不串号；接管后新 token ≠ 旧 token，旧主的 release 被拒（stale-token）。"""
    return paths.fingerprint("lease", name, owner, ts, os.urandom(8).hex())


def _row(conn, kind: str, name: str, fail_open: bool = True) -> dict | None:
    """(kind,name) 的当前行（状态账：一行即当前真相）。

    fail_open=True（默认，只读投影口径）：读不动/表缺席 → None，绝不抛。
    fail_open=False（**写路径判定口径**，M4-G1 二轮必改、M4-G2 二轮收口全量）：
    读失败原样上浮 sqlite3.Error——写路径把「读不动」并进「缺席」语义是假
    答案：lease_release 会把在期租约报成 not-held（持有方据 lease_peek 真相
    held=True 会重复释放/误判资源空闲）、signal_receive 误报 no-signal、
    watcher_changed 误报「未立基线」、lease_acquire 预检把在账（含已到期）
    租约误报 another-holder、_grant 分发读把重挂在账行误诊
    coord-unique-backstop。None 只保留一个含义：表里真无此行。
    """
    try:
        r = conn.execute(
            "SELECT state, owner, token, expires_at, data, chain, ts "
            "FROM coord WHERE kind=? AND name=?", (kind, name)).fetchone()
    except sqlite3.Error:
        if not fail_open:
            raise
        return None
    if r is None:
        return None
    return {"state": str(r[0] or ""), "owner": str(r[1] or ""),
            "token": str(r[2] or ""), "expires_at": str(r[3] or ""),
            "data": str(r[4] or ""), "chain": str(r[5] or ""),
            "ts": str(r[6] or "")}


def _mutate(root, fn) -> dict:
    """临界区模板（「一把锁」的机制面）：持 coord 字节锁 → 建表 → fn(conn)
    单事务 → 提交 → 放锁。fn 只迁移不 commit；迁移一律**条件 UPDATE**（前置
    状态/凭据/到期判定进 WHERE）——锁 fail-open 降级时 rowcount 仍由 SQLite
    写锁序仲裁。绝不吞 sqlite 层竞态：锁被占 → {ok:False, locked:True}（零
    写入退出，dream.run 同口径）；PRIMARY KEY 撞名（无历史首租的竞态败方）→
    回滚后 {ok:False}；fn 抛 ValueError（调用方错误）→ 回滚后原样上浮；
    其余异常回滚后上浮（不吞）。
    """
    if getattr(root, "readonly", False):
        return root.readonly_payload()
    lock = proclock.acquire(root.path, LOCK_NAME)
    if not lock.get("ok"):
        # 败形超集（评审必改：held 键全败形齐备——held=False 明示「无人持有
        # 资源，只是临界区被占」，防止被误读为资源被持）。
        return {"ok": False, "held": False, "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-coord-transition-in-progress"}
    try:
        conn = root.connect()
        try:
            if not ensure(conn):
                return {"ok": False, "error": "coord-tables-unavailable"}
            out = fn(conn)
            conn.commit()
            return out
        except sqlite3.IntegrityError as exc:
            # PRIMARY KEY 撞名 = 无历史 INSERT 的竞态败方（锁降级时库层裁判
            # 接管）。本事务可能已有半截迁移——整笔回滚，不留半状态。
            try:
                conn.rollback()
            except sqlite3.Error:
                pass
            return {"ok": False, "reason": "coord-unique-backstop",
                    "detail": str(exc)[:160]}
        except BaseException:
            try:
                conn.rollback()
            except sqlite3.Error:
                pass
            raise
        finally:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    finally:
        proclock.release(root.path, LOCK_NAME)


def _grant(conn, kind: str, name: str, state: str, **cols) -> None:
    """无条件迁移（INSERT 首行 / UPDATE 后续行）——只在判定完成后的临界区
    内调用；「恰一」的条件判定不在这里（在各 fn 的 WHERE/前置检查）。行分发
    读 strict（fail_open=False）：读失败原样上浮 sqlite3.Error，不借「假
    无历史」走 INSERT 撞 PRIMARY KEY——checkpoint_save/watcher_watch 重挂
    在账行遇瞬时读失败会被 _mutate 误诊 coord-unique-backstop（真语义
    「读不动，可重试」），诊断失真（M4-G2 二轮必改，与 signal_send 预检
    同口径）。"""
    row = {"kind": kind, "name": name, "state": state, "owner": "",
           "token": "", "expires_at": "", "data": "", "chain": "",
           "ts": paths.now()}
    row.update(cols)
    row["data"] = str(row["data"])[:_DATA_MAX]
    if _row(conn, kind, name, fail_open=False) is None:
        conn.execute(
            "INSERT INTO coord(kind, name, state, owner, token, expires_at, "
            "data, chain, ts) VALUES (?,?,?,?,?,?,?,?,?)",
            tuple(row[k] for k in ("kind", "name", "state", "owner", "token",
                                   "expires_at", "data", "chain", "ts")))
    else:
        conn.execute(
            "UPDATE coord SET state=?, owner=?, token=?, expires_at=?, "
            "data=?, chain=?, ts=? WHERE kind=? AND name=?",
            tuple(row[k] for k in ("state", "owner", "token", "expires_at",
                                   "data", "chain", "ts", "kind", "name")))


# ── 原语 1：lease(TTL) —— 跨 agent 长互斥 ────────────────────────────

def lease_acquire(root, name: str, owner: str, ttl_s: float = 30.0,
                  now: str | None = None) -> dict:
    """立租约（非阻塞）。→ {ok, token, expires_at}；被占（在期且未到期）→
    {ok:False, held:True, owner, expires_at}。**败形超集**（评审登记）：
    全部 ok:False 形都带 held 键——held:True = 资源被持（another-holder，
    锁降级竞态败方并入此形）；held:False = 临界区被占
    （another-coord-transition-in-progress，非资源持有，勿误读为有人持租）。
    预检行读 strict（fail_open=False，M4-G2 二轮必改）：读失败原样上浮
    sqlite3.Error，不借「假无历史」走 INSERT——在账（含已到期）租约遇瞬时
    读失败曾被误报 {ok:False, held:True, reason:'another-holder'}，与
    lease_peek 真相（held=False/expired=True，应走过期接管）矛盾：held:True
    是假凭据、「接管」被伪装成「被占」。

    到期（或已释放/回收/无历史）即立——前一状态为 granted 时走**过期接管**：
    UPDATE 的 WHERE 带「granted ∧ 已到期」判定（锁降级时 rowcount 仍仲裁），
    chain 记 takeover 与前主，返回 took_over 旗标。恰一成功：临界区内单写者
    + 条件 UPDATE 双层（见模块 docstring「共享锁」）。
    """
    name, owner = _name(name), _who(owner, "lease_acquire")
    ttl = _ttl(ttl_s)
    ts = str(now or "").strip() or paths.now()
    expires = _expires(ts, ttl)

    def fn(conn):
        # 预检 strict（写路径判定口径）：读失败上浮，不并进「无历史」。
        row = _row(conn, "lease", name, fail_open=False)
        if row and row["state"] == "granted" and row["expires_at"] > ts:
            return {"ok": False, "held": True, "owner": row["owner"],
                    "expires_at": row["expires_at"],
                    "reason": "another-holder"}
        prev, prev_owner = (row["state"], row["owner"]) if row else ("", "")
        token = _token(name, owner, ts)
        if row is None:
            # 无历史首租：INSERT（锁降级时的兜底裁判 = PRIMARY KEY 撞名，
            # 竞态败方 IntegrityError → 并入 another-holder 败形超集——
            # 先手已落一行在期租约，败方如实报 held:True + 持有者信息；
            # INSERT 是单语句，失败即零半截写入，本事务可干净提交空转）。
            try:
                _grant(conn, "lease", name, "granted", owner=owner,
                       token=token, expires_at=expires)
            except sqlite3.IntegrityError:
                # 此处的行读保持投影口径（唯一例外，如实登记）：held:True 已由
                # PRIMARY KEY 撞名在库层坐实（行必然在场），_row 只补 owner/
                # expires_at 富化——读失败也不得把「撞名=有人在册」降成别的形。
                other = _row(conn, "lease", name) or {}
                return {"ok": False, "held": True,
                        "owner": str(other.get("owner") or ""),
                        "expires_at": str(other.get("expires_at") or ""),
                        "reason": "another-holder"}
            return {"ok": True, "token": token, "expires_at": expires,
                    "took_over": False}
        # 行在（released/expired/reclaimed/granted-but-expired）：条件 UPDATE
        # 一步到位——WHERE 复述「可立租」判定（非在期 或 已到期），锁降级时
        # rowcount 仍由 SQLite 写锁序仲裁，双主都到不了 rowcount=1。
        chain = ("takeover:" + prev_owner) if prev == "granted" \
            else ("after:" + prev)
        cur = conn.execute(
            "UPDATE coord SET state='granted', owner=?, token=?, "
            "expires_at=?, data='', chain=?, ts=? "
            "WHERE kind='lease' AND name=? AND "
            "(state!='granted' OR expires_at<=?)",
            (owner, token, expires, chain, ts, name, ts)).rowcount
        if cur != 1:
            return {"ok": False, "held": True,
                    "reason": "coord-unique-backstop"}
        return {"ok": True, "token": token, "expires_at": expires,
                "took_over": prev == "granted"}

    return _mutate(root, fn)


def lease_release(root, name: str, token: str) -> dict:
    """还租约：token 产权匹配的在期租约 → 落 released。
    不在场/已还 → {ok:False, not-held}；接管已发生（token 陈旧）→
    {ok:False, stale-token}——过期接管的另一半：旧主管不了新主的租约。
    UPDATE 的 WHERE 带 token 判定（锁降级时库层仲裁，产权不过关即 0 行）。
    行读失败上浮 sqlite3.Error（_row fail_open=False），不误报 not-held。"""
    name, token = _name(name), str(token or "").strip()

    def fn(conn):
        row = _row(conn, "lease", name, fail_open=False)
        if row is None or row["state"] != "granted":
            return {"ok": False, "reason": "not-held"}
        if row["token"] != token:
            return {"ok": False, "reason": "stale-token", "owner": row["owner"]}
        cur = conn.execute(
            "UPDATE coord SET state='released', token='', data='', "
            "chain='released', ts=? WHERE kind='lease' AND name=? "
            "AND state='granted' AND token=?",
            (paths.now(), name, token)).rowcount
        if cur != 1:   # 锁降级时的库层仲裁（正常路径到不了这里）
            return {"ok": False, "reason": "coord-unique-backstop"}
        return {"ok": True}

    return _mutate(root, fn)


def reclaim(root, now: str | None = None) -> dict:
    """崩溃回收（批量清道夫）：全部「granted 且已到期」的租约迁移为
    reclaimed（chain 记回收时刻）。持有者崩溃（无 release）后 TTL 一到，
    资源由本函数显式回收——不等下一个 lease_acquire 的惰性接管。→
    {ok, reclaimed:[名], n}。条件 UPDATE 的 WHERE 带到期判定（锁降级时
    rowcount 仲裁，不误伤在期活主）。批量 SELECT 不吞 sqlite3.Error
    （M4-G2 二轮必改——写路径「读不动≠缺席」纪律对本函数同款生效）：表
    真缺席已由 _mutate 的 ensure 收口为 coord-tables-unavailable，走到
    本函数的 SELECT 还翻车只可能是读不动（busy/locked 等瞬时故障），
    原样上浮 sqlite3.Error，不误诊「表不可用」（修前曾把读失败吞成
    {ok:False, error:'coord-tables-unavailable'}，可重试的库故障被误报
    成结构性缺席）。"""
    ts = str(now or "").strip() or paths.now()

    def fn(conn):
        rows = conn.execute(
            "SELECT name FROM coord WHERE kind='lease' AND "
            "state='granted' AND expires_at<=?", (ts,)).fetchall()
        names = []
        for (nm,) in rows:
            cur = conn.execute(
                "UPDATE coord SET state='reclaimed', token='', "
                "chain=?, ts=? WHERE kind='lease' AND name=? AND "
                "state='granted' AND expires_at<=?",
                ("reclaimed-at:" + ts, ts, nm, ts)).rowcount
            if cur == 1:
                names.append(nm)
        return {"ok": True, "reclaimed": names, "n": len(names)}

    return _mutate(root, fn)


def lease_peek(conn, name: str) -> dict:
    """租约现状（只读投影：当前行 + TTL 到期判定）。表缺席 →
    {found:False, held:False}，绝不抛。"""
    row = _row(conn, "lease", _name(name))
    if row is None:
        return {"found": False, "held": False}
    expired = bool(row["expires_at"]) and row["expires_at"] <= paths.now()
    return {"found": True, "state": row["state"],
            "held": row["state"] == "granted" and not expired,
            "owner": row["owner"], "expires_at": row["expires_at"],
            "expired": row["state"] == "granted" and expired,
            "ts": row["ts"]}


# ── 原语 2：signal(回执) —— claim-once 送达 ──────────────────────────

def signal_send(root, name: str, payload: str = "", sender: str = "",
                now: str | None = None) -> dict:
    """发信号（幂等）：同名信号已存在（sent/received）→
    {ok:False, reason:'already-sent'}——重复投递不覆盖、不重置回执，
    对接收方零扰动（送达恰一次的发送半边）。now 参数口径同 lease_acquire
    （测试缝，生产不传；发送时刻记在 chain）。行读失败上浮 sqlite3.Error
    （_row fail_open=False，三轮必改）——预检借投影 fail-open 会把瞬时读
    失败并进「无历史」，重复投递走 INSERT 撞 PRIMARY KEY 被误诊为
    coord-unique-backstop（真语义 already-sent/可重试，诊断失真）。"""
    name = _name(name)
    sender = _who(sender, "signal_send")
    ts = str(now or "").strip() or paths.now()

    def fn(conn):
        row = _row(conn, "signal", name, fail_open=False)
        if row:
            return {"ok": False, "reason": "already-sent",
                    "state": row["state"]}
        _grant(conn, "signal", name, "sent", owner=sender, data=payload,
               chain="sent-at:" + ts)
        return {"ok": True}

    return _mutate(root, fn)


def signal_receive(root, name: str, receiver: str = "") -> dict:
    """收信号（claim-once 送达）：sent 在场 → 迁移为 received（回执），
    携带 payload 与发送者；已领走/未发送 → {ok:False}。UPDATE 的 WHERE 带
    state='sent' 判定（锁降级时 rowcount 仲裁）——第二份回执到不了
    rowcount=1，回执恰一份跨进程成立。"""
    name = _name(name)
    receiver = _who(receiver, "signal_receive")

    def fn(conn):
        row = _row(conn, "signal", name, fail_open=False)   # 读失败上浮，不误报 no-signal
        if row is None:
            return {"ok": False, "reason": "no-signal"}
        if row["state"] != "sent":
            return {"ok": False, "reason": "already-received",
                    "receiver": row["owner"]}
        cur = conn.execute(
            "UPDATE coord SET state='received', owner=?, chain=?, ts=? "
            "WHERE kind='signal' AND name=? AND state='sent'",
            (receiver, "received-for:" + row["owner"],
             paths.now(), name)).rowcount
        if cur != 1:   # 锁降级时的库层仲裁（正常路径到不了这里）
            return {"ok": False, "reason": "coord-unique-backstop"}
        return {"ok": True, "data": row["data"], "sender": row["owner"]}

    return _mutate(root, fn)


def signal_peek(conn, name: str) -> dict:
    """信号/回执现状（只读投影）。"""
    row = _row(conn, "signal", _name(name))
    if row is None:
        return {"found": False}
    return {"found": True, "state": row["state"], "payload": row["data"],
            "sender": row["owner"] if row["state"] == "sent" else "",
            "receiver": row["owner"] if row["state"] == "received" else "",
            "ts": row["ts"]}


# ── 原语 3：checkpoint —— 断点续跑 ───────────────────────────────────

def checkpoint_save(root, name: str, data: str, owner: str = "") -> dict:
    """存检查点：覆盖式落当前快照（状态账一行一真相，chain 留最近落点）。
    job 崩溃后任意新连接 checkpoint_load 读回最后落盘的断点（崩溃回收的
    续跑半边）。**超限 fail-closed**（评审必改）：data 超 _DATA_MAX 拒绝
    {ok:False, reason:'checkpoint-too-large'}，绝不截断落账——检查点是
    「崩溃后靠它续跑」的主存储，静默截断 = 读回残缺状态照常续跑（signal
    的截断口径不适用：payload 失真可由发送方重发兜底，断点截断兜不了；
    超限全文归调用方工件，与 signal 同纪律）。"""
    name = _name(name)
    owner = str(owner or "").strip()
    data = str(data or "")
    if len(data) > _DATA_MAX:
        return {"ok": False, "reason": "checkpoint-too-large",
                "max": _DATA_MAX, "size": len(data)}

    def fn(conn):
        _grant(conn, "checkpoint", name, "saved", owner=owner, data=data)
        return {"ok": True}

    return _mutate(root, fn)


def checkpoint_load(conn, name: str) -> dict:
    """读回最新检查点（只读投影；表缺席/无历史 → {found:False}，绝不抛）。"""
    row = _row(conn, "checkpoint", _name(name))
    if row is None:
        return {"found": False}
    return {"found": True, "data": row["data"], "owner": row["owner"],
            "ts": row["ts"]}


# ── 原语 4：watcher(mtime 签名) —— 变更观察 ──────────────────────────

def _sig(path) -> tuple[str, bool]:
    """mtime 签名 = ``size:mtime_ns``（蓝图㉟「watcher=mtime 签名」；
    size 并入是因为部分文件系统 mtime 粒度粗，字节级追加必须可见）。
    → (签名, gone)。文件不在场 → ("", True)——删除本身是变更。"""
    try:
        st = os.stat(str(path))
    except OSError:
        return "", True
    return "%d:%d" % (st.st_size, st.st_mtime_ns), False


def watcher_watch(root, name: str, path) -> dict:
    """立观察基线（重挂 = ack：变更处理后重新 watch 即刷新基线）。目标文件
    不在场 → ValueError（fail-closed：对不存在的文件立基线是调用方错误，
    与「文件被删」的 changed 语义不可混）。"""
    name = _name(name)
    sig, gone = _sig(path)
    if gone:
        raise ValueError("coord.watcher_watch: 目标文件不在场（%s）——"
                         "对不存在的文件立基线是调用方错误" % (path,))

    def fn(conn):
        _grant(conn, "watcher", name, "watching", data=sig)
        return {"ok": True, "sig": sig}

    return _mutate(root, fn)


def watcher_changed(conn, name: str, path) -> dict:
    """签名比对（只读，不落账——比对不是迁移）：当前签名 ≠ 基线即 changed。
    未 watch 过 → ValueError（与 lease_peek 的 fail-open 不同：观察未见基线
    时「没变」是假答案，宁可不答）。文件被删 → {changed:True, gone:True}。
    **缺席与读不动分开**（M4-G1 二轮必改）：coord 表真缺席（fresh 库，
    sqlite_master 在场探测）才是「从未 watch」→ ValueError；表在场但行读
    失败（busy/locked 等瞬时故障）上浮 sqlite3.Error，不借缺席语义误报
    「未立基线」。"""
    absent = conn.execute("SELECT 1 FROM sqlite_master "
                          "WHERE type='table' AND name='coord'").fetchone()
    if absent is None:
        raise ValueError("coord.watcher_changed: %s 未立基线（先 "
                         "watcher_watch）——无基线时「没变」是假答案" % name)
    row = _row(conn, "watcher", _name(name), fail_open=False)
    if row is None:
        raise ValueError("coord.watcher_changed: %s 未立基线（先 "
                         "watcher_watch）——无基线时「没变」是假答案" % name)
    sig, gone = _sig(path)
    return {"changed": gone or sig != row["data"], "gone": gone,
            "sig": sig, "prev": row["data"], "since": row["ts"]}
