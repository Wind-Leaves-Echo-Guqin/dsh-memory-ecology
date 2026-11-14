#!/usr/bin/env python3
"""多语言机制层测试（v3.5.0 · M1-G2-3，蓝图上限表·㊶ 三判据的机制层）。

评测出数在 M7-G4-5（evals/multilingual 三语冻结切片 + 跨语档），本套件只钉
机制层契约，对应蓝图 §㊶ 的三条判据：

  G1 Span     无损切分 property：spans() 是原文的全覆盖划分，
              detokenize(text, spans(text)) == text 逐字节成立——
              10,000 条随机 Unicode（CJK/emoji/RTL/bidi 混排）= 10,000/10,000
  G2 Terms    三语单元级分词：zh/en/ja 在默认 2-gram 档（不装 jieba）下
              都有非空检索词且关键词在位；kana 之外的输入与旧 retrieve.terms
              逐位一致（降级档 = 旧口径，接线 retrieve.terms 时不许漂移）
  G3 Backend  jieba on/off 旗标：env 覆盖、非法值回默认、缺依赖回退 2-gram
              档且只提示一次；jieba 档路径用 lcut 桩钉住（spans 步进 + terms
              口径），真 jieba（eco[nlp]）装了才跑三语冒烟
  G4 Bridge   跨语术语桥挂点：load_bridge fail-open、expand_terms 只加不减
              （不静默翻译，原词永远在位）

运行：python tests/test_multilingual.py
      python tests/test_multilingual.py -v
      python tests/test_multilingual.py -k Bridge   # 只跑某组
"""
from __future__ import annotations

import contextlib
import io
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import paths, retrieve, tokenize  # noqa: E402

# 随机 Unicode 池：CJK ideograph / kana / emoji / 希伯来(RTL) / 阿拉伯(RTL) /
# bidi 控制符 / 拉丁 / 数字 / 空白 / 全宽拉丁。固定种子 → property 可复现。
_RANGES = (
    (0x4E00, 0x9FFF),   # CJK 统一表意（zh）
    (0x3040, 0x30FF),   # kana（ja）
    (0x1F300, 0x1F64F), # emoji（非 BMP，代理对区）
    (0x0590, 0x05EA),   # 希伯来（RTL）
    (0x0600, 0x06FF),   # 阿拉伯（RTL + 定向字符）
    (0x202A, 0x202E),   # bidi 嵌入/覆盖控制符
    (0x0061, 0x007A),   # 拉丁小写（en）
    (0x0030, 0x0039),   # 数字
    (0x0020, 0x0020),   # 空白
    (0xFF21, 0xFF3A),   # 全宽拉丁（NFKC 之外的原样保留面）
)
_ROUNDTRIP_N = 10_000
_PARITY_N = 2_000


def _rand_text(rng: random.Random, lo: int = 0, hi: int = 24) -> str:
    return "".join(chr(rng.randint(*rng.choice(_RANGES)))
                   for _ in range(rng.randint(lo, hi)))


def _ascii_cjk_text(rng: random.Random) -> str:
    """parity 池：拉丁 ASCII + CJK + 空白/标点（kana 是本模块对旧口径的刻意
    扩展，不参与"与 retrieve.terms 逐位一致"的断言）。"""
    pools = ((0x0061, 0x007A), (0x0041, 0x005A), (0x0030, 0x0039),
             (0x4E00, 0x9FFF), (0x0020, 0x002E))
    return "".join(chr(rng.randint(*rng.choice(pools)))
                   for _ in range(rng.randint(0, 30)))


