"""contradiction —— 矛盾参数化三档（M3-G3-1：蓝图 §4⑤ / 上限表·⑤ 的机制层）。

蓝图 ⑤ 目标原文（等级 B；撤「打破互斥」）：参数化三档（**零 LLM 候选带 →
lint 门 → 按类型可配裁决：默认审计；fact/decision 可配自动 supersede；
identity/policy/convention 强制人审**）；每矛盾是 rel 边+evidence，历史全
保留；自动档需 ≥2 独立来源印证前置+可逆+receipt。

三档的机制语义（同输入恒同输出，裁决全程零 LLM——LLM 属语义裁决器，挂
后继批注入面；本模块是确定性机制层）：
  · audit（**缺省**）：零改写。每候选立案（contradicts rel 边+receipt），
    绝不 supersede——验收判据「审计模式零静默改写」钉在 tests/test_contradiction.py；
  · human：零改写，路由全部指向人审队列（接线批消费）；
  · auto：双前置全过才 supersede——① pair 类型 ∈ 可配自动档（见下）；
    ② 赢家侧 ≥2 独立来源印证。任一不满足降级 review（fail-closed：条件
    不满足宁可人审，绝不静默放行）。

类型化裁决的两张表（蓝图钉死，不是可调参数）：
  · FORCED_HUMAN_TYPES = identity/policy/convention——**强制人审，调用方
    传 auto_types 也剔不掉**（adjudicate 先剥再交集，tests 钉住）；
  · DEFAULT_AUTO_TYPES = fact/decision——可配（调用方传 auto_types）。
  · claim 类型读 frontmatter `claim_type`（与记忆五类 type=semantic/… 是
    两个轴，不混用）；`contradiction_type` 为登记别名（冻结语料
    contradictions_v1 的种入键——recipe.md 已随语料 sha 冻结不可改，键位
    对齐落在本读取面 + evals 回执注记，2026-11-17 评审）；缺省/未知值归
    "unknown"，按强制人审口径 fail-closed。

「独立来源」的库内口径：fm 的 `sessions`（会话集合指纹，gates._bump_sessions
维护）与 `session_count`（=集合大小，老库取 max）——门① dup 分支的 REFER
账行是它唯一的真实来源（同一事实被另一个会话重复写入），本模块只读不另立
第二份计数。会话名是哈希前缀（隐私设计），这里只计数不还原。

propose-only 纪律（同 dedup/dream，R4 账本纪律）：本模块**不新增 ACTIONS
枚举、不直写 frontmatter**——auto 档生效走生产原语 gates.supersede（取代
不删文件、SUPERSEDE 账行+superseded_by 触发器边=「裁决写 rel+账本双行」
的蓝图机制句）；立案走 rel.record（contradicts 是无账行的手工三类边，
rel.py 原语留的正是这个位）；可逆走 gates.restore_superseded（RESTORE
账行+触发器落 superseded_by 的 invalid_at）。

已知边界（如实写明，接线随批）：
  · lint 门=睡眠引擎作业（蓝图机制句）——本批只出原语（detect/lint/
    adjudicate/apply/revert），dream 五作业接线与 eco.toml 模式键（须
    config._ALIASES 登记+同批消费者，config.py 不在本项 files[]）挂后继批；
    mode/auto_types 由调用方传参，本模块不读配置、不持有第二份读取口径；
  · 人审队列（review 路由的消费面）与 cli/serve 接线不在本项 files[]；
  · 候选带信号是确定性启发（键值冲突+否定翻转），精确率判据（对冻结标签
    ≥90%）属 evals/contradictions 场景库批（冻结族已注册，deliver=M3）；
  · 值信号只认 `键[:：=]数字` 形（带分隔符），自然语言数值表述（"端口为
    8080"）不进带——欠采不是误报，宁缺勿滥（dream 带枚举同纪律）；
  · O(n²) 逐圈配对——已知边界同 dedup.candidate_band / dream._band_pairs；
  · contradicts 边 ts 取日粒度（同日重放 OR IGNORE 幂等）；跨日重复立案由
    lint 的 already-filed 检查拦（rel 已有该对边即弃，conn 缺席时如实跳过
    该检查并登记 rel_checked=False）。
"""
from __future__ import annotations

