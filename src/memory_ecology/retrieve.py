"""retrieve —— 词面检索、目录载荷、物化视图（stdlib only）。

三条从旧项目继承的硬结论（别再重新发明）：
  1. **目录进系统提示词，不进对话消息**。实测上下文 append-only，每条追加都会加长
     之后每一次请求的前缀；做成 `systemPrompt.section` 只付一次且走缓存。
  2. **预算按字符不按条数**。条数是假闸门（20 条 200 字的目录和 20 条 20 字的一样"合规"）。
  3. **物化成文件是正确性要求，不是优化**。dsh 在 agent 创建后 ~10ms 装配系统提示词，
     子进程取数要 80ms，任何"异步取数后回填"必然输。
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from pathlib import Path

from . import config as _config, paths, pii, store

CATALOG_DEFAULT = _config.CATALOG_LIMIT
CATALOG_LINE_MAX = 90
SEARCH_DEFAULT = _config.SEARCH_LIMIT
CATALOG_BUDGET = _config.CATALOG_BUDGET_CHARS


# ── 词面检索 ─────────────────────────────────────────────────────────

def terms(query: str) -> list[str]:
    """查询 → 检索词。

    拉丁词整词；中文**整串 + 2-gram**（中文常用词恰是 2 字）。这是纯 stdlib 能做到的
    最好折中——再加就需要分词词典或 embedding（P4 才做，别在本版偷渡）。
    """
    q = paths.norm_text(query).lower()
    out: list[str] = []
    for w in re.findall(r"[a-z0-9_+.#-]{2,}", q):
        out.append(w)
    for run in re.findall(r"[\u4e00-\u9fff]{2,}", q):
        out.append(run)
        for i in range(len(run) - 1):
            out.append(run[i:i + 2])
    seen, uniq = set(), []
    for t in out:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def score(body: str, ts: list[str]) -> float:
    """词频 × 词长权重 ÷ √正文长度（长短条目公平）。"""
    low = body.lower()
    s = 0.0
    for t in ts:
        c = low.count(t)
        if not c:
            continue
        s += (1.0 + 0.35 * max(0, len(t) - 2)) * c
    if s <= 0:
        return 0.0
    return s / (max(12, len(low)) ** 0.5)


def search(items: list[dict], query: str, limit: int = SEARCH_DEFAULT,
           scope: str | None = None, hit_stats: dict | None = None,
           conn=None, meta: dict | None = None) -> list[dict]:
    """在 items 上做检索（v3.5.0：**混合默认路径**，见下方"混合检索核"）。
    **只读**——记账由调用方决定（`cmd_search` 才写 hit）。

    - `conn`：FTS 通道用的 sqlite 连接（只读即可）。缺省时从 items 自证根路径
      （`_items_root`）尽力只读打开——错不了根，因为候选还要过 items 宇宙过滤。
    - `meta`：传入 dict 时回填通道账（backend/channels/degraded/reason/ms）——
      **降级旗标的契约出口**；扩展通道失败（调用异常、返回形违约或挂起超时，
      见 register_channel 契约）另落 `channel_errors`（通道名 → "异常类: 消息"
      /"timeout: …"，仅失败时出现的条件键）。
      cmd_search 直传 meta 并把账透进自己的输出面；模块级 `LAST_SEARCH` 是给
      **还没改传 meta 的调用方**预留的读口（同一份账）——并发下别把它当真相
      源读（clear/update 非原子，要账就传 meta）。
    """
    t0 = time.perf_counter()
    ts = terms(query)
    if not ts:
        # **no-terms 早退纳入零命中旗标口径**（M1-G2-4 接线前收口）：零命中旗标
        # 的分野是「通道看过了仍没有」（小库 scan 兜底=真没有）vs「通道没看到」
        # （大库索引落后、本早退=伪零）——本早退先于**一切**通道（包括收原始
        # query 的扩展通道），degraded=False 是假安心：纯 kana/符号查询的零命中
        # 是查询形态的伪零，不是真没有。channels 照实空（一路都没跑）。
        return _finish(meta, [], _report(
            backend(), [], True,
            "no-terms：查询未产出词面（拉丁/汉字以外的字形，如纯 kana/纯符号）"
            "——词面通道与扩展通道都到不了，零命中是查询形态的伪零，不是真没有",
            t0))
    if backend() == "hybrid":
        own = conn is None
        fconn = conn if conn is not None else _probe_conn(items)
        try:
            avail, rows = _fts_channel(fconn, query, max(1, limit, _POOL_MIN), scope)
        finally:
            if own and fconn is not None:
                fconn.close()
        if avail:
            hits, channels, errors = _search_hybrid(items, query, ts, rows,
                                                    limit, scope, hit_stats)
            rep = _report("hybrid", channels, False, "", t0)
            if errors:
                rep["channel_errors"] = errors   # 条件键：失败才出现（缺席不假装）
            # **大库零命中必须出旗**（评审必改，无旗标静默漏检洞）：scan 兜底只在
            # 条目数 ≤ SCAN_JOIN_MAX 时加入融合，大库上索引落后于 detail 事实源
            # （增量填充 M1-G2-5 接线前只靠全量 rebuild）时，未入索引的新条目在本
            # 档查不到——零命中正是这种 recall 悬崖的可观测形态，degraded=False
            # 是假安心。小库零命中（scan 已加入融合、仍无命中）是真没有，不旗。
            # 全量新鲜度披露（count 对账）不在此处做：fts_index.count 50k 实测
            # ~20-33ms/次，付不起在检索热路径上（_fts_channel 注同款理由）。
            if not hits and len(items) > SCAN_JOIN_MAX and "scan" not in channels:
                rep["degraded"] = True
                rep["reason"] = ("混合档零命中且条目数>%d（scan 兜底未加入）："
                                 "未入索引的新条目在本档查不到，索引可能落后于 "
                                 "detail 事实源；先全量 rebuild 再查（M1-G2-5 接线）"
                                 % SCAN_JOIN_MAX)
            return _finish(meta, hits, rep)
        # FTS 通道不可用（表没建/连接打不开）→ 穿透到显式降级档
    hits = _search_scan(items, ts, limit, scope, hit_stats)
    reason = ("显式 scan 档（MEMORY_ECOLOGY_SEARCH_BACKEND=scan）" if backend() == "scan"
              else "FTS 通道不可用（未传 conn 且 items 根上没有可用索引）")
    return _finish(meta, hits, _report("scan", [], True, reason, t0))


# ── 混合检索核（v3.5.0 · M1-G2-2，蓝图 §5 M1 / 上限表 ㉒）──────────────
#
# 检索改写为**三路混合默认路径**：通道排名 → RRF 融合 → 显著性加权 →
# 分层披露。三路 = 词面 FTS5（core 档，fts_index）/ 向量（eco[vec] 档，
# M1-G2-4 以 register_channel 接入）/ 图局部 hop（M2-G1 同上）——通道按
# 能力加入融合，缺席不假装（core 档没有 extra 就不报向量分）。
#
# **Python 线性扫描退役为显式降级档**：只在 FTS 通道不可用或
# MEMORY_ECOLOGY_SEARCH_BACKEND=scan 时运行（消融阶梯的 FTS-off 档同用此旗标），
# 行为与 3.4.x 逐字节一致（回归锚），降级事实经 meta/LAST_SEARCH 出旗——
# 不再允许"扫描在跑但没人知道"。基线（本机实测）：scan@50k p50≈300ms
# （这就是退役的理由——hybrid 预算 30ms 的 10 倍）；持久 bench 口径由
# M1-G4-3 的 read_latency target 落地。

SEARCH_BACKENDS = ("hybrid", "scan")
RRF_K = 60            # RRF 平滑常数（Cormack et al. 2009 标准取值；排名越前贡献越大）
SIG_WEIGHT = 0.10     # 显著性 σ：access 的对数加权系数（access=200 封顶 +0.56）
SCAN_JOIN_MAX = 2000  # 条目数 ≤ 此值时 scan 通道加入融合，兜住未入索引的新条目
                      # （scan@2k 实测 ~11ms，付得起；大库靠 FTS 通道与写入管线的
                      # 增量填充——M1-G2-5——保证索引新鲜度）
_POOL_MIN = 32        # 通道池深下限（与 cmd_search 的 pool 口径一致）

_CHANNELS: dict = {}  # 扩展通道注册表（向量/图由后继项接入；core 档默认为空）
CHANNEL_TIMEOUT_S = 10.0   # 扩展通道单次调用挂起护栏（秒）：超时缺席 + 落
                           # channel_errors，检索照常出结果——挂死通道（M1-G2-4
                           # 真实向量/远程嵌入接线后的现实威胁）不许钉死 worker
                           # （_call_channel 注）
CHANNEL_BREAKER_K = 3      # 逐通道熔断阈值：连续超时 K 次后该通道不再被咨询
                           # （_call_channel 注）——系统性挂死通道+持续请求的
                           # 无界线程增长在 K 个弃置线程处封顶
_CHANNEL_BREAKER: dict = {}  # 通道名 → 连续超时计数（熔断器状态）。模块级可变
                             # 与 LAST_SEARCH 同一诚实口径：GIL 下单键读写近似
                             # 原子、并发丢计最多晚一次熔断（良性漂移），不做锁；
                             # re-register 复位（register_channel），进程重启清零


def register_channel(name: str, fn) -> None:
    """注册扩展检索通道：`fn(items, query, limit, scope) -> list[str]`，
    返回按通道内置信度**降序**的 id 排名。向量（M1-G2-4 sqlite-vec）与图
    （M2-G1 局部 hop）通道从这里接入；同名覆盖（重注册 = 新配方生效）。

    通道契约（护栏钉在 tests/test_core.py 的通道护栏与安全契约用例）：
    - 调用成功**且返回 list/tuple 形的 id 排名**才在 `channels` 披露（零命中
      ≠ 缺席，空列表就是合法零命中）。判形是显式 isinstance（_call_channel
      收口，评审三视角共同命中）：真值判别会把 None/0/"" 这类假值违约当
      「成功零命中」假披露进 channels，与异常/违约两种落账口径三态不可分；
      调用异常、返回形违约或 BaseException 击穿（含通道内 sys.exit 笔误，
      _run 记真异常类名落账）= 本轮缺席（融合少一路，绝不阻塞检索），但缺席
      原因落 `channel_errors`（meta/LAST_SEARCH 双出口可见）——缺席不假装，
      失败也不许装没跑。
    - **挂起护栏**：调用跑在 daemon 线程里、join(CHANNEL_TIMEOUT_S) 收口——
      超时通道本轮缺席并落 `channel_errors`（"timeout: …"），检索照常出结果
      （_call_channel 注；被弃线程残留到进程退出的边界、以及**弃置不撤销
      items 交付**的数据出境窗口都写在那里）。通道作者的正道是通道内部自带
      超时、快进快出，护栏只是检索侧的最后防线。**逐通道熔断**：连续超时
      CHANNEL_BREAKER_K 次后不再被咨询（re-register 复位），系统性挂死通道
      的线程增长有界；**延迟随通道数线性叠加**（串行咨询，单次检索最坏
      N×护栏秒，_search_hybrid 注）——接线真实远程通道前按这个界定预算。
    - **只在混合档被咨询**：显式 scan 降级档（env=scan / FTS 通道不可用穿透，
      search 的降级根）**不咨询扩展通道**——降级档上已注册未跑的通道在
      channels 与 channel_errors 两处皆无，与未注册不可分（账面不假装跑过）。
      向量/图接线后做通道级归因时记住这个盲区。
    - **items 出境面机制化自滤**（M1-G2-4 接线前收口）：通道 fn 收到的 items
      已在调用边界按 scope+global 预滤（_channel_scope_guard，与融合输出侧
      同一谓词；scope=None=全宇宙口径时不过滤，输出侧同）——「必须出进程
      （远程 embedding 等）时先自滤」从文档责任变成机制，遗忘不再构成违约；
      被弃置的超时线程持有的同样是预滤后的列表（出境窗口收窄）。scope=None
      的全宇宙口径下预滤与输出侧同不过滤——远程通道在该口径的出境红线须
      通道自带或调用方显式给 scope（残余窗口如实写明，_call_channel 注）。"""
    _CHANNELS[name] = fn
    _CHANNEL_BREAKER.pop(name, None)   # 同名覆盖 = 新配方生效，熔断计数一并复位
                                       # （挂死通道修好后 re-register 即恢复咨询）


def backend() -> str:
    """检索后端档位。`MEMORY_ECOLOGY_SEARCH_BACKEND` 可覆盖：
    hybrid（默认，三路混合）| scan（**显式降级旗标**——强制线性扫描档）。
    非法值回默认（与 similarity.backend / tokenize.backend 同一约定）。"""
    want = (os.environ.get("MEMORY_ECOLOGY_SEARCH_BACKEND") or "").strip().lower()
    return want if want in SEARCH_BACKENDS else "hybrid"


def rrf_fuse(rankings: list, k: int = RRF_K) -> dict:
    """RRF 融合：score(d) = Σ_c 1/(k + rank_c(d))，rank 从 1 计。

    纯函数、与通道数无关；按 rankings 传入序求和（固定序）→ 逐位确定。
    """
    fused: dict = {}
    for ranking in rankings:
        for pos, ident in enumerate(ranking):
            fused[ident] = fused.get(ident, 0.0) + 1.0 / (k + pos + 1)
    return fused


def significance(access: int) -> float:
    """显著性加权（蓝图 ④ 的 access 因子，对数尺度）：1 + σ·log1p(access)，
    access 封顶 200。access=0 → 1.0（无使用证据不奖不罚）。时间衰减与
    poignancy 因子由 M3-G3-3（decay.py）接管，这里不预支。"""
    return 1.0 + SIG_WEIGHT * math.log1p(min(max(0, int(access)), 200))


# 降级/通道旗标的出口：meta 参数（调用方持有，并发安全）+ 模块级 LAST_SEARCH
# （给还没改传 meta 的调用方**预留**的读口；cmd_search 已直传 meta 并把账透进
# 自己的输出面——LAST_SEARCH 的 clear/update 非原子，别在并发下当真相源读）。
LAST_SEARCH: dict = {}


def _report(name: str, channels: list, degraded: bool, reason: str, t0: float) -> dict:
    return {"backend": name, "channels": list(channels), "degraded": degraded,
            "reason": reason, "ms": round((time.perf_counter() - t0) * 1000, 2)}


def _finish(meta: dict | None, hits: list, report: dict) -> list:
    if meta is not None:
        meta.clear()
        meta.update(report)
    LAST_SEARCH.clear()
    LAST_SEARCH.update(report)
    return hits


def _items_root(items: list[dict]):
    """items → 根路径（load_detail 行自证：path=<root>/memories/detail/<id>.md，
    布局见 root.py 的 memories/detail 属性 → 根=path.parent.parent.parent）。
    非标准行形（内联条目没有 path）→ None——FTS 通道关闭，降级档兜底。
    绝不猜 resolve_root：根猜错=拿别家的索引答本家的题。"""
    if not items:
        return None
    p = items[0].get("path")
    if not p:
        return None
    return Path(p).parent.parent.parent


def _probe_conn(items: list[dict]):
    """默认根只读探测（调用方没传 conn 时）。库不存在/打不开/无表 → None。"""
    root = _items_root(items)
    if root is None:
        return None
    conn = paths.connect_ro(Path(root) / "eco.db")
    return conn


def _fts_channel(conn, query: str, pool: int, scope: str | None) -> tuple:
    """FTS5 通道：→ (通道是否可用, 排名行)。fts_index 惰性 import（启动链
    不背 sqlite3/fts 模块，同 ledger 的先例）；模块缺席/表不存在/任何异常
    → (False, [])——通道关闭是常态路径，不是错误（降级档兜底）。

    可用性探针 = 表存在且非空（rowid LIMIT 1，O(1)）：空索引 ≠ 可用（大库会
    静默漏检未入索引的条目）。不用 fts_index.count——那是 health 口径，
    50k 行实测 ~20-33ms/次，不能按次付在检索热路径上。"""
    if conn is None:
        return False, []
    try:
        from . import attachment, fts_index
        if conn.execute("SELECT rowid FROM %s LIMIT 1" % fts_index.FTS_TABLE
                        ).fetchone() is None:
            return False, []
        # 附件词面行池面排除（评审④，2026-11-23；2026-11-30 二轮评审收窄
        # 为精确形状）：attach-<sha> 行是附件 caption 的直查面（multimodal
        # 口径），id 空间与 detail 不相交——不排除则入池后被 _search_hybrid
        # 的 by_id 宇宙过滤整批丢弃白占池深（>2000 条目库上 scan 通道不入
        # 融合 → 大库检索假零命中）。排除面用 FTS_ROW_GLOB（attach-+64hex
        # 精确形）不用宽前缀——写面 _SAFE_ID 合法的 attach- 短名 detail 条目
        # 不得被池面误伤（大库自面不可检索）；排除在 fts_index.search 的
        # SQL 层做（取池之前才有效）。
        return True, fts_index.search(conn, query, limit=pool, scope=scope,
                                      exclude_glob=attachment.FTS_ROW_GLOB)
    except Exception:  # noqa: BLE001 — 通道缺席/损坏一律降级，绝不阻塞检索
        return False, []


def _channel_scope_guard(fn):
    """出境自滤包装（M1-G2-4 接线前收口，机制层）：items 先按 scope+global
    预滤再交通道 fn——「圈内容不许越过结果级过滤外送」从 register_channel
    契约末条的纯文档责任变成调用边界上的机制（唯一咨询点 _call_channel 强制，
    register_channel 与直接写 _CHANNELS 的调用方——evals/ablation 换场器——
    同受覆盖）。谓词与融合输出侧逐字一致（scope 真值时留 scope+global，scope
    空 = 全宇宙口径时不过滤、输出侧同口径）：通道能投进融合的 id 集合不受
    预滤影响，只少非本圈 wasted slots。"""
    def guarded(items, query, limit, scope):
        if scope:
            items = [it for it in items if it.get("scope") in (scope, "global")]
        return fn(items, query, limit, scope)
    return guarded


def _call_channel(name: str, items: list, query: str, limit: int,
                  scope: str | None) -> tuple:
    """扩展通道的受护栏调用 → (list/tuple 排名 | None, 错误 | None)。
    错误为 None 时排名必是 list/tuple——返回形违约（None/0/""/42 等非
    list/tuple，含假值）在本护栏内判死落账，真值判别的「成功零命中」披露
    只留给合法空列表（评审三视角共同命中的假披露收口）。

    挂起护栏（M1-G3 评审必改，真实通道接线前的硬门槛）：通道契约只兜得住异常
    与返回形违约，兜不住**挂死**——一个挂死通道会把 search 无限阻塞，serve 的
    ThreadingHTTPServer 线程无上界，一个挂死通道钉死一个 worker、请求永不返回
    且无账可查。调用挪进 daemon 线程 + join(CHANNEL_TIMEOUT_S)：超时未返回的
    通道本轮缺席、记 channel_errors（"timeout: …"，与调用异常同出口可归因），
    检索照常出结果。BaseException 击穿（通道内 sys.exit 等笔误）由 _run 记**真
    异常类名**（"SystemExit: 2" 等）转错误形态落账——threading excepthook 的
    回溯只进 stderr（SystemExit 还连 stderr 都静默），真类名只能在这里带出；
    线程死了不等于通道成功零命中，绝不假披露在场。

    逐通道熔断（接线前评审必改）：超时弃置线程无界——系统性挂死通道 + 持续
    请求 = 每轮新增一个弃置线程，线程/内存无界增长（泄漏本体已文档化为接受
    风险，这里止的是「无界」）。连续超时达 CHANNEL_BREAKER_K 次即不再咨询该
    通道（channel_errors 记 "熔断: …"，缺席照旧有账）；任何一次收场（异常/
    违约/成功）都复位计数——熔断只认**连续**超时；不做自动半开探测（每轮
    探一把就把无界线程问题请回来），恢复通道的正道是修好后 re-register。

    边界（如实写明）：被弃线程若真挂死会残留到进程退出（daemon 不拦解释器
    退出，但 serve 常驻下每次超时泄漏一个线程；熔断后增长封顶在 K 个）；
    持有 GIL 不放的 native 挂死连 join 都到不了，那需要进程隔离（subprocess），
    不在本护栏承诺内。**数据出境窗口**：超时弃置不撤销 items 已交付的事实——
    但被弃线程持有的是**调用边界预滤后的列表**（_channel_scope_guard：scope
    真值时只剩 scope+global，与融合输出侧同一谓词），出境面收窄到结果级过滤
    同口径；scope=None（全宇宙口径，CLI 默认）时预滤与输出侧同不过滤——远程
    通道（M1-G2-4 接线）在该口径下的出境红线须由通道自带或调用方显式给
    scope，这是如实写明的残余窗口。护栏保的是「检索与 worker 不被钉死、失败
    有账、线程有界」，不是替通道兜底无限挂起、更不是数据出境的裁断——通道
    作者的正道仍是通道内部自带超时、快进快出。
    """
    # threading 惰性 import（v3.4.2 热点 cli_startup_import_chain 的 ledger/
    # fts_index 先例）：只有注册了扩展通道的检索才走到这里，core 快路径不背。
    import threading
    # 熔断闸门在**线程起跑之前**：已熔断的通道连线程都不起，弃置线程的无界
    # 增长在此封顶（K 次超时 = 至多 K 个残留线程）。
    streak = _CHANNEL_BREAKER.get(name, 0)
    if streak >= CHANNEL_BREAKER_K:
        return None, ("熔断: 连续 %d 次超时，跳过不咨询（恢复 = re-register "
                      "复位或进程重启）" % streak)
    # **起跑前快照 + 出境自滤**（M1-G2-4 接线前收口）：fn 在主线程取定并包上
    # scope+global 预滤（_channel_scope_guard）再进闭包——起跑与执行之间同名
    # re-register（register_channel 契约「同名覆盖=新配方生效」）不得偷换本次
    # 咨询的配方（TOCTOU，修复前 _run 线程内再查 _CHANNELS[name]），出境面也
    # 不再依赖通道代码自律（唯一咨询点强制，直接写 _CHANNELS 的调用方同受覆盖）。
    fn = _channel_scope_guard(_CHANNELS[name])
    out: dict = {}

    def _run() -> None:
        try:
            out["ranking"] = fn(items, query, limit, scope)
        except BaseException as exc:  # noqa: BLE001 — 失败不阻塞检索；BaseException
                                      # （通道内 sys.exit 等击穿）也记**真异常类名**
                                      # 再转错误形态（"SystemExit: 2"）——threading
                                      # excepthook 的回溯只进 stderr（SystemExit 还
                                      # 连 stderr 都静默），真类名只能在这里带出，
                                      # KeyboardInterrupt 与 SystemExit 不许在账里
                                      # 同文不可分
            out["error"] = "%s: %s" % (type(exc).__name__, exc)

    th = threading.Thread(target=_run, name="eco-channel-" + name, daemon=True)
    th.start()
    th.join(CHANNEL_TIMEOUT_S)
    if th.is_alive():
        _CHANNEL_BREAKER[name] = streak + 1   # 连续超时计数 +1（达 K 触发熔断）
        return None, ("timeout: 通道超过 %.1fs 未返回（挂起护栏触发，线程被弃置）"
                      % CHANNEL_TIMEOUT_S)
    _CHANNEL_BREAKER[name] = 0   # 收场即复位：熔断只认**连续**超时——异常/违约
                                 # 也算「线程返回了」，不是挂死形态，不欠计数
    if "error" in out:
        return None, out["error"]
    if not out:   # 收场兜底（_run 已 catch BaseException，理论上到不了；真到 =
                  # 线程在 try 之外被解释器收尾/外部劫走等极端情形）——缺席 +
                  # 落账，绝不落 (None, None) 被上游当「成功零命中」披露
                  # （缺席不假装，失败有账）。
        return None, "BaseException: 通道线程未产出任何账即退出（收场兜底分支）"
    ranking = out["ranking"]
    if not isinstance(ranking, (list, tuple)):
        # 返回形违约判死（评审三视角共同命中）：None/0/"" 这类假值经上游真值
        # 判别会被当「成功零命中」假披露进 channels，与调用异常/违约两种落账
        # 口径三态不可分。isinstance 显式判形后，假值与 42 这类计数同路落
        # channel_errors（"TypeError:" 前缀 = 同一违约类，旧账口径连续可归因；
        # 旧实现里这正是 [str(i) for i in ranking] 真炸出的 TypeError）。
        # 空列表是真零命中（合法形），照常披露——判形不判值。
        return None, ("TypeError: 返回形违约——期望 list/tuple id 排名，得到 %s"
                      % type(ranking).__name__)
    return ranking, None


def _search_scan(items: list[dict], ts: list, limit: int, scope: str | None,
                 hit_stats: dict) -> list[dict]:
    """线性扫描降级档（原 3.4.x search 循环逐字保留 + tier 披露）。

    一字不改是有意为之：这是**语义回归的锚**——混合路径任何排序/打分改动
    出问题时，降级档与历史行为逐位可比。"""
    hit_stats = hit_stats or {}
    out = []
    for it in items:
        if it.get("status") in ("archived",) or it.get("fm", {}).get("fate") == "superseded":
            continue
        if scope and it.get("scope") not in (scope, "global"):
            continue
        s = score(it["body"], ts)
        if s <= 0:
            continue
        boost = 1.0 + 0.04 * min(20, int(hit_stats.get(it["name"], (0, ""))[0]))
        out.append({
            "id": it["fm"].get("id") or it["name"],
            "kind": it.get("type") or "semantic",
            "scope": it.get("scope", "global"),
            "score": round(s * boost, 4),
            "line": paths.norm_text(it["body"])[:CATALOG_LINE_MAX],
            "chars": len(it["body"]),
            "tier": "L2",
        })
    out.sort(key=lambda x: -x["score"])
    return out[:max(1, limit)]


def _search_hybrid(items: list[dict], query: str, ts: list, fts_rows: list,
                   limit: int, scope: str | None, hit_stats: dict) -> tuple:
    """混合融合路径：FTS 排名 +（小库）scan 排名 + 扩展通道 → RRF × 显著性。

    正确性分界：候选的 kind/scope/line/chars 一律从 **items（事实源）**回填，
    不信 FTS 行的同名列（那是索引时刻快照，正文更新后可能陈旧）；archived/
    superseded/圈外条目在构建 id→item 映射时就被筛掉——FTS 行里的陈旧候选
    （已归档/已删除）进不了结果。映射表是本路径唯一的全量代价（纯 dict
    构建，无打分；50k 实测 ~12ms）。

    并列口径：最终按 (-score, id) 排序——id 内嵌时间戳且 detail 文件名序
    （load_detail 的 sorted(glob)）就是时间序，与降级档"并列取先入者"一致。

    延迟界（接线真实远程通道前如实入账）：扩展通道在下方 for 里**逐个串行**
    咨询——N 个注册通道最坏给单次检索叠加 N×CHANNEL_TIMEOUT_S 的串行延迟
    （每通道 10s 护栏），serve worker 占用同比例增长。core 档零注册通道不受
    影响；接线真实远程通道（M1-G2-4）时要么并行化咨询、要么按通道数收紧护栏/
    预算——熔断（CHANNEL_BREAKER_K）只止「挂死通道反复陪跑」，不改线性叠加
    的界本身。
    """
    if not fts_rows and len(items) > SCAN_JOIN_MAX and not _CHANNELS:
        # 大库 + FTS 空命中 + 无扩展通道：没有任何候选来源，不付全量映射的钱
        # （50k 实测映射 ~12ms；空命中查询本来就该是零工作）
        return [], ["fts"], {}
    by_id: dict = {}
    for it in items:
        if it.get("status") in ("archived",) or it.get("fm", {}).get("fate") == "superseded":
            continue
        if scope and it.get("scope") not in (scope, "global"):
            continue
        fm = it.get("fm") or {}
        by_id[fm.get("id") or it.get("name") or ""] = it
    rankings, channels, errors = [], ["fts"], {}
    fts_ids = [r["id"] for r in fts_rows if r.get("id") in by_id]  # 宇宙过滤（错行自净）
    if fts_ids:
        rankings.append(fts_ids)
    if len(items) <= SCAN_JOIN_MAX:
        rankings.append(_scan_ranking(by_id, ts))
        channels.append("scan")
    for name in sorted(_CHANNELS):
        try:
            # 传原始 query（不是 ts）：扩展通道有自己的向量化/扩展口径（vec 嵌入、
            # 术语桥），分词单源只约束 fts/scan 两个内置通道。超时/熔断/返回形
            # 违约的判别全部在 _call_channel 内收口（评审三视角共同命中的接线
            # 前置项）：err 非 None 时该通道本轮缺席——None/0/"" 假值不再经下面
            # 的真值判别被当「成功零命中」假披露进 channels。
            ranking, err = _call_channel(name, items, query,
                                         max(1, limit, _POOL_MIN), scope)
            if err is not None:
                errors[name] = err   # 超时/熔断/返回形违约：缺席 + 落账，检索照常
                continue
            if ranking:   # _call_channel 保证 list/tuple：空列表=真零命中（披露），不进融合
                rankings.append([str(i) for i in ranking])
        except Exception as exc:  # noqa: BLE001 — 扩展通道失败不阻塞检索
            # 失败可见（评审必改，披露口径三分裂的收口）：调用异常不进 channels
            # （缺席），只落 channel_errors——「没注册」「跑了零命中（在 channels
            # 里）」「注册了但失败（只在这里）」三态可分，M1-G2-4 向量通道接线后
            # 归因不再把零命中错记成缺席。返回形违约已在 _call_channel 判死，
            # 这条兜的是判形收口之外的意外（纵深防御，不再背「42 炸穿 search」
            # 的主责）。
            errors[name] = "%s: %s" % (type(exc).__name__, exc)
            continue
        channels.append(name)   # 成功且返回形合法才披露（与 fts/scan 同口径：零命中 ≠ 缺席）
    fused = rrf_fuse(rankings)
    hit_stats = hit_stats or {}
    out = []
    for ident, f in fused.items():
        it = by_id.get(ident)
        if it is None:            # 扩展通道报了宇宙外的 id：丢弃
            continue
        sig = significance(int(hit_stats.get(ident, (0, ""))[0]))
        out.append({
            "id": ident,
            "kind": it.get("type") or "semantic",
            "scope": it.get("scope", "global"),
            "score": round(f * sig, 4),
            "line": paths.norm_text(it["body"])[:CATALOG_LINE_MAX],
            "chars": len(it["body"]),
            "tier": "L2",
        })
    out.sort(key=lambda x: (-x["score"], x["id"]))
    return out[:max(1, limit)], channels, errors


def _scan_ranking(by_id: dict, ts: list) -> list[str]:
    """scan 通道排名（仅小库加入融合，兜未入索引的新条目）：词面分降序，
    并列按映射构建序（= items 序 = id 时间序）。只排名不计 boost——access
    加权在融合后由 significance 统一做，不两处重复计。"""
    ranked = []
    for ident, it in by_id.items():
        s = score(it["body"], ts)
        if s > 0:
            ranked.append((ident, s))
    ranked.sort(key=lambda x: -x[1])
    return [ident for ident, _ in ranked]


def hit_stats(conn) -> dict:
    """id → (命中次数, 最近命中时间)。目录排序与淘汰判据的原料。

    v3.4.2（热点 hit_stats_groupby_growth）：改读触发器维护的汇总表 `hit_agg`
    （建表/回填在 ledger._ensure_hit_agg）——hit 无界增长时旧的全表 GROUP BY
    随行数爬升（20 万行实测 585ms/次），汇总表只有"条目数"行（几百，<1ms）。
    表还没建（老库没走过任何写路径）或读不了 → 退回全表聚合，口径一字不差，
    只是慢。
    """
    if conn is None:
        return {}
    import sqlite3
    try:
        return {r[0]: (int(r[1]), r[2] or "")
                for r in conn.execute("SELECT id, hits, max_ts FROM hit_agg")}
    except sqlite3.Error:
        pass
    try:
        return {r[0]: (int(r[1]), r[2] or "")
                for r in conn.execute("SELECT id, count(*), max(ts) FROM hit GROUP BY id")}
    except sqlite3.Error:
        return {}


# ── L1 常驻段（第三轮审查：L1 写入了但 catalog/search 全都不读它）──────
#
# L1（memories/MEMORY.md / USER.md）是门② promote 的落点。修复前它是
# "单向漏斗"：写进去之后 catalog 只吃 detail、search 只扫 detail、插件只
# 注入物化目录——L1 写了等于没写，门② 三重空转。本节把 L1 变成
# **可读的一等公民**。
#
# 圈（scope）语义：L1 属于 **global 圈**（MEMORY.md 在根 memories/ 下，不在
# 圈子目录）。与 global 条目同口径——global 条目在任何圈的目录里都可见，
# L1 常驻段同理出现在每个圈的 catalog 载荷里。

def _l1_section_payload(sections: list[str]) -> list[dict]:
    """§ 分段 → [{text, hash}]。hash 供插件做"变更才注入"的增量判断。"""
    return [{"text": s, "hash": paths.fingerprint("l1sec", paths.norm_key(s))[:16]}
            for s in sections]


def l1_resident(root, mask: bool = True) -> dict:
    """读 L1（MEMORY.md / USER.md）→ 常驻段载荷。

    全仓唯一 L1 入口是 `root.memory_md` / `root.user_md`（root.py），
    解析口径唯一来自 `store.parse_l1`。**只读**，文件缺失按空处理（L1 尚未
    建立是常态，不是错误）。

    `mask`（注入面掩码网关，2026-11-18 二轮评审裁决：L1 并入掩码面）：L1 是
    常驻注入层（catalog l1 段 + `eco l1` inject_text 两面），风险权重高于普通
    wire 面——蓝图 ⑯「注入面=掩码默认开」的"注入面"按输出面语义取，不排除
    常驻段。掩码在**段切分后、hash 之前**做：`sections[].hash` 与插件
    `{file}:{hash}` 增量指纹账（plugin/index.js:722-830）随掩码正文一起变
    （掩码确定性纯函数——同一段掩码后 hash 恒定，幂等）；MEMORY.md 内容再变
    （含 PII 改写）时 l1FileHash 照旧触发重取，增量语义不破。`lines`/`summary`
    与 sections 同源同掩，不出现"段掩了、摘要行没掩"的双源。FS 真相源
    （MEMORY.md/USER.md）逐字节不动。有 root 的接线面传
    `pii.inject_mask_enabled(root)` 让 eco.toml 显式关闭同旗标生效。
    """
    mem_raw = paths.read_text(root.memory_md)
    mem_sections, _ = store.parse_l1(mem_raw)
    user_raw = paths.read_text(root.user_md)
    user_sections, _ = store.parse_l1(user_raw)
    if mask:
        mem_sections = [pii.mask(s)[0] for s in mem_sections]
        user_sections = [pii.mask(s)[0] for s in user_sections]
    mem_chars = store.chars_of(mem_sections)
    user_chars = store.chars_of(user_sections)
    return {
        "source": "L1",
        "scope": "global",
        "memory": {
            "exists": bool(mem_raw.strip()),
            "file": str(root.memory_md),
            "entries": len(mem_sections),
            "chars": mem_chars,
            "lines": [paths.norm_text(s)[:CATALOG_LINE_MAX] for s in mem_sections],
            "sections": _l1_section_payload(mem_sections),
        },
        "user": {
            "exists": bool(user_raw.strip()),
            "file": str(root.user_md),
            "entries": len(user_sections),
            "chars": user_chars,
            # 一行摘要：USER.md 是画像，逐条太长；拼前 3 条各 40 字符
            "summary": "；".join(paths.norm_text(s)[:40] for s in user_sections[:3]),
            "sections": _l1_section_payload(user_sections),
        },
        "total_chars": mem_chars + user_chars,
    }


def l1_search_hits(l1: dict, query: str) -> list[dict]:
    """L1 段的词面命中（来源=L1）。

    L1 是常驻层：命中**不参与 hit 记账**（没有可 load 的 id，也不该影响
    门② 的"使用证据"统计——它已经在每轮上下文里了，命中与否不产生新信息）。
    """
    ts = terms(query)
    if not ts:
        return []
    out = []
    for part, kind in (("memory", "resident"), ("user", "profile")):
        for sec in (l1.get(part, {}) or {}).get("sections", []):
            s = score(sec["text"], ts)
            if s <= 0:
                continue
            out.append({
                "id": "L1", "kind": kind, "source": "L1",
                "scope": "global", "score": round(s, 4),
                "line": paths.norm_text(sec["text"])[:CATALOG_LINE_MAX],
                "chars": len(sec["text"]),
                "tier": "L1",
            })
    out.sort(key=lambda x: -x["score"])
    return out


def render_l1_injection(l1: dict, budget: int,
                        role: str | None = None) -> tuple[str, bool, int]:
    """L1 载荷 → 插件首轮注入文本（MEMORY.md 全文 + USER.md 摘要）。

    `role`（sa 兼容 P1 分野）：Router（编排者）用户气候段先进前缀，
    Worker 维持基础段在前的现序。只动 inject_text 的**拼装次序**——
    memory/user 两键归属语义与 sections[] 的 text/hash 载体不动
    （插件 `{file}:{hash}` 增量指纹账靠它们，plugin/index.js:722-830）。
    role=None（不带 --role）次序与 3.4.x 逐字节一致。

    预算按字符（与目录段 600 字符同一哲学）；超限**按 § 段从最旧端丢弃**
    并显式标注（L1 是 append-only，尾部是最新条目，保新弃旧）。
    → (文本, 是否截断, 丢弃段数)。空 L1 → ("", False, 0)。
    """
    mem_secs = [s["text"] for s in (l1.get("memory", {}) or {}).get("sections", [])]
    user_secs = [s["text"] for s in (l1.get("user", {}) or {}).get("sections", [])]
    if not mem_secs and not user_secs:
        return "", False, 0

    def build(kept: list[str]) -> str:
        mem_part = []
        if kept:
            mem_part.append("L1 常驻记忆（memories/MEMORY.md，%d/%d 段）："
                            % (len(kept), len(mem_secs)))
            mem_part.append("\n§\n".join(kept))
        user_part = []
        if user_secs:
            user_part.append("用户画像（memories/USER.md 摘要，%d 条）：" % len(user_secs))
            user_part.append("；".join(paths.norm_text(s)[:40] for s in user_secs))
        parts = user_part + mem_part if role == "Router" else mem_part + user_part
        return "\n".join(parts)

    text = build(mem_secs)
    if len(text) <= budget:
        return text, False, 0
    kept = list(mem_secs)
    omitted = 0
    # **截断标注行本身也要算进预算**（质量门①审查 P2）：旧写法先按 budget
    # 收缩、再追加标注行——最终文本系统性超出预算几十字符。
    note = "\n（超预算截断：省略最早 %d 段，全文在 memories/MEMORY.md）"
    note_budget = max(60, budget - (len(note % 0) + 8))
    while kept and len(build(kept)) > note_budget:
        kept.pop(0)   # 丢最旧（L1 尾部是最新）
        omitted += 1
    text = build(kept)
    if len(text) > note_budget:   # 极端：光 USER 摘要也超 → 硬截断兜底
        text = text[:note_budget] + "…"
    if omitted:
        text += note % omitted
    if len(text) > budget:   # 最终保险丝：无论如何不超预算
        text = text[:budget]
    return text, True, omitted


# ── 目录载荷 ─────────────────────────────────────────────────────────

def _catalog_rows(items: list[dict], scope: str | None,
                  stats: dict) -> list[dict]:
    """目录过滤+排序单源（catalog_payload 与 catalog_rank 共用，杜绝两处拼装
    漂移）：active ∧ fate 未被取代/归档 ∧ 圈过滤 → 复合键排序。

    行**不含 line**：排序键（hits/时间）与预算截断都不依赖 line，line 的
    掩码+norm_text+截断成本只该付给真正出 wire 的行（2026-11-19 评审必改：
    catalog_payload 原来对全部过滤行先掩后截，cmd_circles 逐圈 × 全条目全量
    掩 = 实测 4.1× 破线的主项——未出 wire 行的掩码结果是纯浪费）。
    """
    rows = []
    for it in items:
        if it.get("status") != "active":
            continue
        if it.get("fm", {}).get("fate") in ("superseded", "archived"):
            continue
        if scope and it.get("scope") not in (scope, "global", ""):
            continue
        mid = it["fm"].get("id") or it["name"]
        rows.append({
            "id": mid,
            "kind": it.get("type") or "semantic",
            "scope": it.get("scope", "global"),
            "body": it["body"],
            "chars": len(it["body"]),
            "updated": it["fm"].get("created") or it["fm"].get("first_seen") or "",
            "hits": int(stats.get(mid, (0, ""))[0]),
            # 排序键：负 hits + 时间正序（旧的在前）会被 `-x["hits"]` 抵消，
            # 所以这里直接给出复合键，避免下游各自拼排序
            "_sort": (-int(stats.get(mid, (0, ""))[0]),
                      _neg_time(it["fm"].get("created") or it["fm"].get("first_seen") or "")),
        })
    rows.sort(key=lambda x: x["_sort"])
    return rows


def catalog_rank(items: list[dict], scope: str | None = None,
                 stats: dict | None = None, limit: int = 0) -> list[str]:
    """目录排序面的 id 序（inject._universe 排序面的取数原语）：与
    catalog_payload 同一条 `_catalog_rows`（排序口径一字不差，杜绝双源），
    返回排好序的 id 列表，`limit > 0` 截到 limit。

    **不掩码不动正文**：排序键是 hits/时间，掩码只改 line 不改序——
    _universe 只要序，行文随后在披露段统一掩码（inject.assemble 同款）；
    此前借 catalog_payload 取序把全量掩码成本白付了一遍（同上评审必改）。
    """
    rows = _catalog_rows(items, scope, stats or {})
    if limit and limit > 0:
        rows = rows[:limit]
    return [r["id"] for r in rows]


def catalog_payload(items: list[dict], limit: int = CATALOG_DEFAULT,
                    scope: str | None = None, budget_chars: int = 0,
                    stats: dict | None = None, l1: dict | None = None,
                    mask: bool = True) -> dict:
    """→ {count, total, used_chars, items[], l1?}。

    排序：**命中次数降序 → 更新时间降序**（单源 `_catalog_rows`，与
    catalog_rank 一字不差）。刻意不按类型分组：旧条目不该因为类型被挤掉。
    `status != active` 的条目不进目录（降级/归档的条目只能靠 search 取回）。

    `mask`（注入面掩码网关，V7/⑯，2026-11-18 评审必改补挂）：目录行与 inject
    载荷同是注入 wire 面——同条目 inject 掩码而 catalog 出明文就是旁路。缺省
    True（蓝图 V7「安全默认开」）；有 root 的接线面（cmd_catalog/materialize/
    cmd_circles）传 `pii.inject_mask_enabled(root)` 让 eco.toml 显式关闭照常
    生效。掩码**只对出 wire 的行**（rows[:limit] 内、预算截断通过前）做，
    行内仍**先掩后截**（与 inject.assemble 先掩后分档同一把尺，不出现"目录行
    掩了、正文没掩"的边界双源；先截后掩会把跨切点的凭据漏出半截，不取）；
    `[pii:*]` 占位符过 norm_text 与 CATALOG_LINE_MAX 截断不受损。FS 真相源
    （items 里的 body）逐字节不动。未出 wire 的行不掩——排序与预算截断都不
    依赖 line（2026-11-19 评审必改：全量先掩再排序的纯浪费即破线主项）。

    `l1`（`l1_resident()` 的输出）作为**L1 常驻段**附加在载荷上：它有自己的
    配额（门② 管），**不占目录的字符预算、不进 items 排序**——L1 是常驻层，
    目录是按预算截断的滚动层，两者不是一个池子。
    """
    stats = stats or {}
    rows = _catalog_rows(items, scope, stats)
    total = len(rows)
    shown, used = [], 0
    for it in rows[:max(1, limit)]:
        # 只对出 wire 的行掩+截（掩在截前，见 docstring）；成本对账：
        # cmd_circles/materialize 逐圈调用 × 全条目全量掩 → 逐圈 × 出 wire 行
        one = paths.norm_text(pii.mask(it["body"])[0] if mask else it["body"])
        if len(one) > CATALOG_LINE_MAX:
            one = one[:CATALOG_LINE_MAX - 1] + "…"
        # 行成本 = id + kind + 摘要 + 三段分隔（二轮审查 P2：原来的 if/else
        # 两分支逐字符相同，是死代码）
        cost = len(it["id"]) + 3 + len(it["kind"]) + 3 + len(one) + 3
        if budget_chars > 0 and shown and used + cost > budget_chars:
            break
        shown.append({
            "id": it["id"], "kind": it["kind"], "scope": it["scope"],
            "line": one, "chars": it["chars"], "updated": it["updated"],
            "hits": it["hits"],
        })
        used += cost
    return {"ok": True, "count": len(shown), "total": total,
            "used_chars": used, "budget_chars": budget_chars, "items": shown,
            # **L1 常驻段**（修复"L1 无人读"）：有内容才附，空根不带噪音。
            # 空段也要能区分"没传 l1"与"传了但为空"——用 exists 字段表达。
            **({"l1": l1} if l1 is not None and
               (l1.get("memory", {}).get("exists") or l1.get("user", {}).get("exists"))
               else {})}


def _neg_time(value: str) -> float:
    """把时间串转成"越新越靠前"的排序键（旧值取负）。解析失败当作最旧。"""
    dt = paths.parse_ts(value)
    if dt is None:
        return 0.0
    return -dt.timestamp()


# ── 物化视图 ─────────────────────────────────────────────────────────

CATALOG_SCHEMA = 2   # v3.2.0：载荷加了 budget_chars / schema；旧文件按 schema 判过期


def materialize(root, limit: int = CATALOG_DEFAULT, budget_chars: int = 0,
                scopes: list[str] | None = None) -> dict:
    """把每个圈的目录写成 `.eco/catalog/<scope>.json` + `index.json`。

    每个圈用自己的预算（`circles.json` 的 budget_chars / catalog_limit）。
    `scopes=None` → 全部 detail 里出现过的圈 + global + 配置里声明的圈（哪怕
    暂时没有条目——GUI 要显示"空圈"而不是"圈不存在"）；显式传 `scopes` 是
    调用方的精确请求（impact.rematerialize 只重物化受影响视图），**不**被
    声明圈放大（2026-11-16 评审：无条件追加会把未受影响的声明圈一并重写，
    报告"已重物化视图"虚增）。
    """
    items = root.items()
    conn = root.connect_ro()
    stats = hit_stats(conn) if conn is not None else {}
    if conn is not None:
        conn.close()
    # L1 常驻段：每个圈的物化载荷都带上（global 圈语义——global 条目在哪个
    # 圈都可见，L1 同理）。读一次，逐圈复用同一份（注入面掩码同款旗标）。
    l1 = l1_resident(root, mask=pii.inject_mask_enabled(root))

    if scopes is None:
        scopes = ["global"]
        for it in items:
            sc = it.get("scope") or "global"
            if sc != "global" and sc not in scopes:
                scopes.append(sc)
        # 配置里声明的圈也要物化（同 docstring：只属于默认全量物化语义）
        for c in store.load_circles(root.path).get("circles", []):
            cid = store.norm_scope(c.get("id"))
            if cid not in scopes:
                scopes.append(cid)

    out_dir = root.catalog_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for sc in scopes:
        c_budget, c_limit = store.circle_budget(root.path, sc)
        # 显式传入的预算优先（调用方/测试），否则用圈自己的预算
        payload = catalog_payload(
            items, limit=limit or c_limit, scope=sc,
            budget_chars=budget_chars or c_budget, stats=stats, l1=l1,
            mask=pii.inject_mask_enabled(root))
        payload["schema"] = CATALOG_SCHEMA
        payload["scope"] = sc
        payload["generated_at"] = paths.now()
        paths.write_atomic(out_dir / (sc + ".json"),
                           json.dumps(payload, ensure_ascii=False))
        written.append(sc)
    paths.write_atomic(out_dir / "index.json", json.dumps(
        {"schema": CATALOG_SCHEMA, "scopes": written, "generated_at": paths.now()},
        ensure_ascii=False))
    return {"ok": True, "scopes": written, "dir": str(out_dir),
            "detail_total": len(items)}


def read_materialized(root, scope: str) -> dict | None:
    """同步读一份物化目录。**损坏/过期一律返回 None**（fail-open：宁可少注入一段，
    也不能把半截 JSON 塞进系统提示词）。"""
    p = root.catalog_dir / (scope + ".json")
    if not p.is_file():
        return None
    try:
        data = json.loads(paths.read_text(p) or "{}")
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not data.get("ok"):
        return None
    if data.get("schema") != CATALOG_SCHEMA:
        return None
    return data


def render_catalog_text(payload: dict | None, limit: int = CATALOG_DEFAULT) -> str:
    """目录载荷 → 注入文本（插件与 GUI 共用同一渲染口径，杜绝漂移）。

    格式刻意保持稳定：`- <id> │ <kind> │ <摘要>`。任何格式改动都会让前缀缓存失效。
    """
    if not payload:
        return ""
    items = payload.get("items") or []
    if not items:
        return ""
    shown = items[:limit]
    lines = []
    for it in shown:
        kind = str(it.get("kind") or "semantic")[:8].ljust(8, " ")
        lines.append("- %s │ %s │ %s" % (it.get("id") or "", kind,
                                         paths.norm_text(it.get("line") or "")))
    total = int(payload.get("total") or len(items))
    if total > len(shown):
        head = "记忆目录（共 %d 条，显示最近 %d 条；正文用 memory_load(id) 取）" % (
            total, len(shown))
    else:
        head = "记忆目录（共 %d 条；正文用 memory_load(id) 取）" % total
    return "\n".join([head] + lines)
