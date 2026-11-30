#!/usr/bin/env python3
"""evals/registry 一致性测试（v3.5.0 · M0 评测地基）。

守三件事（对应工作项验收口径）：
  1. **恰 47 行**：registry.json 恰 47 维、维标 ①…㊼ 不多不少不重不乱序；
  2. **每行命令可解析**：shlex 拆得开、解释器起手、旗标要么无值要么带值；
  3. **等级账与蓝图 §0/§9 逐维一致**：蓝图是自然语言，机器读不了——所以这里
     硬编码蓝图 r3（2026-11-12）的 §9 逐维等级与 §0 等级总账（A=6/B=26/C=15），
     注册表任何一处漂移（改等级、改行序、增删维）都会被本文件拦下。

运行：python tests/test_eval_registry.py
"""
from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from evals import registry as reg  # noqa: E402

# 蓝图 §9 的行序（①…㊼，47 个）。
GLYPHS = (
    "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    "㉑㉒㉓㉔㉕㉖㉗㉘㉙㉚㉛㉜㉝㉞㉟㊱㊲㊳㊴㊵㊶㊷㊸㊹㊺㊻㊼"
)

# 蓝图 §9 「等级」列逐维原值（含 A* 与 B→A 两种带修饰写法）。
GRADES_S9 = {
    "①": "A", "②": "A", "③": "B", "④": "B", "⑤": "B", "⑥": "C",
    "⑦": "B", "⑧": "B", "⑨": "B", "⑩": "B", "⑪": "B", "⑫": "C",
    "⑬": "B", "⑭": "C", "⑮": "C", "⑯": "C", "⑰": "B", "⑱": "B→A",
    "⑲": "B", "⑳": "B", "㉑": "A", "㉒": "A*", "㉓": "A", "㉔": "A",
    "㉕": "C", "㉖": "B", "㉗": "C", "㉘": "B", "㉙": "B", "㉚": "B",
    "㉛": "C", "㉜": "B", "㉝": "C", "㉞": "B", "㉟": "B", "㊱": "B",
    "㊲": "B", "㊳": "C", "㊴": "B", "㊵": "B", "㊶": "C", "㊷": "C",
    "㊸": "B", "㊹": "C", "㊺": "C", "㊻": "C", "㊼": "B",
}

# 蓝图 §0 等级总账（r3）：A=6 / B=26 / C=15（A* 记 A、B→A 记 B）。
LEDGER_S0 = {
    "A": "①②㉑㉒㉓㉔",
    "B": "③④⑤⑦⑧⑨⑩⑪⑬⑰⑱⑲⑳㉖㉘㉙㉚㉜㉞㉟㊱㊲㊴㊵㊸㊼",
    "C": "⑥⑫⑭⑮⑯㉗㉝㊶㊷㊹㊻㉕㊳㉛㊺",
}


class TestRegistryShape(unittest.TestCase):
    """口径一：registry 恰 47 行、行序与蓝图 §9 相同。"""

    def setUp(self):
        self.dims = reg.load()

    def test_exactly_47_dims(self):
        self.assertEqual(len(self.dims), 47)

    def test_glyph_order_matches_blueprint(self):
        self.assertEqual([d["glyph"] for d in self.dims], list(GLYPHS))

    def test_names_unique_nonempty(self):
        names = [d["name"] for d in self.dims]
        self.assertTrue(all(names))
        self.assertEqual(len(set(names)), 47)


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
                         {"A": 6, "B": 26, "C": 15})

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