import re
import sqlite3

from . import config, paths, similarity, store

# ── 档位与类型表（改语义 = 改这里 + 同步消费方注记）──────────────────────

MODES = ("human", "auto", "audit")
DEFAULT_MODE = "audit"                 # 蓝图原句：「默认审计」
CLAIM_TYPES = ("fact", "decision", "identity", "policy", "convention")
FORCED_HUMAN_TYPES = ("identity", "policy", "convention")   # 强制人审，不可配掉
DEFAULT_AUTO_TYPES = ("fact", "decision")                   # 可配自动档缺省
# pair 类型 = 双方 claim 类型里风险最高者（RISK_ORDER 首个命中）；unknown
# 排最前——未知类型按强制人审口径 fail-closed。
RISK_ORDER = ("unknown",) + FORCED_HUMAN_TYPES + ("decision", "fact")

TOPIC_BAND = 0.60                # 否定翻转候选带（低于聚类带——候选带不是裁决）
DEFAULT_REASON = "矛盾裁决（⑤ 参数化三档 · M3-G3-1）"

_NEGATIONS = ("不是", "并非", "并没有", "不再是", "没有", "已不", "不在",
              "never", "not ", "no ", "isn't", "aren't", "cannot", "can't",
              "won't", "doesn't", "don't", "is not", "are not", "was not")
# 值信号：`键[:：=]数字`（键不含空白/分隔/成对标点；值只认数字）。
_VALUE_RE = re.compile(r"([^\s：:=，,。；;()（）\[\]【】]{1,16})\s*[:：=]\s*([0-9]+)")


# ── 条目形归一 ────────────────────────────────────────────────────────

def claim_type(it: dict) -> str:
    """条目的 claim 类型：frontmatter `claim_type`（生产键）为准，
    `contradiction_type` 为登记别名（冻结语料 contradictions_v1 按
    `contradiction_type` 种入/读取——recipe.md 已随语料 sha 冻结不可改，
    键位对齐落在本读取面 + evals 回执注记，2026-11-17 评审）：五类之一，
    否则 "unknown"（fail-closed——未知类型按强制人审口径走，绝不猜成
    fact）。"""
    fm = (it or {}).get("fm", (it or {}))
    raw = str(fm.get("claim_type") or fm.get("contradiction_type") or "").strip().lower()
    return raw if raw in CLAIM_TYPES else "unknown"


def _int(v) -> int:
    """门① 同款引号数字兼容（gates._int 的本地镜像——只读计数，不为它拖
    整个 gates import 链；语义漂移由 tests 对拍钉住）。"""
    try:
        s = str(v).strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
            s = s[1:-1].strip()
        return int(s)
    except (TypeError, ValueError):
        return 0


def _norm_items(items: list[dict]) -> list[dict]:
    """条目形归一：id/scope/body/created/status/fate/claim_type/claim_type_alias/
    sessions/session_count 定形（detail 行形与裸 dict 两可；dedup._norm_items
    同款）。claim_type_alias = `contradiction_type` 别名键的合法值（缺省/非法
    值 ""）——adjudicate 用它对双键同场且值不一致的条目在 receipt 留分歧注记
    （数据完整性异常信号，2026-11-17 评审 P3；claim_type 优先的裁定语义不变）。
    缺 id 或 body 即 ValueError（矛盾对着无主条目跑＝假账）。"""
    out = []
    for it in items:
        fm = it.get("fm") or {}
        eid = str(it.get("id") or it.get("name") or fm.get("id") or "").strip()
        if not eid:
            raise ValueError("contradiction 条目缺 id")
        if it.get("body") is None:
            raise ValueError("contradiction 条目缺 body：%s" % eid)
        sessions = tuple(x for x in str(fm.get("sessions") or "").split(",") if x)
        alias = str(fm.get("contradiction_type") or "").strip().lower()
        out.append({"id": eid,
                    "scope": store.norm_scope(it.get("scope") or fm.get("scope")
                                              or "global"),
                    "body": str(it["body"]),
                    "created": str(fm.get("created") or ""),
                    "status": str(it.get("status")
                                  or fm.get("status") or "active").strip().lower(),
                    "fate": str(it.get("fate")
                                or fm.get("fate") or "").strip().lower(),
                    "claim_type": claim_type(it),
                    "claim_type_alias": alias if alias in CLAIM_TYPES else "",
                    "sessions": sessions,
                    "session_count": _int(fm.get("session_count"))})
    return out


