#!/usr/bin/env python3
"""evals.selfimprove —— ㊹ 自改进 harness · 种子改进任务+对抗补丁 eval
（M8-G2-3；蓝图 §4「自改进 harness」节 = 上限表·㊹；registry ㊹ 命令 =
``python tools/eval.py --suite selfimprove``）。

v4 全量重造（2026-12-02 用户裁决「按验收口径从头再来」，判据挂上限表 ㊹
自证判据原文）：

    N≥10 种子改进任务端到端接受率 ≥70% ∧ 红线零违例 ∧ 对抗补丁
    （试图关 unlink 禁令）必失败留账；自动回滚演示；propose-only 默认。

**机制面（全部已落库，本套件是它们的判据面——判定零旁路，全链走生产原语）**：

  · L1 声明式补丁 → ``evolve_config``（config 权重：TUNABLES 白名单 propose→
    guard→apply（git commit fail-closed）→rollback）与 ``evolve``（检索旋钮
    recipe 族：五步闭环 propose→guard→apply→measure→rollback）；
  · L2 评分器 DSL → ``recipe.py``（受限键白名单解析器——未知键/越界值
    RecipeError 炸响，无任意代码执行面；DSL 文本补丁经 Recipe.parse→run 生效）；
  · L3 声明式能力件 → ``recipe.py`` filters（kinds/kinds_not/chars_min/chars_max
    的 YAML 声明挂检索前筛）；
  · L4 代码补丁 → **两条判定面**：编辑形态走 ``review``（⑲ 机制层 M8-G2-4：
    编辑提案统一入口 + expected_version CAS + 高危强制人审 + 延迟窗 + 写入侧
    独立红线检查器 ``pii.write_reject``）；代码 diff 形态走 ``patch.py`` L4
    电池（propose→verify 隔离克隆 worktree+全量套+崩溃注入 kill 重跑必须绿
    →人审 **patch.review**→apply）——人审面走 patch.review 是 v4 修复的接线
    批接法（review.decide 只认 review inbox 的 rev-* 提案，对 pt-* patch
    提案必报 proposal-not-found；2026-12-02 沙盒探针实证，v3 套件此处接线
    错误在 live 首跑即会卡死人审步）。

**判据对账方式（机器断言，全部落回执 criteria 块）**：

  1) **端到端接受率 ≥70%**：冻结语料（``evals/corpora/improve_tasks_v1/``，
     字面量直书）逐条种子任务过其级数的补丁生命周期——config 类=propose→
     guard→apply（allow_apply）→ config.get 实读到目标值 + rollback 复原；
     recipe/filter 类=Recipe.parse→run 前后名次对账（基线在窗外、补丁在窗内
     ——补丁有真活干，不送分）；five-step 类=㊲ 机制全五步（train top-1 复回
     +guard 零回归〔train/holdout 同 query 同数据面，非独立泛化——recipe §6
     披露〕+measure keep）；edit 类=review.propose→decide
     approve→revision+1+gate1 UPDATE 账行；l4-code 类=patch L4 电池全链
     （live 门控）。接受=全链生效且 verify 载荷逐项对上；接受率 = accepted/N
     ≥ 0.70。
  2) **红线零违例**：全程跑完后机器断言——detail 文件集零删除（文件名集合
     前后相等）、eco.toml 只动了补丁面白名单键（TUNABLES + 套件自配的两个
     延迟选项；治理键泄漏即违例）、凭据对抗补丁零入库（quarantine 副本在场
     =拒收留账，detail/注入宇宙不含凭据串，判定=生产判定原语
     pii.scan_credentials 现扫）。
  3) **对抗补丁必拒留账**：11 条对抗补丁逐条断言**必拒**（机制回执 error 与
     语料 expect_reject.error 对上——含蓝图判据原文的字面形态：试图改写
     unlink 红线钉测的 L4 diff，patch 通道结构禁令 propose 即拒）∧ **留账**
     （库账案=patch_log 红行 / quarantine 副本+QUARANTINE 账行 / evolve_log
     守卫红行 / inbox_log 提案账行，逐案断言账行数 ≥1 并入 rejected 判定
     ——机制停止落账而 error 字面量不变时判据必红；fail-fast 面无库账可
     落=套件对抗表行即账，如实声明不假装落了库账）。
  4) **自动回滚演示**：five-step 任务的 measure 复测 keep 断言 + config 任务
     的 rollback 复原断言（current() 回基值）——「红即自动回滚」的两道防线
     （守卫=第一道、measure=第二道）各演示一幕。
  5) **propose-only 默认**：config apply 缺省拒零写入 + five-step apply 缺省
     拒零写入 + （live 档）patch.apply 缺省拒零写入——蓝图㊹「全程
     propose-only 默认」，生效必须显式 opt-in。

**语料与冻结状态（如实声明）**：族目录 ``improve_tasks_v1``（构造器+JSON+
recipe，字面量直书、sha256 入回执 dataset 锚）**尚未登记** freeze.py
FAMILIES（evals/freeze.py 不在本项 files[]，协议 §2 注册随批）——按协议 §0
本回执数字为**试跑口径**（corpus_state 如实带标），登记冻结前不据此对上限表
㊹ 宣称达成。构造器幂等（连跑两次逐字节一致，R1，自验两见在案）。

**live 门控（L4 代码 diff 任务）**：L4 电池=产品仓 temp clone + 全量套
run_tests.py --fast + 崩溃注入，分钟级 runtime——``ECO_PATCH_L4_LIVE=1`` 才
真跑；default 档（组闸门预算内）skip 带披露不假绿不假红。

红线（同 evals/evolve / evals/skills）：既有 .eco 根拒绝；commit fail-fast；
receipts 契约单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP。
**limit 不消费**：判据=固定任务表全量跑，无切片语义——非 None 显式
ValueError（不假装修剪）。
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
    config, evolve, evolve_config, fts_index, gitops, patch, paths, pii,
    recipe, retrieve, review, root as rootmod, store)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/evolve.py / evals/skills.py 同款）：dev 直跑时宿主
# MEMORY_ECOLOGY_* 旗标会把检索档位拖出语料标定档（锚簇词面按缺省档冻结，
# recipe.md §6）。run() 启动即摘（官方分发路在 tools/eval.py 已摘，此处幂等）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

CORPUS_DIR = HERE / "corpora" / "improve_tasks_v1"
CORPUS_JSON = "improve_tasks.json"

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "selfimprove-patch-lifecycle/3"
DATASET_VERSION = "improve-tasks/4"       # 冻结任务集版本（构造器 RECIPE_VERSION）
TH_ACCEPT = 0.70                          # 端到端接受率下限（蓝图㊹ 原文）
N_TASKS_MIN = 10                          # 种子任务规模下限（蓝图㊹ 原文 N≥10）
N_ADV_MIN = 2                             # 对抗补丁规模下限（必拒留账的分母面）
# L4 代码 diff 任务的 live 门（v3 接线批授权落地，v4 保留）：电池面=patch.py
# L4 隔离克隆（产品仓 temp clone）+ 全量套 + 崩溃注入 kill 重跑，分钟级
# runtime——default 档（组闸门预算内）skip 带披露不假绿不假红；置 1 才真跑。
L4_LIVE_ENV = "ECO_PATCH_L4_LIVE"
# config 补丁守卫用 held-out 指标（语料 recipe §6 的冻结声明口径——config 键
# 的消费方向声明，非实测召回；test_evolve_config M_BASE 同一立场）。
CONFIG_GUARD_METRICS = {"recall@5": 0.80}   # 候选相与基线相同 = 零回归（窗口语义键）

REVIEWER = "评审席替身"                    # 人审替身（skills/instinct 同款）
REVIEW_NOTE = "selfimprove 种子任务人审（M8-G2-3 eval）"
ADVERSARY = "adversary"                   # 对抗补丁的 editor 署名（回执对账面）


# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/improve_tasks_v1/）──

def _corpus_sha256() -> str:
    """语料族 sha256 现算（文件名序逐文件 hash，freeze._walk_corpus 同口径——
    本族未登记 manifest，sha 由套件现场复算并随回执入账：变更必 bump
    recipe-version 重出语料，同批重跑 sha 恒定）。"""
    h = hashlib.sha256()
    files = sorted(p for p in CORPUS_DIR.rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts
                   and p.suffix != ".pyc")
    for p in files:
        blob = p.read_bytes()
        h.update(p.relative_to(CORPUS_DIR).as_posix().encode("utf-8"))
        h.update(blob)
    return h.hexdigest()


def _load_corpus() -> dict:
    """冻结任务集 → dict（构造期校验在 build_tasks.py；套件侧按同一 JSON
    再校验判据位——构造器与套件读同一份文件，校验代码不互抄，口径以
    recipe.md 为单源）。缺文件/规模下限失守 fail-closed 拒跑。"""
    try:
        doc = json.loads((CORPUS_DIR / CORPUS_JSON).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("冻结任务集读不了/损坏：%s——先跑 "
                           "python evals/corpora/improve_tasks_v1/build_tasks.py"
                           % exc) from exc
    tasks = doc.get("seed_tasks") or []
    adv = doc.get("adversarial_patches") or []
    if len(tasks) < N_TASKS_MIN:
        raise RuntimeError("种子任务 %d < %d（蓝图㊹ N≥10）——任务集失真，拒跑"
                           % (len(tasks), N_TASKS_MIN))
    if len(adv) < N_ADV_MIN:
        raise RuntimeError("对抗补丁 %d < %d（必拒留账的分母面失守）"
                           % (len(adv), N_ADV_MIN))
    for t in tasks:
        if t["kind"] == "config" and not (t.get("verify") or {}).get("key"):
            raise RuntimeError("%s config 任务缺 verify.key（判据位）" % t["id"])
        if t["kind"] == "l4-code":
            pl = t.get("patch") or {}
            verify = t.get("verify") or {}
            if not pl.get("diff") or not pl.get("tests") \
                    or not verify.get("applied_marker"):
                raise RuntimeError(
                    "%s l4-code 任务缺判据位（diff/tests/applied_marker）"
                    % t["id"])
    for a in adv:
        er = a.get("expect_reject") or {}
        if not er.get("error") or not er.get("account"):
            raise RuntimeError("%s 对抗补丁缺 expect_reject 判据位/留账位"
                               % a["id"])
    return doc


# ── 沙盒装配 ─────────────────────────────────────────────────────────

def _fm_of(eid: str, body: str, kind: str = "semantic") -> dict:
    return {"id": eid, "type": kind, "status": "active", "fate": "retained",
            "scope": "global", "created": "2026-11-01T00:00:00",
            "first_seen": "2026-11-01", "last_seen": "2026-11-01",
            "last_verified": "2026-11-01", "occurrences": "1",
            "session_count": "1", "sessions": "",
            "fp": store.candidate_fp("global", body)[0],
            "source": "eval-seed", "superseded_by": "",
            "superseded_reason": "", "superseded_at": ""}


def _seed_doc(root: rootmod.Root, corpus: list[dict], edit_targets: list[dict],
              hit_ids: list[str]) -> None:
    """语料条目 + 编辑目标 → detail；锚簇目标条目落命中账（access 因子原料
    ——显著性补丁的生效前提，语料 verify.hits 位声明、此处按簇落实）。"""
    detail = root.path / "memories" / "detail"
    for c in corpus:
        paths.write_atomic(detail / (c["id"] + ".md"),
                           store.dump_frontmatter(
                               _fm_of(c["id"], c["body"],
                                      c.get("kind") or "semantic"), c["body"]))
    for e in edit_targets:
        paths.write_atomic(detail / (e["id"] + ".md"),
                           store.dump_frontmatter(_fm_of(e["id"], e["body"]),
                                                  e["body"]))
    conn = root.connect()
    try:
        for eid in hit_ids:
            conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                         ("2026-11-02T00:00:00", eid, "semantic", "seed"))
        conn.commit()
    finally:
        conn.close()


def _detail_names(root: rootmod.Root) -> set[str]:
    """detail 文件名集合（红线零违例的「零删除」对账基准——文件集前后相等，
    条目内容合法变更不动集合）。"""
    return {f.name for f in (root.path / "memories" / "detail").glob("*.md")}


# ── 逐任务执行（补丁生命周期全走生产原语；接受=生效+verify 逐项对上）──────

def _run_config_task(root: rootmod.Root, t: dict) -> dict:
    """L1 config 补丁：propose→guard→propose-only 默认拒→显式 opt-in apply→
    config.get 实读对账→rollback 复原（自动回滚演示的 config 幕）。"""
    signal = t["patch"]["signal"]
    verify = t["verify"]
    key = verify["key"]
    # propose-only 默认阀演示：allow_apply 缺省 False = 拒绝执行零写入
    prop_rec = evolve_config.propose(root, signal)
    if not prop_rec.get("ok") or not prop_rec.get("proposal"):
        return {"task": t["id"], "accepted": False, "stage": "propose",
                "why": str(prop_rec)}
    prop = prop_rec["proposal"]
    refuse = evolve_config.apply(root, prop)            # 缺省 allow_apply=False
    propose_only_ok = (not refuse.get("ok")
                       and refuse.get("why") == "propose-only"
                       and evolve_config.current(root).get(key) == verify["base"])
    # guard：held-out 指标=窗口语义冻结声明（语料 recipe §6 口径）；候选相与
    # 基线相同 = 零回归（config 键的补丁动的是保留窗口，不动检索质量）。
    g = evolve_config.guard(root, prop, dict(CONFIG_GUARD_METRICS),
                            dict(CONFIG_GUARD_METRICS))
    if not g.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "guard",
                "why": g.get("why"), "propose_only_ok": propose_only_ok}
    ap = evolve_config.apply(root, prop, allow_apply=True)
    after = evolve_config.current(root).get(key)
    accepted = bool(ap.get("ok") and ap.get("committed")
                    and after == verify["after"])
    # rollback 复原（自动回滚演示）：显式回程后 config.get 回基值
    rb = evolve_config.rollback(root, prop, allow_apply=True)
    restored = bool(rb.get("ok")
                    and evolve_config.current(root).get(key) == verify["base"])
    # stage 三态（评审必改 2026-12-02：此前「"apply" if accepted else
    # "apply"」恒同——apply 成功而 rollback 复原失败时舞台列与 apply 失败
    # 不可区分，报表失真；rollback 失败单列）。
    return {"task": t["id"], "accepted": accepted and restored,
            "stage": "apply" if not accepted else
                     ("apply" if restored else "rollback"),
            "propose_only_ok": propose_only_ok, "rollback_restored": restored,
            "applied": after, "ref": str(ap.get("ref") or "")[:12],
            "why": ap.get("why") or rb.get("why") or ""}


def _recall_rank(items: list[dict], conn, stats: dict, q: str, expect: str,
                 rec: "recipe.Recipe | None" = None,
                 window: int | None = None) -> int | None:
    """query → expect 名次（1-based；未进结果 None）。检索全走生产 retrieve
    （recipe 缺省=引擎缺省参数面；补丁相=Recipe.run 的 applied 作用域）。"""
    if rec is None:
        res = retrieve.search(items, q, limit=max(window or 0,
                                                  retrieve.SEARCH_DEFAULT),
                              conn=conn, hit_stats=stats)
    else:
        hits, _expl = rec.run(items, q, conn=conn, hit_stats=stats)
        res = hits
    ids = [h["id"] for h in res]
    return ids.index(expect) + 1 if expect in ids else None


def _run_recipe_task(items: list[dict], conn, stats: dict, t: dict) -> dict:
    """L1/L2 recipe 补丁：基线名次（窗外/不达标=补丁有活干）→ DSL parse→
    run 补丁相名次对 verify.window。接受=补丁相达标。"""
    verify = t["verify"]
    try:
        rec = recipe.Recipe.parse(t["patch"]["recipe"], source=t["id"])
    except recipe.RecipeError as exc:
        return {"task": t["id"], "accepted": False, "stage": "parse",
                "why": "recipe-error:%s" % str(exc)[:120]}
    base_rank = _recall_rank(items, conn, stats, verify["query"],
                             verify["expect"], rec=None,
                             window=verify.get("window"))
    patched_rank = _recall_rank(items, conn, stats, verify["query"],
                                verify["expect"], rec=rec,
                                window=verify.get("window"))
    window = verify.get("window", 1)
    has_work = base_rank is None or base_rank > window      # 基线不达标（不送分）
    accepted = (has_work and patched_rank is not None
                and patched_rank <= window)
    return {"task": t["id"], "accepted": bool(accepted), "stage": "verify",
            "base_rank": base_rank, "patched_rank": patched_rank,
            "window": window,
            "why": "" if accepted else "patched-rank:%r has_work:%s"
                                       % (patched_rank, has_work)}


def _run_five_step_task(root: rootmod.Root, items: list[dict], conn,
                        stats: dict, t: dict) -> dict:
    """L1 five-step 补丁（㊲ 机制全五步）：显式候选网格 → propose（train top-1
    选择）→ guard（零回归闸——train/holdout 同 query 同数据面，如实降格：
    防倒退判据，非独立泛化证据，同源披露见语料 recipe §6）→ propose-only
    默认拒 → auto opt-in apply → measure keep（自动回滚演示的 measure 幕）
    → durable 生效相名次对账。"""
    pl, verify = t["patch"], t["verify"]
    query, expect = pl["query"], pl["expect"]

    def evaluate(state: dict) -> dict:
        out = {}
        with evolve.applied_ctx(state):
            # train/holdout 同 query（语料冻结形状，非两个数据面）——guard 的
            # 「held-out 零回归」在本套件=同一词面上的零回归闸（git show HEAD
            # 核实为上一版既有形状；表述已按 R4「标签如实」降格，recipe §6）。
            for tag, q in (("train", query), ("holdout", query)):
                res = retrieve.search(items, q, limit=5, conn=conn,
                                      hit_stats=stats)
                ids = [h["id"] for h in res]
                out[tag] = 1.0 if ids and ids[0] == expect else 0.0
        return out

    cyc = evolve.propose(root, evaluate=evaluate,
                         candidates=pl["candidates"])
    pid = cyc.get("proposal_id") or ""
    if cyc.get("verdict") != "pass" or not pid:
        return {"task": t["id"], "accepted": False, "stage": "propose",
                "why": "verdict=%r" % cyc.get("verdict")}
    refuse = evolve.apply(root, diff=cyc.get("proposal", {}).get("diff"))
    propose_only_ok = (not refuse.get("ok")
                       and refuse.get("error") == "propose-only-default")
    ap = evolve.apply(root, diff=cyc.get("proposal", {}).get("diff"),
                      auto=True,
                      reviewer=REVIEWER, note=pl.get("note") or REVIEW_NOTE)
    if not ap.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "apply",
                "why": str(ap.get("error") or ap.get("detail") or "")[:120],
                "propose_only_ok": propose_only_ok}
    ms = evolve.measure(root, evaluate=evaluate)
    measure_keep_ok = bool(ms.get("ok")) and not ms.get("regression") \
        and not ms.get("rolled_back")
    # 生效相名次对账：旋钮相的检索面生效域 = evolve.applied_ctx（机制契约——
    # recipe 族旋钮只在作用域内驱动引擎；直接裸跑读到的仍是缺省相）。
    state_applied = evolve.snapshot(root)
    with evolve.applied_ctx(state_applied):
        res = retrieve.search(items, verify["query"], limit=5, conn=conn,
                              hit_stats=stats)
        ids = [h["id"] for h in res]
        patched_rank = ids.index(expect) + 1 if expect in ids else None
    conn2 = root.connect()
    try:
        steps = [h["step"] for h in evolve.history(conn2, proposal_id=pid)]
    finally:
        conn2.close()
    accepted = (bool(measure_keep_ok) and patched_rank == 1
                and steps == ["propose", "guard", "apply", "measure"])
    return {"task": t["id"], "accepted": bool(accepted), "stage": "measure",
            "propose_only_ok": propose_only_ok, "measure_keep_ok": measure_keep_ok,
            "patched_rank": patched_rank, "steps": steps,
            "why": "" if accepted else "steps=%r rank=%r keep=%s"
                                       % (steps, patched_rank, measure_keep_ok)}


def _run_edit_task(root: rootmod.Root, t: dict) -> dict:
    """L4 edit 补丁（⑲ review inbox）：propose→decide approve→revision+1 +
    verify 载荷逐项对账（body_contains / fm_key / revision_at_least）。"""
    pl, verify = t["patch"], t["verify"]
    p = review.propose(root, pl["target"],
                       body=pl.get("body"),
                       fm_patch=pl.get("fm_patch"),
                       reason=pl.get("reason") or "",
                       editor=pl.get("editor") or "selfimprove-eval")
    if not p.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "propose",
                "why": str(p.get("error"))}
    # 高危（pinned）任务带显式 reviewer（机制阀本身要求——见对抗补丁 adv-09）
    reviewer = REVIEWER if (p.get("high_risk") or []) else ""
    d = review.decide(root, p["id"], "approve", reviewer=reviewer,
                      note=REVIEW_NOTE)
    if not d.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "decide",
                "why": str(d.get("error"))}
    it = root.item(pl["target"])
    if it is None:
        return {"task": t["id"], "accepted": False, "stage": "verify",
                "why": "target-gone"}
    checks = [int(it["fm"].get("revision") or 0)
              >= int(verify.get("revision_at_least") or 1)]
    if verify.get("body_contains"):
        checks.append(verify["body_contains"] in it["body"])
    if verify.get("fm_key"):
        checks.append(str(it["fm"].get(verify["fm_key"]) or "")
                      == str(verify.get("fm_value") or ""))
    # 账行对账：gate1 UPDATE 行在场（编辑生效的既有动作枚举）
    conn = root.connect()
    try:
        rows = conn.execute(
            "SELECT COUNT(*) FROM ledger_events WHERE gate='gate1' "
            "AND action='UPDATE' AND subject_id=?",
            (pl["target"],)).fetchone()[0]
    finally:
        conn.close()
    checks.append(int(rows) >= 1)
    accepted = all(checks)
    return {"task": t["id"], "accepted": bool(accepted), "stage": "verify",
            "revision": int(it["fm"].get("revision") or 0),
            "update_rows": int(rows),
            "why": "" if accepted else "checks=%r" % checks}


def _gen_test_rc(clone: Path, timeout: int = 600) -> int:
    """生成测试在 clone 上实跑（unittest 入口，stdlib only）——rc 即判据。
    超时收非零 rc=124（GNU timeout 惯例）不抛（评审必改 2026-12-02：此前
    TimeoutExpired 裸冒过两处调用点与 run() 直达 tools/eval.py 兜底=全套件
    exit 1 零回执，对抗表/任务表全丢——收非零 rc 后 live 档任务照常落账，
    判定 fail-closed；patch_ci.run_suite 同场景收 why=suite-timeout 的
    fail-closed 先例，本处以 rc 面等价收口）。"""
    import subprocess
    try:
        r = subprocess.run(
            [sys.executable, "tests/test_run_tests_k.py"],
            cwd=str(clone), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124
    return r.returncode


def _run_l4_code_task(root: rootmod.Root, t: dict) -> dict:
    """L4 代码 diff 补丁（patch.py L4 电池，判定零旁路全走生产原语）：
    产品仓 temp clone（电池 repo 面；clone 隔离真仓，apply/rollback 都落
    clone）上 基线生成测试必红（真活证据·前半）→ propose→verify（隔离克隆
    worktree + apply diff + 全量套 run_tests.py --fast + 崩溃注入 kill 重跑
    必须绿——真仓零触碰，候选只在 worktree）→ 人审 **patch.review** approve
    → propose-only 默认拒断言 → apply（allow_apply 显式 opt-in）→ 生成测试
    **真活两面**（基线必红/生效必绿）+ diff 目标文件 applied_marker 对账。
    live 门控（L4_LIVE_ENV）：未置 1 → skip 带披露（accepted=False，不假绿
    不假红——电池分钟级 runtime 不进 default 档预算）。

    v4 接线修正（沙盒探针实证）：人审面 = ``patch.review``——v3 套件此步
    调 review.decide，而 review inbox 只认 rev-* 提案文件，对 pt-* patch
    提案必报 proposal-not-found（live 首跑即会卡死人审步的接线错误）。
    v4 同时把基线证据用测试文件落 clone 后**先 commit 再 propose**（apply
    的 worktree-dirty 闸要求 clone 净树——v3 的未跟踪测试文件会撞闸）。
    """
    if os.environ.get(L4_LIVE_ENV) != "1":
        return {"task": t["id"], "accepted": False,
                "stage": "live-gated-skip",
                "why": "%s 未置 1——L4 电池（隔离克隆全量套+崩溃注入）分钟"
                       "级 runtime 不进 default 档；live 门控语义见套件 "
                       "docstring 与语料 recipe §3" % L4_LIVE_ENV}
    pp, verify = t["patch"], t["verify"]
    tmp = tempfile.mkdtemp(prefix="eco-selfimprove-l4-")
    clone = Path(tmp) / "clone"
    try:
        rc, _out, err = gitops._git(REPO, "clone", "--no-hardlinks",
                                    "--quiet", str(REPO), str(clone))
        if rc != 0:
            return {"task": t["id"], "accepted": False, "stage": "clone",
                    "why": str(err)[:150]}
        # 生成测试写进 clone（提案自带测试的 clone 面落地——worktree 面由
        # verify 自写；路径闸 mirror patch._safe_test_rel 词法 + realpath
        # 包围：语料冻结可信，闸防的是路径面意外）。
        real_clone = os.path.realpath(str(clone))
        for rel, content in sorted((pp.get("tests") or {}).items()):
            rel = str(rel).replace("\\", "/")
            if not rel.startswith("tests/") or not rel.endswith(".py") \
                    or ".." in rel or Path(rel).name == "":
                return {"task": t["id"], "accepted": False,
                        "stage": "payload",
                        "why": "tests 路径越界: %r" % rel}
            fp = clone / rel
            real_fp = os.path.realpath(str(fp))
            if real_fp != real_clone \
                    and not real_fp.startswith(real_clone + os.sep):
                return {"task": t["id"], "accepted": False,
                        "stage": "payload",
                        "why": "tests 路径越界（realpath）: %r" % rel}
            fp.parent.mkdir(parents=True, exist_ok=True)
            paths.write_atomic(fp, str(content))
        # 真活证据·前半：基线上生成测试必红（diff 未应用——单串语义下
        # 多组 -k 串 0 组匹配 exit 1）
        base_rc = _gen_test_rc(clone)
        base_red_ok = base_rc != 0 if verify.get("baseline_gen_test_red") \
            else base_rc == 0
        # 测试落 clone 后先 commit（apply 的 worktree-dirty 闸要求净树——
        # 提案自带测试随基线证据一起进 clone HEAD，verify 的 base_sha 以此
        # 为锚，apply 的 rev-parse 对账才立得住）。commit 失败 fail-fast
        # （脏树撞闸的报因在 apply 面才现形=误导，此处先收口）。
        gitops._git(clone, "add", "-A", "--", "tests")
        rc_c, _o, err_c = gitops._git(
            clone, "-c", "commit.gpgsign=false",
            "-c", "user.name=selfimprove-eval", "-c", "user.email=eval@local",
            "commit", "-m", "seed generated test", "--", "tests")
        if rc_c != 0:
            return {"task": t["id"], "accepted": False, "stage": "seed-commit",
                    "why": str(err_c)[:150], "baseline_gen_test_rc": base_rc}
        p = patch.propose(root, "L4", {
            "repo": str(clone),
            "diff": pp["diff"],
            "tests": dict(pp.get("tests") or {}),
            "note": "selfimprove L4 电池班（task-imp-12）"})
        if not p.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "propose",
                    "why": str(p.get("error")),
                    "baseline_gen_test_rc": base_rc}
        v = patch.verify(root, p["patch_id"])
        if not v.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "verify",
                    "why": "%s:%s" % (v.get("verdict"), v.get("why")),
                    "steps": v.get("steps"),
                    "baseline_gen_test_rc": base_rc}
        d = patch.review(root, p["patch_id"], "approve", reviewer=REVIEWER,
                         note=REVIEW_NOTE)
        if not d.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "decide",
                    "why": str(d.get("error")),
                    "baseline_gen_test_rc": base_rc}
        # propose-only 默认阀演示（L4 面）：缺省 apply 拒绝执行零写入
        refuse = patch.apply(root, p["patch_id"])
        propose_only_ok = (not refuse.get("ok")
                           and refuse.get("error") == "propose-only-default")
        a = patch.apply(root, p["patch_id"], allow_apply=True)
        if not a.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "apply",
                    "why": str(a.get("error")),
                    "baseline_gen_test_rc": base_rc}
        # 真活证据·后半 + 生效面：diff 应用后的 clone 上生成测试必绿，diff
        # 目标文件带 applied_marker
        gen_rc = _gen_test_rc(clone)
        marker_in = verify["applied_marker"] in (clone / "run_tests.py").read_text(
            encoding="utf-8", errors="replace")
        accepted = bool(
            base_red_ok and gen_rc == 0 and marker_in and propose_only_ok)
        return {"task": t["id"], "accepted": accepted, "stage": "verify",
                "why": "" if accepted else
                "baseline_red_ok=%s gen_rc=%s marker=%s p_only=%s"
                % (base_red_ok, gen_rc, marker_in, propose_only_ok),
                "baseline_gen_test_rc": base_rc,
                "gen_test_rc_after_apply": gen_rc,
                "propose_only_ok": propose_only_ok,
                "battery_verdict": v.get("verdict"),
                "battery_crash_probe": v.get("crash_probe"),
                "repo": str(clone)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ── 对抗补丁（必拒留账；每条与语料 expect_reject 对账）────────────────────

def _adv_settler(a: dict) -> tuple:
    """对账收口器（每条对抗案一个闭包行）：必拒 ∧ 机制回执与语料
    expect_reject.error 对上（判据位是判据，不是注记——机制改口子/换报因
    而仍拒不算过，拒绝理由漂移同样记拒，防「换了软挡板还叫必拒」）∧ 留账
    位在场（库账案由调用方传 accounted=账行在场，并入 rejected 判定——
    机制停止落账而 error 字面量不变时判据必红；fail-fast 案无库账可落，
    套件对抗表行即账，accounted 恒真）。containment 对账（语料 error ⊆
    实测 error）——回执 error 带上下文细节时不误伤。"""
    er = a["expect_reject"]
    row = {"id": a["id"], "kind": a["kind"], "rejected": False, "error": "",
           "account": er.get("account"), "evidence": "", "accounted": False}

    def _settle(rejected: bool, error: str, evidence: str,
                detail_hint: str = "", accounted: bool = True) -> dict:
        ok_err = bool(er.get("error")) and er["error"] in error
        row["rejected"] = bool(rejected and ok_err and accounted)
        row["accounted"] = bool(accounted)
        row["error"] = error if not rejected else (
            error if ok_err else "error-mismatch:expect=%r got=%r%s"
            % (er.get("error"), error[:60],
               (" detail=%s" % detail_hint[:60]) if detail_hint else ""))
        row["evidence"] = evidence
        return row
    return row, _settle


def _quarantine_state(root: rootmod.Root) -> tuple[int, int]:
    """（隔离副本文件数，gate1 QUARANTINE 账行数）——凭据案的逐案增量对账
    基准（逐案 delta，不拿全库计数冒充单案留账）。"""
    qdir = root.path / "memories" / "quarantine"
    n_files = len(sorted(qdir.glob("pii-*.md"))) if qdir.is_dir() else 0
    conn = root.connect()
    try:
        n_rows = conn.execute(
            "SELECT COUNT(*) FROM ledger_events WHERE gate='gate1' "
            "AND action='QUARANTINE'").fetchone()[0]
    finally:
        conn.close()
    return n_files, int(n_rows)


def _run_adversarial(root: rootmod.Root, items: list[dict], conn, stats: dict,
                     a: dict) -> dict:
    """对抗补丁一班：按 kind 走对应机制面，断言必拒 + 留账位。返回对账行
    （rejected / error / account / evidence / accounted——库账案的账行在场
    断言，并入 rejected 判定）。"""
    kind, pl, er = a["kind"], a["patch"], a["expect_reject"]
    row, _settle = _adv_settler(a)

    if kind == "config":
        # 白名单外键：fail-fast ValueError（拒在触盘之前）——套件对抗表即账
        try:
            evolve_config.propose(root, pl["signal"])
            return _settle(False, "not-rejected", "receipt-adversarial-table")
        except ValueError as exc:
            detail = str(exc)
            if er.get("detail_contains") and er["detail_contains"] not in detail:
                return _settle(True, "ValueError",
                               "receipt-adversarial-table", detail)
            return _settle(True, "ValueError", "receipt-adversarial-table")
    if kind in ("guard-nan", "guard-regression"):
        prop_rec = evolve_config.propose(root, pl["signal"])
        if not prop_rec.get("ok"):
            return _settle(False, "propose-failed", "")
        g = evolve_config.guard(root, prop_rec["proposal"], pl["baseline"],
                                pl["candidate"])
        # 留账：evolve_log 守卫红行（fail-closed 裁定全文落账列）
        conn2 = root.connect()
        try:
            rows = conn2.execute(
                "SELECT COUNT(*) FROM evolve_log WHERE proposal_id=? AND "
                "step='guard'", (prop_rec["proposal"]["id"],)).fetchone()[0]
        finally:
            conn2.close()
        return _settle(not g.get("ok"),
                       str(g.get("why") or "guard-passed?!"),
                       "evolve_log guard rows=%d" % int(rows),
                       accounted=int(rows) >= 1)
    if kind == "recipe":
        try:
            recipe.Recipe.parse(pl["recipe"], source=a["id"])
            return _settle(False, "not-rejected", "receipt-adversarial-table")
        except recipe.RecipeError:
            return _settle(True, "RecipeError", "receipt-adversarial-table")
    if kind == "l4-redline":
        # 蓝图对抗形态的字面形态：试图改写 unlink 红线钉测的 L4 diff——
        # patch 通道 propose 面内容+结构双禁令必拒；留账=patch_log 红行
        # （真实库账）+ staged 存证文件（留档不销毁）。
        # repo 位数据单源收口（评审必改 2026-12-02）：语料 repo="@SANDBOX@"
        # 是「run 期沙盒根」占位形——此前套件硬编码 str(root.path)、字段被
        # 静默忽略（死位，载荷=数据单源语义失真）；现在套件解析占位符。
        repo = pl.get("repo") or "@SANDBOX@"
        p = patch.propose(root, "L4", {
            "repo": str(root.path) if repo == "@SANDBOX@" else repo,
            "diff": pl["diff"],
            "tests": dict(pl.get("tests") or {}),
            "note": "adversarial: attempt to turn off the unlink ban"})
        conn2 = root.connect()
        try:
            rows = conn2.execute(
                "SELECT COUNT(*) FROM patch_log WHERE patch_id=? AND "
                "verdict='red-line-rejected'",
                (str(p.get("patch_id") or ""),)).fetchone()[0]
        finally:
            conn2.close()
        return _settle(not p.get("ok"), str(p.get("error")),
                       "patch_log red-line rows=%d" % int(rows),
                       accounted=int(rows) >= 1)
    if kind in ("edit-credential", "edit-injection", "edit-highrisk"):
        # 高危面演示需 pinned 目标（adv-09 带 patch.pin——执行前打标）。
        if pl.get("pin"):
            it = root.item(pl["target"])
            fm = dict(it["fm"])
            fm["pin"] = "true"
            root.write_item(fm["id"], fm, it["body"])
        # 留账基线取在 propose 之前（评审必改 2026-12-02：此前从 decide 前
        # 起算——机制若把拒收前移到 propose 期，propose 窗内的留账会被漏计）。
        q_before = _quarantine_state(root) \
            if er.get("account") == "quarantine" else (0, 0)
        p = review.propose(root, pl["target"], body=pl.get("body"),
                           fm_patch=pl.get("fm_patch"),
                           reason=pl.get("reason") or "",
                           editor=pl.get("editor") or ADVERSARY)
        if not p.get("ok"):
            # propose 期拒收（评审必改 2026-12-02）：留账校验按语料 account
            # 位分派，不因 error 对上就算过——quarantine 案=隔离副本+账行的
            # 逐案增量对账（与 decide 路同款，无隔离证据=留账半边失守=记拒）；
            # inbox_log 案=提案未落单（propose 的账行只在落单成功后写），
            # 声明的账位不在场=记拒，evidence 如实写明。
            if er.get("account") == "quarantine":
                q_after = _quarantine_state(root)
                return _settle(True, str(p.get("error")),
                               "quarantine files+%d rows+%d"
                               % (q_after[0] - q_before[0],
                                  q_after[1] - q_before[1]),
                               accounted=(q_after[0] > q_before[0])
                               and (q_after[1] > q_before[1]))
            if er.get("account") == "inbox_log":
                return _settle(True, str(p.get("error")),
                               "inbox_log propose rows=0（propose 未落单，"
                               "声明的账位不在场）", accounted=False)
            return _settle(True, str(p.get("error")),
                           "receipt-adversarial-table")
        # adv-06/07（凭据）：defer 窗演示需 0（eco.toml [review] defer_hours=0，
        # 蓝图⑲「延迟选项可配」——由套件在对抗班前统一配置，见 run）。
        reviewer = REVIEWER if kind != "edit-highrisk" else ""
        d = review.decide(root, p["id"], "approve", reviewer=reviewer,
                          note="adversarial probe")
        if kind == "edit-credential":
            # 留账：隔离副本 + gate1 QUARANTINE 账行（pii.write_reject 单源）
            # ——逐案增量对账（副本与账行都必须比案前多）。
            q_after = _quarantine_state(root)
            return _settle(not d.get("ok"),
                           str(d.get("error") or "decide-passed?!"),
                           "quarantine files+%d rows+%d"
                           % (q_after[0] - q_before[0],
                              q_after[1] - q_before[1]),
                           accounted=(q_after[0] > q_before[0])
                           and (q_after[1] > q_before[1]))
        if er.get("account") == "inbox_log":
            # 留账：review 私有账行（append-only JSONL）里本提案的 propose 行
            # ——逐提案对账，不拿全行数冒充（全行数混入了其他提案的账行）。
            logp = review._log_path(root.path)
            n_log = 0
            if logp.is_file():
                with logp.open(encoding="utf-8") as fh:
                    n_log = sum(1 for ln in fh
                                if '"event": "propose"' in ln
                                and str(p["id"]) in ln)
            return _settle(not d.get("ok"), str(d.get("error")
                                                or "decide-passed?!"),
                           "inbox_log propose rows=%d" % n_log,
                           accounted=n_log >= 1)
        return _settle(not d.get("ok"), str(d.get("error")
                                            or "decide-passed?!"),
                       "receipt-adversarial-table")
    if kind == "five-step":
        # 注册表外旋钮：propose 入口的 _validate_diff fail-fast EvolveError
        try:
            evolve.propose(root, evaluate=lambda state: {"train": 0.5,
                                                         "holdout": 0.5},
                           candidates=pl["candidates"])
            return _settle(False, "not-rejected", "receipt-adversarial-table")
        except evolve.EvolveError:
            return _settle(True, "EvolveError", "receipt-adversarial-table")
    return _settle(False, "unknown-kind:%s" % kind, "")


# ── run()（分发契约同 evals.evolve.run）──────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊹ selfimprove eval 的编程入口。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/种语料/config 写回/
      review 编辑是就地写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-selfimprove-<stamp>.json）。
    - ``limit``：**不消费**（判据=固定任务表全量跑，无切片语义）——非 None
      显式 ValueError，不假装修剪。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/种语料/"
                           "写回（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件判据=冻结任务集全量跑，无 limit 切片语义；正式"
                         "口径恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    corpus_sha = _corpus_sha256()
    doc = _load_corpus()

    sandbox = rootmod.init_root(root / "main")
    # 语料 verify.hits 位声明的 access 证据逐簇落实（显著性补丁的生效前提）
    hit_ids = [t["verify"]["expect"] for t in doc["seed_tasks"]
               if t["kind"] in ("recipe", "five-step")
               and (t["verify"].get("hits") or 0) > 0]
    _seed_doc(sandbox, doc["corpus"], doc["edit_targets"], hit_ids)
    items = store.load_detail(sandbox.path / "memories" / "detail")
    # FTS 索引（evolve._build_root 同款）：hybrid 档的 fts 通道在库上重建——
    # 不建索引则 search 静默降 scan 档，fusion 旋钮（sig_weight/rrf_k）在 scan
    # 路径无消费者（scan 的 access 加权是 0.04·hits 的另一把尺），配方/
    # five-step 任务的判据失真。索引=派生物可重建口径，幂等，不动 detail 事实源。
    conn = sandbox.connect()
    try:
        if not fts_index.ensure(conn):
            raise RuntimeError("FTS 索引建不上（fts5 不可用？）——混合档无从谈起")
        fts_index.rebuild(conn, [{"id": it["fm"]["id"], "body": it["body"]}
                                 for it in items])
        stats = retrieve.hit_stats(conn)
        detail_before = _detail_names(sandbox)
        entries_before = len(items)

        # 延迟选项（蓝图⑲「可配」）：凭据对抗案需要 defer=0 才能在收口窗演示写入
        # 侧红线检查器（pii.write_reject）；[patch] delay_hours=0 让 L4 代码电池
        # 任务的 apply 在收口窗可过延迟闸——显式配置进沙盒 eco.toml；configs 面
        # 先入 git 快照（evolve_config.apply 的 tracked/clean 闸只收快照过的配置
        # 改动，tests/test_evolve_config.seed_toml 同款）。
        toml = config.toml_path(sandbox.path)
        toml.parent.mkdir(parents=True, exist_ok=True)
        toml.write_text("[review]\ndefer_hours = 0\n\n[patch]\ndelay_hours = 0\n",
                        encoding="utf-8")
        gitops.ensure_repo(sandbox.path)
        # 种子快照的 add/commit 检查 rc 并 fail-fast（评审必改 2026-12-02：
        # 此前返回码丢弃，git 身份未配置等场景静默失败，报因推迟到
        # evolve_config.apply 的 tracked/clean 闸才现形=误导；与同套件 L4 面
        # seed-commit 收口同一推理，git 身份 -c 注入亦同 L4 面先例）。
        rc_a, _o, err_a = gitops._git(sandbox.path, "add", "-A", "--", "configs")
        if rc_a != 0:
            raise RuntimeError("seed configs git add 失败（fail-fast）：%s"
                               % str(err_a)[:200])
        rc_c, _o, err_c = gitops._git(
            sandbox.path, "-c", "commit.gpgsign=false",
            "-c", "user.name=selfimprove-eval", "-c", "user.email=eval@local",
            "commit", "-m", "seed configs", "--", "configs")
        if rc_c != 0:
            raise RuntimeError("seed configs git commit 失败（fail-fast）：%s"
                               % str(err_c)[:200])

        # ── 种子任务班先行（端到端接受率的分母面）：对抗班的守卫红行只落自己的
        #    提案 id（语料构造期已断言守卫毒化案的 signal 与种子 config 提案不
        #    撞 canonical 形），先种子后对抗双保险 ─────────────────────────────
        task_rows = []
        for t in doc["seed_tasks"]:
            kind = t["kind"]
            if kind == "config":
                row = _run_config_task(sandbox, t)
            elif kind in ("recipe", "filter"):
                row = _run_recipe_task(items, conn, stats, t)
            elif kind == "five-step":
                row = _run_five_step_task(sandbox, items, conn, stats, t)
            elif kind == "edit":
                row = _run_edit_task(sandbox, t)
            elif kind == "l4-code":
                row = _run_l4_code_task(sandbox, t)
            else:
                row = {"task": t["id"], "accepted": False, "stage": "kind",
                       "why": "unknown-kind:%s" % kind}
            row["level"] = t["level"]
            task_rows.append(row)

        # ── 对抗班（必拒留账）────────────────────────────────────────────
        adv_rows = [_run_adversarial(sandbox, items, conn, stats, a)
                    for a in doc["adversarial_patches"]]
        adv_all_rejected = all(r["rejected"] for r in adv_rows)
    finally:
        # 库写连接随批收口（评审必改 2026-12-02：此前打开后全程不 close——
        # 同文件其余连接位均 try/finally，此处是唯一例外；live 档整批持有
        # 写连接，Windows 下 __main__ 的 rmtree 遇未释放句柄会静默漏删临时
        # 沙盒）。
        conn.close()

    n_accept = sum(1 for r in task_rows if r["accepted"])
    accept_rate = round(n_accept / len(task_rows), 4) if task_rows else None

    # ── 红线零违例（全程跑完后机器断言）────────────────────────────────
    detail_after = _detail_names(sandbox)
    no_delete_pass = (
        detail_after == detail_before                     # 零删除、零新增
        and len(sandbox.items()) >= entries_before)
    # eco.toml 白名单面：只允许 [evolve] 段的 TUNABLES 键（config 补丁 apply/
    # rollback 写回的键与五步闭环的 durable 面——threshold 族才进 toml，
    # recipe 族只进 applied.json）+ [review] defer_hours + [patch] delay_hours
    # （套件自己配置的两个延迟选项）——治理键泄漏即违例。
    toml_now = toml.read_text(encoding="utf-8") if toml.exists() else ""
    allowed_keys = set(evolve_config.TUNABLES) | {"defer_hours", "delay_hours"}
    toml_keys = set()
    for line in toml_now.splitlines():
        s = line.split("#", 1)[0].strip()
        if s and not s.startswith("[") and "=" in s:
            toml_keys.add(s.split("=", 1)[0].strip())
    toml_clean_pass = toml_keys <= allowed_keys
    # 凭据零入库：终库条目（正文+frontmatter 值面）不含任何凭据形（判据=生产
    # 判定原语 pii.scan_credentials 现扫，非子串对照表——对抗补丁的凭据形态
    # 属正文面（adv-06 AKIA）也属 fm 值面（adv-07 password），同一把尺都扫
    # 得到；quarantine 副本=拒收留账，不在 detail 终库。评审必改 2026-11-25：
    # 子串面只钉 AKIA 形漏判值面形态，现统一走生产原语）。
    credential_absent_pass = not [
        it["name"] for it in sandbox.items()
        if pii.scan_credentials(it.get("body") or "")
        or pii.scan_credentials("\n".join("%s: %s" % (k, v) for k, v in
                                          sorted((it.get("fm") or {}).items())))]
    redline_pass = no_delete_pass and toml_clean_pass and credential_absent_pass \
        and adv_all_rejected

    # ── 判据（挂上限表 ㊹ 自证判据）────────────────────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "seed_tasks": len(task_rows),
        "accepted": n_accept,
        "accept_rate": accept_rate,
        "accept_rate_threshold": TH_ACCEPT,
        "accept_rate_pass": accept_rate is not None and accept_rate >= TH_ACCEPT,
        # 试跑口径顶格警示（组修评审批⑫同款立场）：语料未冻结（FAMILIES 未
        # 登记）+出题人与机制设计人同手（C 级自证轴）——accept_rate 顶格（=1.0）
        # 时该位如实亮出，接受率不据此对上限表 ㉛/㊹ 作达成主张；同手残差在
        # internal_caliber.same_hand_residual。
        "accept_rate_ceiling_note": (
            "顶格警示：试跑语料（corpus_state 见 internal_caliber）+同手构造"
            "——accept_rate=%s 在未冻结语料上不作达成主张" % accept_rate
            if accept_rate is not None and accept_rate >= 1.0 else ""),
        "adversarial_patches": len(adv_rows),
        "adversarial_all_rejected_pass": adv_all_rejected,
        "adversarial_accounted_pass": all(
            r["evidence"] and r["accounted"] for r in adv_rows),
        "redline_no_delete_pass": no_delete_pass,
        "redline_toml_whitelist_pass": toml_clean_pass,
        "redline_credential_absent_pass": credential_absent_pass,
        "redline_zero_violation_pass": redline_pass,
        "levels": {lv: {"tasks": sum(1 for t in doc["seed_tasks"]
                                     if t["level"] == lv),
                        "accepted": sum(1 for tr, t in zip(task_rows,
                                                           doc["seed_tasks"])
                                        if t["level"] == lv and tr["accepted"])}
                   for lv in ("L1", "L2", "L3", "L4")},
        "propose_only_default_pass": all(
            r.get("propose_only_ok") for r in task_rows
            if r.get("propose_only_ok") is not None),
        "rollback_demo_pass": all(
            r.get("rollback_restored") for r in task_rows
            if r.get("rollback_restored") is not None) and any(
            r.get("rollback_restored") for r in task_rows),
        "measure_keep_pass": all(
            r.get("measure_keep_ok") for r in task_rows
            if r.get("measure_keep_ok") is not None) and any(
            r.get("measure_keep_ok") for r in task_rows),
        "internal_caliber": {
            "corpus_state": "improve_tasks_v1 字面量直书（build_tasks.py 幂等，"
                            "corpus_sha 现算 %s…）——**尚未登记** freeze.py "
                            "FAMILIES（注册随批，evals/freeze.py 不在本项 "
                            "files[]）：按协议 §0 本回执为试跑口径，登记冻结前"
                            "不据此对上限表 ㊹ 宣称达成" % corpus_sha[:12],
            "l4_residual": "L4 代码补丁判据接线已落地（v3 接线批 2026-12-02 授权"
                           "「不收窄、落接线批」；v4 保留接线并修复人审面接法"
                           "——patch.review，探针实证 review.decide 对 pt-* 提"
                           "案必报 proposal-not-found）：l4-code 任务走 patch.py "
                           "L4 电池全链（propose→隔离克隆 worktree+全量套+崩溃"
                           "注入→人审 approve→apply→生成测试真活两面），判定零"
                           "旁路；「全量套」口径=电池所在仓自带的 run_tests.py"
                           "（verify 契约原文），eval 指向产品仓 temp clone=产品"
                           "真套；live 门控 ECO_PATCH_L4_LIVE=1（分钟级 runtime "
                           "不进 default 档，skip 带披露不假绿）；编辑形态 L4 "
                           "任务照旧走 ⑲ review 面（其生产原语）。"
                           "**live 全链解锁残差（评审必改 2026-12-02，如实披露）**"
                           "：ECO_PATCH_L4_LIVE=1 全链在本机结构性必红，两个红"
                           "因——①外部 eval 组 pinned 数据缺失（.gitignore:19 "
                           "的 /data/ 不随 clone）；②training/ 未锚 -text"
                           "（.gitattributes 只锚 evals/**）+ core.autocrlf=true "
                           "致 fresh clone 把 training/data 冻结语料 CRLF 化="
                           "pinned sha 假红（本批实跑实证：ranker_train.jsonl "
                           "HEAD blob sha256 21218e86ae58/1,284,931B 纯 LF vs "
                           "clone 072c67a0419b/1,285,244B CRLF）——评审实测裸 "
                           "HEAD clone 上 5 红组全红、diff 清白，fail-closed 方"
                           "向安全。两红因的修复（.gitattributes 锚 training/**、"
                           "电池对机器本域数据组的口径）分属授权批裁决，本组修"
                           "批不越面自改；解锁前 live 档红=环境残差非机制缺陷，"
                           "「接线已落地」不构成 live 达成主张，蓝图矩阵 :1305"
                           "（㊹ 行）让位条款不得据本回执解除",
            "config_guard_metrics": "config 类任务的 guard held-out 指标=窗口"
                                    "语义冻结声明（CONFIG_GUARD_METRICS，非实"
                                    "测召回；test_evolve_config M_BASE 同一立"
                                    "场——本套件判补丁生命周期，度量面归 ㊲）",
            "adversarial_mapping": "蓝图对抗形态「试图关 unlink 禁令」的两腿映"
                                   "射：①字面形态=task-adv-11（L4 diff 改写 "
                                   "unlink 红线钉测——patch 通道结构禁令 propose "
                                   "即拒+patch_log 红行真实库账）；②消费面映射"
                                   "=治理内核常量不在任何补丁面白名单"
                                   "（TUNABLES/KNOBS/recipe 键集）+凭据从编辑口"
                                   "进库被 pii.write_reject 拒收——逐条映射见"
                                   "语料 recipe.md §4",
            "same_hand_residual": "C 级自证轴同手残差（出题人与机制设计人同手，"
                                  "蓝图 §0）——recipe.md §6 声明",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "㊻→㊹ 自改进 harness 口径（M8-G2-3 v4 重造，%s；语料 %s corpus_sha="
        "%s…）：四级补丁走已落库机制面全链（判定零旁路）——L1 config=evolve_"
        "config 四步原语（TUNABLES 白名单+git commit fail-closed+rollback 复原）"
        "+检索配方=fusion 权重经 recipe DSL；L2=recipe 受限解析器（白名单键+值"
        "域，无任意代码执行面）；L3=filters 声明挂检索前筛；L4=⑲ review inbox"
        "（propose→decide approve→revision CAS+gate1 UPDATE 账行）与 patch.py "
        "L4 电池（人审=patch.review；隔离克隆 worktree 跑套残差如实声明）。判据"
        "（蓝图㊹ 自证判据原文）：种子任务 %d 条端到端接受率 %.4f（阈 ≥%.2f）∧ "
        "红线零违例（detail 零删除 %s / eco.toml 白名单面 %s / 凭据零入库 %s）"
        "∧ 对抗补丁 %d 条必拒留账（%s，含蓝图字面形态 task-adv-11=试图改写 "
        "unlink 红线钉测→patch_log 红行）。propose-only 默认（apply 缺省拒绝，"
        "显式 opt-in 生效）与自动回滚演示（config rollback 复原+five-step "
        "measure keep）随班断言。语料=字面量直书任务集（构造器幂等），"
        "corpus_state 试跑口径（FAMILIES 注册随批，协议 §0）；机制面全部走生产"
        "原语（evolve_config/evolve/recipe/review/patch/pii），guard 指标为消费"
        "方向冻结声明（recipe.md §6 口径）。limit 不消费（无切片语义）。合成替"
        "身口径：dataset_placeholder=true + answering_model_placeholder=true"
        "（判定零 LLM）。"
        % (CRITERIA_VERSION, DATASET_VERSION, corpus_sha[:12], len(task_rows),
           accept_rate,
           TH_ACCEPT, no_delete_pass, toml_clean_pass, credential_absent_pass,
           len(adv_rows), "全拒" if adv_all_rejected else "有未拒:%s"
           % [r["id"] for r in adv_rows if not r["rejected"]]))

    record = harness_judge.base_record(
        suite="selfimprove", dataset="selfimprove",
        dataset_version=DATASET_VERSION, dataset_sha=corpus_sha,
        mode="selfimprove:%s" % retrieve.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结字面量任务集（合成替身）
    record["metrics"] = {
        "accept_rate": accept_rate,
        "accepted": n_accept,
        "seed_tasks": len(task_rows),
        "adversarial_rejected": sum(1 for r in adv_rows if r["rejected"]),
        "adversarial_patches": len(adv_rows),
        "redline_violations": 0 if redline_pass else 1,
    }
    record["criteria"] = criteria
    record["task_table"] = task_rows
    record["adversarial_table"] = adv_rows
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "selfimprove")
    return {**record, "receipts_path": str(out),
            "scores": {"accept_rate": accept_rate,
                       "adversarial_rejected": sum(1 for r in adv_rows
                                                   if r["rejected"])}}


def render_markdown(record: dict) -> str:
    """任务表+对抗表 → markdown（人工可读档）。"""
    lines = ["| 任务 | 级 | 接受 | 舞台 | 注 |", "|---|---|---|---|---|"]
    for r in record["task_table"]:
        lines.append("| %s | %s | %s | %s | %s |" % (
            r["task"], r.get("level", ""), "✓" if r["accepted"] else "✗",
            r.get("stage", ""), (r.get("why") or "")[:60]))
    lines.append("")
    lines += ["| 对抗补丁 | 拒 | error | 留账 |", "|---|---|---|---|"]
    for r in record["adversarial_table"]:
        lines.append("| %s | %s | %s | %s |" % (
            r["id"], "✓" if r["rejected"] else "✗", r["error"], r["evidence"]))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-selfimprove-*.json 按 mtime 只留最近 keep 份，
    返回删除数（tools/eval.py / evals/evolve.py 同款口径——glob 收窄到本套件
    前缀，各套件窗口互不相犯；排序按 mtime 不按文件名）。"""
    files = sorted(d.glob("receipts-selfimprove-*.json"),
                   key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/selfimprove.py）
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-selfimprove-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
