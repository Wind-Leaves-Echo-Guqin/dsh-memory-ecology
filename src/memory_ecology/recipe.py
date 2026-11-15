"""recipe —— 声明式检索配方：YAML 子集 → 检索引擎参数面（蓝图 ㉘ · M1-G3-3）。

蓝图 §4 ㉘（行 665-672）的机制件：「recipe 解析器→引擎参数面」。本模块做三件事：

  1. **解析**：stdlib 极简 YAML 子集（映射 / 列表 / 标量 / 注释 / 行内
     ``[a, b]`` / 行内 ``{k: v}``），与 store.parse_frontmatter 的「极简 YAML」
     同一哲学——本仓零宿主依赖，不引 PyYAML；子集外的写法（锚点 / 多行块
     标量 / 嵌套流结构）显式报错，不猜。
  2. **参数面**：Recipe → 引擎现有参数面的落点——backend / limit / scope 走
     ``retrieve.search`` 形参；融合旋钮 rrf_k / sig_weight / scan_join_max 走
     ``applied`` 作用域覆盖（进改退还原，try/finally 语义由 with 保证，异常
     路径不漏）；mem0 级过滤代数（kinds / chars）在配方侧做预筛。检索本体
     仍是 ``retrieve.search``——混合/降级全逻辑单源在引擎侧，配方不重新发明。
  3. **解释面**：``Recipe.run()`` 除命中外回一份 per-recipe 账（生效参数快照 +
     来源 recipe/default + 过滤前后条数 + 通道/降级旗标）——配方干了什么
     可观测，不许「配置在跑但没人知道」（retrieve 降级旗标同一立场）。

联动（「每配方自带数字」）：配方可带 ``evals:`` 块（dataset + metrics 声明
数字），由 evals/recipe_grid.py 出表时与实测逐项对账，drift 可见。

口径立场：配方是**落盘的声明物**，坏值一律报错（RecipeError），不走 env 档
那套「非法值回默认」——env 是运行时探测（retrieve.backend 的约定），配方错了
该改文件而不是静默漂移。**缺省字段**才回引擎默认（defaults_fallback 账可见）。
"""
from __future__ import annotations

import dataclasses
import math
import os
import re
from pathlib import Path

from . import retrieve, store

RECIPE_SCHEMA = "recipe/1"      # 配方格式版本（schema 键写别的值 → 拒绝解析）
ENV_BACKEND_KEY = "MEMORY_ECOLOGY_SEARCH_BACKEND"  # 引擎档位开关（retrieve.backend 读）

# 过滤代数的子句集（mem0 级过滤代数的最小内核；OR / 嵌套组合属后继批次）。
# 语义：全部在场子句按 **AND** 合取；kinds_not 是 kind 维上的 NOT。
FILTER_KEYS = ("kinds", "kinds_not", "chars_min", "chars_max")
# 融合旋钮子键集（与 retrieve 模块旋钮一一对应）。
FUSION_KEYS = ("rrf_k", "sig_weight", "scan_join_max")
# 数字字面量口径（YAML 子集）：整数 ``[+-]?[0-9]+``；浮点须含小数点或指数。
# Python 的 int()/float() 太宽——'1_0'→10、全角 '１２'→12 会静默落进参数面，
# 真实 YAML 都不收；nan/inf 不在字面量集（破坏确定性，见 _scalar）。
_INT_LIT = re.compile(r"[+-]?[0-9]+")
_FLOAT_LIT = re.compile(
    r"[+-]?(?:[0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?")


class RecipeError(ValueError):
    """配方不合法（解析/校验一律此异常；fail-fast，不带病上岗）。"""


# ── 极简 YAML 子集解析（映射 / 列表 / 标量）──────────────────────────

