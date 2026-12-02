"""routes —— 库内管线任务级路由注册表（蓝图 §4㉜ · M8-G1-3）。

蓝图㉜目标（等级 B）：「任务级路由注册表：每子任务独立 route+预算+降级链
（LLM→规则→拒绝留账）；核心零 LLM（V5）」；机制行：「llm_routes 配置段；
注入模式泛化」。验收口径（上限表·㉜）：「路由契约测试（三态断言）；账本按
子任务计成本」——本模块与 tests/test_routes.py 是该判据的判定面。

**三态契约**（验收口径·三态断言）：一次 run 的终态 ∈ STATES——
  "llm"      LLM 档产出（链停在此档，后面的档不再动）；
  "rules"    降级到规则档产出（触发面：llm 档缺席/抛错/空产出/形态非法/
             超预算/挂起超时——任一即降，降级不是错误，是链的正常工作）；
  "rejected" 链走完仍无产出 → 拒绝，且**留账**：route_cost 落一行
             state='rejected'（拒绝不许是静默的——审计要能查到「哪些
             子任务今天没产出、为什么」）。
降级链是**子任务自己的配置**，不是全局开关：同一管线里判圈可以走 LLM、
画像措辞只走规则，互不牵动（「每子任务独立 route+预算」的本义）。

**核心零 LLM（V5=零 API key、零 pip 依赖默认路径，蓝图 :215）**：缺省链
DEFAULT_CHAIN=("rules",)，注册表里没有任何 llm 档；llm/rules 执行器全部
由调用方注入——gates.distill(llm=…) / gates.integrate(scope_judge=…) 的
注入模式泛化成统一执行器契约 fn(task, payload, budget) → {"text",
"tokens"}。不注入 llm 时链自动从该档降下去：不联网的机器上核心管线行为
不变，V5 默认路径零 key 也不残缺。

**预算护栏**：budget 是 llm 档的 token 上限，随调用传给执行器（执行器
自律）+ run 兜底复核（产出 tokens 严格大于预算即判 over-budget 降级，
**已花 token 照账**）——执行器违规拦在管线层，不靠对方自觉。含 llm 档的
链必须配正整数 budget（load_registry 拒收：无界花钱的配置不进注册表）。

**[llm_routes] 段自解析**（不改 config.py）：config 的扁平「短名大写」
归一装不下「段内每子任务一档」的表——[llm_routes.trait] 归一后只剩
CHAIN/BUDGET 两个短名，子任务键位全丢（config._eco_by_name 的既知形态，
patch.py/review.py 引本模块为「[段]自解析不改 config」先例）。所以本模块
直接用 tomllib 解析 eco.toml，路径口径仍走 config.toml_path 单源。坏段/
坏条目 fail-open 回默认链，但**每条丢弃都带 note 进回执**（死配置教训：
静默丢弃 = 改配置没反应）。

**成本账（验收口径·成本落账）**：route_cost 专账按子任务计成本，每次 run
一行：终态/链/预算/token/字符全落，rejected 也落（「拒绝留账」的留账
半边）。DDL 在本模块而非 ledger._SCHEMA——不扩 ledger ACTIONS 枚举
（models.py/skills.py 同款红线：其 CHECK 烘在 CREATE TABLE 里，世代冻结
的新动作 INSERT 即拒），且逐档执行遥测的量级与治理账不成比例；表随写路径
CREATE IF NOT EXISTS 惰性补建（watermark 同款「无 CHECK 世代问题」口径，
metrics 的 collect 只读面按 COST_TABLE 名单缺席=家族缺席）。conn=None 是
不落账的预演快路径（root.py「version/l1/charter/route 等不碰库的快路径」
注释预定的形态）。落账失败不阻断产出，但 recorded=False 如实回执
（pii.mask-off 旗标兜底同款——审计缺口可见，绝不冒充已入账）。

**成本账保留窗口（prune）——S_eff=91 评审硬义务②·原语半边本批兑现**：
route_cost 每次 run 一行、不归档就无界增长（inject_event 无界爬升的前科，
ledger.prune_inject_event docstring 在案）。归档原语 `prune_cost` 已随本批
落地，prune_inject_event **同款口径**：substr(ts,1,19) 剥毫秒尾 + keep_days，
水位在 **Python 侧本地时间**算好再下发（sqlite julianday('now') 是 UTC，
与本地时间戳错一个时区）；sqlite3.Error 向上抛不吞（prune_hit 同款理由：
吞掉会让调度方把失败记成"今天已归档"）；自带 commit（归档是独立维护动作，
家族前例同款——与 _record 的「不自带 commit 随调用方事务」是两回事）。
仍属 maintain 接线批授权面（不在本批 files[]，**预埋重开条件对剩余半边
继续有效**）：①config 门控键——config.load 只回 _DEFAULTS/_ALIASES 已登记
键名，eco.toml 裸键经 config.get 读不到（config.py load 只并已知名，
本批实读核对），须 config.py 登记（建议名 ROUTE_KEEP_DAYS，config.py 不在
本项 files[]）；②调度挂接——gates._auto_prune/`eco prune` 名单不含本表，
挂接时**计数走 ledger.event 备注、不进 auto_prune 载荷**（sa 契约
golden[6] 把 gate all stdout 逐字节钉死，inject_event 计数出账先例同款）。
接线前自动归档不跑——失速出口从「手工 DELETE」升级为调用方显式
prune_cost。

**执行器挂起=管线挂起 → 已收口（S_eff=91 评审硬义务①·本批兑现）**：登记
义务原文「执行器 deadline 形参（fn(task,payload,budget=…,deadline=…)
或管线侧超时中断）」——本批兑现**管线侧超时中断**分支：run(timeout=…)
每档以 timeout 秒为最长等待，到点未返回即弃档（verdict='timeout'）降到
下一档——**弃档不吞掉后面档的机会**（若按链级绝对 deadline 结转剩余，
挂起档会把预算吃光、规则档恒不可达，「弃档降级」在挂起这一最重要的
llm 失效形态下就成了空话——本批实测打回后改定）；整链上限 =
len(chain)×timeout，调用方以此保 gate proclock（propose/apply/measure
同锁互斥不被占死）。None（缺省）=不限时，直调零变化（不起线程、不背
时钟）；<=0 = 档不起跑（fail-closed）。执行器契约保持 fn(task, payload,
budget=…) 原形不扩——协作式 deadline 形参（fn(…, deadline=…)）留接线批
按需选装（网络执行器想早退自查的增强位，非本护栏判定面）。边界如实
（retrieve 通道挂起护栏同款）：Python 不能杀线程——被弃线程残留到进程
退出（daemon 不拦解释器退出，serve 常驻下每次超时泄漏一个线程）；弃档
档的真实花费可能高于账面（回执不可得，token 按 0 记）。护栏保的是「链
不被钉死、proclock 不被占死」，不是执行器资源回收。接线批 obligations
清单收口：routes.py 面两件（本段超时中断 + 上段 prune 原语）本批已兑现；
剩余=evolve._write_state 双写原子再评估 + prune 的 config 门控键/调度
挂接——不在本批 files[]，随各自授权批，**S_eff=91 预埋重开条件对剩余件
继续有效**。

**注册表现读不缓存**：读取是管线级动作、非逐条热路径，eco.toml 改动即时
生效；config._TOML_CACHE 的短名归一装不下段表，不复用。

接线注记（先原语后接线，models.py 同款节奏）：既有注入点（gates.integrate
的 scope_judge、gates.distill 的 llm、contradiction 语义裁决器挂点）改走
本注册表留后继批——本批交付注册表原语 + 契约测试，不动既有调用方。
"""
from __future__ import annotations

