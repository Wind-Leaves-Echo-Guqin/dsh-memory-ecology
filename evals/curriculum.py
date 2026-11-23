#!/usr/bin/env python3
"""evals.curriculum —— ㊼ 自动课程 eval：冻结盲区集 v1 → 任务生成 → 闭合率
（M7-G1-2）。

蓝图 §4㊼（等级 B）/ 上限表·㊼：Voyager curriculum 3.3×（谱系源头，Minecraft）；
caveat：课程生成质量无现代复现。证明口径（蓝图 §4㊼ 行 975-976 原文）：

    冻结盲区集 → 任务生成 → 补全后 gap 集召回提升（闭合率 ≥50%）；claim-once 测试。

盲区集 v1 **冻结在 ``evals/corpora/curriculum/``**（freeze_protocol §1 的族冻结，
不是模块字面量）：构造物 ``blindspot_set.json`` + ``recipe.md``（recipe-version:
v1，构造 recipe 公开——三来源分节、逐盲区闭合判据、claim-once 子集标记、R6
同手残差声明）随 git 入库；``evals/corpora/manifest.json`` 登记该族
status=frozen + 逐文件 sha256 + 族级 corpus_sha256。本套件每次跑分先现算族
corpus_sha256（evals.freeze 单源）与 manifest 逐项对账（status=frozen +
recipe_version + corpus_sha256），漂移/缺条目 fail-closed **拒跑**——拿未校验
语料出数禁止（协议 §0：冻结前置不满足，数字再好也是空转）。判据标签
（probe/expect/closure 载荷/task_template）单源冻结在语料 JSON（R4——标签
漂移=判据漂移，本文件不持第二份，改动语料必 bump recipe-version 重出 manifest）。

语料形态（recipe.md §2 三来源分节，本文件只做加载+机器断言）：
  · 语料 7 条 detail：6 filler（回拨 30 天，新鲜对照）+ 1 过期断言目标
    d-s-8080（回拨 120 天 > STALE_DAYS=90）；filler 词面刻意避开 gap 话题与
    对照查询——零命中纯净性是 recipe 硬前提，种入后逐条机器断言（污染即
    拒跑）；
  · 查询尝试账 8 行：3 簇 × 2 条零命中（簇内相似度 ≥CLUSTER_THRESHOLD 且
    簇间/对单发 <CLUSTER_THRESHOLD——与探测同带，加载时逐对机器断言）+
    1 条单发零命中（噪声下限：不成簇不进盲区）+ 1 条命中对照；
  · 悬而未决账 3 个：2 个未闭合 handoff（contracted/prepared）+ 1 个四步全落
    的闭合对照（不得成为盲区）。

跑法（单沙盒四相位，补全前/后同题对账）：
  相位 0 种入（语料+尝试账+handoff，全部回拨制造盲区形态）→ 相位 1 detect
  （盲区集必须**恰**等于冻结集：漏检=探测器欠采、多检=recipe 失真，都拒跑）
  → 相位 2 generate（每 gap 一行候选任务；二遍 generate 零新行=幂等；detail
  逐文件 sha 零改写=propose-only）→ 相位 3 claim-once（dream.claim 整批领走
  →二遍零行；显式 claim_id 复用被拒；complete 落 done 永不复领——闭合执行
  严格按领走行驱动，不按冻结表直跑）→ 相位 4 补全后 re-detect + 探针对账
  （闭合 = 盲区不再现 ∧ 探针 expect 进前 K ∧ 状态侧闭合，三合一判）。

判据（改判据 = bump CRITERIA_VERSION）：
  · detect_coverage_pass：冻结 gap 全部被 detect 发现（欠采=闸面失灵）；
  · detect_exact_pass：detect 恰等于冻结集（无多检——recipe 失真守门）；
  · recall_before_zero_pass：补全前 gap 探针 expect 召回@K = 0（recipe 前提；
    expect 按名次判，无词面模糊——单源 harness_judge.HIT_K）；
  · generate_idempotent_pass：二遍 generate 零新行（emitted=0）；
  · propose_only_pass：generate 前后 detail 逐文件 sha 零变化；
  · claim_once_pass：整批领走→二遍零行 ∧ 显式 claim_id 复用被拒 ∧ done 永不
    复领；
  · tasks_all_claimed_pass：候选行全部经 claim 领走（闭合执行 claim 驱动）；
  · closure_rate ≥ 0.50（上限表·㊼ 原文阈值；机制全闭合时实测 1.0——阈值是
    ㊼ 的下限挂账，实测值随回执如实出数）；
  · recall_improve_pass：补全后 gap 集召回@K 提升（before=0 → after=探针
    命中比）。
判据不成立**不是异常**：回执如实带 criteria.passed=false 落地（dream_delta
同款——挂账不虚报，直跑 CLI 据此 exit 1）。

claim-once 口径：课程任务=候选任务行 claim-once，领班原语**单源**=dream.claim/
complete（job="curriculum" 过滤；M3-G1-1 队列侧先声）——本套件不重复造领班、
不经第二张表。闭合执行面全走生产原语（root 写面 + 门① ADD 账行 + handoff
四步/gates.supersede），评测侧不开小灶。

分发注册状态：``--suite curriculum`` 的外部套件分发面注册在
tools/eval.py._EXTERNAL_SUITE_MODULES（"curriculum"→evals.curriculum，无别名
回退；M7-G1-2 授权自注册 dwfq-83f5e66e-2——「谁家的套件谁注册」先例）。
registry ㊼ 行命令同串（--suite curriculum）。

红线（同 tools/eval.py / evals.dream_delta）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理（--keep 反向摘除保留）；
既有 .eco 根拒绝（本套件 init/种入/补全是就地写）；receipts 字段契约单源
evals/schema.json，不过契约的回执不落地；commit 必填，git 不可得在跑题之前
fail-fast。合成替身口径：冻结合成语料（dataset_placeholder=true）+ 脚本判定
（非 LLM，answering_model_placeholder=true）。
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
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import freeze, harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    curriculum as curriculum_mod, dream, gates, handoff, ledger, paths,
    retrieve, root as rootmod, similarity, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")   # 同 bench/eval/dream-delta：宿主旗标
                                             # 会把相似度/检索带位拖出 recipe 的
                                             # 实测标定档——启动即摘，恒跑缺省档
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                          # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "curriculum-blindspot-v1/1"
DATASET = "curriculum"                      # 族名=目录名=套件名（freeze.py FAMILIES）
RECALL_K = harness_judge.HIT_K              # =5：探针判定窗口单源（无词面模糊）
TH_CLOSURE = 0.50                           # 闭合率下限（上限表·㊼ 原文阈值）
EXEC_SESSION = "sess-cur-exec"              # 领班执行会话（ack/outcome 落账用）
CORPORA_DIR = REPO / "evals" / "corpora" / "curriculum"
MANIFEST_PATH = REPO / "evals" / "corpora" / "manifest.json"
SET_FILE = "blindspot_set.json"             # 冻结盲区集构造物（recipe.md 同目录）
HANDOFF_STEPS = ("contract", "prepare", "ack", "outcome")   # ⑱ 四步（handoff.STEPS 同序）
CLOSURE_ACTIONS = ("write", "handoff-close", "supersede")   # 闭合动作族（=task_template 形态）

# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/curriculum/）──


def _read_json(name: str) -> dict:
    try:
        return json.loads((CORPORA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("冻结语料 %s 读不了/损坏：%s" % (name, exc)) from exc


def corpus_sha256() -> tuple[str, str]:
    """冻结语料的族级 sha256 + recipe 版本（evals.freeze 单源现算；manifest
    对账、receipts dataset_sha256、幂等基准共用这一份）。"""
    fam = freeze.freeze_family(DATASET, CORPORA_DIR)
    return fam["corpus_sha256"], fam["recipe_version"]


def _manifest_check(live_sha: str, live_version: str) -> dict:
    """manifest 对账（协议 §0/§1）：族条目在场且 frozen → 逐项对，漂移
    RuntimeError 拒跑——curriculum 族已随本批冻结交付（freeze.py FAMILIES
    登记+manifest frozen），协议 §0 前置自此满足，不再有试跑豁免分支。"""
    if not MANIFEST_PATH.is_file():
        raise RuntimeError("冻结 manifest 缺席（先跑 python evals/freeze.py）"
                           "——拿未校验语料出数禁止（freeze_protocol §0）")
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("冻结 manifest 损坏（不可手改，重建跑 python "
                           "evals/freeze.py）：%s" % exc) from exc
    fam = manifest.get("families", {}).get(DATASET)
    if fam is None:
        raise RuntimeError("manifest 缺 %s 族条目（重出 manifest：python "
                           "evals/freeze.py）" % DATASET)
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


def _load_set(limit: int | None) -> dict:
    """冻结盲区集 → 校验后的装配（全量校验，切片只影响种入面）。

    fail-closed：id/组成/带位/引用任一漂移即 RuntimeError 拒跑——判据标签
    是 R4 单源（probe/expect/closure/task_template 全在语料 JSON），标签结构
    漂移在这里现形，不带病出数。带位断言（簇内 ≥ 带、簇间/单发 < 带）是
    recipe.md §2a 的机器化：similarity.ratio 单源，与本套件恒跑的缺省后端
    同档（宿主旗标已摘）。
    """
    doc = _read_json(SET_FILE)
    set_version = str(doc.get("set_version") or "")
    corpus = doc.get("corpus") or []
    attempts = doc.get("attempts") or []
    handoffs = doc.get("handoffs") or []
    gaps: list[dict] = doc.get("gaps") or []
    if not set_version or not corpus or not attempts or not gaps:
        raise RuntimeError("语料校验失败：%s 结构不符（set_version/corpus/"
                           "attempts/gaps 缺项）" % SET_FILE)
    # 组成账（recipe_shape 逐源钉死——组成漂移=recipe 漂移）
    shape = dict(doc.get("recipe_shape") or {})
    live_shape: dict = {"total": len(gaps)}
    for g in gaps:
        live_shape[g.get("source")] = live_shape.get(g.get("source"), 0) + 1
    if shape != live_shape:
        raise RuntimeError("语料校验失败：组成漂移 %r ≠ recipe_shape %r"
                           "（改组成必 bump recipe-version 重出 manifest）"
                           % (live_shape, shape))
    # id 契约：语料/gap/expect 各自唯一，expect 不与语料 id 相撞
    corpus_ids = [c.get("id") for c in corpus]
    if len(corpus_ids) != len(set(corpus_ids)):
        raise RuntimeError("语料校验失败：语料条目 id 重复")
    gap_ids = [g.get("gap_id") for g in gaps]
    if len(gap_ids) != len(set(gap_ids)):
        raise RuntimeError("语料校验失败：gap_id 重复")
    expect_ids = [g.get("expect") for g in gaps]
    if len(expect_ids) != len(set(expect_ids)):
        raise RuntimeError("语料校验失败：回访断言 id 重复")
    if set(corpus_ids) & set(expect_ids):
        raise RuntimeError("语料校验失败：回访断言 id 与语料 id 相撞")
    # 闭合载荷引用契约（可闭合判据 R4：动作/主语都要指着在场的语料面）
    task_ids = {h.get("task") for h in handoffs}
    for g in gaps:
        c = g.get("closure") or {}
        if c.get("action") not in CLOSURE_ACTIONS:
            raise RuntimeError("语料校验失败：%s closure.action %r 不在动作族 "
                               "%r" % (g.get("gap_id"), c.get("action"),
                                       CLOSURE_ACTIONS))
        if not c.get("id") or not c.get("body") or not g.get("task_template"):
            raise RuntimeError("语料校验失败：%s 闭合载荷/任务模板缺项（不可"
                               "闭合的盲区不许入集——闭合率分母失真）"
                               % g.get("gap_id"))
        if c["action"] == "handoff-close" and c.get("task") not in task_ids:
            raise RuntimeError("语料校验失败：%s handoff-close 指着不存在的任务 "
                               "%r" % (g.get("gap_id"), c.get("task")))
        if c["action"] == "supersede" and c.get("replaces") not in set(corpus_ids):
            raise RuntimeError("语料校验失败：%s supersede 指着不存在的语料条目 "
                               "%r" % (g.get("gap_id"), c.get("replaces")))
        if not g.get("claim_once_probe"):
            raise RuntimeError("语料校验失败：%s 未标 claim_once_probe（claim-once "
                               "语义子集必须单独标记——recipe_spec §5）"
                               % g.get("gap_id"))
    # 零命中簇形状：probe 必须是本簇查询之一；≥MIN_CLUSTER 才成簇
    for g in gaps:
        if g.get("source") != "zero-hit":
            continue
        qs = g.get("queries") or []
        if len(qs) < curriculum_mod.MIN_CLUSTER:
            raise RuntimeError("语料校验失败：%s 查询数 < MIN_CLUSTER（单发"
                               "不成簇）" % g.get("gap_id"))
        if g.get("probe") not in qs:
            raise RuntimeError("语料校验失败：%s probe 不在簇查询内"
                               % g.get("gap_id"))
    # 相似度带机器断言（recipe.md §2a 的加载期对账；similarity.ratio 单源）：
    # 簇内对全查（≥带，簇不散）、跨簇对全查（<带，簇不粘连——首簇对其余
    # 的旧写法漏了簇 1×2 这类对，带位漂移会漏拦）。
    zhit = [g["queries"] for g in gaps if g.get("source") == "zero-hit"]
    band = curriculum_mod.CLUSTER_THRESHOLD
    for i, qs in enumerate(zhit):
        for a in range(len(qs)):
            for b in range(a + 1, len(qs)):
                s = similarity.ratio(qs[a], qs[b])
                if s < band:
                    raise RuntimeError("语料校验失败：簇 %d 内相似度 %.4f < 带 "
                                       "%.2f（簇会散——带位漂移，先 bump "
                                       "recipe-version 重标定）" % (i + 1, s, band))
    for i in range(len(zhit)):
        for j in range(i + 1, len(zhit)):
            for qa in zhit[i]:
                for qb in zhit[j]:
                    s = similarity.ratio(qa, qb)
                    if s >= band:
                        raise RuntimeError("语料校验失败：簇 %d×%d 跨簇相似度 "
                                           "%.4f ≥ 带 %.2f（簇会粘连——同上）"
                                           % (i + 1, j + 1, s, band))
    # 尝试账契约：kind 要么指着 zero-hit gap 要么是对照面（singleton/control），
    # 且两个对照面都在（纯净性与噪声下限的锚）
    kinds = {a.get("kind") for a in attempts}
    zhit_ids = {g.get("gap_id") for g in gaps if g.get("source") == "zero-hit"}
    for a in attempts:
        k = a.get("kind")
        if not (k in zhit_ids or k in ("singleton", "control")):
            raise RuntimeError("语料校验失败：尝试账 kind %r 不指任何零命中簇/"
                               "对照面" % k)
    if "singleton" not in kinds or "control" not in kinds:
        raise RuntimeError("语料校验失败：尝试账缺 singleton/control 对照面"
                           "（噪声下限与纯净性锚缺失）")
    # handoff 契约：steps 是四步的按序前缀；闭合对照四步全落
    for h in handoffs:
        steps = h.get("steps") or []
        if len(steps) > len(HANDOFF_STEPS) \
                or tuple(steps) != HANDOFF_STEPS[:len(steps)]:
            raise RuntimeError("语料校验失败：任务 %s steps %r 不是 ⑱ 四步的"
                               "按序前缀" % (h.get("task"), steps))
    if not any(tuple(h.get("steps") or ()) == HANDOFF_STEPS for h in handoffs):
        raise RuntimeError("语料校验失败：缺四步全落的闭合对照（悬而未决源的"
                           "「不该报」锚缺失）")
    sliced = gaps if limit is None else gaps[:max(1, int(limit))]
    return {"set_version": set_version, "gaps": sliced, "all_gaps": gaps,
            "corpus": corpus, "attempts": attempts, "handoffs": handoffs}


def _purity_assert(items: list[dict], spec: dict) -> None:
    """零命中纯净性机器断言（种入后、探测前；recipe.md §2a 硬前提）：冻结
    零命中查询对**种入后的宇宙**必须真的零命中，命中对照必须真的命中，
    单发零命中也必须零命中——污染即 RuntimeError 拒跑（filler 词面漂移/
    探针污染在此现形，不带病出数）。"""
    for g in spec["gaps"]:
        if g["source"] != "zero-hit":
            continue
        for q in g["queries"]:
            meta: dict = {}
            hits = retrieve.search(items, q, limit=curriculum_mod.PROBE_LIMIT,
                                   meta=meta)
            if hits:
                raise RuntimeError("零命中纯净性破约：%s 命中 %r（filler 词面"
                                   "漂移，recipe 失真）"
                                   % (q, [h["id"] for h in hits[:3]]))
    singleton = next(a["query"] for a in spec["attempts"]
                     if a["kind"] == "singleton")
    meta: dict = {}
    hits = retrieve.search(items, singleton, limit=curriculum_mod.PROBE_LIMIT,
                           meta=meta)
    if hits:
        raise RuntimeError("单发零命中对照污染：%s 命中 %r（噪声下限锚失真）"
                           % (singleton, [h["id"] for h in hits[:3]]))
    ctrl = next(a["query"] for a in spec["attempts"] if a["kind"] == "control")
    hits = retrieve.search(items, ctrl, limit=curriculum_mod.PROBE_LIMIT,
                           meta={})
    if not hits:
        raise RuntimeError("命中对照零命中（%s）——语料词面漂移，recipe 失真"
                           % ctrl)


# ── 沙盒种入 / 快照 / 闭合执行（全走生产原语）────────────────────────


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch))


def _seed_entry(root, eid: str, body: str, created: str) -> None:
    """回访断言/语料条目 → detail 文件（生产形态 frontmatter；tools/eval.py
    seed_entries / evals.dream_delta._seed 同款，fp 走 store.candidate_fp 单源）。"""
    fm = harness_judge.entry_fm(eid, "global", body, created=created,
                                source="eval-curriculum")
    paths.write_atomic(root.detail / (eid + ".md"), store.dump_frontmatter(fm, body))


def _snapshot_detail(root) -> dict[str, str]:
    """detail 逐文件 sha256 快照（propose-only 断言的基准形；dream_delta
    _snapshot_detail 同口径：sorted + 文件名）。"""
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(root.detail.glob("*.md"))}


def _phase0_seed(root, spec: dict, now: float) -> None:
    """相位 0：语料 + 尝试账 + handoff（全部按冻结 recipe 回拨制造盲区形态；
    limit 切片同时收窄种入面——对照面 singleton/control/闭合对照恒种）。"""
    stale_all = {g["subject"] for g in spec["all_gaps"]
                 if g["source"] == "stale"}
    stale_sliced = {g["subject"] for g in spec["gaps"]
                    if g["source"] == "stale"}
    for c in spec["corpus"]:
        eid = c["id"]
        if eid in stale_all and eid not in stale_sliced:
            continue   # 切片不含该过期 gap：目标条目不种（filler 恒种）
        _seed_entry(root, eid, c["body"], _iso(now - c["age_days"] * 86400))
    conn = root.connect()
    if not curriculum_mod.ensure(conn):
        raise RuntimeError("curriculum_query 建表失败（探测面不可用，拒跑）")
    sliced_zhit = {g["gap_id"] for g in spec["gaps"]
                   if g["source"] == "zero-hit"}
    for a in spec["attempts"]:
        if a["kind"] not in ("singleton", "control") \
                and a["kind"] not in sliced_zhit:
            continue   # 切片不含该 gap：其尝试不种
        for _ in range(int(a["count"])):
            r = curriculum_mod.record_query(conn, a["query"],
                                            session="eval-curriculum")
            if not r.get("ok"):
                raise RuntimeError("尝试账写入失败：%r" % r)
    closed_tasks = {h["task"] for h in spec["handoffs"]
                    if tuple(h["steps"]) == HANDOFF_STEPS}
    sliced_tasks = {g["subject"] for g in spec["gaps"]
                    if g["source"] == "open-task"}
    for h in spec["handoffs"]:
        if h["task"] not in closed_tasks and h["task"] not in sliced_tasks:
            continue   # 切片不含该悬而未决 gap：任务不立契（闭合对照恒种）
        for step in h["steps"]:
            if step == "contract":
                handoff.contract(conn, h["task"], h["session"], text=h["text"])
            elif step == "prepare":
                handoff.prepare(conn, h["task"], h["session"], text=h["text"])
            elif step == "ack":
                handoff.ack(conn, h["task"], h["session"])
            elif step == "outcome":
                handoff.outcome(conn, h["task"], h["session"],
                                h.get("result") or "completed")
    paths.sync_writes()
    conn.commit()
    conn.close()


def _execute_closure(root, conn, gap: dict, now: float) -> dict:
    """按领走的候选任务行执行闭合（生产原语：写面 + 门① ADD 账行 + handoff
    四步/gates.supersede；「写文件 + 落账」之间 sync_writes 屏障——paths
    合批持久化的新接入点位纪律）。返回执行账行。"""
    c = gap["closure"]
    fresh = _iso(now)
    done: dict = {"gap_id": gap["gap_id"], "action": c["action"],
                  "wrote": c["id"]}
    _seed_entry(root, c["id"], c["body"], fresh)
    ledger.gate_log(conn, "ADD", c["id"],
                    "curriculum 回访断言闭合（%s）" % gap["gap_id"])
    paths.sync_writes()
    conn.commit()
    if c["action"] == "handoff-close":
        # 协议顺序不可跳步（handoff.contract→prepare→ack→outcome）：闭合=
        # 按 report 投影的 next 逐步补齐到终态——701（prepared）只差 ack+
        # outcome，702（contracted）还要先 prepare。领班会话统一
        # EXEC_SESSION（ack 的 claim-once 由唯一索引库层兜底）。
        for _ in range(3):   # 最多补三步：contracted→prepared→in-progress→closed
            tasks = handoff.report(conn, c["task"])["tasks"]
            st = tasks[0] if tasks else {}
            nxt = str(st.get("next") or "")
            if st.get("status") == "closed" or not nxt:
                break
            if nxt == "prepare":
                handoff.prepare(conn, c["task"], EXEC_SESSION,
                                text="curriculum 回访断言闭合预备")
            elif nxt == "ack":
                handoff.ack(conn, c["task"], EXEC_SESSION)
            elif nxt == "outcome":
                handoff.outcome(conn, c["task"], EXEC_SESSION, "completed")
            conn.commit()
        final = handoff.report(conn, c["task"])["tasks"]
        if not final or final[0].get("status") != "closed":
            raise RuntimeError("悬而未决任务 %s 未闭合（status=%r）——闭合执行"
                               "失败" % (c["task"],
                                         (final[0].get("status") if final else None)))
        done["closed_task"] = c["task"]
    elif c["action"] == "supersede":
        sup = gates.supersede(root, c["replaces"], c["id"],
                              reason="curriculum 回访断言闭合（%s）"
                                     % gap["gap_id"])
        if not sup.get("ok"):
            raise RuntimeError("回访断言取代失败：%r" % sup)
        done["superseded"] = c["replaces"]
    return done


def _match_blindspots(rep: dict, gaps: list[dict]) -> dict[str, dict]:
    """冻结 gap → 探测盲区行（语义匹配，不复制 id 派生式——双源必漂移）：
    零命中按簇成员集合相等，悬而未决/过期按主语（任务/条目 id）相等。"""
    matched: dict[str, dict] = {}
    free = list(rep["blindspots"])
    for g in gaps:
        hit = None
        for bs in free:
            if g["source"] != bs["source"]:
                continue
            if g["source"] == "zero-hit":
                if set(bs.get("_members") or []) == set(g["queries"]):
                    hit = bs
                    break
            elif bs.get("label") == g["subject"]:
                hit = bs
                break
        if hit is not None:
            matched[g["gap_id"]] = hit
            free.remove(hit)
    return matched


def _probe_rows(items: list[dict], gaps: list[dict], k: int) -> list[dict]:
    """gap 探针逐题对账行：expect 是否进前 k 名（无词面模糊；backend 实跑
    自证入行——mode 推导与 dream_delta 同款）。"""
    rows = []
    for g in gaps:
        meta: dict = {}
        t0 = time.perf_counter()
        hits = retrieve.search(items, g["probe"], limit=k, meta=meta)
        ms = (time.perf_counter() - t0) * 1000.0
        ids = [h["id"] for h in hits]
        rank = ids.index(g["expect"]) + 1 if g["expect"] in ids else None
        rows.append({"gap": g["gap_id"], "source": g["source"],
                     "probe": g["probe"], "expect": g["expect"],
                     "hit": rank is not None, "rank": rank,
                     "backend": meta.get("backend"), "ms": round(ms, 3)})
    return rows


# ── 主跑法（四相位）───────────────────────────────────────────────────


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊼ 自动课程 eval 的编程入口（外部套件分发契约 run(root=, out_dir=,
    limit=)）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/种入/补全是就地写，
      误传生产根=写坏面，同 tools/eval.py / evals.dream_delta 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-curriculum-<stamp>.json）。
    - ``limit``：**gap 表**切片（开发自验；None=全 6 gap 正式口径，limit 随
      回执入账；切片同时收窄种入面——盲区集必须恰等于切片后的冻结集）。
    - 返回 receipts record（判据账在 ``criteria``，冻结对账在 ``freeze``，
      对账表在 ``blindspot_table``，claim-once 账在 ``claim_once``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/种入"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全量正式口径），实得 %r"
                         % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    # 冻结对账先行（协议 §0：拿未校验语料出数禁止——漂移/缺条目 RuntimeError）
    live_sha, live_version = corpus_sha256()
    manifest = _manifest_check(live_sha, live_version)
    spec = _load_set(limit)
    n_gaps = len(spec["gaps"])
    now = time.time()
    sandbox = rootmod.init_root(root / "bs")   # Root 对象（detail/connect/items 面）

    # ── 相位 0：种入 ────────────────────────────────────────────────
    _phase0_seed(sandbox, spec, now)
    items_pre = sandbox.items()
    _purity_assert(items_pre, spec)

    # ── 相位 1：探测（冻结集必须恰被复现）────────────────────────────
    rep1 = curriculum_mod.detect(sandbox, now=now)
    matched = _match_blindspots(rep1, spec["gaps"])
    missed = [g["gap_id"] for g in spec["gaps"] if g["gap_id"] not in matched]
    matched_ids = {bs["id"] for bs in matched.values()}
    extra = [bs["id"] for bs in rep1["blindspots"]
             if bs["id"] not in matched_ids]
    coverage = not missed
    exact = coverage and not extra
    before_rows = _probe_rows(items_pre, spec["gaps"], RECALL_K)
    recall_before = (sum(1 for r in before_rows if r["hit"]) / n_gaps
                     if n_gaps else None)

    # ── 相位 2：任务生成（幂等 + propose-only）───────────────────────
    detail_before = _snapshot_detail(sandbox)
    g1 = curriculum_mod.generate(sandbox, now=now)
    detail_after = _snapshot_detail(sandbox)
    g2 = curriculum_mod.generate(sandbox, now=now)
    emitted_ok = g1["emitted"] == n_gaps
    idempotent = g2["emitted"] == 0 and g2["pending"] == n_gaps
    propose_only = detail_before == detail_after

    # ── 相位 3：claim-once 领班 + 闭合执行（claim 驱动）──────────────
    # 连接账（2026-11-23 评审必改，src/curriculum.detect 同款）：错误路径也必须
    # close——闭合执行中途 raise（领走行匹配不上冻结 gap 等 fail-closed 分支）
    # 时连接滞留，Py3.13 sqlite3 语句缓存把句柄钉到 atexit 之后，main 的
    # rmtree 静默败、沙盒目录滞留 %TEMP%。
    conn = sandbox.connect()
    try:
        return _run_claim_and_closure(
            root, out_dir, sandbox, spec, n_gaps, conn, now, commit,
            live_sha, live_version, manifest, matched, before_rows,
            recall_before, rep1, coverage, exact, missed, extra, g1, g2,
            emitted_ok, idempotent, propose_only, limit)
    finally:
        try:
            conn.close()
        except Exception:   # noqa: BLE001 - close 失败不掩盖业务异常（沙盒清理
            pass            # 面照旧兜底；此处只保证句柄释放尝试先行）


def _run_claim_and_closure(root, out_dir, sandbox, spec, n_gaps, conn, now,
                           commit, live_sha, live_version, manifest, matched,
                           before_rows, recall_before, rep1, coverage, exact,
                           missed, extra, g1, g2, emitted_ok, idempotent,
                           propose_only, limit) -> dict:
    """相位 3-4 + 回执装配（连接由 run() 持有并负责关闭）。"""
    c1 = dream.claim(conn, job=curriculum_mod.JOB, limit=max(1, n_gaps))
    c2 = dream.claim(conn, job=curriculum_mod.JOB)
    reuse = dream.claim(conn, job=curriculum_mod.JOB, claim_id=c1["claim"])
    completed = dream.complete(conn, c1["claim"])
    c3 = dream.claim(conn, job=curriculum_mod.JOB)
    claim_once_ok = (c1["count"] == n_gaps and c2["count"] == 0
                     and reuse.get("ok") is False
                     and reuse.get("reason") == "claim-id-reused"
                     and completed == n_gaps and c3["count"] == 0)
    # 闭合执行严格按领走行驱动：subject_id（盲区身份）→ gap；领走行里出现
    # 匹配不上的主语 = 探测/生成/冻结三面漂移，fail-closed 拒跑。
    by_bs = {matched[g["gap_id"]]["id"]: g for g in spec["gaps"]
             if g["gap_id"] in matched}
    executed = []
    for item in c1["items"]:
        gap = by_bs.get(str(item.get("subject_id") or ""))
        if gap is None:
            raise RuntimeError("领走行 %r 匹配不上冻结 gap（subject_id=%r）"
                               "——探测/生成/冻结漂移" % (item.get("key"),
                                                       item.get("subject_id")))
        executed.append(_execute_closure(sandbox, conn, gap, now))
    tasks_all_claimed = c1["count"] == n_gaps and len(executed) == n_gaps

    # ── 相位 4：补全后对账（盲区不再现 ∧ 探针命中 ∧ 状态侧闭合）──────
    now4 = time.time()
    rep2 = curriculum_mod.detect(sandbox, now=now4)
    closed_ids = {bs["id"] for bs in rep2["blindspots"]}
    items_post = sandbox.items()
    after_rows = _probe_rows(items_post, spec["gaps"], RECALL_K)
    report = handoff.report(conn)
    statuses = {t["task"]: t["status"] for t in report["tasks"]}
    table = []
    for g, br, ar in zip(spec["gaps"], before_rows, after_rows):
        bs = matched[g["gap_id"]]
        absent = bs["id"] not in closed_ids
        state = True
        if g["source"] == "open-task":
            state = statuses.get(g["subject"]) == "closed"
        elif g["source"] == "stale":
            old = sandbox.item(g["subject"])
            state = bool(old) and (old["fm"].get("fate") == "superseded")
        closed = absent and ar["hit"] and state
        table.append({"gap": g["gap_id"], "source": g["source"],
                      "blindspot": bs["id"],
                      "recall@%d_before" % RECALL_K: br["hit"],
                      "recall@%d_after" % RECALL_K: ar["hit"],
                      "rank_after": ar["rank"], "absent_after": absent,
                      "state_closed": state, "closed": closed})
    recall_after = (sum(1 for r in after_rows if r["hit"]) / n_gaps
                    if n_gaps else None)
    closed_n = sum(1 for r in table if r["closed"])
    closure_rate = round(closed_n / n_gaps, 4) if n_gaps else None

    # ── 判据账（None 不算过——不编 0；dream_delta 同款判读）─────────
    criteria = {
        "version": CRITERIA_VERSION,
        "metric": "closure_rate",
        "gaps": n_gaps,
        "detect_coverage_pass": coverage,
        "detect_exact_pass": exact,
        "recall_before_zero_pass": recall_before == 0.0,
        "generate_idempotent_pass": bool(emitted_ok and idempotent),
        "propose_only_pass": bool(propose_only),
        "claim_once_pass": bool(claim_once_ok),
        "tasks_all_claimed_pass": bool(tasks_all_claimed),
        "closure_rate": closure_rate,
        "closure_threshold": TH_CLOSURE,
        "closure_rate_pass": closure_rate is not None
                             and closure_rate >= TH_CLOSURE,
        "gap_recall@%d_before" % RECALL_K: recall_before,
        "gap_recall@%d_after" % RECALL_K: recall_after,
        "recall_improve_pass": (recall_before is not None
                                and recall_after is not None
                                and recall_after > recall_before),
        "missed": missed, "extra_blindspots": extra,
        "attempt_log_available": rep1["attempts_available"],
        "handoff_available": rep1["handoff_available"],
        "detect_counts": rep1["counts"],
        "detect_counts_after": rep2["counts"],
        # 内部口径机器可读面（试跑口径的「corpus_state」自此翻 frozen：盲区集
        # v1 已按 freeze_protocol §1 冻结——manifest status=frozen + corpus_
        # sha256 对账绿 + --check 全仓绿；同手残差 B 级边界声明在 recipe.md §6）。
        "internal_caliber": {
            "corpus_state": "frozen（evals/corpora/curriculum/：manifest "
                            "status=frozen，recipe_version=%s，corpus_sha256="
                            "%s…，--check 绿）" % (live_version, live_sha[:12]),
            "same_hand_residual": "B 级同手残差按 recipe.md §6 声明（出题人与"
                                  "机制设计人同手；带位按缺省 ngram scan 后端"
                                  "实测标定后冻结，宿主旗标启动即摘恒跑缺省档）",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    backends = sorted({r["backend"] for r in before_rows + after_rows
                       if r.get("backend")})
    mode = backends[0] if len(backends) == 1 else (
        "mixed:" + "+".join(backends) if backends else "")

    dataset_version = "%s/%s" % (spec["set_version"],
                                 live_version.removeprefix("v"))
    notes = (
        "㊼ 自动课程口径（M7-G1-2，%s）：盲区集 v1 冻结在 evals/corpora/"
        "curriculum/（freeze_protocol §1 族冻结：blindspot_set.json+recipe.md "
        "recipe-version=%s，manifest status=frozen，corpus_sha256 %s…），构造 "
        "recipe 公开（recipe.md 三来源分节）；判据标签单源冻结在语料 JSON "
        "（R4）。语料 7 条（6 filler 回拨 30d + 1 过期断言目标回拨 "
        "120d>STALE_DAYS=%d）、尝试账 3 簇×2 条零命中（簇内相似度 ≥%.2f 且"
        "簇间/单发<%.2f，与探测带同源加载期机器断言）+单发零命中+命中对照、"
        "悬而未决 2（handoff 未闭合）+闭合对照 1。跑法=四相位（种入→探测→"
        "生成→claim-once 领班+闭合执行→补全后对账）：闭合判定三合一（盲区"
        "不再现 ∧ 探针 expect 进前 %d 名（无词面模糊，单源 harness_judge."
        "HIT_K）∧ 状态侧闭合——零命中=复探命中、悬而未决=handoff 四步全落、"
        "过期=gates.supersede 取代）。课程任务=候选任务行 claim-once：行落 "
        "dream_queue（job=%s），领班原语单源=dream.claim/complete（M3-G1-1 "
        "队列侧先声），闭合执行严格按领走行驱动；generate 幂等（key 全内容"
        "派生+OR IGNORE，二遍零新行）与 propose-only（detail 逐文件 sha 零"
        "改写）随回执断言。回访断言执行面全走生产原语（root 写面+门① ADD "
        "账行+handoff ack/outcome+gates.supersede）。零命中查询的检索路径"
        "写入挂点（cli/serve 调 record_query）属后继接线批——本套件经 "
        "record_query 直接种入尝试账，回执 attempt_log_available 如实记探测"
        "面可用性。同手残差（B 级边界声明，recipe.md §6）：语料与盲区集同手"
        "构造，带位/纯净性/探针名次按本机缺省 ngram 后端实测标定后冻结；"
        "合成替身口径：冻结合成语料（dataset_placeholder=true）+ 脚本判定"
        "（非 LLM，answering_model_placeholder=true）。limit=%s（**gap 表**"
        "切片语义，切片同时收窄种入面；None=全 %d gap 正式口径）。"
        % (CRITERIA_VERSION, live_version, live_sha[:12],
           curriculum_mod.STALE_DAYS, curriculum_mod.CLUSTER_THRESHOLD,
           curriculum_mod.CLUSTER_THRESHOLD, RECALL_K, curriculum_mod.JOB,
           limit, len(spec["all_gaps"])))

    record = harness_judge.base_record(
        suite=DATASET, dataset=DATASET, dataset_version=dataset_version,
        dataset_sha=live_sha, mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True           # 冻结合成语料（base_record 缺省 False）
    record["hit_k"] = RECALL_K                     # 主判定窗口（=harness_judge.HIT_K）
    record["freeze"] = {                           # 冻结对账账（协议 §0/§1）
        "corpora_dir": "evals/corpora/curriculum",
        "set_version": spec["set_version"],
        "recipe_version": live_version,
        "corpus_sha256": live_sha,
        "manifest": manifest,
    }
    record["metrics"] = {
        "closure_rate": closure_rate,
        "gaps": n_gaps,
        "closed": closed_n,
        "gap_recall@%d_before" % RECALL_K: recall_before,
        "gap_recall@%d_after" % RECALL_K: recall_after,
        "blindspots_detected": len(rep1["blindspots"]),
        "tasks_emitted": g1["emitted"],
    }
    record["criteria"] = criteria
    record["blindspot_table"] = table              # 逐 gap 对账表（验收口径出表）
    record["claim_once"] = {
        "first_claim": {"claim": c1["claim"], "count": c1["count"]},
        "second_claim_count": c2["count"],
        "claim_id_reuse": {"ok": reuse.get("ok"),
                           "reason": reuse.get("reason")},
        "complete_count": completed,
        "after_done_claim_count": c3["count"],
        "executed": executed,
    }
    record["generate"] = {"emitted": g1["emitted"], "pending": g1["pending"],
                          "replay_emitted": g2["emitted"],
                          "propose_only": propose_only}
    record["limit"] = limit
    record["platform"] = {"system": platform.system(),
                          "machine": platform.machine(),
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, DATASET)
    # scores 出口：tools/eval.py 完成行的回显源（longmemeval 三套件同款）
    return {**record, "receipts_path": str(out),
            "scores": {"closure_rate": closure_rate, "gaps": n_gaps,
                       "gap_recall@%d_after" % RECALL_K: recall_after}}


def render_markdown(table: list[dict]) -> str:
    """逐 gap 对账表 → markdown（人工可读档）。"""
    head = ("| gap | 源 | 盲区 | 前 | 后 | 名次(后) | 盲区不再现 | 状态闭合 | 闭合 |")
    lines = [head, "|---|---|---|---|---|---|---|---|---|"]
    for r in table:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["gap"], r["source"], r["blindspot"],
            "✓" if r["recall@%d_before" % RECALL_K] else "✗",
            "✓" if r["recall@%d_after" % RECALL_K] else "✗",
            r["rank_after"] if r["rank_after"] is not None else "-",
            "✓" if r["absent_after"] else "✗",
            "✓" if r["state_closed"] else "✗",
            "✓" if r["closed"] else "✗"))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/dream_delta.py 同款口径——tools/ 非
    package、跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；
    排序按 mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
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
        description="记忆生态 · ㊼ 自动课程 eval（冻结盲区集 v1 →任务生成→"
                    "闭合率；M7-G1-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验"
                         "的回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验 **gap 表**切片（切片同时收窄种入面；缺省="
                         "None=全量正式口径）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-curriculum-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 冻结漂移/recipe 失账：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支同样尊重 --keep（evals/dream_delta main 同款幂等 unregister）
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    fz = record["freeze"]
    print("㊼ 自动课程（冻结盲区集 v1 →任务生成→闭合率）· 集 %s（recipe %s，"
          "corpus %s…，manifest 对账%s）"
          % (fz["set_version"], fz["recipe_version"], fz["corpus_sha256"][:12],
             "绿" if fz["manifest"]["checked"] else "跳过"))
    print(render_markdown(record["blindspot_table"]))
    cr = c["closure_rate"]
    print("  判据（%s，主指标 %s）：闭合率 %s（阈 ≥%.2f）%s"
          % (c["version"], c["metric"],
             "-" if cr is None else "%.4f" % cr, TH_CLOSURE,
             "✓" if c["closure_rate_pass"] else "✗"))
    print("  探测恰等 %s ｜ 补全前召回=0 %s ｜ 召回提升 %s（%s→%s）"
          % ("✓" if c["detect_exact_pass"] else "✗",
             "✓" if c["recall_before_zero_pass"] else "✗",
             "✓" if c["recall_improve_pass"] else "✗",
             c["gap_recall@%d_before" % RECALL_K],
             c["gap_recall@%d_after" % RECALL_K]))
    print("  生成幂等 %s ｜ propose-only %s ｜ claim-once %s ｜ 领班执行 %s"
          % ("✓" if c["generate_idempotent_pass"] else "✗",
             "✓" if c["propose_only_pass"] else "✗",
             "✓" if c["claim_once_pass"] else "✗",
             "✓" if c["tasks_all_claimed_pass"] else "✗"))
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
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
