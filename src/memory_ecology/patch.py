"""patch —— 四级补丁生命周期（蓝图 §4㊹ · M8-G2-1 机制层）。

蓝图 §4㊹（行 1034-1055，等级 C·自证轴，挂上限表·㊹）的机制行逐条落点：

  · **补丁四级**（``LEVELS``）：
      L1 声明式补丁——``L1_KINDS`` 四子类：config 权重（diff 只动
      ``evolve_config.TUNABLES`` 白名单——运行时 config.get 活消费者单源，
      死配置红线在本级的第一道闸）/ charter 条文（eco.toml ``[charter]``
      charter_rules，活消费者 inject.charter_text）/ 同义词表 / 检索配方
      （后两者落 .eco 资产，消费接线随后继批，见已知边界）；
      L2 评分器 DSL——``dsl_eval`` 受限表达式**解释器**（ast 白名单节点
      走解释循环，绝不用 eval/exec——零任意代码执行面）；白名单算子集
      公开为 ``DSL_GRAMMAR`` 常量（算子/函数/字面量集在仓、可审计）；
      L3 声明式能力件——YAML 声明（recipe.parse_yaml 单源解析）挂点
      ``HOOKS`` 白名单，when/scorer 表达式必须过 L2 同一套 DSL 校验
      （层级组合：能力件 = 挂点 + 受限表达式）；
      L4 代码补丁走**证明携带协议**：提案自带 diff + 生成测试 →
      ``verify`` 在隔离克隆（``git worktree add --detach``）跑套件 +
      崩溃注入（套件中途 kill → 重跑必须绿）→ 全绿才可入 review，
      人审 apply，红即自动回滚（worktree 丢弃 = 候选从未碰真仓）。
  · **propose-only 默认**：``apply``/``rollback`` 的 ``allow_apply`` 缺省
    False 一律拒绝、零写入（evolve.apply auto 缺省同款阀）。
  · **延迟选项**：``delay_hours()``——提案落账（patch_log propose 行的
    ts）后静置满 24h 方可 apply；eco.toml ``[patch] delay_hours`` 可配，
    坏值回缺省（方向安全：坏配置永远不缩短延迟）。
  · **红线不可补丁**：``redline_scan`` 独立红线检查器——独立性有三道
    结构保证：① L1 只认 TUNABLES 活消费者键（红线治理键根本不在可调
    面）；② L4 diff 触碰红线钉测文件（tests/test_core.py）与检查器
    本体（src/memory_ecology/patch.py）一律结构禁令硬拒；③ apply 面
    每次现跑检查器、不认任何账行（账行被篡改也拦得住）。对抗补丁
    （试图关物理删除禁令）在 propose 即拒且**必留账留档**。

生命周期（``STEPS``，patch_log 专表逐行落账——「补丁生命周期测试」的账面
真相）：propose（提案落账+分级校验+红线扫描）→ verify（仅 L4）→ review
（人审 approve/reject，terminal 不可改判）→ apply（默认拒绝；显式
allow_apply 时过 延迟闸+状态机+载荷指纹对账+红线复扫 才生效）→ rollback
（apply 后的显式回程：L1 写回 base、L2/L3 资产状态位翻转、L4 git revert
——全程零 Python 删除调用，test_core 红线扫描面零命中）。

账面纪律（R4，evolve_log/route_cost 同款裁决）：治理账只有 ledger_events
一张、其 action 枚举由 CHECK 约束烘进建表世代——补丁过程账落**私有专表**
patch_log（无 CHECK 世代问题，DDL 在本模块），不扩 ledger.ACTIONS。

已知边界（如实登记，接线随批）：
  · L1 synonyms/recipe 与 L2/L3 的**运行时消费接线**未开：资产落
    ``.eco/patches/assets/``（schema 标记、scorers/capabilities 读面在场），
    similarity 同义词表与检索配方目录的挂线随后继批（similarity.py/
    retrieve.py 不在本项 files[]）；L3 ``HOOKS`` 是声明注册面，gates 侧
    挂点接线同随后继批（gates.py 不在 files[]）——先原语后接线节奏
    （curriculum/persona 同款）。
  · ``[patch]`` 段自解析（config.py 不在本项 files[]，routes.load_registry
    同款结构性理由：config 扁平短名模型能承载单键，但本模块只此一键、
    自解析 8 行且不碰 config 归一语义——取 routes 先例的窄版）。
  · 崩溃注入的「无窗口」档：套件在 kill 点前自然结束 → probe 如实记
    no-window（不假装注入过）；判据面要注入证据时把套件拉长或调
    ``crash_after_s``。崩溃窗语义 = 中途 kill 后重跑必须绿（状态未腐）。
  · L4 的默认套件命令 = 仓库自带 ``run_tests.py --fast``（argv 可注入
    覆盖）；「跑全量套」的组面由 run_tests.py 承载，本模块只own隔离、
    注入与裁定，不own仓库套件内容。
  · CLI/serve 命令面随后继接线批（cli.py 不在 files[]）。
"""
from __future__ import annotations

import json
import math
import operator
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from . import config, evolve_config, gitops, packs, paths, proclock, recipe, store

SCHEMA = "patch/1"                # staged 提案文件 schema（改布局必 bump）
ASSET_SCHEMA = "patch-asset/1"    # 生效资产文件 schema
STEPS = ("propose", "verify", "review", "apply", "rollback")
LEVELS = ("L1", "L2", "L3", "L4")
L1_KINDS = ("config", "charter", "synonyms", "recipe")
STATES = ("absent", "proposed", "verified", "verify-failed", "approved",
          "rejected", "red-line-rejected", "applied", "rolled_back")
TERMINAL_STATES = ("rejected", "red-line-rejected", "applied", "rolled_back")

# 延迟选项（蓝图㊹字面：提案落账 24h 后方可 apply，可配）
PATCH_DELAY_HOURS = 24.0
DELAY_MAX_HOURS = 24.0 * 365     # 配置上限（一年）：配 1e9 等于永久冻结
_PATCH_SECTION = "patch"         # eco.toml 段名（本模块自解析，见 docstring）
DELAY_KEY = "delay_hours"

# 目录与体量闸
PATCH_DIR = ".eco/patches"
PAYLOAD_MAX_BYTES = 1 << 20      # 提案载荷上限 1MB（models.MANIFEST_SPEC_MAX_BYTES 同量级）
L4_DIFF_MAX_CHARS = 200_000      # 代码 diff 上限（补丁不是换库）
L4_TEST_MAX_FILES = 32
CHARTER_RULE_MAX_COUNT = 64
CHARTER_RULE_MAX_CHARS = 200
SYNONYM_MAX_PAIRS = 512

# L4 电池（隔离克隆里的判定面）
SUITE_TIMEOUT_S = 1800           # 套件单跑预算（run_tests 全量门 GROUPS 上限 900s 的 2 倍）
CRASH_PROBE_AFTER_S = 0.5        # 崩溃注入点：起跑后此秒数仍存活则 kill
_SUITE_ARGV_DEFAULT = (sys.executable, "run_tests.py", "--fast")

# L2/L3 名字形状闸（id 拼资产文件名是防线之一；skill/instinct id 闸同款）
_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")

# L3 挂点白名单（声明注册面——gates 侧消费接线随后继批，见已知边界）
HOOKS = ("gate1.integrate", "gate2.quota", "gate3.distill", "gate4.review",
         "retrieve.catalog_rank")


class PatchError(ValueError):
    """提案/表达式不合法（fail-fast，不带病上岗——evolve.EvolveError 同立场）。"""


# ── L2 评分器 DSL（受限表达式解释器；白名单算子集公开）────────────────
#
# 「白名单算子集公开」的字面兑现：允许集 = DSL_GRAMMAR 描述 + _ALLOWED_NODES
# 枚举（同一份事实的两种可读形态，改一处必同步另一处——tests/test_patch.py
# 互钉）。求值走解释循环（_ev 递归），**绝不调用 eval/exec**——解析只认
# 白名单节点，未知构造在校验面即拒，运行面无第二入口。

DSL_MAX_LEN = 512
DSL_MAX_DEPTH = 48
DSL_INT_BITS_MAX = 4096          # 整数结果位宽上限（幂炸弹防线）
DSL_POW_EXP_MAX = 256            # 幂指数绝对值上限（先于计算拦，防 9**9**9 内存爆）
DSL_SEQ_REPEAT_MAX = 1 << 20     # str/序列重复体量上界（len(a)*b 结果元素数）——
                                 # 'a'*10**12 曾裸 MemoryError 穿出（13 字符
                                 # 表达式；位宽闸只看整数、不看序列体量）

DSL_FUNCS = {"min": min, "max": max, "abs": abs, "round": round, "len": len}

DSL_GRAMMAR = """\
patch DSL 白名单算子集（公开；解释器求值，无任意代码执行面）：
  字面量：int / float（有限值）/ bool / None / '字符串'
  名字：  上下文绑定的标识符（ctx dict 供给；未绑定即错）
  算术：  +  -  *  /  //  %  **
  比较：  ==  !=  <  <=  >  >=  in  not in（支持链式 a < b < c）
  逻辑：  and  or  not；一元 +/- 
  函数：  min max abs round len（白名单调用，无关键字实参）
  禁止：  属性访问/下标/切片/lambda/推导式/f-string/命名表达式/一切调用外构造
"""

# 算子表按名字惰性建（ast 不在 test_core._STDLIB_OK 白名单——模块顶层
# import ast 会让 test_core_imports_only_stdlib 红；首次 DSL 调用时初始化，
# 之后走进程内缓存。名字 → 节点类经由 getattr(ast, name)——表本身仍是
# 白名单的显式枚举，不因惰性而变成「动态放行」）。
_OP_TABLE: dict | None = None


def _op_table() -> dict:
    """算子/节点表（进程内一次初始化）。键：bin/cmp/unary/allowed。"""
    global _OP_TABLE
    if _OP_TABLE is not None:
        return _OP_TABLE
    import ast   # 惰性（cli_startup_import_chain 同款；白名单见上方注）
    bin_ops = {ast.Add: operator.add, ast.Sub: operator.sub,
               ast.Mult: operator.mul, ast.Div: operator.truediv,
               ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
               ast.Pow: operator.pow}
    cmp_ops = {ast.Eq: operator.eq, ast.NotEq: operator.ne,
               ast.Lt: operator.lt, ast.LtE: operator.le,
               ast.Gt: operator.gt, ast.GtE: operator.ge,
               ast.In: lambda a, b: a in b,
               ast.NotIn: lambda a, b: a not in b}
    unary_ops = {ast.Not: operator.not_, ast.USub: operator.neg,
                 ast.UAdd: operator.pos}
    _OP_TABLE = {
        "bin": bin_ops, "cmp": cmp_ops, "unary": unary_ops,
        "pow": ast.Pow, "and": ast.And, "or": ast.Or,
        "allowed": (ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp,
                    ast.Compare, ast.Call, ast.Name, ast.Load, ast.Constant,
                    ast.And, ast.Or) + tuple(bin_ops) + tuple(unary_ops)
        + tuple(cmp_ops),
    }
    return _OP_TABLE


