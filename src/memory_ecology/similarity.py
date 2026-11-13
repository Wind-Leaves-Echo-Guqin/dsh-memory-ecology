"""similarity —— 相似度统一层（stdlib only，无模型依赖可用）。

旧项目在 4 个地方各自实现 difflib（类型 C 单源裂缝），本模块收编为一处：

    score = ratio(a, b)          # 0..1
    is_same(a, b, threshold=0.8) # 阈值判定

三层后端（**默认 L1，零依赖**）：
  L0 difflib  — SequenceMatcher 字符级 ratio（旧行为，阈值语义不变）
  L1 ngram    — 字符 2/3-gram 余弦 + 同义改写归一（**默认**：纯 stdlib，对中文改写鲁棒）
  L3 embedding— 可选本地 ONNX（惰性 import；缺依赖自动回退 L1 并**只提示一次**）

向量档（eco[vec] extra，文末节）：sqlite-vec 虚表——精确 KNN+元数据预过滤+
按圈/月分区；嵌入挂睡眠引擎后台填充（M1-G2-4）。

红线：本模块**不许**引入强制依赖，也不许在 import 期尝试加载模型（那会让
`python -c "import memory_ecology"` 在干净机器上变慢/失败）。
"""
from __future__ import annotations

import difflib
import math
import os
import re
import sqlite3
import struct
import time
import unicodedata
from collections import Counter
from pathlib import Path

BACKENDS = ("difflib", "ngram", "embedding")
_DEFAULT = "ngram"
_warned: dict[str, bool] = {}


def _norm(s: str) -> str:
    """只留字母数字（去空白/标点/下划线），小写。

    保持逐字符写法不动：`str.lower()` 对词末希腊 Σ 有 final-sigma 特例
    （整体 lower → ς，逐字符 → σ），整串 lower 再正则删**不是**无条件等价；
    门① 的热点是"每对重算"，轮内缓存（PairIndex）把 _norm 降到每轮 ~条目数
    次，这个函数已不在热点上，不值得为它冒口径漂移的险。
    """
    if not s:
        return ""
    return "".join(ch.lower() for ch in str(s) if ch.isalnum())


def ngram_counter(s: str, n: int = 2) -> Counter:
    s = _norm(s)
    if not s:
        return Counter()
    if len(s) < n:
        return Counter(s)
    return Counter(s[i:i + n] for i in range(len(s) - n + 1))


def _norm2(c: Counter) -> float:
    """Counter 的 2-范数（cosine 分母因子）。平方和是整数 → sqrt 逐位确定。"""
    return math.sqrt(sum(v * v for v in c.values()))


def _cosine_dot(c1: Counter, c2: Counter, n1: float, n2: float) -> float:
    """cosine 的核心：共享键点积 / 两侧范数积。供 `cosine` 与 `PairIndex`
    共用（单源）。点积各项都是 int、和也是 int → 与求和顺序无关，逐位可复现，
    所以倒排累加（按 gram 归属重排了求和顺序）与逐对现算同值。"""
    common = c1.keys() & c2.keys()
    if not common:
        return 0.0
    if n1 == 0 or n2 == 0:
        return 0.0
    dot = sum(c1[k] * c2[k] for k in common)
    return dot / (n1 * n2)


