"""instinct —— 习惯置信度学习（蓝图 §4㊷ · M7-G2-2 机制层）。

蓝图 §4㊷（等级 C·自证轴，挂上限表·㊷）的三轴自证，本模块承载机制行：

  1. **效用轴**：注入 vs holdout 双组 A/B（冻结分流协议）——被注入 instinct
     组采纳率较 holdout 组 ≥+15pp。
  2. **校准轴**：置信度 ECE <0.1，用**累积真实 adopt 账**度量并发布校准曲线
     （合成日志验自家规则是循环——这里用**时间窗分割**收口：窗口前账出
     Beta 后验、窗口后账出实测频率，两段独立）；低于线的 instinct 自动降级
     propose-only（calibrate apply 面）。
  3. **自净轴**：滑动窗口效用 <0 的 instinct 自动生成日落提案（人审 apply，
     ㊲ 通道 = dream_queue propose-only 提案队列，claim-once 消费同 curriculum
     ⑱ 通道先例）。

机制全账本化（蓝图机制行原文落点）：

  · **信号关联窗口**：adopt/reject/override 信号 = ``inject_event`` 账行与后续
    tool 事件在 WINDOW_SECONDS 窗口内的关联——associate() 直接读账本
    inject_event 行（不持第二份注入账），事件按 instinct 表登记的
    expect/forbid **op 词面**分类（显式登记、可审计、零 LLM）；窗口收口仍无
    结果记 miss（注入了没人理也是账）。holdout 臂无注入账行，observe() 以
    首事件为锚做同构观察（source="observe"——A/B 两臂在信号账里同形可查）。
  · **贝叶斯-beta 更新**：置信度 = Beta(PRIOR_ALPHA+adopts, PRIOR_BETA+其余)
    后验均值；更新规则 = UPDATE_RULES 显式字典（kind → (参数, 权重)），改规则
    = 改常量 = 改口径，没有隐藏权重。信号账存原始 kind，后验每次由账重算
    （update()）——账是真相，fm 上的 alpha/beta 只是快照。
  · **SessionStart 排序**：score = 置信度 × 相关度 × 新鲜度（蓝图机制行三因子
    原文）；预算内截断**显式标注**（截断行带预算/条数账，inject 预算路由器
    同款纪律；token 记账 = chars // TOKEN_CHARS，inject.py 同一把尺）。

FS 真相源 ``<root>/.eco/instincts/instinct-<fp12>.md``（frontmatter+正文，
store 单源解析，skills 同形）：instinct 是资产不是记忆条目——放 .eco 协调区，
生效（进注入面）不经过门①（它不是 detail，无整合语义）；降级/日落都是
frontmatter 状态位翻转，**零物理删除**（retired 留档，同 skills reject 纪律）。

私有面（不是账——R4 纪律：治理账只有 ledger_events 一张）：
  instinct_signal  信号遥测账（sig 主键幂等）：原始 adopt/reject/override/miss
                   行，带 session/source/ref——效用 A/B 与校准都从这里出数，
                   账是唯一事实源，fm 快照丢了可以全量重放重建。

已知边界（如实登记，接线随批）：
  · SessionStart 挂点：本模块提供 session_start() 机制面，inject 两通道组装
    的 instinct 尾段挂线由后继接线批接入（inject.py 不在本项 files[]）；
  · cli/serve 命令面同属后继批（cli.py 不在 files[]）——生产 tool 事件流入
    associate/observe 的采集点也是（评测沙盒直接种账）；
  · 迟到事件：窗口收口记了 miss 之后才出现的匹配事件会与 miss 并存（遥测
    append-only，不回删）——同 (ref, instinct) 的 miss+adopt 双行由消费方
    （update/calibrate）按 kind 各自聚合，不合并口径，如实登记；
  · 阈值常量未开配置面（同 dream/curriculum：开 eco.toml 键须 config 登记、
    与读取点同批——config.py 不在本项 files[]）。
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from pathlib import Path

from . import dream, paths, similarity, store

# ── 常量（配置面未开——见模块 docstring 已知边界）────────────────────

INSTINCT_SCHEMA = "instinct/1"    # instinct md 格式版本（改布局必 bump）
STATUSES = ("active", "propose-only", "retired")

# 贝叶斯-beta 先验与更新规则（机制行「更新规则显式可配可审计」的落点）：
# 均匀 Beta(1,1) 先验 + 每信号一类一权。adopt 支持置信度，reject/override/miss
# 都反证（注入了被违例/被纠正/没人理，都是这条本能没被采纳的证据）。
# 改规则 = 改这份字典 = 改口径（receipts 引用它的文本形态对账）。
PRIOR_ALPHA = 1.0
PRIOR_BETA = 1.0
UPDATE_RULES = {"adopt": ("alpha", 1.0), "reject": ("beta", 1.0),
                "override": ("beta", 1.0), "miss": ("beta", 1.0)}

# 信号关联窗口：inject_event 后 WINDOW_SECONDS 秒内的 tool 事件才参与归因
# （蓝图机制行「inject_event 与后续 tool 事件关联窗口」的窗口常量）。
WINDOW_SECONDS = 900
SIGNAL_KINDS = ("adopt", "reject", "override", "miss")
SIGNAL_SOURCES = ("inject", "observe")   # inject=注入臂；observe=holdout 观察臂

# 冻结分流协议：sha256(session) 前 8 hex → int % 100 < HOLDOUT_PCT = holdout。
# 纯内容派生、无状态、跨进程跨机器恒同结果——「冻结」指这个协议本身钉死，
# 不许按结果回头改分组（那样 A/B 就是自选对照）。无会话 id 不适用协议，
# 默认注入面（分流是为了测量，不挡功能）。
HOLDOUT_PCT = 50

# SessionStart 排序（三因子）与预算截断：
BUDGET_TOKENS = 120            # instinct 尾段缺省 token 预算（inject 尾段位）
TOKEN_CHARS = 2                # token 记账口径：chars // 2（inject.py 同一把尺）
HALF_LIFE_DAYS = 30.0          # 新鲜度半衰期：0.5^(age/30)——instinct 是习惯，
                               # 久未更新理应让位
RELEVANCE_MIN = 0.25           # 相关度阈：低于此不入注入面（宁缺勿滥，skills
                               # RECALL_MIN 同带——字段面实测重标定挂接线批）

# 校准轴：ECE 线（面板加权 |后验均值 − 实测频率|）。超线 instinct 自动降级
# propose-only（calibrate(apply=True)——蓝图「低于线的自动降级」）。
ECE_LINE = 0.1

# 自净轴：滑动窗口效用 = Σ SUNSET_RULES[kind]（窗口信号加权账），<0 出日落
# 提案（人审 apply；零物理删除——retired 留档）。miss 权 0：没人理是校准轴/
# 置信度的事，不直接定生死； Sunset 看的是「还在帮倒忙吗」（adopt vs 违例）。
JOB = "instinct-sunset"        # dream_queue 提案命名空间（㊲ propose-only 通道）
SUNSET_KIND = "instinct-sunset"
SUNSET_WINDOW_DAYS = 7
SUNSET_RULES = {"adopt": 1.0, "reject": -1.0, "override": -1.0, "miss": 0.0}
_QUEUE_CAPS = (80, 200, 400)   # dream_queue 三列截断口径（curriculum 同形）

_INSTINCT_FN_PREFIX = "instinct-"
# id 形状闸（skills._SKILL_ID_RE 同款防御纵深）：id 直接拼文件路径，伪造
# 'id: ../../x' 的合法 schema 文件可把 review/update 的写面带出
# .eco/instincts/——fail-closed 全匹配封死；磁盘侧 _load_all 拦 + 写面兜底。
_INSTINCT_ID_RE = re.compile(r"instinct-[0-9a-f]{12}")


# ── 根与目录（skills 同款契约）────────────────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（WritePipeline 的口径一致）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（Root 对象读标记；路径形态补一次 open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（Root 形态用原载荷；路径形态补建同一对象取同一载荷形状）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def instinct_dir(root) -> Path:
    """instinct md 真相源目录：``<root>/.eco/instincts/``。

    放 .eco（协调区）不放 memories 活树：instinct 不是 detail（无门① 整合
    语义），降级/日落走 frontmatter 状态位——资产与记忆各自单源，不双写。
    """
    return _root_path(root) / ".eco" / "instincts"


# ── 信号账（私有遥测表；R4 纪律：账只有 ledger_events，这是工作台）────

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS instinct_signal(
        sig TEXT PRIMARY KEY, ts TEXT NOT NULL,
        session TEXT NOT NULL DEFAULT '', instinct_id TEXT NOT NULL,
        kind TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'inject',
        ref TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_instinct_signal_id ON instinct_signal(instinct_id)",
    "CREATE INDEX IF NOT EXISTS ix_instinct_signal_ts ON instinct_signal(ts)",
)


def ensure(conn) -> bool:
    """instinct_signal 建表（幂等）。失败返回 False：调用方如实报
    unavailable，绝不带病写（curriculum.ensure 同款契约）。

    事务边界：表已在场零写入；真要补建时只在调用方不在事务内才 commit
    （调用方事务里的未提交工作不被本函数提前固化）。"""
    if conn is None:
        return False
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='instinct_signal'").fetchone():
            return True
        own = not conn.in_transaction
        for stmt in _SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


def record_signal(conn, instinct_id: str, kind: str, *, ts: str,
                  session: str = "", source: str = "inject", ref: str = "",
                  evidence: str = "") -> dict:
    """记一条原始信号（幂等：sig=内容指纹主键，重放零新行）。

    kind ∈ SIGNAL_KINDS / source ∈ SIGNAL_SOURCES，未知值拒（口径面不猜）。
    fail-open：表建不上/写入失败返回 ok:False 不抛——信号账是遥测，坏了
    不许挡采集路径（curriculum.record_query 同纪律）；事务边界归调用方，
    record 自身不 commit。
    """
    if kind not in SIGNAL_KINDS:
        return {"ok": False, "reason": "unknown-kind", "kind": kind}
    if source not in SIGNAL_SOURCES:
        return {"ok": False, "reason": "unknown-source", "source": source}
    if conn is None:
        return {"ok": False, "reason": "no-ledger"}
    if not ensure(conn):
        return {"ok": False, "reason": "unavailable"}
    sig = paths.fingerprint("instinct-signal", source, ref, instinct_id,
                            ts, kind)
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO instinct_signal(sig, ts, session, "
            "instinct_id, kind, source, ref, evidence) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (sig, str(ts), str(session or ""), str(instinct_id), kind,
             source, str(ref or ""), str(evidence or "")[:400]))
    except sqlite3.Error as exc:
        return {"ok": False, "reason": str(exc)[:120]}
    return {"ok": True, "emitted": int(cur.rowcount or 0), "sig": sig,
            "kind": kind, "source": source}


def signals(conn, instinct_id: str | None = None, *, since: str | None = None,
            until: str | None = None, source: str | None = None) -> list[dict]:
    """信号账读面（ts 升序，确定性；过滤项可选）。表缺席/只读锁按空账口径
    （fail-open——调用方拿 0 行自行判「无账」，不猜不编）。"""
    if conn is None:
        return []
    cond, params = ["1=1"], []
    if instinct_id is not None:
        cond.append("instinct_id=?")
        params.append(instinct_id)
    if since is not None:
        cond.append("ts>=?")
        params.append(since)
    if until is not None:
        cond.append("ts<=?")
        params.append(until)
    if source is not None:
        cond.append("source=?")
        params.append(source)
    try:
        rows = conn.execute(
            "SELECT sig, ts, session, instinct_id, kind, source, ref, evidence "
            "FROM instinct_signal WHERE %s ORDER BY ts, sig" % " AND ".join(cond),
            params).fetchall()
    except sqlite3.Error:
        return []
    return [dict(zip(("sig", "ts", "session", "instinct_id", "kind", "source",
                      "ref", "evidence"), r)) for r in rows]


# ── 信号关联窗口（inject_event × tool 事件 → adopt/reject/override/miss）─

def _parse_ts(ts: str):
    """ISO 串 → datetime（解析失败 None——调用方按缺席口径跳过，不猜）。"""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(ts or "").strip())
    except ValueError:
        return None


def _classify(events: list[dict], *, expect: list[str], forbid: list[str],
              anchor, window_end) -> tuple[str, str] | None:
    """窗口内事件 → (kind, evidence)。取**首个**匹配事件定案（时间序）：
    先违例后修正按违例记（纠正是 override/下轮的事，账要如实）。

    分类口径 = op 词面 ∈ expect（期望动作发生=adopt）/ ∈ forbid（反例动作
    发生=reject）/ 事件带 override=instinct 指向（人纠=override）；窗口外
    事件与无关 op 一律不参与。无匹配返回 None（窗口还没出结果——是否记
    miss 由调用方按窗口收口判定，这里不替它猜）。
    """
    for e in sorted(events, key=lambda e: str(e.get("ts") or "")):
        ts = _parse_ts(e.get("ts"))
        if ts is None or not (anchor <= ts <= window_end):
            continue
        op = str(e.get("op") or "").strip()
        if not op:
            continue
        if str(e.get("override") or "").strip():
            return ("override", "op=%s ts=%s（显式人纠指向本 instinct）"
                    % (op, e.get("ts")))
        if op in forbid:
            return ("reject", "op=%s ts=%s（forbid 反例命中）" % (op, e.get("ts")))
        if op in expect:
            return ("adopt", "op=%s ts=%s（expect 命中）" % (op, e.get("ts")))
    return None


def _split_ids(raw_ids: str, panel: dict) -> tuple[list[str], list[str]]:
    """inject_event.ids（逗号连存，cli 同款）→ (面板内 instinct id, 无关 id)。

    注入账行是共享遥测面：catalog 注入的 detail id 同在一列——只有命中
    instinct 面板（id 形状闸 + 表在场）的才归因，其余原样退回不猜。"""
    hit, other = [], []
    for tok in str(raw_ids or "").split(","):
        tok = tok.strip()
        if not tok:
            continue
        (hit if tok in panel else other).append(tok)
    return hit, other


def associate(root, conn, events: list[dict], *, session: str,
              window_seconds: int = WINDOW_SECONDS,
              now: str | None = None) -> dict:
    """注入臂归因：读本会话的 inject_event 账行 → 逐 instinct 在关联窗口内
    分类 tool 事件 → 信号落账（机制行「全账本化」：注入账只有账本一份，
    本函数是它的事件关联面，不持第二份注入记录）。

    - ``events``：调用方供给的 tool 事件流 {ts, op[, override]}（生产接线：
      会话日志解析面；本项不含解析器——见 docstring 已知边界）。
    - ``now``：窗口收口判定时刻（测试缝，缺省 paths.now()）。窗口已收口
      且无 adopt/reject/override → 记 miss（注入了没人理也是账）。
    - 面板外 id / 表建不上如实计数退回，不猜不编。信号写入不 commit
      （事务边界归调用方，record_signal 同契约）。

    幂等：sig 主键（source+ref+instinct+ts+kind 派生）——同账重放零新行。
    """
    entries, _damaged = _load_all(root)
    panel = {e["fm"]["id"]: e for e in entries}
    rep = {"ok": True, "session": str(session or ""), "injections": 0,
           "unknown_ids": [], "emitted": 0,
           "kinds": {"adopt": 0, "reject": 0, "override": 0, "miss": 0}}
    if conn is None or not ensure(conn):
        return {**rep, "ok": False, "reason": "unavailable"}
    try:
        rows = conn.execute(
            "SELECT rowid, ts, ids FROM inject_event WHERE session=? "
            "ORDER BY ts, rowid", (str(session or ""),)).fetchall()
    except sqlite3.Error as exc:
        return {**rep, "ok": False, "reason": "ledger-unavailable:%s"
                % str(exc)[:80]}
    now_s = str(now) if now is not None else paths.now()
    now_dt = _parse_ts(now_s)
    for rowid, ts, raw_ids in rows:
        ids, other = _split_ids(raw_ids, panel)
        rep["unknown_ids"].extend(other)
        if not ids:
            continue
        rep["injections"] += 1
        anchor = _parse_ts(ts)
        if anchor is None:
            continue        # 注入行 ts 坏：该行不归因（如实跳过，账行在场可查）
        from datetime import timedelta
        window_end = anchor + timedelta(seconds=max(1, int(window_seconds)))
        for iid in ids:
            inst = panel[iid]["fm"]
            got = _classify(events,
                            expect=_op_list(inst.get("expect")),
                            forbid=_op_list(inst.get("forbid")),
                            anchor=anchor, window_end=window_end)
            if got is None:
                closed = now_dt is not None and now_dt > window_end
                if not closed:
                    continue    # 窗口未收口：不预判，等下一班
                # miss 的 ts=注入锚点（与 adopt/reject 同口径，评审必改
                # 2026-11-23 第二轮）：曾用 window_end——calibrate 按 ts>=cutoff
                # 分桶时，锚在 cutoff 前一窗口内的会话其 miss 跨界进后账、
                # 同会话 adopt/reject 留前账，「两段独立」被污染且方向恰利于
                # 降级判定。
                kind, evidence, e_ts = "miss", "窗口收口无匹配事件", str(ts)
            else:
                kind, evidence = got
                e_ts = str(ts)
            r = record_signal(conn, iid, kind, ts=e_ts, session=session,
                              source="inject", ref="inject_event:%s" % rowid,
                              evidence=evidence)
            if r.get("ok"):
                rep["emitted"] += int(r.get("emitted") or 0)
                rep["kinds"][kind] += int(r.get("emitted") or 0)
    rep["unknown_ids"] = sorted(set(rep["unknown_ids"]))
    return rep


def observe(root, conn, events: list[dict], *, session: str,
            instinct_ids: list[str],
            window_seconds: int = WINDOW_SECONDS,
            now: str | None = None, anchor: str | None = None) -> dict:
    """holdout 观察臂：无注入账行的会话，按**首事件**为锚做同构分类——
    A/B 对照臂的行为账同形入账（source="observe"），效用对账两臂可比。

    窗口/miss/幂等语义与 associate 逐条同款（一个分类核 _classify 两个
    入口共用——口径漂移在这类孪生面上最容易长）。

    **静默会话同形**（评审必改 2026-11-23 第二轮）：events 为空（真实静默
    会话）时曾直接早退不记 miss、注入臂 associate 照记——两臂信号账分母
    不对称，holdout 采纳率被抬高。现在零事件时改用 ``anchor``（调用方给的
    会话起点；注入臂的同位锚=inject_event 行 ts）开窗，收口后逐面板 id 记
    miss——锚缺席如实零记账（没有锚就没有窗口，不猜：要同形记账请传
    anchor）。miss 的 ts 同 associate 统一为锚点口径。"""
    entries, _damaged = _load_all(root)
    panel = {e["fm"]["id"]: e for e in entries}
    ids = [i for i in dict.fromkeys(str(x or "").strip() for x in instinct_ids)
           if i and i in panel]
    rep = {"ok": True, "session": str(session or ""), "observed": len(ids),
           "skipped": len([x for x in instinct_ids if x not in panel]),
           "emitted": 0,
           "kinds": {"adopt": 0, "reject": 0, "override": 0, "miss": 0}}
    if conn is None or not ensure(conn):
        return {**rep, "ok": False, "reason": "unavailable"}
    if not ids:
        return rep
    evs = sorted((e for e in events if _parse_ts(e.get("ts")) is not None),
                 key=lambda e: str(e.get("ts") or ""))
    anchor_s = str(evs[0]["ts"]) if evs else str(anchor or "")
    if not anchor_s or _parse_ts(anchor_s) is None:
        return rep            # 无锚（零事件流且未给会话锚）：无窗口可言，不猜
    anchor = _parse_ts(anchor_s)
    from datetime import timedelta
    window_end = anchor + timedelta(seconds=max(1, int(window_seconds)))
    ref = "observe:%s" % session
    for iid in ids:
        inst = panel[iid]["fm"]
        got = _classify(evs, expect=_op_list(inst.get("expect")),
                        forbid=_op_list(inst.get("forbid")),
                        anchor=anchor, window_end=window_end)
        if got is None:
            closed = (_parse_ts(now) if now is not None else _parse_ts(paths.now()))
            if closed is None or closed <= window_end:
                continue
            kind, evidence, e_ts = "miss", "窗口收口无匹配事件", anchor_s
        else:
            kind, evidence = got
            e_ts = anchor_s
        r = record_signal(conn, iid, kind, ts=e_ts, session=session,
                          source="observe", ref=ref, evidence=evidence)
        if r.get("ok"):
            rep["emitted"] += int(r.get("emitted") or 0)
            rep["kinds"][kind] += int(r.get("emitted") or 0)
    return rep


# ── 贝叶斯-beta 更新（置信度 = Beta 后验均值；账是真相，fm 是快照）────

def _op_list(raw: str) -> list[str]:
    """fm 的 expect/forbid 位（逗号连存）→ op 列表（skills._steps_of 同口径）。"""
    return [s for s in str(raw or "").split(",") if s.strip()]


def _posterior(counts: dict) -> dict:
    """信号 kind 计数 → Beta 后验账（UPDATE_RULES 显式字典驱动，可独立复算）。"""
    alpha, beta = PRIOR_ALPHA, PRIOR_BETA
    for kind, n in counts.items():
        param, weight = UPDATE_RULES.get(kind, ("beta", 1.0))
        if param == "alpha":
            alpha += weight * n
        else:
            beta += weight * n
    mean = alpha / (alpha + beta) if (alpha + beta) > 0 else 0.0
    return {"alpha": alpha, "beta": beta, "confidence": mean}


def update(root, conn=None, *, sources: tuple = ("inject",)) -> dict:
    """一班更新：信号账 → 逐 instinct Beta 后验 → 写回 fm 快照
    （alpha/beta/updated；状态位不动——置信度升降不等于生死，生死在
    calibrate/sunset 两个判定面）。

    ``sources``：学习面信号源（缺省只学注入臂——holdout 臂是对照测量，
    混进后验会把「注入带来的增量」记成本能自身的置信度）。空账 instinct
    保持先验（不猜）。只读根 readonly 先答；写面持 proclock「gate」锁
    （skills.distill 同款——fm 是读-改-写整文件）。返回逐条新快照账。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if conn is None:
        conn = root.connect_ro()
        own = True
    else:
        own = False
    try:
        rows = signals(conn, source=None)
    finally:
        if own:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    by_id: dict[str, dict] = {}
    for r in rows:
        if r["source"] not in sources:
            continue
        acc = by_id.setdefault(r["instinct_id"], {})
        acc[r["kind"]] = acc.get(r["kind"], 0) + 1
    entries, damaged = _load_all(rp)
    out = []
    lock = None
    try:
        for e in entries:
            fm = e["fm"]
            iid = fm.get("id")
            post = _posterior(by_id.get(iid, {}))
            if not by_id.get(iid):
                continue            # 零账不落盘：快照不因空班重写（幂等面）
            if lock is None:       # 有真写面才排队拿锁（纯读班零锁零开销）
                from . import proclock
                lock = proclock.acquire(rp, "gate")
                if not lock.get("ok"):
                    return {"ok": False, "locked": True,
                            "holder": lock.get("holder"),
                            "reason": "another-gate-run-in-progress"}
            fm["alpha"], fm["beta"] = "%.4f" % post["alpha"], "%.4f" % post["beta"]
            fm["updated"] = paths.now()
            _write_instinct(rp, fm, body=e["body"])
            out.append({"id": iid, **post,
                        "n_signals": sum(by_id[iid].values())})
    finally:
        if lock is not None:
            from . import proclock
            proclock.release(rp, "gate")
    return {"ok": True, "updated": out, "damaged": damaged,
            "n_signals": len([r for r in rows if r["source"] in sources])}