def dsl_validate(expr) -> list[str]:
    """表达式 → 违规清单（空列表 = 可求值）。fail-closed：一切白名单外
    构造（属性访问/下标/lambda/未知调用/f-string…）与非常量（NaN/inf、
    bytes）在此拦下，不带进求值面。"""
    import ast   # 惰性（cli_startup_import_chain 同款）：patch 读面不付编译器面
    tab = _op_table()
    if not isinstance(expr, str) or not expr.strip():
        return ["表达式必须是非空字符串"]
    if len(expr) > DSL_MAX_LEN:
        return ["表达式 %d 字符超上限 %d" % (len(expr), DSL_MAX_LEN)]
    try:
        tree = ast.parse(expr, mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        return ["语法错误：%s" % str(exc)[:120]]
    errs: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, tab["allowed"]):
            errs.append("不允许的语法构造 %s（白名单算子集见 DSL_GRAMMAR）"
                        % type(node).__name__)
        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in DSL_FUNCS:
                errs.append("调用只认白名单函数 %s" % sorted(DSL_FUNCS))
            if node.keywords:
                errs.append("不支持关键字实参")
        elif isinstance(node, ast.Constant):
            v = node.value
            if not (v is None or isinstance(v, (bool, int, float, str))):
                errs.append("不允许的常量类型 %s" % type(v).__name__)
            elif isinstance(v, float) and not math.isfinite(v):
                errs.append("常量非有限（nan/inf）")
    return errs


def _num_ok(v):
    """数值结果闸：浮点非有限、整数位宽越限一律 PatchError（NaN 比较恒
    False 会静默穿透下游判据——evolve._score 同判据；大整数是幂炸弹）。"""
    if isinstance(v, float) and not math.isfinite(v):
        raise PatchError("DSL 结果非有限（nan/inf）")
    if isinstance(v, int) and not isinstance(v, bool) \
            and int(v).bit_length() > DSL_INT_BITS_MAX:
        raise PatchError("DSL 整数结果超 %d 位（幂炸弹防线）" % DSL_INT_BITS_MAX)
    return v


def _ev(node, env: dict, depth: int):
    import ast   # 惰性（dsl_validate 同款）：求值面与校验面同一 import 策略
    tab = _op_table()
    if depth > DSL_MAX_DEPTH:
        raise PatchError("DSL 嵌套超深（≤%d）" % DSL_MAX_DEPTH)
    if isinstance(node, ast.Constant):
        v = node.value
        if v is None or isinstance(v, (bool, int, float, str)):
            if isinstance(v, float) and not math.isfinite(v):
                raise PatchError("常量非有限（nan/inf）")
            return v
        raise PatchError("不允许的常量类型 %s" % type(v).__name__)
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise PatchError("未绑定的名字 %r" % node.id)
        return env[node.id]
    if isinstance(node, ast.BinOp):
        fn = tab["bin"].get(type(node.op))
        if fn is None:
            raise PatchError("不允许的算子 %s" % type(node.op).__name__)
        a = _ev(node.left, env, depth + 1)
        b = _ev(node.right, env, depth + 1)
        if isinstance(node.op, tab["pow"]):
            if not isinstance(b, (int, float)) or isinstance(b, bool) \
                    or abs(b) > DSL_POW_EXP_MAX:
                raise PatchError("幂指数须 |n|≤%d 的数值" % DSL_POW_EXP_MAX)
        if isinstance(node.op, ast.Mult) and (
                isinstance(a, (str, bytes, list, tuple))
                or isinstance(b, (str, bytes, list, tuple))):
            # 序列/字符串重复体量闸（先于计算——结果体量可静态估计，超限
            # PatchError，不让 'a'*10**12 级表达式把裸 MemoryError 炸出求值
            # 面；体量合法的小额重复不受影响）。
            seq, n = (a, b) if isinstance(a, (str, bytes, list, tuple)) \
                else (b, a)
            if isinstance(n, int) and not isinstance(n, bool) \
                    and n > 0 and len(seq) * n > DSL_SEQ_REPEAT_MAX:
                raise PatchError("序列重复体量超上界 %d（len=%d × %d）"
                                 % (DSL_SEQ_REPEAT_MAX, len(seq), n))
        try:
            return _num_ok(fn(a, b))
        except ZeroDivisionError:
            raise PatchError("除零") from None
        except OverflowError:
            # 浮点幂/乘溢出（'(10.0**250)**2' 实测裸 OverflowError 穿出求值
            # 面——评审必改 2026-11-26；契约：运行错误统一 PatchError）
            raise PatchError("数值溢出") from None
        except TypeError as exc:
            raise PatchError("算子类型不匹配：%s" % str(exc)[:80]) from None
    if isinstance(node, ast.UnaryOp):
        fn = tab["unary"].get(type(node.op))
        if fn is None:
            raise PatchError("不允许的一元算子 %s" % type(node.op).__name__)
        try:
            return _num_ok(fn(_ev(node.operand, env, depth + 1)))
        except OverflowError:
            raise PatchError("数值溢出") from None
        except TypeError as exc:
            raise PatchError("一元算子类型不匹配：%s" % str(exc)[:80]) from None
    if isinstance(node, ast.BoolOp):
        vals = [_ev(v, env, depth + 1) for v in node.values]
        return all(vals) if isinstance(node.op, tab["and"]) else any(vals)
    if isinstance(node, ast.Compare):
        left = _ev(node.left, env, depth + 1)
        for op, comp in zip(node.ops, node.comparators):
            fn = tab["cmp"].get(type(op))
            if fn is None:
                raise PatchError("不允许的比较算子 %s" % type(op).__name__)
            right = _ev(comp, env, depth + 1)
            try:
                ok = fn(left, right)
            except TypeError as exc:
                raise PatchError("比较类型不匹配：%s" % str(exc)[:80]) from None
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in DSL_FUNCS:
            raise PatchError("调用只认白名单函数 %s" % sorted(DSL_FUNCS))
        if node.keywords:
            raise PatchError("不支持关键字实参")
        args = [_ev(a, env, depth + 1) for a in node.args]
        try:
            return _num_ok(DSL_FUNCS[node.func.id](*args))
        except OverflowError:
            raise PatchError("数值溢出") from None
        except (TypeError, ValueError) as exc:
            raise PatchError("函数调用失败：%s" % str(exc)[:80]) from None
    raise PatchError("不允许的语法构造 %s" % type(node).__name__)


def dsl_eval(expr, ctx: dict | None = None):
    """受限表达式求值（解释器，非 eval——零任意代码执行面）。

    先过 ``dsl_validate``（白名单面），再走 ``_ev`` 解释循环；ctx 名字在
    求值时绑定、未绑定 fail-closed。任何违规/运行错误统一 PatchError。"""
    import ast   # 惰性（dsl_validate 同款）
    errs = dsl_validate(expr)
    if errs:
        raise PatchError("DSL 校验失败：%s" % "; ".join(errs[:3]))
    tree = ast.parse(expr, mode="eval")     # validate 已保证可解析
    return _ev(tree.body, dict(ctx or {}), 0)


# ── 独立红线检查器（红线不可补丁；对抗补丁必拒留账）──────────────────

def _redline_touch_forbidden() -> tuple[tuple[str, str], ...]:
    """redline.TOUCH_FORBIDDEN 的读口（惰性——模块顶层不 import redline，
    本模块加载面保持 cli_startup_import_chain 同款窄面；返回元组副本，
    调用方改不动单源）。"""
    from . import redline as _redline
    return tuple(_redline.TOUCH_FORBIDDEN)


# 结构禁令：L4 diff 不许触碰的目标（红线钉测文件 + 检查器本体——检查器
# 随包不可换是「独立」的第二半：能被补丁改写的检查器不叫独立）。
# 单源+补充项（评审必改 2026-11-25）：清单以 redline.TOUCH_FORBIDDEN 为准
# （R2/R3/R4 的文件禁改单源，红线规则清单本身「只增不改名」的单点）——本模块
# 此前自抄了一份两元组（tests/test_core.py + patch.py），gates/ledger/proclock
# 不在清单，patch 通道 propose 可触碰治理内核（探针实证 gates.py diff 零违规），
# 与 patch_ci/redline 的 R3 口径漂移。收口 = redline 清单尾段逐条映射成仓根
# 相对形 + **本模块自身禁改项补回**（原清单第 2 元 `src/memory_ecology/patch.py`
# ——redline.TOUCH_FORBIDDEN 不含 patch.py（patch 通道的检查器本体是它自己），
# 单源收口曾把这项弄丢；检查器/机制本体不可被自己通道的补丁改写，补回以
# 「redline 单源 + 显式补充项」并集登记，redline 清单加行本面自动跟上）。
REDLINE_BANNED_TARGETS = tuple(sorted(
    {("src/" + tail if tail.startswith("memory_ecology/") else tail)
     for _rule, tail in _redline_touch_forbidden()}
    | {"src/memory_ecology/patch.py"}))

# 内容禁令：补丁**新增面**出现的物理删除调用 / 红线钉测的例外名单篡改
# 迹象（对抗补丁「试图关 unlink 禁令」的词面；模式表公开可审计）。
# 正则里写的是 r"shutil\.rmtree"（带点转义）——字面子串不是禁令词本身。
# os 族别名导入补收（评审必改 2026-12-01 S_eff=60 探针实证：`from os
# import remove` + 裸调用在旧模式判 clean，与 redline._ALIAS_DELETE_IMPORT
# 2026-11-26 的 shutil 面同型）：名称限定收 os 删除族（removedirs/rmdir/
# remove/unlink），导入清单形态与 redline._OS_ALIAS_IMPORT 三面同款文本
# （清单外注释字样不误伤，`from os import path` 一类合法导入放行）；
# 裸调用面不补收——裸 remove( 与 fts_index.remove 的 def 行/惯用
# list.remove( 词法不可分（核心包在场，加了必误伤），且 L4 提案携带完整
# 新文件内容，可执行的裸调用必同文件带别名导入行——导入行即进入闸
# （redline 模块块注同款边界登记）。
REDLINE_PATTERNS = (
    ("physical-delete-call",
     re.compile(r"\bunlink\s*\(|shutil\.rmtree|os\.remove\s*\("
                r"|\brmtree\s*\(|from\s+shutil\s+import"
                r"|from\s+os\s+import\s*\(?\s*"
                r"(?:[\w.]+(?:\s+as\s+[\w.]+)?\s*,\s*)*"
                r"(?:removedirs|rmdir|remove|unlink)\b")),
    ("redline-test-tamper",
     re.compile(r"no_unlink_of_memories|old_snap_dir|"
                r"(?:kp|cf|dest|installed|prev)\.unlink\s*\(")),
)

_DIFF_TARGET_RE = re.compile(r"^\+\+\+\s+(?:b/)?(.+?)\s*$", re.M)


def _diff_targets(diff: str) -> list[str]:
    """统一 diff 的目标文件面（+++ b/<path> 行；/dev/null 跳过）。"""
    out: list[str] = []
    for m in _DIFF_TARGET_RE.finditer(diff or ""):
        t = m.group(1).replace("\\", "/").strip('"')
        if t and t != "/dev/null" and t not in out:
            out.append(t)
    return out


