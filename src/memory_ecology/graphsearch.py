"""graphsearch —— 两级图检索（蓝图 §4③「两级图检索」/ 上限表·③延迟判据；工作项
M2-G2-1）。

两级分野（验收口径，上一轮反馈原文：「PPR <300ms+默认模式 hybrid p50 <30ms 回归
不破——挂上限表 ③ 两级图检索的延迟判据」）：
  一级 ``hop()``    **默认路径**：top-k 局部 hop——从查询种子出发沿 rel 边走
                    HOP_DEPTH 层的邻域扩张，代价 = 一次有界装载（HOP_EDGE_CAP
                    封顶）+ 邻域 BFS，**全图迭代结构上不在场**（§8「不做」清单
                    「默认路径上的 PPR 全图迭代」的本体防线：本模块里唯一会全图
                    迭代的机器是 _ppr_scores，hop 的调用链摸不到它，测试钉住）；
  二级 ``deep()``   **graph-deep 配方（opt-in 专属）**：Personalized PageRank
                    幂迭代扩散。延迟口径（上限表·③「PPR <300ms」的落地，
                    2026-11-16 评审收口降档）：deadline 硬闸（PPR_DEADLINE_MS=300）
                    只约束**迭代段**——装载后与每轮迭代间逐点检查，超闸即返回
                    已扩散的部分排名并出旗（deadline_hit）；闸前的种子提取
                    （O(items) 全扫）与装载+建邻接（PPR_MAX_EDGES 有界、闸前
                    不可中断）不在硬闸管辖内——<300ms 不是端到端机械保证，
                    端到端口径 = 「迭代段硬闸 + 装载有界」的组合。

查询种子缓存（蓝图 §4③「PPR 带查询种子缓存，配方专属」）：
  种子提取 = 查询词面 × 宇宙全扫（O(items)）——PPR 的钱主要花在这而不是迭代上。
  缓存把 (查询词面, 圈, 语料指纹) → 种子集 记在进程内（_SEED_CACHE，FIFO 有界），
  **只有 deep() 读写它**；hop 不碰缓存（配方专属的字面执行——默认路径不背缓存
  一致性的账，测试钉住 hop 调用前后缓存零变化）。语料指纹 = (len, 首末条 id,
  全量内容摘要)——条目集变形与条目内容变形（含等量重写）都失配重算；缓存是
  配方循环的性能器件，不是第二个真相源。

边界（如实写明，接线属后继批次——本项文件清单只许 graphsearch/tests 两文件）：
  - **import 零副作用**：本模块不注册检索通道、不改任何引擎旋钮（测试钉住
    ``retrieve._CHANNELS`` 不因 import 变化）；后继接线 = 以 CHANNEL_NAME 把
    hop 挂进引擎的通道注册口、deep 挂进配方侧，签名（items, query, limit,
    scope）已按通道契约对齐。
  - **图在宇宙内闭合**：rel 边端点经条目别名表（fm.id/name → 规范 id）映射，
    映射不到的外点（corroborates 边的 dst=会话 id 等）舍弃——通道输出的 id
    反正要过 retrieve 的宇宙过滤，路经外点的间接扩散属已知召回边界。
  - **边权不分型**：五边同权双向（v1 口径；kind 维权重属配方网格调参的后继项）；
    唯一的边筛选是 invalid_at 非空跳过——RESTORE 回滚后的 superseded_by 关系
    已失效（rel 双时态语义），失效的取代关系不再走。
  - 读侧 fail-open 与 rel 同款：连接打不开 / rel 表不在场 / 查询失败 → 空排名
    + LAST.reason（缺席不假装，绝不抛）。
"""
from __future__ import annotations

import hashlib
import sqlite3
import time

from . import paths

# ── 一级：局部 hop 的有界旋钮 ─────────────────────────────────────────
HOP_DEPTH = 2          # 扩张层数（默认路径的"局部"定义：种子邻域两层）
HOP_DECAY = 0.5        # 距离衰减：score = HOP_DECAY ** dist（dist=0 即种子本身）
# 访问节点上限（邻域失控的保险丝）。检查在**层间**（_hop_bfs 循环条件，
# 2026-11-30 二轮评审：措辞「超限截断」曾强于机制——单层扩张可整层越限，
# 单层的硬界是装载闸 HOP_EDGE_CAP 与 deadline，不是本值）。
HOP_MAX_NODES = 1000
HOP_EDGE_CAP = 20000   # 单次装载边数上限（rel 全表行数的一倍保险；装载是 hop
                       # 的主要成本，20k 行 :memory: 实测 ~5ms，30ms 预算内）