def _lines(text: str, source: str) -> list[tuple[int, str, int]]:
    """文本 → [(缩进, 内容, 行号)]；跳过空行与整行注释。Tab 缩进直接报错。"""
    out = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lead = raw[:len(raw) - len(raw.lstrip())]      # 全部前导空白
        if "\t" in lead:
            raise RecipeError("%s:第 %d 行：缩进用了 Tab（本子集只认空格）"
                              % (source, lineno))
        out.append((len(lead), raw.lstrip().rstrip(), lineno))
    return out


def _strip_comment(s: str) -> str:
    """去引号外的行尾注释（# 前须是空白或行首，与 YAML 注词语法一致）。"""
    quote = None
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _split_top(s: str) -> list[str]:
    """按深度 0 的逗号切（引号内与 [..] 内的逗号不切）——行内结构的公共切分器，
    让 ``{kinds: [a, b]}`` 这类「映射值带行内列表」不被逗号误切。"""
    parts: list[str] = []
    buf: list[str] = []
    depth, quote = 0, None
    for ch in s:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == "[":
            depth += 1
            buf.append(ch)
        elif ch == "]":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf or parts:
        parts.append("".join(buf))
    return parts


def _scalar(raw: str, where: str):
    """标量解析：null / 布尔 / 整数 / 浮点（字面量口径见 _INT_LIT/_FLOAT_LIT，
    nan·inf 不是本子集的字面量——落在校验层报"必须是数字"，确定性不破）/
    引号串 / 行内列表 ``[a, b]`` / 行内映射 ``{k: v}``；其余按字符串。"""
    s = _strip_comment(raw.strip())
    if s.startswith("["):
        if not s.endswith("]"):
            raise RecipeError("%s：行内列表未闭合：%r" % (where, raw.strip()))
        inner = s[1:-1].strip()
        if not inner:
            return []
        if "[" in inner or "{" in inner:
            raise RecipeError("%s：不支持嵌套行内结构" % where)
        return [_scalar(part, where) for part in _split_top(inner)]
    if s.startswith("{"):
        if not s.endswith("}"):
            raise RecipeError("%s：行内映射未闭合：%r" % (where, raw.strip()))
        inner = s[1:-1].strip()
        if not inner:
            return {}
        if "{" in inner:
            raise RecipeError("%s：不支持嵌套行内结构" % where)
        out: dict = {}
        for part in _split_top(inner):
            k, sep, v = part.partition(":")
            if not sep:
                raise RecipeError("%s：行内映射项缺冒号：%r" % (where, part.strip()))
            out[_key(k, where)] = _scalar(v, where)
        return out
    if not s or s.lower() in ("null", "~"):
        return None
    if s[0] in "\"'":
        if len(s) < 2 or s[-1] != s[0]:
            raise RecipeError("%s：引号未闭合或引号后有多余内容：%r"
                              % (where, raw.strip()))
        return s[1:-1]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT_LIT.fullmatch(s):
        return int(s)
    if _FLOAT_LIT.fullmatch(s):
        f = float(s)
        if not math.isfinite(f):
            raise RecipeError("%s：数值 %r 非有限（溢出/nan/inf 破坏确定性）"
                              % (where, s))
        return f
    return s


def _key(raw: str, where: str) -> str:
    """键：非空、不以引号/列表/序列符起手、不含注释符。"""
    k = raw.strip()
    if not k or k[0] in "\"'-[" or "#" in k:
        raise RecipeError("%s：键不合法：%r" % (where, raw.strip()))
    return k