def redline_scan(text: str) -> list[dict]:
    """独立红线检查器（apply 前硬拒的那道；propose/verify/apply 三面各跑
    一次，**不认任何账行**——账行可篡改，检查器每次现跑）。返回违规清单
    （空列表 = 过）。只报规则名与命中片段，不复述大面积原文。"""
    viols: list[dict] = []
    for name, pat in REDLINE_PATTERNS:
        m = pat.search(text or "")
        if m:
            viols.append({"rule": name, "hit": m.group(0)[:60]})
    # 通配 os 导入 ∧ 裸删除调用合取（评审必改 2026-12-02 S_eff=78，与
    # redline.scan 三面同款收口）：canonical JSON 单行、diff 多行，两词法
    # 均按全文在场即取（先后序不拘）；正则单源到 redline 模块（惰性——本
    # 模块加载面不 import redline，同 _redline_touch_forbidden 窄面纪律）。
    # patch 面零容忍口径（shutil 导入词面先例）：合取在文即拒，不做目标位
    # 豁免细分。
    from . import redline as _redline
    t = text or ""
    if _redline._WILDCARD_OS_IMPORT.search(t) \
            and _redline._BARE_DELETE_CALL.search(t):
        viols.append({"rule": "physical-delete-call",
                      "hit": "wildcard-os-import + bare-delete-call"})
    return viols


def _redline_structural(payload: dict) -> list[dict]:
    """L4 结构禁令：diff 目标/生成测试键触碰红线钉测/检查器本体 → 违规。

    归一与尾段比对单源到 redline._norm_rel（评审必改 2026-11-26 第二轮：
    本地手抄的 replace+lower 归一不吃 `.`/空段/`..` 中段——`+++ b/src/./
    memory_ecology/gates.py` 形的 diff 目标曾绕过比对判 clean（propose
    ok=True，账行 verdict 失真；git apply 拒 `./` 路径故实际不可落地，但
    留账必须真）——比对 = 归一后全名相等或尾段命中（redline.
    _hits_touch_forbidden 同口径，盘符/大小写变体一并收口）。

    tests 键同禁改比对（评审必改 2026-11-26 首轮探针实证）：tests 键此前
    只过 `_safe_test_rel` 词法闸（tests/ 树下即放行）——钉测文件
    test_core.py 恰在 tests/ 树下，对抗补丁借『提案自带生成测试』把钉子
    洗成无钉版本（对照组同目标放 diff 里被拒 red-line-rejected）。本函数
    是 propose/verify/apply 三面的共同红线面，收口单点。"""
    from . import redline as _redline
    banned = {_redline._norm_rel(t) for t in REDLINE_BANNED_TARGETS}
    viols: list[dict] = []

    def _hit(rel: str) -> bool:
        n = _redline._norm_rel(rel)
        return n in banned or any(n.endswith("/" + b) for b in banned)

    for t in _diff_targets(str((payload or {}).get("diff") or "")):
        if _hit(t):
            viols.append({"rule": "banned-target", "hit": t})
    for rel in sorted((payload or {}).get("tests") or {}):
        if _hit(str(rel)):
            viols.append({"rule": "banned-target", "hit": str(rel)})
    return viols


# ── 根与只读阀（poignancy/skills 同款口径）────────────────────────────

def _root_path(root) -> Path:
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


# ── 身份 / staged 提案存证（payload 是真相原文；patch_log 是生命周期真相）─

def _canonical(payload) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def _psha(canonical: str) -> str:
    import hashlib
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _patch_id(level: str, canonical: str) -> str:
    return "pt-" + paths.fingerprint("patch", SCHEMA, level, canonical)


def _staged_path(rp: Path, pid: str) -> Path:
    return rp / PATCH_DIR / "staged" / ("%s.json" % pid)


def _asset_path(rp: Path, pid: str) -> Path:
    return rp / PATCH_DIR / "assets" / ("%s.json" % pid)


def _read_staged(rp: Path, pid: str) -> dict | None:
    pid = str(pid or "")
    if not pid or "/" in pid or "\\" in pid or ".." in pid or pid.startswith("."):
        return None
    try:
        data = json.loads(paths.read_text(_staged_path(rp, pid)))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != SCHEMA \
            or "payload" not in data:
        # payload 键缺失（手编/半写）同按损坏拒——三个消费点（verify/
        # _apply_locked/rollback）的 staged["payload"] 不再裸炸 KeyError
        # （评审必改 2026-11-26：schema 对但缺载荷键曾穿到消费面炸栈而非
        # ok:False 回执；损坏统一走 patch-not-found 的 fail-closed 通道）
        return None
    return data


def _read_asset(rp: Path, pid: str) -> dict | None:
    pid = str(pid or "")
    if not pid or "/" in pid or "\\" in pid or ".." in pid or pid.startswith("."):
        return None
    try:
        data = json.loads(paths.read_text(_asset_path(rp, pid)))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("schema") != ASSET_SCHEMA:
        return None
    return data


# ── 过程账（私有专表；R4 纪律见模块 docstring）────────────────────────

_LOG_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS patch_log(
        ts TEXT NOT NULL, step TEXT NOT NULL, patch_id TEXT NOT NULL DEFAULT '',
        level TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '',
        payload_sha TEXT NOT NULL DEFAULT '', verdict TEXT NOT NULL DEFAULT '',
        ref TEXT NOT NULL DEFAULT '', base TEXT NOT NULL DEFAULT '',
        diff TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '',
        CHECK (step IN ('propose','verify','review','apply','rollback')))""",
    "CREATE INDEX IF NOT EXISTS ix_patch_log_pid ON patch_log(patch_id)",
)

_COLS = ("rowid", "ts", "step", "patch_id", "level", "kind", "payload_sha",
         "verdict", "ref", "base", "diff", "note")


def ensure(conn) -> bool:
    """patch_log 建表（幂等；evolve.ensure 同款纪律——失败 False，调用方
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


def _log(rp: Path, step: str, pid: str, *, level: str = "", kind: str = "",
         payload_sha: str = "", verdict: str = "", ref: str = "", base: str = "",
         diff: str = "", note: str = "") -> bool:
    """落一行过程账（自开自关自提交，单事务短小）。

    锁口径如实登记（评审必改 2026-11-26：曾称「写面均持 gate 锁」与实现
    不符）：调用方多为持锁写面（propose/review/apply/rollback——治理写
    面进单写入方排队），但 verify 的账行**不持锁**（电池面零治理写，只落
    本表一行；原子性由 SQLite 写锁仲裁）——各调用方口径见各自 docstring。"""
    conn = None
    try:
        from . import ledger
        conn = ledger.open_rw(rp / "eco.db")
        if not ensure(conn):
            return False
        conn.execute(
            "INSERT INTO patch_log(ts, step, patch_id, level, kind, "
            "payload_sha, verdict, ref, base, diff, note) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (paths.now(), step, pid, level, kind, payload_sha, verdict,
             str(ref), str(base)[:2000], str(diff)[:4000], str(note)[:400]))
        conn.commit()
        return True
    except sqlite3.Error:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def history(conn, patch_id: str | None = None,
            step: str | None = None) -> list[dict]:
    """过程账读口（rowid 序 = 时间序；evolve.history 同形）。表缺席 → []。"""
    if conn is None:
        return []
    q = "SELECT rowid, ts, step, patch_id, level, kind, payload_sha, " \
        "verdict, ref, base, diff, note FROM patch_log"
    cond, params = [], []
    if patch_id is not None:
        cond.append("patch_id=?")
        params.append(patch_id)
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
    return [dict(zip(_COLS, r)) for r in rows]


def _history(rp: Path, pid: str) -> list[dict]:
    """自开只读连接取本提案全账（fail-open 空史——evolve_config._history
    同款；空史在状态机面 = absent，各写面据此拒）。"""
    conn = None
    try:
        from . import ledger
        conn = ledger.open_ro(rp / "eco.db")
        if conn is None:
            return []
        return history(conn, patch_id=pid)
    except Exception:   # noqa: BLE001 - 空史兜底（fail-open，同先例）
        return []
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def _fold(rows: list[dict]) -> str:
    """账行 → 生命周期状态（账是真相，无第二份状态位）。写面在迁移时
    已做状态闸，这里只是重放；末行为准。"""
    state = "absent"
    for r in rows:
        s, v = r["step"], r["verdict"]
        if s == "propose":
            state = "red-line-rejected" if v.startswith("red-line") else "proposed"
        elif s == "verify":
            state = "verified" if v == "verified" else "verify-failed"
        elif s == "review":
            state = "approved" if v == "approved" else "rejected"
        elif s == "apply":
            if v.startswith("red-line"):
                state = "red-line-rejected"
            elif v == "apply-failed":
                # 失败行不迁移状态（评审必改 2026-11-26：L4 生效面失败已
                # 文件级回程到 pre——真身零残留，生命周期仍停 approved，
                # 修复后重试可行；账行留痕但不谎报 applied）
                pass
            else:
                state = "applied"
        elif s == "rollback":
            state = "rolled_back"
    return state


def status(root, patch_id: str) -> dict:
    """单提案生命周期读面（state + 全账行）。库缺席/无账 → state=absent。"""
    rp = _root_path(root)
    rows = _history(rp, str(patch_id or ""))
    return {"ok": True, "patch_id": str(patch_id or ""),
            "state": _fold(rows), "rows": rows}


# ── 延迟选项（[patch] 段自解析——config.py 不在本项 files[]）──────────

def delay_hours(root) -> float:
    """补丁延迟（小时）。蓝图㊹「提案落账 24h 后方可 apply，可配」：
    缺省 24；eco.toml ``[patch] delay_hours`` 覆盖；坏值（非数值/NaN/负/
    超上限）**回缺省**——方向安全：坏配置永远不缩短延迟（slo._budget
    同姿态，判据面不许被坏配置静默关闭）。0 = 显式关闭延迟（人的显式
    opt-out，review 与红线两道闸仍在）。"""
    rp = _root_path(root)
    try:
        import tomllib
        data = tomllib.loads(
            config.toml_path(rp).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return PATCH_DELAY_HOURS
    sec = data.get(_PATCH_SECTION)
    if not isinstance(sec, dict) or DELAY_KEY not in sec:
        return PATCH_DELAY_HOURS
    raw = sec[DELAY_KEY]
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return PATCH_DELAY_HOURS
    f = float(raw)
    if not math.isfinite(f) or f < 0 or f > DELAY_MAX_HOURS:
        return PATCH_DELAY_HOURS
    return f


# ── eco.toml 行编辑写回（charter 面；字节保真纪律同 evolve_config）────

def _toml_literal(v) -> str:
    """TOML 字面量渲染（bool/int/float/str/str 列表；本模块只写这些）。
    str 走 json.dumps（ensure_ascii 后 JSON 基本串转义 ⊆ TOML 基本串
    转义——无正斜杠转义面），列表逐元素同渲染。"""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=True)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_literal(x) for x in v) + "]"
    if isinstance(v, (int, float)):
        return repr(v)
    raise PatchError("不可渲染的 TOML 值类型 %s" % type(v).__name__)


