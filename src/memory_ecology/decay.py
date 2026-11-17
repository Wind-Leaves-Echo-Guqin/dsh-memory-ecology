"""decay —— 三因子 salience 与 per-tier half-life（蓝图 §4④ · M3-G3-3）。

模型（蓝图 §4④ 原文公式）::

    salience = exp(−λt) · (1 + σ·log(1+access)) · (1 + π·poignancy)

三个因子各自承接什么（边界先钉死，别再互相预支）：
  · exp(−λt)  时间衰减：λ = ln2 / half_life，**half-life 是纯语义量**——
    t=half_life 时时间因子恰为 0.5（锚点回归判据，evals/decay_sweep 钉）。
    per-tier 可配（配置键 ``DECAY_HALF_LIFE_<TYPE>``，缺省表
    ``HALF_LIFE_DEFAULTS``）；未知 type 退回 semantic 档，不猜第二层。
  · (1+σ·log(1+access))  使用加权：与 ``retrieve.significance`` **同式同参**
    （σ 缺省 0.10、access 封顶 200）——那是检索融合侧的同一 access 因子
    （蓝图④机制行「access 加权读 hit_agg」，读面单源 hit_agg）。本模块不
    import retrieve（检索热路径不背门④ 的账，gates→decay→retrieve 会成环），
    两边公式/参数一致由 evals/decay_sweep 的同参断言钉住；改任何一边必须
    同步另一边。
  · (1+π·poignancy)  情绪显著性：poignancy ∈ [0,1] 取 detail frontmatter
    的 ``poignancy`` 字段（缺省 0.0 = 不奖不罚）。赋值矩阵属蓝图 ㊻（后续
    批次），本模块只消费字段、不生产赋值——写入面（rel.access 的
    corroborates 出度）与本读面**各取各的**（rel.py access() 注），不互替。

消费方（门④ 排序联动，gates.review）：门④ 对全部条目的降级/归档判定本身
逐条独立、结果不变，但**处理序改为 salience 升序**（稳定排序，salience 相等
保持原读序——sa 契约 golden 的 gate4 载荷顺序靠这条保持逐字节不动）。语义：
配额压力下（门②挤出/门④降级）**最不显著的先走**——"越老、越没人用、越无
情绪权重，越先被遗忘"，这是遗忘曲线在治理流水线里的可执行形态。

纯 stdlib、纯函数（除 salience_of 读 frontmatter 外无 I/O）；config.load 的
dict 直进直出（键 ``DECAY_*``，值可能是文件里的字符串，统一 coerce）。
"""
from __future__ import annotations

import math

from . import paths

# ── 参数缺省（配置键 DECAY_*；config.py 不持有第二份——缺省单源在本表）──

# per-tier half-life（天）：episodic 最快（事件记忆天然时效短）、procedural
# 最慢（技能/流程要留）。lesson/map 无独立调参面，随 procedural 档。
HALF_LIFE_DEFAULTS = {"semantic": 45.0, "episodic": 15.0,
                      "procedural": 90.0, "lesson": 90.0, "map": 90.0}
SIGMA = 0.10        # σ：access 对数加权系数（与 retrieve.SIG_WEIGHT 同值同义）
PI = 1.0            # π：poignancy 加权系数（poignancy∈[0,1] → 因子∈[1,2]）
ACCESS_CAP = 200    # access 封顶（与 retrieve.significance 同一口径，别分叉）
KEY_DECIMALS = 9    # 门④ 排序键量化位（clock-noise 免疫；见 review_order 注）


def half_life_for(mtype: str, cfg: dict | None = None) -> float:
    """type → 该档 half-life（天）。配置键 ``DECAY_HALF_LIFE_<TYPE 大写>``；
    未知/缺 type 退 semantic 档（不抛、不猜第二层——门④ 降级判定不许因
    参数表缺口而停摆）。"""
    mtype = (mtype or "semantic").strip().lower()
    if mtype not in HALF_LIFE_DEFAULTS:
        mtype = "semantic"
    default = HALF_LIFE_DEFAULTS[mtype]
    if not cfg:
        return default
    try:
        v = float(cfg.get("DECAY_HALF_LIFE_%s" % mtype.upper(), default))
    except (TypeError, ValueError):
        return default
    return v if v > 0 else default


