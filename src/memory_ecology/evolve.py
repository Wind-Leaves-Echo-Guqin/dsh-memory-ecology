"""evolve —— 检索配置自进化·五步闭环（蓝图 §4㊲ · M8-G1-1 机制层）。

蓝图 §4㊲（行 820-831，上限表·㊲）的机制行逐条落点：

  · **五步闭环**：propose（提案）→ guard（守卫）→ apply（生效）→ measure
    （复测）→ rollback（回滚）——五步全程落 ``evolve_log`` 过程账（「全过程
    留账」的证明口径面），步名枚举见 ``STEPS``。
  · **提案 = recipe / 衰减 / 阈值 diff**：三族旋钮登记在 ``KNOBS``（单一注册
    表——路径 ``recipe.*`` / ``decay.*`` / ``threshold.*``，各族带校验器与
    缺省；候选网格 ``candidate_grid`` 冻结在本表，非随机搜索）。
  · **guard = held-out 零回归 + 多样性约束**：held-out **强制分割**——提案
    选择只看 train 分（候选打分只读 train 分，候选账里没有 holdout 字段；
    基线相的 holdout 在 propose 起手照读——它是 guard 的零回归基线，不进
    选择序，排序键只有 train/canon），holdout 只在 guard 阶段当守卫
    （零回归硬门）；多样性约束 =
    单提案 diff 至多动 ``MAX_DIFF_KNOBS`` 个旋钮（防「一次动半张参数面」的
    过拟合提案）。
  · **应用 = config 写回**：durable 面两处——机制自持状态
    ``<root>/.eco/evolve/applied.json``（recipe/decay 族旋钮）与
    ``<root>/configs/eco.toml`` 的 ``[evolve]`` 段（threshold.merge →
    MERGE_THRESHOLD，**唯一今天就有活消费者**的键，config.get 直读）。
  · **propose-only 默认**：``run_cycle``/``apply`` 的 ``auto`` 缺省 False——
    提案只入 dream_queue（㊲ 通道，job=JOB，claim-once 消费同 instinct 日落
    提案先例），config 与 durable 面**零写入**；生效（apply）必须显式
    ``auto=True``（人审后的 opt-in 形态），缺省时 apply 拒绝执行并如实返回
    propose-only 说明。

**为什么过程账不进 ledger_events**（R4 纪律，instinct_signal 同款先例）：
治理账只有 ledger_events 一张，其 action 枚举由 CHECK 约束烘进建表世代——
新增 sys kind 需改 ledger.ACTIONS（ledger.py 不在本项 files[]），且老库 CHECK
世代冻结会直接 IntegrityError。五步过程账是**私有遥测专表**（evolve_log，
无 CHECK 世代问题），ledger_events 的枚举登记（如 ``sys.evolve.apply``）随
接线批同批补——本批如实留账在专表，绝不旁路 CHECK。

回滚语义（「坏提案必回滚」）：``measure`` 复测**当前生效提案**——基线不取
guard 时刻的账（守卫与生效之间世界会漂），而是用 applied.json 里的
``prev_state``（apply 前的全相快照）**当场重测**，同一账面时刻两相比对；
holdout 跌破基线 − ``EPS_REGRESSION`` 即回滚（恢复 prev_state 的 durable
写回）+ 落 rollback 账行。守卫是第一道防线，measure 是第二道——两者之间
的漂移（新命中落账、条目增删）正是回滚面存在的理由。

已知边界（如实登记，接线随批）：
  · recipe/decay 族旋钮的**生产消费接线**未开：engine 参数面今天的持久形态
    是 env+进程内作用域（recipe.applied），decay 阈值常量未进 config._ALIASES
    （config.py 不在本项 files[]）——durable 面先落机制自持的 applied.json，
    eco.toml 写回仅 threshold.merge 一个键（有活消费者，不造死配置）；
    接线批把其余键登记进 config 后可迁 eco.toml；
  · ``applied_ctx`` 只实现 recipe 族的进程内生效域；decay/threshold 族
    （消费面在门侧、按 config/durable 读）在本作用域内如实 no-op——评测
    harness 对这两族的实测效应恒等，套件侧如实记账不假装修正；
  · git commit（蓝图机制行「应用=config 写回+git commit」）：root 是运行时
    数据根不是仓库，commit 语义属部署形态——随 CLI 接线批落，本批 apply 面
    = durable 写回 + 过程账行；
  · ``limit`` 旋钮入注册表但不入候选网格：recall@K 的窗口就是 limit 本身
    ——改窗口是改判据不是改检索质量（套件侧注记同源）。
  · measure 的 evaluate 回调在「gate」锁内执行——回调不许再取同一把锁
    （proclock 非重入，already-held-in-process）。
"""
from __future__ import annotations

import json
import math
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from . import config as _config
from . import decay, dream, paths, proclock, recipe, retrieve, store

SCHEMA = "evolve/1"               # 机制面版本（applied.json schema 键同源）
JOB = "evolve-config"             # dream_queue 命名空间（㊲ propose-only 通道）
QUEUE_KIND = "config-diff"        # dream_queue 提案 kind（三族共用，族入 evidence）
STEPS = ("propose", "guard", "apply", "measure", "rollback")
FAMILIES = ("recipe", "decay", "threshold")

# 提案选择下限：train 分严格优于基线才出提案（并列/变差 = idle，不出提案）。
PROP_DELTA_MIN = 1e-9
# guard 零回归容差：纯浮点噪声级（分数是比例，回归是实打实的名次变化，
# 容差只吸收求和顺序的 1e-15 级抖动）。
EPS_REGRESSION = 1e-9
# 多样性约束：单提案 diff 至多动的旋钮数（候选网格是单旋钮 delta，此闸
# 只对显式传入的 candidates 生效）。
MAX_DIFF_KNOBS = 2
_QUEUE_CAPS = (80, 200, 400)      # dream_queue 三列截断口径（instinct 同形）