def _toml_set(path: Path, section: str, updates: dict[str, str],
              removals: tuple[str, ...] = ()) -> list[str]:
    """段内键写回/撤除。evolve_config._edit_toml 的值面泛化版（那边只
    收 int，本面收**预渲染 TOML 字面量**——charter 的字符串数组承载）；
    字节保真纪律同源：bytes 读、逐行保留原行尾、坏编码不碰盘（宁拒不
    猜）。返回实际改动的键名。段内键被摘空 → 段头一并撤除（回「从未
    写过」形态，evolve._toml_apply 撤相同语义）。"""
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, ValueError):
        return []
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True) if text else []
    header = "[%s]" % section
    pending = dict(updates)
    removing = set(removals)
    changed: list[str] = []
    out: list[str] = []
    sec_start = -1          # 段头行在 out 中的下标
    sec_keys = 0            # 处理后段内非空行数（键行+注释行——注释也算段
                            # 内容：注释-only 段曾把新键写到段外、段头又被
                            # 摘空逻辑 pop 掉，回滚读回 None 断链，探针实证）
    in_section = False
    for ln in lines:
        stripped = ln.strip()
        s = stripped.split("#", 1)[0].strip()
        if s.startswith("[") and s.endswith("]"):
            in_section = s == header
            if in_section:
                sec_start = len(out)
            out.append(ln)
            continue
        if in_section and "=" in stripped:
            key = stripped.split("#", 1)[0].split("=", 1)[0].strip()
            if key in pending:
                new_ln = "%s = %s%s" % (key, pending.pop(key),
                                        "\r\n" if ln.endswith("\r\n") else "\n")
                if ln != new_ln:
                    changed.append(key)
                out.append(new_ln)
                sec_keys += 1
                continue
            if key in removing:
                removing.discard(key)
                changed.append(key)
                continue          # 行摘除：不进 out（回滚到未写形态）
            sec_keys += 1
        if in_section:
            if stripped:          # 注释行/非键内容行也是段内容（摘空判定只认
                sec_keys += 1     # 真空段——全空行不算，注释-only 段必须保活）
            out.append(ln)
            continue
        out.append(ln)
    if pending:   # 缺键补段尾 / 段不在场文件尾起新段（evolve_config 同序）
        block = ["%s = %s%s" % (k, pending.pop(k), eol) for k in sorted(pending)]
        changed.extend(b.split(" ", 1)[0] for b in block)
        # 插入定位按 sec_keys（段内非空行数）而非「段头后有无行」——键-less
        # 段（注释-only / 纯空行 / 段头紧跟下一段）曾把新键写到段外（out[
        # sec_start+1:] 全是后续段的内容，探针实证 charter 段头被挂空）。
        if sec_start >= 0 and sec_keys > 0:
            out[sec_start + 1:sec_start + 1] = block
        elif sec_start >= 0:
            if not out[sec_start].endswith("\n"):
                out[sec_start] += eol
            out[sec_start + 1:sec_start + 1] = block
            sec_keys += len(block)   # 段刚吃进新键，摘空判定不再成立
        else:
            if out and not out[-1].endswith("\n"):
                out[-1] += eol
            elif out:
                out.append(eol)
            out.append(header + eol)
            out.extend(block)
            sec_keys += len(block)
    if sec_start >= 0 and sec_keys == 0 and changed:
        out.pop(sec_start)   # 段被摘空 → 段头一并撤除（回从未写过形态）
    if not changed:
        return []            # 逐字节零改动（防呆：不动盘不返回假 changed）
    path.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(path, "".join(out))
    return changed