class TestSpanRoundtrip(unittest.TestCase):
    """G1 无损切分：分词是"视图"，永远不许改写原文。"""

    def test_hand_planted_mixed(self):
        """手植混排用例：emoji/RTL/bidi 控制符原样落在 skip，逐字节复原。"""
        cases = [
            "记忆生态 memory ecology",
            "a🙂b \U0001F4E6 记",
            "مرحبا 记忆 hello",
            "שלום\u200fworld",          # RTL 引导符 + 拉丁
            "a\u202ab\u202cc\u202ed",   # bidi 嵌入/覆盖控制符夹在词间
            "めもり 記憶",
            "", " ", "…", "🙂", "\u200f",
        ]
        for text in cases:
            with self.subTest(text=text):
                sp = tokenize.spans(text)
                self.assertEqual(tokenize.detokenize(text, sp), text)
                self.assertTrue(sp or not text)
                pos = 0
                for a, b, kind in sp:
                    self.assertEqual(a, pos)        # 全覆盖、不重叠、升序
                    self.assertLess(a, b)
                    self.assertIn(kind, ("tok", "skip"))
                    pos = b
                self.assertEqual(pos, len(text))
        # emoji 与 bidi 控制符不进词面（skip），不污染检索词
        self.assertNotIn("🙂", tokenize.tokens("a🙂b"))
        self.assertNotIn("\u200f", tokenize.tokens("x\u200fy"))

    def test_property_10k_random_unicode(self):
        """property：10,000 条随机 Unicode（CJK/emoji/RTL/bidi 混排）逐字节
        roundtrip = 10,000/10,000（蓝图 §㊶ 判据 1 的机制层口径）。"""
        rng = random.Random(20261113)
        fails: list[str] = []
        total = 0
        for _ in range(_ROUNDTRIP_N):
            text = _rand_text(rng)
            total += 1
            sp = tokenize.spans(text)
            if tokenize.detokenize(text, sp) != text:
                fails.append("detokenize 漂移: %r" % text)
                continue
            pos = 0
            for a, b, kind in sp:
                if a != pos or b <= a or kind not in ("tok", "skip"):
                    fails.append("划分非法: %r %r" % (text, (a, b, kind)))
                    break
                pos = b
            else:
                if pos != len(text):
                    fails.append("未全覆盖: %r" % text)
        self.assertEqual((len(fails), total), (0, _ROUNDTRIP_N),
                         "前 3 例: %s" % fails[:3])


class TestTermsMultilingual(unittest.TestCase):
    """G2 三语单元级分词（默认 2-gram 降级档，不要求 jieba 在场）。"""

    def run(self, result=None):
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": ""}):
            super().run(result)

    def test_zh(self):
        ts = tokenize.terms("记忆生态的四道门")
        self.assertTrue(ts)
        self.assertIn("记忆", ts)       # 2-gram 在位
        self.assertIn("记忆生态的四道门", ts)   # 整串在位（短语级命中口径）

    def test_en(self):
        self.assertEqual(tokenize.terms("memory ecology gates"),
                         ["memory", "ecology", "gates"])

    def test_ja(self):
        # 旧 retrieve.terms 只认 \u4e00-\u9fff，kana 并入 CJK 档是本模块的刻意补块
        ts = tokenize.terms("記憶生態系の整備")
        self.assertIn("記憶", ts)
        self.assertIn("生態", ts)
        kana = tokenize.terms("めもり")
        self.assertIn("めもり", kana)
        self.assertIn("めも", kana)

    def test_mixed_zh_en(self):
        ts = tokenize.terms("memory 记忆")
        self.assertIn("memory", ts)
        self.assertIn("记忆", ts)

    def test_no_whitespace_in_terms(self):
        rng = random.Random(7)
        for _ in range(200):
            for t in tokenize.terms(_rand_text(rng, 1, 30)):
                self.assertTrue(t and not t.isspace())
                self.assertNotIn(" ", t)

    def test_parity_with_retrieve_terms_outside_kana(self):
        """2-gram 降级档与旧 retrieve.terms 同口径（kana 之外逐位一致）——
        这是后续 retrieve.terms 收编接线时的防漂移钉子。"""
        rng = random.Random(99)
        for _ in range(_PARITY_N):
            text = _ascii_cjk_text(rng)
            self.assertEqual(tokenize.terms(text), retrieve.terms(text))


