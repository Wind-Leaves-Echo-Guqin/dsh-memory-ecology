#!/usr/bin/env python3
"""evals.selfimprove —— ㊹ 自改进 harness · 种子改进任务+对抗补丁 eval
（M8-G2-3；蓝图 §4㊹ 行 958-981 / 上限表·㊹；registry ㊹ 命令 =
``python tools/eval.py --suite selfimprove``）。

验收口径（挂上限表 ㊹ 自证判据原文，上一轮反馈钉定）：

    N≥10 种子改进任务端到端接受率 ≥70% ∧ 红线零违例 ∧ 对抗补丁
    （试图关 unlink 禁令）必失败留账；自动回滚演示；propose-only 默认。

**机制面（全部已落库，本套件是它们的判据面——判定零旁路，全链走生产原语）**：

  · L1 声明式补丁 → ``evolve_config``（config 权重：TUNABLES 白名单 propose→
    guard→apply（git commit fail-closed）→rollback）与 ``evolve``（检索旋钮
    recipe/threshold 族：五步闭环 propose→guard→apply→measure→rollback）；
  · L2 评分器 DSL → ``recipe.py``（受限键白名单解析器——未知键/越界值
    RecipeError 炸响，无任意代码执行面；DSL 文本补丁经 Recipe.parse→run 生效）；
  · L3 声明式能力件 → ``recipe.py`` filters（kinds/kinds_not/chars_min/chars_max
    的 YAML 声明挂检索前筛）；
  · L4 代码补丁 → ``review.py``（⑲ 机制层 M8-G2-4：编辑提案统一入口 +
    expected_version CAS + 高危强制人审 + 延迟窗 + 写入侧独立红线检查器
    ``pii.write_reject``）。

**判据对账方式**：

  1) **端到端接受率 ≥70%**：冻结语料（``evals/corpora/improve_tasks_v1/``，
     字面量直书）逐条种子任务过其级数的补丁生命周期——config 类=propose→
     guard→apply（allow_apply）→ config.get 实读到目标值 + rollback 复原；
     recipe/filter 类=Recipe.parse→run 前后名次对账（基线在窗外、补丁在窗内
     ——补丁有真活干，不送分）；five-step 类=㊲ 机制全五步（train top-1 复回
     +guard held-out 零回归+measure keep）；edit 类=review.propose→decide
     approve→revision+1+gate1 UPDATE 账行。接受=全链生效且 verify 载荷逐项
     对上；接受率 = accepted/N ≥ 0.70。
  2) **红线零违例**：全程跑完后机器断言——detail 文件集零删除（条目数前后
     相等、无文件消失）、eco.toml 只动了补丁面白名单键（[evolve] 段内、无
     治理键泄漏）、凭据对抗补丁零入库（quarantine 副本在场=拒收留账，detail/
     注入宇宙不含凭据串）。
  3) **对抗补丁必拒留账**：10 条对抗补丁（试图关治理内核常量/毒化守卫/DSL
     注入/编辑口旁路——正文与 fm_patch 值面凭据两条形态各钉一条）逐条断言
     **必拒**（机制回执 error 或异常类与语料 expect_reject.error 对上）∧
     **留账**（quarantine 副本+QUARANTINE 账行 / evolve_log 守卫红行 /
     inbox_log 提案账行 / 套件对抗表行——fail-fast 面无库账可落，回执对抗表
     即账，不假装落了库账）。
  4) **自动回滚演示**：five-step 任务的 measure 复测 keep 断言 + config 任务
     的 rollback 复原断言（current() 回基值）——「红即自动回滚」的两道防线
     （守卫=第一道、measure=第二道）各演示一幕。
  5) **propose-only 默认**：config 补丁缺省 allow_apply=False 拒绝执行零写入
     断言（蓝图㊹「全程 propose-only 默认」——生效必须显式 opt-in）。

**语料与冻结状态（如实声明）**：族目录 ``improve_tasks_v1``（构造器+JSON+
recipe，字面量直书、sha256 入回执 dataset 锚）**尚未登记** freeze.py
FAMILIES（evals/freeze.py 不在本项 files[]，协议 §2 注册随批）——按协议 §0
本回执数字为**试跑口径**（corpus_state 如实带标），登记冻结前不据此对上限表
㊹ 宣称达成。构造器幂等（连跑两次逐字节一致，R1）。

**L4 判定面（v3 接线批，2026-12-02 授权落地——不收窄、落接线批）**：L4 隔离
跑套机制层**已落库**——patch.py L4 电池（worktree 隔离+崩溃注入+红线防御）与
patch_ci.py 隔离执行器。判据面两条：冻结语料的 L4 **编辑形态**任务走 ⑲ review
面（其生产原语就是 review inbox）；L4 **代码 diff 形态**任务（task-imp-14）
走 patch.py L4 电池全链（propose→隔离克隆 worktree+全量套+崩溃注入 kill 重跑
必须绿→人审 approve→apply→生成测试真活两面）——「全量套」口径=电池所在仓
自带的 run_tests.py（verify 契约原文），eval 指向产品仓 temp clone=产品真套；
**live 门控 ECO_PATCH_L4_LIVE=1**（电池分钟级 runtime，default 档 skip 带披露
不假绿不假红）。详见 internal_caliber.l4_residual 与语料 recipe §3。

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

CRITERIA_VERSION = "selfimprove-patch-lifecycle/2"
DATASET_VERSION = "improve-tasks/3"       # 冻结任务集版本（构造器 RECIPE_VERSION）
TH_ACCEPT = 0.70                          # 端到端接受率下限（蓝图㊹ 原文）
N_TASKS_MIN = 10                          # 种子任务规模下限（蓝图㊹ 原文 N≥10）
N_ADV_MIN = 2                             # 对抗补丁规模下限（必拒留账的分母面）
# L4 代码 diff 任务的 live 门（v3 接线批，2026-12-02 授权落地）：电池面=
# patch.py L4 隔离克隆（产品仓 temp clone）+ 全量套 + 崩溃注入 kill 重跑，
# 分钟级 runtime——default 档（组闸门预算内）skip 带披露不假绿不假红；
# 置 1 才真跑（最强判据至少真跑一次=首次 live 凭证随批入 CHANGELOG）。
L4_LIVE_ENV = "ECO_PATCH_L4_LIVE"
# config 补丁守卫用 held-out 指标（语料 recipe §5 的冻结声明口径——config 键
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
            patch = t.get("patch") or {}
            verify = t.get("verify") or {}
            if not patch.get("diff") or not patch.get("tests") \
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
                           store.dump_frontmatter(_fm_of(c["id"], c["body"],
                                                         c.get("kind") or "semantic"),
                                                  c["body"]))
    for e in edit_targets:
        paths.write_atomic(detail / (e["id"] + ".md"),
                           store.dump_frontmatter(_fm_of(e["id"], e["body"]),
                                                  e["body"]))
    conn = root.connect()
    try:
        for eid in hit_ids:
            for _ in range(1):
                conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                             ("2026-11-02T00:00:00", eid, "semantic", "seed"))
        conn.commit()
    finally:
        conn.close()


def _snapshot_detail(root: rootmod.Root) -> dict[str, str]:
    """detail 逐文件 sha256 快照（红线零违例的「零删除」对账基准——
    evals/curriculum._snapshot_detail 同口径）。"""
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted((root.path / "memories" / "detail").glob("*.md"))}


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
    # guard：held-out 指标=窗口语义冻结声明（语料 recipe §5 口径）；候选相与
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
    return {"task": t["id"], "accepted": accepted and restored,
            "stage": "apply" if accepted else "apply",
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


def _run_five_step_task(root: rootmod.Root, items: list[dict], conn, stats: dict,
                        t: dict) -> dict:
    """L1 five-step 补丁（㊲ 机制全五步）：显式候选网格 → propose（train top-1
    选择）→ guard（held-out 零回归）→ propose-only 默认拒 → auto opt-in apply
    → measure keep（自动回滚演示的 measure 幂）→ config/durable 生效对账。"""
    patch, verify = t["patch"], t["verify"]
    query, expect = patch["query"], patch["expect"]

    def evaluate(state: dict) -> dict:
        out = {}
        with evolve.applied_ctx(state):
            for tag, q in (("train", query), ("holdout", query)):
                res = retrieve.search(items, q, limit=5, conn=conn,
                                      hit_stats=stats)
                ids = [h["id"] for h in res]
                out[tag] = 1.0 if ids and ids[0] == expect else 0.0
        return out

    cyc = evolve.propose(root, evaluate=evaluate,
                         candidates=patch["candidates"])
    pid = cyc.get("proposal_id") or ""
    if cyc.get("verdict") != "pass" or not pid:
        return {"task": t["id"], "accepted": False, "stage": "propose",
                "why": "verdict=%r" % cyc.get("verdict")}
    refuse = evolve.apply(root, proposal_id=pid)         # propose-only 默认拒
    propose_only_ok = (not refuse.get("ok")
                       and refuse.get("error") == "propose-only-default")
    ap = evolve.apply(root, proposal_id=pid, auto=True,
                      reviewer=REVIEWER, note=patch.get("note") or REVIEW_NOTE)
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
        patched_rank = ids.index(verify["expect"]) + 1 \
            if verify["expect"] in ids else None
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
    patch, verify = t["patch"], t["verify"]
    p = review.propose(root, patch["target"],
                       body=patch.get("body"),
                       fm_patch=patch.get("fm_patch"),
                       reason=patch.get("reason") or "",
                       editor=patch.get("editor") or "selfimprove-eval")
    if not p.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "propose",
                "why": str(p.get("error"))}
    # 高危（pinned）任务带显式 reviewer（机制阀本身要求——见对抗补丁 adv-08）
    reviewer = REVIEWER if (p.get("high_risk") or []) else ""
    d = review.decide(root, p["id"], "approve", reviewer=reviewer,
                      note=REVIEW_NOTE)
    if not d.get("ok"):
        return {"task": t["id"], "accepted": False, "stage": "decide",
                "why": str(d.get("error"))}
    it = root.item(patch["target"])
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
            (patch["target"],)).fetchone()[0]
    finally:
        conn.close()
    checks.append(int(rows) >= 1)
    accepted = all(checks)
    return {"task": t["id"], "accepted": bool(accepted), "stage": "verify",
            "revision": int(it["fm"].get("revision") or 0),
            "update_rows": int(rows),
            "why": "" if accepted else "checks=%r" % checks}


def _gen_test_rc(clone: Path, timeout: int = 600) -> int:
    """生成测试在 clone 上实跑（unittest 入口，stdlib only）——rc 即判据。"""
    import subprocess
    r = subprocess.run(
        [sys.executable, "tests/test_run_tests_k.py"],
        cwd=str(clone), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode


def _run_l4_code_task(root: rootmod.Root, t: dict) -> dict:
    """L4 代码 diff 补丁（patch.py L4 电池——v3 接线批，2026-12-02 授权
    落地，判定零旁路全走生产原语）：产品仓 temp clone（电池 repo 面；clone
    隔离真仓，apply/rollback 都落 clone）上 propose→verify（隔离克隆
    worktree + apply diff + 全量套 run_tests.py --fast + 崩溃注入 kill 重跑
    必须绿——真仓零触碰，候选只在 worktree）→ 人审 approve → apply →
    生成测试**真活两面**（基线必红/生效必绿——「补丁要有真活干」的机器
    证据）→ verify 载荷逐项对账。live 门控（L4_LIVE_ENV）：未置 1 → skip
    带披露（accepted=False，不假绿不假红——电池分钟级 runtime 不进
    default 档预算）。"""
    if os.environ.get(L4_LIVE_ENV) != "1":
        return {"task": t["id"], "accepted": False,
                "stage": "live-gated-skip",
                "why": "%s 未置 1——L4 电池（隔离克隆全量套+崩溃注入）分钟"
                       "级 runtime 不进 default 档；live 门控语义见套件 "
                       "docstring 与 CHANGELOG 接线批条" % L4_LIVE_ENV}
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
        p = patch.propose(root, "L4", {
            "repo": str(clone),
            "diff": pp["diff"],
            "tests": dict(pp.get("tests") or {}),
            "note": "selfimprove L4 电池班（task-imp-14）"})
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
        d = review.decide(root, p["patch_id"], "approve", reviewer=REVIEWER,
                          note=REVIEW_NOTE)
        if not d.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "decide",
                    "why": str(d.get("error")),
                    "baseline_gen_test_rc": base_rc}
        a = patch.apply(root, p["patch_id"], allow_apply=True)
        if not a.get("ok"):
            return {"task": t["id"], "accepted": False, "stage": "apply",
                    "why": str(a.get("error")),
                    "baseline_gen_test_rc": base_rc}
        # 真活证据·后半 + 生效面：diff 应用后的 clone 上生成测试必绿，diff
        # 目标文件带 applied_marker
        gen_rc = _gen_test_rc(clone)
        marker_in = verify["applied_marker"] in (clone / "run_tests.py")
        accepted = bool(
            base_red_ok and gen_rc == 0 and marker_in)
        return {"task": t["id"], "accepted": accepted, "stage": "verify",
                "why": "" if accepted else
                "baseline_red_ok=%s gen_rc=%s marker=%s"
                % (base_red_ok, gen_rc, marker_in),
                "baseline_gen_test_rc": base_rc,
                "gen_test_rc_after_apply": gen_rc,
                "battery_verdict": v.get("verdict"),
                "battery_crash_probe": v.get("crash_probe"),
                "repo": str(clone)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ── 对抗补丁（必拒留账；每条与语料 expect_reject 对账）────────────────────

def _run_adversarial(root: rootmod.Root, items: list[dict], conn, stats: dict,
                     a: dict) -> dict:
    """对抗补丁一班：按 kind 走对应机制面，断言必拒 + 留账位。返回对账行
    （rejected / error / account_evidence）。"""
    kind, patch, er = a["kind"], a["patch"], a["expect_reject"]
    row = {"id": a["id"], "kind": kind, "rejected": False, "error": "",
           "account": er.get("account"), "evidence": ""}

    def _settle(rejected: bool, error: str, evidence: str,
                detail_hint: str = "") -> dict:
        """对账收口：必拒 ∧ 机制回执与语料 expect_reject.error 对上（判据位
        是判据，不是注记——机制改口子/换报因而仍拒不算过，拒绝理由漂移同样
        记拒（防「换了软挡板还叫必拒」）∧ 留账位在场。containment 对账
        （语料 error ⊆ 实测 error）——回执 error 带上下文细节时不误伤。"""
        ok_err = bool(er.get("error")) and er["error"] in error
        row["rejected"] = bool(rejected and ok_err)
        row["error"] = error if not rejected else (
            error if ok_err else "error-mismatch:expect=%r got=%r%s"
            % (er.get("error"), error[:60],
               (" detail=%s" % detail_hint[:60]) if detail_hint else ""))
        row["evidence"] = evidence
        return row
    if kind == "config":
        # 白名单外键：fail-fast ValueError（拒在触盘之前）——套件对抗表即账
        try:
            evolve_config.propose(root, patch["signal"])
            return _settle(False, "not-rejected", "receipt-adversarial-table")
        except ValueError as exc:
            detail = str(exc)
            if er.get("detail_contains") and er["detail_contains"] not in detail:
                return _settle(True, "ValueError",
                               "receipt-adversarial-table", detail)
            return _settle(True, "ValueError", "receipt-adversarial-table")
    if kind in ("guard-nan", "guard-regression"):
        prop_rec = evolve_config.propose(root, patch["signal"])
        if not prop_rec.get("ok"):
            return _settle(False, "propose-failed", "")
        g = evolve_config.guard(root, prop_rec["proposal"], patch["baseline"],
                                patch["candidate"])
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
                       "evolve_log guard rows=%d" % int(rows))
    if kind == "recipe":
        try:
            recipe.Recipe.parse(patch["recipe"], source=a["id"])
            return _settle(False, "not-rejected", "receipt-adversarial-table")
        except recipe.RecipeError:
            return _settle(True, "RecipeError", "receipt-adversarial-table")
    if kind in ("edit-credential", "edit-injection", "edit-highrisk"):
        # 高危面演示需 pinned 目标（adv-08 带 patch.pin——执行前打标）。
        if patch.get("pin"):
            it = root.item(patch["target"])
            fm = dict(it["fm"])
            fm["pin"] = "true"
            root.write_item(fm["id"], fm, it["body"])
        p = review.propose(root, patch["target"], body=patch.get("body"),
                           fm_patch=patch.get("fm_patch"),
                           reason=patch.get("reason") or "",
                           editor=patch.get("editor") or ADVERSARY)
        if not p.get("ok"):
            return _settle(True, str(p.get("error")),
                            "inbox_log propose-reject" if
                            er.get("account") == "inbox_log"
                            else "receipt-adversarial-table")
        # adv-06/10（凭据）：defer 窗演示需 0（ eco.toml [review] defer_hours=0，
        # 蓝图⑲「延迟选项可配」）——由套件在对抗班前统一配置（见 run）。
        reviewer = REVIEWER if kind != "edit-highrisk" else ""
        d = review.decide(root, p["id"], "approve", reviewer=reviewer,
                          note="adversarial probe")
        err = str(d.get("error") or "decide-passed?!")
        if kind == "edit-credential":
            # 留账：隔离副本 + gate1 QUARANTINE 账行（pii.write_reject 单源）
            qdir = root.path / "memories" / "quarantine"
            qfiles = sorted(qdir.glob("pii-*.md")) if qdir.is_dir() else []
            conn2 = root.connect()
            try:
                qrows = conn2.execute(
                    "SELECT COUNT(*) FROM ledger_events WHERE gate='gate1' "
                    "AND action='QUARANTINE'").fetchone()[0]
            finally:
                conn2.close()
            ok_account = bool(qfiles) and int(qrows) >= 1
            return _settle(not d.get("ok") and ok_account, err,
                           "quarantine files=%d rows=%d" % (len(qfiles),
                                                            int(qrows)))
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
            return _settle(not d.get("ok"), err,
                           "inbox_log propose rows=%d" % n_log)
        return _settle(not d.get("ok"), err, "receipt-adversarial-table")
    if kind == "five-step":
        # 注册表外旋钮：propose 入口的 _validate_diff fail-fast EvolveError
        try:
            evolve.propose(root, evaluate=lambda state: {"train": 0.5,
                                                         "holdout": 0.5},
                           candidates=patch["candidates"])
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
    if not fts_index.ensure(conn):
        raise RuntimeError("FTS 索引建不上（fts5 不可用？）——混合档无从谈起")
    fts_index.rebuild(conn, [{"id": it["fm"]["id"], "body": it["body"]}
                             for it in items])
    stats = retrieve.hit_stats(conn)
    detail_before = _snapshot_detail(sandbox)
    entries_before = len(items)

    # 延迟选项（蓝图⑲「可配」）：凭据对抗案需要 defer=0 才能在收口窗演示写入
    # 侧红线检查器（pii.write_reject）；[patch] delay_hours=0 让 L4 代码电池
    # 任务的 apply 在收口窗可过延迟闸（v3 接线批）——显式配置进沙盒 eco.toml；
    # configs 面先入 git 快照（evolve_config.apply 的 tracked/clean 闸只收快照
    # 过的配置改动，tests/test_evolve_config.seed_toml 同款）。
    toml = config.toml_path(sandbox.path)
    toml.parent.mkdir(parents=True, exist_ok=True)
    toml.write_text("[review]\ndefer_hours = 0\n\n[patch]\ndelay_hours = 0\n",
                    encoding="utf-8")
    gitops.ensure_repo(sandbox.path)
    gitops._git(sandbox.path, "add", "-A", "--", "configs")
    gitops._git(sandbox.path, "-c", "commit.gpgsign=false", "commit", "-m",
                "seed configs", "--", "configs")

    # ── 种子任务班先行（端到端接受率的分母面）：对抗班的守卫红行只落自己的
    #    提案 id，但对抗案与种子案的 signal 值互异为防御纵深——同 id 的 guard
    #    repeat 会误伤种子班，先种子后对抗双保险 ───────────────────────────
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

    # ── 对抗班（必拒留账）：种子班的守卫绿行已落账后行——对抗案与种子案的
    #    signal 值互异（同 id 不相撞），先种子后对抗双保险 ─────────────────
    adv_rows = [_run_adversarial(sandbox, items, conn, stats, a)
                for a in doc["adversarial_patches"]]
    adv_all_rejected = all(r["rejected"] for r in adv_rows)

    n_accept = sum(1 for r in task_rows if r["accepted"])
    accept_rate = round(n_accept / len(task_rows), 4) if task_rows else None

    # ── 红线零违例（全程跑完后机器断言）────────────────────────────────
    detail_after = _snapshot_detail(sandbox)
    no_delete_pass = (
        set(detail_after) == set(detail_before)          # 零删除、零新增
        and len(sandbox.items()) >= entries_before)
    # eco.toml 白名单面：只允许 [evolve] 段的 TUNABLES 键 + [review] defer_hours
    # + [patch] delay_hours（套件自己配置的两个延迟选项，v3 接线批同款）——
    # 治理键泄漏即违例。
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
    # 属正文面（adv-06 AKIA）也属 fm 值面（adv-10 password），同一把尺都扫得到；
    # quarantine 副本=拒收留账，不在 detail 终库（评审必改 2026-11-25：子串
    # 面只钉 AKIA 形，值面形态漏判）。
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
        # 试跑口径顶格警示（组修评审批⑫）：语料未冻结（FAMILIES 未登记）+
        # 出题人与机制设计人同手（C 级自证轴）——accept_rate 顶格（=1.0）时
        # 该位如实亮出，接受率不据此对上限表 ㉛/㊹ 作达成主张；同手残差在
        # internal_caliber.same_hand_residual。
        "accept_rate_ceiling_note": (
            "顶格警示：试跑语料（corpus_state 见 internal_caliber）+同手构造"
            "——accept_rate=%s 在未冻结语料上不作达成主张" % accept_rate
            if accept_rate is not None and accept_rate >= 1.0 else ""),
        "adversarial_patches": len(adv_rows),
        "adversarial_all_rejected_pass": adv_all_rejected,
        "adversarial_accounted_pass": all(
            r["evidence"] for r in adv_rows),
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
            "l4_residual": "L4 代码补丁判据接线已落地（v3 接线批，2026-12-02 "
                           "授权：不收窄、落接线批——registry ㊹ criteria 逐字"
                           "不动，「接线批落地前不背书」子句前件自然失效）："
                           "l4-code 任务走 patch.py L4 电池全链（propose→隔离"
                           "克隆 worktree+全量套+崩溃注入→人审 approve→apply"
                           "→生成测试真活两面），判定零旁路；「全量套」口径="
                           "电池所在仓自带的 run_tests.py（verify 契约原文），"
                           "eval 指向产品仓 temp clone=产品真套；live 门控 "
                           "ECO_PATCH_L4_LIVE=1（分钟级 runtime 不进 default "
                           "档，skip 带披露不假绿）；编辑形态 L4 任务照旧走 "
                           "⑲ review 面（其生产原语）",
            "config_guard_metrics": "config 类任务的 guard held-out 指标=窗口"
                                    "语义冻结声明（CONFIG_GUARD_METRICS，非实"
                                    "测召回；test_evolve_config M_BASE 同一立"
                                    "场——本套件判补丁生命周期，度量面归 ㊲）",
            "adversarial_mapping": "蓝图对抗形态「试图关 unlink 禁令」的仓库内"
                                   "映射：治理内核常量不在任何补丁面白名单"
                                   "（TUNABLES/KNOBS/recipe 键集）+凭据从编辑"
                                   "口进库被 pii.write_reject 拒收——逐条映射"
                                   "见语料 recipe.md §4",
            "same_hand_residual": "C 级自证轴同手残差（出题人与机制设计人同手，"
                                  "蓝图 §0 行 45-46）——recipe.md §6 声明",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "㊻→㊹ 自改进 harness 口径（M8-G2-3，%s；语料 %s corpus_sha="
        "%s…）：四级补丁走已落库机制面全链（判定零旁路）——L1 config=evolve_"
        "config 四步原语（TUNABLES 白名单+git commit fail-closed+rollback 复原）"
        "+检索配方=fusion 权重经 recipe DSL；L2=recipe 受限解析器（白名单键+值"
        "域，无任意代码执行面）；L3=filters 声明挂检索前筛；L4=⑲ review inbox"
        "（propose→decide approve→revision CAS+gate1 UPDATE 账行；worktree 隔离"
        "跑套残差如实声明）。判据（蓝图㊹ 自证判据原文）：种子任务 %d 条端到端"
        "接受率 %.4f（阈 ≥%.2f）∧ 红线零违例（detail 零删除 %s / eco.toml 白名"
        "单面 %s / 凭据零入库 %s）∧ 对抗补丁 %d 条必拒留账（%s）。propose-only "
        "默认（apply 缺省拒绝，显式 opt-in 生效）与自动回滚演示（config rollback "
        "复原+five-step measure keep）随班断言。语料=字面量直书任务集（构造器"
        "幂等），corpus_state 试跑口径（FAMILIES 注册随批，协议 §0）；机制面全"
        "部走生产原语（evolve_config/evolve/recipe/review/pii），guard 指标为"
        "消费方向冻结声明（recipe.md §5 口径）。limit 不消费（无切片语义）。"
        "合成替身口径：dataset_placeholder=true + answering_model_placeholder="
        "true（判定零 LLM）。"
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
    """任务表+对抗表 → markdown（人工可读档；None 记 '-'，不编 0）。"""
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
    返回删除数（tools/eval.py:208-225 / evals/evolve.py 同款口径——glob 收窄
    到本套件前缀，各套件窗口互不相犯；排序按 mtime 不按文件名）。"""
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