_EVOLVE_DIR = ".eco/evolve"
_APPLIED_FN = "applied.json"
_TOML_SECTION = "evolve"          # eco.toml 机器写回专用段（见 _toml_apply）


class EvolveError(ValueError):
    """提案/diff 不合法（fail-fast，不带病上岗——recipe.RecipeError 同立场）。"""


# ── 旋钮注册表（单一事实源：路径 → (族, 校验器, 缺省取值器)）────────────

def _v_backend(v, where):
    if not isinstance(v, str) or v not in retrieve.SEARCH_BACKENDS:
        raise EvolveError("%s：recipe.backend 必须是 %s 之一，实得 %r"
                          % (where, retrieve.SEARCH_BACKENDS, v))
    return v


def _v_int_min(minimum):
    def _v(v, where):
        if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
            raise EvolveError("%s：必须是 ≥%d 的整数，实得 %r" % (where, minimum, v))
        return v
    return _v


def _v_num_min(minimum):
    def _v(v, where):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise EvolveError("%s：必须是数字，实得 %r" % (where, v))
        f = float(v)
        if not math.isfinite(f):
            # NaN/±inf fail-fast：NaN 的比较恒 False 会穿透下界闸（nan<min
            # 不成立→放行），进快照/零回归判据后比较全失效（守卫判据中毒）。
            # 暴露面：显式 candidates 入参 + dream_queue 的 canon diff
            # （json.loads 默认接受 NaN 字面量）。
            raise EvolveError("%s：必须是有限数，实得 %r" % (where, v))
        if f < minimum:
            raise EvolveError("%s：必须 ≥%s，实得 %s" % (where, minimum, f))
        return f
    return _v


def _v_unit(v, where):
    """[0,1] 闭区间浮点（阈值族——MERGE_THRESHOLD 的语义域）。"""
    f = _v_num_min(0.0)(v, where)
    if f > 1.0:
        raise EvolveError("%s：必须 ≤1.0（阈值的语义域是 [0,1]），实得 %s"
                          % (where, f))
    return f


def _validate_diff(diff: dict, source: str) -> dict:
    """diff 校验（旋钮路径已知 + 值过族校验器 + 多样性约束）。返回归一 diff
    （浮点归 float、整数归 int）。未知路径/坏值/超宽 diff 一律 EvolveError。"""
    if not isinstance(diff, dict) or not diff:
        raise EvolveError("%s：diff 必须是非空映射 {旋钮路径: 新值}" % source)
    if len(diff) > MAX_DIFF_KNOBS:
        raise EvolveError("%s：diff 动了 %d 个旋钮，超多样性约束（≤%d）"
                          % (source, len(diff), MAX_DIFF_KNOBS))
    out: dict = {}
    for path, value in diff.items():
        spec = KNOBS.get(str(path))
        if spec is None:
            raise EvolveError("%s：未知旋钮 %r（注册表：%s）"
                              % (source, path, "、".join(sorted(KNOBS))))
        out[str(path)] = spec["validate"](value, "%s:%s" % (source, path))
    return out


# ── 缺省相（每次现取——引擎常量在 import 后可能被测试/配方改过，快照语义）─

def defaults() -> dict:
    """旋钮缺省相：注册表每键的当下缺省值（模块常量现读，非 import 时快照）。"""
    d = {"recipe.backend": "hybrid",
         "recipe.limit": retrieve.SEARCH_DEFAULT,
         "recipe.rrf_k": retrieve.RRF_K,
         "recipe.sig_weight": retrieve.SIG_WEIGHT,
         "recipe.scan_join_max": retrieve.SCAN_JOIN_MAX,
         "decay.sigma": decay.SIGMA,
         "decay.pi": decay.PI,
         "threshold.merge": _config.MERGE_THRESHOLD}
    for t, v in decay.HALF_LIFE_DEFAULTS.items():
        d["decay.half_life.%s" % t] = v
    return d


# 注册表在 defaults() 之后定义（校验器只依赖闭包，缺省取值器指向 defaults）。
# spec 键：family（族）/ validate（值校验器）/ toml（eco.toml 键名，仅
# threshold 族需要——键名必须对上消费方的短名归一口径，写错就是死配置）。
KNOBS = {
    "recipe.backend": {"family": "recipe", "validate": _v_backend},
    "recipe.limit": {"family": "recipe", "validate": _v_int_min(1)},
    "recipe.rrf_k": {"family": "recipe", "validate": _v_int_min(1)},
    "recipe.sig_weight": {"family": "recipe", "validate": _v_num_min(0.0)},
    "recipe.scan_join_max": {"family": "recipe", "validate": _v_int_min(0)},
    "decay.sigma": {"family": "decay", "validate": _v_num_min(0.0)},
    "decay.pi": {"family": "decay", "validate": _v_num_min(0.0)},
    "threshold.merge": {"family": "threshold", "validate": _v_unit,
                        "toml": "merge_threshold"},   # → config.get MERGE_THRESHOLD
}
# per-tier half-life（decay.HALF_LIFE_DEFAULTS 的键面）同入注册表——half-life
# 是纯语义量且必须 >0（λ 除零防线，decay.half_life_for 同守卫）。
for _t in decay.HALF_LIFE_DEFAULTS:
    KNOBS["decay.half_life.%s" % _t] = {"family": "decay",
                                        "validate": _v_num_min(1e-9)}