HOP_DEADLINE_MS = 25.0  # hop 自身软闸：混合档预算 30ms 是**整次检索**的，图通道
                        # 只许占其中一份——超闸返回已访问部分 + deadline_hit 出旗

# ── 二级：graph-deep 配方（PPR）的有界旋钮 ────────────────────────────
PPR_MAX_EDGES = 50000  # 装载边数上限（第二道闸：装载 ~40ms/50k 行量级，预算内）
PPR_ITERS = 30         # 幂迭代轮数上限（L1 收敛判据通常 10 轮内触发，30 是余量）
PPR_TOL = 1e-4         # L1 质量增量 < 此值判收敛
PPR_DAMPING = 0.85     # 阻尼系数（PageRank 标准取值：1-d 的质量折回种子）
PPR_DEADLINE_MS = 300.0  # 上限表·③判据：graph-deep 配方 PPR <300ms——deadline
                         # 硬闸，**迭代段**（装载后/轮间）逐点检查，超闸即停并出
                         # 旗；种子提取与装载不归闸管（装载有界是另一道闸，模块
                         # docstring 延迟口径）

SEED_MAX = 16          # 种子数上限（词面分最高的前 N 条；PPR 质量均分给种子）
SEED_CACHE_MAX = 64    # 种子缓存条数上限（FIFO 逐出）

CHANNEL_NAME = "graph"  # 后继接线时的注册名（本批不注册——见模块 docstring 边界）

# 查询种子缓存（配方专属，模块 docstring「查询种子缓存」节）：键=(词面元组, 圈,
# 语料指纹)，值=种子 id 元组。FIFO 逐出（dict 保插入序，pop 最旧）；命中与否经
# LAST["seed_cache"] 出账（hit/miss；hop 恒 "bypass"——它不经过缓存）。
_SEED_CACHE: dict = {}

# 最近一次调用的账（retrieve.LAST_SEARCH 同款口径：给调用方的可观测出口；并发
# 下别当真相源读，要账就在调用点串行消费）。hop/deep 各写同一份，"level" 分野。
LAST: dict = {}


def cache_clear() -> None:
    """清空查询种子缓存（测试与运维出口；配方切换语料后主动失效用）。"""
    _SEED_CACHE.clear()


# ── 宇宙与种子 ───────────────────────────────────────────────────────

def _universe(items: list[dict], scope: str | None) -> dict:
    """items → 别名表 {raw 端点 → 规范 id}（含 id/name 双别名，rel 边的端点是
    文件名而条目身份可能只认 fm.id——store.items_true_at 同款双查口径）。

    候选过滤与 retrieve._search_hybrid 同一谓词：archived / superseded 不进图；
    scope 真值时留 scope+global（与通道出境预滤、融合输出侧同一谓词）。"""
    alias: dict = {}
    for it in items:
        if it.get("status") in ("archived",) or \
                (it.get("fm") or {}).get("fate") == "superseded":
            continue
        if scope and it.get("scope") not in (scope, "global"):
            continue
        name = str(it.get("name") or "")
        canon = str((it.get("fm") or {}).get("id") or "") or name
        if not canon:
            continue
        for a in {canon, name}:
            if a:
                alias.setdefault(a, canon)
    return alias


def _corpus_stamp(items: list[dict]) -> tuple:
    """语料指纹（种子缓存键的语料位）：(len, 首条 id, 末条 id, 内容摘要)。
    摘要 = 全部 (规范 id, body) 的 sha256（序敏感——items 序来自 load_detail 的
    sorted(glob)，条目变形/中段改写/等量重写都改变摘要）。2026-11-16 评审：
    旧指纹 (len, 首末 id) 识别不了**等量重写**——把种子词写进中段条目 body
    后指纹不变，缓存 hit 旧种子、静默改变配方排名（错种子形态，实测复现）。
    代价：指纹计算本身 O(items)——只哈希不打分，缓存省下的仍是词面打分与
    排序；缓存是性能器件不是真相源，指纹宁可贵也要真。"""
    a = items[0] if items else None
    b = items[-1] if items else None
    def fid(it):
        return str((it.get("fm") or {}).get("id") or it.get("name") or "") \
            if it else ""
    h = hashlib.sha256()
    for it in items:
        h.update(fid(it).encode("utf-8", "replace"))
        h.update(b"\x00")
        h.update(str(it.get("body") or "").encode("utf-8", "replace"))
        h.update(b"\x00")
    return (len(items), fid(a), fid(b), h.hexdigest())


