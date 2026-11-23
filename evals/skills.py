#!/usr/bin/env python3
"""evals.skills —— ⑬ 程序性记忆（技能/工作流复用）· 蒸馏 P/R + 任务重放 eval
（M7-G1-1）。蓝图 §4 ⑬（行 437-447）/ 上限表·⑬；registry ⑬ 命令 =
``python tools/eval.py --suite skills``（本套件经 M7-G1-1 授权自注册进
tools/eval.py._EXTERNAL_SUITE_MODULES，授权出处 dwfq-83f5e66e-1）。

验收口径（挂上限表 ⑬ 判据，上一轮反馈钉定）：

    冻结语料蒸馏 P/R + 任务重放 token −30% / 成功率 +10pp（内部口径标注）。

**语料 v1（冻结）**：``evals/corpora/skills/``（recipe-version v2，构造规则见
该目录 ``recipe.md``）——**真实 dsh 桌面 v4 会话日志切片**（recipe_spec §4
「不得手工虚构工具序列」的正面落实；2026-11-23 用户裁决按验收口径重做，弃用
前两版的模块字面量虚构语料——虚构序列测的是字符串匹配不是蒸馏）。冻结三条件
（freeze_protocol §1）：目录齐备 + manifest `status=frozen`（逐文件 sha256 +
族级 corpus_sha256）+ ``python evals/freeze.py --check`` 绿。本套件消费前先
**内嵌复算冻结对账**（manifest 逐文件 sha 重算，漂移即 fail-fast）——试跑态
或漂移语料上一律拒出数。语料形状：

  · 真值技能 ×2（truth.json 标签同目录冻结，R4）：T1 资料检索
    `web_search→web_fetch`（全库复现最高的检索主形，6 occurrence / 4 会话，
    含 1 真实失败步）；T2 技能引导检索 `skill→web_search→web_fetch`（调研域
    3 occurrence / 3 会话，含 1 真实失败步）；
  · 负样本段 ×2（一次性 job 收尾，support=2<3 压不出簇——P 分母压力面）；
  · 否决候选 ×1（V2：环境步内插的检索环变体，步骤含 T1 连续子列 → 版本化
    探针 + 人审否决面）；负查询 ×1（零召回面）。

**蒸馏 P/R 口径**：proposal 与真值的匹配 = 规范 op 序列**精确相等**（无模糊
面）；precision = 命中真值的提案 / 全部提案，recall = 命中真值 / 2。判据
P ≥0.80 / R ≥0.75（机制在真实语料上的余量即回归护栏）。

**任务重放（内部口径 harness，合成替身——零 LLM，非真模型会话重放；蓝图⑬
同款「公开层接入前超越主张挂起」）**：每真值技能一条冻结重放任务（truth.json
replay_tasks，查询共享任务干、措辞为新任务），
  · baseline（无技能从零重放）= 冻结切片里该 occurrence 从任务陈述行到工序
    回执收口的**全事件 I/O 字符账**（探索噪声 + 工作流 + 失败重试——技能要省
    的就是这部分）取均值；成功率 = 工序步历史非失败占比（0.667-0.75，真实
    isError）；
  · skill 引导 = 召回命中（字段池化分 top1 = 该技能，similarity 单源打分）
    后按 skill md 执行：成本 = skill md 实际字节数（一次性载入）+ 工序步
    历史 I/O 均值；成功 = 校验后验通过（verify_ratio 过阀）计 1.0；召回未
    命中如实回退 baseline（不送分）；
  · token 口径：**字符代理**（tool I/O 字符 + skill md 字节；不建会话历史
    累计模型——那是答题模型侧变量，本 harness 不冒充）。判据 reduction ≥0.30
    且成功率 Δ ≥ +10pp。
数字全部由机制在冻结语料上实测产出（召回质量、skill md 实际字节、校验阀、
真实失败步直接进成本与成功账），无一处硬编码结果。

**机制断言（criteria 机制行，与 P/R/重放同账）**：review inbox 人审语义
（approve=procedural 投影走门① 投递管线 ∧ reject=留档零投影 ∧ 已裁决改判
拒绝）；触发边界（召回面含真值任务域词）；重复蒸馏幂等（同 fp 零新文件）；
版本化（v2 草案 supersedes T1 + 扩形包含）；pending 不进召回面 + 负查询零
召回 + 负样本不成簇；空源蒸馏 ok 零提案。

红线（同 evals/dedup / tools/eval.py）：既有 .eco 根拒绝；commit fail-fast；
receipts 契约单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP。
**limit 不消费**：语料=冻结切片小集，无切片语义——limit 非 None 显式
ValueError（不假装修剪），正式口径恒跑全量。
"""
from __future__ import annotations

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
from memory_ecology import (  # noqa: E402
    paths, retrieve, root as rootmod, similarity, skills)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（2026-11-23 三轮评审必改，evals/curriculum.py main /
