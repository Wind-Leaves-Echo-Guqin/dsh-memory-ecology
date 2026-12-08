#!/usr/bin/env python3
"""evals/registry 一致性测试（v3.5.0 · M0 评测地基）。

守三件事（对应工作项验收口径；v3.5.0-pre 剥离：⑧⑨㊱ 三轴转未交付，
注册表收缩为 44 维——GLYPHS/GRADES/LEDGER 钉同步收缩，蓝图侧 §9 全表
47 行保持原文不动，收缩只发生在 pre 注册表面）：
  1. **恰 44 行**：registry.json 恰 44 维、维标 ①…㊼（除被剥离的 ⑧⑨㊱）
     不多不少不重不乱序；
  2. **每行命令可解析**：shlex 拆得开、解释器起手、旗标要么无值要么带值；
  3. **等级账与蓝图 §0/§9 逐维一致**：蓝图是自然语言，机器读不了——所以这里
     硬编码蓝图 r3（2026-11-12）的 §9 逐维等级与 §0 等级总账（A=6/B=23/C=15，
     pre 收缩后口径），注册表任何一处漂移（改等级、改行序、增删维）都会被
     本文件拦下。

运行：python tests/test_eval_registry.py
"""
from __future__ import annotations

import json
import re
import shlex
import importlib.util
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from evals import registry as reg  # noqa: E402

# 蓝图 §9 的行序（①…㊼；pre 收缩：⑧⑨㊱ 三轴转未交付不入表，44 个）。
GLYPHS = (
    "①②③④⑤⑥⑦⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    "㉑㉒㉓㉔㉕㉖㉗㉘㉙㉚㉛㉜㉝㉞㉟㊲㊳㊴㊵㊶㊷㊸㊹㊺㊻㊼"
)

# 蓝图 §9 「等级」列逐维原值（含 A* 与 B→A 两种带修饰写法）。
GRADES_S9 = {
    "①": "A", "②": "A", "③": "B", "④": "B", "⑤": "B", "⑥": "C",
    "⑦": "B", "⑩": "B", "⑪": "B", "⑫": "C",
    "⑬": "B", "⑭": "C", "⑮": "C", "⑯": "C", "⑰": "B", "⑱": "B→A",
    "⑲": "B", "⑳": "B", "㉑": "A", "㉒": "A*", "㉓": "A", "㉔": "A",
    "㉕": "C", "㉖": "B", "㉗": "C", "㉘": "B", "㉙": "B", "㉚": "B",
    "㉛": "C", "㉜": "B", "㉝": "C", "㉞": "B", "㉟": "B",
    "㊲": "B", "㊳": "C", "㊴": "B", "㊵": "B", "㊶": "C", "㊷": "C",
    "㊸": "B", "㊹": "C", "㊺": "C", "㊻": "C", "㊼": "B",
}

# 蓝图 §0 等级总账（r3）：A=6 / B=26 / C=15（A* 记 A、B→A 记 B）；
# pre 收缩后 B=23（⑧⑨㊱ 转未交付）。
LEDGER_S0 = {
    "A": "①②㉑㉒㉓㉔",
    "B": "③④⑤⑦⑩⑪⑬⑰⑱⑲⑳㉖㉘㉙㉚㉜㉞㉟㊲㊴㊵㊸㊼",
    "C": "⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺",
}


class TestRegistryShape(unittest.TestCase):
    """口径一：registry 恰 44 行（pre 收缩口径）、行序与蓝图 §9 同构。"""

    def setUp(self):
        self.dims = reg.load()

    def test_exactly_44_dims(self):
        self.assertEqual(len(self.dims), 44)

    def test_glyph_order_matches_blueprint(self):
        self.assertEqual([d["glyph"] for d in self.dims], list(GLYPHS))

    def test_names_unique_nonempty(self):
        names = [d["name"] for d in self.dims]
        self.assertTrue(all(names))
        self.assertEqual(len(set(names)), 44)