import tomllib
from pathlib import Path

STATES = ("llm", "rules", "rejected")  # 三态终态枚举（验收口径·三态断言面）
STEPS = ("llm", "rules")               # 链上合法档位——rejected 不是档，是链尽终态
DEFAULT_CHAIN = ("rules",)             # 核心零 LLM（V5）：未登记子任务的缺省链
CHAIN_SEP = "→"                        # 配置串的链分隔符（chain = "llm→rules"）
SECTION = "llm_routes"                 # eco.toml 段名（蓝图㉜ 机制行原文）
COST_TABLE = "route_cost"              # 子任务成本专账（metrics.SOURCES 名单源）
TASK_MAX = 64                          # task 落账列宽闸（超长截断，防账面串膨胀）
NOTE_MAX = 500                         # 账行 note 列宽闸（逐档裁决串可冗长）


# ── 注册表装载（[llm_routes] 段自解析，不改 config.py）────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（models._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def _note(notes: list, task: str, why: str) -> None:
    """一条非致命丢弃记录（调用方必须带出，坏配置不许静默失踪）。"""
    notes.append("%s.%s:%s——条目丢弃回默认链" % (SECTION, task, why))


def _parse_chain(raw, task: str, notes: list) -> tuple | None:
    """链规格归一："llm→rules" / ["llm","rules"] → 元组；非法 → None+note。

    闸位：档位 ∈ STEPS（未知档宁拒不猜）、不许重复、llm 档只许在 rules 档
    之前（降级语义 LLM→规则——"rules→llm" 不是降级链，是升档，拒收）。
    """
    if isinstance(raw, str):
        steps = [s.strip() for s in raw.split(CHAIN_SEP)]
    elif isinstance(raw, (list, tuple)):
        steps = [str(s).strip() for s in raw]
    else:
        _note(notes, task, "chain 缺失或形态非法（得 %r 分隔串或列表）" % CHAIN_SEP)
        return None
    if not steps or any(not s for s in steps):
        _note(notes, task, "chain 为空或含空档位")
        return None
    unknown = [s for s in steps if s not in STEPS]
    if unknown:
        _note(notes, task, "未知档位 %s（合法档位：%s）"
              % (",".join(unknown), "/".join(STEPS)))
        return None
    if len(set(steps)) != len(steps):
        _note(notes, task, "chain 有重复档位")
        return None
    chain = tuple(steps)
    if "llm" in chain and "rules" in chain \
            and chain.index("llm") > chain.index("rules"):
        _note(notes, task, "llm 档只许在 rules 档之前（降级链 LLM→规则）")
        return None
    return chain