def _candidate_grid(state: dict | None = None) -> list[dict]:
    """确定性候选网格（提案器的搜索空间）：单旋钮 delta，覆盖三族——
    蓝图机制行「提案=recipe/衰减/阈值 diff」的族覆盖面。值表冻结在此
    （instinct PANEL 纪律：非随机搜索，同输入恒同候选集）；与当前相
    等值的 delta 剔除（diff 必须是 diff）。

    recipe.limit 不入网格（模块 docstring 已知边界：改窗口=改判据）。"""
    state = state or {}
    spec = [
        ("recipe.sig_weight", (0.0, 0.25, 0.5, 1.0)),
        ("recipe.rrf_k", (8, 30, 120)),
        ("recipe.scan_join_max", (0, 500)),
        ("recipe.backend", ("scan",)),
        ("decay.sigma", (0.0, 0.3)),
        ("decay.pi", (0.0, 2.0)),
        ("decay.half_life.semantic", (15.0, 90.0)),
        ("threshold.merge", (0.7, 0.95)),
    ]
    out = []
    for path, values in spec:
        cur = state.get(path, defaults()[path])
        for v in values:
            if v == cur:
                continue          # diff 必须是 diff
            out.append({path: v})
    return out


# ── durable 面（applied.json + eco.toml [evolve] 段）──────────────────

def _root_path(root) -> Path:
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        return bool(rootmod.Root(_root_path(root)).open(create=False).readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def _applied_path(root) -> Path:
    return _root_path(root) / _EVOLVE_DIR / _APPLIED_FN


def _read_applied(root) -> dict | None:
    """读 durable 生效相（缺失/损坏 → None——损坏不假装是「未生效」，调用方
    据实报 unavailable）。diff 在读侧过一遍校验器：手编辑的坏 diff 不许当
    生效相消费（坏值回 None = 未生效，写面入口另有 fail-fast 校验）。"""
    p = _applied_path(root)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return None
    try:
        _validate_diff(data.get("diff") or {}, "applied.json")
    except EvolveError:
        return None
    return data


def _canon(diff: dict) -> str:
    """diff 的规范串（提案身份与去重的载体；排序键，跨进程稳定）。"""
    return json.dumps({str(k): diff[k] for k in sorted(diff)},
                      sort_keys=True, ensure_ascii=True)


def _toml_apply(root, toml_updates: dict, toml_removals: tuple = ()) -> Path:
    """eco.toml 的 ``[evolve]`` 机器段写回（本段为本机制专用，段内键即机器
    写回的阈值键；其他段逐字节不动）。键值覆盖走 toml_updates，删键走
    toml_removals；段内键清空则整段撤除（回滚到「从未写过」的字节形态）。

    **字节保真**（M8-G1 第3轮评审必改，2026-11-25）：从 bytes 读（不走
    read_text 的通用换行翻译——Windows 上会把 CRLF 静默归一成 LF，违反
    「其他段逐字节不动」，探针实锤 CRLF 计数 1→0；孪生写手
    evolve_config._edit_toml 同文件明文定性此行为为违约）、逐行保留原行尾、
    utf-8 解码失败一律不碰盘（坏编码文件不是本机制的改写对象，宁拒不猜）。
    行插块/新段用文件主行尾（与既有内容同形）。

    已知边界：段内若有用户手写的注释，整段重排会丢——本段是机器段，
    人写阈值请放其他段（config 归一按最后一段取键名，语义不因段名变）。
    """
    p = _config.toml_path(root)
    try:
        text = p.read_bytes().decode("utf-8")
    except FileNotFoundError:
        text = ""   # 文件缺席 = 新文件形态（apply 的首次建段路，原行为）
    except (OSError, ValueError):
        return p   # 读不动（权限）/坏编码：零触碰（宁拒不猜，不假装修正）
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True) if text else []
    start = end = None
    header = "[%s]" % _TOML_SECTION
    for i, ln in enumerate(lines):
        # 段头/段尾判定剥注释尾（M8-G1 第4轮组修必改，2026-12-02，孪生写手
        # evolve_config._edit_toml 同款已修、此处移植）：'[evolve] # machine'
        # 这类装饰段头此前认不出 → 段头未命中、去文件尾另起一段 → 同名双段
        # 头 → tomllib 拒载 → config.load fail-open 全默认；后继段
        # '[gates] # main gate' 此前也认不出 → 段尾误判到文件尾，其后用户行
        # 全被收编进重排块、重建段丢 [gates] 段头 → 静默腐蚀合法 TOML 零报
        # 错。（剥尾须在 endswith(']') 之前——装饰段头整行 strip 后不以 ]
        # 结尾，先判形状会把它挡在段头分支外。）
        s = ln.strip().split("#", 1)[0].strip()
        if not (s.startswith("[") and s.endswith("]")):
            continue
        if s != header:
            continue                     # 他段段头：不在本段内，继续找段头
        start = i
        end = len(lines)
        for j in range(i + 1, len(lines)):
            s2 = lines[j].strip().split("#", 1)[0].strip()
            if s2.startswith("[") and s2.endswith("]"):
                end = j
                break
        break
    keep: dict = {}
    if start is not None:
        for ln in lines[start + 1:end]:
            k, _, v = ln.partition("=")
            k = k.strip()
            if k and "=" in ln and k not in toml_updates \
                    and k not in toml_removals:
                keep[k] = v.strip()
    keep.update({k: _toml_value(v) for k, v in toml_updates.items()})
    section = []
    if keep:
        section.append("[%s]" % _TOML_SECTION)
        for k in sorted(keep):
            section.append("%s = %s" % (k, keep[k]))
    if start is not None:
        # 原位替换：段外行（含行尾）逐字节保留；段内行按主行尾重排（机器段）。
        lines[start:end] = ["%s%s" % (s, eol) for s in section]
    else:
        if section:
            if lines and lines[-1].strip():
                lines.append(eol)
            lines.extend("%s%s" % (s, eol) for s in section)
    if lines == text.splitlines(keepends=True):
        return p   # 逐字节零改动（防呆：不动盘不返回假写）
    head = p.parent
    head.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(p, "".join(lines))
    return p


