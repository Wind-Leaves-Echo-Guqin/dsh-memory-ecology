"""kinds —— kind 注册表（门① 词汇表）+ claim-once 领班原语（⑱ 任务记忆）。

两件事放进同一个模块是 M4-G1-2 的工作项边界（files[]：本模块/gates/
tests/test_claim_once.py；评审必改轮新增 root.py——读侧注册点，见下文
「注册是 import 副作用」），不是顺手：⑫ 的「tool-trace=门① kind（M4）」与
⑱ 的「claim 唯一性=ledger 唯一约束+proclock」共用同一个词表面——领班凭据
（claim_ledger.key）与任务记忆条目的 kind 都要过同一套词汇纪律。

## kind 注册（门① 词汇表）

`store.TYPES` 是封闭元组：候选行 `- [kind] text` 在 `store.norm_type` 处
「未知一律塌 semantic」（门① 纪律：不丢条目、不造新词）。原生 kind 的注册
就是把新词**显式**加进这份词汇表——注册后 `- [tool-result] …` 不再塌缩，
detail 的 type 写入与回读 roundtrip 全程保真；未注册的词照旧塌 semantic，
既有行为逐字节不动（sa 契约 golden 钉着门① 载荷）。

**注册是 import 副作用**（模块尾部执行）：gates（门①）与 root（读侧条目
投影，root.item/items → store.norm_type）import 本模块即完成注册——这两个
激活点合起来，凡 import root 或 gates 的进程（cli 全部命令、GUI、门运行器）
词汇表都已扩展（M4 评审必改：此前只有 gates 一个激活点，仅 import root/store
的旁路读进程把 tool-result 读回 semantic）。为什么必须在 import 期而不是
integrate() 里调：`store.norm_type` 出现在**读路径**（load_detail/root.item），
kind 的回读保真要求词汇表在读发生之前就位；import 是唯一确定先于一切调用的
时点。覆盖边界（如实登记）：只 import store、连 root 都不碰的旁路进程（自拼
SQL 的裸脚本）词汇表没有被扩展，tool-result 会被塌成 semantic——读侧注册靠
import 链（root），不做隐式兜底（要兜底就得改 store.py）。

## claim-once（⑱ 任务记忆的领班原语）

蓝图 ⑱ 机制行原文：**claim 唯一性 = ledger 唯一约束 + proclock**。两层各管
一段，缺一不可：
  · **proclock（进程互斥）**：N 个领班争用同一 key 时把临界区串行化——
    恰一成功由「拿到锁的那位先落行」达成，其余在锁层被拒（reason=locked）；
  · **ledger 唯一约束（claim_ledger.key PRIMARY KEY）**：领走事实的持久凭据
    ——锁是保险（进程死锁自解、坏了 fail-open），约束是账：持锁者崩溃后的
    任何重试都撞约束领不走第二遍。
claim-once 语义：一个 key 至多领走一次、**永不复领**——done 终态后行保留
（领班凭据史可审计），再 claim 同 key 仍拒 already-claimed。
"""
from __future__ import annotations

import re
import sqlite3

from . import paths, proclock, store

# ── kind 注册表 ──────────────────────────────────────────────────────

# 原生 kind（M4 起一等公民的词）。⑫ 说的是同一件事的 trace 侧：工具执行的
# 留痕（cmd/exit/路径/错误 token 原样入库——⑯ V7 位置修订，写入面不掩码）。
# 两种拼法在蓝图里都出现过（⑫「tool-trace」、⑱「tool-result」），这里收敛成
# **一个** canonical kind：同一件事两个词就是词汇表双源，塌缩方向定为
# tool-result（⑱ 工作项的命名），tool-trace 拼法经别名表归一。
NATIVE_KINDS = ("tool-result",)

# 别名 → canonical。**只补缺不覆盖**（register 纪律）：store 既有别名指向谁
# 就还是谁，注册不篡改历史词义。
KIND_ALIASES = {
    "tool-trace": "tool-result",
    "tool_trace": "tool-result",
    "toolresult": "tool-result",
    "tool_result": "tool-result",
}

# kind 名合法性（词汇表是全仓门面；候选行解析 `_CAND_RE` 取 [..] 内原文，
# 带 "]" 或空白的词根本到不了解析层）。
_KIND_RE = re.compile(r"^[a-z][a-z0-9-]*$")