# tools/eval.py._ENV_ROOT_KEYS 同款）：dev 直跑 `python evals/skills.py`（或
# 编程直调 run()）时宿主 MEMORY_ECOLOGY_* 旗标会把相似度/检索带位拖出实测
# 标定档 → recall 带位漂 → 判据口径漂。run() 启动即摘（官方分发路在
# tools/eval.py 已摘，此处幂等；会话源显式传参，不读缺省宿主源）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

CORPUS_DIR = HERE / "corpora" / "skills"

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "skills-distill-pr-replay/2"
# 语料版本锚：v2 已冻结（freeze_protocol §1 三条件满足，manifest status=
# frozen）——/2 是判据版本，语料自身的版本在 manifest recipe_version。
# 冻结自描述矛盾修正（2026-11-23 第2次评审必改）：truth.json 原登记 4
# occurrence 与蒸馏面实测 6 矛盾——v1 truth 漏登记 session-2887/session-4109
# 里两个「探索带之后仍在同任务域的裸检索」出现位（机制面把它们认领进 T1 簇），
# v2 按实测补齐并修 rubric 失败步指向（occ#1=session-4044，非 occ#4）。
CORPUS_VERSION = "skills-frozen/2"
TH_PRECISION = 0.80                       # 蒸馏精确率下限
TH_RECALL = 0.75                          # 蒸馏召回率下限
TH_TOKEN_REDUCTION = 0.30                 # 重放 token（字符代理）降幅下限
TH_SUCCESS_PP = 10.0                      # 成功率增量下限（百分点）
VERIFY_SAMPLE_NOTE = "校验后验=末步无 is_error 且跨度内无显式失败块（skills.py render_body）"
REVIEWER = "评审席"                        # 人审替身（review inbox 语义断言面）
REVIEW_NOTE = "语料回归审（M7-G1-1 eval）"
REJECT_NOTE = "检索环的继续圈非新工序（真值否决面）"


def _verify_frozen() -> tuple[str, dict]:
    """消费前内嵌复算冻结对账（freeze_protocol §1 的套件侧机器判据）：
    manifest ⑬ 行 status=frozen + 逐文件 sha256 重算对账。试跑态/漂移一律
    RuntimeError（拒出数——协议 §0：pending 出 receipts 宣称达成才是过错）。"""
    manifest_path = HERE / "corpora" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = manifest.get("families", {}).get("skills")
    if not entry or entry.get("status") != "frozen":
        raise RuntimeError(
            "skills 语料未冻结（manifest status=%r）——协议 §0：试跑态不出数"
            % (entry or {}).get("status"))
    for f in entry.get("files", []):
        p = HERE / "corpora" / "skills" / f["path"]
        blob = p.read_bytes()
        if hashlib.sha256(blob).hexdigest() != f["sha256"] or \
                len(blob) != f["bytes"]:
            raise RuntimeError("冻结语料漂移（--check 口径）：%s——变更必 bump "
                               "recipe-version 重出 manifest" % f["path"])
    truth = json.loads((CORPUS_DIR / "truth.json").read_text(encoding="utf-8"))
    if truth.get("truth_version") != CORPUS_VERSION:
        raise RuntimeError("truth.json 版本 %r ≠ 判据锚 %r"
                           % (truth.get("truth_version"), CORPUS_VERSION))
    return entry["corpus_sha256"], truth