def _toml_value(v) -> str:
    """TOML 标量渲染（bool/int/float/str；本机制只写数值与布尔）。"""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=True)
    return repr(v)


def _write_state(root, diff: dict | None, *, prev_applied: dict | None = None,
                 proposal_id: str = "", applied_by: str = "",
                 prev_state: dict | None = None) -> dict:
    """durable 写回（apply/rollback 的共同写面）：applied.json（机制自持相，
    全族旋钮）+ eco.toml [evolve] 段（threshold 族——活消费者键）。diff=None
    或空 = 撤除生效相（回滚到未生效形态）。prev_applied = 写回前在场的那份
    生效相——它带过的 threshold 键若不在新 diff 里，必须从 eco.toml 一并
    撤除（apply 换提案/回滚撤相都不能在 [evolve] 段留幽灵键）。

    **幽灵键第二判据**（M8-G1 第4轮评审必改，2026-11-25）：prev_state 的
    threshold 值若与 [evolve] 段之外的**用户手配值**相等，它不是机制的产出
    （snapshot() 把 eco.toml 活值当缺省相收进快照）——写回 [evolve] 段会在
    用户自己的段后面留同键幽灵，用户改自己的段恒被遮蔽。此类键整键撤除
    （回「从未写过」形态——config.get 归一从用户段读到手配值，语义无损）。

    **已知边界（双文件写非跨文件原子，评审必改 2026-12-02）**：写序=先
    eco.toml 后 applied.json——两写之间崩溃则旋钮已生效而 _read_applied 回
    None，measure/rollback 从此恒报 not-applied；残留 [evolve] 键只在同键
    再 apply 时被覆盖自愈（否则手撤）。恢复面存在、量级可接受，如实登记
    不假装修正。序向评估：换序（先 applied.json）的崩溃残态=「账面声称
    生效而配置未生效」——消费面读值与机制账倒挂，measure 在半生效相上
    复测、检测面更绕；现序残态=「配置已生效而账缺失」，值本身过过守卫、
    手撤 [evolve] 段即回退，两害取轻维持现序（真原子需日志文件双阶段
    提交，量级不值，随接线批再评估——**接线批硬义务：本项再评估与
    routes.py 两件护栏〔deadline 形参/prune 原语〕同批兑现，缺一即按
    S_eff=91 评审预埋的重开条件重开登记条**）。
    返回写面账。"""
    user_th = _user_toml_thresholds(root)
    toml_updates = {KNOBS[p].get("toml", p.split(".", 1)[1]): diff[p]
                    for p in (diff or {}) if p.startswith("threshold.")
                    and diff[p] != user_th.get(p)}
    old_keys = ((prev_applied or {}).get("diff") or {})
    toml_removals = tuple(sorted(
        {KNOBS[p].get("toml", p.split(".", 1)[1]) for p in old_keys
         if p.startswith("threshold.")}
        - set(toml_updates)))
    rp = _root_path(root)
    toml_path = None
    if toml_updates or toml_removals:
        toml_path = _toml_apply(rp, toml_updates, toml_removals)
    payload = None
    if diff:
        payload = {"schema": SCHEMA, "diff": diff,
                   "proposal_id": proposal_id, "applied_at": paths.now(),
                   "applied_by": applied_by,
                   **({"prev_state": prev_state} if prev_state else {})}
    p = _applied_path(root)
    if payload is None:
        try:
            p.unlink()
        except FileNotFoundError:
            pass
    else:
        paths.write_atomic(p, json.dumps(payload, ensure_ascii=False,
                                         sort_keys=True, indent=1))
    return {"applied_json": str(p) if payload else "",
            "toml": str(toml_path) if toml_path else "",
            "toml_keys": sorted(toml_updates) + list(toml_removals)}


