#!/usr/bin/env python3
"""test_scanner_equivalence.py —— __main__.py 手写扫描器 vs 原 re/json 实现的等价 harness。

背景
----
v3.4.2 把 version 自检的实现并入了 `__main__.py`（快路径不付 re/pathlib/json
的 import 税），五个文本扫描器与 package.json 直读器是**原 re/json 实现的手写
复刻**，docstring 逐条声称「复刻 `(?m)^…` 的 search」「直读结果必然与 json 同」。
这句声称此前没有常驻护栏（评审 AICR intent 维指认：断言无机制=会静默回潮）。
本文件把它机制化：固定种子生成对抗样本 + 手写对抗语料，在每个样本上
**扫描器输出 vs 参考实现（re / json.loads）逐例对拍**，任何偏差即红。

口径
----
  · 参考实现就是原实现（re 正则按各扫描器 docstring 原文；json 按
    `json.loads(text).get("version")` 权威路径）。
  · 对拍契约分两向：
      扫描器给出结果  ⇒ 参考实现必须给同一结果（接受集 ⊆ 参考接受集）；
      参考实现给出结果 ⇒ 扫描器必须给同一结果（无漏判，否则自检假阴）。
  · 固定种子（可重复）；样本 alphabet 含引号/反斜杠/控制符/换行/全角/
    Unicode 空白（\\x1c、\\u00a0、\\u2028）——专打 \\s、\\d、锚定与惰性扩张的
    复刻边界；motif 注入真实版本位形状 + 畸变体（尾逗号、重复键、转义、
    截断、行首锚挪位）。
"""
from __future__ import annotations

import json
import random
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import __main__ as m  # noqa: E402  （被 runpy 执行的入口模块，实现住这里）


# ── 参考实现（= 原 re / json 版本，各扫描器 docstring 的原文口径）────────

def ref_pyproject(t: str):
    hit = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', t)
    return hit.group(1) if hit else None


def ref_version_md(t: str):
    hit = re.search(r'\*\*v(\d+\.\d+\.\d+[^*]*)\*\*', t)
    return hit.group(1) if hit else None


def ref_runtests(t: str):
    hit = re.search(r'记忆生态 v(\d+\.\d+\.\d+) ·', t)
    return hit.group(1) if hit else None


def ref_changelog(t: str):
    hit = re.search(r'(?m)^## v(\d+\.\d+\.\d+)', t)
    return hit.group(1) if hit else None


def ref_title(t: str):
    hit = re.search(r'<title>[^<]*?v(\d+\.\d+\.\d+)</title>', t)
    return hit.group(1) if hit else None


def ref_json_version(t: str):
    """json 权威路径：→ (给出结果?, 值)。给不给出=是否成功解析出 str 版本。"""
    try:
        data = json.loads(t)
    except Exception:
        return None, None
    if isinstance(data, dict) and isinstance(data.get("version"), str):
        return True, data["version"]
    return False, None


# ── 语料 ─────────────────────────────────────────────────────────────