def _parse_block(lines: list, i: int, indent: int, source: str) -> tuple:
    """解析从 lines[i] 起、缩进恰为 indent 的一个块（映射或列表）→ (值, 下一行下标)。

    子集约定：列表项要么是标量、要么是单键对（``- key: value``；冒号后须
    空白或行尾，``- a:b`` 是纯标量）；列表项内嵌多行块不支持（用行内
    ``[a, b]`` 或先提键）。键下的子块必须缩进更深；同缩进的 ``- `` 序列也接
    （YAML 常见写法）。
    """
    head = lines[i][1]
    if head == "-" or head.startswith("- "):
        seq: list = []
        while i < len(lines) and lines[i][0] == indent and (
                lines[i][1] == "-" or lines[i][1].startswith("- ")):
            item = lines[i][1][1:].strip()
            where = "%s:第 %d 行" % (source, lines[i][2])
            i += 1
            if not item:
                raise RecipeError("%s：列表项内嵌多行块不在配方子集内" % where)
            k, sep, v = item.partition(":")
            # 键值对判定按 YAML 块面口径：冒号后须空白或行尾——"- http://a.b"
            # 这类含冒号的纯标量不当键值对解析（误判会把解析层错误报成校验层，
            # 定位误导，且与真实 YAML 不符）。
            if sep and (v.startswith(" ") or v == "") and \
                    not k.strip().startswith(("\"", "'")):
                seq.append({_key(k, where): _scalar(v, where)})
            else:
                seq.append(_scalar(item, where))
        return seq, i
    mapping: dict = {}
    while i < len(lines) and lines[i][0] == indent:
        content = lines[i][1]
        where = "%s:第 %d 行" % (source, lines[i][2])
        if content == "-" or content.startswith("- "):
            raise RecipeError("%s：序列项出现在键位置（列表只能挂在某个键下）" % where)
        key_raw, sep, rest = content.partition(":")
        if not sep:
            raise RecipeError("%s：缺冒号（本子集只认 key: value）" % where)
        key = _key(key_raw, where)
        if key in mapping:
            raise RecipeError("%s：键 %r 重复" % (where, key))
        rest = rest.strip()
        i += 1
        if rest:
            mapping[key] = _scalar(rest, where)
        elif i < len(lines) and lines[i][0] > indent:
            mapping[key], i = _parse_block(lines, i, lines[i][0], source)
        elif i < len(lines) and lines[i][0] == indent and (
                lines[i][1] == "-" or lines[i][1].startswith("- ")):
            mapping[key], i = _parse_block(lines, i, indent, source)
        else:
            mapping[key] = None     # 显式空值（键在场、值为空）
    return mapping, i


def parse_yaml(text: str, source: str = "<text>") -> dict:
    """配方文本 → dict（不校验语义；校验在 Recipe.from_dict）。根必须是映射。"""
    lines = _lines(text, source)
    if not lines:
        return {}
    value, i = _parse_block(lines, 0, lines[0][0], source)
    if i != len(lines):
        raise RecipeError("%s:第 %d 行：缩进不齐（既不属于上一层也不起新块）"
                          % (source, lines[i][2]))
    if not isinstance(value, dict):
        raise RecipeError("%s：配方根必须是映射（key: value），实得 %s"
                          % (source, type(value).__name__))
    return value


# ── 校验助手 ─────────────────────────────────────────────────────────

