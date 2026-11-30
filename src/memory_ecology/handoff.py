"""handoff —— 跨会话交接协议一等原语（M4-G1-1，蓝图⑱「四步全落 rel+账本，
Report 只读投影」）。

四步沿用上限表⑱出处 powercontext 的生命周期命名（Work Contract → Prepared
Handoff → Acknowledgement → Task Outcome），每步落**一行 sys 账 + 一条 rel 边**，
协议状态没有自己的表——账行与边就是唯一真相源：

  1. contract 工作契约：发起会话 A 立契（交接什么、边界在哪）。
  2. prepare  预备交接：A 备好边界快照，交接物成形（待领）。
  3. ack      接续确认：承接会话 B 领走——claim-once，第二份 ack 被
     ux_ledger_handoff_step 唯一索引在库层拒收（跨进程同样成立；蓝图⑱
     「claim 唯一性=ledger 唯一约束+proclock」的 proclock 半边属 claim-once
     原语工作项，本模块不重复造锁）。
  4. outcome  任务结果：终态落账（completed/failed/abandoned，枚举封死）。

rel 边走既有 derived_from（演化，src=新、dst=来源——rel.KINDS 唯一事实源
不为本项扩词，rel.py 不在改动清单）；端点词汇是本模块引入的登记项，如实
写明：任务节点 = 任务 id 本身，步节点 = ``<task>#<step>``，边构成演化链
（与 powercontext 的 ARTIFACT_ID@REVISION 修订链同构）：

    contract:  task           → 发起会话        （工作契约源自会话 A）
    prepare:   task#prepare   → task            （预备交接演化自契约）
    ack:       task#ack       → task#prepare    （接续确认演化自预备交接）
    outcome:   task#outcome   → task#ack        （结果演化自接续）

**Report = 只读投影**：report()/pending() 只做 SELECT，从账行 + rel 边推导
各任务的步位/状态/会话/结果，**零并行存储、绝不写库**（只读连接上照常可跑
——tests/test_handoff.py 用 ro 连接跑 report 钉住）。

事务边界归调用方：四步函数不 commit——账行与边同事务，调用方回滚则两处
一起回滚（rel.record/fts_index.upsert 同契约）。

已知边界（如实登记，不硬凑）：
  - **账本 CHECK 世代**：handoff 四 kind 烘进新库的 CHECK；R4 世代冻结的老库
    落任何 handoff 账行即 IntegrityError（ledger.py ACTIONS 注同源教训）——
    与「老库等显式迁移」的 root 纪律一致，本模块不做隐式 schema 改造；_land
    把 UNIQUE（该步已落）与 CHECK（世代拒收）分开译码，不把「协议被拒」
    误报成「协议已被领走」。
  - **任务/会话 id 不截断**（_tid）：读写两侧同一拼法，>80 字符的 id 照常
    全生命周期可查——截断口径下写侧截、读侧全，prepare 永远找不到 contract。
  - **顺序检查是读后写**：prepare/ack/outcome 的前驱在场检查走 SELECT，进程
    内单写者下无窗口（不变量 2）；跨进程的乱序竞态由唯一索引兜住「同步重复」
    这一半，「先 outcome 后 contract」这类跨进程乱序不在库层设防——协议的
    调用方（会话编排）是顺序的，机制层不替编排层兜底。
  - **'#' 节点撞名（只读投影面）**：步节点 = ``<task>#<step>`` 是拼接词汇，
    任务字面名自带 ``#`` 时跨任务撞串——任务名叫 ``a#prepare`` 的 contract
    节点与任务 ``a`` 的 prepare 步节点同串，_chain 演化链把两任务的边并进
    同一投影（探针实测：task a#prepare 的 chain 混入 a#prepare→a 边）。仅
    污染投影/报告面，不破 claim-once、不写坏账本（账行主键=subject_id+
    action，互不相干）；任务 id 约定避开 ``#`` 即免（编排层纪律）。
  - **PII 拒收网关不覆盖 handoff 自由文本**：contract/prepare 的 evidence
    （≤2000）/note（≤500）直落 ledger_events，不经 pii.write_reject
    （pii.py:244；本文件零 pii 引用，grep 实证），敏感正文写进契约/快照即
    永久留存。缓解：sys 账不进注入面（inject.py 零 ledger_events SELECT、
    serve.build_registry 只映射命令面，grep 实证）——留存的正文不会被投喂
    回提示词，但 eco.db 直读可见；敏感正文调用方自行脱敏后再立契。
  - **claim-once ≠ claim-by-authorized**：ack 的承接方（session）是调用方
    自报字符串，无凭证绑定——任何知道任务 id 的写连接都能抢 ack，得手即
    永久锁死合法承接方（唯一索引只认「先到」，不认「该到」）。跨进程恰一
    成立、授权恰一不成立；需要授权绑定的编排层须在调用前自校身份（机制层
    不替编排层兜底，同「顺序检查是读后写」纪律）。
"""
from __future__ import annotations

