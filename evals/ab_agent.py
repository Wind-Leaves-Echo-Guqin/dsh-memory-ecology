#!/usr/bin/env python3
"""evals.ab_agent —— 冷/带记忆 A/B runner（M4-G3-2 重做版；蓝图 ⑱ 上限表判据的
可复用 A/B 框架面，对外借力给 ㊻ 效用 A/B 与 ㊺ xafs token 效率）。

重做口径（用户裁决「按验收口径从头再来」；CHANGELOG 归一义务：上一版内嵌任务
构造与自评自分属双源）：冻结判定基准（evals/corpora/tasks_v1/ + 判定脚本
evals/task_continuation.py，M4-G3-1 先行交付）是 ⑱ 的任务集与判定单源，本版
从头重写为**挂冻结基准的 A/B 框架面**——四路单源，本模块零第二实现：

  · 任务集   = evals/corpora/tasks_v1/（经 task_continuation._load_corpus 的
               fail-closed 结构校验取数；构造器/校验/空档守卫全在持有方）；
  · 判定     = task_continuation.judge_hit（current=rank1 / coverage=top-HIT_K
               归位——判定基准 docstring 钉明的唯一执行体，双源必漂移）；
  · token 尺 = inject.TOKEN_CHARS（chars//2，与注入账/机制层同一把尺）；
  · token 面 = 两臂定义同判定基准执行面：冷臂=会话一全量重放
               （task_continuation._replay_text，逐步 cmd+out 原文——「无记忆
               就只能重读一切」的朴素策略）；记忆臂=逐问检索前 TOP_M 条的
               abstract 档载荷按任务并集（inject.derive_tier 单源，渐进披露
               的机制层）——不自建第二套窗口/预算/倍率常数。

于是 A/B runner 的本体只剩**两臂驱动 + 上限表判据账**——这正是可复用给
㊻/㊺ 的框架面。验收口径（上一轮反馈钉定）：≥+15pp ∧ token −30%（内部口径
标注）；A/B 框架对外可复用——挂上限表 ⑱/㊺ 判据（CRITERIA_TABLE）。

═══ 框架面（对外可复用；㊻/㊺ 从这里借力）═══════════════════════════════

  · ``estimate_tokens``      token 计量（inject.TOKEN_CHARS 同一把尺，单源转发）
  · ``run_ab``               通用 A/B 驱动：任务表 × 冷/记忆两臂逐任务跑分
  · ``evaluate_ab``          A/B 结果 → 上限表判据账（按 dim 挂阈值，返回全账）
  · ``CRITERIA_TABLE``       上限表判据注册表：⑱ task-continuation / ㊺ xafs /
                             ㊻ poignancy——阈值与蓝图出处随表入 receipts
  · ``run``                  编程入口（run(*, root, out_dir, limit=None)，契约同
                             evals.dream_delta；直跑 python evals/ab_agent.py；
                             本模块不持有 --suite 名——⑱ 套件名归冻结判定基准
                             持有方，M4-G3-2 并行注册经仲裁撤下）

㊻ 借用配方（蓝图 §4 ㊻ :1096「A/B 借 ⑱ 任务 harness」）：自建任务表与两臂 →
``run_ab`` → ``evaluate_ab("poignancy", cold_rows=…, mem_rows=…)``（行级
``faithful`` 字段带 faithfulness 账，算子单源 inject.faithfulness）→
``harness_judge.base_record`` + ``write_receipt``。㊺ 同理（dim="xafs"）：
冷臂=naive full-context 基线（≥6× 与非劣 ≤2pp 判据同表）。

═══ 替身模型口径（如实标注，不虚报）═══════════════════════════════════

零 LLM：答题者是**确定性脚本替身**（answering_model_placeholder=true）——
带记忆臂的答题 = 真实检索（生产 retrieve.search 混合档）+ judge_hit 名次判定，
不读语义；冷臂 = 库中只有底档+干扰（从未见过会话一的任何工具痕迹），同款
检索判定——续跑问按构造不可答（金标条目缺席），**实测验证而非断言**。A/B
差全部来自真实记忆机制（会话一 tool-result 记忆 + 渐进披露注入）对冷臂全量
重放的替代量。两臂执行面与判定基准是**平行实现、口径单源**：判定
（judge_hit）/token 尺（inject.TOKEN_CHARS）/检索窗（tc.RETRIEVE_LIMIT）/
注入面（tc.TOP_M）单源引用，种入与驱动为本模块自有（_seed_arm/_run_arm，
不与判定基准逐字同执行体）——同任务集同判定同 token 面 ⇒ 两套 receipts
的数字可互相对账，对账依据是单源口径，不是同一份代码。

═══ 验收与回执═════════════════════════════════════════════════════════

判据挂 CRITERIA_TABLE ⑱ 行（阈值/出处随账入 receipts）；成功轴：账行=逐任务
（该任务全部续跑问判对），逐问轴（与冻结基准同轴）另报进 metrics 对照。
判定基准 pin 四查（task_continuation._judge_pin 单源：frozen_in_history /
head_ancestor / head_matches_disk / freeze_isolated）随回执入账——非 pinned
态出数=试跑（trial_run=true）且判据红（同冻结基准 ② 收口的 fail-closed，
不据其宣称达成）。
回执 suite 名 ``ab-agent``、文件名前缀 receipts-ab-agent-*.json——与冻结基准
回执 receipts-task-continuation-* 按名归因不混居（CHANGELOG ③）。

红线（同 tools/eval.py / evals.task_continuation）：进程启动即摘
MEMORY_ECOLOGY_* 根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；
既有 .eco 根拒绝；receipts 契约单源 evals/schema.json，不过契约的回执不落地；
commit 必填，git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from evals import task_continuation as tc  # noqa: E402 —— 任务集/判定/token 面
                                           # 单源（冻结判定基准持有方）
from memory_ecology import inject, retrieve, root as rootmod  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")          # 同 bench/eval/task-continuation：
                                                    # 宿主旗标会把 A/B 拖进档位
                                                    # 外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 版本锚点（口径改动必 bump；receipts 与此同源）────────────────────

CRITERIA_VERSION = "ab-agent-criteria/3"   # /2→/3：2026-12-01 评审必改——Δpp
                                           # 判据轴改计数精确整比较（round(4)
                                           # 后相减的 IEEE 噪声曾把真值恰 15pp
                                           # 的账判成假红）+ limit 切片加
                                           # corpus_min_pass 轴（同 tc 口径）
                                           # + 臂行类型/数值域校验；/1→/2：重做
                                           # 收口——判据从自建任务集的逐步命中
                                           # 账改挂冻结判定基准（judge_hit +
                                           # 冻结 token 面）。两代回执按版本
                                           # 串可分档
SUITE = "ab-agent"   # 本 harness 回执 suite 名/文件名前缀（仲裁归一）：
                     # ≠ 判定基准持有方 --suite task-continuation 的
                     # receipts-task-continuation-*，两套回执按名归因不混居；
                     # _prune_receipts 的 50-keep 窗口按此前缀收窄，跨套件
                     # 轮换互不相删（write_receipt 落盘与本注释同源，改动必须
                     # 同步）

# ── A/B 执行常数：零自有执行常数——检索窗/注入面/判定窗口全部单源取自
#    task_continuation（RETRIEVE_LIMIT/TOP_M/HIT_K），本模块自设第二份即双
#    源必漂移（评审必改：曾自带 RETRIEVE_LIMIT=8，tc 侧改窗静默漂移）──────

# ── 框架面：token 计量 + 通用 A/B 驱动 + 上限表判据（对外可复用）──────


def estimate_tokens(text: str) -> int:
    """token 计量（单源转发）：chars // inject.TOKEN_CHARS——与注入账/机制层
    同一把尺。旧 tok-meter/1（CJK×1+其余÷4）是第二把尺，双尺必漂移，重做收口
    时废除；接真分词器后在 inject 单点换，本函数零改动。"""
    return len(text or "") // inject.TOKEN_CHARS


def run_ab(tasks: list[dict], *, cold_arm, mem_arm) -> tuple[list[dict], list[dict]]:
    """通用 A/B 驱动：任务表 × 两臂逐任务跑分（保序）。

    两臂是 callable(task) -> row（row 契约：success: bool / tokens: int≥0，
    可选 faithful: bool ㊻ faithfulness 账、backend: str|None；契约校验在判据
    入口 evaluate_ab._validate_rows——消费键缺失/None 结构违例 fail-loud
    （2026-11-30 评审 correctness 必改），类型/数值域同门：账键严格 bool、
    tokens 严格 int 且 ≥0（bool 亦拒），2026-12-01 评审必改）。㊻/㊺ 套件
    自建任务表与两臂后从这里借驱动，判据账走 evaluate_ab。
    """
    return [cold_arm(t) for t in tasks], [mem_arm(t) for t in tasks]


# 上限表判据注册表（上一轮反馈钉定：挂 ⑱/㊺ 判据；㊻ 随表预挂——A/B 借本
# harness，蓝图 §4 ㊻）。阈值与出处逐字挂蓝图 §4 维度节 + §9 判据表行；
# 改判据 = 改蓝图（人工+留痕）再改此处并 bump CRITERIA_VERSION。
CRITERIA_TABLE: dict[str, dict] = {
    "task-continuation": {
        "glyph": "⑱", "grade": "B→A",
        "source": "蓝图 §4 ⑱（docs/超越SOTA蓝图-v3.5.0-设计.md:615-616）"
                  "+ §9 判据表（:1279）",
        "min_success_pp_delta": 15.0,     # 冷/带记忆 A/B ≥+15pp
        "max_token_ratio": 0.70,          # token −30% ⇔ 记忆臂/冷臂 ≤ 0.70
    },
    "xafs": {
        "glyph": "㊺", "grade": "C",
        "source": "蓝图 §4 ㊺（docs/超越SOTA蓝图-v3.5.0-设计.md:1061-1067，"
                  "内部下限 :1066）+ §9 判据表（:1306）",
        "max_token_ratio": 1.0 / 6.0,     # ≥6× vs naive full-context（冷臂=naive 档）
        "min_success_pp_delta": -2.0,     # 成功率非劣：差 ≤2pp
    },
    "poignancy": {
        "glyph": "㊻", "grade": "C",
        "source": "蓝图 §4 ㊻（docs/超越SOTA蓝图-v3.5.0-设计.md:1077-1087，"
                  "效用轴 :1086）+ §9 判据表（:1307）",
        "min_success_pp_delta": 10.0,     # 关键损失事件召回 ≥+10pp（success 轴承载）
        "faithfulness_not_worse": True,   # faithfulness 不降（行级 faithful 字段）
    },
}


def _validate_rows(rows: list[dict], *, arm: str,
                   keys: tuple[str, ...] = ("success", "tokens")) -> None:
    """臂行契约校验（2026-11-30/12-01 评审 correctness 必改，与 sea/trace 面
    「结构化拒收」口径对齐）：判据消费键缺失/None 且**非全 None** = 结构违例
    fail-loud——此前 success=None 被 rate() 剔出分母（失败写成 None 会稀释
    抬分）、tokens 缺键在 sum() 裸 KeyError，都是把契约违约咽成静默变形。
    例外两途显式放行：全 None（与「空任务表不编数」同款——rate=None → 判据
    不过，不在这里编造可判性）；tokens 按行契约是必填（run_ab docstring），
    任一行缺失/None 即违例，不给「全 None」豁免。
    类型/数值域同门（2026-12-01 评审必改）：非 None 值必须落在契约域内——
    账键（success/faithful）严格 bool；tokens 严格 int 且 ≥0（bool 亦拒：
    isinstance(True, int) 的隐式宽放会拿布尔顶 token 账）。此前 success=5
    被真值测试吞成 mem_success_rate=1.0、tokens=-5 把 token 比算成负值还判
    pass——类型旁门收掉，违例走同一条 ValueError。"""
    for key in keys:
        bad = [i for i, r in enumerate(rows) if r.get(key) is None]
        if bad and (key == "tokens" or len(bad) != len(rows)):
            raise ValueError(
                "A/B 臂行结构违例（%s 臂）：%r 缺失/None 于 %d/%d 行（行下标 "
                "%s…）——判据消费键不许 None 稀释，臂行契约见 run_ab docstring"
                % (arm, key, len(bad), len(rows), bad[:8]))
        wrong = []
        for i, r in enumerate(rows):
            v = r.get(key)
            if v is None:
                continue               # None 途已上：全 None 豁免 / tokens 必填
            if key == "tokens":
                if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                    wrong.append(i)
            elif not isinstance(v, bool):
                wrong.append(i)
        if wrong:
            raise ValueError(
                "A/B 臂行类型违例（%s 臂）：%r 于 %d/%d 行越出契约域（行下标 "
                "%s…）——账键严格 bool、tokens 严格 int 且 ≥0（bool 亦拒），"
                "臂行契约见 run_ab docstring"
                % (arm, key, len(wrong), len(rows), wrong[:8]))


def evaluate_ab(dim: str, *, cold_rows: list[dict],
                mem_rows: list[dict]) -> dict:
    """A/B 两臂行 → 上限表判据账（dim 挂阈值；未知 dim 显式 ValueError，不猜）。

    入口先过臂行契约校验（_validate_rows：判据消费键缺失/None 结构违例
    fail-loud，2026-11-30 评审 correctness 必改；类型/数值域同门——账键严格
    bool、tokens 严格 int≥0，2026-12-01 评审必改）。标准账：两臂成功率 / Δpp /
    两臂 token / token 比 / 节省率，再加 dim 判据的 *_pass 项；``passed`` =
    全过。空任务表不编数（rate=None → 判据不过）。
    判据比对用**未取整原值**（round 后的展示值在阈值边界会假红/假绿——恰在
    1/6 处的 ≥6× 曾被 round(4) 翻成 0.1667>1/6；Δpp 轴更进一步走**计数精确
    整比较**：交叉相乘后分子分母全是整数、阈值（15.0/-2.0/10.0）是精确二进
    制小数且乘积 ≤2^53 无舍入，2026-12-01 评审必改——round(4) 后相减曾被
    IEEE 减法噪声压成 14.99…pp 假红：60 任务 25/60 vs 34/60 的真值 Δpp 恰
    =15.00（≥ 含边界应判过）实测 success_pp_delta_pass=False）。account 里
    的数字仍按 4/2 位展示取整。
    """
    if dim not in CRITERIA_TABLE:
        raise ValueError("未挂判据的维度：%s；已挂：%s"
                         % (dim, ", ".join(sorted(CRITERIA_TABLE))))
    spec = CRITERIA_TABLE[dim]
    _validate_rows(cold_rows, arm="cold")
    _validate_rows(mem_rows, arm="mem")

    def hits(rows: list[dict], key: str = "success") -> tuple[int, int] | None:
        """命中数/分母（判据轴的未取整原值直接从计数出，不在中间取整）。"""
        vals = [r[key] for r in rows if r.get(key) is not None]
        return (sum(1 for v in vals if v), len(vals)) if vals else None

    def rate(rows: list[dict], key: str = "success") -> float | None:
        c = hits(rows, key)
        return round(c[0] / c[1], 4) if c else None      # 展示值（4 位）

    h_cold, h_mem = hits(cold_rows), hits(mem_rows)
    s_cold = round(h_cold[0] / h_cold[1], 4) if h_cold else None
    s_mem = round(h_mem[0] / h_mem[1], 4) if h_mem else None
    delta_raw = ((h_mem[0] / h_mem[1] - h_cold[0] / h_cold[1]) * 100
                 if h_cold and h_mem else None)          # 展示值（未取整）
    delta_pp = round(delta_raw, 2) if delta_raw is not None else None
    t_cold = sum(r["tokens"] for r in cold_rows)
    t_mem = sum(r["tokens"] for r in mem_rows)
    ratio_raw = t_mem / t_cold if t_cold else None
    ratio = round(ratio_raw, 4) if ratio_raw is not None else None
    checks: dict[str, bool] = {}
    if "min_success_pp_delta" in spec:
        # 精确判据：Δpp ≥ 阈值 ⇔ (h_mem·n_cold − h_cold·n_mem)·100 ≥ 阈值·
        # n_mem·n_cold——整数交叉相乘，取整/减法噪声都进不了判据轴。
        checks["success_pp_delta_pass"] = bool(
            h_cold and h_mem
            and (h_mem[0] * h_cold[1] - h_cold[0] * h_mem[1]) * 100
            >= spec["min_success_pp_delta"] * h_mem[1] * h_cold[1])
    if "max_token_ratio" in spec:
        checks["token_ratio_pass"] = bool(
            ratio_raw is not None and ratio_raw <= spec["max_token_ratio"])
    if spec.get("faithfulness_not_worse"):
        _validate_rows(cold_rows, arm="cold", keys=("faithful",))
        _validate_rows(mem_rows, arm="mem", keys=("faithful",))
        f_cold, f_mem = rate(cold_rows, "faithful"), rate(mem_rows, "faithful")
        checks["faithfulness_not_worse_pass"] = bool(
            f_cold is not None and f_mem is not None and f_mem >= f_cold)
    account = {
        "version": CRITERIA_VERSION, "dim": dim, "glyph": spec["glyph"],
        "grade": spec["grade"], "source": spec["source"],
        "cold_success_rate": s_cold, "mem_success_rate": s_mem,
        "success_delta_pp": delta_pp,
        "tokens_cold": t_cold, "tokens_mem": t_mem,
        "token_ratio": ratio,
        "token_savings_pct": (round((1 - ratio) * 100, 2)
                              if ratio is not None else None),
        **checks,
    }
    account["passed"] = bool(checks) and all(checks.values())
    return account


# ── ⑱ 两臂执行面（任务集/判定/token 面单源挂冻结基准，见模块 docstring）──

def _seed_arm(root: Path, tasks: list[dict], base: list[dict],
              *, with_memory: bool) -> list[dict]:
    """单臂沙盒种入 → items。种入单源 = task_continuation._seed（生产形态
    frontmatter 与 kind 过门① 词汇表都在那一处）：底档+干扰两臂同种；记忆臂
    另种会话一逐步 tool-result（正文=冻结语料 mem，工具输出的蒸馏形）。
    种入失账即 RuntimeError（同判定基准执行面的 expect_n 对账，不许带病出数）。"""
    rootmod.init_root(root)
    now = time.time()
    for b in base:
        tc._seed(root, b["id"], b["body"], "semantic", now)
    for t in tasks:
        if with_memory:
            for s in t["steps"]:
                tc._seed(root, "%s-s%d" % (t["id"], s["seq"]), s["mem"],
                         "tool-result", now)
        for dd in t["distractors"]:
            tc._seed(root, dd["id"], dd["body"], "semantic", now)
    items = tc._load_items(root)
    expect_n = len(base) + (sum(len(t["steps"]) for t in tasks)
                            if with_memory else 0) \
        + sum(len(t["distractors"]) for t in tasks)
    if len(items) != expect_n:
        raise RuntimeError("种入失账：%s 臂 detail %d ≠ 语料 %d"
                           % ("warm" if with_memory else "cold",
                              len(items), expect_n))
    return items


def _run_arm(tasks: list[dict], items: list[dict], *,
             with_memory: bool) -> tuple[list[dict], list[dict]]:
    """单臂逐任务跑分（判定与 token 面单源，见模块 docstring 四路单源）。

    逐问：生产检索（retrieve.search，窗 tc.RETRIEVE_LIMIT）→ judge_hit 名次判定
    （单源）→ 记忆臂记注入面（逐问前 TOP_M 条 abstract 档载荷，**按任务并集**
    去重——同一任务多问读同一条不重复计，判定基准执行面同款）。返回
    （逐任务账行, 逐问明细行）：

    · 逐任务行（A/B 判据的账行）：success=该任务全部续跑问判对 / tokens=
      冷臂=会话一全量重放（task_continuation._replay_text）｜记忆臂=本任务
      注入并集的 abstract 档载荷 token（inject.derive_tier 单源）。
    · 逐问行（判定明细 + 回执 mode 自证源）。
    """
    bodies = {it["id"]: it["body"] for it in items}
    rows: list[dict] = []
    qrows: list[dict] = []
    for t in tasks:
        union: set[str] = set()                      # 本任务注入并集（跨问去重）
        qdet: list[dict] = []
        success = True
        for q in t["questions"]:
            meta: dict = {}   # 通道账出口（retrieve.search 契约）：档位逐问自证
            results = retrieve.search(items, q["query"], limit=tc.RETRIEVE_LIMIT,
                                      meta=meta)
            ids = [r["id"] for r in results]
            verdict = tc.judge_hit(q, ids)           # 判定单源（框架面出口）
            if with_memory:
                union.update(ids[:tc.TOP_M])
            success = success and verdict["correct"]
            qdet.append({"task": t["id"], "qid": q["qid"], "kind": q["kind"],
                         "expect": q["expect"], "rank": verdict["rank"],
                         "correct": verdict["correct"],
                         "backend": meta.get("backend")})
            qrows.append(qdet[-1])
        if with_memory:
            tokens = sum(estimate_tokens(tc._abstract_payload(eid, bodies))
                         for eid in sorted(union))
        else:
            tokens = estimate_tokens(tc._replay_text(t))   # 冷臂：全量重放
        rows.append({"task": t["id"], "success": success, "tokens": tokens,
                     "questions": qdet})
    return rows, qrows


# ── ⑱ task-continuation A/B（冻结任务集 → 两臂 → 判据 → receipts）──────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑱ 冷/带记忆 A/B 的编程入口（分发契约同 evals.dream_delta.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 seed 是就地写）。
    - ``out_dir``：receipts 落盘目录（receipts-ab-agent-<stamp>.json；前缀
      SUITE 消歧，≠ 冻结基准持有方的 receipts-task-continuation-*）。
    - ``limit``：**任务表切片**（前 N 个冻结任务，开发自验；判据在切片上评估
      并随回执注记——正式口径恒 None=全任务表 60 任务。切片 <tc.MIN_TASKS
      （50）时 corpus_min_pass 轴红 ∧ passed 红 ∧ 退出码 1，同 tc 口径：切片
      回执不与正式达成无异）。
    - 返回 receipts record（判据账在 ``criteria``，判定基准 pin 账在 ``judge``，
      两臂逐任务行在 ``runs``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 seed"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    corpus = tc._load_corpus()              # 冻结语料（fail-closed 结构校验单源）
    live_sha, recipe_version = tc.corpus_sha256()
    pin = tc._judge_pin()                   # 判定基准 pin 四查（单源）
    n = len(corpus["tasks"]) if limit is None else min(
        len(corpus["tasks"]), int(limit))
    tasks = corpus["tasks"][:n]

    cold_items = _seed_arm(root / "cold", tasks, corpus["base"], with_memory=False)
    warm_items = _seed_arm(root / "warm", tasks, corpus["base"], with_memory=True)
    cold_rows, cold_q = _run_arm(tasks, cold_items, with_memory=False)
    warm_rows, warm_q = _run_arm(tasks, warm_items, with_memory=True)

    account = evaluate_ab("task-continuation",
                          cold_rows=cold_rows, mem_rows=warm_rows)
    # 判定基准 pin 门（fail-closed，同冻结基准 ② 收口语义）：只有 pinned 态
    # （判定脚本+语料逐文件磁盘字节 == HEAD 版本字节）出数才算达成——否则
    # 判据红，回执带 trial_run=true（试跑口径）。
    account["judge_pinned_pass"] = pin["state"] == "pinned"
    # N≥50 判据轴（2026-12-01 评审必改，同 tc 口径 task_continuation:527 的
    # corpus_min_pass）：limit 切片是开发自验，切片 <tc.MIN_TASKS 时本轴红 ∧
    # passed 红 ∧ 退出码 1——切片回执不得与正式达成无异（trial_run=false /
    # passed=true 曾让只看回执的消费方把 3 任务切片当成达成）。MIN_TASKS 单源
    # 取自判定基准持有方，本模块不设第二份。
    account["corpus_min_pass"] = len(tasks) >= tc.MIN_TASKS
    account["passed"] = bool(account["passed"] and account["judge_pinned_pass"]
                             and account["corpus_min_pass"])

    # 逐问轴（与冻结基准同轴）另报：两套回执的数字可互相对账。
    def q_rate(q: list[dict]) -> float | None:
        return round(sum(1 for r in q if r["correct"]) / len(q), 4) if q else None

    cold_q_rate, warm_q_rate = q_rate(cold_q), q_rate(warm_q)
    # 回执 mode 实跑自证：逐问通道账推导（harness_judge.mode_from_rows 单源，
    # 两臂同账）；全空 → 空串，由契约校验拦下（mode 必填非空）——不设具名
    # 回退：合成非空 mode 会把检索通道失守的运行放行成「回执照常发布」，
    # fail-closed 出口失守（评审必改，task_continuation 同款收口）。
    mode = harness_judge.mode_from_rows(warm_q, cold_q)

    notes = (
        "⑱ 冷/带记忆 A/B（M4-G3-2 重做版，%s）：任务集=冻结语料 tasks_v1"
        "（5 域 × 12 实例，每任务 5 工具步 cmd/out/mem + 3 续跑问 current/"
        "coverage + 2 干扰 + 8 条共享底档；recipe_version=%s，corpus sha=%s…，"
        "judge sha256=%s…——任务集/判定/token 尺/token 面四路单源挂冻结判定"
        "基准，本模块零第二实现）。冷臂=库中只有底档+干扰（从未见过会话一痕迹，"
        "续跑问按构造不可答——实测验证而非断言），token 面=会话一全量重放"
        "（逐步 cmd+out 原文）；记忆臂=会话一逐步 tool-result 记忆 + 生产检索"
        "（窗 %d），判定=judge_hit 名次判定单源（current=rank1 / coverage=前 "
        "%d 归位），token 面=逐问检索前 %d 条的 abstract 档载荷按任务并集"
        "（inject.derive_tier 单源，跨问去重）。检索宇宙=冷臂 %d 条/记忆臂 "
        "%d 条（跨任务同库同检索宇宙；条目数随任务表切片变化）。token 计量="
        "chars//%d（inject 同一把尺）。判据挂上限表：≥+15pp ∧ token −30%%"
        "（%s；账行=逐任务全问判对，逐问轴另报 metrics 对照；Δpp 轴无判别力"
        "——冷臂按构造全败、恒 +100pp，判据实由 token 轴承载）。**内部口径"
        "标注：自建确定性合成"
        "任务集（dataset_placeholder=true）+ 脚本判定（零 LLM，"
        "answering_model_placeholder=true）；同轴超越宣称挂起（自建自判不支撑"
        "超越宣称，公开层 τ²-bench/SWE-bench 官方评分器 receipts 出来前不升档）。"
        "判定基准 pin=%s（drifted/uncommitted/co-committed 即判据红，"
        "trial_run=true）。"
        "limit=%s（%s）。"
        % (CRITERIA_VERSION, recipe_version, live_sha[:12],
           pin["judge_sha256"][:12], tc.RETRIEVE_LIMIT, tc.HIT_K, tc.TOP_M,
           len(cold_items), len(warm_items),
           inject.TOKEN_CHARS, CRITERIA_TABLE["task-continuation"]["source"],
           pin["state"], limit,
           "任务表切片（开发自验口径；<%d 判据 corpus_min_pass 红）" % tc.MIN_TASKS
           if limit is not None else "全任务表（正式口径）"))

    record = harness_judge.base_record(
        suite=SUITE, dataset=tc.DATASET,
        dataset_version="%s/%s" % (tc.DATASET, recipe_version),
        dataset_sha=live_sha, mode=mode,
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 自建合成语料（同冻结基准注记）
    record["metrics"] = {
        "tasks": len(tasks),
        "questions": len(warm_q),
        "cold_success_rate": account["cold_success_rate"],
        "mem_success_rate": account["mem_success_rate"],
        "success_delta_pp": account["success_delta_pp"],
        "cold_q_success_rate": cold_q_rate,       # 逐问轴（与冻结基准同轴）
        "mem_q_success_rate": warm_q_rate,
        "tokens_cold": account["tokens_cold"],
        "tokens_mem": account["tokens_mem"],
        "token_ratio": account["token_ratio"],
        "token_savings_pct": account["token_savings_pct"],
    }
    record["criteria"] = account
    record["judge"] = pin                          # 判定基准 pin 账（单源透传）
    record["trial_run"] = pin["state"] != "pinned" # 试跑口径标注（达成宣称只认 pinned）
    record["caliber"] = "internal-regression"      # 内部口径标注（超越主张挂起条款）
    record["runs"] = {"cold": cold_rows, "memory": warm_rows}  # 两臂逐任务逐步入账
    record["limit"] = limit
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, SUITE)
    return {**record, "receipts_path": str(out)}


def render_markdown(account: dict, n_tasks: int, q_metrics: dict) -> str:
    """A/B 摘要（人工可读档）。任务表空不编 0。"""
    na = "n/a"
    lines = [
        "| 臂 | 成功率（逐任务） | 逐问轴 | tokens |",
        "|---|---|---|---|",
        "| 冷（无记忆·全量重放） | %s | %s | %s |" % (
            na if account["cold_success_rate"] is None
            else "%.4f" % account["cold_success_rate"],
            na if q_metrics["cold_q"] is None else "%.4f" % q_metrics["cold_q"],
            account["tokens_cold"]),
        "| 记忆（检索+注入窗口） | %s | %s | %s |" % (
            na if account["mem_success_rate"] is None
            else "%.4f" % account["mem_success_rate"],
            na if q_metrics["mem_q"] is None else "%.4f" % q_metrics["mem_q"],
            account["tokens_mem"]),
        "",
        "任务数 %d ｜ Δ成功率 %spp（判 ≥+15pp）%s ｜ token 比 %s（−%s%%，判 ≤0.70）%s"
        % (n_tasks,
           na if account["success_delta_pp"] is None else account["success_delta_pp"],
           "✓" if account.get("success_pp_delta_pass") else "✗",
           na if account["token_ratio"] is None else account["token_ratio"],
           na if account["token_savings_pct"] is None else account["token_savings_pct"],
           "✓" if account.get("token_ratio_pass") else "✗"),
    ]
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换（tools/eval.py:202-216 同款口径；tools 非 package、跨目录单源
    import 不成立，执行体以口径注释对账，改动必须同步；排序按 mtime）。glob
    收窄到本套件前缀（评审必改）：宽配 receipts-*.json 时共享的 receipts/
    目录是同一个 50 窗，别套件跑满会把本族回执（或反之，冻结基准的 pinned
    回执）一起删——gitignored 审计物，删了即无对账凭据；收窄后互不相犯。"""
    files = sorted(d.glob("receipts-%s-*.json" % SUITE),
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
        description="记忆生态 · ⑱ 冷/带记忆 A/B runner（M4-G3-2 重做版；可复用"
                    "给 ㊻ 效用 A/B 与 ㊺ xafs）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**任务表**切片（前 N 个冻结任务；缺省=None="
                         "全任务表（60，冻结语料 tasks_v1）——正式口径；切片 "
                         "<tc.MIN_TASKS=50 时 corpus_min_pass 轴红 ∧ passed "
                         "红 ∧ 退出码 1，同 tc 口径）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-ab-agent-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 语料失账/种入失账/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("⑱ task-continuation A/B · %d 冻结任务（corpus sha %s… ｜ pin %s）"
          % (record["metrics"]["tasks"], record["dataset_sha256"][:12],
             record["judge"]["state"]))
    print(render_markdown(
        c, record["metrics"]["tasks"],
        {"cold_q": record["metrics"]["cold_q_success_rate"],
         "mem_q": record["metrics"]["mem_q_success_rate"]}))
    print("  判据 %s（%s，挂上限表 ⑱）｜ trial_run=%s（达成宣称只认 pinned 态）"
          % ("PASS" if c["passed"] else "FAIL", c["version"],
             record["trial_run"]))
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
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
