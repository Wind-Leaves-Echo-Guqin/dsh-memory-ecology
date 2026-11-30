"""routes —— 库内管线任务级路由注册表（蓝图 §4㉜ · M8-G1-3 机制层）。

蓝图㉜目标原文（等级 B）：「任务级路由注册表：每子任务独立 route+预算+降级链
（LLM→规则→拒绝留账）；核心零 LLM（V5）」。机制行：「llm_routes 配置段；注入
模式泛化」。证明口径（上限表·㉜）：路由契约测试（三态断言）；账本按子任务计成本。

设计取舍：
  - **三态契约**：一次 run 的终态 ∈ STATES——"llm"（LLM 档产出）、"rules"
    （降级到规则档产出）、"rejected"（链走完仍无产出 → **拒绝留账**）。降级链
    是子任务自己的配置，不是全局开关——同一管线里判圈可以走 LLM、画像措辞
    只走规则，互不牵动。
  - **核心零 LLM（V5）**：默认注册表不含任何 llm 档（DEFAULT_CHAIN=("rules",)）；
    llm/rules 执行器都由调用方注入——gates.distill(llm=…) / gates.integrate(
    scope_judge=…) 的注入模式泛化成统一执行器契约（fn(task, payload, budget)）。
    不注入 llm 时链自动从 llm 档降下去——核心管线在不联网的机器上行为不变。
  - **预算护栏**：预算是 LLM 档的 token 上限，随调用传给执行器（执行器自律）
    +run 兜底复核（返回 tokens 超预算即判 over-budget 降级，**已花 token 照账**）
    ——执行器违规拦在管线层，不靠对方自觉。链里配了 llm 档就必须配正整数
    预算（load_registry 拒收无预算的 llm 档：无界花钱的配置不进注册表）。
  - **llm_routes 配置段自解析**（不改 config.py）：config 的扁平「短名大写」
    模型装不下「段内每子任务一档」的表结构——[llm_routes.trait] 归一后只剩
    CHAIN/BUDGET 两个短名，子任务键位全丢（config._eco_by_name 的既知形态）。
    所以本模块直接从 eco.toml 解析 [llm_routes] 段，路径口径仍走
    config.toml_path 单源。坏段/坏条目 fail-open 回默认链，但**每条丢弃都带
    note 进回执**（死配置教训 A2A §8-3：静默丢弃 = 改配置没反应）。
  - **账本按子任务计成本**：route_cost 专账（DDL 在本模块——ledger._SCHEMA
    不动；watermark 同款「CREATE IF NOT EXISTS 随写路径补建、无 CHECK 世代
    问题」口径）。每次 run 一行：终态/链/预算/token/字符全落，rejected 也落
    （「拒绝留账」的留账半边）；conn=None 是不落账的预演快路径（root.py
    「version/l1/charter/route 等不碰库的快路径」注释预定的形态）。落账失败
    不阻断产出，但 recorded=False 如实回执（pii.mask-off 旗标兜底同款——
    审计缺口可见，绝不冒充已入账）。
  - **不扩 ledger ACTIONS 枚举**（models.py/skills.py 同款红线）：路由成本账
    落专表，不进 ledger_events——其 CHECK 由 ACTIONS 构造烘进 CREATE TABLE，
    世代冻结的新动作 INSERT 即拒；且逐档执行遥测的量级与治理账不成比例。
  - **注册表现读不缓存**：读取是管线级动作、非逐条热路径，eco.toml 改动即时
    生效；config._TOML_CACHE 的短名归一装不下段表，不复用。

接线注记（先原语后接线，models.py 同款节奏）：既有注入点（gates.integrate 的
scope_judge、gates.distill 的 llm、contradiction 语义裁决器挂点）改走本注册表
留后继批——本批交付注册表原语 + 契约测试，不动既有调用方。
"""
from __future__ import annotations

import tomllib
from pathlib import Path