import sqlite3

# 四步（账行 action 名 = "handoff."+步名；与 ledger.ACTIONS["sys"] 一字不差——
# 枚举唯一事实源在 ledger，这里只作读侧过滤词表，test_handoff 钉住子集关系）。
STEPS = ("contract", "prepare", "ack", "outcome")

# 终态枚举（fail-closed：结果不进枚举就落不了账，不收自由文本）。
OUTCOMES = ("completed", "failed", "abandoned")

_NOTE_MAX = 500     # 与 ledger 各落账助手的 note 截断口径一致
_EVIDENCE_MAX = 2000  # 契约/快照/结果原文入 evidence 列（截断；全文归调用方的工件）


def _tid(x) -> str:
    """任务/会话 id 的统一拼法（读写两侧**同一函数**，评审必改）：
    str+strip，**不截断**——ledger 的 id 列（target/subject_id）无长度约束、
    gate_log 等助手同不截断口径。截断必然造成读写分叉（写侧落截断值、读侧
    拿全长查 → prepare 的前驱检查/report(task) 永远查不到自己的行），且前
    80 字符相同的任务会在 ux_ledger_handoff_step 上互撞——统一不截断，两个
    后果一起消掉。"""
    return str(x or "").strip()


def _node(task: str, step: str | None = None) -> str:
    """rel 端点节点：任务节点 = 任务 id，步节点 = ``<task>#<step>``。"""
    return str(task) if step is None else "%s#%s" % (task, step)


def _action(step: str) -> str:
    return "handoff." + step


def _steps(conn, task: str) -> list[dict]:
    """某任务已落的账行（rowid 序=落账序；只读 SELECT）。

    **读失败上浮 sqlite3.Error，不吞**（M4-G1 二轮必改）：本函数全库唯一
    消费方是 _land 的写路径前驱检查，借只读投影的 fail-open（读不动 →
    []）会把连接 busy/locked 等瞬时读失败误诊成「前驱步未落」的确定性
    协议违约（CLI 译 exit 5 handoff-rejected）——可重试的库故障伪装成
    协议坏了，编排层据此不重试。两种失败形态分开：协议违约走 _land 的
    ValueError，库故障走 sqlite3.Error 原样上浮（cli main 兜底译
    internal/exit 4）。
    """
    rows = conn.execute(
        "SELECT action, ts, target, note, evidence FROM ledger_events "
        "WHERE gate='sys' AND action IN (%s) AND subject_id=? "
        "ORDER BY rowid" % ",".join("?" * len(STEPS)),
        (*(_action(s) for s in STEPS), _tid(task))).fetchall()
    return [{"step": str(a)[len("handoff."):], "ts": str(ts or ""),
             "session": str(t or ""), "note": str(n or ""),
             "evidence": str(e or "")}
            for a, ts, t, n, e in rows]


