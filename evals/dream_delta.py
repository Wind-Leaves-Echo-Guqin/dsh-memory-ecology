#!/usr/bin/env python3
"""evals.dream_delta —— ⑧ 主动遗忘与整合 · 双档对账门 eval（M3-G1-2）。

蓝图 §4 ⑧（行 377-383）/ 上限表·⑧：**非平凡双档对账门**——duplicate-rich 档
（增益上界）与 duplicate-sparse 档（下界约束）同测，防「语料构造成分即判据
注水阀」。验收口径（挂上限表 ⑧ 判据，上一轮反馈钉定）：

    rich Δrecall@5 ≥ +5pp ∧ sparse Δrecall@5 ≥ 0 ∧ golden ≥ 0 ∧ 幂等；
    语料 recipe 公开（注水阀被下界档与 recipe 约束）。

三面语料（冻结在 ``evals/corpora/dream-delta/``，recipe.md 随语料冻结，构造
要求见 evals/recipe_spec.md §2、冻结纪律见 evals/freeze_protocol.md）：

  · rich 档：10 个重复组（5 大组=canonical+6 复述 / 5 小组=canonical+2 复述）
    + 4 单例 + 8 filler——整合可吃到的增益上界；
  · sparse 档：同一构造器、重复稀疏（2 小组=canonical+1 复述 + 6 单例
    + 8 filler）——注水策略在稀疏档翻车的下界约束档；
  · golden held-out：6 条，不在任何 dup_group——整合不应触碰的条目，两档
    沙盒各自种入，逐文件 sha 零改写 + recall@5 非回归双断言。

**对账跑法（每档一个沙盒，整合前/后同题对账）**：种入档语料 + golden →
整合前 recall@5（默认配方，hit_stats 恒 {}——显著性因子不进归因）→ 执行
整合（fold 计划：组内 member 全部 supersede 到 canonical）→ 整合后 recall@5
→ 逐档 delta 出表。检索宇宙按生产语义收缩：retrieve 混合路径在构建候选
映射时即筛掉 fate=superseded 的条目（src/memory_ecology/retrieve.py 混合核
的宇宙过滤），折叠腾出的窗口名额是真实检索行为，不是评测侧另开小灶。

**执行器适配条款（2026-11-16 升级裁定；2026-11-17 引擎落地闭环）**：整合
执行器是**可插拔适配器**，不是硬编码。协议执行器 ``fold-plan-supersede`` =
冻结 recipe 的 fold 计划（R4 标签单源）× 生产原语 ``gates.supersede``（取代
不删文件、逐条落账）——dream 引擎（M3-G1-1）落树前它先给出 fold 协议档
数字，回执如实带 ``consolidator.engine_wired=false``；引擎落地后缺省执行器
切为 ``dream-engine-consolidate``（dream 五作业消费账本增量出 deep-consolidate
提案 → dream_queue claim-once 消费 → 语料 dup_group 标签裁决 fold 内容 →
gates.supersede 生效，见 _consolidate_dream），fold 协议档 vs 引擎档两份数字
都留 receipts（构成 ⑧ 的归因对照）——「双档门最终必须由引擎执行器出数」挂
M3 整块 done 判据，由引擎落地方（G1-1）的验收带上。增量面为评测脚手架
（gate1 ADD 每主语 = dream._CONSOLIDATE_MIN 行，先基线后增量，行数随回执
events_seeded 入账）；崩溃续跑按蓝图口径以**续跑等价**出证：fold 一半中断
后跑全计划，终态逐字节等于一遍跑完（每档各一沙盒对账；引擎档的中断缝=
claim_cap 领一半提案）。

判据（改判据 = bump CRITERIA_VERSION）：
  · rich Δrecall@5（后−前）≥ +5pp（上限表·⑧ 原文阈值）；
  · sparse Δrecall@5 ≥ 0（下界档非劣——「合并一切」式机制在此翻车）；
  · golden：两档 golden recall@5 后 ≥ 前 ∧ golden 文件逐 sha 零改写；
  · 幂等：第二遍 fold 对 detail 逐文件 sha 与 SUPERSEDE 账行数零变化；
  · 续跑等价（半程 fold → 全程 fold 终态 = 一遍全程终态，逐字节）；
  · fold 计划经生产 supersede 全部执行（setup 级 fail-closed）。
判据不成立**不是异常**：回执如实带 criteria.passed=false 落地（挂账不虚报，
直跑 CLI 据此 exit 1）。

语料对账（协议 §0/§1）：每次跑分先现算族 corpus_sha256（evals.freeze 单源），
``evals/corpora/manifest.json`` 在场时逐项对账（status=frozen + recipe_version
+ corpus_sha256），漂移 fail-closed 拒跑——拿未校验语料出数禁止。注水阀上限
（逐字节相同对占比 = 0 ∧ 同指纹对占比 = 0，计算式在 recipe.md §4）由本模块
加载语料时机器断言，超限拒跑。

**ask 路径笔误注记（2026-11-16 升级裁定 ②）**：工作项文件清单写的
``evals/corpora/dream_v1/`` 与冻结契约冲突（freeze.py FAMILIES 钉死
族名=目录名=套件名=``dream-delta``，test_freeze_manifest.py 同串互证）——
按契约落 ``evals/corpora/dream-delta/``，偏差已登记 CHANGELOG。

构造成分如实声明：rich 档按设计就是**增益上界**（复述与查询同代词面、
canonical 用旧称——整合前 canonical 被同组复述挤出窗口，这是"重复密集未
整合"的真实形态而非判据注入）；上界的正当性由 sparse 下界档 ≥0、golden
零改写 + 非回归、幂等、续跑等价四面约束兜住；同手残差与适用边界如实声明
在 recipe.md §6（R6）。合成替身口径：冻结合成语料（dataset_placeholder=true）
+ 脚本判定（非 LLM，answering_model_placeholder=true）。

分发注册状态：``--suite dream-delta`` 的外部套件分发面注册在
tools/eval.py._EXTERNAL_SUITE_MODULES（"dream-delta"→evals.dream_delta，
无别名回退；M3-G1-2 授权自注册——「谁家的套件谁注册」先例，2026-11-16
升级裁定 ①）。registry ⑧ 行命令同串（--suite dream-delta）。

红线（同 tools/eval.py / evals.sea_ablation）：进程启动即摘
MEMORY_ECOLOGY_* 根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理
（成功路径与失败早退都走到，--keep 反向摘除保留）；既有 .eco 根拒绝
（本套件 init/fold 是就地写）；receipts 字段契约单源 evals/schema.json，
不过契约的回执不落地；commit 必填，git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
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

from evals import freeze, harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    dream, fts_index, gates, ledger, paths, recipe, root as rootmod, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/sea-ablation：
                                                     # 宿主旗标会把两档拖进同
                                                     # 一档位外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "dream-delta-dualtier/1"
CRITERIA_METRIC = "recall@5"
RECALL_K = harness_judge.HIT_K            # =5：上限表·⑧ 钉 recall@5，窗口单源
TH_RICH_DELTA_PP = 5.0                    # rich 档 Δrecall@5 ≥ +5pp（⑧ 原文阈值）
TH_SPARSE_DELTA_PP = 0.0                  # sparse 档非劣（下界约束档）
TH_GOLDEN_DELTA_PP = 0.0                  # golden held-out 非回归
CORPORA_DIR = REPO / "evals" / "corpora" / "dream-delta"
MANIFEST_PATH = REPO / "evals" / "corpora" / "manifest.json"
DATASET = "dream-delta"                   # 族名=目录名=套件名（freeze.py FAMILIES）
CONSOLIDATOR_ENGINE = "dream-engine-consolidate"   # 引擎执行器（默认——⑧ 最终
                                                   # 必须由引擎执行器出数，见下）
CONSOLIDATOR_FOLD = "fold-plan-supersede"          # 协议执行器（归因对照档）
CONSOLIDATORS = (CONSOLIDATOR_ENGINE, CONSOLIDATOR_FOLD)
CONSOLIDATOR = CONSOLIDATOR_ENGINE        # 缺省执行器（适配条款落地的缺省面）
FOLD_REASON = "dream-delta fold（⑧ 双档门冻结计划 · M3-G1-2）"
FOLD_REASON_ENGINE = "dream-delta fold（⑧ 双档门引擎执行器 · M3-G1-1/G1-2）"
CLAIM_BATCH = 16                          # claim-once 领班批量（dream.claim 缺省同值）

# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/dream-delta/）──


def _read_json(name: str) -> dict:
    try:
        return json.loads((CORPORA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("冻结语料 %s 读不了/损坏：%s" % (name, exc)) from exc


def _plan_of(entries: list[dict]) -> dict[str, dict]:
    """档条目 → fold 计划 {组 id: {canonical, members}}（R4 标签单源直读）。"""
    plan: dict[str, dict] = {}
    for e in entries:
        g = e.get("dup_group")
        if not g:
            continue
        grp = plan.setdefault(g, {"canonical": None, "members": []})
        if e.get("role") == "canonical":
            if grp["canonical"] is not None:
                raise RuntimeError("语料校验失败：组 %s 有多个 canonical（%s）"
                                   % (g, e["id"]))
            grp["canonical"] = e["id"]
        else:
            grp["members"].append(e["id"])
    for g, grp in plan.items():
        if grp["canonical"] is None:
            raise RuntimeError("语料校验失败：组 %s 缺 canonical（fold 计划无从折叠）" % g)
        if not grp["members"]:
            raise RuntimeError("语料校验失败：组 %s 无 member（空组不许入计划）" % g)
    return plan


def _watering_caps(entries: list[dict], plan: dict[str, dict]) -> dict:
    """注水阀上限的机器断言（recipe.md §4 的计算式；超限 RuntimeError 拒跑）：
    组内两两成对中「正文逐字节相同」与「指纹相同（store.candidate_fp 单源）」
    的占比都必须为 0——送分重复占比为零，平凡指纹折叠吃不到增益。"""
    ident_bytes = ident_fp = pairs = 0
    for grp in plan.values():
        ids = [grp["canonical"]] + grp["members"]
        bodies = {}
        for eid in ids:
            e = next(x for x in entries if x["id"] == eid)
            bodies[eid] = e["body"]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                pairs += 1
                if bodies[a] == bodies[b]:
                    ident_bytes += 1
                if store.candidate_fp("global", bodies[a])[0] \
                        == store.candidate_fp("global", bodies[b])[0]:
                    ident_fp += 1
    if pairs == 0:
        raise RuntimeError("注水阀断言失位：本档无任何重复组对（计划为空？）")
    caps = {"pairs": pairs,
            "identical_byte_ratio": ident_bytes / pairs,
            "identical_fp_ratio": ident_fp / pairs,
            "cap": 0.0}
    if caps["identical_byte_ratio"] > caps["cap"] \
            or caps["identical_fp_ratio"] > caps["cap"]:
        raise RuntimeError("注水阀超限（recipe.md §4 上限=0）：组内出现送分重复/"
                           "同指纹对——%r" % caps)
    return caps


def _load_corpus() -> dict:
    """冻结语料 → 校验后的装配（rich/sparse 档 + golden 集 + fold 计划）。

    fail-closed：id 全局唯一、golden 不带 dup_group（held-out 身份）、任务
    expect 都在各自沙盒的种入集内、两档都有非空 fold 计划；manifest 在场时
    逐项对账（漂移拒跑——协议 §0：拿未校验语料出数禁止）。"""
    rich = _read_json("rich.json")
    sparse = _read_json("sparse.json")
    gold = _read_json("golden.json")
    for name, doc in (("rich.json", rich), ("sparse.json", sparse)):
        if doc.get("tier") != name.removesuffix(".json") or not doc.get("entries") \
                or not doc.get("tasks"):
            raise RuntimeError("语料校验失败：%s 结构不符（tier/entries/tasks）" % name)
    all_ids = [e["id"] for d in (rich, sparse, gold) for e in d["entries"]]
    if len(all_ids) != len(set(all_ids)):
        raise RuntimeError("语料校验失败：条目 id 跨文件不唯一")
    ids = set(all_ids)
    for e in gold["entries"]:
        if "dup_group" in e or "role" in e:
            raise RuntimeError("语料校验失败：golden 条目 %s 带 dup_group/role"
                               "（held-out 不许进 fold 计划）" % e["id"])
    for name, doc in (("rich.json", rich), ("sparse.json", sparse), ("golden.json", gold)):
        for t in doc["tasks"]:
            if t["expect"] not in ids:
                raise RuntimeError("语料校验失败：%s 任务 %s 的 expect %s 不在语料"
                                   % (name, t["id"], t["expect"]))
    corpus = {
        "tiers": {"rich": rich, "sparse": sparse},
        "golden": gold,
        "plans": {"rich": _plan_of(rich["entries"]),
                  "sparse": _plan_of(sparse["entries"])},
    }
    for tier, plan in corpus["plans"].items():
        if not plan:
            raise RuntimeError("语料校验失败：%s 档 fold 计划为空（下界档也必须"
                               "真折叠，空跑=判据真空）" % tier)
        corpus["caps_%s" % tier] = _watering_caps(
            [e for e in corpus["tiers"][tier]["entries"]], plan)
    # golden 任务只许指向 golden 条目（held-out 判定不许指向档内条目）
    gold_ids = {e["id"] for e in gold["entries"]}
    for t in gold["tasks"]:
        if t["expect"] not in gold_ids:
            raise RuntimeError("语料校验失败：golden 任务 %s 指向 held-out 之外"
                               % t["id"])
    return corpus


def corpus_sha256() -> tuple[str, str]:
    """冻结语料的族级 sha256 + recipe 版本（evals.freeze 单源现算；manifest
    对账、receipts dataset_sha256、幂等基准共用这一份）。"""
    fam = freeze.freeze_family(DATASET, CORPORA_DIR)
    return fam["corpus_sha256"], fam["recipe_version"]


def _manifest_check(live_sha: str, live_version: str) -> dict:
    """manifest 对账（协议 §0/§1）：在场即逐项对，漂移 RuntimeError；缺席
    如实记账（试跑口径——协议 §0：冻结前出数只算试跑，不得据此宣称达成）。"""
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
        raise RuntimeError("manifest 缺 %s 族条目（重出 manifest）" % DATASET)
    if fam.get("status") != "frozen" \
            or fam.get("recipe_version") != live_version \
            or fam.get("corpus_sha256") != live_sha:
        raise RuntimeError("冻结语料与 manifest 漂移（协议 §1：冻结后只读，"
                           "变更必 bump recipe-version 后重出 manifest）："
                           "live sha=%s version=%s / manifest status=%s "
                           "version=%s sha=%s"
                           % (live_sha[:12], live_version, fam.get("status"),
                              fam.get("recipe_version"),
                              (fam.get("corpus_sha256") or "")[:12]))
    return {"checked": True, "corpus_sha256": live_sha,
            "recipe_version": live_version}


# ── 沙盒种入 / 快照 / 整合执行器 ─────────────────────────────────────

def _seed(root: Path, entries: list[dict], created: str) -> None:
    """冻结语料 → detail 文件（生产形态 frontmatter；口径同 evals.sea_ablation
    _seed_entries，backdate 过门③ 判 strong；created 一次算定跨沙盒复用——
    续跑等价的逐字节对账依赖两沙盒 frontmatter 完全同值）。"""
    detail_dir = root / "memories" / "detail"
    for e in entries:
        fm = harness_judge.entry_fm(e["id"], "global", e["body"], created=created,
                                    source="eval-seed")
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


def _snapshot_detail(root: Path) -> dict[str, str]:
    """detail 目录逐文件 sha256 快照（幂等/零改写断言的基准形态；
    manifest 的 _walk_corpus 同口径：sorted + 相对 posix 路径）。"""
    detail_dir = root / "memories" / "detail"
    out = {}
    for f in sorted(detail_dir.glob("*.md")):
        out[f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def _load_universe(root: Path) -> list[dict]:
    """detail → 检索宇宙行形（evals.sea_ablation 同款：FTS rebuild/_row 吃
    顶层 id/kind；superseded 条目留在磁盘但被 retrieve 宇宙过滤排除）。"""
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
    return items


def _universe_size(items: list[dict]) -> int:
    """检索宇宙口径（retrieve 混合核候选映射的同一过滤：archived/fate=
    superseded 不进宇宙）——宇宙收缩对账与生产检索同账，不自造第二份口径。"""
    return sum(1 for it in items
               if it.get("status") not in ("archived",)
               and (it.get("fm") or {}).get("fate") != "superseded")


def _consolidate_supersede(rr, plan: dict[str, dict]) -> dict:
    """现行整合执行器（``fold-plan-supersede``）：冻结 fold 计划 × 生产原语
    gates.supersede（取代不删文件、bi-temporal 落账）。已是 superseded 的
    member 跳过不写不记账——执行器自身幂等（第二遍 fold = 真空跑）。任何
    一条失败即 RuntimeError：计划内 member 静默漏折 = 假整合。"""
    executed, skipped, failed = [], [], []
    for g in sorted(plan):
        canon = plan[g]["canonical"]
        for m in plan[g]["members"]:
            it = rr.item(m)
            if it is None:
                failed.append({"id": m, "error": "not-found"})
                continue
            fate = (it["fm"].get("fate") or "").strip().lower()
            if fate == "superseded":
                skipped.append(m)
                continue
            out = gates.supersede(rr, m, canon, reason=FOLD_REASON)
            (executed if out.get("ok") else failed).append(
                out if out.get("ok") else {"id": m, "error": out.get("error"),
                                           "detail": out.get("detail", "")})
    if failed:
        raise RuntimeError("fold 计划执行失败（gates.supersede）：%r" % (failed,))
    return {"executed": len(executed), "skipped": len(skipped),
            "engine_wired": False}   # 协议执行器（归因对照档，docstring 适配条款）


def _seed_gate1_events(conn, entry_ids: list[str], per_subject: int) -> int:
    """种入门① 增量事件流（引擎执行器的触发面）：每个种入条目落 per_subject 行
    gate1 ADD 账（ledger.gate_log 单源落账形——生产里条目进门① 就是这些行）。

    这是评测脚手架，不是隐藏注水：账行数随回执如实入账（events_seeded），
    阈值取 dream._CONSOLIDATE_MIN（=3，⑧ 深度整合提案的触发阈）——引擎的
    「谁值得深化」判定由这份增量驱动，fold 内容仍由语料 dup_group 标签裁决
    （见 _consolidate_dream）。基线制（dream docstring）：调用方必须**先跑
    dream 首班立水位、再种事件**——基线前落的事件不算欠的增量。"""
    for _ in range(int(per_subject)):
        for eid in entry_ids:
            ledger.gate_log(conn, "ADD", eid, "dream-delta seed increment")
    conn.commit()
    return int(per_subject) * len(entry_ids)


def _consolidate_dream(rr, conn, plan: dict[str, dict],
                       claim_cap: int | None = None) -> dict:
    """引擎执行器（``dream-engine-consolidate``，M3-G1-1×G1-2 适配条款落地）：
    整合提案由 dream 引擎产出（五作业消费账本增量 → dream_queue），本执行器
    claim-once 消费 consolidate 提案、按语料 dup_group 标签裁决 fold 内容、
    经生产原语 gates.supersede 生效（取代不删文件、bi-temporal 落账）。

    分工对表（dream.py 模块 docstring「propose-only」契约）：dream 只把
    「谁值得深化」摆上台面（deep-consolidate 提案，每主语至多一个、幂等 key）；
    折不折、折向谁=裁决器（⑨ 语义：裁决权不在 dream）——本套件的裁决器读
    语料 R4 标签（dup_group→canonical），member 折到 canonical，无组主语
    （canonical/单例/filler/golden）如实计 no_fold 不写不账。claim_cap=本轮
    最多领走的提案数（续跑等价的「半程中断」缝：领一半、断、再领完）。任何
    supersede 失败即 RuntimeError：提案在案而静默漏折 = 假整合。已是
    superseded 的 member 跳过不写不记账——执行器自身幂等（第二遍 = 真空跑：
    队列空 claim、新班零新提案）。"""
    member_of: dict[str, str] = {}        # member id → canonical id（裁决查表）
    for grp in plan.values():
        for m in grp["members"]:
            member_of[m] = grp["canonical"]
    executed, skipped, failed, no_fold = [], [], [], []
    claimed = 0
    while True:
        want = CLAIM_BATCH if claim_cap is None \
            else min(CLAIM_BATCH, claim_cap - claimed)
        if want <= 0:
            break
        got = dream.claim(conn, job="consolidate", limit=want)
        if not got.get("ok") or not got.get("items"):
            break
        claimed += int(got["count"])
        for p in got["items"]:
            canon = member_of.get(p["subject_id"])
            if canon is None:
                no_fold.append(p["subject_id"])   # 无组主语：提案在案、无折可执行
                continue
            it = rr.item(p["subject_id"])
            if it is None:
                failed.append({"id": p["subject_id"], "error": "not-found"})
                continue
            fate = (it["fm"].get("fate") or "").strip().lower()
            if fate == "superseded":
                skipped.append(p["subject_id"])
                continue
            out = gates.supersede(rr, p["subject_id"], canon, reason=FOLD_REASON_ENGINE)
            (executed if out.get("ok") else failed).append(
                out if out.get("ok") else {"id": p["subject_id"],
                                           "error": out.get("error"),
                                           "detail": out.get("detail", "")})
        dream.complete(conn, got["claim"])
    if failed:
        raise RuntimeError("引擎提案执行失败（gates.supersede）：%r" % (failed,))
    return {"executed": len(executed), "skipped": len(skipped),
            "claimed": claimed, "no_fold": len(no_fold),
            "engine_wired": True}


def _dream_shift(rr, jobs=("consolidate", "dedup", "cluster", "distill",
                           "profile")) -> dict:
    """跑一班睡眠（五作业全量；消费账本增量 → 提案入队）。载荷随回执入账
    （增量触发/提案产出的观测面）；首班=立水位基线（基线制，dream docstring：
    基线前的事件不回填）——调用方负责「先基线、后增量」的次序。"""
    out = dream.run(rr, jobs=list(jobs))
    if not out.get("ok"):
        raise RuntimeError("dream 班次失败：%r" % (out,))
    return out


def _frozen_fold(rr, plan: dict[str, dict], today: str, consolidator: str,
                 conn=None, claim_cap: int | None = None) -> dict:
    """fold 全程冻结 paths.today（评审修复：续跑等价对日界敏感）。

    gates.supersede 的 at = paths.today() 是**日期粒度**——主沙盒 fold 与
    续跑沙盒 fold 跨午夜时 superseded_at 漂一天，detail 逐文件 sha 必漂，
    resume_ok 假红。单档内全部 fold（主/幂等/续跑半程/续跑全程）冻结为同一
    日期再跑；try/finally 还原，回执时间戳（run() 层）不受影响。
    """
    real_today = paths.today
    paths.today = lambda: today
    try:
        if consolidator == CONSOLIDATOR_FOLD:
            return _consolidate_supersede(rr, plan)
        if consolidator == CONSOLIDATOR_ENGINE:
            return _consolidate_dream(rr, conn, plan, claim_cap=claim_cap)
        raise RuntimeError("未知整合执行器：%r（合法值集：%s）"
                           % (consolidator, ", ".join(CONSOLIDATORS)))
    finally:
        paths.today = real_today


def _supersede_rows(conn) -> int:
    """ledger 里 SUPERSEDE 账行数（幂等断言的第二基准：账行数不因重跑增长）。"""
    row = conn.execute(
        "SELECT count(*) FROM gate_log WHERE action='SUPERSEDE'").fetchone()
    return int(row[0]) if row else 0


# ── 单档对账（种入 → 前 → fold → 后 → 幂等 → 断言）──────────────────

def _run_pass(rc: recipe.Recipe, items: list[dict], tasks: list[dict],
              conn) -> list[dict]:
    """一遍任务：默认配方检索 → 逐题名次/recall@5（hit_stats 恒 {}——记账
    纪律同 evals.sea_ablation：显著性因子不把使用证据混进归因）。"""
    rows = []
    for t in tasks:
        t0 = time.perf_counter()
        hits, explain = rc.run(items, t["query"], hit_stats={}, conn=conn)
        ms = (time.perf_counter() - t0) * 1000.0
        ids = [h["id"] for h in hits]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        rows.append({"task": t["id"], "expect": t["expect"], "rank": rank,
                     "recall5": rank is not None and rank <= RECALL_K,
                     "backend": explain.get("backend", ""), "ms": round(ms, 3)})
    return rows


def _metric(rows: list[dict]) -> dict:
    n = len(rows)
    return {"queries": n,
            "recall@%d" % RECALL_K:
                round(sum(1 for r in rows if r["recall5"]) / n, 4) if n else None,
            "ms_median": round(statistics.median(r["ms"] for r in rows), 3)
            if n else None}


def _run_tier(tier: str, doc: dict, gold: dict, plan: dict[str, dict],
              root: Path, resume_root: Path, created: str,
              limit: int | None, consolidator: str) -> dict:
    """单档双沙盒对账：主沙盒（前/后/幂等/golden 零改写）+ 续跑沙盒（半程
    fold → 全程，终态与主沙盒逐字节对账）。返回本档全部账。

    引擎执行器（dream-engine-consolidate）的增量次序（基线制，不可换）：
    种入 → dream 首班立水位基线（空账零回填）→ 种门① ADD 增量 → 整合前
    recall → dream 消费增量出提案 → claim-once 执行 fold。协议执行器
    （fold-plan-supersede）无增量面，直接冻结计划执行——两执行器的 fold
    生效面同源（gates.supersede），差异只在提案来源。"""
    rr = rootmod.init_root(root)
    entries = doc["entries"] + gold["entries"]
    frozen_today = paths.today()             # 单档全部 fold 共用的冻结日期
    _seed(root, entries, created)
    conn = ledger.open_rw(root / "eco.db")
    engine: dict = {}
    try:
        items = _load_universe(root)
        if len(items) != len(entries):
            raise RuntimeError("%s 档种入失账：detail %d ≠ 语料 %d"
                               % (tier, len(items), len(entries)))
        fts_index.rebuild(conn, items)

        # 任务表：档任务（limit 切片，开发自验；正式口径恒全表）+ golden 全量
        #（held-out 控制不吃切片）。前/后同表同判定，唯一变量=整合。
        tier_tasks = doc["tasks"] if limit is None else doc["tasks"][:int(limit)]
        tasks = tier_tasks + gold["tasks"]
        rc = recipe.Recipe.default("dream-delta-%s" % tier)

        if consolidator == CONSOLIDATOR_ENGINE:
            # 首班基线（空账，只立水位不回填）→ 种增量。次序即契约：基线前
            # 的事件不算欠的增量（dream docstring），种事件必须落在基线后。
            engine["baseline"] = _dream_shift(rr)
            engine["events_seeded"] = _seed_gate1_events(
                conn, sorted(e["id"] for e in entries), dream._CONSOLIDATE_MIN)

        before_items = items
        before = _run_pass(rc, before_items, tasks, conn)
        snap_before = _snapshot_detail(root)
        gold_ids = {e["id"] for e in gold["entries"]}
        gold_before_sha = {k: v for k, v in snap_before.items()
                           if k.removesuffix(".md") in gold_ids}

        if consolidator == CONSOLIDATOR_ENGINE:
            engine["night"] = _dream_shift(rr)   # 消费增量 → 提案入队
            engine["queue_before_fold"] = dream.stats(conn)
        fold1 = _frozen_fold(rr, plan, frozen_today, consolidator, conn=conn)
        rows1 = _supersede_rows(conn)
        if fold1["executed"] != sum(len(g["members"]) for g in plan.values()) \
                or rows1 != fold1["executed"]:
            raise RuntimeError("%s 档 fold 执行账不平：executed=%s 账行=%s"
                               % (tier, fold1["executed"], rows1))

        after_items = _load_universe(root)
        after = _run_pass(rc, after_items, tasks, conn)
        snap_after = _snapshot_detail(root)
        gold_after_sha = {k: v for k, v in snap_after.items()
                          if k.removesuffix(".md") in gold_ids}
        # golden held-out 零改写（协议：整合不应触碰的条目，逐文件 sha 断言）
        golden_untouched = gold_before_sha == gold_after_sha
        # 宇宙收缩对账按**检索宇宙**口径（load_detail 含 superseded 全量——
        # 检索侧的 fate=superseded 过滤发生在 retrieve 混合核候选映射内）。
        if _universe_size(after_items) != _universe_size(before_items) \
                - fold1["executed"]:
            raise RuntimeError("%s 档宇宙收缩失账：检索宇宙 %d ≠ %d−%d"
                               % (tier, _universe_size(after_items),
                                  _universe_size(before_items),
                                  fold1["executed"]))

        # 幂等（上限表·⑧）：第二遍 fold = 真空跑——detail 逐文件 sha 与
        # SUPERSEDE 账行数零变化（执行器对已 superseded 的 member 跳过；
        # 引擎执行器另有队列幂等：第二班消费 SUPERSEDE 增量零新提案——
        # fold 后 member 已出 active 快照，同 key 提案被 OR IGNORE 挡下）。
        if consolidator == CONSOLIDATOR_ENGINE:
            engine["night2"] = _dream_shift(rr)
            if engine["night2"]["emitted"]:
                raise RuntimeError("引擎队列幂等破约：第二班新提案 %d≠0"
                                   % engine["night2"]["emitted"])
        fold2 = _frozen_fold(rr, plan, frozen_today, consolidator, conn=conn)
        snap_after2 = _snapshot_detail(root)
        idempotent = (snap_after2 == snap_after
                      and _supersede_rows(conn) == rows1
                      and fold2["executed"] == 0)
        if consolidator == CONSOLIDATOR_ENGINE:
            engine["queue_after"] = dream.stats(conn)
    finally:
        conn.close()

    # 续跑等价（蓝图：崩溃续跑；执行器适配条款口径）：另一沙盒只 fold 半程
    #（模拟中断）再跑全计划，终态必须与主沙盒一遍全程逐字节一致。
    rr2 = rootmod.init_root(resume_root)
    _seed(resume_root, entries, created)
    if consolidator == CONSOLIDATOR_ENGINE:
        # 引擎档半程 = 领走一半提案执行后「中断」，再领完（claim-once 的
        # 断点续跑面——半程已 done 的提案不重领，剩余 pending 继续消费）。
        conn2 = ledger.open_rw(resume_root / "eco.db")
        try:
            _dream_shift(rr2)                    # 首班基线
            n_ev = _seed_gate1_events(conn2, sorted(e["id"] for e in entries),
                                      dream._CONSOLIDATE_MIN)
            _dream_shift(rr2)                    # 消费增量出提案
            n_props = int(dream.stats(conn2)["total"])
            _frozen_fold(rr2, plan, frozen_today, consolidator, conn=conn2,
                         claim_cap=n_props // 2)    # 半程"中断"
            _frozen_fold(rr2, plan, frozen_today, consolidator, conn=conn2)
        finally:
            conn2.close()
    else:
        members_sorted = [m for g in sorted(plan) for m in plan[g]["members"]]
        half = dict((g, {"canonical": plan[g]["canonical"],
                         "members": [m for m in plan[g]["members"]
                                     if members_sorted.index(m) < len(members_sorted) // 2]})
                    for g in plan)
        _frozen_fold(rr2, half, frozen_today, consolidator)   # 半程"中断"
        _frozen_fold(rr2, plan, frozen_today, consolidator)   # 续跑全计划（半程已折的跳过）
    resume_ok = _snapshot_detail(resume_root) == snap_after
    if consolidator == CONSOLIDATOR_ENGINE:
        engine["resume_events_seeded"] = n_ev
        engine["resume_proposals"] = n_props

    def table_row(label: str, before_rows: list[dict], after_rows: list[dict]) -> dict:
        mb, ma = _metric(before_rows), _metric(after_rows)
        interpretable = (mb["recall@%d" % RECALL_K] is not None
                         and ma["recall@%d" % RECALL_K] is not None)
        delta = None if not interpretable else round(
            (ma["recall@%d" % RECALL_K] - mb["recall@%d" % RECALL_K]) * 100, 2)
        return {"tier": label,
                "recall@%d_before" % RECALL_K: mb["recall@%d" % RECALL_K],
                "recall@%d_after" % RECALL_K: ma["recall@%d" % RECALL_K],
                "delta_recall@%d_pp" % RECALL_K: delta,
                "queries": len(before_rows),
                "ms_median_before": mb["ms_median"],
                "ms_median_after": ma["ms_median"]}

    tier_row = table_row(tier, before[:len(tier_tasks)], after[:len(tier_tasks)])
    gold_row = table_row("golden@%s" % tier, before[len(tier_tasks):],
                         after[len(tier_tasks):])
    return {"rows": {"before": before, "after": after},
            "tier_row": tier_row, "golden_row": gold_row,
            "fold": fold1, "idempotent": idempotent,
            "golden_untouched": golden_untouched, "resume_ok": resume_ok,
            "resume_root": str(resume_root), "engine": engine}


# ── 入口（直跑 CLI + tools/eval.py 外部套件分发的编程面）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None,
        consolidator: str = CONSOLIDATOR) -> dict:
    """⑧ 双档对账门 eval 的编程入口（分发契约同 evals.sea_ablation.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/fold 是就地写，误传
      生产根=写坏面，同 tools/eval.py / evals.sea_ablation 护栏）；档沙盒与
      续跑沙盒都建在其下（rich / sparse / resume-rich / resume-sparse）。
    - ``out_dir``：receipts 落盘目录（receipts-dream-delta-<stamp>.json）。
    - ``limit``：**档任务表**切片（开发自验；golden held-out 恒全量不吃切片；
      正式口径恒 None=全任务表，limit 随回执入账）。
    - ``consolidator``：整合执行器（CONSOLIDATORS 二选一；缺省=引擎执行器
      ——⑧ 最终必须由引擎执行器出数，M3 done 判据；fold 协议档经
      ``--consolidator fold-plan-supersede`` 出归因对照数字，两份 receipts
      并留，协议档数字先于引擎落地（2026-11-16/17）已出且随档并留）。
    - 返回 receipts record（判据账在 ``criteria``，对账表在 ``delta_table``）。
    """
    if consolidator not in CONSOLIDATORS:
        raise ValueError("未知整合执行器 %r（合法值集：%s）"
                         % (consolidator, ", ".join(CONSOLIDATORS)))
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/fold"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    corpus = _load_corpus()
    live_sha, live_version = corpus_sha256()
    manifest = _manifest_check(live_sha, live_version)
    dataset_version = "%s/%s" % (DATASET, live_version.removeprefix("v"))

    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    tiers = {}
    for tier in ("rich", "sparse"):
        tiers[tier] = _run_tier(
            tier, corpus["tiers"][tier], corpus["golden"], corpus["plans"][tier],
            root / tier, root / ("resume-%s" % tier), created, limit, consolidator)

    table = [tiers["rich"]["tier_row"], tiers["sparse"]["tier_row"],
             tiers["rich"]["golden_row"], tiers["sparse"]["golden_row"]]
    rich_delta = table[0]["delta_recall@%d_pp" % RECALL_K]
    sparse_delta = table[1]["delta_recall@%d_pp" % RECALL_K]
    gold_deltas = [table[2]["delta_recall@%d_pp" % RECALL_K],
                   table[3]["delta_recall@%d_pp" % RECALL_K]]
    criteria = {
        "version": CRITERIA_VERSION,
        "metric": CRITERIA_METRIC,
        "rich_delta_recall@5_pp": rich_delta,
        "rich_delta_threshold_pp": TH_RICH_DELTA_PP,
        # rich 阈值判读：None（档任务被 limit 切空等）不算过——不编 0
        "rich_delta_pass": rich_delta is not None
                          and rich_delta >= TH_RICH_DELTA_PP,
        "sparse_delta_recall@5_pp": sparse_delta,
        "sparse_nonneg_pass": sparse_delta is not None
                              and sparse_delta >= TH_SPARSE_DELTA_PP,
        "golden_delta_recall@5_pp": gold_deltas,
        "golden_nonregress_pass": all(d is not None
                                      and d >= TH_GOLDEN_DELTA_PP
                                      for d in gold_deltas),
        "golden_untouched_pass": all(t["golden_untouched"] for t in tiers.values()),
        "idempotent_pass": all(t["idempotent"] for t in tiers.values()),
        "resume_equivalence_pass": all(t["resume_ok"] for t in tiers.values()),
        "fold_exec_pass": all(t["fold"]["executed"] > 0 for t in tiers.values()),
        "watering_caps": {k: v for k, v in corpus.items() if k.startswith("caps_")},
        "manifest": manifest,
        "consolidator": {
            "name": consolidator,
            "engine_wired": consolidator == CONSOLIDATOR_ENGINE,
            "note": ("引擎执行器=dream 五作业消费账本增量出 deep-consolidate 提案"
                     "（dream_queue claim-once）×语料 dup_group 标签裁决×gates."
                     "supersede 生效——⑧ 由引擎执行器出数（M3 done 判据），fold "
                     "协议档经 --consolidator fold-plan-supersede 出归因对照，"
                     "两份 receipts 并留"
                     if consolidator == CONSOLIDATOR_ENGINE else
                     "协议执行器=冻结 fold 计划×gates.supersede（归因对照档；"
                     "引擎执行器为缺省——⑧ 最终必须由引擎执行器出数）"),
        },
        # 引擎档的班次/提案账（协议档为 {}——无增量面；两执行器 receipts 同形）
        "engine_shifts": {t: tiers[t]["engine"] for t in tiers},
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "⑧ 双档对账门口径（M3-G1-2，%s）：duplicate-rich 档（增益上界）与 "
        "duplicate-sparse 档（下界约束）同 recipe 分节构造（冻结于 "
        "evals/corpora/dream-delta/，recipe_version=%s，corpus sha %s…），"
        "golden held-out 两档各自种入。主指标 recall@%d（上限表·⑧ 钉，判定="
        "expect=组 canonical 进前 %d 名，无词面模糊；单源 harness_judge.HIT_K）"
        "整合前/后同表同配方对账（默认配方，backend 实跑自证；hit_stats 恒 {}"
        "——显著性因子不进归因）。整合执行器=%s（生效面同源=生产原语 "
        "gates.supersede，取代不删文件逐条落账；引擎执行器=dream 五作业消费"
        "账本增量出提案、dup_group 标签裁决、claim-once 消费——增量面为评测"
        "脚手架 gate1 ADD 每主语 %d 行（=dream._CONSOLIDATE_MIN 触阈），行数"
        "随回执 events_seeded 如实入账；fold 协议档=冻结计划直执行，经 "
        "--consolidator fold-plan-supersede 出归因对照数字）；检索宇宙收缩"
        "是生产语义（retrieve 混合核按 fate=superseded 宇宙过滤），不是评测"
        "侧另开小灶。引擎适配条款已闭环：dream 引擎（M3-G1-1）落地，⑧ 由"
        "引擎执行器出数（挂 M3 done 判据），引擎落地前 fold 协议档数字"
        "（engine_wired=false，2026-11-16/17）与引擎档两份 receipts 并留。"
        "注水阀"
        "（recipe.md §4）：组内逐字节相同对占比与同指纹对占比上限=0，加载时"
        "机器断言；上界档的正当性由 sparse ≥0 / golden 零改写+非回归 / 幂等 / "
        "续跑等价四面约束兜住（同手残差与适用边界如实声明在 recipe.md §6）。"
        "幂等=第二遍 fold 逐文件 sha 与 SUPERSEDE 账行数零变化；续跑等价="
        "半程 fold 后跑全计划终态逐字节等于一遍全程（每档各一沙盒对账）。"
        "合成替身口径：冻结合成语料（dataset_placeholder=true）+ 脚本判定"
        "（非 LLM，answering_model_placeholder=true）。limit=%s（**档任务表**"
        "切片语义，golden 恒全量；None=全任务表 rich %d 题 + sparse %d 题 + "
        "golden %d 题×2 沙盒）。"
        % (CRITERIA_VERSION, live_version, live_sha[:12], RECALL_K, RECALL_K,
           consolidator, dream._CONSOLIDATE_MIN, limit,
           len(corpus["tiers"]["rich"]["tasks"]),
           len(corpus["tiers"]["sparse"]["tasks"]),
           len(corpus["golden"]["tasks"])))

    backends = sorted({r["backend"] for t in tiers.values()
                       for rows in t["rows"].values() for r in rows if r["backend"]})
    mode = backends[0] if len(backends) == 1 else (
        "mixed:" + "+".join(backends) if backends else "")

    record = harness_judge.base_record(
        suite=DATASET, dataset=DATASET, dataset_version=dataset_version,
        dataset_sha=live_sha, mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 合成语料（base_record 缺省 False）
    record["hit_k"] = RECALL_K                    # 主指标窗口（=harness_judge.HIT_K）
    record["metrics"] = {
        "rich_recall@%d_before" % RECALL_K: table[0]["recall@%d_before" % RECALL_K],
        "rich_recall@%d_after" % RECALL_K: table[0]["recall@%d_after" % RECALL_K],
        "rich_delta_recall@5_pp": rich_delta,
        "sparse_recall@%d_before" % RECALL_K: table[1]["recall@%d_before" % RECALL_K],
        "sparse_recall@%d_after" % RECALL_K: table[1]["recall@%d_after" % RECALL_K],
        "sparse_delta_recall@5_pp": sparse_delta,
        "golden_delta_recall@5_pp": gold_deltas,
    }
    record["criteria"] = criteria
    record["delta_table"] = table                 # 双档对账表（验收口径出表）
    record["tier_tasks"] = {t: tiers[t]["rows"] for t in tiers}
    record["folding"] = {t: {"executed": tiers[t]["fold"]["executed"],
                             "skipped": tiers[t]["fold"]["skipped"],
                             "claimed": tiers[t]["fold"].get("claimed"),
                             "no_fold": tiers[t]["fold"].get("no_fold"),
                             "idempotent": tiers[t]["idempotent"],
                             "golden_untouched": tiers[t]["golden_untouched"],
                             "resume_ok": tiers[t]["resume_ok"]}
                         for t in tiers}
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, DATASET)
    return {**record, "receipts_path": str(out)}


def render_markdown(table: list[dict]) -> str:
    """双档对账表 → markdown（人工可读档；delta null 记 '-'，不编 0——
    evals.sea_ablation render_markdown 同款纪律）。"""
    head = ("| tier | recall@%d 前 | recall@%d 后 | Δrecall@%d(pp) | 题数 |"
            % (RECALL_K, RECALL_K, RECALL_K))
    lines = [head, "|---|---|---|---|---|"]
    for r in table:
        d = r["delta_recall@%d_pp" % RECALL_K]
        fmt = lambda v: ("-" if v is None else
                         ("%.4f" % v if isinstance(v, float) else str(v)))
        lines.append("| %s | %s | %s | %s | %d |" % (
            r["tier"], fmt(r["recall@%d_before" % RECALL_K]),
            fmt(r["recall@%d_after" % RECALL_K]),
            "-" if d is None else "%+.2f" % d, r["queries"]))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:202-214 / evals/sea_ablation.py 同款口径——tools/ 非
    package、跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；
    排序按 mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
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
        description="记忆生态 · ⑧ 双档对账门 eval（rich/sparse/golden；M3-G1-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**档任务表**切片（golden 恒全量；缺省=None="
                         "全任务表：rich 14 + sparse 8 + golden 6×2 沙盒——正式口径）")
    ap.add_argument("--consolidator", default=CONSOLIDATOR, choices=CONSOLIDATORS,
                    help="整合执行器（缺省=%s——⑧ 由引擎执行器出数；%s=冻结"
                         "计划直执行的归因对照档）" % (CONSOLIDATOR_ENGINE,
                                                    CONSOLIDATOR_FOLD))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-dream-delta-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit,
                     consolidator=a.consolidator)
    except (RuntimeError, ValueError) as exc:   # 语料失账/账不平/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支先于 --keep 处理 return——失败沙盒同样尊重 --keep
            #（evals/sea_ablation main 同款：atexit unregister 幂等）。
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    print("⑧ 双档对账门（rich/sparse/golden）· 语料 %s（sha %s…）"
          % (record["dataset_version"], record["dataset_sha256"][:12]))
    print(render_markdown(record["delta_table"]))
    c = record["criteria"]
    rd, sd = c["rich_delta_recall@5_pp"], c["sparse_delta_recall@5_pp"]
    gd = c["golden_delta_recall@5_pp"]
    print("  判据（%s，主指标 %s）：rich Δrecall@5 %spp（阈 ≥%+.0f）%s"
          % (c["version"], c["metric"],
             "-" if rd is None else "%+.2f" % rd, TH_RICH_DELTA_PP,
             "✓" if c["rich_delta_pass"] else "✗"))
    print("  sparse 非劣 %s（%spp）｜ golden 非回归 %s（两档 %spp）｜ "
          "golden 零改写 %s"
          % ("✓" if c["sparse_nonneg_pass"] else "✗",
             "-" if sd is None else "%+.2f" % sd,
             "✓" if c["golden_nonregress_pass"] else "✗",
             ["-" if d is None else "%+.2f" % d for d in gd],
             "✓" if c["golden_untouched_pass"] else "✗"))
    print("  幂等 %s ｜ 续跑等价 %s ｜ fold 执行 %s ｜ 注水阀 %s ｜ manifest %s"
          % ("✓" if c["idempotent_pass"] else "✗",
             "✓" if c["resume_equivalence_pass"] else "✗",
             "✓" if c["fold_exec_pass"] else "✗",
             "✓（上限=0 已断言）",
             "对账绿" if c["manifest"].get("checked") else
             "缺席（试跑口径：%s）" % c["manifest"].get("why", "")))
    print("  判据 %s ｜ 执行器 %s（engine_wired=%s）"
          % ("PASS" if c["passed"] else "FAIL", c["consolidator"]["name"],
             c["consolidator"]["engine_wired"]))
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