STATES = ("llm", "rules", "rejected")  # 三态终态枚举（契约测试逐态钉死）
STEPS = ("llm", "rules")               # 链上合法档位——rejected 不是档，是链尽终态
DEFAULT_CHAIN = ("rules",)             # 核心零 LLM：未登记子任务的缺省链
CHAIN_SEP = "→"                        # 配置串的链分隔符（chain = "llm→rules"）
SECTION = "llm_routes"                 # eco.toml 段名（蓝图㉜ 机制行原文）
COST_TABLE = "route_cost"              # 子任务成本专账（本模块 DDL，见上）
TASK_MAX = 64                          # task 名落账列宽闸（超长截断，防账面串膨胀）


# ── 注册表装载（llm_routes 段自解析，不改 config.py）──────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（models._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def _parse_chain(raw, task: str, notes: list) -> tuple | None:
    """链规格归一："llm→rules" / ["llm","rules"] → 元组；非法 → None+note。

    闸位：档位 ∈ STEPS（未知档宁拒不猜）、不许重复、llm 档只许在 rules 档
    之前（降级语义 LLM→规则→拒绝——"rules→llm" 不是降级链，是升档，拒收）。
    """
    def bad(why: str) -> None:
        notes.append("%s.%s:%s——条目丢弃回默认链" % (SECTION, task, why))

    if isinstance(raw, str):
        steps = [s.strip() for s in raw.split(CHAIN_SEP)]
    elif isinstance(raw, (list, tuple)):
        steps = [str(s).strip() for s in raw]
    else:
        bad("chain 缺失或形态非法（得 %r 分隔串或列表）" % CHAIN_SEP)
        return None
    if not steps or any(not s for s in steps):
        bad("chain 为空或含空档位")
        return None
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        bad("未知档位 %s（合法档位：%s）" % (",".join(unknown), "/".join(STEPS)))
        return None
    if len(set(steps)) != len(steps):
        bad("chain 有重复档位")
        return None
    chain = tuple(steps)
    if "llm" in chain and "rules" in chain and chain.index("llm") > chain.index("rules"):
        bad("llm 档只许在 rules 档之前（降级链 LLM→规则）")
        return None
    return chain


def _parse_task(task: str, spec, notes: list) -> dict | None:
    """单子任务条目归一 → {"chain": tuple, "budget": int}；非法 → None+note。

    宁拒不猜（models.validate_manifest 同口味）：未知键整条拒；含 llm 档的链
    必须配正整数 budget（bool 是 int 子类，显式剔除）；budget 对纯 rules 链
    无意义，配了即拒——预算是 LLM 档护栏，不是装饰位。
    """
    def bad(why: str) -> None:
        notes.append("%s.%s:%s——条目丢弃回默认链" % (SECTION, task, why))

    if not isinstance(spec, dict):
        bad("条目不是表（得 dict）")
        return None
    unknown = sorted(set(spec) - {"chain", "budget"})
    if unknown:
        bad("未知键 %s（宁拒不猜）" % ",".join(unknown))
        return None
    chain = _parse_chain(spec.get("chain"), task, notes)
    if chain is None:
        return None
    budget = 0
    if "llm" in chain:
        raw = spec.get("budget")
        if not isinstance(raw, int) or isinstance(raw, bool) or raw <= 0:
            bad("含 llm 档的链必须配正整数 budget（token 上限）")
            return None
        budget = raw
    elif "budget" in spec:
        bad("budget 只对含 llm 档的链有意义（纯规则链零 token）")
        return None
    return {"chain": chain, "budget": budget}