def _land(conn, step: str, task: str, session: str, note: str = "",
          evidence: str = "") -> dict:
    """四步共用的落账体：前驱检查 → sys 账行 → rel 边（同事务，不 commit）。

    前驱不在场 / 步已落（唯一索引 UNIQUE）/ 账本 CHECK 世代拒收 → ValueError，
    fail-closed：乱序或重复的交接宁可不落，落了就是假协议。IntegrityError
    按约束类型译码（评审必改）：UNIQUE=该步已落；CHECK=老库枚举世代不含
    handoff 四 kind（docstring「账本 CHECK 世代」边界）——两者混诊会把
    「协议被拒」误报成「协议已被领走」，误导调用方。
    """
    if conn is None:
        raise ValueError("handoff.%s: conn 不可用（写路径拒绝 no-op）" % step)
    task, session = _tid(task), _tid(session)
    if not task or not session:
        raise ValueError("handoff.%s: 任务 id 与会话 id 都不能为空" % step)
    i = STEPS.index(step)
    # 前驱节点：prepare 的前驱是契约节点（=任务节点本身，见模块 docstring 边链），
    # 其余步的前驱是上一步节点。
    prev_node = _node(task) if i == 1 else _node(task, STEPS[i - 1])
    if i > 0:
        # 前驱在场检查（读后写，docstring「顺序检查是读后写」）：读失败上浮
        # sqlite3.Error（_steps 不 fail-open——二轮必改），不与「前驱未落」
        # 的 ValueError 协议违约混形。
        prev = _steps(conn, task)
        if not any(s["step"] == STEPS[i - 1] for s in prev):
            raise ValueError("handoff.%s: 前驱步 %s 未落（任务 %s）——协议顺序 "
                             "contract→prepare→ack→outcome 不可跳步"
                             % (step, STEPS[i - 1], task))
    if step == "outcome" and str(evidence or "") not in OUTCOMES:
        # outcome 的终态词走 evidence 位（report 投影读它），枚举封死。
        raise ValueError("handoff.outcome: 终态 %r 不在 OUTCOMES 枚举内（%s）"
                         % (evidence, "|".join(OUTCOMES)))
    try:
        from . import ledger, paths
        # task/session 走 _tid 全长（不截断，理由见 _tid）；截断的只有 note/
        # evidence 两个内容列（口径常量在文件头）。
        ledger.log(conn, "ledger_events", {
            "ts": paths.now(), "gate": "sys", "action": _action(step),
            "target": session, "subject_id": task,
            "note": str(note or "")[:_NOTE_MAX],
            "evidence": str(evidence or "")[:_EVIDENCE_MAX],
            "chain": prev_node if i > 0 else "",
        })
    except sqlite3.IntegrityError as exc:
        # UNIQUE/CHECK 译码走 sqlite 扩展错误码（Python 3.11+ 的
        # exc.sqlite_errorcode；requires-python>=3.11。本机探针实测：唯一
        # 索引拒收=2067=SQLITE_CONSTRAINT_UNIQUE、CHECK 拒收=275=
        # SQLITE_CONSTRAINT_CHECK），不耦合 "UNIQUE constraint failed" 的
        # 异常消息文案；码位缺失的极端实现回退子串匹配。
        code = getattr(exc, "sqlite_errorcode", None)
        if (code == sqlite3.SQLITE_CONSTRAINT_UNIQUE if code
                else "UNIQUE" in str(exc)):
            # ux_ledger_handoff_step 是本表唯一约束（行级 UNIQUE 拒收=同任务
            # 同步第二行），别的 IntegrityError（CHECK 世代等）不是这回事。
            raise ValueError("handoff.%s: 任务 %s 的该步已落（每任务每步至多一行，"
                             "ux_ledger_handoff_step 拒收）：%s"
                             % (step, task, exc)) from exc
        raise ValueError("handoff.%s: 账本 CHECK 拒收 handoff.%s 动作（%s）——"
                         "老库枚举世代不含 handoff 四 kind，显式迁移前落不了账，"
                         "与「该步已落」是两回事" % (step, step, exc)) from exc
    # ledger.log 的 ts 由 paths.now() 现取（与各落账助手同口径）；账行已进
    # 本事务，rel 边必须同事务落成——ensure 失败即 RuntimeError 上浮，绝不
    # 让"账行在、边丢失"的半落态静默提交（假交付）。
    from . import rel
    if not rel.record(conn, "derived_from",
                      _node(task, step) if i > 0 else task,
                      prev_node if i > 0 else session,
                      evidence=str(note or "")[:_NOTE_MAX]):
        raise RuntimeError("handoff.%s: rel 边未落成（ensure 失败/连接不可用）"
                           "——账行已在当前事务，请回滚" % step)
    return {"task": task, "step": step, "session": session}


def contract(conn, task: str, session: str, text: str = "", note: str = "") -> dict:
    """步 1 工作契约：任务 `task` 由会话 `session` 立契。"""
    return _land(conn, "contract", task, session, note=note, evidence=text)


def prepare(conn, task: str, session: str, text: str = "", note: str = "") -> dict:
    """步 2 预备交接：边界快照成形，交接物待领。"""
    return _land(conn, "prepare", task, session, note=note, evidence=text)


def ack(conn, task: str, session: str, note: str = "") -> dict:
    """步 3 接续确认：会话 `session` 领走（claim-once，唯一索引库层拒重）。"""
    return _land(conn, "ack", task, session, note=note)