def _seeds(items: list[dict], query: str, scope: str | None) -> list[str]:
    """查询 → 种子 id（词面分 top SEED_MAX；零词面交集 → 空——**no-seeds 是
    合法零命中**，两级调用方都照常出空排名）。打分单源 = retrieve.terms/score
    （惰性 import：retrieve 拖着 config/store，本模块不进启动链——ledger 先例）；
    id 串拼进打分正文（id 内嵌 slug，标题词命中也是词面命中）。"""
    from . import retrieve as _r
    ts = _r.terms(query)
    if not ts:
        return []
    scored = []
    for it in items:
        if it.get("status") in ("archived",) or \
                (it.get("fm") or {}).get("fate") == "superseded":
            continue
        if scope and it.get("scope") not in (scope, "global"):
            continue
        canon = str((it.get("fm") or {}).get("id") or "") or str(it.get("name") or "")
        if not canon:
            continue
        s = _r.score("%s\n%s" % (canon, it.get("body") or ""), ts)
        if s > 0:
            scored.append((canon, s))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return [c for c, _ in scored[:SEED_MAX]]


def _seeds_cached(items: list[dict], query: str, scope: str | None) -> tuple:
    """带缓存的种子提取（**只有 deep 走这里**——配方专属）→ (seeds, "hit"|"miss")。
    键含查询词面元组（不同查询互不串）；失配/逐出/清空一律重算（miss）。
    空种子不入缓存（2026-11-16 评审 R1：与 no-seeds reason 文案对齐收口——
    零命中不占缓存位，语料补上词面后同查询走 miss 重算；空种子缓存了也是
    恒 miss 等价物，只会白占 FIFO）。"""
    from . import retrieve as _r
    key = (tuple(_r.terms(query)), scope or "", _corpus_stamp(items))
    hit = _SEED_CACHE.get(key)
    if hit is not None:
        return list(hit), "hit"
    seeds = _seeds(items, query, scope)
    if not seeds:
        return seeds, "miss"
    if len(_SEED_CACHE) >= SEED_CACHE_MAX and key not in _SEED_CACHE:
        _SEED_CACHE.pop(next(iter(_SEED_CACHE)))   # FIFO：逐出最旧
    _SEED_CACHE[key] = tuple(seeds)
    return seeds, "miss"


# ── rel 装载与邻接表 ─────────────────────────────────────────────────

def _conn_of(items: list[dict]):
    """默认根只读探测（调用方没传 conn 时；retrieve._probe_conn 同款逻辑——
    那是私有函数，此处按同一口径自立，根猜错不了：候选还要过别名表宇宙过滤）。
    库不存在/打不开 → None（fail-open）。"""
    if not items:
        return None
    p = items[0].get("path")
    if not p:
        return None
    from pathlib import Path
    return paths.connect_ro(Path(p).parent.parent.parent / "eco.db")


def _load_rows(conn, cap: int) -> tuple:
    """rel 全表有界装载 → (rows[(src,dst,invalid_at)], truncated)。
    LIMIT cap+1 探截断（多取一行只为出旗，不入邻接）。rowid 序 = 账行插入序，
    确定性装载。表不在场/读不动 → sqlite3.Error 上抛（调用方 fail-open 收口）。"""
    rows = conn.execute(
        "SELECT src, dst, invalid_at FROM rel ORDER BY rowid LIMIT ?",
        (int(cap) + 1,)).fetchall()
    return rows[:cap], len(rows) > cap


def _build_adj(rows: list, alias: dict) -> dict:
    """装载行 → 邻接表 {node → sorted[neighbor]}：端点经别名表映射（宇宙内闭合，
    外点舍弃——模块 docstring 边界）；invalid_at 非空（RESTORE 后已失效的取代
    关系）与自环跳过；邻接去重（平行边不同 ts 会让度数虚高）。邻居表 sorted
    ——集合迭代序受 PYTHONHASHSEED 漂移，排序后扩散/排名逐位确定。"""
    adj: dict = {}
    for src, dst, invalid_at in rows:
        if invalid_at or not src or not dst or src == dst:
            continue
        s, d = alias.get(src), alias.get(dst)
        if not s or not d:
            continue
        adj.setdefault(s, set()).add(d)
        adj.setdefault(d, set()).add(s)
    return {n: sorted(vs) for n, vs in adj.items()}