def _parse_task(task: str, spec, notes: list) -> dict | None:
    """单子任务条目归一 → {"chain": tuple, "budget": int}；非法 → None+note。

    宁拒不猜（models.validate_manifest 同口味）：未知键整条拒；含 llm 档的
    链必须配正整数 budget（bool 是 int 子类，显式剔除）；budget 对纯 rules
    链无意义，配了即拒——预算是 LLM 档护栏，不是装饰位。
    """
    if not isinstance(spec, dict):
        _note(notes, task, "条目不是表（得 dict）")
        return None
    unknown = sorted(set(spec) - {"chain", "budget"})
    if unknown:
        _note(notes, task, "未知键 %s（宁拒不猜）" % ",".join(unknown))
        return None
    chain = _parse_chain(spec.get("chain"), task, notes)
    if chain is None:
        return None
    budget = 0
    if "llm" in chain:
        raw = spec.get("budget")
        if not isinstance(raw, int) or isinstance(raw, bool) or raw <= 0:
            _note(notes, task, "含 llm 档的链必须配正整数 budget（token 上限）")
            return None
        budget = raw
    elif "budget" in spec:
        _note(notes, task, "budget 只对含 llm 档的链有意义（纯规则链零 token）")
        return None
    return {"chain": chain, "budget": budget}


def load_registry(root) -> dict:
    """解析 `<root>/configs/eco.toml` 的 [llm_routes] 段 → 注册表回执。

    返回 {"routes": {task: {"chain": tuple, "budget": int}}, "notes": [...]}。
    notes 是**非致命**丢弃记录（坏条目逐条回默认链，不炸整段）——调用方
    （GUI/体检）必须把它带出。文件缺席/无该段 = 全默认（缺席是常态，零
    note）；文件损坏 fail-open 全默认 + 一条 note（config 同口径，但必须
    留痕）。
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
            if task in routes:
                # 同名覆盖不许静默（本模块纪律：每条丢弃都带 note——坏配置
                # 不许静默失踪；探针 P1 实证评审必改 2026-12-02）：TOML 键
                # 面不同（如 "trait" 与 " trait " 引号空白变体）strip 后同
                # 键才走到这，后者整条生效、前值在 note 留档。同文件真重
                # 复键 tomllib 直接拒载，到不了这里。
                prev = routes[task]
                notes.append(
                    "%s:%s——前值被 strip 后同名条目取代（整条生效，非合并）："
                    "chain=%s budget=%d → chain=%s budget=%d"
                    % (SECTION, task, CHAIN_SEP.join(prev["chain"]),
                       prev["budget"], CHAIN_SEP.join(parsed["chain"]),
                       parsed["budget"]))
            routes[task] = parsed
    return {"routes": routes, "notes": notes}


def resolve(registry: dict | None, task: str) -> dict:
    """task → 路由档 {"chain", "budget", "configured"}。

    未登记子任务 → 默认链（核心零 LLM）；registry 传 load_registry() 回执
    或 None（全默认）。本函数**绝不抛**——路由查询失败回落默认链，管线不因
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