def load_registry(root) -> dict:
    """解析 `<root>/configs/eco.toml` 的 [llm_routes] 段 → 注册表回执。

    返回 {"routes": {task: {"chain": tuple, "budget": int}}, "notes": [...]}。
    notes 是**非致命**丢弃记录（坏条目回默认链，不炸整段）——调用方（GUI/
    体检）必须把它带出，坏配置不许静默失踪。文件缺席/无该段 = 全默认（缺席
    是常态，零 note）；文件损坏 fail-open 全默认 + 一条 note（config 同口径，
    但必须留痕）。
    """
    from . import config   # 惰性（pii._flag 同款）：eco.toml 路径口径单源不挪
    notes: list[str] = []
    p = config.toml_path(_root_path(root))
    try:
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"routes": {}, "notes": notes}
    except (OSError, ValueError) as exc:   # tomllib.TOMLDecodeError ⊂ ValueError
        return {"routes": {}, "notes": [
            "%s:eco.toml 读取/解析失败，全默认链（%s）" % (SECTION, str(exc)[:120])]}
    section = data.get(SECTION)
    if section is None:
        return {"routes": {}, "notes": notes}
    if not isinstance(section, dict):
        return {"routes": {}, "notes": [
            "%s:段不是表，整体忽略（fail-open 回默认链）" % SECTION]}
    routes: dict[str, dict] = {}
    for task, spec in section.items():
        task = str(task).strip()
        if not task:
            notes.append("%s:空子任务名——条目丢弃" % SECTION)
            continue
        parsed = _parse_task(task, spec, notes)
        if parsed is not None:
            routes[task] = parsed
    return {"routes": routes, "notes": notes}


def resolve(registry: dict | None, task: str) -> dict:
    """task → 路由档 {"chain", "budget", "configured"}。

    未登记子任务 → 默认链（核心零 LLM）；registry 传 load_registry() 回执或
    None（全默认）。本函数**绝不抛**——路由查询失败回落默认链，管线不因
    注册表面停摆。
    """
    try:
        entry = ((registry or {}).get("routes") or {}).get(str(task))
        if entry is None:
            return {"chain": DEFAULT_CHAIN, "budget": 0, "configured": False}
        return {"chain": tuple(entry["chain"]), "budget": int(entry["budget"]),
                "configured": True}
    except Exception:   # noqa: BLE001 - 注册表形态被外部改坏 → 默认链兜底
        return {"chain": DEFAULT_CHAIN, "budget": 0, "configured": False}


# ── 执行（三态降级链）────────────────────────────────────────────────

def _consume(out) -> tuple[str, int, str]:
    """执行器回执归一 → (verdict, text, tokens)。verdict ∈ ok/empty/bad-shape。

    执行器契约：返回 {"text": str, "tokens": int}（tokens 缺省按 0 计；负数/
    非整数=形态非法）。text 空白 = 无产出（empty），不算成功——降级链语义
    是「产出内容」不是「调用成功」；但执行器自报的 token 照收（空产出也是
    花费，账本按子任务计成本不隐没）。形态非法时 token 数不可信，按 0 计。
    """
    if not isinstance(out, dict):
        return "bad-shape", "", 0
    text = out.get("text")
    tokens = out.get("tokens", 0)
    if not isinstance(text, str) or not isinstance(tokens, int) \
            or isinstance(tokens, bool) or tokens < 0:
        return "bad-shape", "", 0
    if not text.strip():
        return "empty", "", tokens
    return "ok", text, tokens


