#!/usr/bin/env python3
"""train_ranker —— ㉛ rerank ≤1MB LTR 判别器：训练 recipe + 权重发布面
（M7-G4-2 重做版；蓝图 §4 ㉛ / 上限表·㉛）。

**训练数据（v2 真源蒸馏，用户裁决重做 2026-11-24）**：v1 的合成替身语料被
否决（标签与 age 特征同源生成=循环论证；nDCG@5=1.0 满分顶格=数据面造假红
旗）。v2 冻结数据 = **LongMemEval-S cleaned（pinned，MIT，audit_batch1.md
§1 一批审计）上的真实检索日志**：蒸馏器（training/freeze_retrieval_logs.py）
以生产 retrieve.search 实跑每题 haystack → 基线名次（RRF-only），相关级=
官方金证据 session 标注（非本方生成）；冻结形态=特征行（下表实现单源 =
本模块 featurize——蒸馏器与推理共用，禁分叉）。heldout 按题切分、训练面
不可见。特征面 = 蓝图 ㉛ 钉的六源 + RRF 基线位与查询覆盖：

  ====  ============  =====================================================
  #     特征            口径
  ====  ============  =====================================================
  0     bias           1.0
  1     rrf_recip      RRF-only 基线名次的倒数（池外=0）——让模型「站在基线
                       肩上改序」而非从零重排
  2     rrf_score      基线融合分 / 池内最大（生产 retrieve.search 实跑）
  3     fts_norm       retrieve.score（词面通道分）/ 池内最大
  4     qcov           查询词面（retrieve.terms）被正文覆盖的比例
  5     age            条目龄（天）/365——**新近度**；评测量钟冻结在
                       freeze.NOW_ANCHOR（不随跑评日期漂移）
  6     log_access     log1p(occurrences)——**access** 因子
  7     poignancy      frontmatter poignancy（蓝图 ㊻ 派生面）——**任务显著性**
  8     vec_cos        向量相似探针：2-gram 特征哈希嵌入 cosine（dim=256，
                       确定性非模型嵌入——**probe 标**，embed 开放权重档属
                       M7-G4-1 拉取面，接线后换真嵌入同列重跑）
  9     cooccur        图距离探针：池内与本文共享实体锚的条目占比——
                       **probe 标**，真 rel 边图距离挂 M2-G1 图通道接线批
  ====  ============  =====================================================

  特征 6/7/9 在本真源语料恒 0（LongMemEval 会话正文无 occurrences/
  poignancy/实体锚码）——中心化后恒 0、权重学成 0：特征面保留（蓝图㉛六源
  完整形状），但**本语料不承证这三源**，lift 由 1/2/3/4/8 承载，receipts
  如实注记，不许冒充六源齐测。

**为什么线性模型能赢 RRF-only（lift 的诚实来源）**：真实 heldout 分布上，
RRF 基线按 FTS/scan 融合名次排序，与金证据的相关性只在词面撞上时对齐；
qcov/fts/vec 与基线位的残差是可学的（v1 探针实测：heldout 基线 nDCG@5
≈0.70 → 重排 ≈0.81，单类型有涨有跌——真实错误质量，不是满分顶格）。
heldout 判据：nDCG@5 相对 lift ≥ +8%（evals/model_tiers 挂账）。

**体量**：10 维线性权重，JSON 序列化 ~1KB——≤1MB 上限（蓝图 ㉛）以**发布
文件字节数**机器断言，不是自报。

CLI：
  python training/train_ranker.py                 # 训练+heldout 自测+写权重
  python training/train_ranker.py --no-write      # 只训练+自测，不落权重
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from memory_ecology import paths, retrieve  # noqa: E402
from training import freeze_retrieval_logs as freeze  # noqa: E402

# ── recipe 常数（改判据面 = bump 版本串；口径见模块 docstring）──────────

RECIPE_VERSION = "ranker-recipe/2"
WEIGHT_VERSION = "ranker-weights/3"
WEIGHTS_PATH = HERE / "weights" / "ranker-v2.json"
WEIGHT_CAP_BYTES = 1 * 1024 * 1024      # 蓝图 ㉛：rerank ≤1MB（发布文件字节断言）
FEATURES = ("bias", "rrf_recip", "rrf_score", "fts_norm", "qcov", "age",
            "log_access", "poignancy", "vec_cos", "cooccur")
POOL = 24                # rerank 池深（基线 top-POOL ∪ 全部相关文档）
RIDGE_LAMBDA = 1e-4      # L2 正则（pairwise GD 收尾项）
GD_EPOCHS = 400          # pairwise 全批 GD 轮数（零随机，逐字节可复现）
GD_LR = 1.0              # GD 步长（梯度已按对数归一）
EMBED_DIM = 256          # vec_cos 探针的特征哈希维度（evals/dedup hash_embed 同款）
NDCG_K = 5               # 蓝图 ㉛ 判据窗口
_CODE_RE = re.compile(r"[A-Z][A-Z0-9]{5,}")   # 实体锚码（cooccur 探针锚）


# ── 特征面（训练与评测共用同一实现——两处写必漂移，禁分叉）─────────────

def _qvec(text: str) -> list[float]:
    """文本 → 特征哈希嵌入探针（2-gram 计数 → dim 桶 + L2 归一；确定性）。"""
    vec = [0.0] * EMBED_DIM
    for gram, cnt in Counter(retrieve.terms(text)).items():
        idx = int(hashlib.sha1(gram.encode("utf-8")).hexdigest()[:8], 16) \
            % EMBED_DIM
        vec[idx] += float(cnt)
    n2 = sum(v * v for v in vec) ** 0.5
    return [v / n2 for v in vec] if n2 else vec


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def featurize(items: list[dict], query: str, rel: dict[str, int] | None,
              conn, pool: int = POOL) -> dict:
    """单查询 → {"baseline": [id…], "pool": [id…], "feats": {id: [float…]}}。

    基线 = 生产 retrieve.search（hybrid：fts+scan RRF 融合，meta 实跑账）；
    池 = 基线 top-POOL ∪ 全部相关文档（rel≥1）——基线段**先截到 pool** 再
    并 rel，并集**不设上限**（2026-11-24 评审必改①：旧实现基线段随通道池下
    限可超 POOL、并 rel 后再一刀切 [:max(pool,len(rel))]，排位靠后的金证据
    被切出池——冻结数据实测 890 rel 中 22 条不在池）；rerank 只重排池内
    次序、不救 recall，lift 归因于排序（口径随行注记）。蒸馏器
    （freeze_retrieval_logs.distill_ranker）以本实现产冻结特征行。"""
    ts = retrieve.terms(query)
    meta: dict = {}
    hits = retrieve.search(items, query, limit=max(1, pool, retrieve._POOL_MIN),
                           conn=conn, meta=meta)
    by_id = {it["id"]: it for it in items}
    base_ids = [h["id"] for h in hits][:pool]
    pool_ids = list(base_ids)
    for rid, grade in (rel or {}).items():
        if grade >= 1 and rid in by_id and rid not in pool_ids:
            pool_ids.append(rid)
    max_rrf = max((h["score"] for h in hits), default=0.0)
    max_fts = max((retrieve.score(by_id[p]["body"], ts) for p in pool_ids),
                  default=0.0)
    qv = _qvec(query)
    n_pool = max(1, len(pool_ids))
    code_count: dict[str, int] = {}
    codes_of: dict[str, set] = {}
    for p in pool_ids:
        codes = set(_CODE_RE.findall(by_id[p]["body"]))
        codes_of[p] = codes
        for c in codes:
            code_count[c] = code_count.get(c, 0) + 1
    feats: dict[str, list[float]] = {}
    now = paths.parse_ts(freeze.NOW_ANCHOR)
    for rank, p in enumerate(pool_ids, start=1):
        it = by_id[p]
        body = it["body"]
        fm = it.get("fm") or {}
        created = paths.parse_ts(fm.get("created") or "")
        age_days = max(0.0, (now - created).total_seconds() / 86400.0) \
            if created else 365.0
        bq = set(retrieve.terms(body))
        fts = retrieve.score(body, ts)
        rrf_score = next((h["score"] for h in hits if h["id"] == p), 0.0)
        feats[p] = [
            1.0,
            1.0 / rank if rank <= len(base_ids) else 0.0,
            rrf_score / max_rrf if max_rrf else 0.0,
            fts / max_fts if max_fts else 0.0,
            len(set(ts) & bq) / max(1, len(set(ts))),
            age_days / 365.0,
            math.log1p(max(0, int(fm.get("occurrences") or 0))),
            float(fm.get("poignancy") or 0.0),
            _cos(qv, _qvec(body)),
            sum(1 for c in codes_of[p] if code_count[c] > 1) / n_pool,
        ]
    return {"baseline": base_ids, "pool": pool_ids, "feats": feats,
            "backend": meta.get("backend")}


# ── 模型（pairwise LTR（RankNet 梯度）+ 全批 GD，零随机）────────────────

def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def fit(groups: list[tuple[list[list[float]], list[float]]]) -> list[float]:
    """pairwise LTR（RankNet 梯度，Burges 2005）：每查询内真值有序的对
    (i,j)（y_i>y_j），损失 = Σ log(1+exp(−(s_i−s_j)))，全批 GD 固定轮数——
    **零随机**（对遍历序固定 = 逐字节可复现）+ L2 收尾。"""
    d = len(FEATURES)
    w = [0.0] * d
    pairs = []
    for xs, ys in groups:
        for i in range(len(xs)):
            for j in range(len(xs)):
                if ys[i] > ys[j]:
                    pairs.append((xs[i], xs[j]))
    if not pairs:
        raise RuntimeError("训练集无有序对（语料失账？）")
    for _epoch in range(GD_EPOCHS):
        grad = [0.0] * d
        for xi, xj in pairs:
            p = _sigmoid(sum(a * b for a, b in zip(w, xj))
                         - sum(a * b for a, b in zip(w, xi)))
            for t in range(d):
                grad[t] += p * (xj[t] - xi[t])
        n = float(len(pairs))
        w = [wi - GD_LR * (g / n + RIDGE_LAMBDA * wi)
             for wi, g in zip(w, grad)]
    return w


def score(weights: dict, feats: list[float]) -> float:
    """标准化点积：weights = 发布形态（含 mu/sd），feats = 原始特征向量。"""
    return sum(w * ((x - mu) / sd) for w, x, mu, sd
               in zip(weights["w"], feats, weights["mu"], weights["sd"]))


def rerank(weights: dict, pool: list[str], feats: dict[str, list[float]]) \
        -> list[str]:
    """池内重排（模型分降序，并列按 id——与生产 (-score, id) 并列口径同款）。"""
    return sorted(pool, key=lambda p: (-score(weights, feats[p]), p))


# ── nDCG@5 与判据记账 ─────────────────────────────────────────────────

def ndcg_at_k(ranked_ids: list[str], rel: dict[str, int], k: int = NDCG_K) -> float:
    """nDCG@k（gain=2^rel−1）；无相关文档的查询不计（返回 nan 由调用方滤）。"""
    dcg = sum((2.0 ** rel[i] - 1.0) / math.log2(pos + 2)
              for pos, i in enumerate(ranked_ids[:k]) if rel.get(i))
    ideal = sorted(rel.values(), reverse=True)[:k]
    idcg = sum((2.0 ** g - 1.0) / math.log2(pos + 2)
               for pos, g in enumerate(ideal))
    return dcg / idcg if idcg else float("nan")


def eval_split(weights: dict, doc: dict) -> dict:
    """heldout 逐查询记账（冻结特征行）：基线（RRF-only 名次）与 rerank 的
    nDCG@5。训练/评测零引擎依赖——特征在冻结档里，与蒸馏器同一实现产出。"""
    rows = []
    for q in doc["queries"]:
        base = [i for i in q["baseline"] if i in q["feats"]]
        base += [p for p in q["pool"] if p not in base]
        rows.append({"qid": q["qid"], "qtype": q.get("qtype", ""),
                     "ndcg_base": ndcg_at_k(base, q["rel"]),
                     "ndcg_rerank": ndcg_at_k(
                         rerank(weights, q["pool"], q["feats"]), q["rel"])})
    return {"rows": rows,
            "ndcg_base": sum(r["ndcg_base"] for r in rows) / len(rows),
            "ndcg_rerank": sum(r["ndcg_rerank"] for r in rows) / len(rows)}


# ── 训练入口（evals/model_tiers 与 CLI 共用）──────────────────────────

def train(data_dir: Path = freeze.DATA_DIR) -> dict:
    """冻结 train split（特征行）→ 权重 dict（发布物形态：features+w+μ/σ+
    版本+license+数据 sha 锚——复训复测的逐字节对账锚）。特征按训练集 μ/σ
    标准化（σ<1e-9 的常数特征按 1 收口），μ/σ 随权重发布——推理面同一变换。"""
    doc = freeze.load_ranker(Path(data_dir) / "ranker_train.jsonl")
    groups = []
    for q in doc["queries"]:
        xs = [q["feats"][p] for p in q["pool"]]
        ys = [float(q["rel"].get(p, 0)) for p in q["pool"]]
        groups.append((xs, ys))
    d = len(FEATURES)
    all_x = [x for xs, _ys in groups for x in xs]
    mu = [sum(x[t] for x in all_x) / len(all_x) for t in range(d)]
    sd = []
    for t in range(d):
        var = sum((x[t] - mu[t]) ** 2 for x in all_x) / len(all_x)
        sd.append(max(var ** 0.5, 1e-9))
    groups_z = [([[ (x[t] - mu[t]) / sd[t] for t in range(d)] for x in xs], ys)
                for xs, ys in groups]
    w = fit(groups_z)
    return {
        "model": "eco-ranker-ltr", "version": WEIGHT_VERSION,
        "recipe_version": RECIPE_VERSION,
        "recipe": "training/train_ranker.py docstring（pairwise LTR "
                  "（RankNet 梯度），全批 GD 零随机；特征/超参/真源蒸馏数据 "
                  "split 口径全在 recipe 与 training/freeze_retrieval_logs.py）",
        "license": "Apache-2.0",
        "features": list(FEATURES),
        "w": [round(v, 9) for v in w],
        "mu": [round(v, 9) for v in mu],
        "sd": [round(v, 9) for v in sd],
        "lambda": RIDGE_LAMBDA, "gd_epochs": GD_EPOCHS, "gd_lr": GD_LR,
        "pool": POOL,
        "now_anchor": freeze.NOW_ANCHOR,
        "data_sha256": hashlib.sha256(
            (Path(data_dir) / "ranker_train.jsonl").read_bytes()).hexdigest(),
    }


def weights_bytes(record: dict) -> int:
    """发布序列化字节数（≤1MB 上限断言用——机器断言，不自报）。"""
    return len(json.dumps(record, ensure_ascii=False, sort_keys=True,
                          indent=1).encode("utf-8"))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ㉛ rerank LTR 判别器训练（≤1MB；M7-G4-2）")
    ap.add_argument("--no-write", action="store_true",
                    help="只训练+heldout 自测，不写权重文件")
    a = ap.parse_args()
    ok, problems = freeze.verify()
    if not ok:
        print("✗ 冻结数据不可用：%s" % "; ".join(problems), file=sys.stderr)
        return 1
    record = train()
    held = freeze.load_ranker(freeze.DATA_DIR / "ranker_heldout.jsonl")
    ev = eval_split(record, held)
    lift = (ev["ndcg_rerank"] - ev["ndcg_base"]) / ev["ndcg_base"]
    print("rerank LTR（%s / %s）" % (WEIGHT_VERSION, RECIPE_VERSION))
    print("  heldout nDCG@5：RRF-only %.4f → rerank %.4f（lift %+.2f%%，%d 查询）"
          % (ev["ndcg_base"], ev["ndcg_rerank"], lift * 100,
             len(ev["rows"])))
    print("  权重字节数 %d（上限 %d）" % (weights_bytes(record),
                                         WEIGHT_CAP_BYTES))
    for name, w in zip(FEATURES, record["w"]):
        print("    %-11s %+.4f" % (name, w))
    if not a.no_write:
        WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(WEIGHTS_PATH, json.dumps(
            record, ensure_ascii=False, sort_keys=True, indent=1))
        print("  权重 → %s" % WEIGHTS_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
