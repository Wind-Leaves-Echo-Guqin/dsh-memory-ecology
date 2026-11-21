#!/usr/bin/env python3
"""bench 护栏 2× 测试（M0-G3-2）—— 全局硬约束「bench.py 既有口径与达标线（护栏 2×）」
的可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §5.1「全局硬约束」条与 §6 硬约束
表；bench.py:NNN 行号锚随编辑漂移不再引——受约束的名单以 bench.TARGETS 与基线 JSON
互钉为准；M0-G3 基线测试钉死）。

用法：
    python tests/test_bench_guardrail.py            # 全部（实跑含默认 6 行，约 4 分钟）
    python tests/test_bench_guardrail.py -v
    ECO_BENCH_GUARDRAIL_LIVE=1 python tests/test_bench_guardrail.py
                                                    # 附带全量实跑对表（约 7 分钟）

判据（验收口径）：
  - 基线 = evals/baseline_20261113.json：2026-11-13 本机 `python tools/bench.py --json`
    实跑值归档（17 行 = 12 项 TARGETS 的全部 @变体；评审必改后用当前代码重归档——
    旧 20261112 版 note 内嵌实测计数与当时「计数进 stderr」的口径漂移。M0-G3 第 2
    轮：行注层改动越权（蓝图全局硬约束「既有 12 项 TARGETS 名单与 note 逐字不变」，
    docs/超越SOTA蓝图-v3.5.0-设计.md §5.1），三靶行注逐字回滚至 v3.4.2 冻结口径、
    基线三行 note 随之回填——circles/health 计数是冷路径逐字确定值，cli_startup
    行注内嵌裸解释器实测耗时（冻结口径如此），跨次漂移按裁决 A 方案值槽
    归一通配（2026-11-15：重归档-重跑流程经实证结构性不收敛——同机 6 次采样
    26.1-29.4ms 连续分布，NOTE_VALUE_SLOTS 注）；
  - 护栏规则：任一 target 实测 ms > 2× 基线 + abs_slack（按 0.001ms 网格向下取整）
    → 红；ms < 0（bench 对执行失败记 -1.0）一律红；实测行在基线无对应行 → 红
    （新 target 落地必须同步扩基线）。唯一例外 scale_curve@1M 斜率行：走专口
    （固定判据 <1 + 专口倍数，负值合法、失败以 ==-1.0 单判——理由见 SLOPE_*
    常量注与基线 guardrail.slope_row，评审必改：普通 2× 在亚毫秒 p50 拟合的
    斜率上噪声脆弱）；
  - 变异验证：对每行基线注入超 2× 的值，护栏逐行必红——证明护栏不是空转；
  - 新 target 落地（M1-G4-3/M7-G3-1 追加）：TARGETS 扩名 → T-Coverage 红直至补基线行，
    补行后 2× 护栏按行自动覆盖（本测试无需改判据代码）。

abs_slack 的存在理由：bench 输出四舍五入到 0.001ms，catalog_payload_parse_ts_per_row
实测 0.0——「2×0=0」会让任何噪声 tick 必红，护栏在零值微基准上退化为假警发生器；
abs_slack=0.01ms（10 个舍入 tick）只对 <0.01ms 的基线生效，对正常 target 无感。
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))

BASELINE_PATH = REPO / "evals" / "baseline_20261113.json"
BENCH_PATH = REPO / "tools" / "bench.py"

FACTOR = 2.0          # 护栏倍数（与基线 JSON guardrail.factor 互钉）
ABS_SLACK_MS = 0.01   # 绝对余量：吸收 0.001ms 舍入 tick（见模块 docstring）
LIVE_ENV = "ECO_BENCH_GUARDRAIL_LIVE"   # 置 1 → 附带全量实跑对表（约 7 分钟）
# 默认实跑对表档（2026-11-20 评审必改 3）：原「3 个微基准」档放行了行级红与
# run_tests 全绿两轮长期并存（circles/gate1 行不在默认集=护栏自动拦截面缺口
# ——行级红只在本组 live 档可见，而 live 档全量 442.8s 超 run_tests 组
# timeout 300s 被杀，两道防线同时失守）。本批把两破线行纳入默认集：三微基准
# + cmd_circles_perscope_full_reread + gate1_pending_triple_reread +
# gate1_integrate_similarity_pairs（2026-11-19/20 两轮 live 红行全集；行注
# 内嵌对账计数轮内确定=单跑逐字稳定，_assert_notes_synced 照常断言）。
# 全量档（LIVE_ENV）保持 35 行全集；run_tests.py 本组 timeout 同步 300→900。
DEFAULT_ONLY = ("damage_reason_repeated_splitlines,config_toml_reparse_per_call,"
                "ledger_log_pragma_per_row,cmd_circles_perscope_full_reread,"
                "gate1_pending_triple_reread,gate1_integrate_similarity_pairs")
# 斜率行专口（评审必改 S_eff=80）：scale_curve 行 ms = 4 个亚毫秒 warm p50 的
# log-log 拟合斜率——单点 ±0.02ms 抖动即摆动斜率 ±0.07，普通 2× 在该行退化为
# 可红可绿的噪声骰子（三次独立测量 0.043/0.087/0.095 横跨旧 2× 上限 0.064 两侧；
# 本机修后单跑还实测到 -0.086 的合法负斜率——p50 全在抖动带内时斜率可过 0）。
# 专口：红 = ms==-1.0（bench 失败标记，与合法负值相撞处以标记值单判——斜率
# -1.000 在 0.001 舍入网格上物理不可达）∨ ms ≥ SLOPE_FIXED_MAX（registry ㉓
# 亚线性判据破）∨ > SLOPE_FACTOR×基线 + SLOPE_SLACK_MS（基线为 --variance 5
# 中位重归档，见基线 guardrail.slope_row 互钉）；其余负值是真实测量（平/降
# 仍亚线性）照常绿。p50 原值另有 fts_query@*_warm 四行普通 2× 逐行覆盖——
# 斜率行只拦「形状向线性化漂移」，拦不住的由 p50 行拦。
SLOPE_TARGET_PREFIX = "scale_curve@"
SLOPE_FACTOR = 4.0        # 4×0.031+0.01=上限 0.134：覆盖实测最坏 0.095 且余 40%
SLOPE_FIXED_MAX = 1.0     # 固定判据（亚线性），与倍数独立成双保险
SLOPE_SLACK_MS = 0.01     # 同 ABS_SLACK_MS 网格口径


def _load_bench():
    """加载 tools/bench.py 模块（无包形态，用 spec 直载；无模块级副作用）。"""
    spec = importlib.util.spec_from_file_location("eco_bench", BENCH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_baseline() -> dict:
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def _row_factor(name: str) -> float:
    """行倍数：斜率行走专口倍数，其余行走普通 2×（名单前缀与基线 JSON 互钉）。"""
    return SLOPE_FACTOR if name.startswith(SLOPE_TARGET_PREFIX) else FACTOR


def _row_slack(name: str) -> float:
    """行余量：斜率行与普通行同网格口径（0.001ms 舍入 tick 的吸收窗）。"""
    return SLOPE_SLACK_MS if name.startswith(SLOPE_TARGET_PREFIX) else ABS_SLACK_MS


def _limit(name: str, base: float) -> float:
    """护栏上限：行倍数×基线 + 行余量，向下取整到 bench 输出的 0.001ms 网格——
    实跑值经 bench 四舍五入后，恰落在网格上限上=绿、高一个 tick=红，无浮动边界。"""
    return math.floor((_row_factor(name) * base + _row_slack(name)) * 1000) / 1000


# 行注值槽（裁决 2026-11-15，A 方案「模板归一 + 数值守卫」）：内嵌**每轮必变
# 实测值**的行注吃通配槽位——固定文本段仍逐字节冻结，槽位只验「在且为带符号
# 合法数值形态」（bench 的 %.1f 形，可负——双独立中位在负载下可真实倒置出负
# 开销，数值真实性由行 ms 的 2× 护栏守；非数值文本/缺位不匹配即红）。范围收紧：
# 只有确有实测值内嵌的行注登记槽位——其余行注保持逐字断言，不许把通配当偷懒
# 借口扩大化。数值真实性由行 ms 的 2× 护栏（violations，先于 note 断言跑）与
# 槽位合法性双守。根因（裁决依据）：同机 6 次独立采样裸解释器中位 26.1/26.4/
# 26.6/26.7/26.9/29.4 连续分布、两值（中位+开销）跨次逐字复现概率≈0——
# 「重归档基线行注再重跑」的既定流程结构性不收敛（两轮实跑均红：27.5/5.2→
# 28.4/4.7）。
# 单一事实源（评审必改 S_eff=73）：登记表与归一函数**只活在 tools/variance.py**
# （NOTE_VALUE_SLOTS/normalize_note，含「每跑必变」/「轮内确定仅轮间漂」两档
# 语义）——本文件 spec 直载取用，不再各养一份（merge_rounds 轮间口径与护栏
# 单跑口径分叉即测试红）；registry 两档语义见该模块注。
def _load_variance():
    """加载 tools/variance.py（同 bench._load_variance 口径：tools/ 不进
    sys.path——目录前插会把未来落在 tools/ 的同名模块提到 stdlib/src 之前，
    spec 直载两种形态同解）。"""
    spec = importlib.util.spec_from_file_location(
        "eco_bench_variance", REPO / "tools" / "variance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_VAR = _load_variance()
NOTE_VALUE_SLOTS = _VAR.NOTE_VALUE_SLOTS
_normalize_note = _VAR.normalize_note


def violations(rows: list[dict], baseline: dict) -> list[str]:
    """对 bench --json 输出行逐条过护栏，返回违规描述列表（空 = 绿）。

    这是护栏的唯一判据实现：T-Guardrail/T-Mutation/T-Live 全部走本函数，
    不存在第二份口径。普通行走 2× 基线；斜率行（SLOPE_TARGET_PREFIX）走专口
    （固定判据 + 专口倍数 + 负值合法性，理由见 SLOPE_* 常量注）。
    """
    base_by = {r["target"]: r["ms"] for r in baseline["rows"]}
    out: list[str] = []
    for r in rows:
        name, ms = r["target"], r["ms"]
        if name not in base_by:
            out.append("%s: 基线无此 target 行（新 target 落地必须同步扩基线）" % name)
        elif name.startswith(SLOPE_TARGET_PREFIX):
            # 斜率行专口（分支前置：负值合法性优先于通用 ms<0 失败分支）。
            # ms 列是无量纲斜率，4 个亚毫秒 p50 全在抖动带内时拟合斜率可合法
            # 为负（本机单跑实测 -0.086，仍满足 <1 亚线性判据）；bench 的失败
            # 标记恰好是 -1.0（main except 全局形状，见 row 调用）——与合法负值
            # 在 -1.0 处相撞，故以 ==-1.0 单独判失败（斜率 -1.000 要求 1M 档
            # p50 比 5k 档快 200×，0.001 舍入网格上物理不可达）。
            if ms == -1.0:
                out.append("%s: ms=-1.0（bench 执行失败也过不了护栏）" % name)
            elif ms >= SLOPE_FIXED_MAX:
                # 固定判据：亚线性判据破即红，不依附倍数上限（双保险——bench
                # 侧 ≥1.0 已先行抛错落失败行，这里拦的是绕过 bench 直构的行）
                out.append("%s: 斜率 %.3f ≥ %s（registry ㉓ 亚线性判据破）"
                           % (name, ms, SLOPE_FIXED_MAX))
            elif ms > _limit(name, base_by[name]):
                out.append("%s: %.3f > %s×基线 %.3f（上限 %.3f）"
                           % (name, ms, SLOPE_FACTOR, base_by[name],
                              _limit(name, base_by[name])))
        elif ms < 0:
            # bench 对执行失败记 -1.0（bench.py main 的 except 分支）——失败即红；
            # ms==0 是合法测量（微基准折算低于 0.001ms 网格，如 parse_ts）
            out.append("%s: ms=%s < 0（bench 执行失败也过不了护栏）" % (name, ms))
        elif ms > _limit(name, base_by[name]):
            out.append("%s: %.3f > %s×基线 %.3f（上限 %.3f）"
                       % (name, ms, _row_factor(name), base_by[name],
                          _limit(name, base_by[name])))
    return out


class TestBaseline(unittest.TestCase):
    """T-Baseline 基线归档自洽：schema/元数据/行形状，与测试常量互钉。"""

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_schema_and_metadata(self):
        self.assertEqual(self.base["schema"], "eco-bench-baseline/1")
        # 基线必须是实跑归档：日期钉死 2026-11-13（评审必改后用当前代码重归档，
        # 文件名/日期/实测三者一致），命令钉死 bench --json
        self.assertTrue(self.base["measured_at"].startswith("2026-11-13"),
                        self.base["measured_at"])
        self.assertIn("tools/bench.py --json", self.base["command"])
        for key in ("os", "python", "sqlite"):
            self.assertTrue(self.base["environment"].get(key), key)

    def test_bench_module_level_deps_are_tracked(self):
        # 评审必改：bench.py 在模块级 spec 直载同目录 variance.py（bench._load_
        # variance，默认单轮口径也在 import 期执行）——只提交 bench.py 漏掉
        # variance.py，则全新 clone 上 bench.py import 即崩（test_bench_guardrail
        # 经 _load_bench 同样依赖），且测试环境（工作树两文件都在）拦不住这种
        # 漏提交。此处对 git 索引钉入库配对：两文件都必须已 tracked（staged 或
        # 已提交），提交漏一即红。git 不可用的环境（无 .git 的分发包）跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        for rel in ("tools/bench.py", "tools/variance.py"):
            p = subprocess.run(["git", "ls-files", "--", rel], cwd=str(REPO),
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(rel, p.stdout.split(),
                          "%s 未入库（staged 或 committed 都算）——bench.py 模块级"
                          "直载同目录 variance.py，两文件必须同一 commit 入库" % rel)

    def test_guardrail_block_pinned_to_constants(self):
        g = self.base["guardrail"]
        self.assertEqual(g["factor"], FACTOR)          # 攀倍数必同步改这里的判据
        self.assertEqual(g["abs_slack_ms"], ABS_SLACK_MS)
        self.assertIn("factor×baseline", g["rule"])   # 规则行与判据实现同源
        # 斜率行专口与基线 JSON 互钉（漂移即红——判据常量不许单方改）
        sr = g["slope_row"]
        self.assertEqual(sr["target_prefix"], SLOPE_TARGET_PREFIX)
        self.assertEqual(sr["factor"], SLOPE_FACTOR)
        self.assertEqual(sr["fixed_max"], SLOPE_FIXED_MAX)
        self.assertEqual(sr["abs_slack_ms"], SLOPE_SLACK_MS)
        self.assertIn("factor×baseline", sr["rule"])

    def test_row_shapes(self):
        self.assertTrue(self.base["rows"])
        for r in self.base["rows"]:
            self.assertEqual(set(r), {"target", "ms", "note"}, r["target"])
            self.assertTrue(r["target"], r)
            self.assertIsInstance(r["ms"], (int, float))
            self.assertGreaterEqual(r["ms"], 0, r["target"])   # 基线里不许有失败行
            self.assertTrue(r["note"], r["target"])
        # 评审必改：violations() 的 base_by 用 dict 收敛基线（{target: ms}）——
        # 同 target 两行异值会静默取末值、护栏上限取错行且无测试能拦。基线行
        # target 名唯一在此钉死，重复名进不了护栏判据。
        names = [r["target"] for r in self.base["rows"]]
        dups = sorted({n for n in names if names.count(n) > 1})
        self.assertEqual(dups, [], "基线行 target 名不唯一（violations 的 dict 收敛"
                                   "会静默取末值）：%s" % dups)

    def test_note_value_slots_cover_baseline(self):
        # 值槽规格与基线行注互钉（裁决 A 方案）：正则不命中基线固定文本即红
        # ——规格不许静默腐化成「永不命中、退化为逐字比对」或「错锚到别的
        # 数字段」的摆设；基线行注改口径文本必须同步改规格（两头一起红拦）。
        for target, (pat, _tmpl, _every_run) in NOTE_VALUE_SLOTS.items():
            note = next(r["note"] for r in self.base["rows"]
                        if r["target"] == target)
            self.assertTrue(re.search(pat, note),
                            "值槽正则不命中基线行注（规格腐化）：%s" % target)


class TestCoverage(unittest.TestCase):
    """T-Coverage 基线覆盖：TARGETS 每项至少 1 行；基线无幽灵行。

    新 target 落地（M1-G4-3/M7-G3-1 追加）：TARGETS 扩名后本组即红，
    补基线行是唯一解红路径——「同步补基线行」由此钉死。
    """

    @classmethod
    def setUpClass(cls):
        cls.bench = _load_bench()
        cls.base = _load_baseline()

    def _owner(self, target: str) -> str | None:
        """基线行 → 所属 TARGETS 名（@变体归主名）。"""
        for name, _fn in self.bench.TARGETS:
            if target == name or target.startswith(name + "@"):
                return name
        return None

    def test_every_target_has_baseline_row(self):
        rows = [r["target"] for r in self.base["rows"]]
        for name, _fn in self.bench.TARGETS:
            hit = [t for t in rows if t == name or t.startswith(name + "@")]
            self.assertTrue(hit, "TARGETS %r 无基线行——新 target 落地必须同步扩 "
                                 "evals/baseline_20261113.json" % name)

    def test_no_ghost_baseline_rows(self):
        for r in self.base["rows"]:
            self.assertIsNotNone(self._owner(r["target"]),
                                 "基线行 %r 不对应任何 TARGETS 项（口径已改名/删除？"
                                 "基线须随 bench.py 同步重归档）" % r["target"])


class TestGuardrail(unittest.TestCase):
    """T-Guardrail 2× 语义：边界（恰在上限=绿、超一个 tick=红）+ 失败行=红。"""

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_exact_baseline_passes(self):
        # 基线值原样回放（同机复跑的常态波动远小于 2×）必须全绿
        self.assertEqual(violations(self.base["rows"], self.base), [])

    def test_boundary_exact_limit_passes_tick_over_fails(self):
        # 边界钉死：ms == 行倍数×基线+行余量 恰好绿（「超上限」取严格大于），
        # 再高一个 bench 舍入 tick（0.001ms）必红——对每行基线逐行验证
        # （斜率行走专口倍数，_limit 按 target 名分流）
        for r in self.base["rows"]:
            base = r["ms"]
            at_limit = dict(r, ms=round(_limit(r["target"], base), 3))
            self.assertEqual(violations([at_limit], self.base), [],
                             "恰在上限不应红：%s" % r["target"])
            over = dict(r, ms=round(_limit(r["target"], base) + 0.001, 3))
            self.assertEqual(len(violations([over], self.base)), 1,
                             "超上限一个 tick 必红：%s" % r["target"])

    def test_bench_failure_row_is_red(self):
        # bench 对执行失败记 ms=-1.0（bench.py main 的 except 分支）——必须红
        for r in self.base["rows"]:
            failed = dict(r, ms=-1.0)
            self.assertEqual(len(violations([failed], self.base)), 1, r["target"])

    def test_unknown_target_is_red(self):
        ghost = {"target": "not_in_baseline", "ms": 1.0, "note": "幽灵行"}
        self.assertEqual(len(violations([ghost], self.base)), 1)


class TestMutation(unittest.TestCase):
    """T-Mutation 变异验证（验收口径）：注入超上限值，护栏逐行必红。

    注入量 = max((行倍数+1)×基线, 3×slack) + slack——对任何基线值都严格越过
    该行的上限（含 0.0 基线与微基准；斜率行走 SLOPE_FACTOR+1=5×），保证变异
    不是空转。
    """

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_injected_2x_value_always_red(self):
        for r in self.base["rows"]:
            base = r["ms"]
            injected = max((_row_factor(r["target"]) + 1.0) * base,
                           3.0 * ABS_SLACK_MS) + ABS_SLACK_MS
            mutant = dict(r, ms=round(injected, 3))
            hits = violations([mutant], self.base)
            self.assertEqual(len(hits), 1, "注入 %.3f 未触发护栏：%s"
                             % (injected, r["target"]))
            self.assertIn(r["target"], hits[0])

    def test_slope_row_fixed_criterion_red(self):
        # 斜率行固定判据独立成红：ms ≥ 1.0（亚线性判据破）即使逐轮抖动
        # 「侥幸」落在专口倍数上限之下也必红——判据不依附倍数（双保险，
        # 拦绕过 bench 直构的行；bench 侧 ≥1.0 已先抛错落失败行）
        slope = next(r for r in self.base["rows"]
                     if r["target"].startswith(SLOPE_TARGET_PREFIX))
        self.assertLess(_limit(slope["target"], slope["ms"]), SLOPE_FIXED_MAX)
        self.assertEqual(len(violations([dict(slope, ms=SLOPE_FIXED_MAX)],
                                        self.base)), 1)

    def test_slope_row_negative_measurement_is_green(self):
        # 斜率行负值合法（评审必改收口时的本机实跑：单轮斜率 -0.086——4 个
        # 亚毫秒 p50 全在抖动带内，拟合斜率可过 0；平/降仍满足 <1 亚线性判据，
        # p50 原值由 fts_query@*_warm 行覆盖）：≠ 失败标记 -1.0 的负值照常绿，
        # 通用 ms<0 失败分支不适用于本行。
        slope = next(r for r in self.base["rows"]
                     if r["target"].startswith(SLOPE_TARGET_PREFIX))
        self.assertEqual(violations([dict(slope, ms=-0.086)], self.base), [])


class TestLive(unittest.TestCase):
    """T-Live 实跑对表：子进程真跑 bench，输出行过同一护栏。

    默认跑 DEFAULT_ONLY 档（3 微基准 + circles/gate1 两破线行，约 4 分钟）；
    全量档（35 行全集，约 7 分钟）由 ECO_BENCH_GUARDRAIL_LIVE=1 显式开启，
    并额外断言实跑 target 集与基线行集一致（防 bench 侧改名/增删静默漂移）。
    两档都另断言 note 对表（评审必改：旧全量档只比 target 名集合，基线
    note 与 bench 口径文本漂移无测试拦截）。行注受蓝图全局硬约束逐字冻结
    （「既有 12 项 TARGETS 名单与 note 逐字不变」，docs/超越SOTA蓝图-v3.5.0-
    设计.md §5.1）——口径文本漂移即红；内嵌每轮实测值的行注（cli_startup）
    按 NOTE_VALUE_SLOTS 值槽模板归一：槽位须命中合法数值、其余文本逐字，
    跨次实测漂移不红（2026-11-15 裁决 A 方案——重归档-重跑流程经实证结构
    性不收敛；数值真实性由行 ms 的 2× 护栏与槽位合法性双守）。
    """

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def _run_bench(self, only: str) -> list[dict]:
        cmd = [sys.executable, str(BENCH_PATH), "--json"]
        if only:
            cmd += ["--only", only]
        # encoding 显式 UTF-8（同 run_tests.py 起子进程的做法）：子进程 bench.py
        # 无条件 reconfigure 成 UTF-8 输出中文，父侧按 locale（本机 cp936）解码
        # 会 UnicodeDecodeError → stdout/stderr=None → 下面断言的 msg 表达式再炸
        # TypeError，把真实错误遮掉——python -I/裸终端/CI（PYTHONUTF8 不生效）必现。
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600,
                              encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, (proc.stderr or "")[-2000:])
        return json.loads(proc.stdout)

    def _assert_notes_synced(self, rows: list[dict]) -> None:
        """note 模板归一对表（裁决 2026-11-15 A 方案：模板归一 + 数值守卫）：
        行注**固定文本段**仍逐字节冻结（蓝图硬约束「既有 12 项 TARGETS 名单与
        note 逐字不变」——口径文本漂移一字即红）；内嵌**每跑必变实测值**的行注
        （NOTE_VALUE_SLOTS 每跑必变档，当前仅 cli_startup_import_chain）经
        _normalize_note 值槽归一后比对——槽位正则命中不了（文本漂移/数值形态
        违约，负数与缺位都不匹配）即红，命中则值通配（跨次实测漂移不再红：
        同机 6 次独立采样 26.1-29.4ms 连续分布、两值逐字复现概率≈0，重归档-
        重跑流程结构性不收敛，见 CHANGELOG 未发布节）。登记表里「轮内确定、
        仅 --variance 轮间漂」的槽位（health 计数）**不进本口径**——单跑对
        基线仍逐字钉死（计数值是修复判据的证据，不许通配），只由 merge_rounds
        的轮间口径归一（tools/variance.py 单源，两档语义见该模块注）。数值
        真实性不放松：行 ms 仍走 violations() 的 2× 护栏（先于本断言），槽位
        只通配带符号合法 %.1f 形——模板比对付责口径文本，护栏付责数字，两道
        防线各司其职。其余不内嵌实测值的行注保持逐字断言（不许把通配当偷懒
        借口扩大化）。
        前置：violations() 已过 → target 必在基线
        （缺行在护栏已红，这里不会 KeyError）。"""
        base_by = {r["target"]: r for r in self.base["rows"]}
        for r in rows:
            self.assertEqual(
                _normalize_note(r["target"], r["note"]),
                _normalize_note(r["target"], base_by[r["target"]]["note"]),
                "%s：note 与基线漂移（bench 口径文本改动未同步重归档基线）"
                % r["target"])

    def test_cheap_targets_live_within_2x(self):
        rows = self._run_bench(DEFAULT_ONLY)
        self.assertTrue(rows)
        self.assertEqual(violations(rows, self.base), [])
        self._assert_notes_synced(rows)          # 默认档 note 确定性（6 行逐字对表）

    @unittest.skipUnless(os.environ.get(LIVE_ENV) == "1",
                         "全量实跑约 2 分钟——设 %s=1 开启" % LIVE_ENV)
    def test_full_run_within_2x_and_covers_all_rows(self):
        rows = self._run_bench("")
        self.assertEqual(violations(rows, self.base), [])
        self.assertEqual({r["target"] for r in rows},
                         {r["target"] for r in self.base["rows"]},
                         "实跑 target 集与基线行集不一致——基线须随 bench.py 同步重归档")
        self._assert_notes_synced(rows)          # 全量 17 行 note 逐字对表


class TestVarianceFailureRow(unittest.TestCase):
    """T-Variance-Fail 回归（评审必改）：--variance N>1 下单点失败不丢整份报告。

    bench.py main 的 except 分支对失败 target 记 row(name,-1.0,…)（单轮形状，
    无 median/range 键）；variance 口径的人读表（_print_table rounds>1）读
    median/range 列——修复前 KeyError 令整份报告与其余 target 的测量全弃，
    与 except 分支自述不变量「单点失败不让整份基线缺失」直接矛盾。
    merge_rounds 轮间错位 ValueError（target 名单断言）走同一条 except
    失败行路径，同根一并覆盖。默认单轮口径（--json 与表格）不受影响：
    except 分支的补键以 args.variance>1 为闸，N=1 行形状逐字不变。
    """

    @classmethod
    def setUpClass(cls):
        cls.bench = _load_bench()

    def _run_main(self, fn, *argv: str) -> tuple[int, str]:
        """以单个假 target 进程内跑 bench main（沙盒/清理与真跑同路径，
        TARGETS 换成假名单避免触真测量），回 (exit 码, stdout 全文)。"""
        self.bench.TARGETS = [("fake_target", fn)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.bench.main(list(argv))
        return code, out.getvalue()

    def test_target_exception_keeps_variance_table(self):
        def boom():
            raise RuntimeError("Boom")

        code, out = self._run_main(boom, "--variance", "2")
        self.assertEqual(code, 1)                # 失败行 ms=-1.0 → bench 自身红
        self.assertIn("执行失败：RuntimeError: Boom", out)
        self.assertIn("总耗时", out)             # 表尾在——修复前 KeyError 到不了这里

    def test_failure_row_carries_median_range_in_variance_json(self):
        def boom():
            raise RuntimeError("Boom")

        code, out = self._run_main(boom, "--variance", "2", "--json")
        self.assertEqual(code, 1)
        (fail,) = json.loads(out)
        self.assertEqual(fail["target"], "fake_target")
        self.assertEqual(fail["ms"], -1.0)
        self.assertEqual(fail["median"], -1.0)   # 失败标记与 ms 同值（口径同形状）
        self.assertEqual(fail["range"], 0.0)     # 无轮可比，全距 0.0
        # 评审残余（S_eff=84）：失败行须与 merge_rounds 成功行同 8 键形状——
        # rounds/min/max 不补则 --json 第三方按 docstring 形状读失败行仍 KeyError。
        self.assertEqual(set(fail), {"target", "ms", "note", "rounds",
                                     "median", "min", "max", "range"})
        self.assertEqual(fail["rounds"], 2)      # 配置轮数如实回显
        self.assertEqual(fail["min"], -1.0)      # 无成功轮可计量，与失败标记同值
        self.assertEqual(fail["max"], -1.0)      # （max-min=0.0 与 range 自洽）

    def test_merge_rounds_mismatch_keeps_variance_table(self):
        # 同根：轮间 target 名单错位 → variance.merge_rounds ValueError
        # （target 名单断言），同样落 except 失败行，表不许丢。
        rounds = {"n": 0}

        def drift():
            rounds["n"] += 1
            name = "fake_target" if rounds["n"] == 1 else "fake_target_drift"
            return [{"target": name, "ms": 1.0, "note": "第 %d 轮" % rounds["n"]}]

        code, out = self._run_main(drift, "--variance", "2")
        self.assertEqual(code, 1)
        self.assertIn("执行失败：ValueError", out)
        self.assertIn("总耗时", out)

    def test_merge_rounds_mismatch_raises(self):
        # variance.merge_rounds 直测：轮间错位即抛错，宁停不凑。
        with self.assertRaises(ValueError):
            self.bench.variance.merge_rounds(
                [[{"target": "a", "ms": 1.0, "note": ""}],
                 [{"target": "b", "ms": 1.0, "note": ""}]])

    def test_merge_rounds_note_drift_raises(self):
        # 评审必改：note 此前一律取第 1 轮、2..N 轮静默丢弃——note 内嵌对账计数
        # （如 read_text=N）轮间漂移时合并行无告警、只报第 1 轮口径。升格为逐字
        # 一致断言（variance.merge_rounds），漂移即 ValueError 落 bench except
        # 失败行路径，与 target 错位同款宁停不凑。
        with self.assertRaises(ValueError) as cm:
            self.bench.variance.merge_rounds(
                [[{"target": "a", "ms": 1.0, "note": "read_text=3"}],
                 [{"target": "a", "ms": 2.0, "note": "read_text=4"}]])
        self.assertIn("note", str(cm.exception))
        self.assertIn("read_text=4", str(cm.exception))    # 漂移轮的口径回显

    def test_merge_rounds_identical_notes_merge(self):
        # 同锚的绿路径：note 逐字一致（bench 装配确定性的常态）必须照常聚合，
        # 不因新断言误红。
        merged = self.bench.variance.merge_rounds(
            [[{"target": "a", "ms": 1.0, "note": "read_text=3"}],
             [{"target": "a", "ms": 3.0, "note": "read_text=3"}]])
        self.assertEqual(merged[0]["target"], "a")
        self.assertEqual(merged[0]["ms"], 2.0)             # 中位
        self.assertEqual(merged[0]["note"], "read_text=3")

    def test_merge_rounds_round_volatile_slot_merges(self):
        # 评审必改 S_eff=73：轮内确定、仅轮间漂的槽位（health 计数——第 1 轮
        # 冷路径 1/300、第 2 轮起 scandir 签名缓存归零 0/0，实测轮间必漂）在
        # merge_rounds 按值槽归一后照常聚合——修复前逐字断言结构性 exit 1
        # （--only health_double_read_detail --variance 2 复现）。合并行 note
        # 取第 1 轮（冷路径计数与单跑口径逐字同形，重归档基线仍可对表）。
        r1 = self.bench.row("health_double_read_detail", 9.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=1 次、"
                            "detail 文件 read_text=300（修复判据 = 1 次 + 1×300）")
        r2 = self.bench.row("health_double_read_detail", 8.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=0 次、"
                            "detail 文件 read_text=0（修复判据 = 1 次 + 1×300）")
        merged = self.bench.variance.merge_rounds([[r1], [r2]])
        self.assertEqual(merged[0]["ms"], 8.5)             # 中位
        self.assertEqual(merged[0]["note"], r1["note"])    # 第 1 轮口径

    def test_merge_rounds_fixed_text_drift_still_raises(self):
        # 同锚的红路径：值槽只通配登记段，固定文本段（修复判据 = 1 次 + 1×300）
        # 漂移仍逐字失配——归一不许把「宁停不凑」放宽成「整行通配」。
        r1 = self.bench.row("health_double_read_detail", 9.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=1 次、"
                            "detail 文件 read_text=300（修复判据 = 1 次 + 1×300）")
        r2 = self.bench.row("health_double_read_detail", 8.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=0 次、"
                            "detail 文件 read_text=0（修复判据 = 2 次 + 2×300）")
        with self.assertRaises(ValueError) as cm:
            self.bench.variance.merge_rounds([[r1], [r2]])
        self.assertIn("2 次 + 2×300", str(cm.exception))   # 漂移轮口径回显

    def test_note_slot_scope_semantics_pinned(self):
        # 两档语义钉死（单源 tools/variance.py）：每跑必变档（cli_startup）在
        # 单跑口径就归一；轮内确定档（health）单跑口径**逐字返回**（护栏对基线
        # 仍钉死计数值），只在 cross_round=True（merge_rounds 口径）归一。
        health = "对账 load_detail=1 次、detail 文件 read_text=300"
        self.assertEqual(_normalize_note("health_double_read_detail", health),
                         health, "轮内确定槽位漏进单跑口径（护栏对基线的逐字钉死被通配）")
        self.assertNotEqual(
            _normalize_note("health_double_read_detail", health,
                            cross_round=True),
            health, "轮间口径没吃轮内确定槽位（--variance 会再 exit 1）")
        self.assertNotEqual(
            _normalize_note("cli_startup_import_chain",
                            "裸解释器 `python -c pass` 中位 27.5 ms → "
                            "CLI 自身开销 ≈ 5.2 ms"),
            "裸解释器 `python -c pass` 中位 27.5 ms → CLI 自身开销 ≈ 5.2 ms",
            "每跑必变槽位在单跑口径没归一（重归档-重跑流程再不收敛）")

    def test_print_table_survives_single_round_failure_row(self):
        # 评审复现路径直打：单轮形状失败行进 rounds>1 的表，回退单轮格式，
        # 不再 KeyError（主路径失败行已由 main except 补齐，此处兜底行形状）。
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.bench._print_table(
                [self.bench.row("fake_target", -1.0,
                                "执行失败：RuntimeError: Boom")], 1.0, rounds=2)
        self.assertIn("fake_target", buf.getvalue())
        self.assertIn("-1.000", buf.getvalue())

    def test_legal_negative_slope_row_does_not_fail_exit_gate(self):
        # 斜率行专口的 bench 侧半边（2026-11-15 收口）：合法负斜率（p50 全在
        # 抖动带内时拟合可过 0，护栏 ==-1.0 单判失败、其余负值照常绿）不得把
        # bench exit 闸门打成 1——修复前 exit 闸门 all(ms>=0) 把合法负斜率与
        # 失败行同判，T-Live 的 returncode 断言先于 violations() 红，负值合法
        # 口径到不了判据（实测间歇 flakes）。失败行（-1.0）照旧 exit 1。
        self.bench.TARGETS = [("scale_curve@1M", lambda: [
            self.bench.row("scale_curve@1M", -0.086, "合法负斜率（抖动带内）")])]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.bench.main(["--json"])
        self.assertEqual(code, 0, "合法负斜率行被 exit 闸门拦成 bench 红")
        self.assertEqual(json.loads(out.getvalue())[0]["ms"], -0.086)


if __name__ == "__main__":
    unittest.main(verbosity=2)