def cosine(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    return _cosine_dot(c1, c2, _norm2(c1), _norm2(c2))


# ── 改写归一化（同义词/语序/停用词）──────────────────────────────────
# 只做**提升项**：ratio = max(字面分, 改写分)，只加不减 → 阈值语义不漂移。

_SYNONYMS = {
    # 否定式反义必须排在通用同义词前（短语整体命中后不再拆出"不"）
    "不喜欢长篇大论": "简洁", "不喜欢啰嗦": "简洁", "不喜欢废话": "简洁",
    "不要长篇大论": "简洁", "不要啰嗦": "简洁", "不要废话": "简洁",
    "别长篇大论": "简洁", "别啰嗦": "简洁", "不爱啰嗦": "简洁",
    "用户": "用户", "本人": "用户", "自己": "用户", "我": "用户",
    "偏好": "偏好", "偏爱": "偏好", "喜欢": "偏好", "倾向于": "偏好", "倾向": "偏好",
    "回答": "回答", "答复": "回答", "回复": "回答",
    "简洁": "简洁", "简短": "简洁", "精简": "简洁", "精炼": "简洁",
    "简明": "简洁", "简练": "简洁", "凝练": "简洁",
    "直接": "直接", "直给": "直接", "直说": "直接", "直白": "直接",
    "直截了当": "直接", "开门见山": "直接",
    "冗长": "冗长", "啰嗦": "冗长", "长篇大论": "冗长", "废话": "冗长", "拖沓": "冗长",
    "四道门": "四门", "四个门": "四门", "四门": "四门", "生态四门": "四门",
    "按顺序": "顺序", "按次序": "顺序", "依次": "顺序", "顺序": "顺序",
    "运行": "运行", "执行": "运行", "运转": "运行", "驱动": "运行",
    "写入整合": "整合", "整合": "整合",
    "配额": "配额", "蒸馏": "蒸馏", "巩固": "配额",
    "复核": "复核", "复查": "复核", "审核": "复核",
    "每天": "每天", "每日": "每天",
}
_TERM_RE = re.compile("|".join(
    re.escape(k) for k in sorted(_SYNONYMS, key=len, reverse=True)))
_STOP = frozenset((
    "的", "了", "要", "是", "在", "和", "与", "也", "都", "就", "并", "而", "及",
    "或", "把", "被", "给", "让", "对", "从", "向", "于", "不", "别", "请", "吗",
    "呢", "吧", "啊", "先", "再", "然后", "接着", "之后", "以及", "一个", "一下",
    "很", "太", "更", "最", "会", "能", "可", "有", "没", "最后", "首先", "其次",
))


def canon_tokens(s: str) -> list[str]:
    if not s:
        return []
    text = unicodedata.normalize("NFKC", str(s)).lower()
    out: list[str] = []
    pos = 0
    for m in _TERM_RE.finditer(text):
        out.extend(t for t in re.split(r"[^\w]+", text[pos:m.start()]) if t)
        canon = _SYNONYMS[m.group(0)]
        if canon:
            out.append(canon)
        pos = m.end()
    out.extend(t for t in re.split(r"[^\w]+", text[pos:]) if t)
    return [t for t in out if t and t not in _STOP]


def _paraphrase_tokens(ta: frozenset, tb: frozenset) -> float:
    """改写分核心（只依赖两边 canon token 集合）——`paraphrase_ratio` 与
    `PairIndex` 共用这一个实现（单源，防止两端口径漂移）。"""
    if len(ta) < 2 or len(tb) < 2:
        return 0.0
    shared = ta & tb
    if len(shared) < 2:
        return 0.0
    shorter, longer = sorted((len(ta), len(tb)))
    coverage = len(shared) / shorter
    balance = shorter / longer
    if coverage < 0.75 or balance < 0.5:
        return 0.0
    return min(0.99, coverage * (0.85 + 0.15 * balance))


def paraphrase_ratio(a: str, b: str) -> float:
    """同义改写相似度；0 = 未达改写判据。保守（避免把"话题相近"当"同一事实"）。"""
    return _paraphrase_tokens(set(canon_tokens(a)), set(canon_tokens(b)))


# ── 后端选择 ─────────────────────────────────────────────────────────

def backend() -> str:
    """当前后端名。`MEMORY_ECOLOGY_SIM_BACKEND` 可覆盖；非法值回退默认。"""
    want = (os.environ.get("MEMORY_ECOLOGY_SIM_BACKEND") or "").strip().lower()
    if want in BACKENDS:
        return want
    return _DEFAULT


def ratio(a: str, b: str) -> float:
    """0..1。空串比例：两边都空=1.0，一边空=0.0（与 difflib 直觉一致）。"""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    be = backend()
    if be == "difflib":
        return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()
    if be == "embedding":
        emb = _embedding_ratio(a, b)
        if emb is not None:
            return emb
        # 回退（只提示一次）
        if not _warned.get("embedding"):
            _warned["embedding"] = True
            import sys
            print("similarity: embedding 后端不可用，已回退 ngram（本提示只出现一次）",
                  file=sys.stderr)
    char = cosine(ngram_counter(a, 2), ngram_counter(b, 2))
    return max(char, paraphrase_ratio(a, b))


def is_same(a: str, b: str, threshold: float = 0.8) -> bool:
    return ratio(a, b) >= threshold


# ── 轮内倒排索引（门① 热点路径：候选 × 同圈条目的同源判定）──────────────
#
# 旧写法在 gates.integrate 里对每对 (候选, 条目) 现算 ratio——每对都重建两边
# 的 2-gram Counter 和 canon token 集，O(候选×条目×正文长)。实测 100 候选×
# 300 条目 ≈4.7s、占一次 reconcile 的 91%；门① 上限 500 候选/轮，足以撞穿
# 插件 20s reconcile 客户端超时（目录停止更新）。
#
# 轮内不变量：条目正文在一次 integrate 里只读不改 → 每条文本的特征
# （norm / 2-gram Counter / 2-范数 / canon token 集）**只算一次**；候选经
# 2-gram 倒排表累加点积，只有命中条目才做除法。分数与逐对 ratio() **逐位
# 相同**：
#   · 余弦分子是整数点积（Counter 计数全为 int），与求和顺序无关；分母只除一次
#   · 改写分只依赖两边 token 集合（_paraphrase_tokens 单源）
#   · 并列口径与旧循环一致：按条目加入序单趟扫描、严格大于才替换（先到先得）
# 非 ngram 后端（difflib / embedding）没有可复用的中间特征 → 逐对 ratio()，
# 与旧实现同路径同值。

class _Prepared:
    """单条文本的轮内特征（正文不变 ⇒ 一次准备、逐对复用）。"""
    __slots__ = ("text", "norm", "grams", "norm2", "tokens")

    def __init__(self, text: str):
        self.text = text
        self.norm = _norm(text)
        # 传 norm 进 ngram_counter：_norm 幂等，gram 口径仍单源在 ngram_counter
        self.grams = ngram_counter(self.norm, 2)
        self.norm2 = _norm2(self.grams)
        self.tokens = frozenset(canon_tokens(text))


class PairIndex:
    """一次整合（门①）内的相似度索引。

    `add(text)` 收同圈 active 条目正文（顺序 = 调用方条目序，并列裁定用它），
    `best_match(text) -> (位次, 最高分)` 与「逐对 ratio 取 argmax」等价；
    索引为空或全 0 分 → (-1, 0.0)。
    """

    def __init__(self) -> None:
        self._texts: list[str] = []
        self._preps: list[_Prepared] = []
        self._postings: dict[str, list[tuple[int, int]]] = {}

    def add(self, text: str) -> None:
        i = len(self._preps)
        self._texts.append(text)
        p = _Prepared(text)
        self._preps.append(p)
        for g, v in p.grams.items():
            self._postings.setdefault(g, []).append((i, v))

    def best_match(self, text: str) -> tuple[int, float]:
        if backend() != "ngram":
            best_i, best_s = -1, 0.0
            for i, t in enumerate(self._texts):
                s = ratio(text, t)
                if s > best_s:
                    best_i, best_s = i, s
            return best_i, best_s
        # ratio 的空串口径在特征之前判定：两边都空=1.0，一边空=0.0
        if not text:
            best_i, best_s = -1, 0.0
            for i, t in enumerate(self._texts):
                s = 1.0 if not t else 0.0
                if s > best_s:
                    best_i, best_s = i, s
            return best_i, best_s
        pa = _Prepared(text)
        acc: dict[int, int] = {}
        acc_get = acc.get
        for g, v in pa.grams.items():
            for i, w in self._postings.get(g, ()):
                acc[i] = acc_get(i, 0) + v * w
        best_i, best_s = -1, 0.0
        toks = pa.tokens
        tok_ok = len(toks) >= 2
        # 单趟按加入序扫（并列先到先得）。改写分必须**每对都判**：
        # 共享 ≥2 个 canon 词的两段正文可以没有任何共享 2-gram（如
        # "a_ b_" vs "b_ a_"：余弦=0、改写分=0.99），倒排抓不到这类对。
        for i, pi in enumerate(self._preps):
            s = 0.0
            dot = acc_get(i)
            if dot:
                s = dot / (pa.norm2 * pi.norm2)
            if tok_ok:
                pt = _paraphrase_tokens(toks, pi.tokens)
                if pt > s:
                    s = pt
            if s > best_s:
                best_i, best_s = i, s
        return best_i, best_s


def _embedding_ratio(a: str, b: str) -> float | None:
    """可选 ONNX embedding。**惰性、失败返回 None**，绝不抛。"""
    try:
        import onnxruntime  # noqa: F401
        from tokenizers import Tokenizer  # noqa: F401
    except Exception:
        return None
    try:  # pragma: no cover - 只有装了可选依赖才走到
        from pathlib import Path
        root = os.environ.get("MEMORY_ECOLOGY_MODELS")
        base = Path(root) if root else None
        if base is None or not base.is_dir():
            return None
        return None
    except Exception:
        return None


# ── 向量档（eco[vec] extra：sqlite-vec 虚表，M1-G2-4）────────────────
#
# 蓝图 ②（docs/超越SOTA蓝图-v3.5.0-设计.md §4②）：core 档向量流**关闭**（旗标，
# stdlib IVF 假档已撤——物理不可行且 sqlite-vec 无 IVF）；eco[vec] 档 =
# sqlite-vec 虚表（**精确 KNN**——vec0 0.1.x 根本没有 ANN 索引，MATCH 即全分区
# 暴力扫，这正是"精确"的来源）+元数据预过滤+按圈/月分区，@50k 带预过滤
# p50 <50ms（C 层暴力扫，Python 只做编排）。
#
# 设计决定（逐条对蓝图）：
#   · **独立库文件 `eco-vec.db`**，不寄生 eco.db——vec0 的影子表
#     （*_chunks/*_rowids/*_vector_chunks00…）会进 sqlite_master，core 档的
#     账本必须保持零 extra 结构；"删 vec 表→重放重建"= DROP 虚表就地清空
#     （不物理删文件——红线 1 的「核心包零删除调用」机制封条对全包生效，
#     派生索引的清除也不开例外）。
#   · **内容寻址增量**：vec_content 表记 (content_hash, circle, month, kind)，
#     正文没变就不重嵌（"嵌入挂睡眠引擎后台填充+内容寻址增量"）。
#   · **分区派生自内容而非 mtime**：month 取 frontmatter created/first_seen
#     （与 retrieve.py:281 同键）——mtime 在重放/克隆间会漂，账本派生物的
#     逐位一致口径经不起它。
#   · **backfill 是睡眠引擎（M3）的挂点**：同步批作业、幂等、可断点续跑
#     （内容寻址天然续跑）、单批一事务。留账不在这里私开——ledger sys 账的
#     动作枚举封闭（ledger.py ACTIONS 是唯一事实源），运行统计由返回值交给
#     睡眠引擎，由它按 M3 的账形落账。
#   · **写入热路径零嵌入**：本节所有函数都不在门①/写入路径上被调用。

VEC_DB_NAME = "eco-vec.db"
VEC_TABLE = "vec_entries"
# 缺省批大小：嵌入是毫秒级/条的 CPU 活，批太小付满事务开销、太大独占后台线程
# ——64 对 384 维小模型是常见甜点（bench target 另行实测校准）。
VEC_BATCH = 64

_VEC_PROBE: dict | None = None


class VecUnavailable(RuntimeError):
    """eco[vec] extra 缺席（或扩展加载不可用）——能力流显式关闭，**不假装等价**。"""


class VecError(RuntimeError):
    """向量档数据面错误（维度不符/嵌入回调违约）——与「extra 缺席」分开报。"""


def vec_probe(refresh: bool = False) -> dict:
    """sqlite-vec 可用性探测（惰性 + 缓存；import 期绝不触发——模块红线）。

    返回 {"available": bool, "reason": str, "version": str}；core 档
    available=False 且 reason 指名缺的是 eco[vec] extra（旗标语义，供
    vec_status/vec_query/vec_backfill 三处共用，探测只做一次）。
    """
    global _VEC_PROBE
    if _VEC_PROBE is not None and not refresh:
        return _VEC_PROBE
    info: dict = {"available": False, "reason": "", "version": ""}
    try:
        import sqlite_vec  # eco[vec] extra
    except Exception as exc:
        info["reason"] = "eco[vec] extra 缺席（%s）——向量档关闭" % type(exc).__name__
        _VEC_PROBE = info
        return info
    if not hasattr(sqlite3.Connection, "enable_load_extension"):
        info["reason"] = ("解释器 sqlite3 不支持扩展加载（enable_load_extension）"
                          "——向量档关闭")
        _VEC_PROBE = info
        return info
    try:
        sqlite_vec.loadable_path()
        info["available"] = True
        info["version"] = getattr(sqlite_vec, "__version__", "")
    except Exception as exc:
        info["reason"] = "sqlite-vec 扩展不可用（%s）——向量档关闭" % exc
    _VEC_PROBE = info
    return info


def vec_db_path(root) -> Path:
    """向量档库文件路径（独立于 eco.db，见节注）。root 接受 Root 或任意路径。"""
    base = getattr(root, "path", root)
    return Path(base) / VEC_DB_NAME


def _vec_visible(item: dict) -> bool:
    """进向量档的可见性——与 retrieve.search 的检索视野同口径（retrieve.py:71）：
    archived 状态与 superseded/archived 存续不进近邻，retained/merged 照进。"""
    return (item.get("status") != "archived"
            and item.get("fm", {}).get("fate") not in ("superseded", "archived"))


def vec_month_of(fm: dict) -> str:
    """月分区取值：created/first_seen（与 retrieve.py:281 同键）→ YYYY-MM；
    缺失/垃圾串落 "unknown"（确定性——重放重建同值，逐位一致口径经得起）。"""
    from . import paths as _paths
    d = _paths.parse_ts(fm.get("created") or fm.get("first_seen") or "")
    return d.strftime("%Y-%m") if d else "unknown"


def _connect_vec(root) -> sqlite3.Connection:
    """打开向量档库并加载 sqlite-vec 扩展（复用 paths.connect 的 WAL+busy_timeout）。"""
    probe = vec_probe()
    if not probe["available"]:
        raise VecUnavailable(probe["reason"])
    from . import paths as _paths
    conn = _paths.connect(vec_db_path(root))
    conn.enable_load_extension(True)
    try:
        import sqlite_vec
        sqlite_vec.load(conn)
    finally:
        conn.enable_load_extension(False)
    return conn


def _ensure_vec_table(conn: sqlite3.Connection, dim: int) -> None:
    """建 meta/vec0 虚表/内容寻址表（幂等）。dim 一经落库不可变——vec0 的
    FLOAT[n] 是建表期定死的，换维 = 重建整档（vec_rebuild），不是静默混写。"""
    conn.execute("CREATE TABLE IF NOT EXISTS vec_meta("
                 "key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    row = conn.execute("SELECT value FROM vec_meta WHERE key='dim'").fetchone()
    if row is None:
        conn.execute("INSERT INTO vec_meta(key, value) VALUES('dim', ?)", (str(dim),))
    elif int(row[0]) != dim:
        raise VecError("向量维度不符：库内 dim=%s，本次 dim=%d（换维请 vec_rebuild）"
                       % (row[0], dim))
    conn.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS %s USING vec0(
        entry_id TEXT PRIMARY KEY,
        circle   TEXT PARTITION KEY,
        month    TEXT PARTITION KEY,
        kind     TEXT METADATA,
        emb      FLOAT[%d] distance_metric=cosine)""" % (VEC_TABLE, dim))
    conn.execute("""CREATE TABLE IF NOT EXISTS vec_content(
        entry_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL,
        circle TEXT NOT NULL, month TEXT NOT NULL, kind TEXT NOT NULL,
        embedded_at TEXT NOT NULL)""")
    conn.commit()


def _pack_vec(vec, dim: int) -> bytes:
    """嵌入向量 → vec0 的 float32 BLOB；维度不符即刻拒（不静默截断/补零）。"""
    try:
        vals = [float(v) for v in vec]
    except (TypeError, ValueError):
        raise VecError("嵌入向量含非数值元素")
    if len(vals) != dim:
        raise VecError("嵌入向量维度不符：期望 %d，实得 %d" % (dim, len(vals)))
    return struct.pack("%df" % dim, *vals)


def vec_backfill(root, embed, *, items=None, batch: int = VEC_BATCH) -> dict:
    """后台填充作业（**睡眠引擎 M3 的挂点**）：内容寻址增量、幂等、可续跑。

    embed：Callable[[list[str]], list[Sequence[float]]]——批接口。真实实现
    （384 维小模型）由 eco[vec] 档的模型面供给（`eco models pull`，后续工作项）；
    本函数不 import 任何模型，写入热路径零嵌入的红线由"没人从写入路径调这里"保证。

    增量口径：正文 hash 未变且分区/元数据未动 → 跳过；变了/新条目 → 删旧行
    （分区挪移在 vec0 上不是 UPDATE 能可靠表达的，统一走 DELETE+INSERT）重嵌；
    条目从视野消失（archived/superseded/删档）→ 摘除向量行（派生索引可重建，
    内容真相仍在 FS+账本，不违 V3「永不物理删除」）。

    返回统计 dict（embedded/skipped/pruned/total/dim/elapsed_s/rate_per_s）；
    `rate_per_s` 是 bench `vec_backfill_rate`（≥30/s 判据，M1-G4-3 出数）的
    直接来源。extra 缺席 → VecUnavailable（**先于一切工作**——旗标关闭的档连
    文件都不立，绝不静默退化成空转成功）。
    """
    probe = vec_probe()
    if not probe["available"]:
        raise VecUnavailable(probe["reason"])
    from . import paths as _paths
    if items is None:
        from . import store as _store
        detail = getattr(root, "detail", None) or (Path(root) / "memories" / "detail")
        items = _store.load_detail(Path(detail))
    wanted: dict[str, dict] = {}
    for it in items:
        if not _vec_visible(it):
            continue
        eid = it["fm"].get("id") or it["name"]
        # fm.id 撞名（两文件同一 id）：后到覆盖——load_detail 按文件名排序，
        # 同序同胜者，重放确定性不受影响；撞名本身是门① 的既有对账对象。
        wanted[eid] = {
            "text": it["body"],
            "circle": it.get("scope") or "global",
            "month": vec_month_of(it["fm"]),
            "kind": it.get("type") or "semantic",
            "chash": _paths.fingerprint(it["body"]),
        }
    db = vec_db_path(root)
    if not wanted and not db.exists():
        # 空库空源：连文件都不立——core 档零 footprint 的镜像纪律（V5）。
        return {"ok": True, "embedded": 0, "skipped": 0, "pruned": 0,
                "total": 0, "dim": None, "elapsed_s": 0.0, "rate_per_s": 0.0,
                "db": str(db)}
    conn = _connect_vec(root)
    try:
        return _vec_backfill_conn(conn, embed, wanted, db, batch)
    finally:
        # Windows 上不关连接就留着句柄：后续 vec_rebuild 的 unlink 必 PermissionError
        conn.close()


def _vec_backfill_conn(conn: sqlite3.Connection, embed, wanted: dict,
                       db: Path, batch: int) -> dict:
    from . import paths as _paths
    # 半建库防御：vec_content/vec_meta 在 _ensure_vec_table 里同一 commit 落地，
    # 但崩溃可能停在半路——缺席即按空状态走（该建的随后会建，不抬高成致命错误）。
    have_meta = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                  "AND name='vec_meta'").fetchone())
    state = {r[0]: r[1:] for r in conn.execute(
        "SELECT entry_id, content_hash, circle, month, kind FROM vec_content")} \
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='vec_content'").fetchone() else {}
    todo = sorted(eid for eid, w in wanted.items()
                  if state.get(eid) != (w["chash"], w["circle"], w["month"], w["kind"]))
    pruned = sorted(set(state) - set(wanted))
    if not todo and not pruned:
        row = conn.execute("SELECT value FROM vec_meta WHERE key='dim'").fetchone() \
            if have_meta else None
        dim = int(row[0]) if row else None
        return {"ok": True, "embedded": 0, "skipped": len(wanted),
                "pruned": 0, "total": len(wanted), "dim": dim,
                "elapsed_s": 0.0, "rate_per_s": 0.0, "db": str(db)}
    # dim 由嵌入回调首批产物的长度定（dim 是模型属性，不是配置项）；首批先落
    # _ensure_vec_table 钉死 dim，后续批维度不符即 VecError（不静默混写）。
    t0 = time.monotonic()
    embedded = 0
    dim = None
    step = max(1, int(batch))
    for ci in range(0, len(todo), step):
        chunk = todo[ci:ci + step]
        vecs = list(embed([wanted[eid]["text"] for eid in chunk]))
        if len(vecs) != len(chunk):
            raise VecError("嵌入回调违约：要 %d 条向量，实得 %d 条" % (len(chunk), len(vecs)))
        if ci == 0:
            _ensure_vec_table(conn, len(list(vecs[0])))
            dim = int(conn.execute(
                "SELECT value FROM vec_meta WHERE key='dim'").fetchone()[0])
        for eid, vec in zip(chunk, vecs):
            w = wanted[eid]
            conn.execute("DELETE FROM %s WHERE entry_id=?" % VEC_TABLE, (eid,))
            conn.execute("INSERT INTO %s(entry_id, circle, month, kind, emb) "
                         "VALUES (?,?,?,?,?)" % VEC_TABLE,
                         (eid, w["circle"], w["month"], w["kind"], _pack_vec(vec, dim)))
            conn.execute("INSERT OR REPLACE INTO vec_content(entry_id, content_hash, "
                         "circle, month, kind, embedded_at) VALUES (?,?,?,?,?,?)",
                         (eid, w["chash"], w["circle"], w["month"], w["kind"],
                          _paths.now()))
        conn.commit()   # 单批一事务：崩溃/被打断 → 已提交批有效，未到批下轮重算（幂等续跑）
        embedded += len(chunk)
    if pruned:
        # 半建库防御（评审必改）：prune-only 路径不经过上面批循环里的
        # _ensure_vec_table，虚表缺席（崩溃停在半路）时 DELETE vec_entries 会
        # OperationalError——表缺席即无向量行可删，只清 content 侧账，与
        # 「半建库不抬高成致命错误」的 docstring 口径对齐。
        have_vec = bool(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (VEC_TABLE,)).fetchone())
        for eid in pruned:
            if have_vec:
                conn.execute("DELETE FROM %s WHERE entry_id=?" % VEC_TABLE, (eid,))
            conn.execute("DELETE FROM vec_content WHERE entry_id=?", (eid,))
        conn.commit()
    elapsed = time.monotonic() - t0
    return {"ok": True, "embedded": embedded, "skipped": len(wanted) - len(todo),
            "pruned": len(pruned), "total": len(wanted), "dim": dim,
            "elapsed_s": round(elapsed, 3),
            "rate_per_s": round(embedded / elapsed, 1) if elapsed > 0 and embedded else 0.0,
            "db": str(db)}


def vec_query(root, query_vec, k: int = 5, *, circle: str | None = None,
              month: str | None = None, kind: str | None = None) -> list[dict]:
    """精确 KNN + 元数据预过滤 + 圈/月分区约束（虚表一条 SQL，C 层完成）。

    `query_vec` 是**已嵌入**的查询向量——查询侧嵌入由调用方（检索编排/睡眠引擎）
    供给，本函数不碰模型。分区键传 None = 不约束（跨全部分区扫）；vec0 0.1.x 无
    ANN 索引，MATCH 本身就是暴力精确扫，与「删表重放→逐位一致」同语义同实现。
    extra 缺席 → VecUnavailable（旗标关闭，不假装等价）；档未建/为空 → []。
    """
    probe = vec_probe()
    if not probe["available"]:
        raise VecUnavailable(probe["reason"])
    db = vec_db_path(root)
    if not db.exists():
        return []
    conn = _connect_vec(root)
    try:
        row = conn.execute("SELECT value FROM vec_meta WHERE key='dim'").fetchone()
        if row is None:   # 立了文件但没立档（半建库，同 backfill 的防御口径）→ 空档
            return []
        blob = _pack_vec(query_vec, int(row[0]))
        where = ["emb MATCH ?", "k = ?"]
        params: list = [blob, max(1, int(k))]
        for col, val in (("circle", circle), ("month", month), ("kind", kind)):
            if val is not None:
                where.insert(0, "%s = ?" % col)
                params.insert(0, val)
        rows = conn.execute(
            "SELECT entry_id, distance FROM %s WHERE %s ORDER BY distance"
            % (VEC_TABLE, " AND ".join(where)), params).fetchall()
    except sqlite3.OperationalError as exc:
        # 半建库（无 vec_meta/vec_content）：按空档报，不把派生索引的残态抬高成查询异常
        if "no such table" in str(exc):
            return []
        raise
    finally:
        conn.close()
    return [{"id": r[0], "distance": r[1]} for r in rows]


def vec_rebuild(root, embed, **kw) -> dict:
    """删表重放（V1「删派生索引→重放→逐位一致」的执行面）：DROP vec0 虚表+
    清内容寻址状态（**就地**，不物理删文件——理由见节注），dim 由新批重钉，
    然后全量回填。重放源 = FS detail 真相 + 内容寻址——结果逐位一致由
    tests/test_vec_tier.py 钉住。"""
    conn = _connect_vec(root)
    try:
        names = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if VEC_TABLE in names:
            conn.execute("DROP TABLE %s" % VEC_TABLE)
        for t in ("vec_meta", "vec_content"):
            if t in names:
                conn.execute("DELETE FROM %s" % t)
        conn.commit()
    finally:
        conn.close()
    return vec_backfill(root, embed, **kw)


def vec_status(root) -> dict:
    """旗标面板（core 档自省入口，**绝不抛**）：extra 缺席 →
    {"available": False, "flag": "closed", "reason": 指名 eco[vec]}——
    调用方据此把向量流渲染为「关闭」，不得拿词面结果冒充向量结果（V5）。"""
    probe = vec_probe()
    info = {"available": probe["available"], "flag": "closed", "reason": probe["reason"],
            "version": probe.get("version", ""), "db": str(vec_db_path(root)),
            "dim": None, "rows": 0, "embedded": 0}
    if not probe["available"]:
        return info
    db = vec_db_path(root)
    if not db.exists():
        info["flag"] = "empty"
        return info
    try:
        conn = _connect_vec(root)
        try:
            row = conn.execute("SELECT value FROM vec_meta WHERE key='dim'").fetchone()
            info["dim"] = int(row[0]) if row else None
            info["rows"] = conn.execute("SELECT count(*) FROM %s" % VEC_TABLE).fetchone()[0]
            info["embedded"] = conn.execute("SELECT count(*) FROM vec_content").fetchone()[0]
        finally:
            conn.close()
        info["flag"] = "open"
    except (sqlite3.Error, VecError) as exc:
        info["flag"] = "error"
        info["reason"] = str(exc)
    return info