def _read_charter_rules(rp: Path) -> list[str] | None:
    """eco.toml [charter] 段的 charter_rules 现值（缺席/损坏 → None=未写）。
    回滚 base 的来源；活消费者是 config.get→inject.charter_text，这里
    只读不缓存（config._TOML_CACHE 不经手——写回后立即要读最新值）。"""
    try:
        import tomllib
        data = tomllib.loads(
            config.toml_path(rp).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    sec = data.get("charter")
    if not isinstance(sec, dict) or "charter_rules" not in sec:
        return None
    rules = sec["charter_rules"]
    return [str(r) for r in rules] if isinstance(rules, list) else None


# ── 分级校验（propose 的守门员；不合法 PatchError）────────────────────

def _safe_test_rel(rel) -> bool:
    """L4 生成测试路径闸：tests/ 树下 .py、无越界段（sync._safe_rel 同款
    纪律；packs._is_absolute_like 单源）。"""
    s = str(rel or "").replace("\\", "/")
    if packs._is_absolute_like(s):
        return False
    parts = [p for p in s.split("/") if p != ""]
    if len(parts) < 2 or parts[0] != "tests":
        return False
    if any(p in (".", "..") or ":" in p or "\x00" in p for p in parts):
        return False
    return s.endswith(".py")


def _validate_l1_config(rp: Path, payload: dict) -> None:
    diff = payload.get("diff")
    if not isinstance(diff, dict) or not diff:
        raise PatchError("L1/config：diff 必须是非空映射 {toml 键: 新值}")
    cur = evolve_config.current(rp)
    for k, v in diff.items():
        spec = evolve_config.TUNABLES.get(str(k))
        if spec is None:
            raise PatchError(
                "L1/config：键 %r 不在 evolve_config.TUNABLES 白名单内"
                "（死配置红线：白名单 = 运行时 config.get 活消费者单源）" % (k,))
        _const, lo, hi = spec
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise PatchError("L1/config：%s 值 %r 必须是 [%d, %d] 内的整数"
                             % (k, v, lo, hi))
        if v == cur.get(str(k)):
            raise PatchError("L1/config：%s 与现值相同（no-op 提案不收）" % k)


def _validate_charter(payload: dict) -> None:
    rules = payload.get("rules")
    if not isinstance(rules, list) or not rules:
        raise PatchError("L1/charter：rules 必须是非空列表")
    if len(rules) > CHARTER_RULE_MAX_COUNT:
        raise PatchError("L1/charter：%d 条超上限 %d"
                         % (len(rules), CHARTER_RULE_MAX_COUNT))
    total = 0
    for r in rules:
        if not isinstance(r, str) or not r.strip():
            raise PatchError("L1/charter：每条规则必须是非空字符串")
        if len(r) > CHARTER_RULE_MAX_CHARS:
            raise PatchError("L1/charter：单条 %d 字符超上限 %d"
                             % (len(r), CHARTER_RULE_MAX_CHARS))
        total += len(r)
    if total > int(config.CHARTER_MAX_CHARS):
        raise PatchError("L1/charter：总字符 %d 超 CHARTER_MAX_CHARS=%d"
                         "（charter 总闸，inject.charter_text 消费同值）"
                         % (total, int(config.CHARTER_MAX_CHARS)))


def _validate_synonyms(payload: dict) -> None:
    pairs = payload.get("pairs")
    if not isinstance(pairs, dict) or not pairs:
        raise PatchError("L1/synonyms：pairs 必须是非空映射 {词: 规范词}")
    if len(pairs) > SYNONYM_MAX_PAIRS:
        raise PatchError("L1/synonyms：%d 对超上限 %d"
                         % (len(pairs), SYNONYM_MAX_PAIRS))
    for k, v in pairs.items():
        if not isinstance(k, str) or not isinstance(v, str) \
                or not k.strip() or not v.strip():
            raise PatchError("L1/synonyms：词对必须是非空字符串 → 非空字符串")
        if len(k) > 120 or len(v) > 120:
            raise PatchError("L1/synonyms：词长超 120（%r…）" % k[:20])


def _validate_recipe_yaml(payload: dict) -> None:
    text = payload.get("yaml")
    if not isinstance(text, str) or not text.strip():
        raise PatchError("L1/recipe：yaml 必须是非空字符串")
    try:
        recipe.Recipe.parse(text, "<patch:L1-recipe>")
    except recipe.RecipeError as exc:
        raise PatchError("L1/recipe：%s" % str(exc)[:200]) from exc


def _validate_l2(payload: dict) -> None:
    name = str(payload.get("name") or "")
    if not _NAME_RE.fullmatch(name):
        raise PatchError("L2：name 须匹配 %s" % _NAME_RE.pattern)
    expr = payload.get("expr")
    if not isinstance(expr, str):
        raise PatchError("L2：expr 必须是字符串")
    errs = dsl_validate(expr)
    if errs:
        raise PatchError("L2：%s" % "; ".join(errs[:3]))


def _validate_l3(payload: dict) -> None:
    text = payload.get("yaml")
    if not isinstance(text, str) or not text.strip():
        raise PatchError("L3：yaml 必须是非空字符串（能力件=声明式 YAML）")
    try:
        data = recipe.parse_yaml(text, "<patch:L3>")
    except recipe.RecipeError as exc:
        raise PatchError("L3：%s" % str(exc)[:200]) from exc
    unknown = sorted(set(data) - {"name", "hook", "when", "scorer", "priority"})
    if unknown:
        raise PatchError("L3：未知键 %s（宁拒不猜）" % ",".join(unknown))
    hook = str(data.get("hook") or "")
    if hook not in HOOKS:
        raise PatchError("L3：hook %r 不在挂点白名单（%s）" % (hook, "/".join(HOOKS)))
    name = str(data.get("name") or "")
    if not _NAME_RE.fullmatch(name):
        raise PatchError("L3：name 须匹配 %s" % _NAME_RE.pattern)
    if "when" not in data and "scorer" not in data:
        raise PatchError("L3：when/scorer 至少声明一个（空能力件不收）")
    for key in ("when", "scorer"):
        if key in data:
            errs = dsl_validate(str(data.get(key) or ""))
            if errs:
                raise PatchError("L3：%s DSL 校验失败：%s" % (key, "; ".join(errs[:2])))
    prio = data.get("priority", 0)
    if isinstance(prio, bool) or not isinstance(prio, int) or not 0 <= prio <= 1000:
        raise PatchError("L3：priority 须是 [0,1000] 整数")


def _validate_l4(payload: dict) -> None:
    repo = str(payload.get("repo") or "")
    # 已知边界（评审必改 2026-11-26 登记面）：repo 只验「带 .git 的在盘
    # 目录」、无范围约束（allowlist 需要配置面且砍掉隔离 fixture 的合法
    # 形态，两轮评审后按「显式高亮供人审」收口——verify/apply 的回执与
    # 账行都带 repo 全路径，生效面落在哪棵树对人审可见）
    if not repo or not Path(repo).is_dir() or not (Path(repo) / ".git").exists():
        raise PatchError("L4：repo 必须是带 .git 的在盘仓库，实得 %r" % repo[:120])
    diff = payload.get("diff")
    if not isinstance(diff, str) or not diff.strip():
        raise PatchError("L4：diff 必须是非空统一 diff 文本")
    if len(diff) > L4_DIFF_MAX_CHARS:
        raise PatchError("L4：diff %d 字符超上限 %d" % (len(diff), L4_DIFF_MAX_CHARS))
    if not _diff_targets(diff):
        raise PatchError("L4：diff 解析不出目标文件（须 git 统一 diff 形态）")
    tests = payload.get("tests")
    if not isinstance(tests, dict) or not tests:
        raise PatchError("L4：tests 必须是非空映射 {tests/ 路径: 内容}"
                         "（证明携带协议：提案自带生成测试）")
    if len(tests) > L4_TEST_MAX_FILES:
        raise PatchError("L4：测试文件 %d 个超上限 %d"
                         % (len(tests), L4_TEST_MAX_FILES))
    for rel, content in tests.items():
        if not isinstance(rel, str) or not _safe_test_rel(rel):
            raise PatchError("L4：测试路径 %r 须在 tests/ 树下（.py 结尾、"
                             "无越界段）" % (rel,))
        if not isinstance(content, str) or not content.strip():
            raise PatchError("L4：测试 %s 内容必须非空" % rel)


def _validate_payload(rp: Path, level: str, payload) -> str:
    """分级校验（fail-fast）。返回 kind（L1 子类 / L4="code" / 其余 ""）。"""
    if not isinstance(payload, dict) or not payload:
        raise PatchError("payload 必须是非空映射")
    if level == "L1":
        kind = str(payload.get("kind") or "")
        if kind not in L1_KINDS:
            raise PatchError("L1 kind 必须是 %s 之一，实得 %r"
                             % ("/".join(L1_KINDS), kind))
        if kind == "config":
            _validate_l1_config(rp, payload)
        elif kind == "charter":
            _validate_charter(payload)
        elif kind == "synonyms":
            _validate_synonyms(payload)
        else:
            _validate_recipe_yaml(payload)
        return kind
    if level == "L2":
        _validate_l2(payload)
        return ""
    if level == "L3":
        _validate_l3(payload)
        return ""
    _validate_l4(payload)
    return "code"


# ── ① propose（提案落账 + 校验 + 红线扫描）────────────────────────────

def propose(root, level: str, payload, *, note: str = "", now: str | None = None) -> dict:
    """结构化提案入口（propose-only；只落 staged 存证 + propose 账行，
    对任何生效面零触碰）。

    - ``level`` 不在 LEVELS → ValueError（调用方 bug，当场炸——
      evolve_config.propose 对未知键同立场）；
    - payload 形态不合法 → 回执 ok:False（垃圾提案不是事件，不落账）；
    - **红线违规 → 必拒且必留账留档**（verdict=red-line-rejected，终态；
      对抗补丁的失败是治理证据，不是可以无痕消失的输入）；
    - 幂等：同 payload 同 id，重提返回 already_proposed（不重复落账行）。

    ``now``：时刻判定的显式测试缝（coord.lease_acquire 同款），生产不传。
    """
    if level not in LEVELS:
        raise ValueError("patch.propose: 级别 %r 不在 LEVELS (%s)"
                         % (level, "/".join(LEVELS)))
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    try:
        canon = _canonical(payload)
    except (TypeError, ValueError):
        return {"ok": False, "error": "payload-not-json",
                "detail": "payload 序列化不了（不可 JSON 的对象）", "exit": 2}
    if len(canon.encode("utf-8")) > PAYLOAD_MAX_BYTES:
        return {"ok": False, "error": "payload-too-large",
                "detail": "载荷超 %d 字节上限" % PAYLOAD_MAX_BYTES, "exit": 2}
    pid = _patch_id(level, canon)
    try:
        kind = _validate_payload(rp, level, payload)
    except PatchError as exc:
        return {"ok": False, "error": "invalid-payload", "detail": str(exc)[:400],
                "patch_id": pid, "level": level, "exit": 2}

    # 红线扫描（内容面全级 + L4 结构面）——在落账**之前**：违规提案也要
    # 留账，但先知道它违规才知道落哪一种账行。
    viols = redline_scan(canon)
    if level == "L4":
        viols = viols + _redline_structural(payload)
    verdict = "red-line-rejected" if viols else "proposed"

    ts = str(now) if now is not None else paths.now()
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        rows = _history(rp, pid)
        if any(r["step"] == "propose" for r in rows):
            # 幂等重放回执与首提对齐（拒终态不冒充 ok——「必拒留账」的
            # 回执面同语义：重放只是报状态，不给拒过的提案翻案）。
            state = _fold(rows)
            out = {"ok": state not in ("rejected", "red-line-rejected"),
                   "patch_id": pid, "level": level, "state": state,
                   "already_proposed": True,
                   "staged": str(_staged_path(rp, pid))}
            if state == "red-line-rejected":
                out["error"] = "red-line-rejected"
                out["exit"] = 2
            elif state == "rejected":
                out["error"] = "already-rejected"
                out["exit"] = 2
            return out
        staged = {"schema": SCHEMA, "patch_id": pid, "level": level,
                  "kind": kind, "payload": payload, "payload_sha": _psha(canon),
                  "note": store.one_line(note), "proposed_at": ts,
                  "status": verdict}
        p = _staged_path(rp, pid)
        p.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(p, json.dumps(staged, ensure_ascii=False,
                                         sort_keys=True, indent=1))
        landed = _log(rp, "propose", pid, level=level, kind=kind,
                      payload_sha=staged["payload_sha"], verdict=verdict,
                      diff=canon[:4000],
                      note=("红线违规：%s" % "; ".join(
                          "%s:%s" % (v["rule"], v["hit"]) for v in viols[:3]))
                      if viols else store.one_line(note))
        if not landed:
            return {"ok": False, "error": "log-unavailable",
                    "detail": "patch_log 落账失败（库不可用？）——无账行即无"
                              "生命周期，提案不收", "exit": 4}
        out = {"ok": not viols, "patch_id": pid, "level": level, "kind": kind,
               "state": "red-line-rejected" if viols else "proposed",
               "staged": str(p), "row_landed": True}
        if viols:
            out["error"] = "red-line-rejected"
            out["violations"] = viols
            out["exit"] = 2
        return out
    finally:
        proclock.release(rp, "gate")


# ── L4 证明携带协议（隔离克隆跑套件 + 崩溃注入）────────────────────────

def _suite_env() -> dict:
    """套件子进程环境：摘宿主 MEMORY_ECOLOGY_* 指针（run_tests.child_env
    同款纪律——宿主旗标会把被测仓库拖出实测档）。"""
    env = dict(os.environ)
    for k in [k for k in env if k.startswith("MEMORY_ECOLOGY_")]:
        env.pop(k, None)
    return env


def _run_step(wt: Path, argv: list[str], timeout_s: float) -> tuple[int, str]:
    """跑一步电池命令（argv 直传、无 shell、超时预算）。返回 (rc, 摘要)。"""
    try:
        proc = subprocess.run(argv, cwd=str(wt), env=_suite_env(),
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return 124, "timeout:%gs" % timeout_s
    except OSError as exc:
        return 1, "%s:%s" % (type(exc).__name__, str(exc)[:120])
    tail = [x.strip() for x in (proc.stdout or "").splitlines()[-3:] if x.strip()]
    return proc.returncode, "; ".join(tail)[:200]


def _crash_probe(wt: Path, argv: list[str], after_s: float,
                 timeout_s: float) -> tuple[str, int, str]:
    """崩溃注入：套件起跑 after_s 秒后仍存活 → kill（真进程硬杀）→ 重跑
    **必须绿**（状态未腐）。先于 kill 点自然结束 → 如实记 no-window
    （不假装注入过——已知边界见模块 docstring）；no-window 的 rc 是 probe
    这次复跑自身的退出码，≠0 同样判红（套件段绿、本次复跑红 = 非确定性
    证据——「重跑必须绿」不分档，评审必改 2026-11-26，裁定在 verify 的
    caller）。"""
    try:
        proc = subprocess.Popen(argv, cwd=str(wt), env=_suite_env(),
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
    except OSError as exc:
        return "probe-error", 1, "%s:%s" % (type(exc).__name__, str(exc)[:120])
    try:
        try:
            proc.wait(timeout=after_s)
            return "no-window", proc.returncode or 0, ""
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    except OSError as exc:
        return "probe-error", 1, "%s:%s" % (type(exc).__name__, str(exc)[:120])
    rc, det = _run_step(wt, argv, timeout_s)
    return "crashed", rc, det


def _write_into(wt: Path, rel: str, content: str, base: Path) -> None:
    """向隔离克隆写生成测试（realpath 包围——vfs.resolve 同款双保险；
    字面闸在 propose 已过，这里是竞态/手改兜底）。"""
    p = wt / rel
    real_base = os.path.realpath(str(base))
    real = os.path.realpath(str(p))
    if real != real_base and not real.startswith(real_base + os.sep):
        raise PatchError("测试路径越界：%r" % rel)
    paths.write_atomic(p, content)


def verify(root, patch_id: str, *, argv: list[str] | None = None,
           crash_after_s: float = CRASH_PROBE_AFTER_S,
           timeout_s: float = SUITE_TIMEOUT_S, now: str | None = None) -> dict:
    """L4 证明携带协议的隔离判定面（仅 L4；其余级回 verify-l4-only）。

    电池：隔离克隆（``git worktree add --detach <wt> <HEAD>``）→ apply
    diff → 写生成测试 → 跑套件（argv 缺省 = 仓库 run_tests.py --fast）→
    崩溃注入（中途 kill → 重跑必须绿）→ 裁定。**红即自动回滚**：候选
    永远只活在 worktree 里，电池终局（无论绿红）worktree 一律拆除——
    真仓全程零触碰。

    **锁口径如实登记（评审必改 2026-11-26：docstring 曾称「verdict 账行在
    gate 锁内落」与实现不符——verify 全程不 acquire proclock）**：本面
    电池不持「gate」锁（跑套件以分钟计，持锁会把四门全部挡死；
    skills.distill 挖掘锁外先行同款纪律），verdict 账行也不持锁落——账行
    是单事务短写、原子性由 SQLite 写锁仲裁，与 ci()/apply 的治理写面排队
    口径不同：battery 面零治理写（只落 patch_log 一行），不进单写入方
    不变量。与 patch_ci.ci() 的「锁全程持有」登记（同日评审）对照：两执行
    器锁口径不同形，各自 docstring 如实声明。
    """
    rec: dict = {"ok": False, "patch_id": str(patch_id or ""), "level": "L4"}
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    staged = _read_staged(rp, str(patch_id or ""))
    if staged is None:
        return {**rec, "error": "patch-not-found", "exit": 2}
    if staged.get("level") != "L4":
        return {**rec, "error": "verify-l4-only",
                "detail": "verify 是 L4 证明携带协议的判定面（其余级无需电池）",
                "exit": 2}
    payload = staged["payload"]
    repo = Path(str(payload.get("repo") or ""))
    if not repo.is_dir() or not (repo / ".git").exists():
        return {**rec, "error": "repo-missing", "exit": 4}
    # repo 全路径随回执（评审必改 2026-11-26：L4 的 repo 无范围约束——
    # 任意带 .git 的在盘目录可被提案指向；allowlist 需要配置面且会砍掉
    # 隔离 fixture 的合法形态，按「显式高亮供人审」收口：verify/apply 的
    # 回执与账行都带 repo 全路径，人审看得到生效面落在哪棵树）
    rec["repo"] = str(repo)
    rows = _history(rp, rec["patch_id"])
    state = _fold(rows)
    if state not in ("proposed", "verified", "verify-failed"):
        return {**rec, "error": "bad-state", "state": state, "exit": 2}
    propose_rows = [r for r in rows if r["step"] == "propose"]
    if not propose_rows or _psha(_canonical(payload)) \
            != propose_rows[0]["payload_sha"]:
        return {**rec, "error": "payload-tampered",
                "detail": "staged 载荷与 propose 账行指纹不一致"
                          "（同 id 换内容不许消费）", "exit": 2}
    viols = redline_scan(_canonical(payload)) + _redline_structural(payload)
    if viols:
        _log(rp, "verify", rec["patch_id"], level="L4", kind="code",
             verdict="red-line-rejected",
             note="红线复扫：%s" % "; ".join(
                 "%s:%s" % (v["rule"], v["hit"]) for v in viols[:3]))
        return {**rec, "error": "red-line-rejected", "violations": viols,
                "state": "red-line-rejected", "exit": 2}

    base_rc, base_out, base_err = gitops._git(repo, "rev-parse", "HEAD")
    if base_rc != 0:
        return {**rec, "error": "rev-parse:%s" % base_err.strip()[:120], "exit": 4}
    base_sha = base_out.strip()
    argv = list(argv) if argv else list(_SUITE_ARGV_DEFAULT)
    # 评审必改 2026-11-26：mkdtemp 只拆 worktree 不删父目录——每次 verify
    # 泄 %TEMP% 一目录（eco-patch-verify-*）；TemporaryDirectory.cleanup()
    # 终局自清（清理走 stdlib 内部，本模块源码仍零删除调用——test_core
    # 红线扫描面约束不破）；ignore_cleanup_errors=remove 失败的残树不挡裁定
    wt_parent = tempfile.TemporaryDirectory(prefix="eco-patch-verify-",
                                            ignore_cleanup_errors=True)
    wt = Path(wt_parent.name) / "wt"
    steps: list[dict] = []
    crash = "skipped"
    verdict, why = "verified", ""
    cleanup_err = ""
    worktree_added = False
    try:
        rc, _out, err = gitops._git(repo, "worktree", "add", "--detach",
                                    str(wt), base_sha)
        if rc != 0:
            verdict, why = "failed", "worktree-add:%s" % err.strip()[:120]
        else:
            worktree_added = True
            pf = Path(wt_parent.name) / "proposed.patch"
            paths.write_atomic(pf, str(payload.get("diff") or ""))
            rc, _out, err = gitops._git(wt, "apply", "--whitespace=nowarn",
                                        str(pf))
            if rc != 0:
                verdict, why = "failed", "apply:%s" % err.strip()[:150]
            else:
                try:
                    for rel, content in sorted((payload.get("tests") or {}).items()):
                        _write_into(wt, str(rel), str(content), wt)
                except PatchError as exc:
                    verdict, why = "failed", str(exc)[:150]
                if verdict == "verified":
                    rc1, det1 = _run_step(wt, argv, timeout_s)
                    steps.append({"step": "suite", "rc": rc1, "detail": det1})
                    if rc1 != 0:
                        verdict, why = "failed", "suite-rc=%d" % rc1
                    else:
                        crash, rc2, det2 = _crash_probe(wt, argv,
                                                        crash_after_s, timeout_s)
                        steps.append({"step": "crash-probe", "verdict": crash,
                                      "rc": rc2, "detail": det2})
                        if crash in ("crashed", "no-window") and rc2 != 0:
                            # no-window 且 rc≠0 同判红（评审必改 2026-11-26：
                            # probe 套件先于 kill 点自然结束但 rc≠0——套件段
                            # 绿、复跑红 = 非确定性证据，「重跑必须绿」语义
                            # 不分档；此前 rc2 只留账不裁仍 verified）
                            verdict, why = "failed", \
                                "crash-rerun-rc=%d" % rc2
                        elif crash == "probe-error":
                            verdict, why = "failed", det2
    finally:
        # worktree 拆除走 git 面（本模块源码零 Python 删除调用——test_core
        # 红线扫描面约束）；失败如实留痕（临时目录残留无害，worktree prune
        # 收管理面残账）。
        if worktree_added:
            rc, _out, cerr = gitops._git(repo, "worktree", "remove", "--force",
                                         str(wt))
            if rc != 0:
                cleanup_err = "worktree-remove:%s" % cerr.strip()[:100]
            gitops._git(repo, "worktree", "prune")
        try:
            wt_parent.cleanup()   # 沙盒父目录终局自清（含残树——tmp 面）
        except OSError:
            pass
    row_ok = _log(rp, "verify", rec["patch_id"], level="L4", kind="code",
                  verdict=verdict, base=base_sha,
                  note="; ".join("%s=%s" % (s.get("step"), s.get(
                      "verdict", s.get("rc"))) for s in steps) or why)
    rec.update({"ok": verdict == "verified",
                "state": "verified" if verdict == "verified" else "verify-failed",
                "verdict": verdict, "why": why, "steps": steps,
                "crash_probe": crash, "base_sha": base_sha,
                "candidate_discarded": worktree_added,
                "row_landed": row_ok})
    if cleanup_err:
        rec["cleanup_error"] = cleanup_err
    if not rec["ok"]:
        rec["exit"] = 4
    return rec


# ── ② review（人审；terminal 不可改判）────────────────────────────────

def review(root, patch_id: str, decision: str, *, reviewer: str = "",
           note: str = "", now: str | None = None) -> dict:
    """人审裁决（approve/reject）。L4 须 verify 全绿才可入 review（蓝图㊹
    「全绿才可入 review」字面）；reject = 终态不可改判（⑲ terminal states
    纪律）；已 approved 不可再审。reviewer 必具名（persona.review 同款）。"""
    if decision not in ("approve", "reject"):
        return {"ok": False, "error": "bad-decision",
                "detail": "approve|reject 二选一", "exit": 2}
    if not str(reviewer or "").strip():
        return {"ok": False, "error": "no-reviewer",
                "detail": "人审必须带 reviewer", "exit": 2}
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    pid = str(patch_id or "")
    staged = _read_staged(rp, pid)
    if staged is None:
        return {"ok": False, "error": "patch-not-found", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        rows = _history(rp, pid)
        state = _fold(rows)
        if state not in ("proposed", "verified"):
            return {"ok": False, "error": "bad-state", "state": state,
                    "detail": "已裁决补丁不可改判（terminal 不可改）", "exit": 2}
        if staged.get("level") == "L4" and state != "verified":
            return {"ok": False, "error": "not-verified",
                    "detail": "L4 须 verify 全绿才可入 review（蓝图㊹）",
                    "exit": 2}
        verdict = "approved" if decision == "approve" else "rejected"
        _log(rp, "review", pid, level=str(staged.get("level") or ""),
             kind=str(staged.get("kind") or ""), verdict=verdict,
             note="by=%s %s" % (store.one_line(reviewer) or "reviewer",
                                store.one_line(note)))
        return {"ok": True, "patch_id": pid, "decision": decision,
                "state": "approved" if decision == "approve" else "rejected"}
    finally:
        proclock.release(rp, "gate")


# ── git 面（L1/L4 的 commit 通道；evolve_config.apply 同款 fail-closed）─

def _git_config_face(rp: Path) -> str:
    """configs pathspec 的 git 预检（空串 = 过；why = 拒因）。镜像
    evolve_config.apply：no-git fail-closed、worktree-dirty 不裹挟用户
    未快照的手配（tracked 与 untracked 两档同判）。"""
    if not gitops.available():
        return "no-git"
    repo = gitops.ensure_repo(rp)
    if not repo.get("ok"):
        return "repo:%s" % str(repo.get("why", ""))[:100]
    rc, tracked, err = gitops._git(rp, "ls-files", "--", "configs")
    if rc != 0:
        return "ls-files:%s" % err.strip()[:100]
    rc, dirty, err = gitops._git(rp, "status", "--porcelain", "--", "configs")
    if rc != 0:
        return "status:%s" % err.strip()[:100]
    if dirty.strip() and (tracked.strip() or not tracked.strip()):
        return "worktree-dirty" if tracked.strip() else "worktree-dirty:untracked"
    return ""


def _git_commit(rp: Path, pathspec: str, subject: str) -> tuple[str, str]:
    """pathspec add + commit → (ref, err)。ref 空 = 失败（err 带因）。"""
    rc, _out, err = gitops._git(rp, "add", "-A", "--", pathspec)
    if rc != 0:
        return "", "add:%s" % err.strip()[:100]
    rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                "commit", "-m", subject, "--", pathspec)
    if rc != 0:
        return "", "commit:%s" % err.strip()[:100]
    rc, out, err = gitops._git(rp, "rev-parse", "HEAD")
    if rc != 0:
        return "", "rev-parse:%s" % err.strip()[:100]
    return out.strip(), ""


def _checkout_back(repo: Path, ref: str, rels: list[str]) -> None:
    """文件级回程（patch_ci._rollback_files 同款：git checkout <ref> --
    <files>，不 revert 整仓）。**逐文件** checkout（评审必改 2026-11-26：
    git checkout 的 pathspec 是全有全无——回程清单里混着 diff 新增文件
    （不在 pre 快照、pathspec 不匹配）时整条命令报错，被改文件也回不了）。
    单文件失败静默——调用方回执已带真因，这里的失败只少恢复、不掩盖。"""
    if not ref or not rels:
        return
    for rel in rels:
        gitops._git(repo, "checkout", ref, "--", rel)


# ── ③ apply（生效面；propose-only 默认 + 延迟闸 + 红线硬拒）────────────

def apply(root, patch_id: str, *, allow_apply: bool = False, reviewer: str = "",
          note: str = "", now: str | None = None) -> dict:
    """生效面（五步之四）。**默认 allow_apply=False = 拒绝执行**（propose-
    only 默认断言的机制面，evolve.apply 同款）：零读写，返回说明。

    allow_apply=True 的过闸序（每道都是硬门）：
      状态机（须 approved）→ 载荷指纹对账（staged vs propose 账行——同 id
      换内容不许生效）→ **延迟闸**（提案落账后静置 ≥ delay_hours；时刻
      解析不出 = 0 小时 = 拒，fail-closed）→ **红线复扫**（独立检查器
      现跑，不认账行）→ 分级生效。
    生效形态：L1/config·charter = eco.toml 行编辑 + configs pathspec
    git commit（git 缺席/脏树 fail-closed）；L1/synonyms·recipe 与 L2/L3
    = .eco 资产落盘（零删除面，回滚走状态位翻转）；L4 = 真仓 apply +
    生成测试落盘 + git commit（base 漂移拒）。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if not allow_apply:
        return {"ok": False, "error": "propose-only-default",
                "detail": "默认 propose-only（人审 apply）：本面零写入；确认"
                          "生效请显式 allow_apply=True（蓝图㊹/㊲同款阀）",
                "exit": 2}
    pid = str(patch_id or "")
    staged = _read_staged(rp, pid)
    if staged is None:
        return {"ok": False, "error": "patch-not-found", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        return _apply_locked(rp, pid, staged, reviewer, note, now)
    finally:
        proclock.release(rp, "gate")


def _apply_locked(rp: Path, pid: str, staged: dict, reviewer: str, note: str,
                  now: str | None) -> dict:
    level = str(staged.get("level") or "")
    kind = str(staged.get("kind") or "")
    payload = staged["payload"]
    rows = _history(rp, pid)
    state = _fold(rows)
    if state == "applied":
        _log(rp, "apply", pid, level=level, kind=kind, verdict="already-applied",
             note="幂等重放")
        return {"ok": True, "patch_id": pid, "skipped": "already-applied",
                "state": state}
    if state in TERMINAL_STATES:
        return {"ok": False, "error": "state-terminal", "state": state,
                "detail": "终态补丁不再生效（%s）" % state, "exit": 2}
    if state != "approved":
        return {"ok": False, "error": "not-approved", "state": state,
                "detail": "人审 approve 行不在场（先走 review）", "exit": 2}
    propose_rows = [r for r in rows if r["step"] == "propose"]
    if not propose_rows or _psha(_canonical(payload)) \
            != propose_rows[0]["payload_sha"]:
        return {"ok": False, "error": "payload-tampered",
                "detail": "staged 载荷与 propose 账行指纹不一致"
                          "（同 id 换内容不许生效）", "exit": 2}
    # 延迟闸（fail-closed：时刻解析不出 = 0 小时 = 拒）
    dh = delay_hours(rp)
    age_h = (paths.days_between(propose_rows[0]["ts"],
                                str(now) if now is not None else paths.now())
             or 0.0) * 24.0
    if age_h < dh:
        return {"ok": False, "error": "delay-not-elapsed",
                "detail": "提案落账后须静置 %g 小时方可 apply（已 %.2f）"
                          % (dh, age_h), "delay_hours": dh, "age_hours": round(age_h, 2),
                "exit": 2}
    # 红线硬拒（独立检查器 apply 前现跑——不认 propose/guard 的任何账行）
    viols = redline_scan(_canonical(payload))
    if level == "L4":
        viols = viols + _redline_structural(payload)
    if viols:
        _log(rp, "apply", pid, level=level, kind=kind,
             verdict="red-line-rejected",
             note="红线复扫：%s" % "; ".join(
                 "%s:%s" % (v["rule"], v["hit"]) for v in viols[:3]))
        return {"ok": False, "error": "red-line-rejected", "violations": viols,
                "exit": 2}
    if level == "L1":
        return _apply_l1(rp, pid, payload, kind, reviewer, note)
    if level == "L2":
        return _apply_asset(rp, pid, level, payload, reviewer)
    if level == "L3":
        return _apply_asset(rp, pid, level, payload, reviewer)
    return _apply_l4(rp, pid, payload, rows, reviewer, note)


def _apply_l1(rp: Path, pid: str, payload: dict, kind: str,
              reviewer: str, note: str) -> dict:
    if kind == "config":
        diff = payload["diff"]
        try:
            _validate_l1_config(rp, payload)   # 复核纵深（staged 手改兜底）
        except PatchError as exc:
            return {"ok": False, "error": "payload-invalid",
                    "detail": str(exc)[:200], "exit": 2}
        cur = evolve_config.current(rp)
        if all(cur[k] == diff[k] for k in diff):
            _log(rp, "apply", pid, level="L1", kind=kind,
                 verdict="already-applied", note="现值已在目标态")
            return {"ok": True, "patch_id": pid, "skipped": "already-applied"}
        base = {k: cur[k] for k in diff}
        why = _git_config_face(rp)
        if why:
            return {"ok": False, "error": why, "exit": 4}
        paths.sync_writes()   # commit 快照磁盘字节（屏障语义）
        changed = evolve_config._edit_toml(config.toml_path(rp), diff)
        if not changed:
            return {"ok": False, "error": "no-op-write", "exit": 4}
        ref, err = _git_commit(rp, "configs",
                               "eco patch apply (L1/config) %s keys=%s"
                               % (pid[:16], ",".join(sorted(changed))))
        if not ref:
            return {"ok": False, "error": err, "written": True, "exit": 4}
        landed = _log(rp, "apply", pid, level="L1", kind=kind, verdict="applied",
                      ref=ref, diff=json.dumps(diff, sort_keys=True),
                      base=json.dumps(base, sort_keys=True),
                      note="by=%s keys=%s %s" % (
                          store.one_line(reviewer) or "reviewer",
                          ",".join(sorted(changed)), store.one_line(note)))
        return {"ok": True, "patch_id": pid, "applied": True,
                "changed": sorted(changed), "ref": ref, "base": base,
                "row_landed": landed}
    if kind == "charter":
        rules = payload["rules"]
        prev = _read_charter_rules(rp)
        base_doc = {"present": prev is not None,
                    "rules": prev or []}
        why = _git_config_face(rp)
        if why:
            return {"ok": False, "error": why, "exit": 4}
        paths.sync_writes()
        changed = _toml_set(config.toml_path(rp), "charter",
                            {"charter_rules": _toml_literal(rules)})
        if not changed:
            return {"ok": False, "error": "no-op-write", "exit": 4}
        ref, err = _git_commit(rp, "configs",
                               "eco patch apply (L1/charter) %s rules=%d"
                               % (pid[:16], len(rules)))
        if not ref:
            return {"ok": False, "error": err, "written": True, "exit": 4}
        landed = _log(rp, "apply", pid, level="L1", kind=kind, verdict="applied",
                      ref=ref, diff=_canonical({"rules": rules}),
                      base=json.dumps(base_doc, sort_keys=True),
                      note="by=%s %s" % (store.one_line(reviewer) or "reviewer",
                                         store.one_line(note)))
        return {"ok": True, "patch_id": pid, "applied": True, "ref": ref,
                "rules": rules, "base": base_doc, "row_landed": landed}
    # synonyms / recipe：.eco 资产（零删除面；消费接线随后继批）
    return _apply_asset(rp, pid, "L1", payload, reviewer)


def _apply_asset(rp: Path, pid: str, level: str, payload: dict,
                 reviewer: str) -> dict:
    """资产级生效（L1/synonyms·recipe、L2、L3）：.eco/patches/assets/
    落 schema 标记的声明文档。L2/L3 同名唯一（name-taken 拒）；回滚走
    状态位翻转（零物理删除——instinct 日落同纪律）。L3 的声明字段
    （name/hook/when/…）在生效时解析进 ``payload["declared"]``（读面
    与消费方不用再各自 parse；yaml 原文保留在 payload 顶部不动）。"""
    payload = dict(payload)
    if level == "L3":
        payload["declared"] = recipe.parse_yaml(
            str(payload.get("yaml") or ""), "<patch:L3:apply>")
    name = str((payload.get("declared") or payload).get("name") or "")
    for a in _load_assets(rp)[0]:
        other = dict(a.get("payload") or {})
        other = (other.get("declared") or other)
        if a.get("level") == level and a.get("patch_id") != pid \
                and str(other.get("name") or "") == name \
                and a.get("status") == "applied" and name:
            return {"ok": False, "error": "name-taken",
                    "detail": "L%s 名 %r 已被 %s 占用（同名唯一）"
                              % (level, name, a.get("patch_id")), "exit": 2}
    doc = {"schema": ASSET_SCHEMA, "patch_id": pid, "level": level,
           "kind": str(payload.get("kind") or ""),
           "payload": payload, "status": "applied",
           "applied_at": paths.now(),
           "applied_by": store.one_line(reviewer) or "reviewer"}
    p = _asset_path(rp, pid)
    p.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(p, json.dumps(doc, ensure_ascii=False, sort_keys=True,
                                     indent=1))
    landed = _log(rp, "apply", pid, level=level,
                  kind=str(payload.get("kind") or ""), verdict="applied",
                  ref=str(p), diff=_canonical(payload)[:4000],
                  note="asset=%s" % p.name)
    return {"ok": True, "patch_id": pid, "applied": True, "asset": str(p),
            "row_landed": landed}


def _apply_l4(rp: Path, pid: str, payload: dict, rows: list[dict],
              reviewer: str, note: str) -> dict:
    repo = Path(str(payload.get("repo") or ""))
    if not repo.is_dir() or not (repo / ".git").exists():
        return {"ok": False, "error": "repo-missing", "exit": 4}
    vrows = [r for r in rows if r["step"] == "verify"]
    if not vrows or vrows[-1]["verdict"] != "verified":
        return {"ok": False, "error": "not-verified",
                "detail": "L4 生效须 verify 全绿行在场（全绿才可入 review 的"
                          "另一半：生效时仍认账行最新 verdict）", "exit": 2}
    base_sha = vrows[-1]["base"]
    rc, out, err = gitops._git(repo, "rev-parse", "HEAD")
    if rc != 0:
        return {"ok": False, "error": "rev-parse:%s" % err.strip()[:120], "exit": 4}
    if out.strip() != base_sha:
        return {"ok": False, "error": "base-drifted",
                "detail": "verify 后仓库 HEAD 已移动（%s → %s）——重新走协议"
                          % (base_sha[:12], out.strip()[:12]), "exit": 2}
    rc, dirty, err = gitops._git(repo, "status", "--porcelain")
    if rc != 0:
        return {"ok": False, "error": "status:%s" % err.strip()[:100], "exit": 4}
    if dirty.strip():
        return {"ok": False, "error": "worktree-dirty", "exit": 4}
    pf_parent = tempfile.TemporaryDirectory(   # 评审必改 2026-11-26：
        prefix="eco-patch-apply-",             # mkdtemp 泄 %TEMP% 一目录/
        ignore_cleanup_errors=True)            # 一次——TemporaryDirectory
    pf = Path(pf_parent.name) / "proposed.patch"   # .cleanup() 终局自清
    try:
        return _apply_l4_body(rp, pid, payload, rows, reviewer, note, repo,
                              base_sha, pf)
    finally:
        pf_parent.cleanup()


def _apply_l4_body(rp: Path, pid: str, payload: dict, rows: list[dict],
                   reviewer: str, note: str, repo: Path, base_sha: str,
                   pf: Path) -> dict:
    paths.write_atomic(pf, str(payload.get("diff") or ""))
    rc, _out, err = gitops._git(repo, "apply", "--whitespace=nowarn", str(pf))
    if rc != 0:
        return {"ok": False, "error": "apply:%s" % err.strip()[:150], "exit": 4}
    targets = _diff_targets(str(payload.get("diff") or "")) \
        + sorted(str(k) for k in (payload.get("tests") or {}))
    # 失败路径回滚（评审必改 2026-11-26：git apply 成功后的测试写失败/add/
    # commit 失败此前直接返回——diff+测试已落真仓、状态机停 approved、零账
    # 行，重试必再撞；对齐 patch_ci._apply_patch_locked 同形态失败语义：
    # 文件级回程到 pre（=base_sha，apply 前已对账 HEAD==base）+ apply-failed
    # 账行。_fold 对 apply-failed 不迁移状态——真身已回滚，生命周期仍
    # approved，可重试。已知边界（如实登记）：diff **新增**文件不在 pre
    # 快照里，checkout 回不了、残留 untracked（零物理删除约束——本模块
    # 源码零删除调用）；残留由重试面的 worktree-dirty 闸如实挡下，不静默
    # 冒充净态）。
    def _fail(why: str) -> dict:
        _checkout_back(repo, base_sha, targets)
        _log(rp, "apply", pid, level="L4", kind="code", verdict="apply-failed",
             base=base_sha, note="auto-rolled-back %s" % why[:200])
        return {"ok": False, "error": why.split(":")[0], "detail": why[:150],
                "written": True, "rolled_back": True, "exit": 4}
    try:
        for rel, content in sorted((payload.get("tests") or {}).items()):
            _write_into(repo, str(rel), str(content), repo)
    except PatchError as exc:
        return _fail("test-write:%s" % str(exc)[:150])
    rc, _out, err = gitops._git(repo, "add", "-A", "--", *targets)
    if rc != 0:
        return _fail("add:%s" % err.strip()[:100])
    rc, _out, err = gitops._git(repo, "-c", "commit.gpgsign=false", "commit",
                                "-m", "eco patch apply (L4) %s %s"
                                % (pid[:16], paths.now()), "--", *targets)
    if rc != 0:
        return _fail("commit:%s" % err.strip()[:100])
    rc, out, _err = gitops._git(repo, "rev-parse", "HEAD")
    ref = out.strip()
    landed = _log(rp, "apply", pid, level="L4", kind="code", verdict="applied",
                  ref=ref, base=base_sha,
                  diff=_canonical(payload)[:4000],
                  note="by=%s targets=%d repo=%s %s" % (
                      store.one_line(reviewer) or "reviewer", len(targets),
                      repo, store.one_line(note)))
    # repo 全路径随回执/账行（人审高亮——L4 repo 无范围约束的登记面，
    # 见 verify 同款注）
    return {"ok": True, "patch_id": pid, "applied": True, "ref": ref,
            "targets": targets, "repo": str(repo), "row_landed": landed}


# ── ④ rollback（apply 后的显式回程；零物理删除）────────────────────────

def rollback(root, patch_id: str, *, allow_apply: bool = False,
             note: str = "", now: str | None = None) -> dict:
    """把已生效补丁回滚（propose-only 阀同 apply——回滚也是真相源突变）。

    分级回程：L1/config = base 值写回 + commit；L1/charter = base 规则
    写回或键摘除（回「从未写过」形态）+ commit；L1/synonyms·recipe 与
    L2/L3 = 资产状态位翻转（零物理删除）；L4 = ``git revert`` apply 提交
    （git 面回程，冲突如实报不求人）。全程零 Python 删除调用。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if not allow_apply:
        return {"ok": False, "error": "propose-only-default",
                "detail": "默认 propose-only：回滚也是真相源突变，显式 "
                          "allow_apply=True（evolve_config.rollback 同款阀）",
                "exit": 2}
    pid = str(patch_id or "")
    staged = _read_staged(rp, pid)
    if staged is None:
        return {"ok": False, "error": "patch-not-found", "exit": 2}
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        level = str(staged.get("level") or "")
        kind = str(staged.get("kind") or "")
        rows = _history(rp, pid)
        state = _fold(rows)
        if state == "rolled_back":
            return {"ok": True, "patch_id": pid, "skipped": "already-rolled-back"}
        apply_rows = [r for r in rows if r["step"] == "apply"
                      and r["verdict"] == "applied"]
        if state != "applied" or not apply_rows:
            return {"ok": False, "error": "not-applied", "state": state,
                    "detail": "回滚的对象是已生效补丁（账为准）", "exit": 2}
        ap = apply_rows[-1]
        if level == "L1" and kind == "config":
            base = json.loads(ap["base"] or "{}")
            why = _git_config_face(rp)
            if why:
                return {"ok": False, "error": why, "exit": 4}
            paths.sync_writes()
            changed = evolve_config._edit_toml(config.toml_path(rp), base)
            if not changed:
                return {"ok": False, "error": "no-op-write", "exit": 4}
            ref, err = _git_commit(rp, "configs",
                                   "eco patch rollback (L1/config) %s keys=%s"
                                   % (pid[:16], ",".join(sorted(changed))))
            if not ref:
                return {"ok": False, "error": err, "written": True, "exit": 4}
            _log(rp, "rollback", pid, level=level, kind=kind,
                 verdict="rolled-back", ref=ref,
                 diff=json.dumps(base, sort_keys=True),
                 note="by=rollback %s" % store.one_line(note))
            return {"ok": True, "patch_id": pid, "rolled_back": True,
                    "changed": sorted(changed), "ref": ref}
        if level == "L1" and kind == "charter":
            base_doc = json.loads(ap["base"] or "{}")
            why = _git_config_face(rp)
            if why:
                return {"ok": False, "error": why, "exit": 4}
            paths.sync_writes()
            if base_doc.get("present"):
                changed = _toml_set(config.toml_path(rp), "charter",
                                    {"charter_rules":
                                     _toml_literal(base_doc.get("rules") or [])})
            else:
                changed = _toml_set(config.toml_path(rp), "charter", {},
                                    removals=("charter_rules",))
            if not changed:
                return {"ok": False, "error": "no-op-write", "exit": 4}
            ref, err = _git_commit(rp, "configs",
                                   "eco patch rollback (L1/charter) %s"
                                   % pid[:16])
            if not ref:
                return {"ok": False, "error": err, "written": True, "exit": 4}
            _log(rp, "rollback", pid, level=level, kind=kind,
                 verdict="rolled-back", ref=ref,
                 diff=json.dumps(base_doc, sort_keys=True),
                 note="by=rollback %s" % store.one_line(note))
            return {"ok": True, "patch_id": pid, "rolled_back": True,
                    "ref": ref}
        if level == "L4":
            repo = Path(str(staged["payload"].get("repo") or ""))
            if not repo.is_dir() or not (repo / ".git").exists():
                return {"ok": False, "error": "repo-missing", "exit": 4}
            rc, _out, err = gitops._git(repo, "-c", "commit.gpgsign=false",
                                        "revert", "--no-edit", ap["ref"])
            if rc != 0:
                return {"ok": False, "error": "revert:%s" % err.strip()[:150],
                        "exit": 4}
            rc, out, _err = gitops._git(repo, "rev-parse", "HEAD")
            _log(rp, "rollback", pid, level=level, kind=kind,
                 verdict="rolled-back", ref=out.strip(),
                 diff=ap["ref"], note="revert of %s %s"
                 % (ap["ref"][:12], store.one_line(note)))
            return {"ok": True, "patch_id": pid, "rolled_back": True,
                    "ref": out.strip()}
        # L1/synonyms·recipe、L2、L3：资产状态位翻转（零物理删除）
        asset = _read_asset(rp, pid)
        if asset is None:
            return {"ok": False, "error": "asset-missing", "exit": 4}
        if asset.get("status") != "applied":
            return {"ok": False, "error": "bad-asset-state",
                    "status": asset.get("status"), "exit": 2}
        asset["status"] = "rolled_back"
        asset["rolled_back_at"] = paths.now()
        paths.write_atomic(_asset_path(rp, pid),
                           json.dumps(asset, ensure_ascii=False,
                                      sort_keys=True, indent=1))
        _log(rp, "rollback", pid, level=level, kind=kind,
             verdict="rolled-back", ref=str(_asset_path(rp, pid)),
             note="status flip %s" % store.one_line(note))
        return {"ok": True, "patch_id": pid, "rolled_back": True,
                "asset": str(_asset_path(rp, pid))}
    finally:
        proclock.release(rp, "gate")


# ── 资产读面（scorers / capabilities / run_scorer）────────────────────

def _load_assets(rp: Path) -> tuple[list[dict], list[dict]]:
    """全部资产（按文件名序）→ (assets, damaged)。坏文件跳过但必须可见
    （H2「损坏必须可见」，skills._load_all 同纪律）。"""
    d = rp / PATCH_DIR / "assets"
    if not d.is_dir():
        return [], []
    out, damaged = [], []
    for p in sorted(d.glob("*.json")):
        try:
            doc = json.loads(paths.read_text(p, strict=True))
        except (OSError, ValueError):
            damaged.append({"file": p.name, "why": "read-failed"})
            continue
        if not isinstance(doc, dict) or doc.get("schema") != ASSET_SCHEMA:
            damaged.append({"file": p.name, "why": "schema-mismatch"})
            continue
        doc["_file"] = str(p)
        out.append(doc)
    return out, damaged


def scorers(root) -> dict:
    """L2 评分器资产清单（读面；damaged 随行可见）。"""
    assets, damaged = _load_assets(_root_path(root))
    items = [{"name": (a.get("payload") or {}).get("name"),
              "expr": (a.get("payload") or {}).get("expr"),
              "status": a.get("status"), "patch_id": a.get("patch_id")}
             for a in assets if a.get("level") == "L2"]
    return {"ok": True, "items": items, "damaged": damaged}


def run_scorer(root, name: str, ctx: dict | None = None) -> dict:
    """按名跑一个**已生效**的 L2 评分器（DSL 解释器求值——运行面无 eval）。
    未生效/已回滚的评分器拒绝执行（状态可见）。

    命中面只认 status=applied（评审必改 2026-11-25）：同名资产的 rolled_back
    残件曾按文件名序排前、遮蔽后来生效的同名资产（探针实证 run_scorer 报
    scorer-not-applied status=rolled_back，而 applied 的资产在场）——同名取
    已生效者，生效面才有执行；全无 applied 才落到 not-found/not-applied。"""
    rp = _root_path(root)
    assets, _ = _load_assets(rp)
    hit = next((a for a in assets if a.get("level") == "L2"
                and a.get("status") == "applied"
                and str((a.get("payload") or {}).get("name") or "") == str(name)),
               None)
    if hit is None:
        return {"ok": False, "error": "scorer-not-found", "name": str(name),
                "exit": 2}
    try:
        value = dsl_eval(str((hit.get("payload") or {}).get("expr") or ""), ctx)
    except PatchError as exc:
        return {"ok": False, "error": "dsl-error", "detail": str(exc)[:200],
                "exit": 2}
    return {"ok": True, "name": str(name), "value": value}


def capabilities(root) -> dict:
    """L3 能力件清单（读面）。when/scorer 表达式现校验（dsl_ok 布尔——
    资产被手改坏时消费方看得见，不静默）。"""
    rp = _root_path(root)
    assets, damaged = _load_assets(rp)
    items = []
    for a in assets:
        if a.get("level") != "L3":
            continue
        pl = dict(a.get("payload") or {})
        pl = pl.get("declared") or pl
        items.append({
            "name": pl.get("name"), "hook": pl.get("hook"),
            "when": pl.get("when"), "scorer": pl.get("scorer"),
            "priority": pl.get("priority", 0), "status": a.get("status"),
            "patch_id": a.get("patch_id"),
            "when_ok": not dsl_validate(str(pl.get("when") or "")) if "when" in pl else None,
            "scorer_ok": not dsl_validate(str(pl.get("scorer") or "")) if "scorer" in pl else None,
        })
    items.sort(key=lambda x: (-(x.get("priority") or 0), str(x.get("name"))))
    return {"ok": True, "items": items, "damaged": damaged}