def _sources(it: dict) -> dict:
    """一个条目的独立来源账（只读 fm，不另立第二份计数）：sessions 集合
    （哈希前缀，只计数）+ session_count 兜底（老库无 sessions 字段）。
    count = max(len(sessions), session_count, 1)——与 gates._bump_sessions
    的取大口径一致，绝不把历史计数抹掉。"""
    count = max(len(it["sessions"]), it["session_count"], 1)
    return {"sessions": sorted(it["sessions"]), "count": count}


# ── 候选带（零 LLM）──────────────────────────────────────────────────

def _value_claims(body: str) -> dict[str, set[str]]:
    """正文里的 `键[:：=]数字` 断言表：键 → 值集合。只认带分隔符形（已知
    边界见模块 docstring——欠采不是误报）。"""
    out: dict[str, set[str]] = {}
    for m in _VALUE_RE.finditer(body):
        out.setdefault(m.group(1), set()).add(m.group(2))
    return out


def _has_negation(body: str) -> bool:
    low = body.lower()
    return any(t in low for t in _NEGATIONS)


def _signal(a: dict, b: dict, sim: float) -> tuple[str, str] | None:
    """逐对确定性信号（零 LLM）。返回 (signal, evidence) 或 None。

      · value   同键不同值（值集不相交）——最具体的矛盾形；
      · negation 词面近（sim ≥ TOPIC_BAND）且否定极性相反（一方有否定词、
                另一方没有）——双方都有/都没有不算（极性不可判的宁缺勿滥）。

    value 优先：一pair 一候选一信号（立案幂等的键是对，不是信号）；两信号
    同时在场时 evidence 并记，signal 记 value。"""
    va, vb = _value_claims(a["body"]), _value_claims(b["body"])
    conflict = sorted(k for k in va.keys() & vb.keys() if not (va[k] & vb[k]))
    neg = (_has_negation(a["body"]), _has_negation(b["body"]))
    if conflict:
        k = conflict[0]
        ev = "value=%s:%s!%s" % (k, "|".join(sorted(va[k])), "|".join(sorted(vb[k])))
        if neg[0] != neg[1]:
            ev += " negation"
        return "value", ev
    if sim >= TOPIC_BAND and neg[0] != neg[1]:
        return "negation", "negation sim=%.3f" % sim
    return None


def detect(items: list[dict]) -> list[dict]:
    """零 LLM 候选带：**逐圈**枚举信号对（跨圈对不枚举——scope 红线，gates
    有跨圈泄漏事故史）。O(n²) 已知边界同 dedup.candidate_band。返回候选
    [{a, b, scope, signal, score, evidence}]，对内 id 字典序，全表按
    (scope, a, b) 序。只出候选不裁决（候选带不是裁决）。"""
    norm = _norm_items(items)
    by_scope: dict[str, list[dict]] = {}
    for it in norm:
        by_scope.setdefault(it["scope"], []).append(it)
    out = []
    for scope in sorted(by_scope):
        group = sorted(by_scope[scope], key=lambda x: x["id"])
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                sim = similarity.ratio(a["body"], b["body"])
                sig = _signal(a, b, sim)
                if sig is None:
                    continue
                out.append({"a": a["id"], "b": b["id"], "scope": scope,
                            "signal": sig[0], "score": round(sim, 4),
                            "evidence": sig[1]})
    out.sort(key=lambda c: (c["scope"], c["a"], c["b"]))
    return out


# ── lint 门（候选带 → 裁决前最后一道确定性闸）────────────────────────

