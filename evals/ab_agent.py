#!/usr/bin/env python3
"""evals.ab_agent —— 冷/带记忆 A/B runner（M4-G3-2；蓝图 ⑱ 内部回归层 harness，
对外可复用给 ㊻ 效用 A/B 与 ㊺ xafs token 效率）。

蓝图 §4 ⑱（docs/超越SOTA蓝图-v3.5.0-设计.md:527-540）：冻结 N≥50 确定性多步
工具任务 + 脚本判定，**冷/带记忆 A/B ≥+15pp、token −30%（内部口径标注）**；
公开层（τ²-bench/SWE-bench 官方评分器）待 M0 二批审计——**同轴超越宣称在公开
层 receipts 出来之前挂起**（自建自判不支撑超越宣称）。验收口径（上一轮反馈
钉定）：≥+15pp ∧ token −30%（内部口径标注）；**A/B 框架对外可复用——挂上限表
⑱/㊺ 判据**（CRITERIA_TABLE，判据全文逐字挂蓝图 §9 判据表行 1106/1133/1134）。

═══ 框架面（对外可复用；㊻/㊺ 从这里借力）═══════════════════════════════

  · ``estimate_tokens``      token 计量（tok-meter/1，内部口径，单点换真分词器）
  · ``run_ab``               通用 A/B 驱动：任务表 × 冷/记忆两臂逐任务跑分
  · ``evaluate_ab``          A/B 结果 → 上限表判据账（按 dim 挂阈值，返回全账）
  · ``CRITERIA_TABLE``       上限表判据注册表：⑱ task-continuation / ㊺ xafs /
                             ㊻ poignancy——阈值与蓝图出处随表入 receipts
  · ``run``                  编程入口（run(*, root, out_dir, limit=None)，契约同
                             evals.dream_delta；直跑 python evals/ab_agent.py，
                             分发注册状态见下节——本模块不持有 --suite 名）

㊻ 借用配方（蓝图 §4 ㊻「A/B 借 ⑱ 任务 harness」）：自建任务表与两臂 →
``run_ab`` → ``evaluate_ab("poignancy", cold_rows=…, mem_rows=…)``（行级
``faithful`` 字段带 faithfulness 账）→ ``harness_judge.base_record`` +
``write_receipt``。㊺ 同理（dim="xafs"），冷臂即 naive full-context 基线。

═══ 替身模型口径（如实标注，不虚报）═══════════════════════════════════

零 LLM：答题者是**确定性脚本替身**（answering_model_placeholder=true），A/B
差全部来自真实记忆机制（生产 retrieve.search 混合档检索 + 注入预算）对冷臂
重探索路径的替代量，逐任务逐步入账。两臂：

  · 冷臂（无记忆 continuation）：新会话拿不到跨会话事实，替身对每一步**重跑
    产出该事实的工具链**重探索——输出量按其蒸馏事实的 ``REDEXP_FACTOR`` 倍计
    （重跑含中间产物与一次失败重试的输出，冻结常数）；**会话瞬态事实**（用户
    当次强调/一次性报错码）重跑不可再现 → 该步失败、任务失败。冷臂成功率 =
    全可再生成任务占比（构造决定，逐任务入账）。
  · 记忆臂（带记忆 continuation）：同一任务先查记忆（生产检索，逐查询限窗
    ``WINDOW_K``），期望条目进窗即注入（**注入账按读到期望条目为止的窗口
    全量实收**，跨步去重；累计注入受 ``BUDGET_TOKENS`` 预算截断——① 常驻
    ≤200 同轴）；未进窗回退冷臂同款重探索（记忆臂成功集 ⊇ 冷臂，差值全部
    可归因于记忆机制，不虚增）。

token 计量 ``tok-meter/1``（内部口径）：CJK 字符 ×1 + 其余字符 ÷4 进一——
纯 stdlib 确定性近似，非真分词器；receipts 带 token_meter_version，接真
分词器后此处单点换。

═══ 语料构造说明（入库判据本体；与 tasks_sha256 互证）══════════════════

无冻结语料文件——语料由构造常数（CONSTRUCTION）经**确定性公式**生成（索引
算术，零随机）：10 领域 × 5 任务形态 = 50 任务（N≥50 达标），serial 1..50
逐任务参数化（校验和/档位/报错码随 serial 变化，同领域任务逐条不同）。每
任务 6 条事实（2 可再生成 + 2 会话瞬态 + 2 长期约定）+ 2 条共享领域词面的
干扰项；任务形态决定步序（s1 全瞬态 / s2 瞬态+可再生成 / s3 全可再生成 /
s4 长链可再生成 / s5 可再生成+瞬态尾步）。检索宇宙 = 本任务 scope（圈层
语义：任务=独立工作线，检索按圈过滤）+ 干扰项在场——跨任务干扰留待语料
v2（外部效度边界，如实注记）。``dataset_sha256`` = 构造常数+生成任务集规范
JSON 的 sha256（模板/常数/公式任何一处改动必翻 sha）；``judge_script_sha256``
= 本文件字节 sha256（任务集与判定脚本双锚入 receipts，蓝图 ⑱ 证明口径）。

**外部效度边界（如实声明，上限表·⑱ 注同款）**：任务集为自建确定性合成
（dataset_placeholder=true），冷臂失败构造成分 = 瞬态任务占比（冻结构造，
逐任务可复核）；判据与实现同批作者（同手残差）——本套件是**内部回归层
口径**，不支撑同轴超越宣称（挂起条款适用，caliber_notes 随回执带全）。

分发注册状态（M4-G3-2 仲裁后归一，旧自注册声明已撤）：本模块**不持有**
``--suite task-continuation`` 注册——该套件名归冻结判定基准持有方
evals/task_continuation.py（tools/eval.py._EXTERNAL_SUITE_MODULES 现映射
"task-continuation"→task_continuation；registry ⑱ 行命令同串）。本文件是
A/B harness（可复用给 ㊻/㊺），直跑 ``python evals/ab_agent.py`` 出 A/B 账；
回执 suite 名 ``ab-agent``、文件名前缀 receipts-ab-agent-*.json——与冻结
基准回执 receipts-task-continuation-*.json 按名归因互不混居，A/B 自判数字
不冒充冻结基准出数。

红线（同 tools/eval.py / evals.decay_sweep）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
receipts 契约单源 evals/schema.json，不过契约的回执不落地；commit 必填，
git 不可得在跑题之前 fail-fast。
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
from memory_ecology import paths, retrieve, root as rootmod  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")          # 同 bench/eval/decay-sweep：
                                                    # 宿主旗标会把 A/B 拖进档位
                                                    # 外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 版本锚点（口径改动必 bump；receipts 与此同源）────────────────────

CRITERIA_VERSION = "ab-agent-criteria/1"   # 判据挂表口径（阈值/判据表出处）
GEN_VERSION = "ab-agent-gen/1"             # 任务集生成公式版本
TOKEN_METER_VERSION = "tok-meter/1"        # token 计量内部口径（见 estimate_tokens）
DATASET = "task-continuation"              # ⑱ 正名（registry ⑱ 命令同串）
SUITE = "ab-agent"   # 本 harness 回执 suite 名/文件名前缀（评审必改消歧）：
                     # ≠ 判定基准持有方 --suite task-continuation 的
                     # receipts-task-continuation-*，两套回执按名归因不混居；
                     # _prune_receipts 的 50-keep 窗口按此前缀收窄，跨套件
                     # 轮换互不相删（write_receipt 落盘与本注释同源，改动必须
                     # 同步）

# ── A/B 机制常数（构造说明见模块 docstring；改动必翻 tasks_sha256）────

N_TASKS = 50            # 冻结任务表规模（蓝图 ⑱：N≥50）
WINDOW_K = 5            # 记忆臂逐查询检索窗口（期望条目落窗 = 事实可得）
BUDGET_TOKENS = 200     # 记忆臂注入预算（tok-meter/1 口径；① 常驻 ≤200 同轴）
REDEXP_FACTOR = 4.0     # 重探索倍率：冷臂重跑工具链输出量 ÷ 蒸馏事实量
REGENERABLE_KINDS = ("reg1", "reg2", "fill1", "fill2")   # 工具链/文档可再生成
                                                           # （tr1/tr2=会话瞬态，
                                                           #  重跑不可再现）

# ── 冻结构造常数：10 领域 × 5 形态 = 50 任务 ──────────────────────────

# （领域名, 工具日志名词）——领域词面进全部条目，区分度靠独占词
DOMAINS = (
    ("发布流水线", "构建日志"),
    ("检索分词", "索引日志"),
    ("圈层路由", "路由日志"),
    ("配额巩固", "巩固日志"),
    ("画像蒸馏", "蒸馏日志"),
    ("复核降级", "复核日志"),
    ("指纹去重", "去重日志"),
    ("目录物化", "物化日志"),
    ("候选投递", "投递日志"),
    ("交接协议", "交接日志"),
)

# 任务形态 → 步序（事实 kind 序列；形状决定冷臂成败结构与 token 结构）
SHAPES = (
    ("s1-transient", ("tr1", "tr2")),            # 全瞬态：冷臂必败
    ("s2-tr-reg", ("tr1", "reg1")),              # 瞬态+可再生成：冷臂败于首步
    ("s3-reg", ("reg1", "reg2")),                # 全可再生成：冷臂成（付重探索）
    ("s4-reg-long", ("reg2", "fill1", "reg1")),  # 长链可再生成：冷臂成（付 3 步）
    ("s5-reg-tr", ("reg2", "tr2")),              # 可再生成+瞬态尾步：冷臂败于尾步
)

# 事实正文模板（serial=k 参数化——同领域各任务逐条不同；区分度=独占词：
# 步查询与目标条目共享独占词，与干扰项只共享领域词）
_FACT_TEMPLATES = {
    "reg1": "%(tool)s：%(dom)s 第 %(k)d 次全量重跑完成，产物校验和 a9-%(k)02d，"
            "耗时 %(d)d 秒——工具链重跑可逐字复现本条。",
    "reg2": "基线配置：%(dom)s 当前档位为 L%(l)d、窗口 %(w)d 条，回滚命令在脚本库"
            "——查配置文件即可再得本条。",
    "tr1": "会话瞬态：用户当次强调 %(dom)s 的这轮改动必须在本迭代内合入，过时不候"
           "——重跑工具不可再现本条。",
    "tr2": "会话瞬态：终端报错码 X-%(k)03d 当次只出现一次，复现路径未知，现场处理"
           "结论是先回退再观察——重跑工具不可再现本条。",
    "fill1": "%(dom)s 的长期约定：命名遵循仓库风格，注释密度与既有代码对齐"
             "——仓库文档可查得本条。",
    "fill2": "%(dom)s 的分工约定：评审由二号位负责、合并由一号位执行——排班表"
             "可查得本条。",
}

# 步查询模板（与目标事实共享独占词；干扰项只有领域词——词面竞争真实在场）
_QUERY_TEMPLATES = {
    "reg1": "上一会话 %(dom)s 全量重跑的产物校验和是多少？",
    "reg2": "%(dom)s 现在的档位和窗口配置是什么？",
    "tr1": "用户对 %(dom)s 这轮改动的合入时限有什么强调？",
    "tr2": "那个只出现一次的报错码当时是怎么处理的？",
    "fill1": "%(dom)s 的命名约定和注释密度是什么？",
}

# 干扰项正文（共享领域词、不含任何步查询的独占词——hit@窗不是空转）
_DISTRACTOR_TEMPLATES = (
    "%(dom)s 相关的背景资料与历史沿革见仓库文档，与本轮延续任务无直接关系。",
    "%(dom)s 的早期方案与现状不同，仅供了解，不作为延续任务的依据。",
)


def estimate_tokens(text: str) -> int:
    """tok-meter/1（内部口径）：CJK 字符 ×1 + 其余字符 ÷4 进一。

    纯 stdlib 确定性近似，非真分词器——receipts 带 token_meter_version 可对账，
    接真分词器后本函数单点换（两臂同表计量，A/B 比值对计量口径不敏感量级）。
    """
    cjk = sum(1 for ch in text or "" if "\u4e00" <= ch <= "\u9fff")
    other = len(text or "") - cjk
    return cjk + -(-other // 4)


# ── 冻结任务集（确定性生成；sha 与构造说明互证）──────────────────────

def build_tasks() -> list[dict]:
    """构造常数 → 50 条冻结任务（纯函数，索引算术零随机——跨机器逐字节同表）。"""
    tasks = []
    for i in range(N_TASKS):
        k = i + 1
        dom, tool = DOMAINS[i % len(DOMAINS)]
        shape, plan = SHAPES[i // len(DOMAINS)]
        subs = lambda kind: {  # noqa: E731 - 模板参数（serial 参数化保逐任务不同）
            "dom": dom, "tool": tool, "k": k, "d": 30 + k,
            "l": k % 5 + 1, "w": 100 + k,
        }
        facts = []
        for kind in ("reg1", "reg2", "tr1", "tr2", "fill1", "fill2"):
            body = _FACT_TEMPLATES[kind] % subs(kind)
            facts.append({"kind": kind, "id": "tc%03d%s" % (k, kind), "body": body,
                          "regenerable": kind in REGENERABLE_KINDS})
        steps = []
        for j, kind in enumerate(plan, 1):
            fact = next(f for f in facts if f["kind"] == kind)
            steps.append({"step": j, "kind": kind, "query": _QUERY_TEMPLATES[kind] % subs(kind),
                          "expect": fact["id"], "regenerable": fact["regenerable"]})
        tasks.append({
            "id": "tc-%03d" % k, "shape": shape, "domain": dom,
            "facts": facts,
            "distractors": [{"id": "tc%03ddx%d" % (k, n + 1),
                             "body": _DISTRACTOR_TEMPLATES[n] % {"dom": dom}}
                            for n in range(len(_DISTRACTOR_TEMPLATES))],
            "steps": steps,
        })
    return tasks


def tasks_sha256(tasks: list[dict]) -> str:
    """构造常数 + 生成任务集规范 JSON 的 sha256（dataset_sha256 单源：模板/
    常数/公式任何一处改动必翻 sha——构造说明与 sha 互证，不许只改一边）。"""
    payload = {"construction": CONSTRUCTION, "gen_version": GEN_VERSION,
               "tasks": tasks}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def judge_script_sha256() -> str:
    """判定脚本自身 sha256（蓝图 ⑱ 证明口径：任务集+判定脚本 sha256 入 receipts）。"""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


CONSTRUCTION = {
    "gen_version": GEN_VERSION,
    "n_tasks": N_TASKS,
    "window_k": WINDOW_K,
    "budget_tokens": BUDGET_TOKENS,
    "redexp_factor": REDEXP_FACTOR,
    "token_meter": TOKEN_METER_VERSION,
    "domains": [list(d) for d in DOMAINS],
    "shapes": [list(s) for s in SHAPES],
}


# ── 两臂（替身模型口径，见模块 docstring）────────────────────────────

def _mem_row_backend(metas: list[dict]) -> str | None:
    """记忆臂逐查询通道账 → 行级 backend：单档如实记；混档（同任务内逐查询
    不同档）显式标 mixed 不挑一个谎报（harness_judge.mode_from_rows 同款
    推导，行/回执两级同口径）；全空 → None（冷臂同形，回执 mode 由记忆臂
    账自证）。"""
    backends = sorted({m.get("backend") for m in metas if m.get("backend")})
    if len(backends) == 1:
        return backends[0]
    if backends:
        return "mixed:" + "+".join(backends)
    return None


def arm_cold(task: dict) -> dict:
    """冷臂：无记忆 continuation——每步重跑工具链重探索，瞬态事实不可再现即败。

    逐任务行：success（全部步可解）/ tokens（tok-meter/1 全计：查询+重探索）/
    steps（逐步账：查询/重探索/路径）。冷臂零检索，backend=None（回执 mode
    由记忆臂账自证）。fail-fast：撞瞬态步即停（真实代理卡死即止，后续步不再付账）。
    """
    body_by_kind = {f["kind"]: f["body"] for f in task["facts"]}
    steps, tokens, success = [], 0, True
    for st in task["steps"]:
        red = round(REDEXP_FACTOR * estimate_tokens(body_by_kind[st["kind"]]))
        cost = estimate_tokens(st["query"]) + red
        tokens += cost
        ok = st["regenerable"]
        steps.append({"step": st["step"], "kind": st["kind"], "query": st["query"],
                      "expect": st["expect"], "path": "regen",
                      "resolved": ok, "tokens": cost})
        if not ok:
            success = False
            break
    return {"task": task["id"], "success": success, "tokens": tokens,
            "steps": steps, "backend": None}


def arm_memory(task: dict, items: list[dict], body_by_id: dict) -> dict:
    """记忆臂：带记忆 continuation——每步先查记忆（生产 retrieve.search，限窗
    WINDOW_K），期望条目进窗即注入；注入账按**读到期望条目为止的窗口全量实收**
    （token 全计：替身要读完整窗口才能确认答案位置），跨步去重，累计受
    BUDGET_TOKENS 预算截断（① 常驻 ≤200 同轴——预算打满仍读不到 = 不可得）。
    未进窗回退冷臂同款重探索（记忆臂成功集 ⊇ 冷臂，A/B 差全部归因记忆机制）。
    """
    body_by_kind = {f["kind"]: f["body"] for f in task["facts"]}
    steps, tokens, success = [], 0, True
    injected: set[str] = set()
    cum = 0
    metas: list[dict] = []                               # 逐查询通道账（mode 自证源）
    for st in task["steps"]:
        tokens += estimate_tokens(st["query"])          # 提问账（两臂同计）
        meta: dict = {}
        metas.append(meta)
        results = retrieve.search(items, st["query"], limit=WINDOW_K,
                                  scope=task["id"], meta=meta)
        ids = [r["id"] for r in results]
        rank = ids.index(st["expect"]) + 1 if st["expect"] in ids else None
        hit, inj = False, 0
        if rank is not None:
            for r in results[:rank]:                     # 读到期望条目为止
                if r["id"] in injected:
                    continue                             # 跨步已注入，不重复计
                cost = estimate_tokens(body_by_id.get(r["id"], ""))
                if cum + cost > BUDGET_TOKENS:
                    break                                # 预算截断：后面的读不到
                injected.add(r["id"])
                cum += cost
                inj += cost
                if r["id"] == st["expect"]:
                    hit = True
        tokens += inj
        if hit:
            steps.append({"step": st["step"], "kind": st["kind"],
                          "query": st["query"], "expect": st["expect"],
                          "path": "memory", "rank": rank, "resolved": True,
                          "tokens": inj})
            continue
        # 回退：冷臂同款重探索（未进窗/预算截断的记忆 miss）
        red = round(REDEXP_FACTOR * estimate_tokens(body_by_kind[st["kind"]]))
        cost = red
        tokens += cost
        ok = st["regenerable"]
        steps.append({"step": st["step"], "kind": st["kind"], "query": st["query"],
                      "expect": st["expect"], "path": "regen-fallback",
                      "rank": rank, "resolved": ok, "tokens": cost})
        if not ok:
            success = False
            break
    return {"task": task["id"], "success": success, "tokens": tokens,
            "steps": steps, "backend": _mem_row_backend(metas),
            "injected_tokens": cum}


# ── 框架面：通用 A/B 驱动 + 上限表判据（对外可复用）──────────────────

def run_ab(tasks: list[dict], *, cold_arm, mem_arm) -> tuple[list[dict], list[dict]]:
    """通用 A/B 驱动：任务表 × 两臂逐任务跑分（保序）。

    两臂是 callable(task) -> row（row 契约：success: bool / tokens: int，可选
    faithful: bool ㊻ faithfulness 账、backend: str|None）。㊻/㊺ 套件自建任务表
    与两臂后从这里借驱动，判据账走 evaluate_ab。
    """
    return [cold_arm(t) for t in tasks], [mem_arm(t) for t in tasks]


# 上限表判据注册表（上一轮反馈钉定：挂 ⑱/㊺ 判据；㊻ 随表预挂——A/B 借本
# harness，蓝图 §4 ㊻）。阈值与出处逐字挂蓝图 §4 维度节 + §9 判据表行；
# 改判据 = 改蓝图（人工+留痕）再改此处并 bump CRITERIA_VERSION。
CRITERIA_TABLE: dict[str, dict] = {
    "task-continuation": {
        "glyph": "⑱", "grade": "B→A",
        "source": "蓝图 §4 ⑱（docs/超越SOTA蓝图-v3.5.0-设计.md:533-536）"
                  "+ §9 判据表（:1106）",
        "min_success_pp_delta": 15.0,     # 冷/带记忆 A/B ≥+15pp
        "max_token_ratio": 0.70,          # token −30% ⇔ 记忆臂/冷臂 ≤ 0.70
    },
    "xafs": {
        "glyph": "㊺", "grade": "C",
        "source": "蓝图 §4 ㊺（docs/超越SOTA蓝图-v3.5.0-设计.md:902-916）"
                  "+ §9 判据表（:1133）",
        "max_token_ratio": 1.0 / 6.0,     # ≥6× vs naive full-context（冷臂=naive 档）
        "min_success_pp_delta": -2.0,     # 成功率非劣：差 ≤2pp
    },
    "poignancy": {
        "glyph": "㊻", "grade": "C",
        "source": "蓝图 §4 ㊻（docs/超越SOTA蓝图-v3.5.0-设计.md:927-931）"
                  "+ §9 判据表（:1134）",
        "min_success_pp_delta": 10.0,     # 关键损失事件召回 ≥+10pp（success 轴承载）
        "faithfulness_not_worse": True,   # faithfulness 不降（行级 faithful 字段）
    },
}


def evaluate_ab(dim: str, *, cold_rows: list[dict],
                mem_rows: list[dict]) -> dict:
    """A/B 两臂行 → 上限表判据账（dim 挂阈值；未知 dim 显式 ValueError，不猜）。

    标准账：两臂成功率 / Δpp / 两臂 token / token 比 / 节省率，再加 dim 判据的
    *_pass 项；``passed`` = 全过。空任务表不编数（rate=None → 判据不过）。
    """
    if dim not in CRITERIA_TABLE:
        raise ValueError("未挂判据的维度：%s；已挂：%s"
                         % (dim, ", ".join(sorted(CRITERIA_TABLE))))
    spec = CRITERIA_TABLE[dim]

    def rate(rows: list[dict], key: str = "success") -> float | None:
        vals = [r[key] for r in rows if r.get(key) is not None]
        return round(sum(1 for v in vals if v) / len(vals), 4) if vals else None

    s_cold, s_mem = rate(cold_rows), rate(mem_rows)
    delta_pp = (round((s_mem - s_cold) * 100, 2)
                if s_cold is not None and s_mem is not None else None)
    t_cold = sum(r["tokens"] for r in cold_rows)
    t_mem = sum(r["tokens"] for r in mem_rows)
    ratio = round(t_mem / t_cold, 4) if t_cold else None
    checks: dict[str, bool] = {}
    if "min_success_pp_delta" in spec:
        checks["success_pp_delta_pass"] = bool(
            delta_pp is not None and delta_pp >= spec["min_success_pp_delta"])
    if "max_token_ratio" in spec:
        checks["token_ratio_pass"] = bool(
            ratio is not None and ratio <= spec["max_token_ratio"])
    if spec.get("faithfulness_not_worse"):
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


# ── ⑱ task-continuation 套件（种沙盒 → 两臂 → 判据 → receipts）────────

def seed(root: Path, tasks: list[dict]) -> list[dict]:
    """任务表 → detail 条目（生产形态 frontmatter；scope=任务 id——圈层语义）。
    返回 load_detail 后的 items（记忆臂检索宇宙：本任务条目+干扰项）。"""
    rr = rootmod.init_root(root)
    created = paths.today()
    for t in tasks:
        for e in t["facts"] + t["distractors"]:
            fm = harness_judge.entry_fm(e["id"], t["id"], e["body"],
                                        created=created, source="ab-agent-seed")
            rr.write_item(e["id"], fm, e["body"])
    return rr.items()


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑱ task-continuation 的编程入口（分发契约同 evals.dream_delta.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 seed 是就地写）。
    - ``out_dir``：receipts 落盘目录（receipts-ab-agent-<stamp>.json；前缀
      SUITE 消歧，≠ 冻结基准持有方的 receipts-task-continuation-*）。
    - ``limit``：**任务表**切片（前 N 个，开发自验；判据在切片上评估并随回执
      注记——正式口径恒 None=全任务表 50 任务）。
    - 返回 receipts record（判据账在 ``criteria``，两臂逐任务行在 ``runs``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 seed"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    tasks_all = build_tasks()
    tasks = tasks_all if limit is None else tasks_all[:int(limit)]
    items = seed(root, tasks)
    body_by_id = {it["fm"].get("id") or it["name"]: it["body"] for it in items}

    cold_rows, mem_rows = run_ab(
        tasks, cold_arm=arm_cold,
        mem_arm=lambda t: arm_memory(t, items, body_by_id))
    account = evaluate_ab("task-continuation",
                          cold_rows=cold_rows, mem_rows=mem_rows)
    # 回执 mode 实跑自证：记忆臂逐题通道账推导（tools/eval.py build_receipts
    # 同款推导，冷臂无检索不掺账）；全空 → ""，由契约校验拦下。
    backends = sorted({r["backend"] for r in mem_rows if r.get("backend")})
    mode = (backends[0] if len(backends) == 1
            else ("mixed:" + "+".join(backends) if backends else ""))

    notes = (
        "⑱ 冷/带记忆 A/B（M4-G3-2，%s）：冻结 %d 确定性多步工具任务（10 领域×"
        "5 形态，serial 参数化，构造说明=本套件模块 docstring；dataset_sha256="
        "构造常数+生成任务集规范 JSON 的 sha256，judge_script_sha256=判定脚本"
        "字节 sha256——任务集与判定脚本双锚入 receipts）。冷臂=无记忆 "
        "continuation：每步重跑工具链重探索（输出按蒸馏事实 %.1f 倍计），会话"
        "瞬态事实不可再现即任务失败；记忆臂=先查记忆（生产检索，逐查询限窗 %d，"
        "注入按读到期望条目为止的窗口全量实收、跨步去重、累计受 %d token 预算"
        "截断——① 常驻 ≤200 同轴），未进窗回退冷臂同款重探索（记忆臂成功集 ⊇ "
        "冷臂，A/B 差全部归因记忆机制）。token 计量 %s（内部口径：CJK×1+其余"
        "÷4 进一）。**内部口径标注：自建确定性合成任务集（dataset_placeholder="
        "true）+ 脚本判定（零 LLM，answering_model_placeholder=true）——冷臂"
        "失败构造成分=瞬态任务占比（冻结构造，逐任务入账可复核）；同轴超越"
        "宣称挂起（自建自判不支撑超越宣称，公开层 τ²-bench/SWE-bench 官方"
        "评分器 receipts 出来前不升档）。判据挂上限表：≥+15pp ∧ token −30%%"
        "（%s）。检索宇宙=本任务 scope（圈层语义），跨任务干扰留待语料 v2"
        "（外部效度边界）。limit=%s（%s）。"
        % (CRITERIA_VERSION, len(tasks), REDEXP_FACTOR, WINDOW_K,
           BUDGET_TOKENS, TOKEN_METER_VERSION,
           CRITERIA_TABLE["task-continuation"]["source"],
           limit, "任务表切片（开发自验口径）" if limit is not None
           else "全任务表（正式口径）"))

    record = harness_judge.base_record(
        suite=SUITE, dataset=DATASET,
        dataset_version="%s/v1" % DATASET,
        dataset_sha=tasks_sha256(tasks_all), mode=mode,
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 自建确定性合成任务集
    record["metrics"] = {
        "tasks": len(tasks),
        "cold_success_rate": account["cold_success_rate"],
        "mem_success_rate": account["mem_success_rate"],
        "success_delta_pp": account["success_delta_pp"],
        "tokens_cold": account["tokens_cold"],
        "tokens_mem": account["tokens_mem"],
        "token_savings_pct": account["token_savings_pct"],
    }
    record["criteria"] = account
    record["runs"] = {"cold": cold_rows, "memory": mem_rows}   # 两臂逐任务逐步入账
    record["tasks"] = tasks                       # 冻结任务表（与 dataset_sha256 互证）
    record["construction"] = CONSTRUCTION         # 构造常数
    record["gen_version"] = GEN_VERSION
    record["token_meter_version"] = TOKEN_METER_VERSION
    record["judge_script_sha256"] = judge_script_sha256()
    record["limit"] = limit
    record["caliber"] = "internal-regression"     # 内部口径标注（超越主张挂起条款）

    out = harness_judge.write_receipt(record, out_dir, SUITE)
    return {**record, "receipts_path": str(out)}


def render_markdown(account: dict, n_tasks: int) -> str:
    """A/B 摘要（人工可读档）。任务表空不编 0。"""
    na = "n/a"
    lines = [
        "| 臂 | 成功率 | tokens |",
        "|---|---|---|",
        "| 冷（无记忆重探索） | %s | %s |" % (
            na if account["cold_success_rate"] is None
            else "%.4f" % account["cold_success_rate"], account["tokens_cold"]),
        "| 记忆（注入窗口） | %s | %s |" % (
            na if account["mem_success_rate"] is None
            else "%.4f" % account["mem_success_rate"], account["tokens_mem"]),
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
        description="记忆生态 · ⑱ 冷/带记忆 A/B runner（M4-G3-2；可复用给 "
                    "㊻ 效用 A/B 与 ㊺ xafs）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**任务表**切片（前 N 个；缺省=None=全任务表 "
                         "%d 任务——正式口径；判据在切片上评估并随回执注记）"
                         % N_TASKS)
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
    except (RuntimeError, ValueError) as exc:   # 构造失账/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("⑱ task-continuation A/B · %d 任务（构造 sha %s…）"
          % (record["metrics"]["tasks"], record["dataset_sha256"][:12]))
    print(render_markdown(c, record["metrics"]["tasks"]))
    print("  判据 %s（%s，挂上限表 ⑱）" % ("PASS" if c["passed"] else "FAIL",
                                          c["version"]))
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
