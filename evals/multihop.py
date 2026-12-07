#!/usr/bin/env python3
"""evals.multihop —— ③ 双对照 eval（graph-deep vs dense vs BM25-only）+
memory_trace e2e + invalid_at 时点断言（蓝图 §4③ / registry ③ B 级判据）。

判据（registry ③ 原文，r3 修订）：**graph-deep vs dense ≥+7pp ∧ vs BM25-only
≥+10pp——两对照同时成立**；外加 时点断言 与 默认模式延迟不破。registry 未钉
判据指标，本模块显式钉 **hit@1**（最强轴；hit@3 随回执作补充轴）。

语料（multihop-synth/2，字面量冻结在本文件，sha256 入回执对账；/2 = 2026-11-16
  评审后 Q1 深链查询改「第二版决议」——金标措辞按链深拆，见 TASKS 注）：
  决议演化链 ×12——每链 d1（v1 决议：端口 + 责任人审批）→ d2（v2：端口变更，
  derived_from d1），其中 4 条链再演化出 d3（derived_from d2）。问题分两跳：
  Q1（1 跳，expect=d2）与 Q2（2 跳，expect=d3）。
  **构造成分如实声明**：期望条目与查询的词面重叠弱于链内前驱（d1 带 owner/
  审批词，expect 不带）——多跳机制的本体考验就是「答案不在词面可见面、只能
  经 rel 边到达」；这不是上限超越宣称（等级 B＝机制增量证明，蓝图 §4③ r3
  降档声明原文），接真语料后升级路径按 registry ③ 走。

三条流（recipe 全部公开冻结在本文件，改动必 bump CRITERIA_VERSION）：
  bm25-only   纯 FTS5 bm25() 词面排名（配方与消融阶梯 fts 档同款：scan 兜底
              退出融合）——**强参照**取真 BM25（FTS5 内建 bm25 排序），不拿
              自家 scan 打分器冒充；
  dense       BM25 + 向量通道 RRF 融合（与消融阶梯 +vec 档同款）；嵌入锚点
              单源复用 evals.ablation.hash_embed（占位 md5 桶位 TF——无语义
              泛化，dense 流的增量来自双词面通道 RRF 的排序效应而非语义泛化；
              实测 dense hit@1 高于 bm25-only，强参照的成立性随实测入回执，
              真嵌入接入后数字随锚点换血）；
  graph-deep  opt-in 深检索配方：词面分数做种子权重 → rel 图上 2 步阻尼传播
              （PPR 的确定性幂迭代，出度归一）+ 词面并重 δ。**配方参数不是
              recipe/1 旋钮面**（引擎 hybrid 档的图通道接线属后继批次，本套
              件自管评分面）——参数常量公开在下，回执随带。
              **与引擎侧两级图检索的关系（如实登记）**：graphsearch（M2-G2-1，
              与本套件并行落地）提供引擎形态的 hop/deep——其 deep 是均匀
              teleport 的标准 PPR 且种子保位进排名，多链同模板语料上种子并
              列、锚定链不可分辨；本套件的图分式（种子权重=词面分、排名只计
              传播获得的质量）是判据可归因的最低机器。两套口径的差异随本注
              登记不掩盖；引擎接线收口批次应二选一收拢（本套件换血或引擎
              teleport 换词面加权），不让双实现长期并存。失效边不走
              （invalid_at 非空跳过）两侧同口径——2026-11-16 评审：本套件
              _adjacency 曾漏过滤、与 graphsearch._build_adj 相矛盾，已对齐。
  三流判分同窗口（hit@1/hit@3）、同任务表、同一冻结沙盒；bm25-only 与 dense
  经 recipe.applied 跑引擎真路径，graph-deep 只读 rel 表自评。

trace e2e（蓝图 ③「memory_trace e2e」）：语料另含一条 SUPERSEDE→RESTORE 全程
链，进程内调 ``eco memory-trace <id>``（R9 §3.2 的 CLI 子命令）两相位探测：
取代中（down 边 superseded_by、valid_at=invalid_from、invalid_at 空、
valid_now=False）与回滚后（invalid_at 落回滚日、valid_now 恢复 True）。

红线（同 tools/eval.py / evals/ablation.py）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、正常退出与 atexit 双保险清理；
receipts 字段契约单源 evals/schema.json，不过契约的回执不落地。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import io
import json
import os
import platform
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import evals  # noqa: E402
from evals import harness_judge  # noqa: E402
from evals.ablation import _tier_channels, _vec_channel, hash_embed  # noqa: E402
    # 同包单源复用（消融阶梯的换场器/向量通道工厂/占位嵌入器——不抄第二份，
    # 抄了必然漂移；三者的契约与边界登记在 evals/ablation.py 各自注里）
from memory_ecology import (  # noqa: E402
    cli, fts_index, gates, ledger, paths, recipe, rel, retrieve, similarity,
    store)
from memory_ecology import root as rootmod  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/ablation：宿主
                                                     # 旗标会把 bm25-only 流拖进
                                                     # scan 档、graph-deep 种子面
                                                     # 跟着变——启动即摘
RUN_BASE: Path | None = None

# ── 判据常数（registry ③ / 蓝图 §4③；改判据 = 改 registry + bump 版本）──

CRITERIA_VERSION = "multihop-dual-control/3"
# /3：restored 相位时点改从边自身 invalid_at 取（硬编码日历日 "2026-12-01" 在
# 回滚日跨天后落回被取代窗判假——2026-12-02 组闸门 eval-multihop 红实证的
# 日界脆弱形收口）+invalid_at_is_restore_day 钉（「回滚日=记账当天」自身入判）。
# /2：+manual_edges_pass（fail-closed）。
CRITERIA_METRIC = "hit@1"                 # registry ③ 未钉指标，本模块显式钉
TH_VS_DENSE_PP = 7.0                      # vs 自家 dense 流 ≥+7pp
TH_VS_BM25_PP = 10.0                      # vs BM25-only 强参照 ≥+10pp
DEFAULT_LATENCY_BUDGET_MS = 30.0          # 蓝图 ③「默认模式延迟不破」：hybrid p50 <30ms
GRAPH_DEEP_LATENCY_BUDGET_MS = 300.0      # 蓝图 ③：graph-deep（PPR）<300ms
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# graph-deep 配方（opt-in 深检索；公开冻结——改任一参数都是换配方，回执随带）。
# damping/hops/出度归一 = 标准 personalized PageRank 幂迭代；词面并重 δ 把种子
# 自身的词面可见性并回排名（防纯图分把直连题的答案压到种子之下，兼确定性并列
# 破缺）。种子 = 查询词面分 >0 的条目（词面分单源 retrieve.score）。
GRAPH_DEEP_RECIPE = {"damping": 0.85, "hops": 2, "lexical_mix": 0.1}

# ── 冻结语料（字面量；不随机生成——dataset sha256 跨机器逐字节稳定）──────

DATASET = "multihop-synth"
DATASET_VERSION = "multihop-synth/2"

# 决议演化链：svc 用连字符拉丁名（retrieve.terms 整词一记）、owner 用二字汉名
# （只出现在 d1——查询经 owner 锚定链，答案条目不含 owner）。
_CHAINS = (
    ("auth-core", "陈重", (5401, 6401, 7401)),
    ("billing-api", "林晚", (5402, 6402, None)),
    ("search-index", "赵砚", (5403, 6403, 7403)),
    ("web-gateway", "苏航", (5404, 6404, None)),
    ("notify-hub", "周衡", (5405, 6405, None)),
    ("media-store", "韩雪", (5406, 6406, 7406)),
    ("geo-lookup", "郑楠", (5407, 6407, None)),
    ("log-sink", "何朗", (5408, 6408, None)),
    ("queue-bus", "沈墨", (5409, 6409, None)),
    ("doc-parser", "顾芸", (5410, 6410, 7410)),
    ("sched-cron", "白澈", (5411, 6411, None)),
    ("cache-mesh", "姜遥", (5412, 6412, None)),
)

ENTRIES: list[dict] = []
EDGES: list[dict] = []
for _svc, _owner, (_p1, _p2, _p3) in _CHAINS:
    ENTRIES.append({"id": "mh-%s-d1" % _svc, "type": "semantic",
                    "body": "架构决议 v1：%s 数据库端口定为 %d，变更由 %s 审批。"
                            % (_svc, _p1, _owner)})
    ENTRIES.append({"id": "mh-%s-d2" % _svc, "type": "semantic",
                    "body": "架构决议 v2：%s 数据库端口 %d。" % (_svc, _p2)})
    EDGES.append({"kind": "derived_from", "src": "mh-%s-d2" % _svc,
                  "dst": "mh-%s-d1" % _svc, "via": "rel.record"})
    if _p3 is not None:                      # 深链：再演化一版（2 跳任务的 expect）
        ENTRIES.append({"id": "mh-%s-d3" % _svc, "type": "semantic",
                        "body": "架构决议 v3：%s 数据库端口 %d。" % (_svc, _p3)})
        EDGES.append({"kind": "derived_from", "src": "mh-%s-d3" % _svc,
                      "dst": "mh-%s-d2" % _svc, "via": "rel.record"})

# 干扰与 trace 素材：变更流程说明（含审批/端口词的词面强干扰项，无边）、
# contradicts 双向对、merged_into 对、SUPERSEDE→RESTORE 时点链（经真动作落账
# 产边——superseded_by 有账行，rel.record 拒收，见 rel.LEDGER_BACKED_KINDS）。
ENTRIES += [
    {"id": "mh-flow-note", "type": "semantic",
     "body": "变更审批流程：所有端口类变更需双人复核，审批记录回写变更台账。"},
    {"id": "mh-contra-1", "type": "semantic",
     "body": "部署区 A 的数据库副本采用同步复制，主库落盘后才算提交。"},
    {"id": "mh-contra-2", "type": "semantic",
     "body": "部署区 A 的数据库副本采用异步复制，提交不等副本确认。"},
    {"id": "mh-merge-old", "type": "semantic",
     "body": "告警去重策略：同一告警 5 分钟内只报一次。"},
    {"id": "mh-merge-new", "type": "semantic",
     "body": "告警去重策略汇总：同一告警 5 分钟内只报一次，窗口内合并计数。"},
    {"id": "mh-sup-1", "type": "semantic",
     "body": "备份保留窗口是 30 天，过期账本不自动清理。"},
    {"id": "mh-sup-2", "type": "semantic",
     "body": "备份保留窗口是 14 天，过期账本不自动清理。"},
]
EDGES += [
    {"kind": "contradicts", "src": "mh-contra-1", "dst": "mh-contra-2", "via": "rel.record"},
    {"kind": "contradicts", "src": "mh-contra-2", "dst": "mh-contra-1", "via": "rel.record"},
    {"kind": "merged_into", "src": "mh-merge-old", "dst": "mh-merge-new", "via": "rel.record"},
]

# 时点链的产边动作（SUPERSEDE 经 gates 真动作落账 → 触发器产 superseded_by 边；
# valid_at=invalid_from，RESTORE 后 invalid_at=回滚日）。
SUPERSEDE_PLAN = [{"old": "mh-sup-1", "new": "mh-sup-2",
                   "reason": "保留窗口缩容", "invalid_from": "2026-03-01"}]

# 双跳任务表：Q1=1 跳（expect=d2，全 12 链）；Q2=2 跳（expect=d3，仅深链）。
# 查询经 owner 锚定链、不含 expect 独有的词——expect 只能经 rel 边到达。
# 金标措辞按链深拆（2026-11-16 评审：深链上「最新决议」= d3，Q1 的 expect=d2
# 在 4 条深链上语义反例——hit@1 把错答案判金）：深链改问「第二版决议」（expect
# =d2 语义成立）；「第二版」与 d2 正文里的「v2」不同词面，expect 只能经 rel
# 边到达的构造成分不变。语料版本随此 bump 到 multihop-synth/2（sha 对账）。
TASKS: list[dict] = []
for _svc, _owner, (_p1, _p2, _p3) in _CHAINS:
    _q1 = "第二版" if _p3 is not None else "最新"
    TASKS.append({"id": "q1-%s" % _svc, "hops": 1, "expect": "mh-%s-d2" % _svc,
                  "query": "%s 审批的%s决议把 %s 的数据库端口改成了多少？"
                           % (_owner, _q1, _svc)})
for _svc, _owner, (_p1, _p2, _p3) in _CHAINS:
    if _p3 is None:
        continue
    TASKS.append({"id": "q2-%s" % _svc, "hops": 2, "expect": "mh-%s-d3" % _svc,
                  "query": "%s 审批的 %s 决议系列最后演化到哪个端口？"
                           % (_owner, _svc)})

# ── 两条融合流的配方（recipe/1 文本公开冻结；与消融阶梯同款纪律）─────────

_RECIPE_BM25 = """
name: multihop-bm25-only
fusion: {scan_join_max: 0}
notes: BM25-only 强参照——纯 FTS5 bm25() 排名（scan 兜底退出融合；消融阶梯 fts 档同配方）
"""
_RECIPE_DENSE = """
name: multihop-dense
fusion: {scan_join_max: 0}
notes: 自家 dense 流——BM25 + 向量通道 RRF（占位嵌入锚点 hash_embed；消融阶梯 +vec 档同配方）
"""


def corpus_sha256() -> str:
    """冻结语料的规范序列化 sha256（evals.dataset_sha256 同款口径，语料含
    条目/任务/边/产边动作计划——graph 配方参数不入语料 sha，随回执单独携带）。"""
    import hashlib
    payload = {"version": DATASET_VERSION, "entries": ENTRIES, "tasks": TASKS,
               "edges": EDGES, "supersede_plan": SUPERSEDE_PLAN}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── graph-deep 评分面（opt-in 深检索配方；只读 rel，不改引擎）────────────

def _adjacency(conn) -> dict[str, list[str]]:
    """rel 全表 → 无向邻接表（谱系导航双向语义，同 rel.trace 的 up/down）。
    invalid_at 非空的边不走——RESTORE 回滚后的 superseded_by 已失效，与引擎侧
    graphsearch._build_adj（graphsearch.py「失效边跳过」）同一筛选；2026-11-16
    评审：本函数此前缺这条过滤（SELECT 只看 dst<>''），与引擎侧相矛盾，已对齐。
    边端点含账行侧身份（文件名/会话 id）——不在候选宇宙的节点照常作导体。"""
    adj: dict[str, list[str]] = {}
    rows = conn.execute(
        "SELECT src, dst FROM rel WHERE dst<>'' AND invalid_at=''").fetchall()
    for src, dst in rows:
        src, dst = str(src), str(dst)
        if src == dst:
            continue
        adj.setdefault(src, []).append(dst)
        adj.setdefault(dst, []).append(src)
    return adj


def _universe(items: list[dict]) -> dict[str, dict]:
    """候选宇宙：archived/superseded 不进排名面（与 retrieve 混合路径同一谓词）。"""
    out = {}
    for it in items:
        if it.get("status") in ("archived",) or it.get("fm", {}).get("fate") == "superseded":
            continue
        ident = it.get("id") or (it.get("fm") or {}).get("id") or it.get("name") or ""
        if ident:
            out[ident] = it
    return out


def graph_deep_ranking(items: list[dict], query: str, adj: dict[str, list[str]],
                       recipe_params: dict | None = None) -> list[str]:
    """graph-deep 配方：词面种子 → rel 图 2 步阻尼传播 → 排名（id 并列破缺）。

    m0 = 查询词面分归一（种子权重）；m_{t+1} = d·Σ_{u∈N(v)} m_t(u)/deg(u)
    （出度归一的标准随机游走步，每跳阻尼一次）；评分 = Σ_{t=1..hops} m_t(v)
    + δ·m0(v)。种子自身的传播回流（d1←d2 的走返）由传播步自然产生——实测
    定格（入回执的 stream_tasks）：1 跳链上 expect 恒 rank 1（图质量压过其
    词面前驱），2 跳链上 d3 落在其 1 跳中继与链首之后（实测 rank 3——hit@1
    诚实地不齐、hit@3 补齐，两轴都入回执）。
    确定性：无随机初值、迭代轮数钉死、并列按 id 升序（与 retrieve 并列口径同）。
    """
    p = dict(GRAPH_DEEP_RECIPE, **(recipe_params or {}))
    d, hops, mix = float(p["damping"]), int(p["hops"]), float(p["lexical_mix"])
    by_id = _universe(items)
    ts = retrieve.terms(query)
    raw = {i: retrieve.score(it["body"], ts) for i, it in by_id.items()}
    seeds = {i: s for i, s in raw.items() if s > 0.0}
    tot = sum(seeds.values())
    m0 = {i: s / tot for i, s in seeds.items()} if tot > 0 else {}
    score = {i: mix * m0.get(i, 0.0) for i in by_id}
    m_t = dict(m0)
    for _ in range(hops):
        # 出度归一：m_{t+1} = d·Σ_{u∈N(v)} m_t(u)/deg(u)（每跳阻尼一次——阻尼
        # 因子在 m_t 里已携带，重复乘会把第 2 跳的质量压低 d 倍）。
        nxt: dict[str, float] = {}
        for u, outs in adj.items():
            if u not in m_t or not outs:
                continue
            share = d * m_t[u] / len(outs)
            for v in outs:
                nxt[v] = nxt.get(v, 0.0) + share
        for i in by_id:
            score[i] += nxt.get(i, 0.0)
        m_t = nxt
    ranked = sorted(score, key=lambda i: (-score[i], i))
    return ranked


def _run_graph_stream(items: list[dict], tasks: list[dict],
                      adj: dict[str, list[str]]) -> dict:
    """graph-deep 流逐任务跑分（与 _run_stream 同记录形；单题计时进预算断言）。"""
    rows, mss = [], []
    for t in tasks:
        t0 = time.perf_counter()
        ranked = graph_deep_ranking(items, t["query"], adj)
        ms = (time.perf_counter() - t0) * 1000.0
        mss.append(ms)
        rank = ranked.index(t["expect"]) + 1 if t["expect"] in ranked else None
        rows.append({"task": t["id"], "expect": t["expect"],
                     "rank": rank, "hit1": rank == 1,
                     "hitk": rank is not None and rank <= evals.HIT_K,
                     "ms": round(ms, 3)})
    return _summarize("graph-deep", rows, mss)


def _run_stream(name: str, rec: recipe.Recipe, items: list[dict],
                tasks: list[dict], conn) -> dict:
    """融合流逐任务跑分（recipe.applied 生效域在 rec.run 内自管）。"""
    rows, mss, channels = [], [], set()
    for t in tasks:
        t0 = time.perf_counter()
        hits, explain = rec.run(items, t["query"], conn=conn)
        mss.append((time.perf_counter() - t0) * 1000.0)
        ids = [h["id"] for h in hits]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        rows.append({"task": t["id"], "expect": t["expect"],
                     "rank": rank, "hit1": rank == 1,
                     "hitk": rank is not None and rank <= evals.HIT_K,
                     "ms": round(mss[-1], 3)})
        channels.update(explain["channels"])
    return {**_summarize(name, rows, mss), "channels": sorted(channels)}


def _summarize(name: str, rows: list[dict], mss: list[float]) -> dict:
    n = len(rows)
    return {
        "stream": name,
        "queries": n,
        "hit@1": round(sum(1 for r in rows if r["hit1"]) / n, 4) if n else None,
        "hit@%d" % evals.HIT_K:
            round(sum(1 for r in rows if r["hitk"]) / n, 4) if n else None,
        "ms_median": round(statistics.median(mss), 3) if mss else None,
        "tasks": rows,
    }


# ── 语料种入 / 建网 / 断言 / e2e ─────────────────────────────────────

def _seed_entries(root: Path) -> None:
    """冻结语料 → detail 文件（生产形态 frontmatter；口径同 tools/eval.py
    seed_entries / evals.ablation._seed_entries，backdate 过门③ 判 strong）。"""
    detail_dir = root / "memories" / "detail"
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    for e in ENTRIES:
        fm = harness_judge.entry_fm(e["id"], "global", e["body"], created=created,
                                    source="eval-seed")
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


def _wire_graph(root: Path, conn) -> dict:
    """按冻结计划建网：手工三类边走 rel.record（返回值逐一检查——好边无声
    丢失即假交付，rel.record 契约）；SUPERSEDE 经 gates 真动作落账，触发器
    自动产 superseded_by 边（本函数不手落有账行的边）。返回接线账。"""
    rr = rootmod.Root(root).open(create=False)
    manual = {"ok": 0, "failed": []}
    for e in EDGES:
        if not rel.record(conn, e["kind"], e["src"], e["dst"],
                          valid_at="2026-01-01", evidence="multihop-corpus"):
            manual["failed"].append(e)
        else:
            manual["ok"] += 1
    conn.commit()
    sup = SUPERSEDE_PLAN[0]
    acted = gates.supersede(rr, sup["old"], sup["new"], reason=sup["reason"],
                            invalid_from=sup["invalid_from"])
    return {"manual_edges": manual, "supersede": acted,
            "manual_kind_note": "手工边=无账行三类（rel.record）；"
                                "superseded_by 由 SUPERSEDE 账行触发器产"}


def _time_point_assertions(conn) -> dict:
    """时点断言·相位一（取代中）：valid_at 落边正确 + 有效时间轴判假。
    RESTORE 相位在 trace e2e 之后单独跑（_time_point_after_restore）。"""
    sup = SUPERSEDE_PLAN[0]
    edge = conn.execute(
        "SELECT valid_at, invalid_at FROM rel WHERE kind='superseded_by' "
        "AND src=? AND dst=? ORDER BY ts DESC LIMIT 1",
        (sup["old"], sup["new"])).fetchone()
    checks = {
        "edge_exists": edge is not None,
        "valid_at_equals_invalid_from": bool(edge) and edge[0] == sup["invalid_from"],
        "invalid_at_open": bool(edge) and edge[1] == "",
        "true_at_before": rel.true_at(conn, sup["old"], "2026-02-28"),
        "true_at_on_invalid_from": not rel.true_at(conn, sup["old"],
                                                   sup["invalid_from"]),
        "true_at_after": not rel.true_at(conn, sup["old"], "2026-11-01"),
    }
    return {"phase": "superseded", "checks": checks,
            "passed": all(checks.values())}


def _time_point_after_restore(conn) -> dict:
    """时点断言·相位二（回滚后）：RESTORE 触发器给 superseded_by 边落
    invalid_at=回滚日，时点查询在其后恢复判真（invalid_at 轴的断言）。"""
    sup = SUPERSEDE_PLAN[0]
    edge = conn.execute(
        "SELECT valid_at, invalid_at FROM rel WHERE kind='superseded_by' "
        "AND src=? AND dst=? ORDER BY ts DESC LIMIT 1",
        (sup["old"], sup["new"])).fetchone()
    # 回滚日=RESTORE 记账当天（触发器 substr(ts,1,10)）——时点从**边自身的
    # invalid_at** 取，不硬编码日历日：硬编码 "2026-12-01" 在回滚日跨天后
    # 落回被取代窗（invalid_at=2026-12-02 > 查询点）判假，2026-12-02 组闸
    # 门 eval-multihop 红实证（日界脆弱形）。
    restore_day = edge[1] if edge else ""
    checks = {
        "edge_exists": edge is not None,
        "invalid_at_set": bool(edge) and edge[1] != "",
        # 触发器落的回滚日=记账当天（「回滚日=记账当天」声明自身的钉——
        # 跨日漂移即红，不再借硬编码日历日）。
        "invalid_at_is_restore_day": bool(restore_day)
        and restore_day == paths.now()[:10],
        # 查询时点=回滚日：invalid_at 当天起恢复判真（true_at 判据
        # invalid_at > at 才判假，等日恢复），与 valid_at 的「当天起算失效」
        # 同款边界语义（rel.true_at 注）。
        "true_at_restored": bool(restore_day)
        and rel.true_at(conn, sup["old"], restore_day),
    }
    return {"phase": "restored", "checks": checks,
            "passed": all(checks.values())}


def _trace_e2e(root: Path, *, expect_invalid_at_empty: bool) -> dict:
    """memory_trace e2e：进程内走 CLI（``eco memory-trace <id>``）取 JSON 输出，
    断言取代链两端的 up/down 边与时点字段——CLI→rel.trace→rel 表全链路。
    两个拼写（memory-trace / memory_trace）各探一次（别名同 handler 的接线账）。"""
    sup = SUPERSEDE_PLAN[0]
    probes = []
    ok = True
    for cmd in ("memory-trace", "memory_trace"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(["--root", str(root), cmd, sup["old"]])
        try:
            out = json.loads(buf.getvalue().strip().splitlines()[-1])
        except (ValueError, IndexError):
            probes.append({"cmd": cmd, "ok": False, "why": "non-json-output"})
            ok = False
            continue
        down = [(e["kind"], e["other"]) for e in out.get("down", [])]
        inv = [e["invalid_at"] for e in out.get("down", [])
               if e["kind"] == "superseded_by" and e["other"] == sup["new"]]
        good = (code == 0 and out.get("ok") and
                ("superseded_by", sup["new"]) in down and
                out.get("valid_now") is (not expect_invalid_at_empty) and
                bool(inv) and (inv[0] == "") is expect_invalid_at_empty)
        probes.append({"cmd": cmd, "exit": code, "ok": good,
                       "valid_now": out.get("valid_now"),
                       "down_kinds": sorted({k for k, _ in down})})
        ok = ok and good
    # 对端（新条目）的 up 侧
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli.main(["--root", str(root), "memory-trace", sup["new"]])
    try:
        out = json.loads(buf.getvalue().strip().splitlines()[-1])
    except (ValueError, IndexError):
        probes.append({"cmd": "memory-trace(up)", "ok": False,
                       "why": "non-json-output"})
        return {"ok": False, "probes": probes}
    up = [(e["kind"], e["other"]) for e in out.get("up", [])]
    up_ok = code == 0 and out.get("ok") and ("superseded_by", sup["old"]) in up
    probes.append({"cmd": "memory-trace(up)", "exit": code, "ok": up_ok,
                   "up_kinds": sorted({k for k, _ in up})})
    return {"ok": ok and up_ok, "probes": probes}


def _default_latency(items: list[dict], tasks: list[dict], conn) -> dict:
    """默认模式延迟（蓝图 ③「默认模式延迟不破」）：引擎缺省参数面（hybrid，
    scan 兜底回归融合、零扩展通道）p50 对 30ms 预算。"""
    rec = recipe.Recipe.default("multihop-default")
    mss = []
    with _tier_channels({}):
        for t in tasks:
            t0 = time.perf_counter()
            rec.run(items, t["query"], conn=conn)
            mss.append((time.perf_counter() - t0) * 1000.0)
    p50 = round(statistics.median(mss), 3) if mss else None
    return {"p50_ms": p50, "budget_ms": DEFAULT_LATENCY_BUDGET_MS,
            "queries": len(mss),
            "passed": p50 is not None and p50 < DEFAULT_LATENCY_BUDGET_MS}


# ── 入口（直跑 CLI + tools/eval.py 外部套件分发的编程面）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """③ 双对照 eval 的编程入口（分发契约同 evals.ablation.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init+建网+重建 FTS 是就地写，
      误传生产根=写坏面，同 tools/eval.py / evals.ablation 护栏）；空根自证
      init 后种入冻结语料。
    - ``out_dir``：receipts 落盘目录（receipts-multihop-<stamp>.json）。
    - ``limit``：任务表切片（开发自验用；**判据在切片上评估**——正式口径恒
      None=全任务表，limit 随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，逐流数字在 ``streams``）。
      判据不成立**不是异常**：回执如实带 criteria.passed=false 落地（挂账不虚
      报，直跑 CLI 据此 exit 1）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/建网/"
                           "重建 FTS（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    tasks = TASKS if limit is None else TASKS[:int(limit)]

    rootmod.init_root(root)
    _seed_entries(root)
    conn = ledger.open_rw(root / "eco.db")
    try:
        # 产边触发器随库文件持久（ensure 幂等）；此后任何进程落 SUPERSEDE 账行
        # 都自动产边——时点链靠它，不需要本连接活着。
        if not rel.ensure(conn):
            raise RuntimeError("rel.ensure 失败（触发器建不进 eco.db），"
                               "SUPERSEDE 账行将不产边——拒绝带病跑分")
        conn.commit()
        wiring = _wire_graph(root, conn)
        if not wiring["supersede"].get("ok"):
            raise RuntimeError("SUPERSEDE 动作失败：%r" % (wiring["supersede"],))

        tp1 = _time_point_assertions(conn)
        tr1 = _trace_e2e(root, expect_invalid_at_empty=True)
        rr = rootmod.Root(root).open(create=False)
        restored = gates.restore_superseded(rr, SUPERSEDE_PLAN[0]["old"])
        if not restored.get("ok"):
            raise RuntimeError("RESTORE 动作失败：%r" % (restored,))
        tp2 = _time_point_after_restore(conn)
        tr2 = _trace_e2e(root, expect_invalid_at_empty=False)

        items = store.load_detail(root / "memories" / "detail")
        for it in items:   # 行形对齐（evals.ablation 同款：FTS/rebuild 吃顶层 id）
            it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
            it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
        fts_index.rebuild(conn, items)

        probe = similarity.vec_probe()
        if probe["available"]:
            similarity.vec_backfill(root, hash_embed, items=items)

        with _tier_channels({}):
            streams = {"bm25-only": _run_stream(
                "bm25-only",
                recipe.Recipe.parse(_RECIPE_BM25, source="multihop[bm25-only]"),
                items, tasks, conn)}
        vec_chan = _vec_channel(root, hash_embed) if probe["available"] else None
        with _tier_channels({"vec": vec_chan} if vec_chan else {}):
            streams["dense"] = _run_stream(
                "dense",
                recipe.Recipe.parse(_RECIPE_DENSE, source="multihop[dense]"),
                items, tasks, conn)
        adj = _adjacency(conn)
        streams["graph-deep"] = _run_graph_stream(items, tasks, adj)

        latency = _default_latency(items, tasks, conn)
        gd_p50 = streams["graph-deep"]["ms_median"]
        gd_latency_ok = gd_p50 is not None and gd_p50 < GRAPH_DEEP_LATENCY_BUDGET_MS
    finally:
        conn.close()

    bm25, dense, graph = streams["bm25-only"], streams["dense"], streams["graph-deep"]
    vs_dense = (graph[CRITERIA_METRIC] or 0.0) - (dense[CRITERIA_METRIC] or 0.0)
    vs_bm25 = (graph[CRITERIA_METRIC] or 0.0) - (bm25[CRITERIA_METRIC] or 0.0)
    vs_dense_pp = round(vs_dense * 100, 2)
    vs_bm25_pp = round(vs_bm25 * 100, 2)
    criteria = {
        "version": CRITERIA_VERSION,
        "metric": CRITERIA_METRIC,
        "vs_dense_pp": vs_dense_pp, "vs_dense_threshold_pp": TH_VS_DENSE_PP,
        "vs_dense_pass": vs_dense_pp >= TH_VS_DENSE_PP,
        "vs_bm25_only_pp": vs_bm25_pp, "vs_bm25_only_threshold_pp": TH_VS_BM25_PP,
        "vs_bm25_only_pass": vs_bm25_pp >= TH_VS_BM25_PP,
        "time_point_pass": bool(tp1["passed"] and tp2["passed"]),
        "trace_e2e_pass": bool(tr1["ok"] and tr2["ok"]),
        "default_latency_pass": latency["passed"],
        "graph_deep_latency_pass": gd_latency_ok,
        # 建网面 fail-closed（2026-11-30 评审）：手工三类边 rel.record 失败曾
        # 只落 wiring 回执不进判据——套件会在降级图上照常 passed=true（_wire_graph
        # docstring「好边无声丢失即假交付」的判据面收口；SUPERSEDE 侧 run() 里
        # 已 fail-fast，此处补手工边侧）。
        "manual_edges_pass": not wiring["manual_edges"]["failed"],
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "③ 双对照判据（registry ③ B 级，%s）：graph-deep vs dense ≥+%.0fpp ∧ vs "
        "BM25-only ≥+%.0fpp，两对照同时成立，主指标 hit@1（registry 未钉指标，"
        "本模块显式钉）；hit@%d 随流作补充轴。合成替身口径：冻结合成语料 "
        "multihop-synth/2（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true）；/1→/2 修订理由（2026-11-16 评审）："
        "Q1 深链查询「最新决议」在 4 条深链上语义反例——最新是 d3、expect 却是 "
        "d2，hit@1 把错答案判金；深链改问「第二版决议」后金标语义成立、expect "
        "与判据阈值不变。语料构造成分如实声明——期望条目与"
        "查询的词面重叠弱于链内前驱（多跳机制的本体考验，答案只能经 rel 边到"
        "达），本套件是机制增量证明非上限超越宣称（蓝图 §4③ r3 降档声明），接"
        "真语料后按 registry ③ 升级路径走。dense 流嵌入锚点=evals.ablation."
        "hash_embed 占位（无语义泛化，dense 的增量来自双词面通道 RRF 的排序"
        "效应而非语义泛化，逐流实测随回执）；eco[vec] 缺席时 dense 流降级="
        "BM25-only 并如实出旗。"
        "graph-deep 配方（opt-in 深检索）参数公开冻结在 evals/multihop.py："
        "%s——词面种子权重 + rel 图 2 步阻尼传播（出度归一 PPR 幂迭代）+ 词面"
        "并重；引擎 hybrid 档的图通道接线属后继批次，本套件自管评分面。"
        "bm25-only/dense 两流经 recipe.applied 跑引擎真路径（配方文本随回执）。"
        "trace e2e=进程内 eco memory-trace 两拼写 × 两相位（取代中/回滚后）；"
        "时点断言=valid_at/invalid_at 双轴 + true_at 三时点；默认模式延迟=引擎"
        "缺省面 p50<%0.0fms，graph-deep 单题 p50<%0.0fms。limit=%s（任务表切片"
        "语义，判据在切片上评估；None=全任务表 %d 题）。"
        % (CRITERIA_VERSION, TH_VS_DENSE_PP, TH_VS_BM25_PP, evals.HIT_K,
           json.dumps(GRAPH_DEEP_RECIPE, sort_keys=True, ensure_ascii=True),
           DEFAULT_LATENCY_BUDGET_MS, GRAPH_DEEP_LATENCY_BUDGET_MS,
           limit, len(TASKS)))

    record = harness_judge.base_record(
        suite="multihop", dataset=DATASET, dataset_version=DATASET_VERSION,
        dataset_sha=corpus_sha256(), mode="graph-deep", caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 合成语料（base_record 缺省 False）
    record["hit_k"] = evals.HIT_K                 # base_record 缺省 harness_judge.HIT_K
    record["metrics"] = {
        "hit@1": graph["hit@1"],
        "hit@%d" % evals.HIT_K: graph["hit@%d" % evals.HIT_K],
        "ms_median": graph["ms_median"],
        "delta_vs_dense_pp": vs_dense_pp,
        "delta_vs_bm25_only_pp": vs_bm25_pp,
    }
    record["criteria"] = criteria
    record["streams"] = [
        {k: v for k, v in s.items() if k != "tasks"} for s in
        (bm25, dense, graph)]
    record["stream_tasks"] = {s["stream"]: s["tasks"] for s in streams.values()}
    record["graph_deep_recipe"] = dict(GRAPH_DEEP_RECIPE)
    record["recipes"] = {"bm25-only": _RECIPE_BM25.strip(), "dense": _RECIPE_DENSE.strip()}
    record["time_point"] = {"superseded": tp1, "restored": tp2}
    record["trace_e2e"] = {"superseded": tr1, "restored": tr2}
    record["default_latency"] = latency
    record["wiring"] = {"manual_edges": wiring["manual_edges"],
                        "supersede": wiring["supersede"]}
    record["vec_tier"] = {"available": bool(probe["available"]),
                          "reason": "" if probe["available"] else probe.get("reason", "")}
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "multihop")
    return {**record, "receipts_path": str(out)}


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换：d 下 receipts-<prefix>-*.json 按 mtime 只留最近 keep 份，
    返回删除数（tools/eval.py _prune_receipts 同款口径——2026-11-16 评审：main
    直跑路径曾只写不轮换、receipts 已积 52 份，对齐 tools/eval.py 的纪律）。
    tools/ 非 package、跨目录单源 import 不成立——两份执行体以口径注释对账，
    改动必须两边同步。

    glob 收窄到本套件前缀（2026-11-30 评审，与 tools/eval.py 同修）：宽配
    receipts-*.json 时多套件共用的 receipts/ 目录是同一个 50 窗，本套件跑满
    即把其他套件（含冻结基准的 pinned 回执）按 mtime 连删——删了即无对账
    凭据；收窄后各套件窗口互不相犯。stat 竞态跳过（并发 eval 对手已删 →
    OSError 跳过不红）。入库留痕（writeback_queue.jsonl）与样张
    （sample-*.json）不在匹配内、绝不触碰；排序按 mtime 不按文件名——
    文件名以套件名开头，字典序≠时间序。"""
    def _mtime(p: Path):
        try:
            return p.stat().st_mtime
        except OSError:          # 竞态消失（并发 eval 对手已删）——跳过不红
            return None
    files = sorted((p for p in d.glob("receipts-%s-*.json" % prefix)
                    if _mtime(p) is not None),
                   key=_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ③ 双对照 eval（graph-deep vs dense vs BM25-only）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验任务数切片（判据在切片上评估；缺省=None="
                         "全任务表 %d 题——正式口径）" % len(TASKS))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-multihop-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 建网失败/契约违约：直跑转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        return 1

    print("③ 双对照 eval · 语料 %s（sha %s…）· %d 题 × 3 流"
          % (DATASET_VERSION, corpus_sha256()[:12], len(record["stream_tasks"]
                                                     ["graph-deep"])))
    head = ("| stream | channels | hit@1 | hit@%d | ms_median |" % evals.HIT_K)
    print(head)
    print("|---|---|---|---|---|")
    for s in record["streams"]:
        print("| %s | %s | %s | %s | %s |" % (
            s["stream"], ",".join(s.get("channels", []) or []) or "-",
            s["hit@1"], s["hit@%d" % evals.HIT_K], s["ms_median"]))
    c = record["criteria"]
    print("  判据（%s，主指标 %s）：vs dense %+.2fpp（阈 ≥%.0f）%s ｜ "
          "vs BM25-only %+.2fpp（阈 ≥%.0f）%s"
          % (c["version"], c["metric"], c["vs_dense_pp"], TH_VS_DENSE_PP,
             "✓" if c["vs_dense_pass"] else "✗",
             c["vs_bm25_only_pp"], TH_VS_BM25_PP,
             "✓" if c["vs_bm25_only_pass"] else "✗"))
    print("  时点断言 %s ｜ trace e2e %s ｜ 默认延迟 p50=%sms（阈 <%0.0f）%s ｜ "
          "graph-deep p50=%sms（阈 <%0.0f）%s"
          % ("✓" if c["time_point_pass"] else "✗",
             "✓" if c["trace_e2e_pass"] else "✗",
             record["default_latency"]["p50_ms"], DEFAULT_LATENCY_BUDGET_MS,
             "✓" if c["default_latency_pass"] else "✗",
             [s for s in record["streams"] if s["stream"] == "graph-deep"][0]["ms_median"],
             GRAPH_DEEP_LATENCY_BUDGET_MS,
             "✓" if c["graph_deep_latency_pass"] else "✗"))
    print("  双对照判据 %s" % ("PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP, "multihop")
    except OSError as exc:
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
    else:
        if pruned:
            print("  receipts 轮换：清理 %d 份超出保留窗口（%d）的旧回执"
                  % (pruned, RECEIPTS_KEEP))
    if a.keep:
        atexit.unregister(_cleanup_run_base)
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