def register(kind: str, aliases: tuple[str, ...] = ()) -> bool:
    """把一个 kind 注册进 store 词汇表（幂等）。返回是否本次新注册。

    非法名在注册点就抛 ValueError——垃圾词不塌进 semantic 装作没事，词汇表
    不收它。别名落到 store.TYPE_ALIASES（norm_type 的查表先于 TYPES 成员
    测试，别名拼法在 deposit/候选行两处都会归一到 canonical）。
    """
    k = str(kind or "").strip().lower()
    if not _KIND_RE.fullmatch(k):
        raise ValueError("非法 kind 名：%r（须匹配 ^[a-z][a-z0-9-]*$）" % (kind,))
    fresh = k not in store.TYPES
    if fresh:
        store.TYPES = store.TYPES + (k,)
    for a in aliases:
        a = str(a or "").strip().lower()
        if a and a not in store.TYPE_ALIASES:
            store.TYPE_ALIASES[a] = k
    return fresh


def vocabulary() -> tuple[str, ...]:
    """当前完整词汇表快照（= store.TYPES 现值；观测/测试用，不另立第二份）。"""
    return tuple(store.TYPES)


# 注册副作用：import kinds 即注册（见模块 docstring「为什么在 import 期」）。
for _k in NATIVE_KINDS:
    register(_k, tuple(a for a, c in KIND_ALIASES.items() if c == _k))


# ── claim-once：领班原语（⑱ 机制：ledger 唯一约束 + proclock）────────

# ⑱ 任务记忆的私有面（不是账——R4 纪律：账只有 ledger_events 一张），且
# ledger.py 不在本项 files[]：随本模块在首次 claim 惰性补建（dream.ensure
# 同款纪律，建表 DDL 与私有表注释留在声明它的模块里）。
#   key         领班凭据的主键（ledger 唯一约束的载体）——调用方的确定性
#               任务键（如 handoff:<task-id>）；PRIMARY KEY = 恰一领走。
#   status      claimed → done（两态；done 是终态，行永不删——claim-once）。
_CLAIM_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS claim_ledger(
        key TEXT PRIMARY KEY, claimer TEXT NOT NULL, claimed_at TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'claimed', payload TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_claim_ledger_status ON claim_ledger(status)",
)


def ensure_claims(conn) -> bool:
    """claim_ledger 建表（幂等）。失败返回 False：调用方如实报 unavailable，
    绝不带病写（dream.ensure 同款契约）。

    事务边界（评审必改 4，与 handoff「四步函数不 commit」同题）：表已在场
    零写入；真要补建时**只在调用方不在事务内才 commit**（ledger._ensure_hit_agg
    的 own 形态）——调用方事务里的未提交工作不被本函数提前固化，建表 DDL 随
    调用方事务一起定夺（回滚即下次再建，幂等）。claim 内部调用其后紧跟
    claim 自己的提交点，恰一语义不受此分支影响。
    """
    if conn is None:
        return False
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='claim_ledger'").fetchone():
            return True
        own = not conn.in_transaction
        for stmt in _CLAIM_SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


def _claim_lock_name(key: str) -> str:
    """claim 键 → proclock 锁名（锁名会拼进 .guard/.lock 文件名）。

    key 是调用方的自由串，直接拼会撞 Windows 非法文件名字符（":" 等）。
    可读段 + 指纹段：前者人读，后者承载原始 key 的全信息（不同 key 的锁名
    必不同——同 key 必同名，异 key 指纹段分野，可读段碰撞无害）。
    """
    safe = "".join(ch if ch.isalnum() or ch in "._-" else "-" for ch in key)[:40]
    return "claim-%s-%s" % (safe or "anon", paths.fingerprint(key)[:8])


