#!/usr/bin/env python3
"""R4 · runner 零正则（M1-G1-3）—— 四门 runner（gates.py）不再有正则解析面。

蓝图 §5 M2a：「统一账表 + 动作枚举 CHECK + runner 零正则（动作枚举约束）」。
本文件守住其中的 runner 侧判据，三件事：

  T-Zero  源扫描断言：gates.py 真代码（剥 docstring/注释）里没有任何正则解析
          （无 `import re`、无 `re.*` 调用、无模块级属性 re）——docstring 引用
          旧写法是说明历史，不算解析面，所以要剥（与 test_core 同口径）；
  T-Hist  `_has_hist_date` 与旧正则**逐位等价**：钉样例 + 种子随机差分 sweep
          （测试侧用正则做参照物是允许的——约束在 runner，不在测试）；
  T-Mark  候选终态改**动作枚举约束**：`_is_marked_candidate` 按点号段对枚举
          判成员（旧 `_MARKED_RE` 的全部识别形态都保留），`_mark_candidate`
          就地拒绝枚举外的动作；末组走真实门③ 管线，确认行为不变。

运行：python tests/test_r4_runner.py
"""
from __future__ import annotations

import contextlib
import io
import json
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import gates, store  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402

# 旧实现的两个正则解析面（改动前的逐字原文）——这里只做**参照物**。
OLD_HIST_DATE = re.compile(
    r"(?:19\d{2}|20[0-2]\d)年|(?:19\d{2}|20(?:0\d|1\d|2[0-5]))[-/.年]\d{1,2}")
OLD_MARKED = re.compile(r"\.(?:promoted|rejected|approved)(?:\.|$)")

GATES_SRC = (SRC / "memory_ecology" / "gates.py").read_text(encoding="utf-8")


def _code_only(src: str) -> str:
    """剥掉 docstring 与注释行，只留真代码（同 test_core 单源断言的剥法）。"""
    code = re.sub(r'""".*?"""', "", src, flags=re.S)
    code = re.sub(r"'''.*?'''", "", code, flags=re.S)
    return "\n".join(ln for ln in code.splitlines()
                     if not ln.strip().startswith("#"))


class TZeroRegex(unittest.TestCase):
    """源扫描断言：runner 的解析面里没有正则。"""

    def test_no_import_re_in_code(self):
        code = _code_only(GATES_SRC)
        hits = [ln.strip() for ln in code.splitlines() if re.search(r"\bimport\s+re\b", ln)]
        self.assertEqual(hits, [], "gates.py 仍 import re：%s" % hits)

    def test_no_re_call_in_code(self):
        code = _code_only(GATES_SRC)
        # 调用形态（带左括号）+ 常见旗标/类型引用，覆盖 re 模块的全部常用面
        hits = [ln.strip() for ln in code.splitlines()
                if re.search(r"\bre\.(compile|search|match|fullmatch|sub|split|"
                             r"findall|finditer|escape|Match|Pattern|I|S|M)\b", ln)]
        self.assertEqual(hits, [], "gates.py 真代码里仍有正则解析：%s" % hits)

    def test_module_has_no_re_attribute(self):
        import memory_ecology.gates as g
        self.assertFalse(hasattr(g, "re"),
                         "gates 模块顶层仍持有 re——零正则口径被绕回")
        self.assertFalse(hasattr(g, "_MARKED_RE"),
                         "旧的正则解析面 _MARKED_RE 还在")

    def test_terminal_action_enum_exists(self):
        self.assertEqual(gates._CAND_TERMINAL,
                         {"promoted", "rejected", "approved"},
                         "候选终态动作枚举漂移（_is_marked_candidate 与 "
                         "_mark_candidate 共用这一份）")


class THistDateEquivalence(unittest.TestCase):
    """`_has_hist_date` 与旧正则逐位等价（语义钉住，行为不变）。"""

    POS = ["1998年", "2025-3", "2024/12", "2020.5", "2025年3", "1949年10月",
           "abc 2026年！", "2025年", "19２３年", "1900年01月02日", "2019-06",
           "2025.11.13 备注", "见2019/7/4的记录", "端口 8080 于2019.6启用",
           "x2025-3y", "202５年", "2029年"]
    NEG = ["2026-3", "2030年", "9999年", "1000年", "2025", "2025-",
           "999", "", "年2025", "20-25", "19998年", "年", "hello world",
           "19a5年", "20１９年", "１９９８年", "20251", "19-20２5-3"]

    def test_pinned_cases_match_old_regex(self):
        for t in self.POS + self.NEG:
            self.assertEqual(gates._has_hist_date(t), bool(OLD_HIST_DATE.search(t)),
                             "样例与旧正则不等价：%r" % t)
        self.assertTrue(all(gates._has_hist_date(t) for t in self.POS))
        self.assertFalse(any(gates._has_hist_date(t) for t in self.NEG))

    def test_random_differential_vs_old_regex(self):
        """种子随机差分：小字母表（含全角数字/分隔符/年字）穷举式碰撞。"""
        alphabet = ["0", "1", "2", "5", "9", "年", "-", "/", ".", "a",
                    "１", "２", "７", "19", "20", "２５"]
        rng = random.Random(7)
        for _ in range(20000):
            t = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 8)))
            self.assertEqual(gates._has_hist_date(t), bool(OLD_HIST_DATE.search(t)),
                             "随机差分不等价：%r" % t)

    def test_none_and_empty(self):
        self.assertFalse(gates._has_hist_date(None))
        self.assertFalse(gates._has_hist_date(""))