# ── 一级：局部 hop（默认路径）────────────────────────────────────────

def hop(items: list[dict], query: str, limit: int = 32, scope: str | None = None,
        *, conn=None, deadline_ms: float | None = None,
        edge_cap: int | None = None) -> list[str]:
    """top-k 局部 hop（一级，默认路径/混合档图通道形）→ 规范 id 排名。

    种子出发多源 BFS HOP_DEPTH 层，score = HOP_DECAY**dist（种子本身 dist=0 也
    进排名——词面通道已举它一次，图通道再举是 redundant 但无害的 RRF 票）。
    **结构上不做全图迭代**：不调用 PPR 机器（测试以「_ppr_scores 被调用即炸」
    钉住）、不碰种子缓存（配方专属）；代价 = 有界装载（edge_cap，默认
    HOP_EDGE_CAP）+ 有界邻域（HOP_MAX_NODES **层间**检查——超限只是下层不再
    扩，单层扩张可整层越限、单层实际界=装载闸 HOP_EDGE_CAP）+ 软闸
    （deadline_ms，默认
    HOP_DEADLINE_MS——30ms 是整次混合检索的预算，图通道只占一份）。

    账面 LAST：{level:"hop", ms, seeds, seed_cache:"bypass", edges_loaded,
    truncated, visited, deadline_hit, reason}。空排名时 reason 说明缺席原因
    （no-seeds / 无连接 / rel 读不动——fail-open，绝不抛）。
    """
    t0 = time.perf_counter()
    dl_ms = HOP_DEADLINE_MS if deadline_ms is None else max(0.0, float(deadline_ms))
    deadline = t0 + dl_ms / 1000.0
    cap = HOP_EDGE_CAP if edge_cap is None else max(1, int(edge_cap))
    own = conn is None
    fconn = conn if conn is not None else _conn_of(items)
    # 失败路径的账面真值（2026-11-16 评审）：_seeds 在 except 之前可能已真跑
    # ——except 里透传实况，不许恒报 seeds=0（失败态账面与真实状态一致）。
    seeds: list[str] = []
    try:
        if fconn is None:
            return _account("hop", t0, [], seeds=0, seed_cache="bypass",
                            edges_loaded=0, truncated=False, visited=0,
                            deadline_hit=False,
                            reason="图通道无可用连接（未传 conn 且 items 根上"
                                   "没有可读的 eco.db）")
        seeds = _seeds(items, query, scope)
        if not seeds:
            return _account("hop", t0, [], seeds=0, seed_cache="bypass",
                            edges_loaded=0, truncated=False, visited=0,
                            deadline_hit=False,
                            reason="no-seeds：查询与宇宙零词面交集，hop 无处出发")
        rows, truncated = _load_rows(fconn, cap)
        alias = _universe(items, scope)
        adj = _build_adj(rows, alias)
        state: dict = {"hit": False}
        dist = _hop_bfs(adj, seeds, deadline, state)
        # dist 的键已是规范 id（_build_adj 把端点映射过别名表）——直接计分。
        scores: dict = {}
        for node, d in dist.items():
            scores[node] = HOP_DECAY ** d
        out = [i for i, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))]
        return _account("hop", t0, _clip(out, limit), seeds=len(seeds),
                        seed_cache="bypass", edges_loaded=len(rows),
                        truncated=truncated, visited=len(dist),
                        deadline_hit=state["hit"],
                        reason=("deadline：%.0fms 软闸触发，返回已访问邻域" % dl_ms)
                               if state["hit"] else "")
    except Exception as exc:  # noqa: BLE001 — 读侧 fail-open 不止 sqlite3.Error
        # （二轮评审 2026-11-30：错型 conn 的 AttributeError 等非 sqlite3 异常
        # 曾穿透「绝不抛」措辞——docstring 与机制对齐取 except 面扩宽。）
        return _account("hop", t0, [], seeds=len(seeds), seed_cache="bypass",
                        edges_loaded=0, truncated=False, visited=0,
                        deadline_hit=False,
                        reason="rel 读侧失败（fail-open）：%s: %s"
                               % (type(exc).__name__, exc))
    finally:
        if own and fconn is not None:
            fconn.close()