# 手写对抗样本（真实版本位形状 + 畸变体；不是随机能稳定生成的边界）
CORPUS = [
    "",
    "   ",
    "\n\n\n",
    'version = "3.4.1"',
    'version="9.9.9"',
    '  \t version \t = \n "1.2.3" ',
    '\nversion = "1.2.3"',
    'version = "1.2.3',
    'version = ""',
    'xversion = "1.2.3"',
    'version  =  "3.4.1" ',
    'myversion = "0.0.1"\nversion = "3.4.1"',
    'version = "3.4.1"\nversion = "4.4.4"',
    '[project]\nname = "eco"\nversion = "3.4.1"',
    'version = "3.4.1"',                      # 含 U+00A0：re \s 与 isspace 同口径
    'version\x1c=\x1c"3.4.1"',
    "**v3.4.1（2026-11-05）**",
    "**v1.2.3rc**",
    "**v1.2.3",
    "**v3.4.1*",
    "**v3.4.1**extra",
    "**v**",
    "pre**v3.4.1**post",
    "**v3.4.1**\n**v9.9.9**",
    "## v3.4.1",
    "## v3.4.1 标题",
    "# v3.4.1",
    "### v3.4.1",
    "### v3.4.1\n## v3.4.1",
    "\n## v3.4.1",
    "x ## v3.4.1",
    "##v3.4.1",
    "## vx.y.z\n## v3.4.1",
    "## v3.4.1（2026-11-05）—— 全量测试",
    "记忆生态 v3.4.1 · 全量测试",
    "记忆生态 v3.4.1·",
    "记忆生态 v3.4.1 x",
    "记忆生态 vx.y.z · ",
    "记忆生态 v3.4.1 · ",
    '记忆生态 v3.4.1 ·',
    '{"version": "3.4.1"}',
    '  {"version":"9.9.9"}  \n',
    '{"name": "eco", "version": "2.0.0"}',
    '{"version": "3.4.1", "version": "4.0.0"}',   # 重复键：必须退 json（last-wins）
    '{"version": "a\\"b"}',
    '{"version": "3.4.1",}',
    '{"version": 3}',
    '{"Version": "3.4.1"}',
    '{"version": "3.4.1"} x',
    '{"version": "\\u0033.4.1"}',
    '{\n "version" : "3.4.1"\n}',
    '{"version": "3.4.1"',
    '"version"',
    "<title>记忆生态 v3.4.1</title>",
    "<title>x v3.4.1</title>",
    "<title>v3.4.1</title>",
    "<title>v3.4.1<b>…",
    "<title></title>",
    "<title>vx.y.z</title>",
    "<title>a v1.2.3</title><title>b v9.9.9</title>",
    "<title>记忆生态 v3.4.1（2026-11-05）</title>",
    "\u2028**v3.4.1**",                       # U+2028：isspace ✓、非 \n
    "\u2028## v3.4.1",
]

# 随机样本构件
MOTIFS = [
    'version = "3.4.1"', 'version="0.1.2"', 'version = "x.y"', 'version = ""',
    'version  \n = "1.2.3"', 'aversion = "5.5.5"',
    '**v3.4.1**', '**v1.2.3abc**', '**v3.4.1*', '**v', 'v3.4.1**',
    '## v3.4.1', '## v1.2.3 尾', '# v3.4.1', '##v3.4.1', 'x ## v9.9.9',
    '记忆生态 v3.4.1 · ', '记忆生态 v2.0.0·', '记忆生态 v',
    '<title>v3.4.1</title>', '<title>a v1.2.3</title>', '</title>', '<title>',
    '{"version": "3.4.1"}', '{"version": "a\\"b"}', '{"version": "3.4.1",}',
    '{"version": 3}', '{"a": "}", "version": "7.7.7"}', '{"version"',
    '"version"', 'version', '**', '##', ' · ', '<', '>', '\\', '"',
]
ALPHABET = 'ab19 ".\\=\n\t\r\f\v:{}*v·<>#（—）é中\x1c\u00a0\u2028'

ITERS = 20_000          # 固定种子对抗样本数（评审同量级；全组 <5s）


def _rand_text(rnd: random.Random) -> str:
    n_motif = rnd.random()
    parts = []
    if n_motif < 0.85:
        for _ in range(rnd.randint(1, 3)):
            parts.append(rnd.choice(MOTIFS))
    junk_n = rnd.randint(0, 12)
    junk = "".join(rnd.choice(ALPHABET) for _ in range(junk_n))
    out = []
    for piece in (junk, *parts):
        if out and rnd.random() < 0.5:
            out.append(rnd.choice("\n \t"))
        out.append(piece)
    if rnd.random() < 0.5:
        out.append("".join(rnd.choice(ALPHABET) for _ in range(rnd.randint(0, 8))))
    return "".join(out)


