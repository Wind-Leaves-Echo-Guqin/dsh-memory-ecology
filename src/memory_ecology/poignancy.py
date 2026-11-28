"""poignancy —— 任务显著性三源赋值（蓝图 §4㊻ · M7-G2-3）。

generative_agents 谱系的 poignancy 是 LLM 打 1-10 分参与检索、无 provenance、
无效用证明；本模块按蓝图 ㊻ 做**任务显著性三源融合 + 效用证明**的机制层：

  1) **赋值三源**——规则源（工具失败代价=cost 账本、返工量=supersede 链长、
     里程碑中断=handoff 中断事件、用户强调=显式旗标）+ 可选 LLM 源 + 人工源，
     **每条带 provenance（哪条规则/哪次事件）**；
  2) **生效三处**——门④ 第三因子（decay.poignancy_factor，M3-G3-3 已落，
     消费 frontmatter ``poignancy`` 字段）+ dream 队列优先（``queue_order``）
     + **高显著性保护下限（``is_protected``：poignancy ≥ floor 的条目永不进
     evicted 档——dormant/archived 都算被挤出）**；
  3) 效用轴（自证）属评测面：evals/poignancy 冻结回归 A/B（借 ⑱ harness），
     机制层不背判据的账。

字段契约（三面分清，谁都不许混）：
  · ``poignancy``          **派生面**（本模块写、decay/dream/保护下限读）——
    人手不直接改它（会被下一次赋值按账本重算覆盖）；
  · ``poignancy_manual``   **人工源**：人手写在这里（显式进 provenance）；
  · ``user_emphasis``      **用户强调显式旗标**（规则源之一，蓝图逐字）；
  · ``poignancy_prov``     provenance 单行 JSON（三源各自的价值/证据/谁胜出）。

融合口径：**各源取最大**（宁高勿低——显著性是保护性字段，低估的代价是关键
记忆被挤出，高估只多占一点检索加权）；同值并列时人工 > LLM > 规则（人的话
最重）。规则值 = Σ fired 权重截到 [0,1]（多规则互证叠加、单源封顶——
user-emphasis 单源即 1.0：用户显式强调就是保护下限的直接通道）。

规则源 → 账本面的映射（蓝图给的是规则名=账本名；具体形态按本仓 R4 统一账
实现，映射在此单源声明，evals/poignancy 的赋值矩阵 golden 钉住）：
  · tool-failure      = **cost 账本**：会话注入成本（injected_chars）达
    TOOLFAIL_COST_CHARS（≈2k tokens 的返工重放量级）→ 该会话条目挂显著性。
    cost 账本无「失败」语义位，本批以成本阈值代理（正常大会话会误挂——欠准
    的代价是高估显著性，方向安全）；真实失败事件桥随 ⑫ 联动轴（工具失败现场
    附件自动挂显著性）接管，此处显式留账。会话桥接两路：candidate 表
    fp→session（生产管线行）优先，回退 fm.source 的 cand-YYYYMMDD-<session>
    文件名解析（种子/手工形态）。
  · rework-supersede  = **supersede 链长**：ledger_events gate1 SUPERSEDE
    按 subject_id 计数，≥1 次返工即 fire（链长即次数）。
  · handoff-interrupt = **handoff 中断事件**：sys 账 handoff.contract 在场而
    handoff.outcome 缺席的任务（四步断在半程=里程碑中断）；条目名等于任务 id
    或以 ``<task>-`` 为前缀（⑱ 任务记忆命名 %s-s%d 同源）即 fire。
  · user-emphasis     = **显式旗标**：frontmatter ``user_emphasis`` 真值。
    ``pin`` 不在此列——pin 已是门④ 自己的否决通道，不复用同一旗标挂两个
    语义（双语义耦合会在「取消 pin 是否降显著性」上打架）。

接线边界（如实留账，同 curriculum「先原语后接线」节奏）：gates.review 的
保护下限豁免与 dream 消费端的优先级排序挂点在本模块函数（``is_protected``/
``protected_ids``/``queue_order``），gates.py/dream.py 不在本工作项 files[]
——接线随批；decay 侧第三因子消费已落（decay.salience_of 读 frontmatter）。

纯 stdlib；纯函数（assign/queue_order）与读账面（signals_of）、写面
（assign_root）分层；frontmatter 是人手编辑的面——所有值 coerce/截断/
单行化，坏值回缺省不抛（decay.poignancy_factor 同一姿态）。写面治理与
instinct 五写面同纪律：只读阀先答 + proclock「gate」写者锁 + 部分账回执
（assign_root docstring）。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from . import config, paths, store

FM_KEY = "poignancy"            # 派生面（decay/gate④/dream 消费，见模块 docstring）
FM_MANUAL = "poignancy_manual"  # 人工源（人手写这里）
FM_PROV = "poignancy_prov"      # provenance（单行 JSON）
USER_FLAG = "user_emphasis"     # 用户强调显式旗标（规则源）

PROTECT_FLOOR = 0.8   # 高显著性保护下限：≥ 此值永不进 evicted 档（dormant/archived）
TOOLFAIL_COST_CHARS = 4000   # cost 账本会话注入成本阈值（≈2k tokens 返工重放量级）

# 规则源权重（Σ fired 截 [0,1]）：三规则等权 0.6——单规则 <PROTECT_FLOOR
# （不进保护下限，只抬门④ 因子）、双规则/任两单源融合即 ≥floor（多账互证才
# 值得保护）；user-emphasis 单源 1.0（用户显式强调=保护下限的直接通道）。
RULE_WEIGHTS = {"tool-failure": 0.6, "rework-supersede": 0.6,
                "handoff-interrupt": 0.6, "user-emphasis": 1.0}

# 同值并列的胜出序（人的话最重 → 机器可解释源次之 → 账本派生殿后）
SOURCE_ORDER = ("manual", "llm", "rule")

_PROV_CAP = 600   # prov 单行 JSON 截断（frontmatter 行过长会拖垮逐行解析面）


# ── 根与只读阀（persona/skills 同款口径）──────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（skills._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（skills._readonly 同款：Root 对象读标记；路径形态补一次
    open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（原载荷形状；路径形态补建同一对象取同一载荷）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


# ── 值面（coerce/截断——frontmatter 是人手编辑的面）──────────────────

def clamp01(v) -> float | None:
    """显著性值 coerce 到 [0,1]；非数返回 None（调用方决定「不计入」还是回缺省
    ——与 decay.poignancy_factor 的差异：那边消费面回 0.0，这边赋值面要区分
    「写了非法值」与「没写」，None 不可谎报成 0）。"""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return min(1.0, max(0.0, f))


def _fmt(v: float) -> str:
    """派生面落盘形（两位小数——0.01 的粒度远细于权重步长 0.6 的判别需求）。"""
    return "%.2f" % (min(1.0, max(0.0, v)))


def _truthy(v) -> bool:
    """frontmatter 真值旗标（字符串面）：""/false/0/no/none/off 之外都算真。"""
    return str(v or "").strip().lower() not in ("", "false", "0", "no", "none", "off")


# ── 赋值（纯函数：fm + 信号 → 值 + provenance）───────────────────────

def assign(fm: dict, signals: dict[str, list], *, body: str = "",
           llm=None) -> dict:
    """三源融合赋值。

    - ``signals``：规则名 → 证据行列表（evidence dict/str，由 signals_of 采集）；
      **未知规则名 raise**（词汇表外的信号=调用方 bug，宁炸不猜——R4 枚举纪律
      同款）。
    - ``llm``：可选 LLM 源，callable(body) -> 数值 | None；异常/None/非数 =
      该源不可用（provenance 如实记，不编数——接真模型属 M7-G4 模型三件套）。
    - 返回 ``{"value", "winner", "provenance"}``：value ∈ [0,1]；provenance 是
      **结构化账**（三源各自 value/evidence + 胜出者），落盘形为单行 JSON
      （``provenance_line``）。

    手写 0 也是赋值（manual=0.0 会压掉规则源的同值并列——SOURCE_ORDER 里
    manual 在前）：想「关掉」一条的显著性，写 poignancy_manual: 0 即可，
    provenance 留痕这条人工否决。
    """
    unknown = [k for k in signals if k not in RULE_WEIGHTS]
    if unknown:
        raise ValueError("词汇表外的显著性规则：%s；已注册：%s"
                         % (unknown, ", ".join(sorted(RULE_WEIGHTS))))
    fm = fm or {}
    sources: dict[str, dict] = {}

    # 规则源：Σ fired 权重截 [0,1]，证据逐条留（provenance=哪条规则/哪次事件）
    rules_prov: dict[str, str] = {}
    rule_val = 0.0
    for rule in sorted(signals):
        evs = signals.get(rule) or []
        if not evs:
            continue
        rule_val += RULE_WEIGHTS[rule]
        rules_prov[rule] = store.one_line("; ".join(
            str(e.get("evidence") if isinstance(e, dict) else e) for e in evs),
            300) or "fired"
    rule_val = min(1.0, rule_val)
    if rules_prov:
        sources["rule"] = {"value": rule_val, "rules": rules_prov}

    # LLM 源（可选；不可用如实记账，不编数）
    if llm is not None:
        try:
            lv = clamp01(llm(body or ""))
            if lv is None:
                sources["llm"] = {"value": None, "evidence": "非数值返回"}
            else:
                sources["llm"] = {"value": lv}
        except Exception as exc:  # noqa: BLE001 - LLM 是外挂能力，坏了不挡赋值
            sources["llm"] = {"value": None,
                              "evidence": "llm-error:%s" % str(exc)[:80]}

    # 人工源（poignancy_manual；写了非法值=无效赋值，留痕不猜）
    mv = clamp01(fm.get(FM_MANUAL))
    sources["manual"] = ({"value": mv} if mv is not None
                         else {"value": None,
                               "evidence": "invalid" if fm.get(FM_MANUAL) else "absent"})

    counted = {s: p["value"] for s, p in sources.items() if p["value"] is not None}
    if counted:
        best = max(counted.values())
        winner = next(s for s in SOURCE_ORDER if counted.get(s) == best)
        value = best
    else:
        winner, value = "", 0.0
    prov = {"value": value, "winner": winner,
            "sources": {s: p for s, p in sources.items()}}
    return {"value": value, "winner": winner, "provenance": prov}


def provenance_line(prov: dict) -> str:
    """provenance dict → frontmatter 单行安全标量（键注入防线同 store.one_line）。"""
    return store.one_line(json.dumps(prov, ensure_ascii=False, sort_keys=True),
                          _PROV_CAP)


def provenance_complete(items: list[dict]) -> tuple[bool, list[str]]:
    """provenance 100% 断言：派生面写了非零 ``poignancy`` 的条目必须带非空
    ``poignancy_prov``。返回 (ok, 缺账清单)。零值条目不要求（0=不奖不罚，
    provenance 空=三源皆缺席，账自洽）。"""
    missing = []
    for it in items:
        try:
            v = float((it.get("fm") or {}).get(FM_KEY))
        except (TypeError, ValueError):
            continue
        if v > 0 and not str((it.get("fm") or {}).get(FM_PROV) or "").strip():
            missing.append(it.get("name") or it.get("id") or "?")
    return (not missing), missing


# ── 信号采集（读账面：ledger/cost/candidate → 规则证据）───────────────

def _session_of(conn, fm: dict, degraded: list[str] | None = None) -> str:
    """条目 → 会话 id（tool-failure 的 cost 账本桥接键）。生产管线行走
    candidate 表 fp→session；种子/手工形态回退 fm.source 文件名解析
    （pending_file_name 的 cand-YYYYMMDD-<session>.md 命名契约）。``degraded``
    出账通道（skill_refresh 保护面消费）：读败（sqlite.Error）记源名——
    「欠采不是误报」的 fail-open 契约不变，但欠采不再静默冒充零证据。"""
    fp = str((fm or {}).get("fp") or "")
    if fp and conn is not None:
        try:
            row = conn.execute("SELECT session FROM candidate WHERE fp=? LIMIT 1",
                               (fp,)).fetchone()
            if row and str(row[0] or "").strip():
                return str(row[0])
        except sqlite3.Error:
            if degraded is not None:
                degraded.append("candidate")
    src = str((fm or {}).get("source") or "")
    if src.startswith("cand-") and src.endswith(".md"):
        parts = src[5:-3].split("-", 1)
        if len(parts) == 2 and parts[1]:
            return parts[1]
    return ""


def _interrupted_tasks(conn, degraded: list[str] | None = None) -> set[str]:
    """handoff 中断任务集：contract 在场而 outcome 缺席（四步断在半程）。
    查询失败 → 空集（读账面 fail-open——显著性欠采不欠报，宁缺勿滥；
    ``degraded`` 出账通道记读败——skill_refresh 保护面消费）。"""
    try:
        contracted = {str(r[0] or "") for r in conn.execute(
            "SELECT DISTINCT subject_id FROM ledger_events "
            "WHERE gate='sys' AND action='handoff.contract'")}
        done = {str(r[0] or "") for r in conn.execute(
            "SELECT DISTINCT subject_id FROM ledger_events "
            "WHERE gate='sys' AND action='handoff.outcome'")}
        return contracted - done
    except sqlite3.Error:
        if degraded is not None:
            degraded.append("handoff")
        return set()


def _signals_ctx(conn) -> dict:
    """班前一次聚合预取（评审必改 2026-11-23 第二轮）：assign_root 逐条调
    signals_of 是 O(N×|ledger|) 二次方班——大根（detail 数百条 × 大账本）下
    中断集/supersede 计数/cost 会话成本每条目全账重扫，单班成本失控。四项
    各查一次：handoff 中断集、gate1 SUPERSEDE 按 subject 计数、cost 按会话
    注入成本、candidate fp→session 桥。读账面 fail-open：查询失败按缺席口径
    （欠采不欠报，宁缺勿滥，signals_of 同纪律）。"""
    ctx: dict = {"interrupted": set(), "supersede": {}, "cost": {},
                 "fp_session": {}}
    if conn is None:
        return ctx
    ctx["interrupted"] = _interrupted_tasks(conn)
    try:
        for sid, n in conn.execute(
                "SELECT subject_id, count(*) FROM ledger_events "
                "WHERE gate='gate1' AND action='SUPERSEDE' GROUP BY subject_id"):
            ctx["supersede"][str(sid or "")] = int(n or 0)
    except sqlite3.Error:
        pass
    try:
        for sess, chars, n in conn.execute(
                "SELECT session, coalesce(sum(injected_chars),0), count(*) "
                "FROM cost GROUP BY session"):
            ctx["cost"][str(sess or "")] = (int(chars or 0), int(n or 0))
    except sqlite3.Error:
        pass
    try:
        for fp, sess in conn.execute("SELECT fp, session FROM candidate"):
            if str(fp or "").strip() and str(sess or "").strip():
                ctx["fp_session"][str(fp)] = str(sess)
    except sqlite3.Error:
        pass
    return ctx


def signals_of(it: dict, conn=None, ctx: dict | None = None,
               degraded: list[str] | None = None) -> dict[str, list[dict]]:
    """条目 → 规则源证据（规则名 → [evidence dict]；未 fire 的规则不在返回值）。

    只读、绝不抛：账面读不了（conn None/表缺席/sqlite.Error）→ 该规则无证据
    （欠采不是误报——阈值不变，宁缺勿滥，dream 同款纪律）。fm-only 的
    user-emphasis 不依赖账面。evidence 是 provenance 的「哪条规则/哪次事件」
    ——内容自足，消费方（人审/GUI）不看原始账也能对上账。

    ``ctx``：班前聚合预取（_signals_ctx——assign_root 班级传一次拉全，代替
    逐条查账的 O(N×|ledger|) 二次方班，成本边界见其 docstring）；缺省 None=
    逐条查账（单条目调用形态，语义与聚合路径逐字节一致）。

    ``degraded``：读败出账通道（缺省 None=行为不变——既有调用方零感知）。
    conn 路径逐源读败（sqlite.Error）记源名（candidate/cost/supersede/
    handoff）——fail-open 契约不变，但 skill_refresh._protected 保护面须把
    「欠采」与「真无证据」分开，欠采不再静默冒充零证据（评审必改）；ctx
    路径的读败发生在班级聚合处，不进本通道（班级调用方自管）。
    """
    fm = it.get("fm") or {}
    name = it.get("name") or it.get("id") or ""
    out: dict[str, list[dict]] = {}

    if _truthy(fm.get(USER_FLAG)):
        out["user-emphasis"] = [{"evidence": "explicit-flag=%s" % USER_FLAG}]

    if conn is None and ctx is None:
        return out

    # 工具失败代价 = cost 账本（会话注入成本阈值代理；映射口径见模块
    # docstring——真实失败事件桥随 ⑫ 接管，此处留账）
    fp = str(fm.get("fp") or "")
    if ctx is not None and fp in ctx["fp_session"]:
        sess = ctx["fp_session"][fp]
    else:
        sess = _session_of(conn, fm, degraded)
    if sess:
        agg = ctx["cost"].get(sess) if ctx is not None else None
        if agg is not None:
            chars, n = agg
        elif conn is not None:
            chars, n = 0, 0
            try:
                row = conn.execute(
                    "SELECT count(*), coalesce(sum(injected_chars),0) FROM cost "
                    "WHERE session=?", (sess,)).fetchone()
                if row:
                    n, chars = int(row[0] or 0), int(row[1] or 0)
            except sqlite3.Error:
                if degraded is not None:
                    degraded.append("cost")
        else:
            chars, n = 0, 0
        if chars >= TOOLFAIL_COST_CHARS:
            out["tool-failure"] = [{
                "evidence": "cost-session=%s injected_chars=%d>=%d rows=%d"
                            % (sess, chars, TOOLFAIL_COST_CHARS, n)}]

    # 返工量 = supersede 链长（gate1 SUPERSEDE 按 subject_id 计数）
    if ctx is not None:
        n = ctx["supersede"].get(name, 0)
    else:
        n = 0
        try:
            n = int(conn.execute(
                "SELECT count(*) FROM ledger_events "
                "WHERE gate='gate1' AND action='SUPERSEDE' AND subject_id=?",
                (name,)).fetchone()[0] or 0)
        except sqlite3.Error:
            if degraded is not None:
                degraded.append("supersede")
            n = 0
    if n >= 1:
        out["rework-supersede"] = [
            {"evidence": "supersede-chain=%d subject=%s" % (n, name)}]

    # 里程碑中断 = handoff 中断事件（条目名=任务 id 或 <task>- 前缀）
    interrupted = ctx["interrupted"] if ctx is not None else \
        _interrupted_tasks(conn, degraded)
    hit = [t for t in sorted(interrupted)
           if name == t or name.startswith(t + "-")]
    if hit:
        out["handoff-interrupt"] = [
            {"evidence": "interrupted-task=%s (contract-without-outcome)" % t}
            for t in hit]
    return out


# ── 执行面（写派生字段；幂等——同账本重算同输出）─────────────────────

def assign_root(root, *, llm=None, dry_run: bool = False, cfg: dict | None = None,
                conn=None) -> dict:
    """全库赋值班：root.items() 逐条 collect→assign→写派生字段。

    返回 {ok, assigned(>0 条数), protected(≥floor 条数), items, changed,
    dry_run, provenance_missing, errors}。provenance 100% 是构造保证（value>0
    必带 prov 行）+ 出口自证（provenance_complete 复核，缺账即带病回执——
    missing 非空调用方应当败）。写面走 root.write_item（生产写口）；
    archived 终态条目不改写（终态只能 bring-back，同门④ 立场），但信号照采、
    账照算（报告面诚实）。

    治理面（评审必改 2026-11-23，与 instinct 五个写面/persona.rebuild 同纪律
    ——detail frontmatter 是读-改-写整文件）：
      · **只读阀**：_readonly 先答原载荷（只读根不再被静默写穿）；dry_run
        本就零写，试算面照常放行；
      · **写者锁**：真写面前持 proclock「gate」锁（instinct.update 同款懒取
        ——纯读/试算班零锁零开销）；被挡零写入退出（已算计数如实随回执，
        ok=False）；
      · **部分账**：单条 write_item 抛错记入 errors 继续整班（一条坏盘不再
        断裂全班）；回执 changed/errors 即部分账，errors 非空 → ok=False。
    """
    rp = _root_path(root)
    if not dry_run and _readonly(root):
        return _readonly_payload(root)
    own = conn is None
    c = conn if conn is not None else root.connect()
    lock = None
    try:
        items = root.items()
        assigned, protected, changed = 0, 0, 0
        errors: list[dict] = []
        floor = protect_floor(cfg)
        ctx = _signals_ctx(c)   # 班前一次聚合预取（逐条查账=O(N×|ledger|) 二次方班）
        for it in items:
            res = assign(it.get("fm") or {}, signals_of(it, c, ctx=ctx),
                         body=it.get("body") or "", llm=llm)
            if res["value"] > 0:
                assigned += 1
                if res["value"] >= floor:
                    protected += 1
            fm = dict(it.get("fm") or {})
            fm[FM_KEY] = _fmt(res["value"])
            fm[FM_PROV] = provenance_line(res["provenance"])
            status = str(fm.get("status") or "").strip().lower()
            if status == "archived":
                continue
            if fm != it.get("fm") and not dry_run:
                if lock is None:   # 有真写面才排队拿锁（试算/纯读班零锁零开销）
                    from . import proclock
                    lock = proclock.acquire(rp, "gate")
                    if not lock.get("ok"):
                        return {"ok": False, "locked": True,
                                "holder": lock.get("holder"),
                                "reason": "another-gate-run-in-progress",
                                "assigned": assigned, "protected": protected,
                                "items": len(items), "changed": changed,
                                "errors": errors, "dry_run": dry_run}
                try:
                    root.write_item(it["name"], fm, it.get("body") or "")
                    changed += 1
                except Exception as exc:  # noqa: BLE001 - 部分账：单条坏不裂全班
                    errors.append({"name": it["name"],
                                   "error": "%s:%s" % (type(exc).__name__,
                                                       str(exc)[:120])})
        out = {"ok": not errors, "assigned": assigned, "protected": protected,
               "items": len(items), "changed": changed, "dry_run": dry_run,
               "errors": errors}
        if not dry_run:
            missing = provenance_complete(root.items())[1]
            out["provenance_missing"] = missing
            out["ok"] = not missing and not errors
        else:
            out["provenance_missing"] = []
        return out
    finally:
        if lock is not None:
            from . import proclock
            proclock.release(rp, "gate")
        if own:
            try:
                c.close()
            except sqlite3.Error:
                pass


# ── 生效面：保护下限（门④）+ dream 队列优先 ─────────────────────────

def protect_floor(cfg: dict | None = None) -> float:
    """保护下限（配置键 ``POIGNANCY_PROTECT_FLOOR``；缺省单源 PROTECT_FLOOR）。
    坏值/负值回缺省（decay._f 同款纪律——保护下限不许被配置翻转成 0 后静默
    失效：0 是「关掉保护」的合法值吗？不是——保护下限的语义就是"存在下限"，
    0 等于取消生效处之三，负值同理；要关保护请把条目的 poignancy 配平）。
    """
    if not cfg:
        return PROTECT_FLOOR
    try:
        v = float(cfg.get("POIGNANCY_PROTECT_FLOOR", PROTECT_FLOOR))
    except (TypeError, ValueError):
        return PROTECT_FLOOR
    return v if 0.0 < v <= 1.0 else PROTECT_FLOOR


def is_protected(it: dict, cfg: dict | None = None) -> bool:
    """高显著性保护下限：poignancy ≥ floor → 永不进 evicted 档（dormant/
    archived；蓝图 ㊻ 生效三处之三）。坏值按 0（不保护——欠保护方向安全）。"""
    try:
        v = float((it.get("fm") or {}).get(FM_KEY))
    except (TypeError, ValueError):
        return False
    return v >= protect_floor(cfg)


def protected_ids(items: list[dict], cfg: dict | None = None) -> set[str]:
    """保护名单（gates.review 接线消费的投影面；接线留账见模块 docstring）。"""
    return {it["name"] for it in items if is_protected(it, cfg)}


def _refs(row: dict) -> list[str]:
    """dream_queue 行 → 引用的条目名（subject_id + target 的逗号成员
    ——cluster 提案的 target 是成员串，dream._job_cluster 同一命名）。"""
    names: list[str] = []
    for k in ("subject_id", "target"):
        for part in str(row.get(k) or "").split(","):
            part = part.strip()
            if part and part not in names:
                names.append(part)
    return names


def queue_order(rows: list[dict], items: dict[str, dict],
                cfg: dict | None = None) -> list[dict]:
    """dream 队列优先序（蓝图 ㊻ 生效三处之二）：按提案引用条目的最高
    poignancy 降序（高显著性的任务记忆先被睡眠班消费）；并列按 key 字典序
    （确定性——同输入恒同输出，claim 的行集可对账）。items 是 条目名→条目
    映射（root.items() 的 dict 化）；引用全不在场的提案 priority=0（垫底不剔除
    ——消费端自己按 kind 裁决，这里只排序）。

    **排序消费留账**：dream.claim 目前按 rowid 圈行（M3-G1-1 原语面）；优先级
    生效 = 消费端按本函数序领班或 emit 侧按优先序入队，随 dream 接线批落——
    本函数是排序口径单源，evals/poignancy 钉住。
    """
    def prio(row: dict) -> float:
        best = 0.0
        for n in _refs(row):
            it = items.get(n)
            try:
                v = float((it or {}).get("fm", {}).get(FM_KEY))
            except (TypeError, ValueError):
                continue
            best = max(best, v)
        return best

    return sorted(rows, key=lambda r: (-round(prio(r), 6),
                                       str(r.get("key") or r.get("rowid") or "")))