def _hop_bfs(adj: dict, seeds: list[str], deadline: float, state: dict) -> dict:
    """多源分层 BFS：node → 最小跳距（首触即最短——逐层扩张、先到先占）。
    有界：层数 HOP_DEPTH、访问节点 HOP_MAX_NODES（**层间**检查——单层扩张可
    整层越限，单层界=HOP_EDGE_CAP 装载闸；2026-11-30 二轮评审措辞收敛）、
    deadline 逐层检查（超闸出旗返回已访问部分——软闸只截断扩张，不假装跑完）。
    frontier sorted：扩张序确定，截断发生时截谁也是确定的。"""
    dist = {s: 0 for s in seeds}
    frontier = sorted(seeds)
    while frontier and len(dist) < HOP_MAX_NODES:
        # 当前扩张层 = frontier 的最小跳距 + 1（多源分层：首触即最短，frontier
        # 内节点同层）；超过 HOP_DEPTH 的层不再扩。
        depth = max(dist[u] for u in frontier) + 1
        if depth > HOP_DEPTH:
            break
        nxt = set()
        for u in frontier:
            for v in adj.get(u, ()):
                if v not in dist:
                    dist[v] = depth
                    nxt.add(v)
        frontier = sorted(nxt)
        if deadline and time.perf_counter() > deadline:
            state["hit"] = True
            break
    return dist


# ── 二级：graph-deep 配方（PPR，opt-in 专属）─────────────────────────

def deep(items: list[dict], query: str, limit: int = 32, scope: str | None = None,
         *, conn=None, deadline_ms: float | None = None,
         edge_cap: int | None = None) -> list[str]:
    """graph-deep 配方（二级，opt-in 专属）= Personalized PageRank → 规范 id
    排名。与 hop 的分野不是参数是**机器**：幂迭代把质量沿边全网扩散（多跳
    multihop 召回的本体），代价全图级——所以只许配方路径调用，默认路径的
    hop 摸不到它。

    延迟判据（上限表·③）的三道闸，缺一不可：
      1. deadline 硬闸：deadline_ms（默认 PPR_DEADLINE_MS=300）在**装载后与
         每轮迭代间**检查，超闸即停——返回已扩散的质量排名（部分收敛仍是合法
         排名，多轮迭代的单调收敛性保证它劣于全收敛但不劣于种子序）+ deadline_hit
         出旗；
      2. 装载有界：edge_cap（默认 PPR_MAX_EDGES）+ LIMIT cap+1 截断出旗；
      3. 种子缓存：种子提取（O(items) 全扫）是 PPR 的主成本，缓存把重复查询
         的种子提取降为 dict 查（配方专属——hop 不碰，见模块 docstring）。

    迭代口径：score_{t+1}(v) = (1-d)·seed(v) + d·Σ_{u→v} score_t(u)/deg(u)，
    无向化邻接（_build_adj）；悬挂质量（无出边节点）不回流——teleport 项保
    质量不塌缩，排名用途下是标准近似。收敛判据 L1 增量 < PPR_TOL。
    账面 LAST：{level:"deep", ms, seeds, seed_cache, edges_loaded, truncated,
    iters, converged, deadline_hit, reason}。
    """
    t0 = time.perf_counter()
    dl_ms = PPR_DEADLINE_MS if deadline_ms is None else max(0.0, float(deadline_ms))
    deadline = t0 + dl_ms / 1000.0
    cap = PPR_MAX_EDGES if edge_cap is None else max(1, int(edge_cap))
    own = conn is None
    fconn = conn if conn is not None else _conn_of(items)
    # 失败路径的账面真值（2026-11-16 评审）：_seeds_cached 在 except 之前可能
    # 已真跑**且已写缓存**——except 里透传实况，不许恒报 bypass/seeds=0
    # （失败态账面与真实状态一致，排障时 LAST 才可信）。
    seeds: list[str] = []
    cache_state = "bypass"
    try:
        if fconn is None:
            return _account("deep", t0, [], seeds=0, seed_cache="bypass",
                            edges_loaded=0, truncated=False, iters=0,
                            converged=False, deadline_hit=False,
                            reason="图通道无可用连接（未传 conn 且 items 根上"
                                   "没有可读的 eco.db）")
        seeds, cache_state = _seeds_cached(items, query, scope)
        if not seeds:
            return _account("deep", t0, [], seeds=0, seed_cache=cache_state,
                            edges_loaded=0, truncated=False, iters=0,
                            converged=False, deadline_hit=False,
                            reason="no-seeds：查询与宇宙零词面交集，PPR 无种子"
                                   "可播（零命中是合法形，缓存不记空种子）")
        rows, truncated = _load_rows(fconn, cap)
        alias = _universe(items, scope)
        adj = _build_adj(rows, alias)
        seed_dist = {s: 1.0 / len(seeds) for s in seeds}
        state: dict = {"hit": False}
        scores, iters, converged = _ppr_scores(adj, seed_dist, deadline, state)
        out = [i for i, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))]
        return _account("deep", t0, _clip(out, limit), seeds=len(seeds),
                        seed_cache=cache_state, edges_loaded=len(rows),
                        truncated=truncated, iters=iters, converged=converged,
                        deadline_hit=state["hit"],
                        reason=("deadline：%.0fms 预算触发，返回部分收敛排名"
                                % dl_ms) if state["hit"] else "")
    except Exception as exc:  # noqa: BLE001 — 读侧 fail-open 不止 sqlite3.Error
        # （二轮评审 2026-11-30：与 hop 同款——except 面扩宽对齐「绝不抛」。）
        return _account("deep", t0, [], seeds=len(seeds), seed_cache=cache_state,
                        edges_loaded=0, truncated=False, iters=0,
                        converged=False, deadline_hit=False,
                        reason="rel 读侧失败（fail-open）：%s: %s"
                               % (type(exc).__name__, exc))
    finally:
        if own and fconn is not None:
            fconn.close()