def _consume(out) -> tuple[str, str, int]:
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


def _invoke(fn, task: str, payload, budget: int, timeout) -> tuple:
    """单档调用 → (out, timeout_detail)。timeout_detail 非空 = 该档因挂起
    护栏未产出（out 恒 None）。timeout<=0 = 档不起跑（fail-closed，确定性
    判定，不赌线程起跑竞速）。

    timeout=None 直调（缺省路径零变化：不起线程、不背时钟）；timeout 在场
    才走工作线程 + join(timeout)——retrieve 通道挂起护栏同款形态（结果盒 +
    daemon 线程 + is_alive 判弃档）。执行器异常装盒带回主线程**原样重抛**：
    与直调路同语义（BaseException 穿透不吞），run 的 except 统一收口，不因
    线程化改判。
    """
    if timeout is None:
        return fn(task, payload, budget=budget), ""
    import threading   # 惰性（retrieve.py:354 同款）：只有配了 timeout 的调用
                       # 才起线程背时钟，core 缺省路径不背
    if timeout <= 0:
        return None, "档未起跑（timeout<=0，fail-closed）"
    box: dict = {}

    def _run() -> None:
        try:
            box["out"] = fn(task, payload, budget=budget)
        except BaseException as exc:   # noqa: BLE001 - 异常带过线程边界重抛
            box["exc"] = exc

    th = threading.Thread(target=_run, name="eco-route-step-" + task[:32],
                          daemon=True)
    th.start()
    th.join(timeout)
    if th.is_alive():
        return None, ("超过 %.1fs 未返回，弃档——回执不可得，"
                      "该档 token 不可对账" % timeout)
    if "exc" in box:
        raise box["exc"]
    return box.get("out"), ""