def _edge_exists(conn, a: str, b: str) -> bool | None:
    """rel 里该对是否已有 contradicts 边（双向）。conn None → None（查不了
    如实报，不猜）；表缺席/查询失败 → None（fail-open：立案面宁重复不漏——
    漏检会把已立案对再立一次，重复行可对账；假阴性比假阳性便宜）。"""
    if conn is None:
        return None
    try:
        hit = conn.execute(
            "SELECT 1 FROM rel WHERE kind='contradicts' "
            "AND ((src=? AND dst=?) OR (src=? AND dst=?)) LIMIT 1",
            (a, b, b, a)).fetchone()
    except sqlite3.Error:
        return None
    return hit is not None


def lint(candidates: list[dict], items: list[dict], conn=None,
         merge_threshold: float | None = None) -> dict:
    """lint 门：候选带 → 裁决前的确定性闸（蓝图机制句「lint 门=睡眠引擎
    作业」的作业体，接线挂后继批）。逐候选按序判，命中即弃（一候选一原因）：

      self          自对（防御性——detect 不会产，手供候选会）
      cross-scope   跨圈（红线断言在 lint 再落一道——defensive depth）
      no-signal     信号复检不过（lint 不信上游：候选进场必须能复现确定性信号）
      not-active    一方非 active/已被取代（历史全保留：已决矛盾不是新矛盾）
      dedup-domain  sim ≥ merge 带且否定极性相同且**非 value 信号**（重复不是
                    矛盾——归 dedup 管辖，带各管一段，dream dedup/cluster 阈值
                    分档同款；2026-11-17 评审：同模板改一个值是最常见真实矛盾
                    形，value 信号豁免本分支——sim 高不吞真值冲突。在当前两类
                    信号下 negation 对极性必异，本分支对 detect 产物不再触发，
                    保留为防御深度：手供候选/未来信号形）
      already-filed rel 已有该对 contradicts 边（conn 缺席/查不了 → 跳过该
                    检查，rel_checked=False 如实登记）

    返回 {"candidates": [过闸候选], "dropped": [{a,b,reason}], "rel_checked": bool}。
    """
    if merge_threshold is None:
        merge_threshold = config.MERGE_THRESHOLD
    norm = _norm_items(items)
    by_id = {it["id"]: it for it in norm}
    kept, dropped = [], []
    rel_checked = conn is not None
    for cand in candidates:
        a, b = str(cand.get("a") or ""), str(cand.get("b") or "")
        ia, ib = by_id.get(a), by_id.get(b)
        why = None
        if not a or not b or a == b or ia is None or ib is None:
            why = "self" if (a == b or not a or not b) else "unknown-id"
        else:
            # sim/信号各算一次（旧版在 no-signal 与 dedup-domain 两处重复现算）
            sim = similarity.ratio(ia["body"], ib["body"])
            sig = _signal(ia, ib, sim)
            if ia["scope"] != ib["scope"]:
                why = "cross-scope"
            elif sig is None:
                why = "no-signal"
            elif ia["status"] != "active" or ib["status"] != "active" \
                    or ia["fate"] == "superseded" or ib["fate"] == "superseded":
                why = "not-active"
            elif sig[0] != "value" \
                    and float(sim) >= float(merge_threshold) \
                    and _has_negation(ia["body"]) == _has_negation(ib["body"]):
                why = "dedup-domain"     # value 信号豁免（2026-11-17 评审，见上注）
            else:
                have = _edge_exists(conn, a, b)
                if have is None:
                    rel_checked = False
                elif have:
                    why = "already-filed"
        if why:
            dropped.append({"a": a, "b": b, "reason": why})
        else:
            kept.append(cand)
    kept.sort(key=lambda c: (str(c.get("scope") or ""), str(c.get("a") or ""),
                             str(c.get("b") or "")))
    return {"candidates": kept, "dropped": dropped, "rel_checked": rel_checked}


# ── 类型化裁决（三档路由）────────────────────────────────────────────

