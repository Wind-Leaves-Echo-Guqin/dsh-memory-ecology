"""config —— 门槛常量与配置读取（**每一个键都必须有消费者**）。

旧项目最贵的教训（A2A §8-3）：`eco.toml [quota] memory_limit` 被 `REQUIRED_CONFIG`
断言在场，但**没有任何代码读它**——改配置没反应，直到有人花半天查明。所以本模块的
规则是：**加一个键，就必须在同一提交里加它的读取点；`tests/test_config_live.py`
用 AST 扫描把这条变成断言**（无消费者的键 = 测试红）。

配置来源与优先级：
  1. `<root>/configs/eco.toml`（实例级，用户/运维可改）
  2. 代码默认值（本文件常量）

**不读全局环境变量来定根**（那是 `paths.resolve_root()` 的事）；本模块只管阈值。
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from . import store

# ── 默认常量（全部有消费者，见每行注释）─────────────────────────────

# 门①
MERGE_THRESHOLD = 0.86          # 同源合并阈值 → gates.integrate()
BODY_MAX = 800                  # detail 正文上限 → gates.integrate()
# 门②
MEMORY_QUOTA = store.MEMORY_QUOTA          # → gates.quota()
USER_QUOTA = store.USER_QUOTA              # → gates.distill()
QUOTA_TRIGGER_RATIO = store.QUOTA_RATIO    # → gates.quota()
PROMOTE_MIN_OCCURRENCES = 3                # → gates.quota() 快路径
PROMOTE_MIN_SESSIONS = 2                   # → gates.quota() 快路径
PROMOTE_TYPES = ("semantic", "procedural")  # → gates.quota()
PROMOTE_STABLE_DAYS = 14                   # → gates.quota() 稳路径（见下）
PROMOTE_MIN_HITS = 2                       # → gates.quota() 稳路径
EXTRUDE_COOLDOWN_DAYS = 30                 # → gates.quota() 防震荡
PROMOTE_MAX_PER_RUN = 8                    # → gates.quota()
# 门③
DISTILL_MIN_OCCURRENCES = 2     # → gates.distill()
DISTILL_MIN_SESSIONS = 2        # → gates.distill()
DISTILL_STABLE_DAYS = 14        # → gates.distill()（occ 计数不可靠时的替代口径）
DISTILL_OBSERVE_DAYS = 30       # → gates.distill() 观察期
DISTILL_CORROBORATE = 2         # → gates.distill() 交叉印证数（早于观察期的唯一旁路）
DISTILL_USER_WATERMARK = 0.90   # → gates.distill() USER 占用水位
DISTILL_MAX_TRAIT = 80          # → gates.distill()
DISTILL_MAX_PROMOTE = 3         # → gates.distill()
DISTILL_REPLACE_RATIO = 0.80    # → gates.distill() 同义替换
# 门④
REVIEW_DAYS_SEMANTIC = 90       # → gates.review()
REVIEW_DAYS_EPISODIC = 30       # → gates.review()
REVIEW_USE_WINDOW = True        # → gates.review()（窗口内被命中则免降级）
# 检索/目录
CATALOG_LIMIT = 20              # → retrieve.materialize()
CATALOG_BUDGET_CHARS = 600      # → retrieve.materialize()
SEARCH_LIMIT = 8                # → retrieve.search()
# L1 常驻段注入预算（目录段 600 的姊妹口径；L1 配额本身由门② 管）
L1_INJECT_BUDGET_CHARS = 1500   # → cli.cmd_l1()（插件首轮 L1 注入）
# 多生态圈（设计文档 docs/多生态圈动态机制-设计.md §8）
CHARTER_RULES = (               # → cli.cmd_charter()（主圈物理法则，前缀字节稳定层）
    "记忆生态在此会话生效：长期记忆永不物理删除，任何变更可回滚。",
    "写入只经候选区与四道门，不直写记忆文件。",
    "记忆目录是滚动视图，正文用 memory_load(id) 取；检索默认限本圈与全局。",
    "pin 条目为人工保留区，不被淘汰。",
)
CHARTER_MAX_CHARS = 2000        # → cli.cmd_charter()（charter 总闸：前缀无界膨胀防线）
LOAD_MAX_CHARS = 20000          # → cli.cmd_load()（正文硬上限：手植超大 detail 防线）
CIRCLE_HIT_KEEP_DAYS = 180      # → cli.cmd_prune()（跨圈命中账归档窗口，同 hit 口径）
CIRCLE_TAIL_MAX_CHARS = 900     # → 插件尾段总闸（JS 读同名配置口径，核心物化不裁它）
CIRCLE_ATTACH_SUGGEST_AFTER = 3  # → cli.cmd_circles_stats()（跨圈命中建议阈值）
# 注入预算（KPI，超标即设计失败，GUI 标红）
INJECT_MAX_MESSAGES = 3         # → plugin + gui.cost_panel()
INJECT_MAX_CHARS = 1200         # → plugin + gui.cost_panel()
# 账本
HIT_KEEP_DAYS = 180             # → ledger.prune_hit()
INJECT_KEEP_DAYS = 180          # → ledger.prune_inject_event()（inject_event 归档窗口，同 hit 口径）
BACKUP_KEEP = 8                 # → paths.backup_before_write() / cli.cmd_prune()
GATE_STALE_DAYS_DEFAULT = 3.0   # → config.effective_gate_stale_days()（非选项键，只作默认值）
# 包（3.3.0 起用）
PACK_MAX_ENTRIES = 200          # → packs.install()
PACK_MAX_CHARS = 20000          # → packs.install()
# PII 双面防护（V7/⑯，M5-G1-1）：默认开（蓝图 V7「安全默认开」），关闭=eco.toml
# 显式配置 false——注入面关闭生效时由消费点落 sys 账 pii.mask-off 留痕。
PII_INJECT_MASK = True          # → pii.inject_mask_enabled()（inject.assemble 掩码网关）
PII_WRITE_REJECT = True         # → pii.write_reject_enabled()（store.deposit / gates.integrate 拒收）
# FTS 写侧增量索引维护（v3.5.1 修复批挂钩的门控键；门控=2026-12-02 评审必改，
# 翻转=同日第3轮评审落库轮——授权链已在码登记后履行）：门① integrate 收敛点
# 的 mem_fts 增量 upsert。**默认开**（终结 CLI search 恒降级 scan、
# degraded:true 恒真的 v3.5.1 原始缺陷）；翻转前已按既定流程重抓 sa 契约
# no-role #7 search golden（2026-12-02 抓取，hybrid 融合档 wire 形）——旧基线
# 是 2026-11-12 的 scan 降级档形态，不重抓即翻转必红（实测 3 轮连红
# score 0.2236→0.0328）。关闭=eco.toml 显式 false（别名 FTS_INCREMENTAL 同认）。
FTS_INCREMENTAL_MAINTAIN = True  # → gates.integrate 增量挂钩（eco.toml 显式 false 关）
# 附件 V3 例外（M7-G3-1）：二进制保留期覆盖键（缺省 7 天，与
# attachment.RETENTION_DAYS 同值；坏值回缺省）
ATTACHMENT_RETENTION_DAYS = 7   # → attachment.retention()（保留期 sweep 水位）
# 生命周期 SLO 契约（⑪，M8-G1-4）：九态状态机每段的预算（天）。唯一消费者
# = slo.py（SEGMENTS 段表按名现读，[slo] 段小写覆盖，坏值回缺省）——本文件
# 只声明，不复制第二份检查口径。
SLO_INTEGRATE_DAYS = 7          # → slo.survey() candidate→active（pending 驻留）
SLO_QUARANTINE_DAYS = 7         # → slo.survey() candidate→quarantined（structural）
SLO_PROMOTE_DAYS = 14           # → slo.survey() active→promoted（=门② 稳路径判据同源）
SLO_EXTRUDE_PERSIST_DAYS = 1    # → slo.survey() promoted→extruded（挤出持久化延迟）
SLO_SUPERSEDE_DAYS = 7          # → slo.survey() active→superseded（structural）
SLO_MERGE_DAYS = 7              # → slo.survey() active→merged（structural）
SLO_DEMOTE_DAYS = 30            # → slo.survey() active→dormant（structural）
SLO_ARCHIVE_DAYS = 180          # → slo.survey() dormant→archived（dormant 驻留）

_DEFAULTS = {k: v for k, v in list(globals().items())
             if k.isupper() and not k.startswith("_")}

# 配置键别名：把"用户会写的名字"映射到"代码里的常量名"。
# 加一个可配项时**必须在这里登记**，否则配了读不到（死配置）。
_ALIASES = {
    "GATE_STALE_DAYS": "GATE_STALE_DAYS_DEFAULT",
    "BODY_MAX": "BODY_MAX",
    "CATALOG_MAX_CHARS": "CATALOG_BUDGET_CHARS",
    "FTS_INCREMENTAL": "FTS_INCREMENTAL_MAINTAIN",
}


def _toml_path(root: Path) -> Path:
    return Path(root) / "configs" / "eco.toml"


def toml_path(root) -> Path:
    """eco.toml 定位的唯一公开口径（pii._flag 的戳缓存用——私有名不外借，
    路径串只许写在这一处）。"""
    return _toml_path(Path(root))


# eco.toml 解析缓存：TOML 在命令生命周期内不会变（改配置 = 重开命令），而一条
# 命令 config.get/load 要走 3-6 次（门侧 load 一次 + health 链上 get 多次），每次
# 重读+重解析 ~0.1ms 纯浪费（v3.4.1 profile 热点 config_toml_reparse_per_call）。
# 键 = 路径 → ((mtime_ns, size), 归一短名表)：文件一改 (mtime, size) 变 → 缓存
# 自动失效。解析失败**不缓存**（fail-open 每次重试，用户改好配置立即生效）。
# 纯进程内、无锁——dict 读写原子，最坏情形是多解析一次，结果幂等。
_TOML_CACHE: dict[str, tuple[tuple[int, int], dict[str, object]]] = {}


def _eco_by_name(p: Path) -> dict[str, object]:
    """读 `p`（eco.toml）并归一成 `{短名大写: 值}`（缺失/损坏 → {}，走默认值）。

    带进程内 mtime 缓存（见 `_TOML_CACHE`）：命中时只花一次 `stat()`，不读盘。
    """
    key = str(p)
    try:
        st = p.stat()
    except OSError:
        _TOML_CACHE.pop(key, None)
        return {}
    if not stat.S_ISREG(st.st_mode):        # 与原 is_file() 同口径：目录不算配置
        _TOML_CACHE.pop(key, None)
        return {}
    stamp = (st.st_mtime_ns, st.st_size)
    cached = _TOML_CACHE.get(key)
    if cached is not None and cached[0] == stamp:
        return cached[1]
    try:
        import tomllib
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}           # 损坏 fail-open：失败态不缓存，改好即生效
    flat: dict = {}
    for section, block in (data or {}).items():
        if isinstance(block, dict):
            for k, v in block.items():
                flat["%s.%s" % (section, k)] = v
        else:
            flat[section] = block
    # 段内键名与常量同名即生效（例：[quota] memory_quota = 2000）
    # **`flat` 的键是 `段.键`**，所以这里必须按最后一段比，而且别名表也要按
    # 归一后的短名匹配 —— 直接 `alias in flat` 永远为假（实测：配了不生效）。
    by_name: dict[str, object] = {}
    for flat_key, value in flat.items():
        by_name[flat_key.split(".")[-1].upper()] = value
    _TOML_CACHE[key] = (stamp, by_name)
    return by_name


def load(root: Path | str | None) -> dict:
    """读 `<root>/configs/eco.toml`（缺失/损坏 fail-open 回默认）。返回扁平 dict。

    解析走进程内 mtime 缓存（`_eco_by_name`）；返回值**每次新建**——调用方
    改动返回 dict 不会污染缓存。
    """
    out = dict(_DEFAULTS)
    if root is None:
        return out
    by_name = _eco_by_name(_toml_path(Path(root)))
    for name, value in by_name.items():
        if name in out:
            out[name] = value
    # **别名**：可配键名与"默认值常量"不是一回事。`[gate] gate_stale_days = 30`
    # 归一后是 `GATE_STALE_DAYS`，而默认值常量叫 `GATE_STALE_DAYS_DEFAULT`——
    # 不建这个映射，配了也读不到（正是"死配置"那个最贵的教训）。
    for alias, target in _ALIASES.items():
        if alias in by_name and target in out:
            out[target] = by_name[alias]
    return out


def get(root: Path | str | None, name: str, default=None):
    """取一个配置值。**唯一入口**——所有读取点都走这里，别名也在这里解析。

    `name` 可以写"用户会写的名字"（如 `GATE_STALE_DAYS`），也可以写
    "代码里的默认值常量名"（如 `GATE_STALE_DAYS_DEFAULT`）；两者都认。
    这样"加一个可配项"只需要在 `_ALIASES` 登记一次，不需要在每个读取点记住
    该查哪个名字（那正是死配置的产生方式）。
    """
    data = load(root)
    target = _ALIASES.get(name, name)
    if target in data:
        return data[target]
    if name in data:
        return data[name]
    return _DEFAULTS.get(name, _DEFAULTS.get(target, default))


def effective_gate_stale_days(root: Path | str | None = None) -> float:
    """四门"空转"判定阈值（天）。**唯一读取点** = ledger.gate_status()。

    默认 3 天：门① 每天至少跑一次、门② 每小时都有心跳，3 天不动就是死了。

    配置写法（用户会写小写）：
        [gate]
        gate_stale_days = 30

    曾经的 bug：代码读 `GATE_STALE_DAYS`，而 `_DEFAULTS` 里只有
    `GATE_STALE_DAYS_DEFAULT` —— 于是配什么都是 3.0。这正是本项目最贵的那个
    教训（`[quota] memory_limit` 死配置）被复刻了一遍。现在由 `_ALIASES`
    把可配名映射到默认值常量，并有断言钉住"配了真的生效"。
    """
    value = get(root, "GATE_STALE_DAYS", GATE_STALE_DAYS_DEFAULT)
    try:
        out = float(value)
    except (TypeError, ValueError):
        return float(GATE_STALE_DAYS_DEFAULT)
    return out if out > 0 else float(GATE_STALE_DAYS_DEFAULT)