def _window_io(lines: list[str], lo: int, flow_hi: int) -> list[dict]:
    """[lo..] 行窗事件账：从 lo 起，直到 flow 界内（call 行 ≤ flow_hi）全部
    tool/call 的回执收口为止（上限 flow_hi+15 行——真实日志回执与后续 call
    交错，不收口则 I/O 账漏回执、ok 缺证）。事件 = (name, ic, rc, ok, line)。"""
    events: list[dict] = []
    pending: dict[str, int] = {}
    orphan: list[int] = []
    end = min(flow_hi + 15, len(lines) - 1)
    for i in range(lo, end + 1):
        ln = lines[i]
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        t = obj.get("type")
        data = obj.get("data")
        if not isinstance(data, dict):
            continue
        if t == "tool/call":
            args = data.get("arguments")
            events.append({"name": str(data.get("name") or ""),
                           "ic": len(args) if isinstance(args, str) else 0,
                           "rc": 0, "ok": None, "line": i})
            cid = data.get("callId")
            if cid:
                pending[str(cid)] = len(events) - 1
            else:
                orphan.append(len(events) - 1)
        elif t == "tool/result":
            msg = data.get("message") or {}
            cid = msg.get("toolCallId") if isinstance(msg, dict) else None
            text = ""
            for b in (msg.get("content") or []):
                if isinstance(b, dict):
                    text += b.get("text") or ""
            idx = pending.pop(str(cid), None) if cid else None
            if idx is None and orphan:
                idx = orphan.pop(0)
            if idx is not None:
                events[idx]["rc"] = len(text)
                events[idx]["ok"] = not msg.get("isError", False)
        if i >= flow_hi and not pending and not orphan:
            break
    return events


def _occurrence_account(corpus: Path, occ: dict) -> dict:
    """单 occurrence 冻结账（与语料渲染同源 truth.json 行位，无第二口径）：
    baseline = 任务陈述行→工序回执收口的全事件 I/O；failed/flow_chars 只对
    工序步（call 行 ∈ [flow_line0..flow_line1]）计——探索步的失败不冒充工序
    失败（skills.render_body 校验账同口径）。"""
    sp = corpus / "sessions" / "main" / occ["slice"]
    lines = sp.read_text(encoding="utf-8").splitlines()
    evs = _window_io(lines, occ["task_line_in_slice"],
                     occ["flow_line1_in_slice"])
    flow = [e for e in evs
            if occ["flow_line0_in_slice"] <= e["line"] <= occ["flow_line1_in_slice"]]
    return {"baseline": sum(e["ic"] + e["rc"] for e in evs),
            "failed": any(e["ok"] is False for e in flow),
            "flow_chars": sum(e["ic"] + e["rc"] for e in flow)}


def _skill_baseline(corpus: Path, sk: dict) -> dict:
    """真值技能的 baseline 账（occurrence 冻结账取均值；recipe §1 窗口规则）。"""
    rows = [_occurrence_account(corpus, o) for o in sk["occurrences"]]
    n = len(rows)
    return {"baseline_chars": round(sum(r["baseline"] for r in rows) / n, 1),
            "baseline_success": round(1.0 - sum(1 for r in rows if r["failed"])
                                      / n, 4),
            "flow_chars": round(sum(r["flow_chars"] for r in rows) / n, 1),
            "occurrences": n}