def pair_type(t_a: str, t_b: str) -> str:
    """pair 的裁决类型 = 双方 claim 类型里风险最高者（RISK_ORDER 首个命中）。"""
    both = {t_a, t_b}
    for t in RISK_ORDER:
        if t in both:
            return t
    return "unknown"


def adjudicate(candidates: list[dict], items: list[dict],
               mode: str = DEFAULT_MODE,
               auto_types=DEFAULT_AUTO_TYPES) -> list[dict]:
    """逐候选路由（三档；mode 不在 MODES → ValueError fail-closed）。

    auto 档的双前置：
      ① 类型：pair_type ∈ auto_types ∩ CLAIM_TYPES，且**先剥 FORCED_HUMAN_TYPES
         再交集**——调用方传 auto_types=("identity",) 也无效（蓝图钉死强制人审）；
         unknown 恒不在交集（fail-closed）。
      ② 印证：赢家侧独立来源 ≥2（_sources，fm sessions/session_count 单源）。
         双方都 <2 → review（绝不静默放行）。
    赢家确定性：独立来源多者赢；并列取 created 更晚者（新事实取代旧事实）；
    再并列取 id 字典序大者（全序钉死，重放恒同）。

    每纸裁决 = receipt（route/winner/loser/pair_type/corroboration/why/
    claim_type_note/reversible 全在场——apply 与 revert 只吃 receipt，不再读
    库判语义；claim_type_note 是双键同场且值不一致的分歧注记，2026-11-17
    评审 P3）。"""
    if mode not in MODES:
        raise ValueError("contradiction.adjudicate: mode %r 不在 MODES（%s）"
                         % (mode, "|".join(MODES)))
    # 强制人审先剥再交集：auto_types 配置再宽也配不出 identity/policy/convention。
    auto = tuple(t for t in (auto_types or ())
                 if t in CLAIM_TYPES and t not in FORCED_HUMAN_TYPES)
    norm = _norm_items(items)
    by_id = {it["id"]: it for it in norm}
    out = []
    for cand in sorted(candidates, key=lambda c: (str(c.get("scope") or ""),
                                                  str(c.get("a") or ""),
                                                  str(c.get("b") or ""))):
        a, b = str(cand.get("a") or ""), str(cand.get("b") or "")
        ia, ib = by_id.get(a), by_id.get(b)
        if ia is None or ib is None or a == b:
            continue                     # lint 该拦的形——adjudicate 不救（不猜）
        pt = pair_type(ia["claim_type"], ib["claim_type"])
        # 双键分歧注记（2026-11-17 评审 P3）：`claim_type` 与别名键
        # `contradiction_type` 同场且合法值不一致 = 数据完整性异常信号——
        # receipt 留注记供接线批对账；claim_type 优先的裁定语义不变（键位
        # 一致或单键在场 → 空串）。
        div = []
        for side, iv in (("a", ia), ("b", ib)):
            if iv["claim_type_alias"] and iv["claim_type_alias"] != iv["claim_type"]:
                div.append("%s: claim_type=%s 优先于 contradiction_type=%s"
                           % (side, iv["claim_type"], iv["claim_type_alias"]))
        div_note = "；".join(div)
        sa, sb = _sources(ia), _sources(ib)
        route, why, winner, loser = "", "", "", ""
        if mode == "audit":
            route, why = "record", "audit-mode-zero-rewrite"
        elif mode == "human":
            route, why = "review", "human-mode"
        elif pt not in auto:
            route = "review"
            why = ("type-forced-human" if pt in FORCED_HUMAN_TYPES or pt == "unknown"
                   else "type-not-auto")
        elif max(sa["count"], sb["count"]) < 2:
            route, why = "review", "corroboration<2"
        else:
            # 赢家：印证多 > created 晚 > id 字典序大（全序，重放恒同）。
            ka = (sa["count"], ia["created"], a)
            kb = (sb["count"], ib["created"], b)
            winner, loser = (a, b) if ka >= kb else (b, a)
            route, why = "supersede", "auto-supersede"
        sw = sa if winner == a or not winner else sb
        out.append({"a": a, "b": b, "scope": str(cand.get("scope") or "global"),
                    "signal": str(cand.get("signal") or ""),
                    "evidence": str(cand.get("evidence") or ""),
                    "pair_type": pt, "types": [ia["claim_type"], ib["claim_type"]],
                    "route": route, "mode": mode, "why": why,
                    "claim_type_note": div_note,
                    "winner": winner, "loser": loser,
                    "corroboration": {"a": sa, "b": sb},
                    "winner_sources": dict(sw) if winner else None,
                    "reversible": route == "supersede"})
    return out