class TestScannerEquivalence(unittest.TestCase):
    def test_pyproject(self):
        for t in CORPUS:
            self.assertEqual(m._scan_pyproject(t), ref_pyproject(t), repr(t))
        rnd = random.Random(20261112)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self.assertEqual(m._scan_pyproject(t), ref_pyproject(t), repr(t))

    def test_version_md(self):
        for t in CORPUS:
            self.assertEqual(m._scan_version_md(t), ref_version_md(t), repr(t))
        rnd = random.Random(20261113)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self.assertEqual(m._scan_version_md(t), ref_version_md(t), repr(t))

    def test_runtests(self):
        for t in CORPUS:
            self.assertEqual(m._scan_runtests(t), ref_runtests(t), repr(t))
        rnd = random.Random(20261114)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self.assertEqual(m._scan_runtests(t), ref_runtests(t), repr(t))

    def test_changelog(self):
        for t in CORPUS:
            self.assertEqual(m._scan_changelog(t), ref_changelog(t), repr(t))
        rnd = random.Random(20261115)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self.assertEqual(m._scan_changelog(t), ref_changelog(t), repr(t))

    def test_title(self):
        for t in CORPUS:
            self.assertEqual(m._scan_title(t), ref_title(t), repr(t))
        rnd = random.Random(20261116)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self.assertEqual(m._scan_title(t), ref_title(t), repr(t))

    def test_json_top_version(self):
        """直读器三出口对拍 json 权威路径：给了结果必须同、拒绝必须不越权。"""
        def direct(t):
            try:
                return m._json_top_version(t)
            except m._NeedJson:
                return None
        for t in CORPUS:
            self._pair(t, direct(t))
        rnd = random.Random(20261117)
        for _ in range(ITERS):
            t = _rand_text(rnd)
            self._pair(t, direct(t))

    def _pair(self, t, got):
        gave, val = ref_json_version(t)
        if got is None:
            return                      # 直读拒绝 → 走 json 兜底，无断言
        kind, jv = got
        self.assertTrue(gave or kind == "missing",
                        "直读给出 %r 但 json 解析不了/无 str 版本：%r" % (got, t))
        if kind == "string":
            self.assertTrue(gave and val == jv,
                            "直读 version=%r ≠ json %r：%r" % (jv, val, t))
        else:
            self.assertFalse(gave, "直读 missing 但 json 有 str 版本 %r：%r" % (val, t))

    def test_jstr_vs_json_dumps(self):
        """_jstr ≡ json.dumps(ensure_ascii=False)（含 DEL/行分隔符等边界）。"""
        cases = CORPUS + ['\x7f', 'a\u2028b', 'a\u2029b', '"\\/\b\f\n\r\t',
                          '中文"引号"\\反斜杠', '\x00\x1f']
        rnd = random.Random(20261118)
        for _ in range(ITERS // 4):
            cases.append("".join(rnd.choice(ALPHABET + '\x7f\u2028\u2029"\\')
                                 for _ in range(rnd.randint(0, 24))))
        for s in cases:
            self.assertEqual(m._jstr(s), json.dumps(s, ensure_ascii=False), repr(s))

    def test_root_str_vs_pathlib(self):
        """_root_str 给出结果 ⇒ 与 str(Path(x).expanduser()) 逐字相等。"""
        cases = ["C:\\x\\y", "C:/x/y", "D:\\", "/", "..", ".", "a/../b",
                 "\\\\srv\\share", "\\\\\\\\x", "", "  ", "~/x", "~notuser",
                 "D:\\a\\..\\b", "C:\\x\\", "x\\y", "//x/y"]
        rnd = random.Random(20261119)
        for _ in range(2000):
            cases.append("\\".join(
                rnd.choice(["C:", "D:", "x", "..", ".", "a b", "记忆"])
                for _ in range(rnd.randint(1, 4))))
        for s in cases:
            got = m._root_str(s)
            if got is not None:
                self.assertEqual(got, str(Path(s).expanduser()), repr(s))


if __name__ == "__main__":
    unittest.main(verbosity=2)