def _f(cfg: dict | None, key: str, default: float) -> float:
    """cfg 值 coerce（frontmatter/配置文件来的可能是字符串）；坏值回缺省。

    **正性守卫**（2026-11-17 评审）：DECAY_SIGMA/DECAY_PI 不许为负——σ 负得
    够大时 1+σ·log1p(ACCESS_CAP) 可 <1 甚至 ≤0（σ≤−1/log1p(200)≈−0.212 在
    封顶处归零变号），salience 负值/归零 = 门④ 排序语义静默翻转且无账面
    提示；π<0 同理让情绪因子倒扣。负值一律回缺省（σ/π=0 是合法的「该因子
    关掉」，放行——与 half_life_for 的 v>0 守卫同款纪律，那边 0 非法是因为
    λ 除零）。"""
    if not cfg:
        return default
    try:
        v = float(cfg.get(key, default))
    except (TypeError, ValueError):
        return default
    return v if v >= 0.0 else default


def lam(half_life_days: float) -> float:
    """衰减常数 λ = ln2 / half_life。half_life ≤0 不会从 half_life_for 出来；
    直调方给了非法值时按 1 天处理（指数下界，避免除零）。"""
    return math.log(2.0) / (half_life_days if half_life_days > 0 else 1.0)


def time_factor(age_days: float, half_life_days: float) -> float:
    """exp(−λt)。负年龄（时钟回拨/脏 frontmatter）按 0 天计——不奖励未来。"""
    t = max(0.0, float(age_days))
    return math.exp(-lam(half_life_days) * t)


def access_factor(access: int, sigma: float = SIGMA) -> float:
    """1 + σ·log1p(access)。access 封顶 ACCESS_CAP（同 retrieve.significance）；
    负值按 0（无使用证据不奖不罚，也不许倒扣）。"""
    a = min(max(0, int(access)), ACCESS_CAP)
    return 1.0 + sigma * math.log1p(a)


def poignancy_factor(poignancy, pi: float = PI) -> float:
    """1 + π·poignancy，poignancy 截到 [0,1]（frontmatter 是人手编辑的面，
    超界值截断而不是报错——与 is_pinned 的宽松取值同一姿态）。"""
    try:
        p = float(poignancy)
    except (TypeError, ValueError):
        p = 0.0
    p = min(1.0, max(0.0, p))
    return 1.0 + pi * p


def salience(age_days: float, access: int, poignancy,
             half_life_days: float, sigma: float = SIGMA, pi: float = PI) -> float:
    """三因子合成（蓝图 §4④ 公式逐字实现；顺序无侧效，乘法交换）。"""
    return (time_factor(age_days, half_life_days)
            * access_factor(access, sigma)
            * poignancy_factor(poignancy, pi))


def salience_of(it: dict, *, access: int = 0, cfg: dict | None = None) -> float:
    """detail 条目行 → salience。

    age 取 ``first_seen``（缺则 ``created``，都缺/不可解析按 0 天 = 全新——
    与门② 判稳的 age 口径一致）；access 由**调用方**传（gates.review 按
    _hit_key 从 hit_agg 取——键口径单源留在 gates，本模块不复制）；poignancy
    取 frontmatter ``poignancy``（缺省 0.0）。
    """
    fm = it.get("fm") or {}
    age = paths.days_between(fm.get("first_seen") or fm.get("created") or "") or 0.0
    return salience(
        age, access, fm.get("poignancy"),
        half_life_for(it.get("type") or "semantic", cfg),
        sigma=_f(cfg, "DECAY_SIGMA", SIGMA), pi=_f(cfg, "DECAY_PI", PI))


def review_order(items: list[dict], access_of, cfg: dict | None = None) -> list[dict]:
    """门④ 处理序：salience 升序（最不显著的先走）。

    **稳定排序**：salience 相等保持传入序（root.items() 的读序）——门④ 载荷
    的条目顺序在"全体同参"的存量库上逐字节不变（sa 契约 golden[6] gate4 靠
    这条保持绿）。

    **排序键必须量化**（KEY_DECIMALS）：age 由 paths.days_between 现调
    datetime.now() 算——同参条目（同刻创建的两条）两次调用差 ~1e-11 天，
    salience 差 ~1e-13，稳定序被时钟噪声静默拆开（实测 d5/d6 全同对在
    decay-sweep 里翻序）。键四舍五入到 1e-9 后，噪声级差异归并为相等 →
    稳定序真正兜住"全同条目"；真实不同的条目 salience 差 ≥1e-4 量级，
    不受量化影响。``access_of(it) -> int`` 由调用方注入（键口径单源在
    gates._hit_key），本模块不持有第二份 hit 键规则。
    """
    return sorted(items, key=lambda it: round(
        salience_of(it, access=access_of(it), cfg=cfg), KEY_DECIMALS))