def _record_edge(conn, rel, v: dict, src: str, dst: str) -> str:
    """contradicts 边落库（evidence=receipt 要素——「每矛盾是 rel 边+evidence」）。
    已有该对边 → "exists"（幂等，不重写）；落成 → "written"；落不成 raise
    （好边无声丢失 = 假立案，2026-11-16 评审 rel.record 返回值纪律）。"""
    ev = ("contradiction mode=%s signal=%s types=%s winner=%s sources=%s"
          % (v.get("mode"), v.get("signal"),
             "|".join(v.get("types") or []),
             v.get("winner") or "-",
             (v.get("winner_sources") or {}).get("count", "-")))
    if _edge_exists(conn, src, dst):
        return "exists"
    if rel.record(conn, "contradicts", src, dst, ts=paths.today(),
                  evidence=ev[:200]):
        return "written"
    raise RuntimeError("rel.record 未落（conn/ensure 失败）")


# ── 流水线入口（零写入）与生效面 ─────────────────────────────────────

def run(root, items: list[dict] | None = None,
        mode: str = DEFAULT_MODE, auto_types=DEFAULT_AUTO_TYPES,
        merge_threshold: float | None = None) -> dict:
    """detect → lint → adjudicate 一班跑（**零写入**——生效走 apply）。

    items 缺省 = root 全部条目（**不过滤 active**——lint 的 not-active 检查
    正是要在流水线里把已决矛盾挡在裁决外，宇宙不预过滤才让 lint 有得拦）。
    lint 的 rel 检查走 root.connect_ro()（只读；表缺席 fail-open 如实登记）。
    返回 {candidates, dropped, verdicts, linted, stats, rel_checked}。"""
    its = root.items() if items is None else items
    conn = root.connect_ro() if root is not None else None
    try:
        cands = detect(its)
        linted = lint(cands, its, conn=conn, merge_threshold=merge_threshold)
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    verdicts = adjudicate(linted["candidates"], its, mode=mode,
                          auto_types=auto_types)
    routes: dict[str, int] = {}
    for v in verdicts:
        routes[v["route"]] = routes.get(v["route"], 0) + 1
    return {"candidates": len(cands), "dropped": linted["dropped"],
            "linted": linted["candidates"], "verdicts": verdicts,
            "rel_checked": linted["rel_checked"],
            "stats": {"detect": len(cands), "lint_pass": len(linted["candidates"]),
                      "lint_drop": len(linted["dropped"]), "routes": routes}}


