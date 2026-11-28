"""skill_health —— 技能效用滑动窗口与健康账（M9-G1-1 机制层）。

技能蒸馏（skills，M7-G1-1）回答「技能从哪来」，本模块回答「技能过得好不好」：
消费技能侧账本增量（hit/采纳/重放/失效事件），按技能聚合滑动窗口效用分；
连续 2 窗低于自身基线的技能标 stale 落 ``skill_health`` 健康账——效用衰减
的技能给人审消费面（后继批）一份**可复算的证据账**，本模块只记账不裁决。

口径（全部钉在本模块，tests/test_skill_health.py 逐项对账）：

  · **增量入口** `ingest`：kind ∈ KINDS 四类——hit（召回/注入使用，hit_stats
    面）、adopt（采纳：会话按技能工序执行）、replay（任务重放，tokens=本次
    重放消耗 token）、invalidate（失效：步骤错/校验败/人审判废信号）。
    eid=内容指纹主键（同增量重放零新行，instinct.record_signal 同款幂等），
    指纹吃**落账域**——skill_id 截 80/evidence 截 400 先于指纹，指纹域=
    存储域、eid 可从落账行逐字段复算（2026-11-28 评审必改⑤，域外差异同
    eid 幂等不再双计）；skill_id 非空且截 80（与消费侧 dream._emit
    subject_id[:80] 截断纪律对齐）；ts 必填且**可解析**（不可解析拒进
    rejected:bad-ts——静默入账且永不进窗
    的暗账不许开）；可解析 ts 落账前归一化为本地裸 ISO 串（带时区偏移折算
    本地、空格分隔归一 'T'）——归窗是字符串比较，混格式/aware 串直接落账
    会错位（2026-11-27 评审必改②）。乱序到达不影响聚合——窗口按 ts 归位，
    与到达顺序无关。
  · **效用分**（窗口 (since, until]，逐技能；三因子全部 [0,1]、同向化
    「越大越好」）：
      H/A/R/I = 四类事件计数；T = replay 事件 tokens 合计
      adopt_score   = A / (H + A)                       采纳率（无使用面=0）
      replay_score  = 1 / (1 + T / REPLAY_TOKEN_NORM)   重放 token 因子（越省越近 1）
      invalid_score = 1 − I / (H + I)                   失效率之补（无失效面=1）
      utility = w_adopt·adopt_score + w_replay·replay_score + w_invalidate·invalid_score
    权重缺省 0.5/0.3/0.2（WEIGHTS），recompute(weights=…) 可配——改权重=
    改口径，权重账随行进 evidence 可复算。零账窗的因子合取恰为 0.3+0.2=0.5
    （=GLOBAL_PRIOR，见下）——「没账」与「先验」同点不是巧合，是归一化的
    设计约束。eco.toml 配置面未开（config.py 不在本项 files[]，dream/
    curriculum 同款已知边界）。
  · **基线**：该技能**本窗之前**各窗效用的中位数（历史中位，statistics.median
    单源）；技能无历史（冷启动）→ 全局先验 = 此前全部技能窗口效用的中位数；
    连全局历史也没有（真冷启动：首批窗）→ GLOBAL_PRIOR 常量（0.5）。历史面
    = 本班窗口序列内的前置窗——跨班历史不经 skill_health 回读（投影不是
    真相源，skill_event 才是；要更长基线就把更长的窗口序列传进来）。
  · **stale 判定**：utility < baseline（严格小于——并列不算退步，宁缺勿滥）
    连续 STALE_WINDOWS=2 窗 → 该窗行标 stale；「连续」按有账窗相邻计——
    中间整窗零事件（无账、行缺席）即断链清零重数。行内 consecutive 列保留
    连续计数（第 1 窗 below 未标 stale 时也在账），断链面可查。

表（私有遥测/投影账——R4 纪律：治理账只有 ledger_events 一张，这是工作台；
instinct_signal 同款定位，**不扩 ledger ACTIONS 枚举**——skills.py 红线继承）：
  skill_event   增量遥测账（eid 主键幂等，append-only）
  skill_health  窗口健康投影（行值全内容派生：同增量同窗重算逐字段一致 →
                只写差异行 → 重算 diff 为空；computed_at 只在真变化时刷新
                ——时间戳不进幂等对账面）。hid 锚定**窗位**（skill+窗位序号
                +窗参 window_days/n_windows），与日锚无关：派生窗（until=
                入参）跨日同窗位 REPLACE，投影收敛为最新锚点的一套窗序列
                （2026-11-27 评审必改④——原 hid=(skill,since,until) 随日锚
                平移每天生成整套新行且永不清汰，health() 读面会同时返回同
                事件互相矛盾的多套窗序列）；显式 windows= 调用方仍按
                (skill,since,until) 内容键（序列身份调用方自管），触及技能
                的非当前序列残行由过期回收清出（见 recompute）。

已知边界（如实登记，接线随批）：
  · 生产采集点（检索命中→hit 事件、会话 trace→adopt/replay、review/校验→
    invalidate）不在本项 files[]——增量经 ingest 由采集方供给（评测沙盒/
    测试直接种账，instinct.associate 同款边界）；
  · **遥测信任边界**（2026-11-27 评审第二轮⑥登记）：skill_event 无
    provenance/actor 字段——**eco.db 写权限即可操纵健康账**（伪造 below
    轨迹可强插 skill-stale 提案、灌 adopt 可保活死技能）。假设=增量源
    与账本同信任域（采集点接线批若引入外部来源，须先补来源凭据面）；
    propose-only 下影响有界（提案不落地，生效权在人审）；
  · **bench 靶未入护栏**（2026-11-27 评审第二轮⑤登记、第三轮④升格硬前置）：
    recompute 是每班全量重算（全表扫 skill_event + 逐窗聚合），skill_event
    append-only 无剪枝——长账本上班成本随年龄爬升（评审实测 200k 行
    0.107s/次量级）；且 dream skill-health 班每个含门④行的 chunk 都全量
    重算一次。生产接线（cli/serve 启动班）的**硬前置（不得顺延）**：先在
    tools/bench.py 增 skill_health.recompute 靶并**与基线 JSON 同批**扩
    （护栏「新 target 未扩基线必红」纪律）——未兑现前生产调用方不得上线
    （首个有生产调用方的批无性能红线可判）；本批不动护栏锚，先留账。
    **硬前置已升格守卫钉**（2026-11-28 评审必改④）：tests/
    test_skill_health_registry.py TestWiringHardPrerequisites——src 源面
    （除 dream.py 本体）出现 register_skill_health 引用（=接线发生）而
    tools/bench.py 无 skill_health 靶必红，未接线时空转放行；
  · stale 的消费面（人审 sunset 提案 / skill md 状态位）属后继批——本模块
    零 FS 写面（skill md 不碰），生效权在消费方（propose-only 红线同
    dream/curriculum）；写面唯一落点是 eco.db 两张私有表；
  · recompute 是投影写面但不并 proclock「gate」：skill_health 是窗口键
    REPLACE 的幂等快照、非治理账非队列（dream_queue 是 claim-once 队列才
    需要写者互斥）；调用方若在 gate 班内调用（四门/dream 编排），锁由调用
    方持有，本函数可重入安全（只碰自己的两张表）；
  · skill_event 无自动剪枝（append-only 遥测）——归档策略挂接线批登记
    （ledger.prune_hit 同款问题，先如实留账）；
  · run_tests GROUPS 注册：机制钉子独立可跑（python tests/test_skill_health.py）；
    2026-11-27 评审必改⑤起已入组（run_tests.py GROUPS：skill-health/
    skill-health-registry/dream 三组）。
"""
from __future__ import annotations

