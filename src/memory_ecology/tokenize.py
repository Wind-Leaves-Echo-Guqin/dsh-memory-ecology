"""tokenize —— 分词可插拔位（v3.5.0 · M1-G2-3，蓝图上限表·㊶ 的机制层）。

蓝图 §㊶ 的机制句：「分词器进 retrieve.terms 可插拔位；FTS5 tokenizer 随语言；
术语桥挂查询扩展（recipe 可配）」。本模块承载其中三件事（评测出数在 M7-G4-5，
这里只交付机制层）：

  1. **可插拔位**：`terms()` 是检索词的唯一生成口（retrieve.terms 后续收编到这），
     后端由 `MEMORY_ECOLOGY_TOKENIZER` 选择，与 similarity 的
     `MEMORY_ECOLOGY_SIM_BACKEND` 同一套约定（非法值回默认）。
  2. **jieba（eco[nlp]）+ 2-gram 降级档**：旗标开且 jieba 可导入 → jieba 分词；
     没开/没装 → **2-gram 档**（拉丁整词 + CJK/kana 整串 + 2-gram），纯 stdlib，
     是默认与保底。jieba 惰性 import、失败自动回退并只提示一次（同
     similarity.embedding 的先例），绝不进 import 链——`import memory_ecology`
     在干净机器上不许因此变慢。
  3. **跨语术语桥挂点**：`expand_terms()` 挂查询扩展——桥表**只加目标语等价词，
     不改不删原词**（不做静默翻译，原文保真不受损）；`load_bridge()` 从 JSON
     读桥表，缺失/损坏 fail-open 成空桥。

两条契约由 tests/test_multilingual.py 钉死：
  · **无损**：`spans()` 把原串切成 tok/skip 两类区间的**全覆盖划分**，
    `detokenize(text, spans(text)) == text` 逐字节成立（CJK/emoji/RTL/bidi
    混排 10,000/10,000）。分词是"视图"，永远不许改写原文。
  · **三语**：zh/en/ja 在默认档（不装 jieba）下都能产出非空检索词——旧
    retrieve.terms 只认 \\u4e00-\\u9fff，纯 kana 日语颗粒无收，kana 是本模块
    刻意补进 2-gram 档的一块。

运行：python tests/test_multilingual.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from . import paths

BACKENDS = ("ngram2", "jieba")
_DEFAULT = "ngram2"
_warned: dict[str, bool] = {}

# 词面正则（模块级预编译，同 paths.norm_text 的热点教训）。两类字符集不相交，
# finditer 结果互不重叠，spans() 的归并排序依赖这一点。
# kana（\u3040-\u30ff）与 CJK ideograph 同档：三语判据里 ja 档在 2-gram 降级档
# 也必须有非空检索词。IGNORECASE 而非先整串 lower：spans 的下标必须对得上
# 原文（str.lower 对 İ/ Final-Sigma 等会变长），检索词在切片后再逐个 lower。
_LATIN_RE = re.compile(r"[a-z0-9_+.#-]{2,}", re.IGNORECASE)
_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]{2,}")


# ── 后端选择 ─────────────────────────────────────────────────────────

def backend() -> str:
    """配置的后端名。`MEMORY_ECOLOGY_TOKENIZER` 可覆盖；非法值回退默认。"""
    want = (os.environ.get("MEMORY_ECOLOGY_TOKENIZER") or "").strip().lower()
    if want in BACKENDS:
        return want
    return _DEFAULT


def active() -> str:
    """实际生效档（消融对照表的口径）：选了 jieba 但依赖缺失 → 'ngram2'。"""
    if backend() == "jieba" and _load_jieba() is None:
        return _DEFAULT
    return backend()


def _load_jieba():
    """惰性加载 jieba（eco[nlp] extra，pyproject 的 extras 声明随 M1 收尾提交）。
    缺依赖返回 None，绝不抛——回退是常态路径，不是错误。"""
    try:
        import jieba  # noqa: F401
        return jieba
    except Exception:
        return None


def _warn_jieba() -> None:
    if _warned.get("jieba"):
        return
    _warned["jieba"] = True
    print("tokenize: jieba 不可用（eco[nlp] 未安装？），已回退 2-gram 档"
          "（本提示只出现一次）", file=sys.stderr)


# ── 无损切分（roundtrip 契约）────────────────────────────────────────

def spans(text: str) -> list[tuple[int, int, str]]:
    """原串 → [(start, end, kind)]，kind ∈ ("tok", "skip")。

    **全覆盖、不重叠、按下标升序**的划分：tok = 词面（拉丁词 / CJK/kana 串 /
    jieba 词），skip = 空白、标点、emoji 等不进检索词的区间。划分性质成立 ⇒
    `detokenize(text, spans(text))` 逐字节等于原文——这是「分词是视图，不改写
    原文」的机制性保证（emoji/RTL/bidi 控制符都落在 skip 里，原样保留）。
    """
    if backend() == "jieba":
        jb = _load_jieba()
        if jb is not None:
            return _jieba_spans(jb, text)
        _warn_jieba()
    return _fallback_spans(text)


def _fallback_spans(text: str) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    pos = 0
    for a, b in sorted(m.span() for rex in (_LATIN_RE, _CJK_RE)
                       for m in rex.finditer(text)):
        if a < pos:      # 两类词面字符集不相交，防御式跳过（不应发生）
            continue
        if a > pos:
            out.append((pos, a, "skip"))
        out.append((a, b, "tok"))
        pos = b
    if pos < len(text):
        out.append((pos, len(text), "skip"))
    return out


def _jieba_spans(jb, text: str) -> list[tuple[int, int, str]]:
    # jieba.cut 本身无损（"".join(lcut(x)) == x），按下标步进即得划分；
    # 残尾按 skip 收口（防御，正常不可达）。
    out: list[tuple[int, int, str]] = []
    pos = 0
    for tok in jb.lcut(text):
        end = pos + len(tok)
        kind = "tok" if any(ch.isalnum() for ch in tok) else "skip"
        out.append((pos, end, kind))
        pos = end
    if pos < len(text):
        out.append((pos, len(text), "skip"))
    return out


def tokens(text: str) -> list[str]:
    """词面切片（spans 的 tok 段原文）。FTS5 tokenizer 挂点走这。"""
    return [text[a:b] for a, b, kind in spans(text) if kind == "tok"]


def detokenize(text: str, parts: list[tuple[int, int, str]]) -> str:
    """spans → 原文。不用 kind——全覆盖划分拼起来就是逐字节复原。"""
    return "".join(text[a:b] for a, b, _ in parts)


# ── 检索词（可插拔位本体）────────────────────────────────────────────

def terms(text: str) -> list[str]:
    """查询 → 检索词。retrieve.terms 的未来单源（接线在 M1 收尾项）。

    2-gram 档与旧 retrieve.terms **同口径**：拉丁词整词、CJK 整串 + 2-gram
    （中文常用词恰是 2 字）；kana 并入 CJK 档。jieba 档：jieba 词面直接作检索词
    （过滤单字与无字母数字的碎片）。归一口径单源在 paths.norm_text。
    """
    if backend() == "jieba":
        jb = _load_jieba()
        if jb is not None:
            return _dedupe(t.lower() for t in jb.lcut(paths.norm_text(text))
                           if _keep(t))
        _warn_jieba()
    return _fallback_terms(text)


def _fallback_terms(text: str) -> list[str]:
    n = paths.norm_text(text)
    out = [m.group(0).lower() for m in _LATIN_RE.finditer(n)]
    for run in _CJK_RE.findall(n):
        out.append(run)
        out.extend(run[i:i + 2] for i in range(len(run) - 1))
    return _dedupe(out)


def _keep(tok: str) -> bool:
    """jieba 词 → 是否进检索词：≥2 字符且含字母数字（去碎片与纯标点）。"""
    return len(tok) >= 2 and any(ch.isalnum() for ch in tok)


def _dedupe(seq) -> list[str]:
    """保序去重（与旧 retrieve.terms 的 seen/uniq 同一写法）。"""
    seen: set[str] = set()
    uniq: list[str] = []
    for t in seq:
        if t and t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


# ── 跨语术语桥挂点 ───────────────────────────────────────────────────
# 桥表 = {"源术语": ["目标语等价", ...]}（zh→en 等双向各写一行）。挂在查询
# 扩展上，**只加不减**：原词永远在检索词里，桥只是追加等价词——不做静默
# 翻译，查询原文的字面命中不受损（蓝图 §㊶ 判据 3 的红线）。recipe 可配在
# M7 接线；这里交付纯函数与加载器。

def load_bridge(path) -> dict[str, list[str]]:
    """读桥表 JSON。缺失/损坏/形状不对 → {}（fail-open：桥是增强项，不阻塞检索）。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, list[str]] = {}
    for k, v in data.items():
        if isinstance(v, str):
            v = [v]
        if isinstance(k, str) and isinstance(v, list):
            vals = [x for x in (str(i).strip() for i in v) if x]
            key = k.strip().lower()
            if key and vals:
                out[key] = vals
    return out


def expand_terms(ts: list[str], bridge: dict[str, list[str]]) -> list[str]:
    """术语桥查询扩展：命中桥键的检索词追加其等价词（保序、去重、只加不减）。"""
    if not bridge or not ts:
        return list(ts)
    out = list(ts)
    seen = set(ts)
    for t in ts:
        for eq in bridge.get(t.lower(), ()):
            if eq not in seen:
                seen.add(eq)
                out.append(eq)
    return out