def outcome(conn, task: str, session: str, result: str, note: str = "") -> dict:
    """步 4 任务结果：`result` ∈ OUTCOMES（completed/failed/abandoned）。"""
    return _land(conn, "outcome", task, session, note=note, evidence=result)


# ── Report（只读投影）────────────────────────────────────────────────

# 四步严格序落账 + 每步唯一（ux_ledger_handoff_step）→ 步数即步位，状态由
# 已落步数推导，不存第二份：
#   1 步=contracted（待备交）｜2 步=prepared（待领）｜3 步=in-progress（已承接）
#   4 步=closed（终态已落，result 见 outcome 账行的 evidence）。
_STATUS = {1: "contracted", 2: "prepared", 3: "in-progress", 4: "closed"}
_NEXT = {1: "prepare", 2: "ack", 3: "outcome", 4: ""}


def report(conn, task: str | None = None) -> dict:
    """Handoff Report（蓝图⑱「Report 只读投影」，powercontext 同名语义）：
    账行 + rel 边 → 各任务步位/状态/会话/结果。**只 SELECT，绝不写库**——
    只读连接（ledger.open_ro）上照常可跑，这是投影判据本体，测试钉住。

    task=None 投影全部任务，task=任务 id 只投影该任务。读侧 fail-open：
    conn 不可用/表不在场 → 空投影，绝不抛（与 rel.trace 同口径）。
    """
    out = {"tasks": [], "count": 0}
    if conn is None:
        return out
    where = "WHERE gate='sys' AND action IN (%s)" % ",".join("?" * len(STEPS))
    args = [_action(s) for s in STEPS]
    if task is not None:
        where += " AND subject_id=?"
        args.append(_tid(task))   # 与写侧同一拼法（_tid），全长 id 查得到自己的行
    try:
        rows = conn.execute("SELECT action, subject_id, ts, target, note, "
                            "evidence, chain FROM ledger_events %s "
                            "ORDER BY subject_id, rowid" % where,
                            tuple(args)).fetchall()
    except sqlite3.Error:
        return out
    tasks: dict[str, dict] = {}
    for a, subject, ts, target, note, evidence, chain in rows:
        t = tasks.setdefault(str(subject or ""), {
            "task": str(subject or ""), "steps": {}, "landed": [],
            "status": "", "next": "", "from_session": "", "to_session": "",
            "result": "", "summary": "", "chain": []})
        step = str(a)[len("handoff."):]
        t["steps"][step] = {"ts": str(ts or ""), "session": str(target or ""),
                            "note": str(note or ""), "evidence": str(evidence or ""),
                            "chain": str(chain or "")}
        t["landed"].append(step)
        if step == "contract":
            t["from_session"] = str(target or "")
            t["summary"] = str(note or "")
        elif step == "ack":
            t["to_session"] = str(target or "")
        elif step == "outcome":
            t["result"] = str(evidence or "")
    for t in tasks.values():
        n = len(t["landed"])
        t["status"] = _STATUS.get(n, "closed")
        t["next"] = _NEXT.get(n, "")
        t["chain"] = _chain(conn, t["task"])
        out["tasks"].append(t)
    out["count"] = len(out["tasks"])
    return out


def _chain(conn, task: str) -> list[dict]:
    """任务节点的 rel 演化链（只读；读不动 → []——投影不猜）。"""
    nodes = [_node(task)] + [_node(task, s) for s in STEPS[1:]]
    try:
        marks = ",".join("?" * len(nodes))
        rows = conn.execute(
            "SELECT src, dst, ts, valid_at, evidence FROM rel "
            "WHERE kind='derived_from' AND (src IN (%s) OR dst IN (%s)) "
            "ORDER BY rowid" % (marks, marks), (*nodes, *nodes)).fetchall()
        return [{"src": str(s), "dst": str(d), "ts": str(ts or ""),
                 "valid_at": str(va or ""), "evidence": str(ev or "")}
                for s, d, ts, va, ev in rows]
    except sqlite3.Error:
        return []


def pending(conn) -> list[dict]:
    """待领交接（ack 前夜的投影）：status='prepared' 的任务——承接会话的
    「我现在能接什么」入口。只读，绝不抛。"""
    return [t for t in report(conn)["tasks"] if t["status"] == "prepared"]