def claim(root_path, key: str, claimer: str, conn=None, payload: str = "") -> dict:
    """claim-once 领走一个任务键（⑱：proclock 串行化 + ledger 唯一约束兜底）。

    成功 → {"ok": True, key/claimer/claimed_at}；失败 → ok:False + reason：
      · empty-key / no-ledger —— 入参面（conn 必须是可写账本连接，root.connect()
        同源；只读连接 INSERT 会抛，与 dream.claim 同一契约）；
      · locked               —— proclock 拒绝（另一领班在临界区内，holder 带回）；
      · already-claimed      —— 撞唯一约束（key 已被领走，**含 done 终态**——
        永不复领），持有者信息从行里带回。
    INSERT 与 commit 在临界区内完成：放锁前账已落，后续领班进锁后必然撞约束
    而不是读空。proclock degraded（fail-open）时不阻塞——恰一成功单独由唯一
    约束兜底，degraded 旗标如实带回（锁是保险不是闸门，但必须可见）。

    事务边界（显式登记，评审必改 4——与 handoff「四步函数不 commit」相反，
    **本函数是调用方连接上的提交点**）：成功路径 commit 是恰一语义的机制要求
    （不用 savepoint RELEASE：外层事务未提交时行对其它进程不可见，第二领班
    会读空后插成第二行）；代价是调用方事务里已落未提交的 handoff 账行/rel 边
    随本次 commit 一起固化。组合次序契约：把 claim 排在协议步**之后**同事务
    调用（claim 成功=整段一次固化；claim 拒收=不 commit，调用方可整体回滚），
    两条组合语义由 tests/test_claim_once.py 钉住。
    """
    key = str(key or "").strip()
    if not key:
        return {"ok": False, "reason": "empty-key", "key": ""}
    if conn is None:
        return {"ok": False, "reason": "no-ledger", "key": key}
    lock_name = _claim_lock_name(key)
    lock = proclock.acquire(root_path, lock_name)
    if not lock.get("ok"):
        return {"ok": False, "reason": "locked", "key": key,
                "holder": lock.get("holder")}
    try:
        if not ensure_claims(conn):
            return {"ok": False, "reason": "ledger-unavailable", "key": key}
        at = paths.now()
        who = str(claimer or "")[:80]
        try:
            conn.execute(
                "INSERT INTO claim_ledger(key, claimer, claimed_at, status, payload) "
                "VALUES (?,?,?,'claimed',?)",
                (key, who, at, str(payload or "")[:500]))
            conn.commit()
        except sqlite3.IntegrityError:
            # 不 rollback：失败语句已自动回滚，rollback 会连带丢调用方事务里
            # 的未提交工作（claim 只对自己的行负责）。
            row = conn.execute(
                "SELECT claimer, claimed_at, status FROM claim_ledger WHERE key=?",
                (key,)).fetchone()
            return {"ok": False, "reason": "already-claimed", "key": key,
                    "holder": {"claimer": row[0], "claimed_at": row[1],
                               "status": row[2]} if row else {}}
        out = {"ok": True, "key": key, "claimer": who, "claimed_at": at}
        if lock.get("degraded"):
            out["degraded"] = lock["degraded"]
        return out
    finally:
        proclock.release(root_path, lock_name)


def complete(conn, key: str) -> dict:
    """消费完成回执：claimed → done（按 key 单行）。行保留——claim-once 的
    凭据史，永不复领的账面依据。

    异常面（与 claim 的 reason 字典、get 的绝不抛同契约）：表不在场先
    ensure_claims 惰性补建（claim 同款纪律，纯消费库上 no key → not-found
    而非 OperationalError）；sqlite3.Error → {'ok': False,
    'reason': 'ledger-unavailable'}——消费失败如实带 reason 返回，绝不向
    调用方抛裸异常。

    事务边界：**本函数 commit**（提交点，同 claim docstring 的组合契约——
    done 是终态凭据，回执落定即固化；调用方不得把不想固化的挂账带过本函数）。
    """
    key = str(key or "").strip()
    if conn is None:
        return {"ok": False, "reason": "no-ledger", "key": key}
    if not key:
        return {"ok": False, "reason": "empty-key", "key": ""}
    if not ensure_claims(conn):
        return {"ok": False, "reason": "ledger-unavailable", "key": key}
    try:
        cur = conn.execute("UPDATE claim_ledger SET status='done' "
                           "WHERE key=? AND status='claimed'", (key,))
        conn.commit()
    except sqlite3.Error:
        return {"ok": False, "key": key, "reason": "ledger-unavailable"}
    if int(cur.rowcount or 0):
        return {"ok": True, "key": key, "status": "done"}
    row = conn.execute("SELECT status FROM claim_ledger WHERE key=?",
                       (key,)).fetchone()
    return {"ok": False, "key": key,
            "reason": "already-done" if row else "not-found"}


def get(conn, key: str) -> dict | None:
    """领走凭据的观测面（行不存在 → None；只读、绝不抛——观测面坏了不挡班）。
    """
    key = str(key or "").strip()
    if conn is None or not key:
        return None
    try:
        row = conn.execute(
            "SELECT key, claimer, claimed_at, status, payload "
            "FROM claim_ledger WHERE key=?", (key,)).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    return dict(zip(("key", "claimer", "claimed_at", "status", "payload"), row))