def _user_toml_thresholds(root) -> dict:
    """eco.toml 中 **[evolve] 段之外**的用户手配阈值（{旋钮路径: 值}）。

    rollback 撤相的幽灵键判据（M8-G1 第4轮评审必改，2026-11-25）：用户在
    其他段手配的同名键（如 ``[gates] merge_threshold = 0.9``）是现实基线
    ——机制撤相把该值写回 [evolve] 段（prev_state 快照把它当「机制 diff」）
    会留下幽灵键，用户此后改自己的段恒被靠后段遮蔽、手编辑静默失效（
    config 归一按最后一段取键名）。文件缺席/损坏 = 无手配（空 dict）。"""
    try:
        import tomllib
        data = tomllib.loads(
            _config.toml_path(_root_path(root)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict = {}
    for section, block in (data or {}).items():
        if section == _TOML_SECTION or not isinstance(block, dict):
            continue
        for k, v in block.items():
            for path, spec in KNOBS.items():
                if spec.get("toml", "") and \
                        k.strip().lower() == spec["toml"].lower():
                    out[path] = v
    return out


def snapshot(root) -> dict:
    """当前旋钮全相：缺省相 + durable 生效相覆盖（applied.json 的 diff）。
    threshold.merge 的缺省取 eco.toml 活值（用户手配的阈值属于现实基线），
    其余键取模块常量。只读。"""
    d = defaults()
    d["threshold.merge"] = _config.get(_root_path(root), "MERGE_THRESHOLD",
                                       _config.MERGE_THRESHOLD)
    applied = _read_applied(root)
    if applied and isinstance(applied.get("diff"), dict):
        for p, v in applied["diff"].items():
            if p in d:
                d[p] = v
    return d


def merge(state: dict, diff: dict) -> dict:
    """基线相 + diff → 候选相（不校验——校验是 propose/apply 入口的分内事）。"""
    return {**state, **diff}


@contextmanager
def applied_ctx(state: dict):
    """旋钮相 → 引擎面的进程内生效域（只实现 recipe 族，见模块 docstring
    已知边界）：recipe.applied 钉 env 档位 + 融合旋钮，limit 走检索形参、
    由调用方从 state 取。yield 出实现账（realized/untouched——如实声明
    本作用域给了什么、没给什么，不给「全族生效」的假象）。"""
    fams = {KNOBS[p]["family"] for p in state if p in KNOBS}
    data = {"name": "evolve-applied", "schema": recipe.RECIPE_SCHEMA,
            "backend": state.get("recipe.backend", "hybrid"),
            "limit": int(state.get("recipe.limit", retrieve.SEARCH_DEFAULT)),
            "fusion": {}}
    for k in ("rrf_k", "sig_weight", "scan_join_max"):
        if "recipe.%s" % k in state:
            data["fusion"][k] = state["recipe.%s" % k]
    with recipe.applied(recipe.Recipe.from_dict(data, "<evolve:applied_ctx>")):
        yield {"realized": sorted(f for f in fams if f == "recipe"),
               "untouched": sorted(f for f in fams if f != "recipe")}


# ── 过程账（私有专表；R4 纪律见模块 docstring）────────────────────────
# **单源裁决（2026-11-24 评审必改②）**：evolve_log 全库同名表只许这一份
# DDL——evolve_config.py 本批次落库时曾自带一张 7 列窄表（phase/proposal/
# ref 口径），与本题 10+1 列五步表同名异构，接线批同根同跑双向 Operational
# Error（实锤：先后建表交叉 INSERT 各炸 'no column named …'）。收敛=本表
# 为唯一真源，evolve_config 写面映射后复用（step/proposal_id 列名对齐、
# ref 列收编进本表——gitops commit ref 对账是 config 面的真实需求，进列
# 而不是塞 note）。

_LOG_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS evolve_log(
        ts TEXT NOT NULL, step TEXT NOT NULL, proposal_id TEXT NOT NULL DEFAULT '',
        diff TEXT NOT NULL DEFAULT '', train REAL, holdout REAL,
        baseline_train REAL, baseline_holdout REAL, verdict TEXT NOT NULL,
        ref TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
        CHECK (step IN ('propose','guard','apply','measure','rollback')))""",
    "CREATE INDEX IF NOT EXISTS ix_evolve_log_pid ON evolve_log(proposal_id)",
)


def ensure(conn) -> bool:
    """evolve_log 建表（幂等；dream.ensure 同款纪律——失败 False，调用方
    如实报 unavailable，绝不带病写）。"""
    if conn is None:
        return False
    try:
        for stmt in _LOG_SCHEMA:
            conn.execute(stmt)
        conn.commit()
        return True
    except sqlite3.Error:
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        return False


def _log(conn, step: str, proposal_id: str, *, diff: dict | None,
         train=None, holdout=None, baseline_train=None, baseline_holdout=None,
         verdict: str = "", ref: str = "", note: str = "") -> None:
    conn.execute(
        "INSERT INTO evolve_log(ts, step, proposal_id, diff, train, holdout, "
        "baseline_train, baseline_holdout, verdict, ref, note) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (paths.now(), step, proposal_id, _canon(diff) if diff else "",
         train, holdout, baseline_train, baseline_holdout, verdict,
         str(ref), str(note)[:400]))


def history(conn, proposal_id: str | None = None,
            step: str | None = None) -> list[dict]:
    """过程账读口（rowid 序 = 时间序）：全账或按提案/按步过滤。表缺席 → []
    （观测面 fail-open，同 dream.stats 纪律）。"""
    if conn is None:
        return []
    q = ("SELECT rowid, ts, step, proposal_id, diff, train, holdout, "
         "baseline_train, baseline_holdout, verdict, ref, note "
         "FROM evolve_log")
    cond, params = [], []
    if proposal_id is not None:
        cond.append("proposal_id=?")
        params.append(proposal_id)
    if step is not None:
        cond.append("step=?")
        params.append(step)
    if cond:
        q += " WHERE " + " AND ".join(cond)
    q += " ORDER BY rowid"
    try:
        rows = conn.execute(q, params).fetchall()
    except sqlite3.Error:
        return []
    cols = ("rowid", "ts", "step", "proposal_id", "diff", "train", "holdout",
            "baseline_train", "baseline_holdout", "verdict", "ref", "note")
    out = []
    for r in rows:
        d = dict(zip(cols, r))
        try:
            d["diff_obj"] = json.loads(d["diff"]) if d["diff"] else {}
        except ValueError:
            d["diff_obj"] = {}
        out.append(d)
    return out


# ── dream_queue 通道（propose-only 提案队列；instinct 日落提案同款）────

def _enqueue(conn, proposal_id: str, diff: dict, evidence: str) -> int:
    """提案入 dream_queue（INSERT OR IGNORE 幂等）。返回实插行数。"""
    cur = conn.execute(
        "INSERT OR IGNORE INTO dream_queue(key, job, kind, subject_id, target, "
        "evidence, status, created_at) VALUES (?,?,?,?,?,?,'pending',?)",
        (proposal_id, JOB, QUEUE_KIND, _canon(diff)[:_QUEUE_CAPS[0]],
         ",".join(sorted(KNOBS[p]["family"] for p in diff))[:_QUEUE_CAPS[1]],
         evidence[:_QUEUE_CAPS[2]], paths.now()))
    return int(cur.rowcount or 0)


def pending(conn) -> list[dict]:
    """待人审提案（job=JOB、status=pending）——人审 apply 面的读口。"""
    if conn is None:
        return []
    try:
        rows = conn.execute(
            "SELECT key, kind, subject_id, target, evidence, created_at "
            "FROM dream_queue WHERE job=? AND status='pending' ORDER BY rowid",
            (JOB,)).fetchall()
    except sqlite3.Error:
        return []
    return [dict(zip(("proposal_id", "kind", "diff_canon", "families",
                      "evidence", "created_at"), r)) for r in rows]


# ── 五步闭环 ─────────────────────────────────────────────────────────

def _score(evaluate, state: dict, where: str, key: str) -> float:
    """evaluate(state)[key] 的归一读口：非有限值（NaN/±inf）fail-closed
    （评审必改，2026-11-24）——NaN 的一切比较恒 False，train 选择序/守卫
    零回归判据会被静默穿透（`nan < x` 不成立 → 「零回归」假绿；NaN 进
    rows.sort 更是排序面未定义行为）。evolve.py:115 _v_num_min 已对**旋钮
    值**修同款并写明「守卫判据中毒」——此处对**指标分**补齐，同仓库两个
    guard 一边修了一边没修的不对称就此收口。"""
    f = float(evaluate(state)[key])
    if not math.isfinite(f):
        raise EvolveError("%s：evaluate 回传的 %s 分必须为有限数，实得 %r"
                          % (where, key, f))
    return f


def propose(root, *, evaluate, candidates=None, eps: float = EPS_REGRESSION) -> dict:
    """propose + guard 两步（propose-only 主入口）：

      1. **propose**：基线相 → 候选网格（或显式 candidates）逐个在 **train**
         分上打分（holdout 分此阶段**不读**——held-out 强制分割，防选择
         过拟合），选 train 严格最优（并列按 diff 规范串定序，确定性）；
      2. **guard**：held-out 零回归（候选相 holdout ≥ 基线相 holdout − eps）
         + 多样性约束（diff 宽度 ≤ MAX_DIFF_KNOBS，显式候选在入口已挡）。
         过守卫 → 提案入 dream_queue（人审 apply）；不过 → 只落账不入队。

    ``evaluate(state) -> {"train": float, "holdout": float}`` 由调用方注入
    （分数口径是判据面的事，机制不解释；非有限值 fail-closed——见
    _score）。返回账含候选明细（只带 train 分——字段缺席即「此阶段没看
    holdout」的结构性证据）。被锁挡零写入退出。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    base_state = snapshot(root)
    base_train = _score(evaluate, base_state, "propose:baseline", "train")
    base_hold = _score(evaluate, base_state, "propose:baseline", "holdout")

    cands = candidates if candidates is not None else _candidate_grid(base_state)
    seen: set[str] = set()
    rows: list[dict] = []
    for c in cands:
        diff = _validate_diff(c, "propose:candidates")   # fail-fast（显式入参）
        canon = _canon(diff)
        if canon in seen:
            continue
        seen.add(canon)
        if all(diff.get(p) == base_state.get(p, defaults().get(p))
               for p in diff):
            continue                                     # diff 必须是 diff
        state = merge(base_state, diff)
        rows.append({"diff": diff, "canon": canon,
                     "train": _score(evaluate, state,
                                     "propose:candidates", "train")})
    rows.sort(key=lambda r: (-r["train"], r["canon"]))    # 确定性选择序
    best = rows[0] if rows else None
    account = {"ok": True, "auto": False, "baseline_train": base_train,
               "baseline_holdout": base_hold, "candidates": [
                   {"diff": r["diff"], "train": r["train"]} for r in rows]}
    if best is None or best["train"] - base_train <= PROP_DELTA_MIN:
        # idle 也落账（「全过程留账」：无候选达标的一班同样有 propose 行，
        # verdict=no-candidate——空转可观测，quota_log 的 idle 教训同源）
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {**account, "ok": False, "locked": True,
                    "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress"}
        conn = None
        try:
            # connect 在 try 内（评审必改，2026-11-24）：库损坏/盘满/被锁时
            # connect 抛 sqlite3.OperationalError——不在场时 finally 不运行，
            # gate 锁永久滞留 _HELD，同进程后续 propose/apply/measure/rollback
            # 全收 already-held-in-process（measure/apply/rollback 同构先例）。
            conn = root.connect()
            if ensure(conn):
                _log(conn, "propose", "", diff=None, train=None,
                     baseline_train=base_train, verdict="no-candidate",
                     note="candidates=%d（train 无一严格优于基线）" % len(rows))
                conn.commit()
        finally:
            if conn is not None:
                try:
                    conn.close()
                except sqlite3.Error:
                    pass
            proclock.release(rp, "gate")
        account["verdict"] = "no-candidate"
        account["proposal_id"] = ""
        account["queued"] = False
        return account

    pid = paths.fingerprint("evolve", SCHEMA, best["canon"])
    cand_hold = _score(evaluate, merge(base_state, best["diff"]),
                       "propose:guard", "holdout")
    zero_reg = cand_hold >= base_hold - eps
    account["proposal_id"] = pid
    account["proposal"] = {"diff": best["diff"], "train": best["train"],
                           "holdout": cand_hold}
    account["guard"] = {"zero_regression": zero_reg, "eps": eps}

    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {**account, "ok": False, "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress"}
    conn = None
    try:
        # connect 在 try 内（评审必改，2026-11-24）：抛错时 finally 在场，
        # gate 锁不滞留（同上 idle 分支——measure/apply/rollback 同构先例）。
        conn = root.connect()
        if not ensure(conn) or not dream.ensure(conn):
            return {**account, "ok": False, "error": "evolve-tables-unavailable"}
        verdict = "pass" if zero_reg else "reject"
        _log(conn, "propose", pid, diff=best["diff"], train=best["train"],
             baseline_train=base_train, verdict="pending-guard",
             note="candidates=%d" % len(rows))
        _log(conn, "guard", pid, diff=best["diff"], holdout=cand_hold,
             baseline_holdout=base_hold, verdict=verdict,
             note="zero-regression gate (held-out)")
        if zero_reg:
            evidence = ("evolve 五步闭环 propose 面提案（train=%.4f→%.4f, "
                        "holdout=%.4f 守卫过）；diff=%s——人审 apply（默认 "
                        "propose-only，显式 auto=True 生效）"
                        % (base_train, best["train"], cand_hold, best["canon"]))
            _enqueue(conn, pid, best["diff"], evidence)
            # queued 的账 = 队列里确有本提案的 pending 行（重放幂等时
            # INSERT OR IGNORE 实插 0 行，但队列在场上——不能记「未入队」）
            account["queued"] = bool(conn.execute(
                "SELECT COUNT(*) FROM dream_queue WHERE key=? AND "
                "status='pending'", (pid,)).fetchone()[0])
        else:
            account["queued"] = False
        conn.commit()
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
        proclock.release(rp, "gate")
    account["verdict"] = "pass" if zero_reg else "reject"
    return account


def apply(root, *, diff=None, proposal_id=None, auto: bool = False,
          reviewer: str = "", note: str = "") -> dict:
    """生效面（五步闭环第三步）。**默认 auto=False = 拒绝执行**（propose-only
    默认断言的机制面）：零写入，返回 propose-only 说明——生效必须显式
    ``auto=True``（人审后的 opt-in 形态）。

    auto=True 时：diff 来自显式入参或 dream_queue 待审提案（proposal_id）；
    校验 → 快照 prev_state（apply 前全相——measure 回滚的基准）→ durable
    写回（applied.json + eco.toml threshold 键）→ 消费队列行（pending→done，
    claim-once：非 pending 一律拒绝）→ 落 apply 账行。持「gate」锁。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if not auto:
        return {"ok": False, "propose_only": True, "error": "propose-only-default",
                "detail": "默认 propose-only（人审 apply）：本面零写入；确认"
                          "生效请显式 auto=True（蓝图㊲：全自动需显式 opt-in）",
                "exit": 2}
    if (diff is None) == (proposal_id is None):
        return {"ok": False, "error": "diff-xor-proposal-id",
                "detail": "diff 与 proposal_id 二选一", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    conn = None
    try:
        conn = root.connect()
        if not ensure(conn) or not dream.ensure(conn):
            return {"ok": False, "error": "evolve-tables-unavailable"}
        queued_row = None
        if proposal_id is not None:
            row = conn.execute(
                "SELECT status, subject_id FROM dream_queue WHERE key=? AND job=?",
                (proposal_id, JOB)).fetchone()
            if row is None:
                return {"ok": False, "error": "proposal-not-found",
                        "proposal_id": proposal_id, "exit": 2}
            if row[0] != "pending":
                return {"ok": False, "error": "proposal-not-pending",
                        "proposal_id": proposal_id, "status": row[0], "exit": 2}
            try:
                diff = json.loads(row[1])
            except ValueError:
                return {"ok": False, "error": "proposal-evidence-corrupt",
                        "proposal_id": proposal_id, "exit": 2}
            queued_row = proposal_id
        try:
            diff = _validate_diff(diff, "apply")
        except EvolveError as exc:
            return {"ok": False, "error": "diff-invalid", "detail": str(exc),
                    "exit": 2}
        if proposal_id is not None:
            # 提案身份与内容绑定对账（评审必改，2026-11-24）：key 是
            # fingerprint("evolve", SCHEMA, _canon(diff))（propose 队列路同式
            # 构造）——队列行的 subject_id 只被当 diff 消费而不校验时，同 id
            # 换内容的入队行会整段跳过 held-out 守卫直接写盘（探针实证：
            # key=原 diff 指纹 + subject_id 换载荷 → ok=True 且 eco.toml 被
            # 写入从未过守卫的值；evolve_config.apply 的 diff-tampered 判据
            # 同款防御纵深，evolve_config.py:419）。账行 diff 也只作展示面，
            # 不作凭据——身份对账就是内容凭据（_canon 排序键跨进程稳定）。
            expect = paths.fingerprint("evolve", SCHEMA, _canon(diff))
            if proposal_id != expect:
                return {"ok": False, "error": "proposal-id-tampered",
                        "proposal_id": proposal_id,
                        "detail": "队列行 subject_id 与提案身份指纹不一致"
                                  "（同 id 换内容的入队行不许消费）", "exit": 2}
        prev_applied = _read_applied(root)
        prev_state = snapshot(root)
        pid = proposal_id or paths.fingerprint("evolve", SCHEMA, _canon(diff))
        files = _write_state(root, diff, prev_applied=prev_applied,
                             proposal_id=pid, applied_by=reviewer,
                             prev_state=prev_state)
        if queued_row:
            conn.execute("UPDATE dream_queue SET status='done' "
                         "WHERE key=? AND status='pending'", (queued_row,))
        _log(conn, "apply", pid, diff=diff, verdict="applied",
             note="by=%s %s" % (store.one_line(reviewer) or "reviewer",
                                store.one_line(note)))
        conn.commit()
        return {"ok": True, "proposal_id": pid, "diff": diff,
                "prev_state": prev_state, "files": files}
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
        proclock.release(rp, "gate")


def measure(root, *, evaluate, eps: float = EPS_REGRESSION) -> dict:
    """复测面（五步闭环第四步，回滚的触发点）：读 durable 生效相 → 用
    evaluate 当场重测**当前相**与 **prev_state 相**（同一账面时刻——守卫与
    生效之间的漂移被对称吸收，见模块 docstring）→ holdout 跌破基线 − eps
    即回滚（恢复 prev_state 的 durable 写回）+ 落 rollback 账行，否则落
    measure 账行（verdict=keep）。无生效相 → 如实报 not-applied。持「gate」
    锁（evaluate 回调在锁内执行——回调不得再取同一把锁）。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    applied = _read_applied(root)
    if applied is None:
        return {"ok": False, "error": "not-applied",
                "detail": "无 durable 生效相（.eco/evolve/applied.json 缺失或"
                          "损坏）——没有可复测的提案", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    conn = None
    try:
        pid = str(applied.get("proposal_id") or "")
        diff = applied.get("diff") or {}
        prev_state = applied.get("prev_state") or defaults()
        cur_state = snapshot(root)
        cur = {"train": _score(evaluate, cur_state, "measure:current", "train"),
               "holdout": _score(evaluate, cur_state, "measure:current",
                                 "holdout")}
        base = {"train": _score(evaluate, prev_state, "measure:baseline",
                                "train"),
                "holdout": _score(evaluate, prev_state, "measure:baseline",
                                  "holdout")}
        reg = float(cur["holdout"]) < float(base["holdout"]) - eps
        conn = root.connect()
        if not ensure(conn):
            return {"ok": False, "error": "evolve-tables-unavailable"}
        if reg:
            _log(conn, "rollback", pid, diff=diff, train=float(cur["train"]),
                 holdout=float(cur["holdout"]),
                 baseline_train=float(base["train"]),
                 baseline_holdout=float(base["holdout"]),
                 verdict="rolled-back",
                 note="measure: held-out 回归（%.4f < %.4f-%g）——坏提案必回滚"
                      % (float(cur["holdout"]), float(base["holdout"]), eps))
            prev_diff = {p: v for p, v in prev_state.items()
                         if p in KNOBS and v != defaults().get(p)}
            files = _write_state(root, prev_diff or None, prev_applied=applied)
            conn.commit()
            return {"ok": True, "proposal_id": pid, "diff": diff,
                    "measured": {"train": float(cur["train"]),
                                 "holdout": float(cur["holdout"])},
                    "baseline": {"train": float(base["train"]),
                                 "holdout": float(base["holdout"])},
                    "regression": True, "rolled_back": True, "files": files}
        _log(conn, "measure", pid, diff=diff, train=float(cur["train"]),
             holdout=float(cur["holdout"]),
             baseline_train=float(base["train"]),
             baseline_holdout=float(base["holdout"]),
             verdict="keep", note="held-out 零回归成立，提案留任")
        conn.commit()
        return {"ok": True, "proposal_id": pid, "diff": diff,
                "measured": {"train": float(cur["train"]),
                             "holdout": float(cur["holdout"])},
                "baseline": {"train": float(base["train"]),
                             "holdout": float(base["holdout"])},
                "regression": False, "rolled_back": False}
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
        proclock.release(rp, "gate")


def rollback(root, *, note: str = "") -> dict:
    """显式回滚面（人审/运维直呼）：恢复 durable 生效相的前相（applied.json
    的 prev_state），落 rollback 账行。无生效相如实报 not-applied。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    applied = _read_applied(root)
    if applied is None:
        return {"ok": False, "error": "not-applied", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    conn = None
    try:
        prev_state = applied.get("prev_state") or defaults()
        prev_diff = {p: v for p, v in prev_state.items()
                     if p in KNOBS and v != defaults().get(p)}
        files = _write_state(root, prev_diff or None, prev_applied=applied)
        conn = root.connect()
        if not ensure(conn):
            return {"ok": False, "error": "evolve-tables-unavailable"}
        _log(conn, "rollback", str(applied.get("proposal_id") or ""),
             diff=applied.get("diff") or {}, verdict="rolled-back",
             note=store.one_line(note) or "explicit-rollback")
        conn.commit()
        return {"ok": True, "rolled_back": True, "files": files,
                "state": snapshot(root)}
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
        proclock.release(rp, "gate")


def run_cycle(root, *, evaluate, candidates=None, auto: bool = False,
              reviewer: str = "", note: str = "",
              eps: float = EPS_REGRESSION) -> dict:
    """五步闭环的一班（主入口）：propose → guard →（auto 时）apply →
    measure →（回归时）rollback。auto=False（默认）= propose-only：提案
    入队即止，config 与 durable 面**零写入**；auto=True = 显式 opt-in 的
    全自动班（守卫过即生效+复测+必要时回滚）。账面：五步各自落
    evolve_log 行（propose-only 班只有前两步——字段缺席即没做的结构性证据）。"""
    out = propose(root, evaluate=evaluate, candidates=candidates, eps=eps)
    if not out.get("ok") or out.get("verdict") != "pass":
        return out
    if not auto:
        return out
    pid = out["proposal_id"]
    ap = apply(root, proposal_id=pid, auto=True, reviewer=reviewer, note=note)
    out["apply"] = ap
    if not ap.get("ok"):
        out["ok"] = False
        return out
    ms = measure(root, evaluate=evaluate, eps=eps)
    out["measure"] = ms
    if not ms.get("ok"):
        out["ok"] = False
    return out