class TestCommandsParseable(unittest.TestCase):
    """口径二：每行命令可解析（shlex + 解释器起手 + 旗标带值）。"""

    def setUp(self):
        self.dims = reg.load()

    def test_every_command_shlex_parses(self):
        for dim in self.dims:
            with self.subTest(glyph=dim["glyph"]):
                argv = shlex.split(dim["command"])  # 解析失败会抛 ValueError
                self.assertEqual(argv[0], "python")
                self.assertGreaterEqual(len(argv), 2)

    def test_flags_carry_values(self):
        # 单源：无值旗标以 evals/registry.VALUELESS_FLAGS 为准，不在测试里复制一份。
        valueless = reg.VALUELESS_FLAGS
        for dim in self.dims:
            argv = shlex.split(dim["command"])
            for i, token in enumerate(argv):
                if token.startswith("--") and token not in valueless:
                    with self.subTest(glyph=dim["glyph"], flag=token):
                        self.assertTrue(
                            i + 1 < len(argv) and not argv[i + 1].startswith("--"),
                            f"{dim['glyph']} 旗标 {token} 缺值")

    def test_suite_values_nonempty(self):
        """--suite 的值按逗号分节后每节非空、无夹带空格（eval.py 按此约定切）。"""
        for dim in self.dims:
            argv = shlex.split(dim["command"])
            for i, token in enumerate(argv):
                if token == "--suite":
                    with self.subTest(glyph=dim["glyph"]):
                        value = argv[i + 1]
                        self.assertEqual(value, value.strip())
                        parts = value.split(",")
                        self.assertTrue(all(parts), dim["command"])


class TestGradeLedger(unittest.TestCase):
    """口径三：等级账与蓝图 §0/§9 逐维一致。"""

    def setUp(self):
        self.dims = reg.load()

    def test_raw_grades_match_blueprint_s9(self):
        for dim in self.dims:
            with self.subTest(glyph=dim["glyph"]):
                self.assertEqual(dim["grade"], GRADES_S9[dim["glyph"]])

    def test_ledger_matches_blueprint_s0(self):
        # §0 清单不按 §9 行序排（C 级里 ㉕㊳㉛㊺ 挪在尾部）——按集合比对，序不进账。
        ledger = reg.grade_ledger()
        self.assertEqual(set(ledger), {"A", "B", "C"})
        for base, glyphs in LEDGER_S0.items():
            with self.subTest(grade=base):
                self.assertEqual(sorted(ledger[base]), sorted(glyphs))

    def test_ledger_counts(self):
        ledger = reg.grade_ledger()
        self.assertEqual({k: len(v) for k, v in ledger.items()},
                         {"A": 6, "B": 23, "C": 15})   # pre 收缩：B=26−3

    def test_grade_base_mapping(self):
        self.assertEqual(reg.grade_base("A*"), "A")
        self.assertEqual(reg.grade_base("B→A"), "B")
        self.assertEqual(reg.grade_base("A"), "A")
        self.assertEqual(reg.grade_base("C"), "C")


class TestValidateGuards(unittest.TestCase):
    """注册表自身的防线：改坏会被 validate() 当场拦下。"""

    def test_wrong_count_rejected(self):
        dims = reg.load()
        with self.assertRaises(reg.RegistryError):
            reg.validate(dims[:-1])

    def test_duplicate_glyph_rejected(self):
        dims = reg.load()
        dims[1]["glyph"] = dims[0]["glyph"]
        with self.assertRaises(reg.RegistryError):
            reg.validate(dims)

    def test_illegal_grade_rejected(self):
        dims = reg.load()
        dims[0]["grade"] = "S"
        with self.assertRaises(reg.RegistryError):
            reg.validate(dims)

    def test_unparseable_command_rejected(self):
        dims = reg.load()
        dims[0]["command"] = "python tools/eval.py --suite"
        with self.assertRaises(reg.RegistryError):
            reg.validate(dims)

    def test_missing_field_rejected(self):
        dims = reg.load()
        dims[0]["criteria"] = ""
        with self.assertRaises(reg.RegistryError):
            reg.validate(dims)