class TestBackendFlag(unittest.TestCase):
    """G3 jieba on/off 旗标：默认 2-gram 档；缺依赖回退且只提示一次。"""

    def test_default_and_env_override(self):
        self.assertEqual(tokenize.backend(), "ngram2")     # 默认档
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "jieba"}):
            self.assertEqual(tokenize.backend(), "jieba")
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "bogus"}):
            self.assertEqual(tokenize.backend(), "ngram2")  # 非法值回默认

    def test_jieba_missing_falls_back_warn_once(self):
        """旗标开但 jieba 缺依赖 → 回退 2-gram 档、结果不漂、只提示一次。"""
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "jieba"}), \
                mock.patch.object(tokenize, "_load_jieba", return_value=None), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(tokenize.active(), "ngram2")
            self.assertEqual(tokenize.terms("记忆 memory"),
                             tokenize._fallback_terms("记忆 memory"))
            tokenize.terms("记忆 memory")   # 第二次不再提示
        self.assertEqual(err.getvalue().count("已回退 2-gram 档"), 1)

    def test_jieba_span_walk_with_stub(self):
        """jieba 档的 spans 步进逻辑：用 lcut 桩模拟（"".join(lcut(x))==x 的
        jieba 无损性质），不依赖真 jieba 在场。"""
        pieces_re = re.compile(r"(\s+)")
        class _Stub:
            @staticmethod
            def lcut(text):
                return [c for c in pieces_re.split(text) if c]
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "jieba"}), \
                mock.patch.object(tokenize, "_load_jieba", return_value=_Stub()):
            for text in ("记忆 生态", "a b🙂c", "記憶 の"):
                sp = tokenize.spans(text)
                self.assertEqual(tokenize.detokenize(text, sp), text)

    def test_jieba_terms_with_stub(self):
        """jieba 档 terms 的口径（lcut 桩代真 jieba，不依赖 eco[nlp] 在场）：
        norm_text 归一先行、词面 lower、_keep 滤单字与纯标点——旗标 ON 的
        terms 管线不该只靠真 jieba 的冒烟才有覆盖。"""
        class _Stub:
            @staticmethod
            def lcut(text):
                return text.split(" ")
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "jieba"}), \
                mock.patch.object(tokenize, "_load_jieba", return_value=_Stub()):
            self.assertEqual(tokenize.terms("Memory 记忆"), ["memory", "记忆"])
            self.assertEqual(tokenize.terms("记 。，"), [])   # 单字/纯标点全滤

    @unittest.skipUnless(tokenize._load_jieba() is not None,
                         "jieba 未安装（eco[nlp]），装了才跑真后端冒烟")
    def test_jieba_real_smoke(self):
        with mock.patch.dict(os.environ, {"MEMORY_ECOLOGY_TOKENIZER": "jieba"}):
            for text in ("记忆生态的四道门", "memory ecology", "記憶生態系の整備"):
                self.assertTrue(tokenize.terms(text), text)
                self.assertEqual(tokenize.detokenize(text, tokenize.spans(text)),
                                 text)


class TestBridge(unittest.TestCase):
    """G4 跨语术语桥挂点：只加不减，不静默翻译。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-ml-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_load_bridge_fail_open(self):
        self.assertEqual(tokenize.load_bridge(self.tmp / "nope.json"), {})
        bad = self.tmp / "bad.json"
        bad.write_text("{oops", encoding="utf-8")
        self.assertEqual(tokenize.load_bridge(bad), {})
        arr = self.tmp / "arr.json"
        arr.write_text('["not", "a", "dict"]', encoding="utf-8")
        self.assertEqual(tokenize.load_bridge(arr), {})

    def test_load_bridge_normalizes(self):
        p = self.tmp / "bridge.json"
        p.write_text('{"记忆生态": ["memory ecology"], "四道门": "four gates"}',
                     encoding="utf-8")
        bridge = tokenize.load_bridge(p)
        self.assertEqual(bridge, {"记忆生态": ["memory ecology"],
                                  "四道门": ["four gates"]})

    def test_expand_only_adds(self):
        bridge = {"记忆": ["memory"], "记忆生态": ["memory ecology", "memo"]}
        # 桥按**词目级**精确匹配：整串 run 成词（"记忆生态"）才命中短语键，
        # 键落在 run 中间（"记忆生态检索"）不展开——挂点语义保守，M7 recipe 接线再放宽
        ts = tokenize.terms("记忆生态")
        out = tokenize.expand_terms(ts, bridge)
        self.assertEqual(out[:len(ts)], ts)          # 原词全部在位、次序不变
        self.assertIn("memory ecology", out)
        self.assertTrue(len(out) > len(ts))          # 只加
        ts2 = tokenize.terms("记忆生态检索")         # 短语键不成词 → 只有"记忆"命中
        out2 = tokenize.expand_terms(ts2, bridge)
        self.assertEqual(out2[:len(ts2)], ts2)
        self.assertIn("memory", out2)
        self.assertNotIn("memory ecology", out2)
        self.assertEqual(tokenize.expand_terms(ts, {}), ts)     # 空桥原样
        self.assertEqual(tokenize.expand_terms([], bridge), [])  # 空词原样

    def test_expand_dedupes(self):
        bridge = {"记忆": ["memory", "memory"]}
        ts = ["记忆", "memory"]
        self.assertEqual(tokenize.expand_terms(ts, bridge), ts)


if __name__ == "__main__":
    unittest.main()