# ── 主跑（判据账在 criteria；P/R 与重放表在 rate_table 侧位）───────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑬ 蒸馏 P/R + 任务重放 eval 的编程入口（分发契约同 evals.dedup.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/distill/review 是就地
      写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-skills-<stamp>.json）。
    - ``limit``：**不消费**（冻结切片小集无切片语义）——非 None 显式
      ValueError，不假装修剪。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（名单注：口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/distill/"
                           "review（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件语料=冻结切片小集，无 limit 切片语义；正式口径"
                         "恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    corpus_sha, truth = _verify_frozen()    # 试跑态/漂移语料拒出数（fail-fast）

    main_root = rootmod.init_root(root / "main")
    main_dir = CORPUS_DIR / "sessions" / "main"
    variants_dir = CORPUS_DIR / "sessions" / "variants"

    # ── 1) 蒸馏一班（主批切片）→ P/R ───────────────────────────────────
    d1 = skills.distill(main_root, sessions=main_dir)
    if not d1.get("ok"):
        raise RuntimeError("蒸馏一班失败：%s" % d1)
    truth_skills = {s["id"]: s for s in truth["skills"]}
    truth_steps = {tid: s["steps"] for tid, s in truth_skills.items()}
    proposed: dict[str, list[str]] = {}
    for w in d1["written"]:
        sk = skills.load_skill(main_root, w["id"])
        proposed[w["id"]] = [s for s in str(sk.get("steps") or "").split(",")
                             if s]          # fm steps 位=逗号连存（skills.py 惯例）
    matched_tpl = {}
    for sid, steps in proposed.items():
        for tid, ops in truth_steps.items():
            if steps == ops and tid not in matched_tpl.values():
                matched_tpl[sid] = tid
                break
    precision = (len(matched_tpl) / len(proposed)) if proposed else None
    recall_rate = len(set(matched_tpl.values())) / len(truth_steps)

    # ── 2) 空源探针（机制行：空源蒸馏 ok 零提案）──────────────────────
    empty_dir = root / "corpus" / "empty"
    empty_dir.mkdir(parents=True, exist_ok=True)
    d_empty = skills.distill(main_root, sessions=empty_dir)
    empty_pass = bool(d_empty.get("ok")) and not d_empty.get("written") \
        and not d_empty.get("clusters")

    # ── 3) 人审（review inbox 语义）+ 触发边界 + 召回 + 任务重放 ───────
    review_rows = []
    tpl_skill: dict[str, str] = {}
    for sid, tid in sorted(matched_tpl.items()):
        rv = skills.review(main_root, sid, "approve", reviewer=REVIEWER,
                           note=REVIEW_NOTE)
        proj_ok = bool((rv.get("projected") or {}).get("ok"))
        # 触发边界断言：md 召回面（title+trigger+example，recall 实际取分面）
        # 与真值任务域共享 ≥1 检索词——边界收在任务域上，不是空转提案
        sk = skills.load_skill(main_root, sid)
        face = " ".join([str(sk.get("title") or ""), str(sk.get("trigger") or ""),
                         str(sk.get("example") or "")])
        face_terms = set(retrieve.terms(face))
        dom_terms = set().union(*(set(retrieve.terms(t))
                                  for t in truth_skills[tid]["trigger_terms"]))
        trigger_ok = bool(face_terms & dom_terms)
        review_rows.append({"id": sid, "template": tid,
                            "decision": "approve", "ok": rv.get("ok"),
                            "projected_ok": proj_ok, "trigger_boundary": trigger_ok})
        if rv.get("ok") and proj_ok:
            tpl_skill[tid] = sid
    review_pass = (len(review_rows) == len(matched_tpl) == len(tpl_skill)
                   and all(r["projected_ok"] and r["trigger_boundary"]
                           for r in review_rows))

    replay_rows = []
    reds, sdeltas = [], []
    recall_pass = True
    for task in truth["replay_tasks"]:
        tid = task["skill"]
        base = _skill_baseline(CORPUS_DIR, truth_skills[tid])
        hits = skills.recall(main_root, task["query"], k=skills.RECALL_TOP + 1)
        want = tpl_skill.get(task["expect_top1"])
        hit = bool(hits) and hits[0]["id"] == want
        recall_pass = recall_pass and hit
        if hit:
            sk = skills.load_skill(main_root, hits[0]["id"])
            md_bytes = Path(sk["file"]).stat().st_size
            guided_chars = md_bytes + base["flow_chars"]
            guided_succ = 1.0 if skills._fm_float(sk.get("verify_ratio"), 0.0) \
                >= skills.VERIFY_MIN_RATIO else base["baseline_success"]
        else:
            md_bytes = None
            guided_chars = base["baseline_chars"]            # 未召回=回退，不送分
            guided_succ = base["baseline_success"]
        red = (base["baseline_chars"] - guided_chars) / base["baseline_chars"]
        sdelta = guided_succ - base["baseline_success"]
        reds.append(red)
        sdeltas.append(sdelta)
        replay_rows.append({"task": task["id"], "template": tid,
                            "recall_hit": hit,
                            "recall_score": (hits[0]["score"] if hits else None),
                            "baseline_chars": base["baseline_chars"],
                            "baseline_success": base["baseline_success"],
                            "guided_chars": round(guided_chars, 1),
                            "guided_success": guided_succ,
                            "md_bytes": md_bytes,
                            "reduction": round(red, 4),
                            "success_delta_pp": round(sdelta * 100, 2)})
    token_reduction = sum(reds) / len(reds)
    success_pp = sum(sdeltas) / len(sdeltas) * 100.0

    # ── 4) 否决探针批：版本化 + pending 不召回 + reject/改判语义 ────────
    d2 = skills.distill(main_root, sessions=variants_dir)
    v_written = [w for w in d2.get("written", [])]
    v_id = v_written[0]["id"] if v_written else None
    v_fm = skills.load_skill(main_root, v_id) if v_id else {}
    t1_sid = tpl_skill.get("T1")
    v_steps = [s for s in str(v_fm.get("steps") or "").split(",") if s]
    v_contain = any(v_steps[i:i + len(truth_steps["T1"])] == truth_steps["T1"]
                    for i in range(len(v_steps) - len(truth_steps["T1"]) + 1)) \
        if v_steps and t1_sid else False
    versioning_pass = bool(v_id and v_fm.get("supersedes") == t1_sid
                           and str(v_fm.get("version")) == "2" and v_contain)
    # pending 不进召回面（人审生效点=recall 的判据面；此刻 v2 仍 pending）
    pending_not_recallable = bool(v_id) and not any(
        h["id"] == v_id for h in skills.recall(main_root,
                                               truth["replay_tasks"][0]["query"]))
    v_reject = skills.review(main_root, v_id, "reject", reviewer=REVIEWER,
                             note=REJECT_NOTE) if v_id else {}
    reject_pass = bool(v_reject.get("ok")) and "projected" not in v_reject \
        and skills.load_skill(main_root, v_id).get("status") == "rejected"
    re_review = skills.review(main_root, v_id, "approve",
                              reviewer=REVIEWER) if v_id else {}
    re_review_pass = not re_review.get("ok") \
        and re_review.get("error") == "not-pending"
    neg_recall_pass = skills.recall(main_root, truth["negative_query"]) == []

    # ── 5) 幂等 + 负样本不成簇 ─────────────────────────────────────────
    # 文件计数走 skills.skill_dir 单源（2026-11-23 第2次评审必改③）：手拼
    # (root/'main'/'.eco'/'skills') 路径曾与真相源布局耦合——布局变则断言
    # 静默恒真（数错目录照样数 0=0）。
    def _skill_file_count() -> int:
        return len(list(skills.skill_dir(main_root).glob("skill-*.md")))
    n_before = _skill_file_count()
    d3 = skills.distill(main_root, sessions=main_dir)
    n_after = _skill_file_count()
    idempotent_pass = bool(d3.get("ok")) and not d3.get("written") \
        and n_after == n_before
    neg_steps = next(r["steps"] for r in truth["rejectable"]
                     if r["id"] == "NEG")
    neg_cluster_pass = not any(steps == neg_steps for steps in proposed.values())

    # ── 判据（挂上限表 ⑬ 判据：蒸馏 P/R + token −30%/+10pp，内部口径）──
    criteria = {
        "version": CRITERIA_VERSION,
        "distill_precision": precision,
        "distill_precision_threshold": TH_PRECISION,
        "distill_precision_pass": precision is not None
                                  and precision >= TH_PRECISION,
        "distill_recall": recall_rate,
        "distill_recall_threshold": TH_RECALL,
        "distill_recall_pass": recall_rate is not None
                               and recall_rate >= TH_RECALL,
        "token_reduction": round(token_reduction, 4),
        "token_reduction_threshold": TH_TOKEN_REDUCTION,
        "token_reduction_pass": token_reduction >= TH_TOKEN_REDUCTION,
        "success_delta_pp": round(success_pp, 2),
        "success_delta_pp_threshold": TH_SUCCESS_PP,
        "success_delta_pp_pass": success_pp >= TH_SUCCESS_PP,
        "review_pass": review_pass,
        "recall_pass": recall_pass,
        "empty_mine_pass": empty_pass,
        "versioning_pass": versioning_pass,
        "pending_not_recallable_pass": pending_not_recallable,
        "reject_pass": reject_pass,
        "re_review_refused_pass": re_review_pass,
        "negative_query_pass": neg_recall_pass,
        "negative_segment_pass": neg_cluster_pass,
        "idempotent_pass": idempotent_pass,
        "internal_caliber": {
            "replay_harness": "合成替身（零 LLM；成本=tool I/O 字符+skill md "
                              "字节的字符代理 token 账），非真模型会话重放",
            "supersede_claim": "公开层接入前超越主张挂起（蓝图⑬ 同⑱条款）",
            "corpus_state": "冻结 v1（freeze_protocol §1 三条件满足：目录齐备+"
                            "manifest status=frozen+--check 绿；本回执内嵌复算"
                            "逐文件 sha 对账通过）——出数据此挂上限表⑬判据，"
                            "超越主张仍按挂起条款",
            "review_reviewer": REVIEWER + "（人审替身，语义断言面）",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "⑬ 技能蒸馏闭环口径（M7-G1-1，%s；语料 %s corpus_sha=%s）：机制层 src/"
        "memory_ecology/skills.py（挖掘=measure.extract_tool_trace 流式解析扩为"
        "挖掘源（dsh v4 tool/call|tool_result 信封+content 块形双认）→ 连续窗口"
        "聚类（support≥%d 且跨会话，极大化贪心+边界修剪+出现位认领分区）→ skill "
        "md（触发边界/步骤/校验，.eco/skills/ FS 真相源）→ 召回（similarity 单源"
        "分字段池化，approved 面）→ review inbox 人审（approve=procedural 投影走"
        "门① 投递管线，reject=留档零删除）。语料=真实 dsh v4 会话日志切片 v1 "
        "（recipe 公开、真值标签同目录冻结、负样本与重放任务一并冻结——不虚构"
        "工具序列）：真值技能 T1 资料检索/T2 技能引导检索 ×2+否决候选（环境步内"
        "插检索环）+一次性负样本 ×2+负查询。判据：蒸馏 P≥%.2f/R≥%.2f（proposal"
        "↔真值=规范 op 序列精确相等）；任务重放 token（字符代理：tool I/O+skill "
        "md 字节）降幅 ≥%.0f%%、成功率 Δ≥+%.0fpp——内部口径 harness（合成替身，"
        "零 LLM，非真模型会话重放；baseline=冻结切片任务起点→工序收口的全事件"
        "I/O 账，成功率=工序步真实 isError 后验），公开层接入前超越主张挂起"
        "（蓝图⑬ 同⑱条款）。机制断言：人审投影/拒审留档/改判拒绝/幂等/版本化 "
        "supersedes/pending 不进召回面/负查询零召回/负样本不成簇/空源 ok/触发"
        "边界含真值域词。limit 不消费（无切片语义）。合成替身口径："
        "dataset_placeholder=true + answering_model_placeholder=true。"
        % (CRITERIA_VERSION, CORPUS_VERSION, corpus_sha[:12], skills.MIN_SUPPORT,
           TH_PRECISION, TH_RECALL, TH_TOKEN_REDUCTION * 100, TH_SUCCESS_PP))

    record = harness_judge.base_record(
        suite="skills", dataset="skills", dataset_version=CORPUS_VERSION,
        dataset_sha=corpus_sha,
        mode="skills:%s" % similarity.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结合成重放替身口径
    record["metrics"] = {
        "distill_precision": precision,
        "distill_recall": recall_rate,
        "token_reduction": round(token_reduction, 4),
        "success_delta_pp": round(success_pp, 2),
    }
    record["criteria"] = criteria
    record["distill"] = {"first_pass": d1, "variant_pass": d2,
                         "idempotent_pass_report": d3,
                         "matched": {sid: tpl for sid, tpl in matched_tpl.items()}}
    record["review_rows"] = review_rows
    record["replay_table"] = replay_rows
    record["mechanism"] = {
        "empty_mine_pass": empty_pass, "versioning_pass": versioning_pass,
        "reject_pass": reject_pass, "re_review_refused_pass": re_review_pass,
        "pending_not_recallable_pass": pending_not_recallable,
        "negative_query_pass": neg_recall_pass,
        "negative_segment_pass": neg_cluster_pass,
        "idempotent_pass": idempotent_pass,
    }
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "skills")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """replay 表 → markdown（人工可读档；None 记 '-'，不编 0——
    evals.dream_delta.render_markdown 同款纪律）。"""
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    lines = ["| task | template | 召回 | baseline 字符 | guided 字符 |"
             " 降幅 | Δ成功 pp |",
             "|---|---|---|---|---|---|---|"]
    for r in record["replay_table"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            r["task"], r["template"],
            ("hit " + str(r["recall_score"])) if r["recall_hit"] else "miss",
            fmt(r["baseline_chars"]), fmt(r["guided_chars"]),
            fmt(r["reduction"]), fmt(r["success_delta_pp"])))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/dedup.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/skills.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-skills-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
