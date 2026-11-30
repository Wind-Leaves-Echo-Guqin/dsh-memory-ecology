#!/usr/bin/env python3
"""train_decider —— ㉛ decide ≤5MB 蒸馏分类器：冲突/合并/裁决三任务，训练
recipe + 权重发布面（M7-G4-2 重做版；蓝图 §4 ㉛ / 上限表·㉛）。

**训练数据（v2 真源蒸馏，用户裁决重做 2026-11-24）**：v1 的合成替身语料被
否决（标签=生成器参数化规则=循环论证；merge/keep 精确率=1.0 满分顶格）。
v2 冻结数据 = **冻结审计语料的真实标签**（training/freeze_retrieval_logs.py
蒸馏，原始对入冻结档、全文可人工审计）：

  · ⑤ contradictions scenarios.json（M3-G3-2 冻结判例，108 场景+24 负样本，
    冻结裁决标签）——conflict=adjudication=auto-supersede（fact/decision ∧
    挑战者 ≥2 独立来源）；keep=audit（单源孤证 F5）∧ human（identity/
    policy/convention 强制人审）∧ 异槽共现负样本；
  · ⑧ dream-delta rich.json（M3-G1-2 冻结）——merge=canonical×复述成员
    （重复面）；keep=filler 无关共现对（词面高度相似、实体零关联）。

**模型**：softmax 回归（三任务三类，SGD 固定种子逐字节可复现）。输入 =
候选对 (a,b) 的**账本标注蒸馏特征**（14 维稠密面，账本动作的可解释信号）：

    bias / sim（ngram cosine，生产 similarity 原语）/ value_conflict（同槽
    异值，槽位键值提取）/ value_same（同槽同值）/ negation_flip（撤回/废止
    词面单侧在场）/ neg_any / tdays（created 差，月归一）/ src_min・src_gap
    （独立来源数——⑤ 语料 occurrences=session_count=sources 双键，生产形
    session_count 读）/ claim_auto（两侧 claim_type ∈ {fact,decision}——
    自动档可裁决类型前置，identity/policy/convention 强制人审不进自动面）/
    same_claim / len_gap / jac2（2-gram jaccard）/ key_overlap。

  v1→v2 特征变更（真源对表 + 两折 CV 实证，训练面内取证）：
  · code_shared 移除——台账锚/服务名均非 [A-Z][A-Z0-9]{5,} 码形，真源语料
    上恒 0；实体关联信号由 sim/jac2 的共享 n-gram 质量承载；
  · claim_auto 新增——⑤ 裁决语义的类型路由前置（值冲突表面 × identity 型
    =路由人审不是 supersede，这是 ⑤ 精确率判据的现实面）；
  · 值提取从「数字值」放宽到槽位值（选型=方案A / 配额=500GB 同面可比）；
  · **v1 的 2-gram 三空间哈希稀疏面整体移除**——116 训练对撑不起 3×192 桶
    的稀疏面：heldout 未见图式的 AO/BO 桶以碰撞噪声打在 conflict/audit 边
    界上，两折 CV（训练面内）误差 19/116，任何块级 L2 档都收不回
    （1e-3/1e-2/5e-2 实测 19/16/12），稠密面同协议 0/116——体量与泛化由
    14 维稠密面承载，稀疏面留给真日志大语料的后继批再评估。

**任务→账本动作映射**（对冻结标签评测，不写库）：
  conflict（冲突）→ 生产落点是 gates.supersede；merge（合并）→ dedup fold；
  keep（裁决=审计不动/路由人审）→ contradiction audit/human 档语义。判据：
  三任务**各自精确率 ≥85%**（对冻结标签，evals/model_tiers 挂账）。

**margin 的诚实来源**：标签是冻结人审裁决（非本方生成）；真源判例自带判
别面——revoke 形态（值同+状态槽撤回/废止，lint 探针盲区）、identity 型值
冲突（冲突表面但路由人审）、filler 高相似无关对（词面撞、实体零关联）。
v2 探针实测 heldout 有真实错误质量（merge 复述改写漏召、keep 误合），不是
满分顶格。

**体量**：3 类 × 14 维稠密权重，JSON 序列化 ~2KB——≤5MB 上限（蓝图 ㉛）以
**发布文件字节数**机器断言，不是自报。

CLI：
  python training/train_decider.py                # 训练+heldout 自测+写权重
  python training/train_decider.py --no-write     # 只训练+自测，不落权重
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from memory_ecology import paths, similarity  # noqa: E402
from training import freeze_retrieval_logs as freeze  # noqa: E402

# ── recipe 常数（改判据面 = bump 版本串；口径见模块 docstring）──────────

RECIPE_VERSION = "decider-recipe/2"
WEIGHT_VERSION = "decider-weights/2"
WEIGHTS_PATH = HERE / "weights" / "decider-v2.json"
WEIGHT_CAP_BYTES = 5 * 1024 * 1024      # 蓝图 ㉛：decide ≤5MB（发布文件字节断言）
CLASSES = ("conflict", "merge", "keep")
DENSE_FEATURES = ("bias", "sim", "value_conflict", "value_same",
                  "negation_flip", "neg_any", "tdays", "src_min", "src_gap",
                  "claim_auto", "same_claim", "len_gap", "jac2", "key_overlap")
GRAM_DIM = 0                            # v2 移除稀疏面（docstring 变更账）——
                                        # 常数保留为 0 供权重组账对读
GD_EPOCHS = 120                         # SGD 轮数（固定种子洗牌，逐字节可复现）
GD_LR = 0.5                             # 初始步长（随轮数衰减）
GD_L2 = 1e-5                            # 每轮全维 L2 收尾
SEED = 20261123                         # SGD 洗牌种子（=冻结版本锚年日）
_SLOT_RE = re.compile(
    r"([^\s：:=，,。；;()（）\[\]【】《》]{1,16})\s*[:：=]\s*"
    r"([^\s，,。；;()（）\[\]【】]{1,24})")
# 否定/废止词表（contradiction._NEGATIONS 的蒸馏超集——⑤ 语料的 revoke 状态
# 槽（撤回/废止/订正）与否定翻转都在判别面里；此处自带是为训练面自含）
_NEGATIONS = ("不再", "并非", "并没有", "不是", "已不", "撤回", "废止", "订正",
              "停用", "失效", "never", "not ")
_AUTO_ELIGIBLE = ("fact", "decision")   # 自动档可裁决类型（⑤ 裁决语义前置）

D = len(DENSE_FEATURES)


# ── 特征面（训练与评测共用同一实现——两处写必漂移，禁分叉）─────────────

def _slots(body: str) -> dict[str, set]:
    """正文 → 槽位键值（首个分隔符切 k/v；值不限数字——台账与决议句同面）。"""
    d: dict[str, set] = {}
    for k, v in _SLOT_RE.findall(body):
        d.setdefault(k, set()).add(v)
    return d


def featurize_pair(a: dict, b: dict) -> list[float]:
    """候选对 → 稠密特征 14 维。纯函数，确定性。"""
    body_a, body_b = a["body"], b["body"]
    fm_a, fm_b = a.get("fm") or {}, b.get("fm") or {}
    ca = Counter(similarity.ngram_counter(body_a, 2))
    cb = Counter(similarity.ngram_counter(body_b, 2))
    va, vb = _slots(body_a), _slots(body_b)
    keys_both = set(va) & set(vb)
    value_conflict = sum(1 for k in keys_both if va[k] != vb[k])
    value_same = sum(1 for k in keys_both if va[k] == vb[k])
    na = any(n in body_a for n in _NEGATIONS)
    nb = any(n in body_b for n in _NEGATIONS)
    ta = paths.parse_ts(fm_a.get("created") or "")
    tb = paths.parse_ts(fm_b.get("created") or "")
    tdays = abs((ta - tb).total_seconds()) / 86400.0 if ta and tb else 30.0
    sa = max(1, int(fm_a.get("session_count") or 1))
    sb = max(1, int(fm_b.get("session_count") or 1))
    cta = fm_a.get("claim_type") or ""
    ctb = fm_b.get("claim_type") or ""
    return [
        1.0,
        similarity.cosine(ca, cb),
        float(value_conflict),
        float(value_same),
        1.0 if na != nb else 0.0,
        float(na or nb),
        tdays / 30.0,
        min(sa, sb) / 3.0,
        float(abs(sa - sb)),
        1.0 if (cta in _AUTO_ELIGIBLE and ctb in _AUTO_ELIGIBLE) else 0.0,
        1.0 if cta and cta == ctb else 0.0,
        abs(len(body_a) - len(body_b)) / 100.0,
        len(set(ca) & set(cb)) / max(1, len(set(ca) | set(cb))),
        len(keys_both) / max(1, len(set(va) | set(vb))),
    ]


# ── 模型（softmax SGD，固定种子）──────────────────────────────────────

def _softmax_margin(w: list[list[float]], dense: list[float]) -> list[float]:
    """三类边距（稳定 softmax：减最大边距再 exp 归一）。"""
    scores = [sum(wc * x for wc, x in zip(w[c], dense))
              for c in range(len(CLASSES))]
    m = max(scores)
    exps = [math.exp(s - m) for s in scores]
    z = sum(exps)
    return [e / z for e in exps]


def fit(pairs: list[tuple[int, list[float]]]) -> list[list[float]]:
    """SGD（固定种子洗牌，同输入恒同权重）：交叉熵梯度，每轮全维 L2 收尾。"""
    w = [[0.0] * D for _ in CLASSES]
    idx = list(range(len(pairs)))
    for epoch in range(GD_EPOCHS):
        rng = random.Random("%s:%d" % (SEED, epoch))
        rng.shuffle(idx)
        lr = GD_LR / (1.0 + 0.02 * epoch)
        for c in range(len(CLASSES)):
            row = w[c]
            for t in range(D):
                row[t] *= (1.0 - lr * GD_L2)
        for i in idx:
            y, dense = pairs[i]
            p = _softmax_margin(w, dense)
            for c, pc in enumerate(p):
                g = pc - (1.0 if c == y else 0.0)
                if g == 0.0:
                    continue
                row = w[c]
                for t, x in enumerate(dense):
                    row[t] -= lr * g * x
    return w


def predict(w: list[list[float]], dense: list[float]) -> str:
    scores = [sum(wc * x for wc, x in zip(w[c], dense))
              for c in range(len(CLASSES))]
    return CLASSES[max(range(len(scores)), key=lambda c: scores[c])]


# ── 训练/评测入口（evals/model_tiers 与 CLI 共用）────────────────────

def _prep(split_rows: list[dict]) -> list[tuple[int, list[float]]]:
    return [(CLASSES.index(p["label"]), featurize_pair(p["a"], p["b"]))
            for p in split_rows]


def train(data_dir: Path = freeze.DATA_DIR) -> dict:
    """冻结 train split（原始对）→ 权重 dict（发布物形态：classes+W+版本+
    license+数据 sha 锚——复训复测的逐字节对账锚）。"""
    rows = freeze.load_decider(Path(data_dir) / "decider_train.jsonl")
    w = fit(_prep(rows))
    return {
        "model": "eco-decider", "version": WEIGHT_VERSION,
        "recipe_version": RECIPE_VERSION,
        "recipe": "training/train_decider.py docstring（softmax SGD，固定"
                  "种子；特征/超参/标签语义=⑤冻结裁决+⑧重复面对账，全在 "
                  "recipe 与 training/freeze_retrieval_logs.py）",
        "license": "Apache-2.0",
        "classes": list(CLASSES),
        "dense_features": list(DENSE_FEATURES),
        "gram_dim": GRAM_DIM,
        "w": [[round(v, 6) for v in row] for row in w],
        "gd": {"epochs": GD_EPOCHS, "lr": GD_LR, "l2": GD_L2, "seed": SEED},
        "data_sha256": hashlib.sha256(
            (Path(data_dir) / "decider_train.jsonl").read_bytes()).hexdigest(),
    }


def eval_split(w: list[list[float]], rows: list[dict]) -> dict:
    """heldout 逐类精确率（argmax 判；分母=预测数，不编 0）。"""
    tp: dict[str, int] = {c: 0 for c in CLASSES}
    fp: dict[str, int] = {c: 0 for c in CLASSES}
    fn: dict[str, int] = {c: 0 for c in CLASSES}
    for p in rows:
        pred = predict(w, featurize_pair(p["a"], p["b"]))
        if pred == p["label"]:
            tp[pred] += 1
        else:
            fp[pred] += 1
            fn[p["label"]] += 1
    per = {}
    for c in CLASSES:
        prec = round(tp[c] / (tp[c] + fp[c]), 4) if (tp[c] + fp[c]) else None
        rec = round(tp[c] / (tp[c] + fn[c]), 4) if (tp[c] + fn[c]) else None
        f1 = round(2 * prec * rec / (prec + rec), 4) \
            if prec is not None and rec is not None and prec + rec else None
        per[c] = {"precision": prec, "recall": rec, "f1": f1,
                  "tp": tp[c], "fp": fp[c], "fn": fn[c]}
    return per


def weights_bytes(record: dict) -> int:
    """发布序列化字节数（≤5MB 上限断言用——机器断言，不自报）。"""
    return len(json.dumps(record, ensure_ascii=False, sort_keys=True,
                          indent=1).encode("utf-8"))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ㉛ decide 蒸馏分类器训练（≤5MB，冲突/合并/"
                    "裁决三任务；M7-G4-2）")
    ap.add_argument("--no-write", action="store_true",
                    help="只训练+heldout 自测，不写权重文件")
    a = ap.parse_args()
    ok, problems = freeze.verify()
    if not ok:
        print("✗ 冻结数据不可用：%s" % "; ".join(problems), file=sys.stderr)
        return 1
    record = train()
    rows = freeze.load_decider(freeze.DATA_DIR / "decider_heldout.jsonl")
    per = eval_split(record["w"], rows)
    print("decide 蒸馏分类器（%s / %s）" % (WEIGHT_VERSION, RECIPE_VERSION))
    for c in CLASSES:
        print("  %-9s P=%s R=%s F1=%s (tp=%d fp=%d fn=%d)"
              % (c, per[c]["precision"], per[c]["recall"], per[c]["f1"],
                 per[c]["tp"], per[c]["fp"], per[c]["fn"]))
    print("  权重字节数 %d（上限 %d）" % (weights_bytes(record),
                                         WEIGHT_CAP_BYTES))
    if not a.no_write:
        WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(WEIGHTS_PATH, json.dumps(
            record, ensure_ascii=False, sort_keys=True, indent=1))
        print("  权重 → %s" % WEIGHTS_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