def run(registry: dict | None, task: str, payload, *, llm=None, rules=None,
        conn=None, timeout=None) -> dict:
    """沿子任务的降级链执行一次，终态三选一并按子任务计成本落账。

    执行器契约（注入模式泛化）：`fn(task, payload, budget=预算) ->
    {"text": str, "tokens": int}`——llm 档的 tokens 计费、rules 档恒 0；
    抛错 / 空产出 / 形态非法 / 超预算 / 挂起超时 → 降到链下一档。链走完仍无
    产出 → 终态 rejected（**拒绝留账**：route_cost 落一行 state='rejected'）。

    timeout（挂起护栏，S_eff=91 评审硬义务①·「管线侧超时中断」分支）：每档
    执行的最长等待秒数——到点未返回即弃档降级（verdict='timeout'），降级链
    照常走完（弃档不吞掉后面档的机会）；整链上限 = len(chain)×timeout，调用
    方以此保 gate proclock。None=不限时（缺省，直调零变化）；<=0=档不起跑
    （fail-closed）。边界见模块 docstring「执行器挂起」段（弃档线程残留、
    弃档 token 不可对账）。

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
            out, timed_out = _invoke(fn, task, payload, route["budget"], timeout)
        except Exception as exc:   # noqa: BLE001 - 执行器爆炸=该档降级，非管线崩溃
            steps.append({"step": step, "verdict": "error", "tokens": 0,
                          "detail": str(exc)[:200]})
            continue
        if timed_out:            # 挂起超时（timeout 护栏）：弃档降级不等于死等
            steps.append({"step": step, "verdict": "timeout", "tokens": 0,
                          "detail": timed_out})
            continue
        verdict, body, tokens = _consume(out)
        spent += tokens           # 花费照账：降级/超限档已花的 token 不隐没
        if verdict != "ok":
            steps.append({"step": step, "verdict": verdict, "tokens": tokens,
                          "detail": ""})
            continue
        # 预算护栏（管线层兜底复核）：执行器自律失效也拦得住。budget=0 对
        # llm 档 = 无预算额度（load_registry 已拒收这种配置；手工构造的
        # registry 想绕也绕不过——fail-closed，有花销即超限），不是无限额度。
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

# DDL 在本模块而非 ledger._SCHEMA：不扩 ledger ACTIONS 枚举（其 CHECK 由
# ACTIONS 构造烘进 CREATE TABLE，世代冻结的新动作 INSERT 即拒）+「无 CHECK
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
    """route_cost 惰性补建（写路径前置；测试与 metrics 种子面同用）。"""
    for stmt in _ROUTE_COST_SCHEMA:
        conn.execute(stmt)


def _note_of(result: dict) -> str:
    """逐档裁决人读串："llm:error(boom),rules:ok"——留账要能对出「为什么
    降级」。非 ok 档带 detail 摘要（评审必改 2026-12-02：执行器异常文本
    str(exc)[:200] 此前不进 route_cost，审计只见 'llm:error' 对不出为什么
    炸，与本 docstring 自述差半档）；ok 档与空 detail 照旧不带。总闸=
    NOTE_MAX（_record 截断）——两步链最坏 2×(200+档名) < 500，实际不触。"""
    parts = []
    for s in result["steps"]:
        seg = "%s:%s" % (s["step"], s["verdict"])
        if s["verdict"] != "ok" and s.get("detail"):
            seg += "(%s)" % s["detail"]
        parts.append(seg)
    return ",".join(parts)


def _record(conn, result: dict) -> None:
    """落一行成本账（写路径唯一入口 ledger.log；表名过其蛇形白名单闸）。"""
    from . import ledger, paths
    _ensure_table(conn)
    ledger.log(conn, COST_TABLE, {
        "ts": paths.now(), "task": result["task"],
        "state": result["state"], "chain": CHAIN_SEP.join(result["chain"]),
        "budget": int(result["budget"]), "tokens": int(result["tokens"]),
        "chars": len(result["text"] or ""), "note": _note_of(result)[:NOTE_MAX],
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


def prune_cost(conn, keep_days: int = 180) -> int:
    """route_cost 成本账归档（S_eff=91 评审硬义务②·prune 原语半边）。

    ledger.prune_inject_event **同款口径**（prune_hit 家族）：ts 是本地 ISO
    秒级串（paths.now 口径），字典序即时间序；水位在 **Python 侧本地时间**
    算好再下发（sqlite 的 julianday('now') 是 UTC，与本地时间戳错一个时区，
    归档窗口随时区漂移）；`substr(ts,1,19)` 剥掉可能的毫秒尾再比。删的是
    **严格小于**水位的行（压线行留）。sqlite3.Error **向上抛、不吞**（
    prune_hit 同款理由：吞掉会让调度方把失败记成"今天已归档"——水位照写、
    24h 不重试，失败与 0 行不可区分）。自带 commit（归档是独立维护动作，
    家族前例同款）。conn=None 或 keep_days<=0 → 0 不动账；表不在场（新根
    从未落账）先惰性补建再删 = 0 行 no-op，不是 no-such-table 异常——调度方
    fail-open 会把这种异常误记成失败态。keep_days 缺省 180 与 hit 家族一致；
    config 门控键（建议名 ROUTE_KEEP_DAYS）与 gates._auto_prune/`eco prune`
    调度挂接属 maintain 接线批（见模块 docstring「成本账保留窗口」段）。
    """
    if conn is None or keep_days <= 0:
        return 0
    from datetime import datetime, timedelta
    _ensure_table(conn)
    watermark = (datetime.now() - timedelta(days=keep_days)).isoformat(timespec="seconds")
    cur = conn.execute(
        "DELETE FROM %s WHERE substr(ts,1,19) < ?" % COST_TABLE, (watermark,))
    conn.commit()
    return int(cur.rowcount or 0)