import math
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median

from . import paths

# ── 常量（配置面未开——见模块 docstring 已知边界）────────────────────

KINDS = ("hit", "adopt", "replay", "invalidate")
# 三因子权重（缺省 0.5/0.3/0.2，键=因子名；改这里=改缺省口径）。
WEIGHTS = {"adopt": 0.5, "replay": 0.3, "invalidate": 0.2}
REPLAY_TOKEN_NORM = 1000.0        # 重放 token 归一单位：T=NORM → 因子 0.5
GLOBAL_PRIOR = 0.5                # 真冷启动基线（效用 ∈[0,1] 的中位点）
STALE_WINDOWS = 2                 # 连续低于基线达到此窗数 → stale
WINDOW_DAYS = 7.0                 # 缺省窗长（天）
N_WINDOWS = 4                     # 缺省窗口数（until 锚点向历史回铺）
# 窗口参数量程（全 fail-closed 的量程半边——isfinite/正值管非法，这里管
# 「合法但不可算」：2026-11-28 评审必改③，原量程无界三处逃逸）。
WINDOW_DAYS_MAX = 36600.0         # 窗长上界（≈百年）：1e9 过 isfinite/>0 后
                                  # timedelta 仍 OverflowError
N_WINDOWS_MAX = 366               # 窗口数上界（一年逐日窗量级）：1e7 先建千万
                                  # 级窗列表再逐窗全表扫；更长历史用显式
                                  # windows=（序列身份调用方自管）

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS skill_event(
        eid TEXT PRIMARY KEY, ts TEXT NOT NULL,
        skill_id TEXT NOT NULL, kind TEXT NOT NULL,
        tokens INTEGER NOT NULL DEFAULT 0, evidence TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_skill_event_id ON skill_event(skill_id)",
    "CREATE INDEX IF NOT EXISTS ix_skill_event_ts ON skill_event(ts)",
    """CREATE TABLE IF NOT EXISTS skill_health(
        hid TEXT PRIMARY KEY, skill_id TEXT NOT NULL,
        since TEXT NOT NULL, until TEXT NOT NULL,
        utility REAL NOT NULL, baseline REAL NOT NULL,
        below INTEGER NOT NULL, stale INTEGER NOT NULL,
        consecutive INTEGER NOT NULL,
        evidence TEXT NOT NULL DEFAULT '', computed_at TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ix_skill_health_id ON skill_health(skill_id)",
)

_HEALTH_COLS = ("hid", "skill_id", "since", "until", "utility", "baseline",
                "below", "stale", "consecutive", "evidence", "computed_at")


# ── 根与目录（skills/instinct 同款契约）───────────────────────────────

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


# ── 表与增量入口 ─────────────────────────────────────────────────────

def ensure(conn) -> bool:
    """两表建表（幂等）。失败返回 False：调用方如实报 unavailable，绝不带病
    写（instinct.ensure 同款契约）。事务边界：表已在场零写入；真要补建时
    只在调用方不在事务内才 commit。"""
    if conn is None:
        return False
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='skill_event'").fetchone() and \
           conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='skill_health'").fetchone():
            return True
        own = not conn.in_transaction
        for stmt in _SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


_SQLITE_INT_MAX = 2 ** 63 - 1     # sqlite INTEGER 上界（越界 INSERT 抛 OverflowError）


def _int_or0(v) -> int:
    """标量 → 非负 int（容错）：遥测面手编/伪造坏值按 0 处理，不炸聚合班
    （skills._fm_int 同款纪律）。负值钳 0——token/计数没有负语义；上限钳
    sqlite INTEGER 上界（tokens=2**63 曾使 INSERT 抛 OverflowError 炸掉整批
    ingest、连同批合法事件一起丢——2026-11-27 评审必改③，违背本模块
    「违规行逐条拒进 rejected 回执」契约）。"""
    try:
        return min(max(0, int(v)), _SQLITE_INT_MAX)
    except (TypeError, ValueError, OverflowError):   # int(inf) 是 OverflowError
        return 0


def _iso_bare(dt: datetime) -> str:
    """datetime → 归一裸串（落账单源形的格式半边）：微秒非零保 microseconds
    （截秒会丢窗界点序），否则 seconds——两形字符串序与时刻序一致。"""
    return dt.isoformat(timespec="seconds" if dt.microsecond == 0
                        else "microseconds")


def _norm_ts(ts: str):
    """ISO 串 → 归一化本地裸时间串（落账单源口径，归窗/排序全吃这一形）：
    解析失败 None（调用方拒进）；带时区偏移折算本地时区后摘 tz——归窗是
    字符串比较，aware 串（带 +08:00 尾）与裸串混排会错位；空格分隔归一
    'T'（'2026-11-27 09:00:00' 与 '2026-11-27T09:00:00' 逐字符序不同——
    ' '(0x20) < 'T'(0x54)，同日窗界点会误判）。落账形见 _iso_bare（微秒
    纪律与窗界共用单源，2026-11-28 评审必改③）。"""
    dt = _parse_ts(ts)
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return _iso_bare(dt)


def ingest(conn, events: list[dict]) -> dict:
    """增量入口（幂等）：eid=内容指纹主键，同增量重放零新行。

    ts 必填**且可解析**（_norm_ts 归一化落账；不可解析拒进 rejected:bad-ts
    ——与窗口面 fail-closed 校验对称，原「仅查 ts 非空」让 'next tuesday'
    这类串静默入账且永不进窗，2026-11-27 评审必改②收口）、kind ∈ KINDS、
    skill_id 非空且截 80（与消费侧 dream._emit subject_id[:80] 截断纪律
    对齐）——违规行逐条拒进 rejected 回执，不带病入账（口径面不猜）。
    eid 指纹吃**落账域**（2026-11-28 评审必改⑤）：归一化后 ts + skill_id
    截 80 + evidence 截 400 先于指纹——指纹域=存储域，eid 可从落账行逐字段
    复算（「可复算证据账」自证），域外差异（第 401 字符起）同 eid 幂等，
    原全量指纹+落账截断的双域形态不再域外双计。tokens 只对 replay 有语义
    （其它 kind 落账不进聚合，见 utility 注）。写入不 commit（事务边界归
    调用方，instinct.record_signal 同契约）；表建不上 fail-open ok:False
    ——遥测坏了不许挡采集路径。
    """
    rep = {"ok": True, "emitted": 0, "rejected": []}
    if conn is None:
        return {**rep, "ok": False, "reason": "no-ledger"}
    if not ensure(conn):
        return {**rep, "ok": False, "reason": "unavailable"}
    for e in events or []:
        kind = str(e.get("kind") or "").strip()
        sid = str(e.get("skill_id") or "").strip()[:80]
        raw_ts = str(e.get("ts") or "").strip()
        ts = _norm_ts(raw_ts)
        if kind not in KINDS or not sid or ts is None:
            reason = "bad-ts" if (kind in KINDS and sid and raw_ts) \
                else "bad-event"
            rep["rejected"].append({"reason": reason, "skill_id": sid,
                                    "kind": kind, "ts": raw_ts})
            continue
        tokens = _int_or0(e.get("tokens"))
        ev = str(e.get("evidence") or "")[:400]     # 落账域先截断再进指纹
        eid = paths.fingerprint("skill-event", sid, kind, ts, tokens, ev)
        try:
            cur = conn.execute(
                "INSERT OR IGNORE INTO skill_event"
                "(eid, ts, skill_id, kind, tokens, evidence) VALUES (?,?,?,?,?,?)",
                (eid, ts, sid, kind, tokens, ev))
            rep["emitted"] += int(cur.rowcount or 0)
        except (sqlite3.Error, OverflowError, TypeError) as exc:
            rep["rejected"].append({"reason": str(exc)[:120], "skill_id": sid,
                                    "kind": kind, "ts": ts})
    return rep


def events(conn, skill_id: str | None = None, *, since: str | None = None,
           until: str | None = None) -> list[dict]:
    """增量遥测读面（ts 升序，确定性；过滤项可选）。表缺席/只读锁按空账
    口径（fail-open——instinct.signals 同款，调用方拿 0 行自行判「无账」）。"""
    if conn is None:
        return []
    cond, params = ["1=1"], []
    if skill_id is not None:
        cond.append("skill_id=?")
        params.append(skill_id)
    if since is not None:
        cond.append("ts>?")
        params.append(since)
    if until is not None:
        cond.append("ts<=?")
        params.append(until)
    try:
        rows = conn.execute(
            "SELECT eid, ts, skill_id, kind, tokens, evidence FROM skill_event "
            "WHERE %s ORDER BY ts, eid" % " AND ".join(cond), params).fetchall()
    except sqlite3.Error:
        return []
    return [dict(zip(("eid", "ts", "skill_id", "kind", "tokens", "evidence"), r))
            for r in rows]


# ── 效用分（纯函数，可独立复算）──────────────────────────────────────

def _norm_weights(weights: dict | None) -> dict:
    """权重归一：缺省 WEIGHTS 上按键覆盖；未知键/负值/非有限值 fail-closed
    （ValueError）——权重是口径，静默钳负会翻转因子方向（口径漂移）。"""
    w = dict(WEIGHTS)
    if weights:
        for k, v in weights.items():
            if k not in w:
                raise ValueError("unknown-weight-key:%r" % (k,))
            f = float(v)
            if not math.isfinite(f) or f < 0:
                raise ValueError("bad-weight:%s=%r" % (k, v))
            w[k] = f
    return w


def utility(counts: dict, weights: dict | None = None) -> dict:
    """窗口计数账 → 三因子效用分（纯函数：同输入恒同输出，tests 逐项对账）。

    ``counts``：{"hit","adopt","replay","invalidate"} 计数 + "tokens"
    （replay 事件 token 合计；其它 kind 的 tokens 不进本因子——重放 token
    是成本口径，非重放事件无 token 语义）。因子与合成分详见模块 docstring
    「效用分」。weights 见 _norm_weights。
    """
    w = _norm_weights(weights)
    h = _int_or0(counts.get("hit"))
    a = _int_or0(counts.get("adopt"))
    tokens = float(_int_or0(counts.get("tokens")))
    i = _int_or0(counts.get("invalidate"))
    adopt_rate = a / (h + a) if (h + a) else 0.0
    replay_score = 1.0 / (1.0 + tokens / REPLAY_TOKEN_NORM)
    invalid_rate = i / (h + i) if (h + i) else 0.0
    invalid_score = 1.0 - invalid_rate
    util = (w["adopt"] * adopt_rate + w["replay"] * replay_score
            + w["invalidate"] * invalid_score)
    return {"adopt_rate": adopt_rate, "invalid_rate": invalid_rate,
            "replay_tokens": tokens, "replay_score": replay_score,
            "invalid_score": invalid_score, "utility": util}


# ── 窗口（推导与校验）────────────────────────────────────────────────

def _parse_ts(ts: str):
    """ISO 串 → datetime（解析失败 None——调用方按缺席口径拒绝，不猜；
    instinct._parse_ts 同款）。"""
    try:
        return datetime.fromisoformat(str(ts or "").strip())
    except ValueError:
        return None


def _derive_windows(window_days: float, n_windows: int, until) -> list:
    """until 锚点向历史回铺 n_windows 个定长窗（oldest→newest，首尾相接）。
    半开窗 (since, until]：until 含端——窗界点归**本窗**（「本周」含最后一
    秒，语义自然），相邻窗不重不漏；代价是最早 since 上的事件缺席如实不计。
    窗界串走 _iso_bare：亚秒锚保 microseconds——原无条件 timespec="seconds"
    截秒丢窗界点序，亚秒锚窗界点的事件被静默排除在窗外（与 _norm_ts 同一
    微秒纪律在窗界上被自己违反，2026-11-28 评审必改③收口）。锚点过早的
    减法下溢不在此拦（调用方 recompute fail-closed 收口）。"""
    u = _parse_ts(until)
    wd = timedelta(days=float(window_days))
    wins = []
    for k in range(int(n_windows), 0, -1):
        end = u - wd * (k - 1)
        wins.append((_iso_bare(end - wd), _iso_bare(end)))
    return wins


# ── 重算主面（聚合 → 基线 → stale → 投影 diff 落表）──────────────────

def recompute(root, conn=None, *, windows=None, window_days: float = WINDOW_DAYS,
              n_windows: int = N_WINDOWS, until: str | None = None,
              weights: dict | None = None) -> dict:
    """一班重算：skill_event 增量 → 逐窗逐技能效用分 → 基线比对 → stale
    判定 → skill_health 投影（**只写差异行**）。

    - ``windows``：显式窗口序列 [(since, until), …]（任意顺序传入，内部按
      since 定序；形状非法（非二元组：非序列/长度≠2——定长解包同收）/
      不可解析/since>=until fail-closed；窗界经 _norm_ts 归一后比较与落账
      ——与事件 ts 同域（2026-11-28 评审必改②，归一形随行进 skill_health.
      since/until，显式序列 hid 内容键随之）。窗口参数全 fail-closed 且设
      量程：window_days 非有限（nan/inf）、≤0 或 >WINDOW_DAYS_MAX →
      bad-window-days；n_windows 非整值（float 非整——int() 静默截断是无声
      降档）、≤0 或 >N_WINDOWS_MAX → bad-n-windows（量程半边见常量注，
      2026-11-28 评审必改③）。缺省按 until（缺省 paths.now()）向历史回铺
      n_windows 个 window_days 定长窗（派生算术越界 → bad-until fail-closed）
      ——**until 是
      口径参数**：同增量同 until 同窗参数重算才逐字段一致（幂等契约以
      「同增量 + 同窗口序列」为前提，见模块 docstring）。调用方以日粒度
      定锚时须锚**当日末尾**（次日 00:00）：锚当日 00:00 会把当天产生的
      事件整窗排除在末窗 (D-7, D 00:00] 之外（2026-11-27 评审必改①的
      off-by-one——本班增量恰是排除域）。
    - ``weights``：三因子权重覆盖（_norm_weights 校验，非法 fail-closed
      ok:False 不带病重算）；权重账进 evidence，改权重=改口径=行为可查。
    - 回执 ``changed``=内容有差异实写的 hid 列表，``unchanged``=逐字段一致
      未写的行数——**同增量同窗重算 changed==[] 即「diff 为空」**（验收口径）。
    - 只读根 readonly 先答（skills/instinct 写面同款自证阀）；conn 缺席自开
      root.connect() 并自 commit，调用方传入 conn 则事务边界归调用方。
    """
    if _readonly(root):
        return _readonly_payload(root)
    try:
        w = _norm_weights(weights)
    except ValueError as exc:
        return {"ok": False, "reason": "bad-weights", "detail": str(exc)[:120]}
    try:
        wd = float(window_days)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "bad-window-days"}
    if not math.isfinite(wd) or wd <= 0 or wd > WINDOW_DAYS_MAX:
        # nan/inf 过 ≤0 检查后在 timedelta 炸（ValueError/OverflowError）——
        # 非有限值与窗口面 fail-closed 同收（评审第三轮②）；量程上界同因：
        # wd=1e9 是有限正值仍炸 timedelta（2026-11-28 评审必改③设界）。
        return {"ok": False, "reason": "bad-window-days"}
    if isinstance(n_windows, float) and not n_windows.is_integer():
        # 非整窗参数被 int() 无声截断=静默降档（2.7→2，评审第三轮③）。
        return {"ok": False, "reason": "bad-n-windows"}
    try:
        n_win = int(n_windows)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "bad-n-windows"}
    if n_win <= 0 or n_win > N_WINDOWS_MAX:
        # 零窗/负窗静默 ok:True 与 window_days 的 fail-closed 口径不对称
        # （评审必改 2026-11-27 第二轮②：空窗空行像「无账」实为口径错误）；
        # 量程上界防千万级窗列表先建后逐窗全表扫（2026-11-28 评审必改③）。
        return {"ok": False, "reason": "bad-n-windows"}
    if windows is not None:
        wins = []
        for win in windows:
            try:
                s, e = win          # 定长解包：长度≠2 直接 ValueError——
            except (TypeError, ValueError):   # dict 形态的 KeyError 不可能
                return {"ok": False, "reason": "bad-windows",
                        "detail": "窗口须 (since, until) 二元组"}
            # 窗界经 _norm_ts 归一后比较/落账（2026-11-28 评审必改②）：事件
            # ts 落账前已归一为 'T' 分隔裸串，窗界留原始串跨域直比会错位
            # （' '(0x20) < 'T'(0x54) 可把半开窗两端同时反转、静默错桶，
            # 同刻混隔窗界原可静默成零长窗）——归一后 s>=e 才是真语义校验。
            s, e = _norm_ts(s), _norm_ts(e)
            if s is None or e is None or s >= e:
                return {"ok": False, "reason": "bad-windows",
                        "detail": "窗口须 (since, until) 且 since < until"}
            wins.append((s, e))
        wins.sort(key=lambda x: (x[0], x[1]))
        spec = None                       # 显式窗：hid 走内容键（见 out_rows）
    else:
        u = str(until) if until is not None else paths.now()
        if _parse_ts(u) is None:
            return {"ok": False, "reason": "until-unparseable"}
        try:
            wins = _derive_windows(wd, n_win, u)
        except OverflowError:
            # until 过早：窗界回铺越过 datetime 下界（量程设界管窗参、这里
            # 管锚点——派生算术不可达 fail-closed 不带病重算，2026-11-28
            # 评审必改③，原 OverflowError 裸穿）。
            return {"ok": False, "reason": "bad-until",
                    "detail": "窗口派生越界（until 过早）"}
        # 派生窗 hid 身份 = 窗位 + 窗参（**不含日锚**）——dream 班逐日平移
        # 锚点时同窗位 REPLACE，投影不随日锚无界增长（评审必改④）。
        spec = ("wd=%g" % wd, "n=%d" % n_win)

    own = conn is None
    if own:
        conn = root.connect()
    try:
        if not ensure(conn):
            return {"ok": False, "reason": "unavailable"}
        try:
            ev_rows = conn.execute(
                "SELECT ts, skill_id, kind, tokens FROM skill_event "
                "ORDER BY ts, eid").fetchall()
            existing = {r[0]: tuple(r[1:]) for r in conn.execute(
                "SELECT hid, utility, baseline, below, stale, consecutive, "
                "evidence FROM skill_health")}
        except sqlite3.Error as exc:
            return {"ok": False, "reason": "ledger-unavailable:%s"
                    % str(exc)[:80]}
        wtxt = "/".join("%s:%g" % (k, w[k]) for k in
                        ("adopt", "replay", "invalidate"))
        out_rows = []
        hist: dict[str, list] = {}       # 技能历史效用面（基线取中位）
        global_hist: list = []           # 全局历史面（冷启动先验取中位）
        streak: dict[str, int] = {}      # 连续 below 计数（断链清零）
        last_idx: dict[str, int] = {}    # 上次有账窗的序号（断链判据）
        for wi, (since, until_s) in enumerate(wins):
            # 事件归窗：(since, until] 半开窗（until 含端）——相邻窗不重
            # 不漏，最早 since 上的点缺席如实不计（_derive_windows 注）。
            by_skill: dict[str, dict] = {}
            for ts, sid, kind, tokens in ev_rows:
                if not (since < str(ts) <= until_s):
                    continue
                acc = by_skill.setdefault(str(sid), {})
                if kind in KINDS:
                    acc[kind] = acc.get(kind, 0) + 1
                    if kind == "replay":
                        acc["tokens"] = acc.get("tokens", 0) + _int_or0(tokens)
            for sid in sorted(by_skill):
                u = utility(by_skill[sid], w)
                prior = hist.get(sid)
                if prior:
                    baseline, base_src = median(prior), "skill-median"
                elif global_hist:
                    baseline, base_src = median(global_hist), "global-median"
                else:
                    baseline, base_src = GLOBAL_PRIOR, "global-prior"
                # 断链：中间有整窗零事件（无账行）→ 连续计数清零重数。
                prev = streak.get(sid, 0) if last_idx.get(sid) == wi - 1 else 0
                below = u["utility"] < baseline
                consec = prev + 1 if below else 0
                stale = 1 if consec >= STALE_WINDOWS else 0
                c = by_skill[sid]
                evidence = (
                    "窗口(%s..%s] hit=%d adopt=%d replay=%d tokens=%d "
                    "invalid=%d adopt_rate=%.4f replay_score=%.4f "
                    "invalid_score=%.4f utility=%.4f baseline=%.4f(%s) "
                    "below=%d consecutive=%d w=%s"
                    % (since, until_s, c.get("hit", 0), c.get("adopt", 0),
                       c.get("replay", 0), c.get("tokens", 0),
                       c.get("invalidate", 0), u["adopt_rate"],
                       u["replay_score"], u["invalid_score"], u["utility"],
                       baseline, base_src, below, consec, wtxt))
                out_rows.append({
                    "hid": paths.fingerprint(
                        "skill-health", sid,
                        *(["w%d" % (wi + 1), *spec] if spec else (since, until_s))),
                    "skill_id": sid, "since": since, "until": until_s,
                    "utility": round(u["utility"], 6),
                    "baseline": round(float(baseline), 6),
                    "below": int(below), "stale": stale, "consecutive": consec,
                    "evidence": evidence,
                })
                hist.setdefault(sid, []).append(u["utility"])
                global_hist.append(u["utility"])
                if below:
                    streak[sid] = consec
                else:
                    streak.pop(sid, None)
                last_idx[sid] = wi
        # 投影 diff：行值全内容派生（computed_at 不进对账面）——只写差异行，
        # 同增量同窗重算零写入（「重算 diff 为空」的落点）。
        changed = []
        for row in out_rows:
            cur = (row["utility"], row["baseline"], row["below"], row["stale"],
                   row["consecutive"], row["evidence"])
            if existing.get(row["hid"]) == cur:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO skill_health(%s) VALUES (%s)"
                % (",".join(_HEALTH_COLS), ",".join("?" * len(_HEALTH_COLS))),
                (row["hid"], row["skill_id"], row["since"], row["until"],
                 row["utility"], row["baseline"], row["below"], row["stale"],
                 row["consecutive"], row["evidence"], paths.now()))
            changed.append(row["hid"])
        # 过期回收（评审必改④第二臂）：本轮**触及技能**的投影行收敛为当前
        # 窗口序列——旧锚残行（窗位本轮空账/显式序列换班）清出，health()
        # 读面每技能只见一套窗序列。未触及技能（本轮全窗零事件）的行保留
        # ——「最后已知健康」如实留账，回收面不猜技能消失。
        keep = {r["hid"] for r in out_rows}
        touched = {r["skill_id"] for r in out_rows}
        recycled = 0
        for hid_old, sid_old in conn.execute(
                "SELECT hid, skill_id FROM skill_health").fetchall():
            if sid_old in touched and hid_old not in keep:
                conn.execute("DELETE FROM skill_health WHERE hid=?", (hid_old,))
                recycled += 1
        if own:
            conn.commit()
        return {"ok": True, "windows": len(wins),
                "skills": len({r["skill_id"] for r in out_rows}),
                "rows": out_rows, "changed": changed,
                "unchanged": len(out_rows) - len(changed), "weights": w,
                "recycled": recycled}
    finally:
        if own:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def health(conn, skill_id: str | None = None) -> dict:
    """健康账读面：窗口行（skill_id, until 序，确定性）+ 每技能最新窗的
    stale 现状（stale_now）。表缺席/只读锁 fail-open 空账口径（instinct.
    signals 同款——调用方拿空账自行判「无账」，不猜不编）。"""
    out = {"ok": True, "rows": [], "stale_now": []}
    if conn is None:
        return out
    cond, params = ("skill_id=?", [skill_id]) if skill_id is not None \
        else ("1=1", [])
    try:
        rows = conn.execute(
            "SELECT %s FROM skill_health WHERE %s ORDER BY skill_id, until, since"
            % (",".join(_HEALTH_COLS), cond), params).fetchall()
    except sqlite3.Error:
        return out
    latest: dict[str, tuple] = {}
    for r in rows:
        row = dict(zip(_HEALTH_COLS, r))
        out["rows"].append(row)
        latest[row["skill_id"]] = row        # until 升序——最后一条即最新窗
    out["stale_now"] = sorted(sid for sid, row in latest.items()
                              if row["stale"])
    return out