# ── 校准轴（ECE：窗口前账后验 vs 窗口后账实测；超线自动降级）──────────

def calibrate(root, conn=None, *, cutoff: str | None = None,
              apply: bool = True, ece_line: float = ECE_LINE) -> dict:
    """校准一班：逐 instinct 校准误差 + 面板 ECE（校准曲线数据随账发布）。

    口径（模块 docstring「时间窗分割」）：
      - 置信度 = **cutoff 前**注入臂信号的 Beta 后验均值（窗口前账）；
      - 实测频率 = **cutoff 起**注入臂信号的 adopt 占比（窗口后账）；
      两段独立——同一段账既当考生又当答卷的循环在这被切掉。cutoff 缺省
      None = 无后账，逐条 err=None（如实记，不降级不猜）。
    - ``apply``：超线（err > ece_line）且 active 的 instinct 自动降级
      propose-only（蓝图「低于线的自动降级」；降级留痕 downgraded_at/
      downgraded_reason 进 fm——审计面）。面板 ECE 报两份：**全面板**（降级
      前——超标本身是降级动作的必要性证据）与**注入面**（降级后仍 active
      的——上限表㊷「ECE<0.1」的判据账挂这份）。

    返回 per_instinct 曲线行（id/confidence/observed/n/error/status）+
    两份面板 ECE + downgraded 名单。"""
    entries, damaged = _load_all(root)
    if conn is None:
        conn = root.connect_ro()
        own = True
    else:
        own = False
    try:
        rows = [r for r in signals(conn, source="inject")]
    finally:
        if own:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    per = []
    for e in entries:
        fm = e["fm"]
        pre: dict[str, int] = {}
        post: dict[str, int] = {}
        for r in rows:
            if r["instinct_id"] != fm.get("id"):
                continue
            bucket = post if (cutoff is not None and r["ts"] >= cutoff) else pre
            bucket[r["kind"]] = bucket.get(r["kind"], 0) + 1
        post_ = _posterior(pre)
        n_post = sum(post.values())
        freq = post.get("adopt", 0) / n_post if n_post else None
        err = abs(post_["confidence"] - freq) if freq is not None else None
        per.append({"id": fm.get("id"), "statement": fm.get("statement"),
                    "confidence": round(post_["confidence"], 4),
                    "pre_n": sum(pre.values()), "post_n": n_post,
                    "observed": None if freq is None else round(freq, 4),
                    "error": None if err is None else round(err, 4),
                    "status": fm.get("status"),
                    "downgrade": bool(err is not None and err > ece_line
                                      and fm.get("status") == "active"
                                      and apply)})
    # 面板 ECE（按后账观测数加权——校准曲线的标准权重）：
    def _panel(rows_):
        num = sum(r["error"] * r["post_n"] for r in rows_)
        den = sum(r["post_n"] for r in rows_)
        return round(num / den, 4) if den else None

    ece_full = _panel([r for r in per if r["error"] is not None])
    if apply:
        targets = [r for r in per if r["downgrade"]]
        if targets:
            from . import proclock
            rp = _root_path(root)
            if _readonly(root):
                return _readonly_payload(root)
            lock = proclock.acquire(rp, "gate")
            if not lock.get("ok"):
                return {"ok": False, "locked": True, "holder": lock.get("holder"),
                        "reason": "another-gate-run-in-progress",
                        "per_instinct": per, "ece_full": ece_full}
            try:
                for r in targets:
                    e = next(x for x in entries if x["fm"].get("id") == r["id"])
                    fm = e["fm"]
                    fm["status"] = "propose-only"
                    fm["downgraded_at"] = paths.now()
                    fm["downgraded_reason"] = (
                        "校准误差 %.2f > %.2f（窗口前账后验 %.2f vs 窗口后账实测 %.2f）"
                        % (r["error"], ece_line, r["confidence"], r["observed"]))
                    _write_instinct(rp, fm, body=e["body"])
                    r["status"] = "propose-only"
            finally:
                proclock.release(rp, "gate")
    ece_face = _panel([r for r in per
                       if r["error"] is not None and r["status"] == "active"])
    return {"ok": True, "cutoff": cutoff, "ece_line": ece_line,
            "ece_full": ece_full, "ece_face": ece_face,
            "per_instinct": per,
            "downgraded": [r["id"] for r in per if r["downgrade"]],
            "damaged": damaged}