class TestCommandFilesTracked(unittest.TestCase):
    """口径四：每维命令指向的 .py 判定面文件必须已入库（评审必改 2026-11-28
    入闸完整性，S_eff=78）。修前 ⑪/⑲/㉜（test_slo_contract / test_review /
    test_routes，本批实扫另及 ㉕ smoke_matrix）四处命令指向未跟踪文件——按
    tracked-only 形态（git add -u）提交则入闸后闸门命令指向库外文件，registry
    声明面与库内现实断裂（fresh clone 上 FileNotFoundError，运行时炸出来方向
    安全但配对无人钉）。此处对 git 索引钉配对：每维命令的 .py 路径都必须
    tracked（staged 或 committed 都算），判定面文件漏提交即在本测试显形，等
    不到入闸后运行时。git 不可用的环境（无 .git 的分发包）跳过——照
    test_bench_guardrail.test_bench_module_level_deps_are_tracked 先例。
    """

    def test_every_command_py_file_is_tracked(self):
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        p = subprocess.run(["git", "ls-files"], cwd=str(REPO),
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        tracked = set(p.stdout.split())
        self.assertTrue(tracked, "git ls-files 无输出——索引异常，配对钉失真")
        for dim in reg.load():
            for tok in shlex.split(dim["command"]):
                if not tok.endswith(".py"):
                    continue
                with self.subTest(glyph=dim["glyph"], file=tok):
                    self.assertIn(tok, tracked,
                                  "%s 未入库（staged 或 committed 都算）——闸门"
                                  " %s 判定面命令指向库外文件，registry 声明面与"
                                  "库内现实断裂" % (tok, dim["glyph"]))

    def test_suite_dispatch_targets_are_tracked(self):
        # 钉子扩一层（评审必改 2026-11-30 S_eff=85）：tools/eval.py 把 --suite
        # 外部套件 importlib 直载分发到 evals/<模块>.py（_EXTERNAL_SUITE_
        # MODULES 单源）——只钉命令自身的 .py token 时，分发目标漏提交同样
        # 造成「闸门命令指向库外文件」断裂（修前 evals/evolve.py 等六个分发
        # 目标全部未跟踪，fresh clone 上 ⑫/㊳/㊶/㊷/㉛/㊹ 六闸 import 即炸，
        # 上一轮钉子只完成一半）。此处解析每维 --suite 的分发目标模块文件
        # 并钉 tracked（staged 或 committed 都算）；非外部套件名（内置分发
        # 面/all）不在映射 → 无文件面可钉，跳过。spec 直载形态与 test_eval_
        # harness 同款（模块级仅 sys.path 注入，无副作用）；git 不可用同
        # 上款先例跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        spec = importlib.util.spec_from_file_location(
            "eco_eval_tools", REPO / "tools" / "eval.py")
        eval_tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(eval_tools)
        p = subprocess.run(["git", "ls-files"], cwd=str(REPO),
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        tracked = set(p.stdout.split())
        self.assertTrue(tracked, "git ls-files 无输出——索引异常，配对钉失真")
        seen = set()
        for dim in reg.load():
            argv = shlex.split(dim["command"])
            if "--suite" not in argv:
                continue
            for suite in argv[argv.index("--suite") + 1].split(","):
                mod = eval_tools._EXTERNAL_SUITE_MODULES.get(suite)
                if mod is None:          # 内置分发面（eval.py 单源），无文件钉
                    continue
                rel = "evals/%s.py" % mod
                if rel in seen:
                    continue
                seen.add(rel)
                with self.subTest(glyph=dim["glyph"], suite=suite, file=rel):
                    self.assertIn(rel, tracked,
                                  "%s 未入库（staged 或 committed 都算）——闸门"
                                  " %s 的 --suite %s 经 tools/eval.py 分发到此"
                                  "模块，漏提交=闸门命令指向库外文件"
                                  % (rel, dim["glyph"], suite))

    def test_corpus_files_are_tracked(self):
        # 钉子再扩一层（M4-G2 二轮必改，S_eff=82）：冻结语料文件本体必须
        # 已入库——manifest.json 已声明 frozen 的族（curriculum/skills，带
        # corpus_sha256）由 tracked 的 curriculum.py/skills.py 按 fail-closed
        # 从对应目录加载（curriculum.py 冻结语料段「随 git 入库」自述，
        # _read_json OSError→RuntimeError 拒跑），修前
        # evals/corpora/curriculum|skills|improve_tasks_v1 三目录整族未
        # 跟踪（git status ?? 实证），fresh clone 上 eval-curriculum/
        # eval-skills 两闸门即断；improve_tasks_v1 同理（selfimprove.py
        # _load_corpus fail-closed，虽未登记 manifest，同一「语料在库外」
        # 断裂）。此处把 evals/corpora/ 下全部语料文件（manifest.json
        # 登记面与 __pycache__ 产物除外）钉 tracked（staged 或 committed
        # 都算）——语料面漏提交从此与模块面同一张网。git 不可用同上款
        # 先例跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        p = subprocess.run(["git", "ls-files"], cwd=str(REPO),
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        tracked = set(p.stdout.split())
        self.assertTrue(tracked, "git ls-files 无输出——索引异常，配对钉失真")
        corpora = REPO / "evals" / "corpora"
        for f in sorted(corpora.rglob("*")):
            if not f.is_file() or "__pycache__" in f.parts or f.suffix == ".pyc":
                continue
            rel = f.relative_to(REPO).as_posix()
            if rel == "evals/corpora/manifest.json":
                continue
            with self.subTest(file=rel):
                self.assertIn(rel, tracked,
                              "%s 未入库（staged 或 committed 都算）——冻结"
                              "语料本体在库外，fail-closed 加载方（curriculum/"
                              "skills/selfimprove 等按 manifest/常量目录直读）"
                              "在 fresh clone 上闸门即断" % rel)

    def test_data_dependency_files_are_tracked(self):
        # 钉子再扩一层（M4-G2 组修第3轮必改②）：tracked 文件引用的**非 .py
        # 数据依赖**必须已入库——修前两处同型断裂（均在 HEAD 树即断）：
        # ①specs/eco-bundle-format.md 整目录未跟踪，而 M6-G2 交付的
        # test_bundle.py TestFormatSpec（3e1c559 落库）断言 spec 在场并互钉
        # 代码常量——fresh clone 上 bundle 组 T9 即红；②training/ 整包未
        # 跟踪，而 tracked 的 evals/model_tiers.py 模块级裸 import training
        # 三件——fresh clone 上 eval-model-tiers 组 import 即断。既有两张网
        # （语料面/套件分发面）都扫不到这两处。此处把 specs/ 与 training/
        # 两树全部文件（__pycache__/.pyc 除外）钉 tracked；「tracked 文件
        # 引用数据依赖」的通用依赖网（扫描 import/路径字面量）属后续扩展，
        # 不在本钉（如实登记，不假装已通用化）。git 不可用同上款先例跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        p = subprocess.run(["git", "ls-files"], cwd=str(REPO),
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        self.assertEqual(p.returncode, 0, p.stderr)
        tracked = set(p.stdout.split())
        self.assertTrue(tracked, "git ls-files 无输出——索引异常，配对钉失真")
        for top in ("specs", "training"):
            for f in sorted((REPO / top).rglob("*")):
                if not f.is_file() or "__pycache__" in f.parts \
                        or f.suffix == ".pyc":
                    continue
                rel = f.relative_to(REPO).as_posix()
                with self.subTest(file=rel):
                    self.assertIn(rel, tracked,
                                  "%s 未入库（staged 或 committed 都算）——"
                                  "tracked 判定面的数据依赖在库外，fresh "
                                  "clone 上引用它的组即断" % rel)


class TestCriteriaAnchoredToBlueprintS9(unittest.TestCase):
    """口径五：criteria 文本 ↔ 蓝图 §9「判据」列逐字对账（2026-12-01 组修批
    评审必改②）。现状只钉等级/维标/账（口径一/三）不盖 criteria 文本——
    registry ㊳ 判据（M7-G3 第2轮⑦ 补 hit@1 ≥0.95 独立门）改了、蓝图 §9 行
    1299 未回填，连续两轮评审遗留；「蓝图 §9 判据列逐字保留」声明对该行失真
    且 criteria 漂移无闸把守。本钉**直读蓝图原文**（机器解析 §9 表行，不手
    抄——蓝图行回漂/回填回潮都翻红），已回填行逐字相等。

    覆盖面如实登记（不假装已通用）：全列逐字对账探针实测 30/47 行不等——
    registry 判据列对多数维是**扩写口径**（实现面注记/留账/评审必改出处，
    如 ⑪/㉜ 的契约测试判定面注记、㉗ 的实况留账），蓝图 §9 判据列是浓缩原
    文；把 30 行逐字拉平=逐行改蓝图（人工+留痕），属蓝图升级批次，不在本
    钉。已回填对账的维入 PINNED_CRITERIA_GLYPHS 名单（扩一批登记一批）；
    名单外行里**经改写的判据行**（评审必改 2026-12-01 S_eff=60 ④：㊹ 收窄
    未入名单时机器对账拦不住 criteria 文本改写）走第二面 FROZEN_CRITERIA_
    TEXT——registry 侧扩写口径、蓝图 §9 行保持浓缩原文的行逐字冻结在测试
    侧，改写即红（改判据=授权登记+本钉同步改写+CHANGELOG 留账）；其余
    未改写行的对账闸=registry.validate 内部锚 + 上方各口径。
    """

    # 已完成「registry criteria ↔ 蓝图 §9 判据列」逐字回填对账的维。
    # ㊹（评审必改 2026-12-01 S_eff=60 ④）：收窄文本与蓝图 §9 行 1305 逐字
    # 一致（本批 python 实测），入名单即机器钉；收窄口径的仲裁确认仍悬置
    # （CHANGELOG 仲裁悬置条目）——本钉冻结的是**已登记现文**防静默改写，
    # 不代仲裁裁决（仲裁翻案时随批改两侧+本名单）。
    PINNED_CRITERIA_GLYPHS = ("㊳", "㊹")

    # 判据改写行全文冻结（registry 侧扩写、蓝图 §9 行未回填——逐字钉不
    # 适用，改写即红；文本抄自 registry.json 现文，授权出处随行注）。
    FROZEN_CRITERIA_TEXT = {
        # M8-G1 评审批④（2026-11-24 评审必改：死分发改指契约测试）。
        "⑪": ("SLO 注入+遍历；sla-violated 必红（契约测试判定面，M8-G1-4："
              "tests/test_slo_contract.py T-Traversal 遍历+T-Inject 注入必红；"
              "2026-11-24 评审必改：原 --suite slo-injection 为死分发，改指已"
              "存在的契约测试——isolation/leak matrix 同款命令形态）"),
        # M8-G1 评审批④（2026-11-24 评审必改：死分发改指契约测试）。
        "㉜": ("路由三态断言；成本落账（契约测试判定面，M8-G1-3："
              "tests/test_routes.py 三态逐态钉+route_cost 落账对账；"
              "2026-11-24 评审必改：原 --suite router-contract 为死分发，"
              "改指已存在的契约测试）"),
    }

    def _s9_criteria_by_glyph(self) -> dict:
        text = (REPO / "docs" / "超越SOTA蓝图-v3.5.0-设计.md").read_text(
            encoding="utf-8")
        rows = {}
        for line in text.splitlines():
            m = re.match(r"^\| ([①-㊿]) \| ([ABC][^|]*) \| (.+) \| (.+) \|$",
                         line)
            if m:
                rows[m.group(1)] = m.group(4).strip()
        self.assertEqual(len(rows), 47, "蓝图 §9 表行解析数 ≠ 47——表行漂移")
        return rows

    def test_pinned_criteria_verbatim_match_blueprint_s9(self):
        rows = self._s9_criteria_by_glyph()
        self.assertTrue(self.PINNED_CRITERIA_GLYPHS,
                        "逐字对账钉名单为空=钉子空转（假绿拦截）")
        by_glyph = {d["glyph"]: d for d in reg.load()}
        for glyph in self.PINNED_CRITERIA_GLYPHS:
            with self.subTest(glyph=glyph):
                self.assertIn(glyph, rows)
                self.assertEqual(by_glyph[glyph]["criteria"], rows[glyph],
                                 "%s registry criteria 与蓝图 §9 判据列不逐字"
                                 "一致——任一侧漂移必红（改判据=改蓝图人工+"
                                 "留痕再同步另一侧）" % glyph)

    def test_frozen_criteria_text_drift_red(self):
        """判据改写行全文冻结（评审必改 2026-12-01 S_eff=60 ④第二面）：
        registry 侧扩写口径、蓝图 §9 行保持浓缩原文的行——逐字钉机制
        盖不住，criteria 文本此前可静默改写不留账；全文冻结在测试侧后，
        任何改写（含收窄/放宽/注记增删）= 红，须授权登记+本钉同步改写
        +CHANGELOG 留账后随批更新。"""
        self.assertTrue(self.FROZEN_CRITERIA_TEXT,
                        "冻结名单为空=钉子空转（假绿拦截）")
        by_glyph = {d["glyph"]: d for d in reg.load()}
        for glyph, text in self.FROZEN_CRITERIA_TEXT.items():
            with self.subTest(glyph=glyph):
                self.assertEqual(by_glyph[glyph]["criteria"], text,
                                 "%s criteria 文本漂移——判据改写行被机器"
                                 "冻结（改判据=授权登记+本钉同步+留账）"
                                 % glyph)


if __name__ == "__main__":
    unittest.main(verbosity=2)
