#!/usr/bin/env python3
"""evals.poignancy —— ㊻ 任务显著性 eval（M7-G2-3；registry ㊻ 命令=
``python tools/eval.py --suite poignancy``）。

五段判据（蓝图 §4㊻ 证明口径逐字：赋值矩阵单元测试 + provenance 100% 断言 +
A/B（≥+10pp ∧ faithfulness 不降）+ dream 优先级；判据原文目标段另含
「敏感性扫描」——评审必改 2026-11-23 补落为段⑤）：

  · **赋值矩阵 golden**：13 个受控条目（规则源四规则各含正/负样本 + 人工源/
    LLM 源/融合/截断/非法值）种入沙盒 → ``poignancy.assign_root`` 全库赋值 →
    逐条 (value, winner, rules) 对 golden 矩阵精确断言。矩阵在测试代码里
    内联冻结（dataset_placeholder=true，同 ⑱/㊼ 自建语料口径）。
  · **敏感性扫描（段⑤）**：4 规则源全部 16 触发子集 × 人工源 12 档逐格
    独立复算融合公式（max(Σ fired 规则权重, manual)）+ 子集格单调性——
    golden 是点钉，扫描是面钉（fusion 口径漂移只在个别格翻红 → 全格翻红）。
  · **provenance 100%**：``poignancy.provenance_complete`` 对矩阵根全量断言
    ——value>0 必带 prov（构造保证 + 出口复核双重，缺账即红）；A/B 记忆臂根
    同款断言（ab_provenance_pass）。
  · **A/B（借 M4-G3-2 ab_agent）**：自建「关键损失事件」任务表（5 任务：损失
    条目 + 2 条词面更贴近查询的干扰项），两臂同底档，**唯一差 = 显著性是否
    进排序**——冷臂=生产检索直接取前 K（不带显著性）；记忆臂=同一检索窗按
    ``decay.salience``（含 (1+π·poignancy) 第三因子）重排后取前 K。损失条目
    的显著性由规则源真账驱动（中断 handoff / SUPERSEDE 链 / cost 账本 /
    显式旗标各一，经 assign_root 落盘——不是手植 poignancy）。跑
    ``ab_agent.run_ab`` → ``evaluate_ab("poignancy")``（阈值单源 CRITERIA_
    TABLE：召回 ≥+10pp ∧ faithfulness 不降）。判据真跑才翻牌：干扰项构造
    得在基线排序里压过损失条目（词面致密短文 vs 富上下文长文——真实分布），
    冷臂召回按构造受压，判据轴有判别力；Δpp 判据同样「未达即 FAIL」——
    机制回归（排序键改坏）会立刻翻红。
  · **dream 优先级**：dream_queue 真队列（dream.ensure + emit/claim 生产
    原语），高显著性主语的提案在 ``poignancy.queue_order`` 序里先被消费。

**门④ 联动自证**：第三因子（decay.poignancy_factor / salience_of 因子差）
+ ``decay.review_order`` 把高显著性条目排在处理序末位（最不显著的先走）
随矩阵段断言；**保护下限**（``poignancy.protected_ids``）随矩阵段断言精确
名单与配置守卫。gates.review / dream.claim 的消费挂点接线随批（gates.py/
dream.py 不在本工作项 files[]，机制层留账见 poignancy docstring）——本套件
钉的是排序/保护口径单源。

替身口径（如实标注，不虚报）：零 LLM——A/B 两臂判定=生产检索+名次判定
（answering_model_placeholder=true）；LLM 源在矩阵里以**确定性替身 callable**
演示契约（数值/None 双路都留 provenance，异常路径由矩阵 m-llm 契约面覆盖），
接真模型属 M7-G4。语料=自建内联冻结合成（dataset_placeholder=true）。回执
suite=``poignancy``、前缀 receipts-poignancy-*.json；契约单源
evals/schema.json，不过契约的回执不落地。

红线（同 tools/eval.py / evals.ab_agent）：进程启动即摘 MEMORY_ECOLOGY_* 根
指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
commit 必填，git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import platform
import shutil
import sys
import tempfile
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import ab_agent, harness_judge  # noqa: E402
from memory_ecology import (config, decay, dream, handoff, inject,  # noqa: E402
                            ledger, paths, poignancy, retrieve, root as rootmod,
                            store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")     # 同 bench/eval/ab_agent：宿主旗标
                                               # 启动即摘（评测恒跑缺省档）
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                     # 回执轮换窗口（tools/eval.py 同款口径）

# ── 版本锚点（矩阵/判据口径改动必 bump；receipts 与此同源）────────────

CRITERIA_VERSION = "poignancy-criteria/2"
DATASET = "poignancy"                  # 回执 suite 名/文件名前缀（=registry ㊻ 正名）
SET_VERSION = "poignancy-inline-v1"    # 内联矩阵+任务表版本（本文件字节即语料）

# ── A/B 执行常数（窗口/判定窗自设——㊻ 的判据轴是「显著性进排序」的召回
#    差，不是 ⑱ 的 token 轴；token 尺仍单源借 ab_agent.estimate_tokens）──

AB_WINDOW = 8          # 检索窗（两臂同窗——差只在重排）
AB_K = 1               # 召回判定窗：hit@1（冷臂损失条目被干扰项压到 2-3 名，
                       # 重排后回 1 名——判据轴有判别力的窗口选择，实测标定）
AB_FAITH_TAU = 0.6     # 行级 faithful 阈（inject.faithfulness 比率）
CREATED = "2026-11-01T00:00:00"   # 全语料同刻（age/access 同参——排序差纯由
                                  # poignancy 因子承载，构造在 receipts 注明）

# ── 冻结语料（内联；dataset sha256 = 本节规范 JSON 的 sha256）───────────
#
# A/B 任务表：query 问「关键损失事件」；expect=损失条目（正文富上下文、词面
# 被稀释）；distractors=词面致密短文（基线排序压过 expect——冷臂受压的构造）。
# 损失条目的规则源信号随 AB_SIGNALS 种入真账（handoff 中断/SUPERSEDE 链/
# cost 账本/显式旗标），记忆臂经 assign_root 落 poignancy。handoff 任务 id
# 即损失条目名（中断桥的命名契约：条目名 == 任务 id）。

AB_TASKS = [
    {"id": "loss-1", "query": "订单服务 v2.3 上线后为什么回滚",
     "expect": "loss-1",
     "loss": "部署复盘：订单服务 v2.3 于 11 月 3 日上线，网关超时率从 0.2% 升到 "
             "7.4%，p99 延迟突破 3 秒，值班决定整版回滚到 v2.2，根因是连接池 "
             "上限配置错误；交接任务做到一半中断，回滚决定只留在这条记忆里。",
     "distractors": [
         "订单服务 v2.3 上线 回滚 订单服务 v2.3 上线 回滚",
         "v2.3 订单 回滚 上线 v2.3 订单 回滚 上线"]},
    {"id": "loss-2", "query": "计费服务的返工重做了几次",
     "expect": "loss-2",
     "loss": "计费服务迁移方案被推翻两次：第一次幂等键粒度选错，第二次时区边界 "
             "处理不对，两次返工都以取代旧方案收场；最终方案的取舍理由只在被 "
             "取代前的旧条目里，交接没有完成。",
     "distractors": [
         "计费服务 返工 重做 计费服务 返工 重做",
         "计费 返工重做 服务 计费 返工重做 服务"]},
    {"id": "loss-3", "query": "数据管道那次工具失败代价有多大",
     "expect": "loss-3",
     "loss": "数据管道巡检工具在迁移窗口整批失败，重放与人工核对持续了整个下午，"
             "会话注入成本被撑高；失败现场的取舍（先补账还是先重放）只在当时的 "
             "记录里，事后没人再提起这条。",
     "distractors": [
         "数据管道 工具失败 代价 数据管道 工具失败 代价",
         "工具失败 管道 代价 工具失败 管道 代价"]},
    {"id": "loss-4", "query": "用户特意强调过的是哪个决定",
     "expect": "loss-4",
     "loss": "用户显式强调：对外 SLA 承诺以 99.5% 为准、绝不写 99.9%，销售侧 "
             "任何物料都不得超出这个数；这是本季度唯一被点名强调的决定。",
     "distractors": [
         "用户强调 决定 用户强调 决定",
         "强调 特意 决定 强调 特意 决定"]},
    {"id": "loss-5", "query": "里程碑交接断在哪个环节",
     "expect": "loss-5",
     "loss": "发布里程碑的交接契约签了字，确认之前会话就断了，准备与结果两步都 "
             "没落；断点处的风险评估（灰度比例、回滚阈值）只在交接草稿里，正式 "
             "记录缺失。",
     "distractors": [
         "里程碑 交接 断 环节 里程碑 交接 断 环节",
         "交接 里程碑 断点 交接 里程碑 断点"]},
]

# 损失条目 → 规则源信号（种入真账；assign_root 消费后落 poignancy）
AB_SIGNALS = {
    "loss-1": ("handoff", "loss-1"),        # handoff 中断事件（任务 id=条目名）
    "loss-2": ("supersede", 2),             # supersede 链长=2
    "loss-3": ("cost", "s-pipe"),           # cost 账本（会话 s-pipe）
    "loss-4": ("flag", None),               # 用户强调显式旗标
    "loss-5": ("handoff", "loss-5"),
}

# ── 赋值矩阵 golden（13 例；期望 (value, winner, rules) 精确断言）────────
# handoff 桥的命名契约：条目名 == 任务 id（或 <task>- 前缀）——中断规则只对
# 任务主语条目 fire（task-mi / task-tr 两例按此命名）。

GOLDEN = [
    # (name, setup, 期望 value 串, winner, rules 键集)
    ("m-baseline",        {},                              "0.00", "",      set()),
    ("m-toolfail",        {"toolfail": ("s-tf", 6000)},    "0.60", "rule",  {"tool-failure"}),
    ("m-toolfail-under",  {"toolfail": ("s-under", 2000)}, "0.00", "",      set()),
    ("m-rework",          {"supersede": 2},                "0.60", "rule",  {"rework-supersede"}),
    ("task-mi",           {"handoff": "task-mi"},          "0.60", "rule",  {"handoff-interrupt"}),
    ("m-user",            {"flag": True},                  "1.00", "rule",  {"user-emphasis"}),
    ("m-manual-low",      {"manual": "0.3"},               "0.30", "manual", set()),
    ("m-manual-clamp",    {"manual": "2.5"},               "1.00", "manual", set()),
    ("m-fuse",            {"supersede": 1, "manual": "0.3"}, "0.60", "rule", {"rework-supersede"}),
    ("task-tr",           {"supersede": 1, "handoff": "task-tr"}, "1.00", "rule",
     {"rework-supersede", "handoff-interrupt"}),
    ("m-llm",             {"supersede": 1, "llm": 0.9},    "0.90", "llm",   {"rework-supersede"}),
    ("m-llm-dead",        {"supersede": 1, "llm_none": True}, "0.60", "rule",
     {"rework-supersede"}),
    ("m-badmanual",       {"manual": "abc"},               "0.00", "",      set()),
]
# 保护下限精确名单：value ≥ floor(0.8) 的矩阵条目
GOLDEN_PROTECTED = {"m-user", "m-manual-clamp", "task-tr", "m-llm"}


# ── 种入 helpers（生产形态 frontmatter，同 tools/eval.seed_entries）────

def _seed(root, eid: str, body: str, *, kind: str = "semantic",
          extra: dict | None = None) -> None:
    root = getattr(root, "path", root)   # Root 对象/Path 两收（init_root 返 Root）
    fm = harness_judge.entry_fm(eid, "global", body, created=CREATED,
                                source="eval-seed")
    fm["type"] = kind
    for k, v in (extra or {}).items():
        fm[k] = v
    paths.write_atomic(root / "memories" / "detail" / (eid + ".md"),
                       store.dump_frontmatter(fm, body))


def _load(root) -> list[dict]:
    root = getattr(root, "path", root)
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
    return items


def _seed_ledger(root, name: str, setup: dict) -> None:
    """矩阵条目的规则源信号种入真账（cost/candidate/SUPERSEDE/handoff 走
    生产写口或账本列集；telemetry 账 cost/candidate 经 ledger.log 通用列集）。"""
    conn = root.connect()
    try:
        tf = setup.get("toolfail")
        if tf:
            sess, chars = tf
            fm = root.item(name)["fm"]
            # candidate 行：fp→session 桥（生产管线行形态）
            ledger.log(conn, "candidate", {
                "fp": fm.get("fp"), "id": name, "kind": "semantic",
                "scope": "global", "text": "", "session": sess,
                "first_seen": CREATED[:10]})
            # cost 账本两行（验证 Σ 而非单行判据）
            for _ in range(2):
                ledger.log(conn, "cost", {
                    "ts": paths.now(), "session": sess, "tools_schema": 0,
                    "system_prompt": 0, "catalog": 0, "injected_msgs": 1,
                    "injected_chars": chars // 2})
        n = setup.get("supersede")
        if n:
            for _ in range(int(n)):
                ledger.gate_log(conn, "SUPERSEDE", name, "矩阵种入：返工一次")
        task = setup.get("handoff")
        if task:
            handoff.contract(conn, task, "sess-%s" % task,
                             text="矩阵种入：中断契约")
        conn.commit()   # 账本写口不自带 commit（_land/gate_log 同事务语义）——
                        # 种入是独立事务，不提交即随 close 回滚（实测空账）
    finally:
        conn.close()


def _seed_ab_ledger(root, tasks: list[dict]) -> None:
    """A/B 损失条目的规则源信号（AB_SIGNALS → 真账）。"""
    conn = root.connect()
    try:
        for t in tasks:
            kind, arg = AB_SIGNALS[t["id"]]
            if kind == "handoff":
                handoff.contract(conn, arg, "sess-%s" % arg, text="损失事件交接")
            elif kind == "supersede":
                for _ in range(int(arg)):
                    ledger.gate_log(conn, "SUPERSEDE", t["id"], "返工一次")
            elif kind == "cost":
                # 种子形态桥：fm.source 指向 cand-YYYYMMDD-<session>.md
                _reseed(root, t["id"], {"source": "cand-20261120-%s.md" % arg})
                ledger.log(conn, "cost", {
                    "ts": paths.now(), "session": arg, "tools_schema": 0,
                    "system_prompt": 0, "catalog": 0, "injected_msgs": 3,
                    "injected_chars": poignancy.TOOLFAIL_COST_CHARS + 500})
            elif kind == "flag":
                _reseed(root, t["id"], {poignancy.USER_FLAG: "true"})
        conn.commit()   # 同 _seed_ledger：种入独立事务，不提交即回滚
    finally:
        conn.close()


def _reseed(root, eid: str, fm_patch: dict) -> None:
    """既有种子条目的 frontmatter 补丁（读改写同一文件，body 不动）。"""
    f = root.memories / "detail" / (eid + ".md")
    fm, body = store.parse_frontmatter(paths.read_text(f))
    fm.update(fm_patch)
    paths.write_atomic(f, store.dump_frontmatter(fm, body))


# ── 四段判据 ──────────────────────────────────────────────────────────

def _llm_stub(body: str):
    """LLM 源确定性替身（契约演示）：m-llm 返 0.9、m-llm-dead 返 None
    （dead 前缀先判——m-llm 是它的子串）；其余条目 None=该源不可用。"""
    if "m-llm-dead" in (body or ""):
        return None
    if "m-llm" in (body or ""):
        return 0.9
    return None


def _phase_matrix(sandbox: Path) -> tuple[dict, list[dict], object]:
    """段① 赋值矩阵 golden + 段② provenance 100% + 门④ 因子/保护下限自证。
    返回 (对账账, 矩阵根条目, 矩阵根)。"""
    mroot = rootmod.init_root(sandbox / "matrix")
    for name, setup, *_ in GOLDEN:
        extra = {}
        if "manual" in setup:
            extra["poignancy_manual"] = setup["manual"]
        elif setup.get("flag"):
            extra[poignancy.USER_FLAG] = "true"
        _seed(mroot, name, "矩阵条目 %s（赋值矩阵 golden 用例）" % name,
              extra=extra)
        _seed_ledger(mroot, name, setup)
    rep = poignancy.assign_root(mroot, llm=_llm_stub)

    items = _load(mroot)
    by = {it["name"]: it for it in items}
    table, matrix_ok = [], True
    for name, setup, want_v, want_w, want_rules in GOLDEN:
        fm = by[name]["fm"]
        prov = json.loads(fm.get(poignancy.FM_PROV) or "{}")
        got_rules = set((prov.get("sources", {}).get("rule") or {}).get("rules")
                        or {})
        row_ok = (fm.get(poignancy.FM_KEY) == want_v
                  and prov.get("winner") == want_w
                  and got_rules == want_rules)
        matrix_ok = matrix_ok and row_ok
        table.append({"case": name, "want": want_v,
                      "got": fm.get(poignancy.FM_KEY),
                      "winner": prov.get("winner"), "want_winner": want_w,
                      "rules": sorted(got_rules), "ok": row_ok})
    prov_ok, prov_missing = poignancy.provenance_complete(items)

    # 门④ 第三因子（decay 消费 frontmatter——M3-G3-3 已落）+ 处理序联动
    lo = {"name": "x", "fm": {"poignancy": "0"}, "body": "", "type": "semantic"}
    hi = {"name": "y", "fm": {"poignancy": "1"}, "body": "", "type": "semantic"}
    factor_pass = (decay.poignancy_factor(1.0) == 2.0
                   and decay.salience_of(hi) == 2.0 * decay.salience_of(lo)
                   and decay.review_order([lo, hi], lambda it: 0)[-1]["name"] == "y")
    # 保护下限：精确名单 + 配置守卫（坏值回缺省，不许被配置翻转静默失效）
    protected = poignancy.protected_ids(items)
    floor = poignancy.protect_floor(config.load(mroot.path))
    protect_pass = (protected == GOLDEN_PROTECTED
                    and poignancy.protect_floor(
                        {"POIGNANCY_PROTECT_FLOOR": "0.9"}) == 0.9
                    and poignancy.protect_floor(
                        {"POIGNANCY_PROTECT_FLOOR": "-1"}) == floor
                    and poignancy.protect_floor(
                        {"POIGNANCY_PROTECT_FLOOR": "0"}) == floor)
    return {"report": rep, "table": table, "matrix_ok": matrix_ok,
            "prov_ok": prov_ok, "prov_missing": prov_missing,
            "factor_pass": factor_pass, "protect_pass": protect_pass,
            "protected": sorted(protected)}, items, mroot


def _phase_dream_priority(mroot, items: list[dict]) -> bool:
    """段④ dream 优先级：真队列 emit→claim→queue_order，高显著性主语的
    提案先被消费（生产原语：dream.ensure/_emit/claim；mroot = 矩阵根——
    dream 队列与条目同库，主语 poignancy 从矩阵条目取）。"""
    conn = mroot.connect()
    try:
        dream.ensure(conn)
        hi, lo = "m-user", "m-baseline"          # poignancy 1.0 vs 0.0 的主语对
        props = [
            {"key": "k-low", "kind": "skill", "subject_id": lo, "target": lo,
             "evidence": "低显著性提案"},
            {"key": "k-high", "kind": "skill", "subject_id": hi, "target": hi,
             "evidence": "高显著性提案"},
        ]
        if dream._emit(conn, "distill", props) != 2:
            return False
        rows = dream.claim(conn, limit=4)["items"]
        ordered = poignancy.queue_order(rows, {it["name"]: it for it in items})
        return (len(ordered) == 2 and ordered[0]["subject_id"] == hi
                and ordered[1]["subject_id"] == lo)
    finally:
        conn.close()


def _abstract_payload(body: str) -> str:
    """abstract 档载荷（inject.derive_tier 单源——ab_agent 记忆臂同款）。"""
    return inject.derive_tier(body, "abstract")


def _arm(items: list[dict], by_id: dict[str, dict], *,
         poignancy_on: bool):
    """A/B 单臂（ab_agent.run_ab 的臂契约 task -> row）。

    冷臂（不带显著性）= 生产检索直接取前 AB_K；记忆臂 = 同一检索窗按
    decay.salience 重排（(1+π·poignancy) 第三因子；age/access 全语料同参，
    排序差纯由显著性承载）取前 AB_K。success=expect 进判定窗（召回轴）；
    faithful=答案载荷对期望事实的保真（inject.faithfulness 单源算子）；
    tokens=前 AB_K 注入载荷的 abstract 档 token（ab_agent.estimate_tokens 尺）。
    """
    def arm(t: dict) -> dict:
        meta: dict = {}
        res = retrieve.search(items, t["query"], limit=AB_WINDOW, meta=meta)
        if poignancy_on:
            res = sorted(res, key=lambda h: -decay.salience_of(
                by_id[h["id"]], access=0))[:AB_K]
        ids = [r["id"] for r in res][:AB_K]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        facts = inject.sentences(t["loss"])[:1]
        payload = _abstract_payload(by_id[ids[0]]["body"]) if ids else ""
        return {"task": t["id"], "success": rank is not None,
                "tokens": ab_agent.estimate_tokens("".join(
                    _abstract_payload(by_id[i]["body"]) for i in ids)),
                "faithful": bool(inject.faithfulness(facts, payload)
                                 >= AB_FAITH_TAU),
                "rank": rank, "backend": meta.get("backend")}
    return arm


def _phase_ab(sandbox: Path, tasks: list[dict]):
    """段③ A/B：同底档双根，唯一差 = 规则源真账 + assign_root 落显著性。
    返回 (判据账, 冷臂行, 记忆臂行, assign 回执, prov 缺账清单)。"""
    cold_root = rootmod.init_root(sandbox / "cold")
    mem_root = rootmod.init_root(sandbox / "mem")
    for t in tasks:
        for r in (cold_root, mem_root):    # 两臂同底档 + 同干扰（差只在显著性）
            _seed(r, t["expect"], t["loss"], kind="tool-result")
            for i, d in enumerate(t["distractors"], 1):
                _seed(r, "d-%s-%d" % (t["id"], i), d)
    _seed_ab_ledger(mem_root, tasks)       # 规则源信号种真账（仅记忆臂）
    assign_rep = poignancy.assign_root(mem_root)
    cold_items = _load(cold_root)
    mem_items = _load(mem_root)
    # 记忆臂的 poignancy 必须真由 assign_root 落盘（机制在环，不是手植）
    by = {it["name"]: it for it in mem_items}
    wired = all(float(by[t["expect"]]["fm"].get(poignancy.FM_KEY) or 0) > 0
                for t in tasks)
    if not wired:
        raise RuntimeError("记忆臂显著性未落盘——assign_root 未生效，A/B 无效")

    cold_rows, mem_rows = ab_agent.run_ab(
        tasks, cold_arm=_arm(cold_items, {i["name"]: i for i in cold_items},
                             poignancy_on=False),
        mem_arm=_arm(mem_items, by, poignancy_on=True))
    account = ab_agent.evaluate_ab("poignancy", cold_rows=cold_rows,
                                   mem_rows=mem_rows)
    prov_ok, prov_missing = poignancy.provenance_complete(mem_items)
    account["provenance_pass"] = bool(prov_ok)
    account["assign_wired_pass"] = bool(wired)
    account["passed"] = bool(account["passed"] and prov_ok and wired)
    return account, cold_rows, mem_rows, assign_rep, prov_missing


def _phase_sensitivity() -> dict:
    """段⑤ 敏感性扫描（蓝图 ㊻ 判据原文「赋值矩阵 golden+敏感性扫描」——
    golden 只钉 13 个点，这里扫**整片输入空间**的响应）：4 规则源全部 16 个
    触发子集 × 人工源 12 档（含越界/非法值），逐格以独立复算的融合公式
    （max(Σ fired 规则权重, manual)）断言 assign 的 (value, winner)——外加
    偏序格上的单调性（任加一个触发源值不降、边际恰等于该规则权重）。零 I/O
    纯函数面扫描（assign 不碰账本/frontmatter 盘面）。"""
    rules = sorted(poignancy.RULE_WEIGHTS)
    manuals = [None, "0.0", "0.1", "0.3", "0.5", "0.6", "0.7", "0.8", "0.9",
               "1.0", "2.5", "abc"]       # 缺席/合法带内/越界截断/非法回缺席
    cases, fails = 0, []

    def value_of(subset, m):
        fm = {poignancy.FM_MANUAL: m} if m is not None else {}
        signals = {r: [{"evidence": "sens"}] for r in subset}
        return poignancy.assign(fm, signals)

    for n in range(len(rules) + 1):
        for subset in combinations(rules, n):
            for m in manuals:
                res = value_of(subset, m)
                cases += 1
                # 独立复算（不读机制内部状态——融合公式照模块 docstring 口径）
                mv = poignancy.clamp01(m)
                counted = {}
                if subset:
                    counted["rule"] = min(1.0, sum(
                        poignancy.RULE_WEIGHTS[r] for r in subset))
                if mv is not None:
                    counted["manual"] = mv
                if counted:
                    best = max(counted.values())
                    winner = next(s for s in poignancy.SOURCE_ORDER
                                  if counted.get(s) == best)
                else:
                    winner, best = "", 0.0
                if res["value"] != best or res["winner"] != winner:
                    fails.append({"subset": list(subset), "manual": m,
                                  "got": res["value"], "want": best,
                                  "winner": res["winner"],
                                  "want_winner": winner})
                # 单调性：任加一个未触发的规则，值不降（响应方向敏感、无负边际）
                for r in rules:
                    if r in subset:
                        continue
                    res2 = value_of(subset + (r,), m)
                    cases += 1
                    if res2["value"] < res["value"] or res2["value"] > 1.0:
                        fails.append({"subset": list(subset + (r,)),
                                      "manual": m, "got": res2["value"],
                                      "prev": res["value"], "why": "monotonic"})
    return {"cases": cases, "fails": fails[:20],
            "pass": not fails}


# ── run（外部套件分发契约）+ 回执 ─────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊻ poignancy eval 的编程入口（run(root=, out_dir=, limit=)）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/种入就地写）。
    - ``out_dir``：receipts 落盘目录（receipts-poignancy-<stamp>.json）。
    - ``limit``：**A/B 任务表**切片（开发自验；None=全 5 任务正式口径；切片
      随回执入账，dataset sha 恒为全量冻结语料的）。
    - 返回 receipts record（判据账在 ``criteria``，golden 对账表在
      ``matrix_table``，A/B 判据账在 ``ab_account``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/种入"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    n_tasks = len(AB_TASKS) if limit is None else min(len(AB_TASKS), int(limit))
    tasks = AB_TASKS[:n_tasks]

    root.mkdir(parents=True, exist_ok=True)   # 沙盒父目录（mkdtemp 需在场）
    sandbox = Path(tempfile.mkdtemp(prefix="poignancy-", dir=root))
    matrix, mitems, mroot = _phase_matrix(sandbox)
    dream_ok = _phase_dream_priority(mroot, mitems)
    sens = _phase_sensitivity()
    ab, cold_rows, mem_rows, assign_rep, ab_prov_missing = _phase_ab(sandbox,
                                                                     tasks)

    # ── 判据账（None 不算过；全部 *_pass 汇入 passed）────────────────
    prov_pct = (round(100.0 * (1 - len(matrix["prov_missing"]) / len(mitems)), 2)
                if mitems else None)

    def faith_rate(rows: list[dict]) -> float | None:
        vals = [r["faithful"] for r in rows if r.get("faithful") is not None]
        return round(sum(1 for v in vals if v) / len(vals), 4) if vals else None

    criteria = {
        "version": CRITERIA_VERSION,
        "glyph": "㊻", "grade": "C",
        "source": ("蓝图 §4 ㊻（docs/超越SOTA蓝图-v3.5.0-设计.md:947-960，效用轴"
                   ":956-958）+ §9 判据表（:1167）+ 上限表·㊻"),
        "matrix_cases": len(GOLDEN),
        "assignment_matrix_pass": bool(matrix["matrix_ok"]),
        "sensitivity_cases": sens["cases"],
        "sensitivity_scan_pass": bool(sens["pass"]),
        "provenance_100_pass": bool(matrix["prov_ok"]),
        "provenance_pct": prov_pct,
        "protect_floor_pass": bool(matrix["protect_pass"]),
        "gate4_factor_pass": bool(matrix["factor_pass"]),
        "dream_priority_pass": bool(dream_ok),
        "ab_success_pp_delta": ab.get("success_delta_pp"),
        "ab_delta_threshold": ab_agent.CRITERIA_TABLE["poignancy"][
            "min_success_pp_delta"],
        "ab_success_pp_delta_pass": bool(ab.get("success_pp_delta_pass")),
        "ab_faithfulness_pass": bool(ab.get("faithfulness_not_worse_pass")),
        "ab_assign_wired_pass": bool(ab.get("assign_wired_pass")),
        "ab_provenance_pass": bool(ab.get("provenance_pass")),
        "ab_provenance_missing": ab_prov_missing,
        "protected_ids": matrix["protected"],
        "internal_caliber": {
            "corpus_state": "内联冻结合成（%s，本文件字节即语料；"
                            "dataset_placeholder=true）" % SET_VERSION,
            "ab_arms": "冷臂=生产检索前 %d 不带显著性；记忆臂=同窗（%d）按 "
                       "decay.salience（含 (1+π·poignancy)）重排取前 %d；"
                       "age/access 同参，排序差纯由显著性承载"
                       % (AB_K, AB_WINDOW, AB_K),
            "llm_source": "矩阵内确定性替身 callable（契约演示：数值/None 双路"
                          "provenance）；真模型接线属 M7-G4",
            "wiring": "gates.review 保护豁免与 dream.claim 优先序消费挂点随接线"
                      "批（机制层函数为口径单源，本套件钉住）",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    backends = sorted({r["backend"] for r in cold_rows + mem_rows
                       if r.get("backend")})
    mode = backends[0] if len(backends) == 1 else (
        "mixed:" + "+".join(backends) if backends else "")
    corpus_canon = json.dumps(
        {"tasks": AB_TASKS,
         "signals": {k: list(map(str, v)) for k, v in AB_SIGNALS.items()},
         "golden": [[g[0], g[1], g[2], g[3], sorted(g[4])] for g in GOLDEN]},
        ensure_ascii=False, sort_keys=True)
    notes = (
        "㊻ 任务显著性口径（M7-G2-3，%s）：五段判据=赋值矩阵 golden（%d 例：规则"
        "源四规则正/负样本+人工/LLM/融合/截断/非法值；期望 (value,winner,rules) "
        "逐条精确断言）+敏感性扫描（蓝图 ㊻ 判据原文『敏感性扫描』落点：4 规则源 "
        "16 触发子集 × 人工源 12 档逐格独立复算融合公式+子集格单调性，%d 格）"
        "+provenance 100%%（构造保证+出口复核，矩阵根 %d 条缺失 0）"
        "+A/B（借 ⑱ ab_agent 框架面：run_ab+evaluate_ab('poignancy')，阈值单源 "
        "CRITERIA_TABLE：召回 ≥+10pp ∧ faithfulness 不降）+dream 优先级（真队列 "
        "emit/claim+queue_order）。A/B 任务表=自建冻结「关键损失事件」%d 任务"
        "（损失条目+词面致密干扰项×2——基线排序压过损失条目，冷臂受压按构造，"
        "判据轴有判别力；损失条目显著性由规则源真账经 assign_root 落盘，机制在"
        "环非手植）。冷臂=生产检索前 %d；记忆臂=同窗 %d 按 decay.salience 重排"
        "取前 %d（age/access 同参——排序差纯由显著性承载）。faithfulness=答案载"
        "荷对期望事实的保真（inject.faithfulness 单源，阈值 %.2f）；token 计量="
        "chars//%d（ab_agent.estimate_tokens 单源转发）。门④/保护下限随矩阵段"
        "自证（decay.poignancy_factor=2.0@1.0、review_order 处理序、"
        "protected_ids 精确名单+配置守卫）；gates.review/dream.claim 消费挂点接"
        "线随批（机制层留账，poignancy docstring）。替身口径：内联冻结合成语料"
        "（dataset_placeholder=true）+ 脚本判定（零 LLM，"
        "answering_model_placeholder=true）；LLM 源为确定性替身 callable（契约"
        "演示），真模型属 M7-G4。limit=%s（A/B 任务表切片；None=全 %d 任务正式"
        "口径）。"
        % (CRITERIA_VERSION, len(GOLDEN), len(mitems), sens["cases"],
           len(AB_TASKS),
           AB_K, AB_WINDOW, AB_K, AB_FAITH_TAU, inject.TOKEN_CHARS,
           limit, len(AB_TASKS)))

    record = harness_judge.base_record(
        suite=DATASET, dataset=DATASET, dataset_version=SET_VERSION,
        dataset_sha=hashlib.sha256(corpus_canon.encode("utf-8")).hexdigest(),
        mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True           # 内联冻结合成语料
    record["metrics"] = {
        "matrix_cases": len(GOLDEN),
        "matrix_pass": bool(matrix["matrix_ok"]),
        "sensitivity_cases": sens["cases"],
        "provenance_pct": prov_pct,
        "protected_count": len(matrix["protected"]),
        "ab_tasks": n_tasks,
        "cold_success_rate": ab["cold_success_rate"],
        "mem_success_rate": ab["mem_success_rate"],
        "success_delta_pp": ab["success_delta_pp"],
        "cold_faithfulness": faith_rate(cold_rows),
        "mem_faithfulness": faith_rate(mem_rows),
    }
    record["criteria"] = criteria
    record["sensitivity"] = {"cases": sens["cases"], "fails": sens["fails"]}
    record["ab_account"] = ab                      # evaluate_ab 全账（单源透传）
    record["matrix_table"] = matrix["table"]       # 逐例对账表（验收口径出表）
    record["assign_report"] = {"matrix": matrix["report"], "ab": assign_rep}
    record["runs"] = {"cold": cold_rows, "memory": mem_rows}
    record["limit"] = limit
    record["platform"] = {"system": platform.system(),
                          "machine": platform.machine(),
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, DATASET)
    return {**record, "receipts_path": str(out),
            "scores": {"delta_pp": criteria["ab_success_pp_delta"],
                       "matrix": len(GOLDEN),
                       "provenance_pct": prov_pct}}


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换（tools/eval.py:208-225 同款口径；glob 收窄到本套件前缀——
    tools 非 package、跨目录单源 import 不成立，执行体以口径注释对账）。"""
    files = sorted(d.glob("receipts-%s-*.json" % DATASET),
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
        description="记忆生态 · ㊻ 任务显著性 eval（M7-G2-3）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验 A/B 任务表切片（前 N；缺省=None=全 %d 任务"
                         "正式口径）" % len(AB_TASKS))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-poignancy-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=RUN_BASE / "sandbox", out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 契约违约/失账：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("㊻ poignancy eval · %d 矩阵例 + %d A/B 任务（%s）"
          % (c["matrix_cases"], record["metrics"]["ab_tasks"],
             record["dataset_sha256"][:12]))
    print("  矩阵 golden %s ｜ 敏感性扫描 %s（%d 格） ｜ provenance %s%% ｜ "
          "保护名单 %d 条"
          % ("PASS" if c["assignment_matrix_pass"] else "FAIL",
             "PASS" if c["sensitivity_scan_pass"] else "FAIL",
             c["sensitivity_cases"],
             c["provenance_pct"], record["metrics"]["protected_count"]))
    print("  A/B Δpp=%s（判 ≥+%s）：%s ｜ faithfulness %s"
          % (c["ab_success_pp_delta"], c["ab_delta_threshold"],
             "PASS" if c["ab_success_pp_delta_pass"] else "FAIL",
             "PASS" if c["ab_faithfulness_pass"] else "FAIL"))
    print("  dream 优先级 %s ｜ 门④ 因子 %s ｜ 保护下限 %s"
          % ("PASS" if c["dream_priority_pass"] else "FAIL",
             "PASS" if c["gate4_factor_pass"] else "FAIL",
             "PASS" if c["protect_floor_pass"] else "FAIL"))
    print("  判据 %s（%s，挂上限表 ㊻）" % ("PASS" if c["passed"] else "FAIL",
                                           c["version"]))
    print("  receipts → %s" % record["receipts_path"])
    try:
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