# ── 冻结分流协议 + SessionStart 排序（三因子 + 预算截断显式标注）──────

def assign(session) -> str:
    """冻结分流：sha256(session) 前 8 hex %100 < HOLDOUT_PCT → holdout。

    纯内容派生零状态（协议注：HOLDOUT_PCT 注）——同会话恒同臂，跨进程
    跨机器恒同结果；改比例 = 改常量 = 改口径（A/B 中途改比例作废当期账）。"""
    s = str(session or "")
    if not s:
        return "inject"
    h = int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:8], 16) % 100
    return "holdout" if h < HOLDOUT_PCT else "inject"


def _freshness(updated: str, now: str | None) -> float:
    """新鲜度 = 0.5^(age/HALF_LIFE_DAYS)。updated 缺失/不可解析按 0.5 中位
    处理（skills._fm_float 同款容错——手编坏值不许炸排序班），不猜方向。"""
    if not updated:
        return 0.5
    now_s = str(now) if now is not None else paths.now()
    age = paths.days_between(updated, now_s)
    if age is None:
        return 0.5
    return 0.5 ** (max(0.0, age) / HALF_LIFE_DAYS)


def session_start(root, *, session: str = "", query: str = "",
                  budget_tokens: int = BUDGET_TOKENS,
                  now: str | None = None) -> dict:
    """SessionStart instinct 尾段：holdout 分流 → 三因子排序 → 预算截断。

    - **holdout 分流门**（冻结协议）：holdout 臂会话本能**注入豁免**——空
      载荷 + 豁免注记（豁免本身显式标注，不留「为什么这条会话没注入」的
      悬案）；
    - **三因子排序**（蓝图机制行）：score = 置信度（Beta 后验均值）×相关度
      （similarity 单源，字段池化取 max：trigger/statement 两字段——skills
      召回同款；query 空 = 无聚焦全量按置信×新鲜度）×新鲜度（半衰期）；
    - **预算内截断显式标注**（上限表㊷ 判据面）：低分先截，截断行带
      预算/出账条数/截断条数（inject 预算路由器同款纪律）；propose-only/
      retired/低相关不进注入面但计入 filtered（**可见面**——无痕消失即
      调用方失明，skills._load_all 同纪律）。
    纯读面（fs + 计算），零写入零锁。token 记账 = chars // TOKEN_CHARS
    （inject.py 同一把尺）。"""
    now_s = str(now) if now is not None else paths.now()
    arm = assign(session)
    base = {"ok": True, "session": str(session or ""), "query": query,
            "arm": arm, "budget_tokens": int(budget_tokens), "items": [],
            "text": "", "truncated": False, "shown": 0, "dropped": 0,
            "filtered": []}
    if arm == "holdout":
        base["note"] = ("holdout 分流命中（冻结协议 sha256(session) 前 8 hex "
                        "%%100 <%d）：本会话 instinct 注入豁免——A/B 对照臂，"
                        "不注入、不落 inject_event（效用对账按 observe 臂出数）"
                        % HOLDOUT_PCT)
        return base
    entries, damaged = _load_all(root)
    base["damaged"] = damaged
    rows = []
    for e in entries:
        fm = e["fm"]
        iid = fm.get("id")
        status = fm.get("status")
        if status != "active":
            base["filtered"].append({"id": iid, "why": "status=%s" % status})
            continue
        try:
            alpha = float(fm.get("alpha"))
            beta = float(fm.get("beta"))
        except (TypeError, ValueError):
            alpha, beta = PRIOR_ALPHA, PRIOR_BETA
        confidence = (alpha / (alpha + beta)) if (alpha + beta) > 0 else 0.0
        if query:
            relevance = max(similarity.ratio(query, str(fm.get("trigger") or "")),
                            similarity.ratio(query, str(fm.get("statement") or "")))
        else:
            relevance = 1.0
        if relevance < RELEVANCE_MIN:
            base["filtered"].append({"id": iid,
                                     "why": "relevance %.2f < %.2f"
                                            % (relevance, RELEVANCE_MIN)})
            continue
        fresh = _freshness(fm.get("updated"), now_s)
        # statement 读面单行化复验（评审必改 2026-11-23 第二轮）：put 写面的
        # store.one_line 是写面防线≠读面防线（H2 同族：读面要有形状闸）——
        # 手编/被篡改的 instinct md 的多行 statement 曾原样进 '- [%.3f] %s'
        # 拼接，折行注入 SessionStart 尾段且伪造行不进预算 chars 账。
        stmt = store.one_line(str(fm.get("statement") or ""), cap=200)
        rows.append({"id": iid, "statement": stmt,
                     "scope": fm.get("scope"),
                     "confidence": round(confidence, 4),
                     "relevance": round(relevance, 4),
                     "freshness": round(fresh, 4),
                     "score": round(confidence * relevance * fresh, 6)})
    rows.sort(key=lambda r: (-r["score"], r["id"]))   # 平分按 id 定序（确定性）
    budget_chars = max(0, int(budget_tokens)) * TOKEN_CHARS
    lines, used = [], 0
    for r in rows:
        line = "- [%.3f] %s" % (r["score"], r["statement"])
        if used + len(line) + 1 > budget_chars and lines:
            break                    # 装不下即停（低分先截；首行超帽仍保底 1 条）
        lines.append(line)
        used += len(line) + 1
    shown = len(lines)
    dropped = len(rows) - shown
    text = "\n".join(lines)
    if dropped > 0:
        # 截断显式标注（上限表㊷ 判据面）：标注行本身计入 chars 账（inject
        # 预算路由器「标注行计入注入账」同款口径）。
        text += ("\n── instinct 尾段：共 %d 条有效，预算 %d tokens 出 %d 条，"
                 "截断 %d 条（低分先截）" % (len(rows), int(budget_tokens),
                                             shown, dropped))
    base.update({"items": rows[:shown], "shown": shown, "dropped": dropped,
                 "truncated": dropped > 0, "text": text,
                 "tokens": len(text) // TOKEN_CHARS, "chars": len(text)})
    return base


# ── 自净轴：日落提案（㊲ propose-only 通道）+ 人审裁决 ────────────────

def sunset(root, *, window_days: int = SUNSET_WINDOW_DAYS,
           since: str | None = None, until: str | None = None) -> dict:
    """滑动窗口效用 <0 的 instinct → 日落提案入 dream_queue（job=
    instinct.JOB，claim-once 消费；**人审 apply**——本函数只提案不裁决，
    propose-only 红线同 dream/curriculum）。

    - 窗口：[since, until]（since 缺省 = until − window_days 天；until 缺省
      = paths.now()）——「滑动窗口」的窗口账显式进提案 evidence，可复算；
    - 效用 = Σ SUNSET_RULES[kind]（注入臂信号；权重字典显式——UPDATE_RULES
      同款可审计纪律）；
    - **写者锁**：提案落库与四门/dream/curriculum.generate 同一位写者排队
      （proclock「gate」，单写入方不变量 2）；被挡零写入退出；
    - 幂等：key 全内容派生（id+窗口+计数账）+ INSERT OR IGNORE——同窗重放
      零新行，emitted 只计实插。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    until_s = str(until) if until is not None else paths.now()
    if since is None:
        from datetime import datetime, timedelta
        u = _parse_ts(until_s)
        if u is None:
            return {"ok": False, "reason": "until-unparseable"}
        since_s = (u - timedelta(days=max(0.0, float(window_days)))
                   ).isoformat(timespec="seconds")
    else:
        since_s = str(since)
    empty = {"ok": True, "window": [since_s, until_s], "emitted": 0,
             "pending": 0, "rows": []}
    conn = root.connect()
    try:
        if not dream.ensure(conn):
            return {**empty, "ok": False, "reason": "dream-unavailable"}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='instinct_signal'").fetchone() is None:
            return empty          # 无信号账：无窗口效用可言，零提案不猜
        rows = signals(conn, source="inject", since=since_s, until=until_s)
        win: dict[str, dict] = {}
        for r in rows:
            acc = win.setdefault(r["instinct_id"],
                                 {"adopt": 0, "reject": 0, "override": 0,
                                  "miss": 0})
            if r["kind"] in acc:
                acc[r["kind"]] += 1
        proposals = []
        for e in _load_all(rp)[0]:
            fm = e["fm"]
            if fm.get("status") == "retired":
                continue
            c = win.get(fm.get("id"))
            if not c:
                continue
            utility = sum(SUNSET_RULES[k] * n for k, n in c.items())
            if utility >= 0:
                continue
            proposals.append((fm, c, utility))
        if not proposals:
            return empty
        from . import proclock
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {**empty, "ok": False, "locked": True,
                    "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress"}
        try:
            emitted = 0
            out_rows = []
            for fm, c, utility in proposals:
                key = paths.fingerprint(JOB, fm["id"], since_s, until_s,
                                        *(c[k] for k in
                                          ("adopt", "reject", "override", "miss")))
                evidence = ("滑动窗口[%s..%s] adopt=%d reject=%d override=%d "
                            "miss=%d → utility=%s <0（SUNSET_RULES 权重账；"
                            "日落=人审 apply，零物理删除）"
                            % (since_s, until_s, c["adopt"], c["reject"],
                               c["override"], c["miss"], utility))
                cur = conn.execute(
                    "INSERT OR IGNORE INTO dream_queue(key, job, kind, "
                    "subject_id, target, evidence, status, created_at) "
                    "VALUES (?,?,?,?,?,?,'pending',?)",
                    (key, JOB, SUNSET_KIND, str(fm["id"])[:_QUEUE_CAPS[0]],
                     str(fm.get("statement") or "")[:_QUEUE_CAPS[1]],
                     evidence[:_QUEUE_CAPS[2]], paths.now()))
                emitted += int(cur.rowcount or 0)
                out_rows.append({"key": key, "id": fm["id"], "utility": utility,
                                 "window": [since_s, until_s], **c})
            pending = int(conn.execute(
                "SELECT COUNT(*) FROM dream_queue WHERE job=? "
                "AND status='pending'", (JOB,)).fetchone()[0] or 0)
            conn.commit()
        finally:
            proclock.release(rp, "gate")
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass
    return {"ok": True, "window": [since_s, until_s], "emitted": emitted,
            "pending": pending, "rows": out_rows}


def review(root, instinct_id: str, decision: str, reviewer: str = "",
           note: str = "") -> dict:
    """人审裁决（日落/降级的唯一生效点）：
      - ``sunset``：apply 日落 → status=retired（留档零删除，retired_at/
        retired_note 留痕）；
      - ``reject``：日落提案驳回 → 状态不动，sunset_rejected_at 留痕；
      - ``restore``：propose-only → active（校准修复后人审复权）。
    非 retired 的再日落、active 的再 restore 一律拒绝（状态机不猜）。
    reviewer/note 过 store.one_line（frontmatter 键注入防线，skills 同款）。
    只读根 readonly 先答；写面持 proclock「gate」锁（skills.review 同款）。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if decision not in ("sunset", "reject", "restore"):
        return {"ok": False, "error": "unknown-decision",
                "detail": "sunset|reject|restore 三选一", "id": instinct_id,
                "exit": 2}
    from . import proclock
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "error": "locked", "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "id": instinct_id,
                "exit": 5}
    try:
        return _review_locked(rp, instinct_id, decision, reviewer, note)
    finally:
        proclock.release(rp, "gate")


def _review_locked(rp, instinct_id, decision, reviewer, note) -> dict:
    """裁决写面（状态位翻转；持「gate」锁内执行）。"""
    entries, damaged = _load_all(rp)
    hit = next((d for d in damaged
                if d["file"] == str(instinct_id) + ".md"), None)
    if hit is not None:
        return {"ok": False, "error": "instinct-damaged", "id": instinct_id,
                "file": hit["file"], "why": hit["why"], "exit": 2}
    target = next((e for e in entries
                   if e["fm"].get("id") == instinct_id), None)
    if target is None:
        return {"ok": False, "error": "instinct-not-found", "id": instinct_id,
                "exit": 2}
    fm, body = target["fm"], target["body"]
    status = fm.get("status")
    who = store.one_line(reviewer) or "reviewer"
    why = store.one_line(note)
    if decision == "sunset":
        if status == "retired":
            return {"ok": False, "error": "already-retired", "id": instinct_id,
                    "exit": 2}
        fm["status"] = "retired"
        fm["retired_at"] = paths.now()
        fm["retired_note"] = "by=%s %s" % (who, why)
    elif decision == "reject":
        if status == "retired":
            return {"ok": False, "error": "already-retired", "id": instinct_id,
                    "exit": 2}
        fm["sunset_rejected_at"] = paths.now()
        fm["sunset_rejected_note"] = "by=%s %s" % (who, why)
    else:   # restore
        if status != "propose-only":
            return {"ok": False, "error": "not-propose-only",
                    "detail": "仅 propose-only 可复权（status=%s）" % status,
                    "id": instinct_id, "exit": 2}
        fm["status"] = "active"
        fm["restored_at"] = paths.now()
        fm["restored_note"] = "by=%s %s" % (who, why)
    _write_instinct(rp, fm, body=body)
    return {"ok": True, "id": instinct_id, "decision": decision,
            "status": fm["status"], "file": str(target["path"])}


# ── FS 真相源（md 表；skills 同形）────────────────────────────────────

def _instinct_id(statement: str) -> str:
    """内容派生 id（sha1 前 12 hex）——同 statement 同 id（幂等面）。"""
    return _INSTINCT_FN_PREFIX + paths.fingerprint("instinct", statement)[:12]


def render_body(fm: dict) -> str:
    """instinct md 正文：规则/触发/关联窗口/置信账四段（关联窗口的 expect/
    forbid 词面登记在正文可读面——审计人不读 frontmatter 也能对账）。"""
    lines = ["## 规则", "", str(fm.get("statement") or ""), "", "## 触发", "",
             str(fm.get("trigger") or "（无任务词）"), "", "## 关联窗口",
             "- 窗口：%d 秒（inject_event 后的 tool 事件参与归因）" % WINDOW_SECONDS,
             "- 期望动作（expect，命中=adopt）：%s" % (fm.get("expect") or "（未登记）"),
             "- 反例动作（forbid，命中=reject）：%s" % (fm.get("forbid") or "（未登记）"),
             "", "## 置信账", "",
             "- 更新规则：%s（先验 Beta(%s, %s)）"
             % (UPDATE_RULES, PRIOR_ALPHA, PRIOR_BETA),
             "- alpha=%s beta=%s（信号账重算的快照；账是真相，快照丢了可全量重放重建）"
             % (fm.get("alpha") or PRIOR_ALPHA, fm.get("beta") or PRIOR_BETA),
             "- 置信度 = alpha/(alpha+beta)"]
    if fm.get("downgraded_reason"):
        lines += ["", "> 已自动降级 propose-only：%s" % fm["downgraded_reason"]]
    if fm.get("retired_note"):
        lines += ["", "> 已日落（人审 apply，留档零删除）：%s" % fm["retired_note"]]
    return "\n".join(lines) + "\n"


def _write_instinct(root, fm: dict, body: str | None = None) -> Path:
    """落盘（id 形状闸 fail-closed——_INSTINCT_ID_RE 注，skills 同款）。"""
    if not _INSTINCT_ID_RE.fullmatch(str(fm.get("id") or "")):
        raise ValueError("instinct id 非法（须 instinct-<12 位 hex>）：%r"
                         % (fm.get("id"),))
    d = instinct_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("%s.md" % fm["id"])
    paths.write_atomic(p, store.dump_frontmatter(fm, render_body(fm)
                                                if body is None else body))
    return p


def _load_all(root) -> tuple[list[dict], list[dict]]:
    """全部 instinct md（按 id 序）→ (entries, damaged)。

    坏文件跳过不猜不删但**必须可见**（skills._load_all 同款 H2 纪律）：
    damaged 每项 {file, why}。"""
    d = instinct_dir(root)
    if not d.is_dir():
        return [], []
    out, damaged = [], []
    for p in sorted(d.glob(_INSTINCT_FN_PREFIX + "*.md")):
        try:
            fm, body = store.parse_frontmatter(paths.read_text(p, strict=True))
        except (OSError, ValueError):
            damaged.append({"file": p.name, "why": "read-failed"})
            continue
        if fm.get("schema") != INSTINCT_SCHEMA:
            damaged.append({"file": p.name, "why": "schema-mismatch"})
            continue
        if not _INSTINCT_ID_RE.fullmatch(str(fm.get("id") or "")):
            damaged.append({"file": p.name, "why": "id-malformed"})
            continue
        out.append({"fm": fm, "body": body, "path": p})
    return out, damaged


def put(root, statement: str, *, trigger: str = "", expect: str = "",
        forbid: str = "", scope: str = "global", source: str = "") -> dict:
    """登记 instinct（幂等）：statement 是身份（同文同 id），重登记只刷新
    定义字段（trigger/expect/forbid/scope），**不碰状态位与置信账**（重登记
    不清零置信——刷新不是回炉，skills distill 同款纪律）。
    只读根 readonly 先答；写面持 proclock「gate」锁（读-改-写整文件）。"""
    statement = store.one_line(statement, cap=200)
    if not statement:
        return {"ok": False, "error": "empty-statement", "exit": 2}
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    from . import proclock
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        iid = _instinct_id(statement)
        existing = next((e for e in _load_all(rp)[0]
                         if e["fm"].get("id") == iid), None)
        if existing is not None:
            fm = existing["fm"]
            fm.update({"trigger": store.one_line(trigger, cap=200),
                       "expect": store.one_line(expect, cap=200),
                       "forbid": store.one_line(forbid, cap=200),
                       "scope": store.one_line(scope, cap=80) or "global",
                       "updated": paths.now()})
            _write_instinct(rp, fm, body=existing["body"])
            return {"ok": True, "id": iid, "refreshed": True,
                    "file": str(_write_target(rp, iid))}
        fm = {"schema": INSTINCT_SCHEMA, "id": iid,
              "statement": statement,
              "trigger": store.one_line(trigger, cap=200),
              "expect": store.one_line(expect, cap=200),
              "forbid": store.one_line(forbid, cap=200),
              "scope": store.one_line(scope, cap=80) or "global",
              "status": "active",
              "alpha": "%.4f" % PRIOR_ALPHA, "beta": "%.4f" % PRIOR_BETA,
              "created": paths.now(), "updated": paths.now(),
              "source": store.one_line(source, cap=80)}
        _write_instinct(rp, fm)
        return {"ok": True, "id": iid, "refreshed": False,
                "file": str(_write_target(rp, iid))}
    finally:
        proclock.release(rp, "gate")


def _write_target(rp, iid: str) -> Path:
    """put 回执的落点（id 已过形状闸，纯拼接展示用）。"""
    return instinct_dir(rp) / ("%s.md" % iid)


def load_instinct(root, instinct_id: str) -> dict:
    """单条读面（fm+body+path；不存在/损坏如实报，skills.load_skill 同款）。"""
    entries, damaged = _load_all(root)
    hit = next((d for d in damaged
                if d["file"] == str(instinct_id) + ".md"), None)
    if hit is not None:
        return {"ok": False, "error": "instinct-damaged", "id": instinct_id,
                "file": hit["file"], "why": hit["why"]}
    target = next((e for e in entries
                   if e["fm"].get("id") == instinct_id), None)
    if target is None:
        return {"ok": False, "error": "instinct-not-found", "id": instinct_id}
    return {"ok": True, **{k: target["fm"].get(k) for k in
                           ("id", "statement", "trigger", "expect", "forbid",
                            "scope", "status", "alpha", "beta", "created",
                            "updated", "source",
                            "downgraded_at", "downgraded_reason",
                            "retired_at", "retired_note",
                            "sunset_rejected_at", "restored_at")},
            "body": target["body"], "file": str(target["path"])}


def list_instincts(root, status: str | None = None) -> dict:
    """清单读面（按 id 序；status 可选过滤；damaged 随行可见）。"""
    entries, damaged = _load_all(root)
    items = []
    for e in entries:
        fm = e["fm"]
        if status is not None and fm.get("status") != status:
            continue
        alpha = store.one_line(str(fm.get("alpha") or ""), cap=32)
        beta = store.one_line(str(fm.get("beta") or ""), cap=32)
        try:
            a, b = float(alpha), float(beta)
        except ValueError:
            a, b = PRIOR_ALPHA, PRIOR_BETA
        items.append({"id": fm.get("id"), "statement": fm.get("statement"),
                      "scope": fm.get("scope"), "status": fm.get("status"),
                      "confidence": round(a / (a + b), 4)
                      if (a + b) > 0 else 0.0})
    return {"ok": True, "items": items, "damaged": damaged}