def _ppr_scores(adj: dict, seed_dist: dict, deadline: float,
                state: dict) -> tuple:
    """PPR 幂迭代本体 → (scores, iters, converged)。只扩散种子可达子图（初始
    质量只在种子上，无质量节点不进迭代）——"全图迭代"的成本界是可达集而非
    全表，deadline 逐轮检查兜住可达集本身失控的形态（超闸出旗返回部分收敛）。
    delta 的两段和：nxt 侧（在场/新增）+ cur 侧（质量耗尽消失的节点）——只算
    nxt 侧会漏掉消失质量，L1 判据就虚低了。"""
    d = PPR_DAMPING
    cur = dict(seed_dist)
    iters, converged = 0, False
    for _ in range(PPR_ITERS):
        # deadline 在**轮首**检查（每轮仅此一查——轮尾的重复查询已去，
        # 2026-11-30 二轮评审：超闸在下轮轮首出旗，返回面与 iters 口径不变）：
        # 装载吃掉预算时 iters=0 直接返回种子序（种子本身就是合法的退化
        # 排名）——一整轮迭代都不许超闸白跑。
        if time.perf_counter() > deadline:
            state["hit"] = True
            break
        iters += 1
        nxt: dict = {}
        for s, w in seed_dist.items():
            nxt[s] = (1.0 - d) * w
        for u, m in cur.items():
            nbrs = adj.get(u)
            if not nbrs:
                continue
            share = d * m / len(nbrs)
            for v in nbrs:
                nxt[v] = nxt.get(v, 0.0) + share
        delta = 0.0
        for n, v in nxt.items():
            delta += abs(v - cur.get(n, 0.0))
        for n, v in cur.items():
            if n not in nxt:
                delta += v
        cur = nxt
        if delta < PPR_TOL:
            converged = True
            break
    return cur, iters, converged


# ── 账面出口 ─────────────────────────────────────────────────────────

def _clip(out: list, limit: int) -> list:
    """limit 收口（2026-11-16 评审）：≤0 → 空排名（0=调用方明说要空，钳成
    1 条是静默变形；负数同理）；正数 = 前 limit 条。"""
    n = int(limit)
    return out[:n] if n > 0 else []


def _account(level: str, t0: float, ranking: list, **fields) -> list:
    """写 LAST（retrieve.LAST_SEARCH 同款：clear+update 整体换账）并透传排名。"""
    LAST.clear()
    LAST.update({"level": level,
                 "ms": round((time.perf_counter() - t0) * 1000, 2),
                 "reason": "", **fields})
    return ranking