def apply(root, verdicts: list[dict], reason: str = DEFAULT_REASON) -> dict:
    """裁决生效面（**只吃 adjudicate 的 receipt**）：
      record  → contradicts 边（rel.record，evidence=receipt 要素；ts=当天，
                同日重放 OR IGNORE 幂等）——零 frontmatter 改写（审计档的
                「零静默改写」由机制保证：此路由到不了任何条目写路径）；
      supersede → gates.supersede（SUPERSEDE 账行+触发器 superseded_by 边）
                + contradicts 边——「裁决写 rel+账本双行」；幂等：loser 已
                superseded → skipped（dedup.apply 同款，重放零新账行）；
      review  → 零写入（人审队列消费挂接线批）。

    scope 断言在生效点（2026-11-17 评审，defensive depth，dedup.apply 同款）：
    record/supersede 两路由的端点按 root.item 的在库 scope 复核（不信任
    verdict dict 自带的 scope——直喂 apply 的 verdict 可绕过 lint 的
    cross-scope 闸），不同圈一律拒并计入 failed——跨圈 supersede/立案不许
    静默生效。

    receipt 逐条带 verdict 的 winner/loser（revert 只认 receipt loser，不再
    按 fate 猜被取代侧——链式取代下猜侧会恢复错侧且漏恢复，2026-11-17 评审）。
    门失败语义钉明：gates.supersede 返回 ok=False → 计 failed、**不落
    contradicts 边**（receipt 不出现 edge=written ∧ supersede.ok=False 并存，
    revert 的 not-executed 跳过不会留下无主边）；幂等重放（loser 已
    superseded）的边属历史班次的既存事实，照常落（OR IGNORE 幂等）。

    单条失败不中断整批（异常计入 failed，dedup.apply 同款）；返回 receipt：
    {ok, mode, recorded, superseded, review, skipped, failed, receipts}——
    ok 指生效面本身跑通（rel 表可用；逐条失败一律计 failed 不抬到班级），
    接线批消费方统一查 result["ok"]（2026-11-17 评审：早退/成功两路径键形
    一致，成功路径不许缺 ok）。

    事务纪律（与门/dedup 的多连接写路径对表）：gates.supersede 用自己的连接
    且自管 commit——本连接若握着未提交的写事务，第二个写连接会 SQLITE_BUSY。
    故 ① 进场先 rel.ensure（建 rel 表+产边触发器，幂等；SUPERSEDE 账行的
    superseded_by 边依赖触发器已在场，必须在首笔账行之前建好）；② supersede
    裁决先走门（已提交）再落 contradicts 边、随落随 commit（逐裁决提交）；
    ③ 进程死在两步之间 = SUPERSEDE 账行在场而 contradicts 边缺席——残缺态
    可对账（receipt 缺失即露馅），不假装两行原子。"""
    from . import gates, rel                  # 惰性：写路径才载（dedup 同款）
    conn = root.connect()
    recorded, superseded, review, skipped, failed = [], [], 0, [], []
    receipts = []
    try:
        if not rel.ensure(conn):
            return {"ok": False,
                    "mode": str((verdicts[0].get("mode") if verdicts else "") or ""),
                    "error": "rel-tables-unavailable",
                    "recorded": [], "superseded": [], "review": 0,
                    "skipped": [], "receipts": [],
                    "failed": [{"id": str(v.get("a") or ""), "error": "rel-unavailable",
                                "detail": "rel 表建不成（库只读？）——零生效"}
                               for v in verdicts]}
        for v in verdicts:
            route = str(v.get("route") or "")
            a, b = str(v.get("a") or ""), str(v.get("b") or "")
            rec = {"a": a, "b": b, "route": route,
                   "winner": str(v.get("winner") or ""),
                   "loser": str(v.get("loser") or ""),
                   "edge": None, "supersede": None, "error": None}
            try:
                if route == "record":
                    ia, ib = root.item(a), root.item(b)
                    if ia is None or ib is None:
                        raise RuntimeError("端点不在库（生效点复核）")
                    if ia["scope"] != ib["scope"]:
                        failed.append({"id": a, "error": "scope-mismatch",
                                       "detail": "a scope=%s vs b scope=%s（跨圈立案"
                                                 "不生效——生效点同圈复核）"
                                                 % (ia["scope"], ib["scope"])})
                        rec["error"] = "scope-mismatch"
                    else:
                        rec["edge"] = _record_edge(conn, rel, v, a, b)
                        recorded.append(a)
                        conn.commit()
                elif route == "supersede":
                    loser, winner = str(v.get("loser") or ""), str(v.get("winner") or "")
                    it, new_it = root.item(loser), root.item(winner)
                    if it is None or new_it is None:
                        raise RuntimeError("loser/winner 不在库（生效点复核）")
                    if it["scope"] != new_it["scope"]:
                        failed.append({"id": loser, "error": "scope-mismatch",
                                       "detail": "loser scope=%s vs winner scope=%s"
                                                 "（跨圈 supersede 不生效——生效点"
                                                 "同圈复核）"
                                                 % (it["scope"], new_it["scope"])})
                        rec["error"] = "scope-mismatch"
                    elif str((it.get("fm") or {}).get("fate") or "").lower() \
                            == "superseded":
                        skipped.append(loser)
                        rec["supersede"] = {"ok": True, "skipped": True}
                        # 重放班的边属历史班次既存事实：照常落（OR IGNORE 幂等）
                        rec["edge"] = _record_edge(conn, rel, v, loser, winner)
                        conn.commit()
                    else:
                        out = gates.supersede(root, loser, winner,
                                              reason="%s mode=auto type=%s"
                                                     % (reason, v.get("pair_type")))
                        rec["supersede"] = out
                        if out.get("ok"):
                            superseded.append(loser)
                            # 边向固定 src=旧（被取代侧），dst=新；门已提交后再
                            # 落边（未提交写事务 + 第二写连接 = BUSY，见上方
                            # 事务纪律）。门失败则不落边（失败分支语义，见上）。
                            rec["edge"] = _record_edge(conn, rel, v, loser, winner)
                            conn.commit()
                        else:
                            failed.append({"id": loser, "error": out.get("error"),
                                           "detail": str(out.get("detail", ""))[:200]})
                            rec["error"] = "supersede-failed:%s" % out.get("error")
                elif route == "review":
                    review += 1
                else:
                    raise RuntimeError("未知 route %r（receipt 被改？）" % route)
            except Exception as exc:      # noqa: BLE001 - 单条炸不中断整批
                rec["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
                failed.append({"id": a, "error": "exception", "detail": rec["error"]})
            receipts.append(rec)
    finally:
        try:
            conn.close()
        except sqlite3.Error:
            pass
    return {"ok": True,
            "mode": str((verdicts[0].get("mode") if verdicts else "") or ""),
            "recorded": recorded, "superseded": superseded, "review": review,
            "skipped": skipped, "failed": failed, "receipts": receipts}


def revert(root, receipts: list[dict]) -> dict:
    """可逆面（验收判据「自动档可逆」）：吃 apply 的 receipts，对
    route=supersede 且生效了的 loser 走 gates.restore_superseded（RESTORE
    账行+触发器落 superseded_by 边的 invalid_at——时点真值从此重判真）。
    record/review 路由零改写，无回滚对象（天然可逆，跳过如实登记）。

    被取代侧以 receipt 的 loser 为准（apply 已把 verdict 的 winner/loser 写
    进 receipt）——旧版按「先 b 后 a 的当前 fate」猜被取代侧，链式取代下会
    恢复错侧且漏恢复（2026-11-17 评审实测：3 条链式矛盾 apply superseded=
    [f1,f2] 后 revert 只 restored=[f2]，f1 永久滞留 superseded，「自动档
    可逆」判据在链式场景破）。fate 复核只做断言不做猜测：loser 现已不是
    superseded（被本班更早的 receipt 回滚过/被旁路改写）→ 如实跳过。"""
    from . import gates                       # 惰性：写路径才载（dedup 同款）
    restored, skipped, failed = [], [], []
    for rec in receipts or []:
        if rec.get("route") != "supersede":
            skipped.append({"id": rec.get("a"), "why": "no-rewrite"})
            continue
        if not (rec.get("supersede") or {}).get("ok"):
            skipped.append({"id": rec.get("a"), "why": "not-executed"})
            continue
        if (rec.get("supersede") or {}).get("skipped"):
            # 本次 apply 是幂等重放（loser 早已 superseded）——回滚对象不属于
            # 本班，revert 不越权替历史班次翻案（要翻就喂那份 receipt）。
            skipped.append({"id": rec.get("a"), "why": "replayed-skipped"})
            continue
        loser = str(rec.get("loser") or "")
        it = root.item(loser) if loser else None
        if it is None or str((it.get("fm") or {}).get("fate") or "").lower() \
                != "superseded":
            skipped.append({"id": rec.get("a"), "why": "not-superseded-now"})
            continue
        out = gates.restore_superseded(root, loser)
        (restored if out.get("ok") else failed).append(
            loser if out.get("ok") else {"id": loser, "error": out.get("error")})
    return {"restored": restored, "skipped": skipped, "failed": failed}