def run(registry: dict | None, task: str, payload, *, llm=None, rules=None,
        conn=None) -> dict:
    """沿子任务的降级链执行一次，终态三选一并按子任务计成本落账。

    执行器契约（注入模式泛化）：`fn(task, payload, budget=预算) ->
    {"text": str, "tokens": int}`——llm 档的 tokens 计费、rules 档恒 0；
    抛错 / 空产出 / 形态非法 / 超预算 → 降到链下一档。链走完仍无产出 →
    终态 rejected（**拒绝留账**：route_cost 落一行 state='rejected'）。

    conn=None 是预演快路径（不落账，recorded=False）；给 conn 时落 route_cost
    专账、**不自带 commit**（账行随调用方事务提交——gates 落账同口径）。
    落账失败不阻断产出：recorded=False + record_error 带原因（缺口可见，
    绝不冒充已入账；sqlite 错误兜底，程序 bug 照常上抛不吞）。
    """
    task = str(task)
    route = resolve(registry, task)
    steps: list[dict] = []
    spent = 0                     # 本次 run 实际花费（含被降级档的已花 token）
    state, text = "rejected", ""
    for step in route["chain"]:
        fn = llm if step == "llm" else rules
        if fn is None:
            steps.append({"step": step, "verdict": "unavailable", "tokens": 0,
                          "detail": "执行器未注入"})
            continue
        try:
            out = fn(task, payload, budget=route["budget"])
        except Exception as exc:   # noqa: BLE001 - 执行器爆炸=该档降级，非管线崩溃
            steps.append({"step": step, "verdict": "error", "tokens": 0,
                          "detail": str(exc)[:200]})
            continue
        verdict, body, tokens = _consume(out)
        spent += tokens           # 花费照账：降级/超限档已花的 token 不隐没
        if verdict != "ok":
            steps.append({"step": step, "verdict": verdict, "tokens": tokens,
                          "detail": ""})
            continue
        # 预算护栏（管线层兜底复核）：执行器自律失效也拦得住。budget=0 对
        # llm 档 = 无预算（load_registry 已拒收这种配置；手工构造的 registry
        # 想绕也绕不过——fail-closed，有花销即超限），不是无限额度。
        if step == "llm" and tokens > route["budget"]:
            steps.append({"step": step, "verdict": "over-budget", "tokens": tokens,
                          "detail": "tokens %d 超预算 %d" % (tokens, route["budget"])})
            continue
        state, text = step, body
        steps.append({"step": step, "verdict": "ok", "tokens": tokens, "detail": ""})
        break
    result = {"task": task[:TASK_MAX], "state": state, "ok": state != "rejected",
              "text": text, "tokens": spent, "chain": list(route["chain"]),
              "budget": route["budget"], "steps": steps, "recorded": False}
    if conn is not None:
        import sqlite3
        try:
            _record(conn, result)
        except sqlite3.Error as exc:
            result["recorded"] = False
            result["record_error"] = str(exc)[:200]
    return result


# ── 成本账（route_cost 专账，按子任务计成本）─────────────────────────

# DDL 在本模块而非 ledger._SCHEMA：只动 routes.py 的工作项约束 + 「无 CHECK
# 世代问题」口径（watermark 同款）——老库随写路径 CREATE IF NOT EXISTS 补建。
_ROUTE_COST_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS route_cost(
        ts TEXT NOT NULL, task TEXT NOT NULL, state TEXT NOT NULL,
        chain TEXT NOT NULL DEFAULT '', budget INTEGER NOT NULL DEFAULT 0,
        tokens INTEGER NOT NULL DEFAULT 0, chars INTEGER NOT NULL DEFAULT 0,
        note TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_route_cost_task ON route_cost(task)",
)


def _ensure_table(conn) -> None:
    for stmt in _ROUTE_COST_SCHEMA:
        conn.execute(stmt)


def _note_of(result: dict) -> str:
    """逐档裁决人读串："llm:error,rules:ok"——留账要能对出「为什么降级」。"""
    return ",".join("%s:%s" % (s["step"], s["verdict"]) for s in result["steps"])


def _record(conn, result: dict) -> None:
    """落一行成本账（写路径唯一入口 ledger.log；表名过其蛇形白名单闸）。"""
    from . import ledger, paths
    _ensure_table(conn)
    ledger.log(conn, COST_TABLE, {
        "ts": paths.now(), "task": result["task"],
        "state": result["state"], "chain": CHAIN_SEP.join(result["chain"]),
        "budget": int(result["budget"]), "tokens": int(result["tokens"]),
        "chars": len(result["text"] or ""), "note": _note_of(result)[:500],
    })
    result["recorded"] = True


def cost_by_task(conn) -> list[dict]:
    """按子任务聚合成本账（验收口径「账本按子任务计成本」的对账读侧）。

    每任务一行：runs/累计 tokens/累计 chars/rejects（拒绝留账行数）。只读、
    绝不抛：conn 不可用/表不在场（从未落过账）→ []。
    """
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT task, count(*), sum(tokens), sum(chars), "
            "sum(state='rejected') FROM %s GROUP BY task ORDER BY task"
            % COST_TABLE).fetchall()
    except Exception:   # noqa: BLE001 - sqlite3.Error 及任何库级异常
        return []
    return [{"task": r[0], "runs": int(r[1] or 0), "tokens": int(r[2] or 0),
             "chars": int(r[3] or 0), "rejects": int(r[4] or 0)} for r in rows]