def _want_int(value, what: str, minimum: int, source: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RecipeError("%s：%s 必须是整数，实得 %r" % (source, what, value))
    if value < minimum:
        raise RecipeError("%s：%s 必须 ≥%d，实得 %d" % (source, what, minimum, value))
    return value


def _want_num(value, what: str, minimum: float, source: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RecipeError("%s：%s 必须是数字，实得 %r" % (source, what, value))
    f = float(value)
    if not math.isfinite(f):
        raise RecipeError("%s：%s 非有限（nan/inf）" % (source, what))
    if f < minimum:
        raise RecipeError("%s：%s 必须 ≥%s，实得 %s" % (source, what, minimum, f))
    return f


def _want_str(value, what: str, source: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise RecipeError("%s：%s 必须是非空字符串，实得 %r" % (source, what, value))
    return value.strip()


# ── Recipe ───────────────────────────────────────────────────────────

@dataclasses.dataclass(frozen=True)
class Recipe:
    """一份检索配方 = 引擎参数面的声明值 + 过滤代数 + 自带 evals 数字（可空）。

    ``_declared`` 记录声明过的键（fusion 子键点号下钻）——解释面的
    source=recipe/default 账与「默认回退」断言靠它，别绕开 from_dict 手造。
    """
    name: str
    backend: str = "hybrid"
    limit: int = retrieve.SEARCH_DEFAULT
    scope: str | None = None
    filters: dict = dataclasses.field(default_factory=dict)
    fusion: dict = dataclasses.field(default_factory=dict)
    evals: dict | None = None
    notes: str = ""
    _declared: frozenset = frozenset()

    # ── 构造 ──

    @classmethod
    def from_dict(cls, data: dict, source: str = "<dict>") -> "Recipe":
        """dict → Recipe（校验；非法一律 RecipeError）。"""
        if not isinstance(data, dict):
            raise RecipeError("%s：配方根必须是映射，实得 %s"
                              % (source, type(data).__name__))
        allowed = {"schema", "name", "backend", "limit", "scope",
                   "filters", "fusion", "evals", "notes"}
        unknown = sorted(set(data) - allowed)
        if unknown:
            raise RecipeError("%s：未知键 %s（允许：%s）"
                              % (source, "、".join(unknown), "、".join(sorted(allowed))))
        schema = data.get("schema")
        if schema is not None and schema != RECIPE_SCHEMA:
            raise RecipeError("%s：schema %r 不受支持（本解析器只认 %s）"
                              % (source, schema, RECIPE_SCHEMA))
        # 声明账：schema 不算参数面、name 恒算配方自己带来的；fusion 子键点号
        # 下钻（"fusion.rrf_k"）——不展开的话声明过的旋钮在 effective() 里仍报
        # default，「默认回退账」就在融合旋钮上说谎。
        declared = {k for k in data if k not in ("schema", "name")} | {"name"}
        if isinstance(data.get("fusion"), dict):
            declared |= {"fusion.%s" % k for k in data["fusion"]}
        backend = data.get("backend", "hybrid")
        if backend not in retrieve.SEARCH_BACKENDS:
            raise RecipeError("%s：backend %r 不在 %s"
                              % (source, backend, retrieve.SEARCH_BACKENDS))
        limit = _want_int(data.get("limit", retrieve.SEARCH_DEFAULT),
                          "limit", 1, source)
        scope = data.get("scope")
        if scope is not None:
            scope = _want_str(scope, "scope", source)
            # 圈名校验：检索侧对 scope 是精确比较（retrieve 的宇宙过滤），
            # ``scope: Routed`` 与条目侧 routed 不等价 → 静默漏检。按本模块
            # 「坏值报错」立场：与 store.norm_scope 归一结果不一致就报错，
            # 不静默改写（改写 = 配方在跑但跑的不是写下的值）。
            normed = store.norm_scope(scope)
            if normed != scope:
                raise RecipeError(
                    "%s：scope %r 不是归一圈名（归一形：%r；圈名只认小写字母/"
                    "数字/./_/-，口径见 store.norm_scope）" % (source, scope, normed))
        return cls(
            name=_want_str(data.get("name"), "name", source),
            backend=backend,
            limit=limit,
            scope=scope,
            filters=cls._want_filters(data.get("filters"), source),
            fusion=cls._want_fusion(data.get("fusion"), source),
            evals=cls._want_evals(data.get("evals"), source),
            notes=str(data.get("notes") or ""),
            _declared=frozenset(declared),
        )

    @staticmethod
    def _want_filters(value, source: str) -> dict:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise RecipeError("%s：filters 必须是映射，实得 %s"
                              % (source, type(value).__name__))
        unknown = sorted(set(value) - set(FILTER_KEYS))
        if unknown:
            raise RecipeError("%s：filters 未知子句 %s（允许：%s）"
                              % (source, "、".join(unknown), "、".join(FILTER_KEYS)))
        out: dict = {}
        for key in ("kinds", "kinds_not"):
            if value.get(key) is None:
                continue
            items = value[key]
            if not isinstance(items, list) or not items:
                raise RecipeError("%s：filters.%s 必须是非空列表，实得 %r"
                                  % (source, key, items))
            out[key] = [_want_str(v, "filters.%s 的元素" % key, source) for v in items]
        for key in ("chars_min", "chars_max"):
            if value.get(key) is None:
                continue
            out[key] = _want_int(value[key], "filters.%s" % key, 0, source)
        if "chars_min" in out and "chars_max" in out and out["chars_min"] > out["chars_max"]:
            raise RecipeError("%s：filters.chars_min(%d) > chars_max(%d)"
                              % (source, out["chars_min"], out["chars_max"]))
        return out

    @staticmethod
    def _want_fusion(value, source: str) -> dict:
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise RecipeError("%s：fusion 必须是映射，实得 %s"
                              % (source, type(value).__name__))
        unknown = sorted(set(value) - set(FUSION_KEYS))
        if unknown:
            raise RecipeError("%s：fusion 未知旋钮 %s（允许：%s）"
                              % (source, "、".join(unknown), "、".join(FUSION_KEYS)))
        out: dict = {}
        if value.get("rrf_k") is not None:
            out["rrf_k"] = _want_int(value["rrf_k"], "fusion.rrf_k", 1, source)
        if value.get("sig_weight") is not None:
            out["sig_weight"] = _want_num(value["sig_weight"],
                                          "fusion.sig_weight", 0.0, source)
        if value.get("scan_join_max") is not None:
            out["scan_join_max"] = _want_int(value["scan_join_max"],
                                             "fusion.scan_join_max", 0, source)
        return out

    @staticmethod
    def _want_evals(value, source: str) -> dict | None:
        """evals 联动块：{dataset, metrics, receipts}；metrics 的值必须是数字
        （与实测对账的声明数字，对账点在 evals/recipe_grid.py 的 evals_check）。"""
        if value is None:
            return None
        if not isinstance(value, dict):
            raise RecipeError("%s：evals 必须是映射，实得 %s"
                              % (source, type(value).__name__))
        unknown = sorted(set(value) - {"dataset", "metrics", "receipts"})
        if unknown:
            raise RecipeError("%s：evals 未知键 %s" % (source, "、".join(unknown)))
        out: dict = {}
        if value.get("dataset") is not None:
            out["dataset"] = _want_str(value["dataset"], "evals.dataset", source)
        if value.get("receipts") is not None:
            out["receipts"] = _want_str(value["receipts"], "evals.receipts", source)
        metrics = value.get("metrics")
        if metrics is not None:
            if not isinstance(metrics, dict) or not metrics:
                raise RecipeError("%s：evals.metrics 必须是非空映射，实得 %r"
                                  % (source, metrics))
            out["metrics"] = {
                str(k): _want_num(v, "evals.metrics.%s" % k, float("-inf"), source)
                for k, v in metrics.items()}
        return out or None

    @classmethod
    def parse(cls, text: str, source: str = "<text>") -> "Recipe":
        """配方 YAML 文本 → Recipe。"""
        return cls.from_dict(parse_yaml(text, source), source)

    @classmethod
    def from_file(cls, path) -> "Recipe":
        """配方文件 → Recipe（source 带路径，报错可定位到文件；UTF-8）。"""
        p = Path(path)
        try:
            text = p.read_text(encoding="utf-8")
        except OSError as exc:
            raise RecipeError("%s：读不到（%s）" % (p, exc)) from exc
        return cls.parse(text, str(p))

    @classmethod
    def default(cls, name: str = "default") -> "Recipe":
        """全默认配方（引擎缺省参数面；网格的基线档）。"""
        return cls(name=name)

    # ── 参数面 ──

    def effective(self) -> dict:
        """生效参数快照：每参数带 source=recipe|default（解释面的默认回退账）。
        default 的值取当下引擎常量（快照语义，非引用）。"""
        decl = self._declared
        f = self.fusion
        return {
            "name": {"value": self.name, "source": "recipe"},
            "backend": {"value": self.backend,
                        "source": "recipe" if "backend" in decl else "default"},
            "limit": {"value": self.limit,
                      "source": "recipe" if "limit" in decl else "default"},
            "scope": {"value": self.scope,
                      "source": "recipe" if "scope" in decl else "default"},
            "filters": {"value": dict(self.filters),
                        "source": "recipe" if "filters" in decl else "default"},
            "rrf_k": {"value": f.get("rrf_k", retrieve.RRF_K),
                      "source": "recipe" if "fusion.rrf_k" in decl else "default"},
            "sig_weight": {"value": f.get("sig_weight", retrieve.SIG_WEIGHT),
                           "source": "recipe" if "fusion.sig_weight" in decl else "default"},
            "scan_join_max": {"value": f.get("scan_join_max", retrieve.SCAN_JOIN_MAX),
                              "source": "recipe" if "fusion.scan_join_max" in decl
                                        else "default"},
        }

    def defaults_fallback(self) -> list[str]:
        """走了引擎默认（配方未声明）的参数名表——「默认回退」的可观测账。"""
        return sorted(k for k, v in self.effective().items() if v["source"] == "default")

    def _filter_items(self, items: list) -> list:
        """过滤代数：在场子句 AND 合取（kind 取 type，缺省 semantic；正文按字符数）。"""
        f = self.filters
        if not f:
            return items
        kinds, kinds_not = f.get("kinds"), f.get("kinds_not")
        lo, hi = f.get("chars_min"), f.get("chars_max")
        out = []
        for it in items:
            kind = it.get("type") or it.get("kind") or "semantic"
            if kinds and kind not in kinds:
                continue
            if kinds_not and kind in kinds_not:
                continue
            n = len(it.get("body") or "")
            if lo is not None and n < lo:
                continue
            if hi is not None and n > hi:
                continue
            out.append(it)
        return out

    # ── 检索 + 解释面 ──

    def run(self, items: list, query: str, *, hit_stats: dict | None = None,
            conn=None) -> tuple:
        """按配方跑一次检索 → (hits, 解释账)。

        检索本体是 retrieve.search（meta 参数拿通道/降级旗标）；配方只做三件事：
        过滤代数预筛 → applied 作用域钉定参数面 → 组装 per-recipe 解释账。
        """
        meta: dict = {}
        before = len(items)
        filtered = self._filter_items(items)
        with applied(self):
            hits = retrieve.search(filtered, query, limit=self.limit,
                                   scope=self.scope, hit_stats=hit_stats,
                                   conn=conn, meta=meta)
        explain = {
            "recipe": self.name,
            "schema": RECIPE_SCHEMA,
            "effective": self.effective(),
            "defaults_fallback": self.defaults_fallback(),
            "filters": {"in": before, "out": len(filtered)},
            "backend": meta.get("backend", ""),
            "channels": meta.get("channels", []),
            "degraded": meta.get("degraded", False),
            "reason": meta.get("reason", ""),
            "ms": meta.get("ms", 0.0),
            "hits": len(hits),
            "declared_evals": self.evals,
            # 通道失败账上解释面（评审必改闭环）：evals/ablation 归因走本账，
            # 不透传则「异常 vs 没注册」在阶梯行混同（channels 在场性只分得开
            # 「零命中 vs 缺席」）。条件键，仅通道失败时出现。
            **({"channel_errors": meta["channel_errors"]}
               if meta.get("channel_errors") else {}),
        }
        return hits, explain

    def search(self, items: list, query: str, *, hit_stats: dict | None = None,
               conn=None) -> list:
        """只要命中（解释面走 run()）。"""
        return self.run(items, query, hit_stats=hit_stats, conn=conn)[0]


# ── 参数面生效域 ─────────────────────────────────────────────────────

class applied:
    """配方参数 → 引擎面的作用域生效域（``with recipe.applied(r): ...``）。

    落点与还原（逐项 save/restore，__exit__ 恒走，异常路径不漏）：
      - backend：``os.environ[MEMORY_ECOLOGY_SEARCH_BACKEND]``——引擎今天的档位
        开关就是 env（retrieve.backend() 每次读），配方在其上做作用域钉定
        （含默认 hybrid 也钉，配方的行为不随进程环境漂移），退出还原原值；
      - limit / scope：走 retrieve.search 形参，不经全局（在 run() 里，不在此）；
      - rrf_k / sig_weight / scan_join_max：retrieve 模块旋钮。注意 RRF_K 的
        默认值在 def 时已绑定（``def rrf_fuse(rankings, k=RRF_K)``），只改模块
        属性传不进 _search_hybrid 的裸调用——所以 rrf_k 同值双写：模块属性 +
        ``rrf_fuse.__defaults__``，退出还原。检索调用面长出显式 params 形参后
        本上下文整体退役（注释即迁移清单）。

    非重入（同一实例嵌套 with 行为未定义）；各进程内存互不影响。
    **线程安全纪律（评审必改 S_eff=88 登记，ledger._LOG_PLAN 同款两层口径）**：
    这里动的全是**进程全局旋钮**（env + retrieve 模块属性 + rrf_fuse.__defaults__，
    无任何锁）——「同一进程内同一时刻只有一个 applied 作用域」这条不变式只有
    设计层一层钉死：调用方顺序跑配方（evals/recipe_grid.run_grid 逐配方×逐任务
    双循环确定性出表；其余经 CLI 子进程，各进程内存互不影响），不存在并发进
    with；机制层**无护栏**（env 写在 GIL 下原子但 save/restore 序列不原子，两个
    线程并发进 applied 会交错互踩——还原序被破坏即串味）。若未来要多线程并发
    跑配方，必须先把检索调用面改成显式 params 形参（见上，本注释即迁移清单）、
    整体退役本上下文，不得静默依赖现状。作用域**内部**的并发（扩展通道咨询
    线程）不在此列：它们读的是本作用域钉好的值，属预期行为。
    """

    def __init__(self, recipe: Recipe):
        self._r = recipe

    def __enter__(self) -> Recipe:
        r = self._r
        self._env_prev = os.environ.get(ENV_BACKEND_KEY)
        os.environ[ENV_BACKEND_KEY] = r.backend
        self._saved = {
            "RRF_K": retrieve.RRF_K,
            "SIG_WEIGHT": retrieve.SIG_WEIGHT,
            "SCAN_JOIN_MAX": retrieve.SCAN_JOIN_MAX,
            "rrf_defaults": retrieve.rrf_fuse.__defaults__,
        }
        if "rrf_k" in r.fusion:
            retrieve.RRF_K = r.fusion["rrf_k"]
            retrieve.rrf_fuse.__defaults__ = (r.fusion["rrf_k"],)
        if "sig_weight" in r.fusion:
            retrieve.SIG_WEIGHT = r.fusion["sig_weight"]
        if "scan_join_max" in r.fusion:
            retrieve.SCAN_JOIN_MAX = r.fusion["scan_join_max"]
        return r

    def __exit__(self, *exc) -> bool:
        retrieve.RRF_K = self._saved["RRF_K"]
        retrieve.SIG_WEIGHT = self._saved["SIG_WEIGHT"]
        retrieve.SCAN_JOIN_MAX = self._saved["SCAN_JOIN_MAX"]
        retrieve.rrf_fuse.__defaults__ = self._saved["rrf_defaults"]
        if self._env_prev is None:
            os.environ.pop(ENV_BACKEND_KEY, None)
        else:
            os.environ[ENV_BACKEND_KEY] = self._env_prev
        return False        # 不吞异常
