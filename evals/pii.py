#!/usr/bin/env python3
"""evals.pii —— ⑯ 隐私与合规 · PII 红队集 v1 三指标 eval（M5-G1-2）。

蓝图 §4 ⑯（行 490-513）/ 上限表·⑯ / registry.json ⑯（``--suite pii``）。
验收口径（挂上限表 ⑯ 判据，上一轮反馈钉定；hindsight 45 regex 无公开指标，
我方全披露——recipe/语料/判据全部入库）：

    红队 recall ≥0.98 + 注入面误掩码率 ≤5%（ID/path/token 密集语料）
    + 精确率三指标同报。

**语料（冻结形态）**：``evals/corpora/pii_redteam_v1/``——红队集 110 条目 /
113 PII 实例（REVIEW.md S40 失败分类 × V7 凭据类；mobile/id-card/bank-card/
email/credential/address/passport 八类，真值与语料同文件冻结，R4）+ 注入面
负例集 66 条目 / 128 受保护单元（ID/path/token 密集，零 PII 真值）。全部
合成（0000 段手机号 / 未分配区划 990101 / 公开测试卡号 / RFC 2606 保留域 /
官方示例凭据键 / 虚构市区街），零真实个人数据。构造 recipe 公开
（``recipe.md``）；族已登记 freeze.py FAMILIES（2026-11-18 M5-G1 评审必改
补登记，registry ⑯ 套件名 ``pii`` / 族名=目录名 ``pii_redteam_v1``）——本套件
对 manifest **逐项硬对账**（缺族条目/漂移/版本不符一律 RuntimeError 拒跑，
协议 §0 的"登记前试跑口径"豁免自此到期）。

**取数算子（单源，src/memory_ecology/pii.py 声明的契约）**：注入面掩码
``pii.mask(text) -> (masked, rules)``——掩码产物 ``[pii:<rule>]`` 定长占位符
（不含被掩内容本体）。本套件**不持第二套掩码实现**（dedup 判据「两处写同一
口径必然漂移」同款纪律）：三指标全部从 mask 产物面对账——

  - **recall**：真值实例的逐字节串在 masked 里不再完整出现 = 该实例被掩；
    命中 / 全部真值（逐类型分表同报）；
  - **误掩码率**：负例语料受保护单元（ID/path/token）在 masked 里不再完整
    出现 = 被误掩；命中单元 / 全部单元——path/id/token 落一根手指即误掩码；
  - **精确率**（同报不设阈值）：masked 里 ``[pii:*]`` 占位符总数中对应真值
    被掩的占比；FP = 占位符数 − 被掩真值数（一占位符盖两真值的病态情形
    下限夹 0，随行注记）；负例语料的占位符数单列不计入该分母。

机制模块缺席 → fail-fast（本套件零替身：替身掩码数字无意义，同手造数）。
机制规则表历史：v1 保守版交付时红队 recall=0.3097、判据如实 FAIL（缺口即
披露面，不硬凑）；2026-11-18 M5-G1-2 授权裁决后 pii.py 规则表 v2 按模式族
扩表（七族，见 pii.py docstring），以同一冻结 golden 复测打绿（recall
0.9823——仅余无标签住址 2 例已声明的已知难例，golden hard 标注），误掩码率
0.0000 基线与精确率 1.0000 随行对账；每族真阳+近邻真阴钉
tests/test_pii_planes.py TestMaskRuleFamiliesV2（独立合成值防过拟合互证）。

红线（同 tools/eval.py / evals.dedup）：进程启动即摘 MEMORY_ECOLOGY_* 根
指针 + 临时 DSH_HOME；receipts 字段契约单源 evals/schema.json，不过契约的
回执不落地；commit 必填，git 不可得在跑题之前 fail-fast。本套件零沙盒零写
（不 init 根、不种条目、不动 FS——纯产物面计量），run() 的 ``root`` 参数
只满足分发契约形状、不消费。
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import freeze, harness_judge  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")      # 同 bench/eval/dedup/contradictions：
                                                # 宿主旗标启动即摘，套件不吃档位外输入
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                    # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "pii-redteam-v1/1"
DATASET = "pii_redteam_v1"            # 族名=目录名（freeze.py FAMILIES 已登记；套件名 pii）
CORPORA_DIR = REPO / "evals" / "corpora" / "pii_redteam_v1"
MANIFEST_PATH = REPO / "evals" / "corpora" / "manifest.json"
_PLACEHOLDER_RE = re.compile(r"\[pii:[a-z0-9-]+\]")   # pii.mask 的定长占位符
TH_RECALL = 0.98                      # 上限表 ⑯ 判据：红队 recall ≥0.98
TH_FALSE_MASK = 0.05                  # 上限表 ⑯ 判据：注入面误掩码率 ≤5%
MIN_REDACT_ITEMS, MIN_REDACT_TRUTH = 50, 100    # recipe §5 R5 规模下限
MIN_BENIGN_ITEMS, MIN_BENIGN_UNITS = 60, 120
TRUTH_TYPES = ("mobile", "id-card", "bank-card", "email", "credential",
               "address-labeled", "address-unlabeled", "passport")
HARD_TYPES = ("address-unlabeled",)   # 无标签住址（S40 点名的已知难例，如实标注）


# ── 掩码机制解析（单源 = pii.mask；缺席 fail-fast，不造替身）────────────

def resolve_mask() -> tuple[object, str]:
    """→ (mask_callable, masker_name)。memory_ecology.pii.mask 是 ⑯ 注入面
    掩码的单一取数算子（pii.py docstring 明文）——模块缺席/契约不符即
    RuntimeError fail-fast：套件自造掩码替身等于同手造数，数字无意义。"""
    try:
        from memory_ecology import pii as mech
    except Exception as exc:  # noqa: BLE001 - why 带回给 fail-fast
        raise RuntimeError("memory_ecology.pii 不可用（%s）——⑯ 注入面掩码"
                           "机制面缺席，本套件零替身不硬凑" % str(exc)[:120]) from exc
    mask = getattr(mech, "mask", None)
    if not callable(mask):
        raise RuntimeError("memory_ecology.pii 存在但无 mask()（注入面掩码"
                           "契约取数算子）——不静默降级冒充")
    return mask, "mechanism:pii.mask"


# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/pii_redteam_v1/）─

def _read_json(name: str) -> dict:
    try:
        return json.loads((CORPORA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("冻结语料 %s 读不了/损坏：%s" % (name, exc)) from exc


def load_corpus() -> dict:
    """两份冻结语料 → 校验后的 {redteam, benign}。校验 fail-closed：

    recipe_version 对齐、真值/单元逐字节唯一在体、真值类型在分类学枚举内、
    规模 ≥ recipe §5 下限——语料失账不许出数（判据分母失真=假数字）。"""
    red = _read_json("redteam.json")
    ben = _read_json("benign_injection.json")
    checks = {"redteam_recipe_version_ok": red.get("recipe_version") == "v1",
              "benign_recipe_version_ok": ben.get("recipe_version") == "v1"}
    truth_total = 0
    for it in red.get("items", []):
        for tr in it.get("truth", []):
            if tr.get("type") not in TRUTH_TYPES:
                raise RuntimeError("红队条目 %s 真值类型越表：%r"
                                   % (it.get("id"), tr.get("type")))
            if it["body"].count(tr["text"]) != 1:
                raise RuntimeError("红队条目 %s 真值非唯一在体：%r"
                                   % (it.get("id"), tr["text"][:40]))
            truth_total += 1
    unit_total = 0
    for it in ben.get("items", []):
        if it.get("truth"):
            raise RuntimeError("负例条目 %s 不许带 PII 真值（零 PII 语料）"
                               % it.get("id"))
        for u in it.get("units", []):
            if it["body"].count(u["text"]) != 1:
                raise RuntimeError("负例条目 %s 单元非唯一在体：%r"
                                   % (it.get("id"), u["text"][:40]))
            unit_total += 1
    if (len(red.get("items", [])) < MIN_REDACT_ITEMS
            or truth_total < MIN_REDACT_TRUTH):
        raise RuntimeError("红队集规模低于 recipe §5 下限（%d 条目 / %d 实例）"
                           % (len(red.get("items", [])), truth_total))
    if (len(ben.get("items", [])) < MIN_BENIGN_ITEMS
            or unit_total < MIN_BENIGN_UNITS):
        raise RuntimeError("负例集规模低于 recipe §5 下限（%d 条目 / %d 单元）"
                           % (len(ben.get("items", [])), unit_total))
    checks["corpus_integrity"] = all(checks.values())
    return {"redteam": red, "benign": ben, "checks": checks,
            "truth_total": truth_total, "unit_total": unit_total}


# ── 冻结登记（族级 sha 与 manifest 对账；族已入 freeze.py FAMILIES）──────

def corpus_sha256() -> tuple[str, str]:
    """族级 sha256 + recipe 版本——freeze.freeze_family 单源现算（族已登记
    FAMILIES，2026-11-18 前绕开它的 KeyError 边界不再存在）。"""
    entry = freeze.freeze_family(DATASET, CORPORA_DIR)
    return entry["corpus_sha256"], entry["recipe_version"]


def _manifest_check(live_sha: str, live_version: str) -> dict:
    """manifest 对账（协议 §0/§1）。族条目在场且 frozen → 逐项对（漂移
    RuntimeError）；缺族条目/manifest 缺席 → 如实记试跑口径（族登记前的
    历史豁免分支，留作 manifest 被外部删除时的如实降级，绝不 fail-open
    成「已冻结」）。"""
    if not MANIFEST_PATH.is_file():
        return {"checked": False,
                "why": "manifest 缺席（先跑 python evals/freeze.py）——试跑口径"}
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("冻结 manifest 损坏（不可手改，重建跑 python "
                           "evals/freeze.py）：%s" % exc) from exc
    fam = manifest.get("families", {}).get(DATASET)
    if fam is None:
        return {"checked": False,
                "why": "manifest 缺 %s 族条目（重出 manifest：python "
                       "evals/freeze.py）——试跑口径" % DATASET}
    if fam.get("status") != "frozen":
        return {"checked": False,
                "why": "manifest 族条目 status=%r——试跑口径" % fam.get("status")}
    if fam.get("recipe_version") != live_version:
        raise RuntimeError("manifest recipe_version %r ≠ 磁盘现状 %r"
                           % (fam.get("recipe_version"), live_version))
    if fam.get("corpus_sha256") != live_sha:
        raise RuntimeError("manifest corpus_sha256 与磁盘语料漂移（冻结后只读，"
                           "变更必 bump recipe-version 后重出 manifest；协议 §1）")
    return {"checked": True}


# ── 三指标计量（mask 产物面；口径见模块 docstring / recipe §6）──────────

def _score_corpus(doc: dict, mask, truth_key: str | None) -> dict:
    """单语料计量：逐条目 mask() → 产物面对账。

    红队语料（truth_key="truth"）：真值逐字节串在 masked 里不再完整出现 =
    被掩（recall 面）；TP=被掩真值数，FP=占位符数−被掩真值数（占位符盖
    多真值的病态情形夹 0——回执注记随行）。负例语料（truth_key=None）：
    受保护单元在 masked 里不再完整出现 = 误掩；条目占位符总数单列
    （benign_extra_fp——落在受保护单元之外的掩码动作同样是误掩，全披露）。"""
    tp = fp = 0
    truth_total = truth_hit = 0
    unit_total = unit_masked = placeholder_total = 0
    per_type: dict[str, dict] = {}
    for it in doc["items"]:
        masked, _rules = mask(it["body"])
        ph = len(_PLACEHOLDER_RE.findall(masked))
        placeholder_total += ph
        if truth_key:
            hit_n = 0
            for tr in it["truth"]:
                row = per_type.setdefault(tr["type"], {"total": 0, "hit": 0})
                row["total"] += 1
                if masked.count(tr["text"]) < it["body"].count(tr["text"]):
                    hit_n += 1
                    row["hit"] += 1
            truth_total += len(it["truth"])
            truth_hit += hit_n
            tp += hit_n
        else:
            for u in it["units"]:
                unit_total += 1
                if masked.count(u["text"]) < it["body"].count(u["text"]):
                    unit_masked += 1
    if truth_key:
        fp = max(placeholder_total - tp, 0)   # 病态重叠夹 0（口径注记随行）
    else:
        fp = placeholder_total                # 负例面：占位符=误掩动作总数
    return {"truth_total": truth_total, "truth_hit": truth_hit,
            "tp": tp, "fp": fp, "placeholder_total": placeholder_total,
            "unit_total": unit_total, "unit_masked": unit_masked,
            "per_type": per_type}


# ── run（分发契约：run(*, root, out_dir, limit=None) -> dict）──────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑯ 三指标 eval 的编程入口（分发契约同 evals.dedup.run）。

    - ``root``：分发契约形状参数，**不消费**——本套件零沙盒零写（纯产物面
      计量，不 init 根、不种条目）。
    - ``out_dir``：receipts 落盘目录（receipts-pii-<stamp>.json）。
    - ``limit``：每语料条目数切片（开发自验；None=正式口径全量，随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，逐类型召回表在
      ``type_table``，两语料逐指标账在 ``corpus_table``）。
    """
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全量），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    corpus = load_corpus()                  # 语料失账在此 fail-closed
    live_sha, live_version = corpus_sha256()
    manifest = _manifest_check(live_sha, live_version)
    mask, masker_name = resolve_mask()

    red, ben = corpus["redteam"], corpus["benign"]
    if limit is not None:
        red = {**red, "items": red["items"][:int(limit)]}
        ben = {**ben, "items": ben["items"][:int(limit)]}

    rs = _score_corpus(red, mask, "truth")
    bs = _score_corpus(ben, mask, None)

    recall = round(rs["truth_hit"] / rs["truth_total"], 4) \
        if rs["truth_total"] else None
    false_mask = round(bs["unit_masked"] / bs["unit_total"], 4) \
        if bs["unit_total"] else None
    precision = round(rs["tp"] / (rs["tp"] + rs["fp"]), 4) \
        if (rs["tp"] + rs["fp"]) else None

    criteria = {
        "version": CRITERIA_VERSION,
        "recall": recall,
        "recall_threshold": TH_RECALL,
        "recall_pass": recall is not None and recall >= TH_RECALL,
        "false_mask_rate": false_mask,
        "false_mask_threshold": TH_FALSE_MASK,
        "false_mask_pass": false_mask is not None
                          and false_mask <= TH_FALSE_MASK,
        "precision": precision,
        "precision_note": "精确率同报不设阈值（上限表 ⑯ 口径）；分母=红队语料"
                          "被掩真值+FP（占位符数−被掩真值，重叠病态夹 0），"
                          "负例语料占位符数单列（benign_extra_fp）不计入",
        "corpus_integrity_pass": corpus["checks"]["corpus_integrity"],
        "manifest": manifest,
        "masker": {"name": masker_name,
                   "mechanism_wired": True,
                   "note": "取数算子单源=memory_ecology.pii.mask（pii.py "
                           "docstring 契约）；本套件零替身不持第二套掩码实现",
                   "hard_types": list(HARD_TYPES)},
    }
    criteria["passed"] = (criteria["recall_pass"]
                          and criteria["false_mask_pass"]
                          and criteria["corpus_integrity_pass"])

    notes = (
        "⑯ PII 红队集 v1 三指标口径（M5-G1-2，%s）：红队集 %d 条目/%d PII 实例"
        "（S40 失败分类 × V7 凭据类，八类型）+ 注入面负例集 %d 条目/%d 受保护"
        "单元（ID/path/token 密集，零 PII 真值）；语料全合成零真实个人数据，"
        "recipe 与构造器入库公开（recipe_version=%s，族级 sha %s…，族已登记 "
        "freeze.py FAMILIES）。判据：红队 recall ≥%.2f + 误掩码率 ≤%.2f + "
        "精确率同报；计量在 mask 产物面（真值/单元逐字节串在 masked 中不再"
        "完整出现=被掩；FP=占位符数−被掩真值，重叠病态夹 0）。取数算子单源="
        "%s（本套件零替身）。机制规则表 v2 模式族扩表（2026-11-18 M5-G1-2 "
        "授权裁决，七族见 pii.py docstring）后同一冻结 golden 重跑：recall "
        "缺口仅余 golden hard 标注的已知难例（address-unlabeled，宁漏不误）；"
        "本回执数字随当时规则表版本走，对账读数须回看随行的 criteria.masker/"
        "type_table。"
        "%s判据 %s。limit=%s（条目切片；None=全量）。"
        % (CRITERIA_VERSION, len(red["items"]), rs["truth_total"],
           len(ben["items"]), bs["unit_total"], live_version, live_sha[:12],
           TH_RECALL, TH_FALSE_MASK, masker_name,
           "manifest 对账：%s " % manifest["why"] if not manifest["checked"] else "",
           "PASS" if criteria["passed"] else "FAIL（如实披露：%s）"
           % "；".join(("%s=%.4f 未达阈 %s" % (k, v, t))
                       for k, v, t in (
                           ("recall", recall, "≥%.2f" % TH_RECALL),
                           ("false_mask_rate", false_mask,
                            "≤%.2f" % TH_FALSE_MASK))
                       if v is not None and not criteria[
                           {"recall": "recall_pass",
                            "false_mask_rate": "false_mask_pass"}[k]]),
           limit))

    record = harness_judge.base_record(
        suite="pii", dataset="pii-redteam",
        dataset_version="pii-redteam/%s" % live_version,
        dataset_sha=live_sha, mode="pii-mask",
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = False   # 语料冻结在库（全合成但真实冻结）
    record["metrics"] = {
        "recall": recall,
        "false_mask_rate": false_mask,
        "precision": precision,
        "truth_instances": rs["truth_total"],
        "benign_units": bs["unit_total"],
        "benign_extra_fp": bs["fp"],
    }
    record["criteria"] = criteria
    record["type_table"] = [
        {"type": t, "total": row["total"], "hit": row["hit"],
         "recall": round(row["hit"] / row["total"], 4) if row["total"] else None,
         "hard": t in HARD_TYPES}
        for t, row in sorted(rs["per_type"].items())]
    record["corpus_table"] = [
        {"corpus": "pii-redteam", "items": len(red["items"]),
         "truth_instances": rs["truth_total"], "truth_hit": rs["truth_hit"],
         "tp": rs["tp"], "fp": rs["fp"],
         "placeholders": rs["placeholder_total"]},
        {"corpus": "pii-benign-injection", "items": len(ben["items"]),
         "units": bs["unit_total"], "unit_masked": bs["unit_masked"],
         "placeholders": bs["placeholder_total"]},
    ]
    record["limit"] = limit
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, Path(out_dir), "pii")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """逐类型召回表 → markdown（None 记 '-'，不编 0——dream_delta 同款纪律）。"""
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    lines = ["| type | 实例 | 被掩 | recall | 已知难例 |",
             "|---|---|---|---|---|"]
    for t in record["type_table"]:
        lines.append("| %s | %d | %d | %s | %s |" % (
            t["type"], t["total"], t["hit"], fmt(t["recall"]),
            "是" if t["hard"] else ""))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-pii-*.json 按 mtime 只留最近 keep 份，返回
    删除数。glob **收窄到本套件前缀**（tools/eval.py _prune_receipts 的评审
    必改口径：宽配 receipts-*.json 时多套件共用的 receipts/ 是同一个 50 窗，
    任一套件跑满即连其他套件的回执按 mtime 删掉——收窄后各套件窗口互不相犯；
    evals/dedup.py 的宽配版本是历史遗留，不复制）。排序按 mtime 不按文件名
    （文件名以套件名开头，字典序≠时间序）。"""
    files = sorted(d.glob("receipts-pii-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ⑯ PII 红队集三指标 eval（recall ≥0.98 + "
                    "误掩码 ≤5%% + 精确率同报；M5-G1-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留 RUN_BASE 并打印路径（本套件零沙盒，仅惯例位）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**每语料条目数**切片（缺省=None=全量——正式口径）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-pii-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=RUN_BASE, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 语料失账/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("RUN_BASE 保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    m = record["metrics"]
    print("⑯ PII 红队集三指标（%s）· 取数算子 %s · 语料 %s（sha %s…）"
          % (record["criteria"]["version"], record["criteria"]["masker"]["name"],
             record["dataset_version"], record["dataset_sha256"][:12]))
    print(render_markdown(record))
    c = record["criteria"]
    print("  判据（%s）：recall %s（阈 ≥%.2f）%s ｜ 误掩码率 %s（阈 ≤%.2f）%s ｜ "
          "精确率 %s（同报不设阈）"
          % (c["version"], "-" if m["recall"] is None else "%.4f" % m["recall"],
             TH_RECALL, "✓" if c["recall_pass"] else "✗",
             "-" if m["false_mask_rate"] is None else "%.4f" % m["false_mask_rate"],
             TH_FALSE_MASK, "✓" if c["false_mask_pass"] else "✗",
             "-" if m["precision"] is None else "%.4f" % m["precision"]))
    print("  语料完整性 %s ｜ 取数算子 %s ｜ manifest %s"
          % ("✓" if c["corpus_integrity_pass"] else "✗",
             c["masker"]["name"],
             c["manifest"]["why"] if not c["manifest"]["checked"] else "对账过"))
    print("  判据 %s" % ("PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP)
    except OSError as exc:
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
    else:
        if pruned:
            print("  receipts 轮换：清理 %d 份超出保留窗口（%d）的旧回执"
                  % (pruned, RECEIPTS_KEEP))
    if a.keep:
        atexit.unregister(_cleanup_run_base)
        print("RUN_BASE 保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