class TCandidateTerminalEnum(unittest.TestCase):
    """候选终态：动作枚举约束替代文件名正则解析。"""

    MARKED = ["a.promoted.md", "a.promoted.1730000000000.md", "a.rejected.md",
              "a.rejected.1730000000000.md", "a.approved", "a.approved.1730000000000.md"]
    LIVE = ["normal.md", "a.md", "promoted.md.bak", "x.promotedx.md", "",
            "promoted.md", "e-abc123def456.md"]

    def test_marked_names_match_old_regex(self):
        for name in self.MARKED + self.LIVE:
            self.assertEqual(gates._is_marked_candidate(name),
                             bool(OLD_MARKED.search(name)),
                             "判定与旧正则不等价：%r" % name)
        self.assertTrue(all(gates._is_marked_candidate(n) for n in self.MARKED),
                        "终态候选未被识别（会被再次晋升 → 文件无界增长）")
        self.assertFalse(any(gates._is_marked_candidate(n) for n in self.LIVE),
                         "活候选被误判为终态，永远不会被晋升")

    def test_mark_candidate_rejects_action_outside_enum(self):
        d = Path(tempfile.mkdtemp(prefix="eco-r4-"))
        try:
            cf = d / "e-abc123.md"
            cf.write_text("内容", encoding="utf-8")
            for bad in ("archived", "observing", "PROMOTED", ""):
                with self.assertRaises(ValueError, msg="枚举外动作未拒绝：%r" % bad):
                    gates._mark_candidate(cf, bad)
            self.assertTrue(cf.exists(), "拒绝动作不得动文件")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_mark_candidate_accepts_enum_actions(self):
        d = Path(tempfile.mkdtemp(prefix="eco-r4-"))
        try:
            cf = d / "e-abc123.md"
            cf.write_text("内容", encoding="utf-8")
            gates._mark_candidate(cf, "rejected")
            renamed = [q.name for q in d.iterdir()]
            self.assertEqual(renamed, ["e-abc123.md.rejected.md"], renamed)
            self.assertTrue(gates._is_marked_candidate(renamed[0]))
            # 改名目标已存在 → 带时间戳的第二形态（`xxx.promoted.<stamp>.md`），
            # 也必须被枚举判定识别（审计 01-P1-2 的无界增长形态）
            cf2 = d / "e-def456.md"
            cf2.write_text("内容", encoding="utf-8")
            (d / "e-def456.md.promoted.md").write_text("内容", encoding="utf-8")
            gates._mark_candidate(cf2, "promoted")
            names = sorted(q.name for q in d.iterdir())
            self.assertEqual(len(names), 3, names)
            stamped = [n for n in names
                       if re.fullmatch(r"e-def456\.md\.promoted\.[\d-]+\.md", n)]
            self.assertEqual(len(stamped), 1, names)
            self.assertTrue(all(gates._is_marked_candidate(n) for n in names), names)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TGate3PipelineUnchanged(unittest.TestCase):
    """真实门③ 管线回归：交叉印证晋升 + 多轮不增长（枚举判定的行为面）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-r4-"))
        self.root_path = self.tmp / "root"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cli(self, *argv) -> dict:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root_path), *argv])
        out = buf.getvalue().strip().splitlines()
        self.assertTrue(out, "无输出：argv=%s code=%s" % (argv, code))
        data = json.loads(out[-1])
        data["_code"] = code
        return data

    def _stable(self, mid, sessions="sess-a,sess-b", occ="2", sess="2"):
        p = self.root_path / "memories" / "detail" / (mid + ".md")
        fm, body = store.parse_frontmatter(p.read_text(encoding="utf-8"))
        fm.update({"occurrences": occ, "session_count": sess, "sessions": sessions})
        p.write_text(store.dump_frontmatter(fm, body), encoding="utf-8")
        return p

    def _cands(self):
        d = self.root_path / "memories" / "user_candidates"
        return sorted(d.glob("*.md")) if d.is_dir() else []

    def test_promotion_marks_candidate_and_rounds_do_not_grow(self):
        self.cli("init")
        self.cli("deposit", "--session", "sess-a", "--text", "用户只在意简洁",
                 "--kind", "semantic", "--scope", "global")
        mid = self.cli("gate", "1")["ids"][0]
        self._stable(mid)   # 2 会话 → 首轮即走交叉印证旁路晋升
        out = self.cli("gate", "3")
        self.assertEqual(out["promoted"], 1, out)
        names = [c.name for c in self._cands()]
        self.assertEqual(len(names), 1, names)
        self.assertTrue(gates._is_marked_candidate(names[0]),
                        "晋升后候选未被标记终态：%s" % names)
        for _ in range(3):
            self.cli("gate", "3")
        names2 = [c.name for c in self._cands()]
        self.assertEqual(names2, names,
                         "多轮后候选文件增长（终态判定失灵）：%s → %s" % (names, names2))


if __name__ == "__main__":
    unittest.main()
