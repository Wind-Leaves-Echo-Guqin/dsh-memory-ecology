#!/usr/bin/env python3
"""evals.model_tiers —— ㉛ 自研开放权重记忆小模型 · 三档对照表 eval
（M7-G4-2；蓝图 §4 ㉛ / 上限表·㉛ / registry ㉛ 命令=``python tools/eval.py
--suite model-tiers``）。

三档对照表（蓝图 ㉛ 证明口径）与**本套件挂账范围**（如实分账，不冒充）：

  =========  ===========================  ================================
  档         判据                          本套件状态
  =========  ===========================  ================================
  embed      摄取率（eco models pull）     **拉取档机制已落**（M7-G4-1：
                                          src/memory_ecology/models.py
                                          pull/verify/status + tests/
                                          test_models.py 钉面；2026-11-24
                                          评审必改同步——「未接线」叙述已
                                          与现实脱节）；**摄取率判据**（真
                                          embed 权重的运行时消费链）留后
                                          继批——真权重 digest 须与发布物
                                          对表后才可预登记（models.py「显
                                          式拉取不做静默下载」），行留账
                                          不计判据
  rerank     ≤1MB 开放权重，heldout 冻结   **挂判据**：nDCG@5 相对 lift
             查询 nDCG@5 ≥+8%（对 RRF-only）≥+8%；训练/特征 recipe =
             training/train_ranker.py docstring；权重=training/weights/
  decide     ≤5MB 开放权重，冲突/合并/裁   **挂判据**：三任务精确率各 ≥85%
             决三任务精确率 ≥85%          （对冻结标签）；recipe 同上
  =========  ===========================  ================================

蓝图 ㉛ 判据的「权重+recipe+license 公开」分句：三件以入仓物自证——权重=
training/weights/*.json（内嵌 license 字段）、recipe=训练脚本 docstring、
评测脚本=本模块；pull 幂等/校验与降级旗标 CI 档随 M7-G4-1 模型管理器批。

**复训复测自证**（开放权重的可验证性，蓝图 ㉛ 升级路径「第三方复训复测→B」
的第一方形态）：套件每次跑都**从冻结数据现训**，并要求与入仓权重文件**逐
字节一致**——不一致即 FAIL（权重与 recipe/数据脱锚）。权重文件缺失时
weights_present FAIL 并提示训练 CLI（判据要求权重公开在仓，缺文件=未达成，
套件不静默代训放行）。

**判别面**（判据全部对**冻结 heldout**，训练面不可见；v2 真源蒸馏——用户
裁决重做 2026-11-24：v1 合成替身语料被判「循环论证+满分顶格」，placeholder
语料不许承载 ㉛ 量化验收行）：rerank=RRF-only（生产 hybrid 实跑账，冻结在
蒸馏档）vs LTR 重排的 nDCG@5 相对 lift——真源=LongMemEval-S cleaned（pinned，
MIT，一批审计）真实问题×真实 haystack×官方金证据标注；decide=三任务各自
精确率（argmax，对冻结标签）——真源=⑤ contradictions 冻结判例（人审裁决
标签）+⑧ dream-delta 重复组/无关共现对。语料来源、切分规则与 margin 纪律
见 training/freeze_retrieval_logs.py docstring；训练面特征/超参 recipe 见
training/train_{ranker,decider}.py docstring。**顶格态判读**（2026-11-24 评
审必改④，替换旧红旗条款「精确率=1.0 顶格态不再出现」——该条款与 v2 实跑
conflict/merge 精确率=1.0 正面相撞）：nDCG 面带真实错误质量（heldout 实测
RRF-only 0.6540 → 重排 0.7344（/3 冻结档终值，lift +12.31%，无满分顶格；
修前注记 0.778/+18.95% 系 17 题金证据被切出池的考场不完整数、已随 featurize
池修复撤销（CHANGELOG 2026-11-24），2026-12-03 本行对齐删除）；decide 的
conflict/merge
精确率=1.0 是**可解释的终态而非红旗**——⑤ 判例的裁决语义挂在生产元数据
前置字段（claim_type/独立来源数），特征读得到标签语义、heldout 按判例切
分不泄漏，keep 类 0.92 带错误质量为证（口径 notes 同声明）；若 keep 类也
顶格、或换真源重冻结后全类复现 1.0，才回疑语料/泄漏，receipts 注记如实报。

红线（同 tools/eval.py / evals.dedup）：进程启动即摘 MEMORY_ECOLOGY_* 根
指针 + 临时 DSH_HOME；既有 .eco 根拒绝；receipts 字段契约单源
evals/schema.json，不过契约的回执不落地；commit 必填，git 不可得在跑题
之前 fail-fast。本套件零写库（判据面纯只读），沙盒根只做既有根护栏。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from training import freeze_retrieval_logs as freeze  # noqa: E402
from training import train_decider, train_ranker  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")   # 同 bench/eval/dedup：宿主旗标
                                             # 会把基线拖进档位外的未知面——
                                             # 启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "model-tiers-triad/1"
NDCG_LIFT_THRESHOLD = 0.08        # rerank：heldout nDCG@5 相对 lift ≥ +8%
DECIDE_PRECISION_THRESHOLD = 0.85  # decide：三任务精确率各 ≥ 0.85
MIN_LIMIT = 4                     # limit 切片下限（开发自验；正式口径=全量）


def _sha_of_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _weights_canonical(record: dict) -> str:
    """权重发布形态的规范化字节串（复训对账的基准——与训练 CLI 落盘同序）。"""
    return json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1)


def _frozen_ready(*, force: bool = False) -> dict:
    """冻结数据就绪：对账不过 → RuntimeError 拒跑；仅显式 --force 才就地
    重冻结再验（评审必改 2026-11-24）。

    旧实现「对账不过即 write_all()」有评测面副作用：闸门/CI 跑评测会就地
    重写仓内 training/data/ 冻结语料——工作树被评测改脏，且生成器一旦引入
    不确定性将**无声**改语料（对账面本身被重写，漂移永远显不出来）。改后：
    对账不过直接拒跑（坏数据不出训练面——freeze_retrieval_logs docstring
    纪律），重写是显式 --force 的决定（同参数恒同语料的前提下，正常漂移
    应先查生成器，不是套件替人重冻结）。
    """
    ok, problems = freeze.verify()
    if not ok:
        if not force:
            raise RuntimeError(
                "冻结训练数据对账失败：%s——评测面不就地重冻结（对仓内 "
                "training/data 零副作用）；显式重写走 python training/"
                "freeze_retrieval_logs.py --force 或本套件 --force 后重跑"
                % "; ".join(problems))
        freeze.write_all(force=True)   # 显式授权：同参数恒同语料才回得来
        ok, problems = freeze.verify()
    if not ok:
        raise RuntimeError("冻结训练数据对账失败：%s" % "; ".join(problems))
    return {"version": freeze.FREEZE_VERSION,
            "sha256": freeze.combined_sha256()}


def run(*, root: Path, out_dir: Path, limit: int | None = None,
        force: bool = False) -> dict:
    """㉛ 三档对照表 eval 的编程入口（分发契约同 evals.dedup.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件零写库，但护栏照挂——
      同 tools/eval.py 立场：契约形状不许因套件而异）。
    - ``out_dir``：receipts 落盘目录（receipts-model-tiers-<stamp>.json）。
    - ``limit``：heldout 切片（rerank 查询数 / decide 每类候选对数，各取前
      limit；开发自验；None=正式口径全量，limit 随回执入账）。
    - ``force``：冻结对账不过时允许就地重冻结（缺省 False=拒跑；官方分发
      tools/eval.py 不传此旗标——闸门/CI 面对仓内语料零副作用）。
    - 返回 receipts record（判据账在 ``criteria``，三档对照表在
      ``tier_table``，heldout 逐题账在 ``ranker_rows``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——拒绝（同 "
                           "tools/eval.py 护栏；本套件判据面纯只读）" % root)
    if limit is not None and int(limit) < MIN_LIMIT:
        raise ValueError("limit 必须 ≥%d 或 None（全量 heldout），实得 %r"
                         % (MIN_LIMIT, limit))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    frozen = _frozen_ready(force=force)
    man = freeze.manifest()                 # 真源锚/基线 backend 的账单源
    r_backend = man["sources"]["ranker"]["baseline_backend"] or "unknown"

    # ── rerank 档：复训 + 入仓权重逐字节对账 + heldout nDCG@5 ──────────
    r_train = train_ranker.train()
    r_path = train_ranker.WEIGHTS_PATH
    r_canon = _weights_canonical(r_train)
    r_bytes = len(r_canon.encode("utf-8"))
    r_committed_sha = _sha_of_file(r_path) if r_path.is_file() else None
    held_doc = freeze.load_ranker(freeze.DATA_DIR / "ranker_heldout.jsonl")
    if limit is not None:   # 开发自验切片：取前 limit 查询重算
        held_doc["queries"] = held_doc["queries"][:int(limit)]
    ranker_ev = train_ranker.eval_split(r_train, held_doc)
    lift = (ranker_ev["ndcg_rerank"] - ranker_ev["ndcg_base"]) \
        / ranker_ev["ndcg_base"] if ranker_ev["ndcg_base"] else None

    # ── decide 档：复训 + 入仓权重逐字节对账 + heldout 三任务精确率 ─────
    d_train = train_decider.train()
    d_path = train_decider.WEIGHTS_PATH
    d_canon = _weights_canonical(d_train)
    d_bytes = len(d_canon.encode("utf-8"))
    d_committed_sha = _sha_of_file(d_path) if d_path.is_file() else None
    d_rows = freeze.load_decider(freeze.DATA_DIR / "decider_heldout.jsonl")
    if limit is not None:   # 切片按类各取前 limit（保三类判据都可算）
        by_cls: dict[str, list] = {}
        for p in d_rows:
            by_cls.setdefault(p["label"], []).append(p)
        d_rows = [p for c in train_decider.CLASSES
                  for p in by_cls.get(c, [])[:int(limit)]]
    d_per = train_decider.eval_split(d_train["w"], d_rows)

    # ── 判据（挂上限表 ㉛：lift ≥+8% ∧ 三任务精确率 ≥85% ∧ ≤1MB/≤5MB ∧
    #    权重在仓且复训逐字节一致）────────────────────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "rerank_ndcg5_base": round(ranker_ev["ndcg_base"], 4),
        "rerank_ndcg5": round(ranker_ev["ndcg_rerank"], 4),
        "rerank_lift": round(lift, 4) if lift is not None else None,
        "rerank_lift_threshold": NDCG_LIFT_THRESHOLD,
        "rerank_lift_pass": lift is not None and lift >= NDCG_LIFT_THRESHOLD,
        "decide_precision": {c: d_per[c]["precision"] for c in
                             train_decider.CLASSES},
        "decide_precision_threshold": DECIDE_PRECISION_THRESHOLD,
        "decide_precision_pass": all(
            (d_per[c]["precision"] is not None
             and d_per[c]["precision"] >= DECIDE_PRECISION_THRESHOLD)
            for c in train_decider.CLASSES),
        "ranker_weight_bytes": r_bytes,
        "ranker_weight_cap": train_ranker.WEIGHT_CAP_BYTES,
        "ranker_cap_pass": r_bytes <= train_ranker.WEIGHT_CAP_BYTES,
        "decider_weight_bytes": d_bytes,
        "decider_weight_cap": train_decider.WEIGHT_CAP_BYTES,
        "decider_cap_pass": d_bytes <= train_decider.WEIGHT_CAP_BYTES,
        "weights_present_pass": bool(r_committed_sha and d_committed_sha),
        "retrain_bytes_identical_pass": bool(
            r_committed_sha
            and _sha_of_file(r_path) == hashlib.sha256(
                r_canon.encode("utf-8")).hexdigest()
            and d_committed_sha
            and _sha_of_file(d_path) == hashlib.sha256(
                d_canon.encode("utf-8")).hexdigest()),
        "weights": {
            "ranker": {"path": str(r_path), "sha256": r_committed_sha,
                       "version": r_train["version"],
                       "license": r_train["license"],
                       "retrained_sha256": hashlib.sha256(
                           r_canon.encode("utf-8")).hexdigest()},
            "decider": {"path": str(d_path), "sha256": d_committed_sha,
                        "version": d_train["version"],
                        "license": d_train["license"],
                        "retrained_sha256": hashlib.sha256(
                            d_canon.encode("utf-8")).hexdigest()},
        },
        "frozen_data": frozen,
    }
    criteria["passed"] = all(v for k, v in criteria.items()
                             if k.endswith("_pass"))

    # ── 三档对照表（embed 行留账不计判据——M7-G4-1 接线后补摄取率列）────
    tier_table = [
        {"tier": "embed", "status": "deferred",
         "note": "eco models pull 拉取档（384 维 ~100-150MB）+manifest/"
                 "license 审计属 M7-G4-1 模型管理器批——摄取率列留账，不计本"
                 "套件判据，不冒充已测"},
        {"tier": "rerank", "status": "measured",
         "model": r_train["model"], "weights_version": r_train["version"],
         "weight_bytes": r_bytes, "cap_bytes": train_ranker.WEIGHT_CAP_BYTES,
         "ndcg5_rrf_only": round(ranker_ev["ndcg_base"], 4),
         "ndcg5_rerank": round(ranker_ev["ndcg_rerank"], 4),
         "lift": round(lift, 4) if lift is not None else None,
         "queries": len(ranker_ev["rows"])},
        {"tier": "decide", "status": "measured",
         "model": d_train["model"], "weights_version": d_train["version"],
         "weight_bytes": d_bytes, "cap_bytes": train_decider.WEIGHT_CAP_BYTES,
         "precision": {c: d_per[c]["precision"]
                       for c in train_decider.CLASSES},
         "pairs": len(d_rows)},
    ]

    notes = (
        "㉛ 三档对照表口径（M7-G4-2 重做版 v2，%s）：rerank=≤1MB LTR 判别器"
        "（pairwise RankNet，特征=FTS 分/向量探针相似/新近度/access/"
        "poignancy/共现度+RRF 基线位，recipe=training/train_ranker.py "
        "docstring；向量相似与图距离为探针特征——embed 开放权重档属 "
        "M7-G4-1，真 rel 边图距离挂图通道接线批，两处 probe 标不冒充真档；"
        "access/poignancy/共现三源在本真源语料恒 0、权重学成 0，不承证）；"
        "decide=≤5MB 蒸馏分类器（softmax 稠密 14 维，冲突/合并/裁决三任务="
        "账本动作 supersede/fold/audit，对冻结标签）。训练数据=真源蒸馏冻结"
        "语料（%s，training/data/，零随机自由度切分）：rerank 真源="
        "LongMemEval-S cleaned（pinned sha %s…，官方金证据标注做相关级），"
        "基线=生产 hybrid 实跑账（backend=%s，蒸馏时冻结）；decide 真源=⑤ "
        "contradictions 冻结判例（人审裁决标签）+⑧ dream-delta 重复组/"
        "无关共现对（corpora manifest 冻结对账）。heldout 按题/按组切分、"
        "训练面不可见；评测量钟冻结在 %s。复训复测：每次跑从冻结数据现训并"
        "与入仓权重逐字节对账（零随机训练——同输入恒同权重）。rerank 池=基线"
        " top-%d ∪ 全部相关文档（基线段先截到 %d 再并 rel、并集不设上限——"
        "2026-11-24 评审必改①：旧实现并集被一刀切，冻结数据实测 22 条金证据"
        "被切出池；重排不救 recall，lift 归因于排序）。真实分"
        "布预期形态：指标带合理错误质量；conflict/merge 类的干净可分来自 ⑤ "
        "裁决语义的前置字段（claim_type/独立来源数）与重复面对信号——生产元"
        "数据面，如实声明。v1 合成替身语料经用户裁决废止（循环论证+满分顶格"
        "），dataset_placeholder=False（v2 真源）。embed 档 deferred "
        "（M7-G4-1），pull 幂等/license 审计/降级旗标 CI 随模型管理器批。"
        "判定=脚本（非 LLM，answering_model_placeholder=true）。limit=%s"
        "（heldout 切片；None=全量）。"
        % (CRITERIA_VERSION, frozen["version"],
           man["sources"]["ranker"]["sha256"][:12], r_backend,
           freeze.NOW_ANCHOR, train_ranker.POOL, train_ranker.POOL, limit))

    record = harness_judge.base_record(
        suite="model-tiers", dataset="model-tiers-distill",
        dataset_version=frozen["version"], dataset_sha=frozen["sha256"],
        mode="model-tiers:%s" % r_backend,
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = False   # v2 真源蒸馏（v1 placeholder 废止）
    record["dataset_meta"] = man["sources"]
    record["metrics"] = {
        "rerank_ndcg5_rrf_only": round(ranker_ev["ndcg_base"], 4),
        "rerank_ndcg5": round(ranker_ev["ndcg_rerank"], 4),
        "rerank_ndcg5_lift": round(lift, 4) if lift is not None else None,
        "decide_precision_conflict": d_per["conflict"]["precision"],
        "decide_precision_merge": d_per["merge"]["precision"],
        "decide_precision_keep": d_per["keep"]["precision"],
        "ranker_weight_bytes": r_bytes,
        "decider_weight_bytes": d_bytes,
    }
    record["criteria"] = criteria
    record["tier_table"] = tier_table
    record["ranker_rows"] = ranker_ev["rows"]
    # 题型分解（诚实方差面：真实分布上逐型有涨有跌，不在聚合数里藏跌档）
    by_type: dict[str, list] = {}
    for r in ranker_ev["rows"]:
        by_type.setdefault(r["qtype"], []).append(r)
    record["ranker_by_type"] = {
        t: {"queries": len(rs),
            "ndcg_base": round(sum(r["ndcg_base"] for r in rs) / len(rs), 4),
            "ndcg_rerank": round(sum(r["ndcg_rerank"] for r in rs) / len(rs),
                                 4)}
        for t, rs in sorted(by_type.items())}
    record["decide_per_class"] = d_per
    record["limit"] = limit
    record["platform"] = {
        "system": sys.platform, "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "model-tiers")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """三档对照表 → markdown（人工可读档；None 记 '-'，不编 0）。"""
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    lines = ["| tier | status | 判据 | 值 | 阈值 | 判 |",
             "|---|---|---|---|---|---|"]
    c = record["criteria"]
    lines.append("| rerank | measured | heldout nDCG@5 对 RRF-only 相对 lift "
                 "| %s | ≥%.2f | %s |"
                 % (fmt(c["rerank_lift"]), c["rerank_lift_threshold"],
                    "✓" if c["rerank_lift_pass"] else "✗"))
    for cls in ("conflict", "merge", "keep"):
        lines.append("| decide | measured | %s 精确率 | %s | ≥%.2f | %s |"
                     % (cls, fmt(c["decide_precision"].get(cls)),
                        c["decide_precision_threshold"],
                        "✓" if c["decide_precision_pass"] else "✗"))
    lines.append("| rerank | measured | 权重字节数 ≤1MB | %d | ≤%d | %s |"
                 % (c["ranker_weight_bytes"], c["ranker_weight_cap"],
                    "✓" if c["ranker_cap_pass"] else "✗"))
    lines.append("| decide | measured | 权重字节数 ≤5MB | %d | ≤%d | %s |"
                 % (c["decider_weight_bytes"], c["decider_weight_cap"],
                    "✓" if c["decider_cap_pass"] else "✗"))
    lines.append("| - | - | 权重在仓 ∧ 复训逐字节一致 | - | - | %s |"
                 % ("✓" if c["weights_present_pass"]
                    and c["retrain_bytes_identical_pass"] else "✗"))
    lines.append("| embed | deferred | 摄取率（M7-G4-1 接线后补列） | - | - |"
                 " 留账 |")
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换：d 下 receipts-<prefix>-*.json 按 mtime 只留最近 keep 份
    （tools/eval.py:208-225 同款口径——tools 非 package、跨目录单源 import
    不成立，执行体以口径注释对账，改动必须同步；glob 收窄到本套件前缀，
    只碰回执工件）。"""
    files = sorted(d.glob("receipts-%s-*.json" % prefix),
                   key=lambda p: p.stat().st_mtime)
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
        description="记忆生态 · ㉛ 三档对照表 eval（rerank ≤1MB + decide "
                    "≤5MB；M7-G4-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约"
                         "校验的回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验 heldout 切片（rerank 查询数/decide 每类"
                         "候选对数；缺省=None=全量，正式口径）")
    ap.add_argument("--force", action="store_true",
                    help="冻结对账不过时允许就地重冻结 training/data/（缺省"
                         "拒跑——评测面对仓内语料零副作用，评审必改 2026-11-24）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-model-tiers-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=RUN_BASE / "sandbox", out_dir=out_dir, limit=a.limit,
                     force=a.force)
    except (RuntimeError, ValueError) as exc:   # 冻结失账/权重脱锚/契约违约
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    print("㉛ 三档对照表（%s · 冻结数据 %s）" % (record["dataset_version"],
                                               record["dataset_sha256"][:12]))
    print(render_markdown(record))
    c = record["criteria"]
    print("  判据（%s）：%s" % (c["version"],
                               "PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP, "model-tiers")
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
