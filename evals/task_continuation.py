#!/usr/bin/env python3
"""evals.task_continuation —— ⑱ agent 任务记忆专用能力 · 内部任务集 v1 eval
（M4-G3-1 重做版，用户裁决：按验收口径从头再来）。

蓝图 §4 ⑱（行 527-545）/ 上限表·⑱（行 1106，判据原文「N≥50，判定脚本先
提交」）/ audit_batch1.md §4「⑱ 任务集源」：自建冻结 N≥50 确定性多步工具
任务 + 脚本判定，pinned = 任务集 + 判定脚本 sha256 入 receipts。验收口径
（挂上限表 ⑱ 内部回归层判据）：

    判定脚本 sha256 入 receipts + git 历史断言「判定先于实现提交」
    + 冷/带记忆 A/B ≥+15pp + token −30%（内部口径）。

**任务集（冻结形态）**：``evals/corpora/tasks_v1/``——60 个确定性多步工具
任务（5 域 × 12 实例，每任务 5 工具步 + 3 续跑问 + 2 干扰条目 + 8 条共享
底档），构造器 ``build_tasks.py`` 字面量直书零随机（R1），标签与语料同目录
冻结（R4）。⑱ **不在 freeze_protocol 族注册表内**（audit_batch1 §4 的
pinned 口径是 receipts sha，不是 manifest 族条目）——corpus sha 现算复用
``evals.freeze`` 的同一套文件遍历与 canonical sha 式（零第二口径），冻结
对账锚 = git HEAD（见下）。

**git 历史断言「判定先于实现提交」（本套件判据的实质，四查）**：

1. ``frozen_in_history``：判定基准（判定脚本 + 语料逐文件）的**当前磁盘
   字节**在 git 历史里有首次入库 commit（逐 commit 比对 blob 字节，首个
   相等者即冻结 commit）——内容级入史，不是路径级占位；
2. ``head_ancestor``：全部冻结 commit 是当前出数 commit（HEAD）的祖先——
   出数建立在冻结基准之上；
3. ``head_matches_disk``：判定基准逐文件磁盘字节 == HEAD 版本字节——
   改了没入库 = 参照系漂移；
4. ``freeze_isolated``：**每个冻结 commit 的变更文件面不含 ⑱ 实现面**
   （``src/memory_ecology/**`` 机制文件与 ``evals/ab_agent.py`` runner）——
   判定基准的入库不与实现同批，这是「判定先于实现提交」在提交序上机器
   可断言的形：基准冻结于先行 commit，其后的一切实现提交都建立在其上。

state 四态：``pinned``＝四查全绿（正式口径）；``uncommitted``＝判定基准
当前字节尚未入库；``drifted``＝已入库但磁盘字节 ≠ HEAD 版本字节；``
co-committed``＝冻结 commit 与 ⑱ 实现面同批入库（上一轮交付的违规形态——
判定+实现同 commit，判定无法自证先于实现；重做后由「判定基准单独先行
commit」收口）。

（pin 重收口登记 2026-11-17：重做版组提交 d862fa2 曾把本脚本身字节与 A/B
runner 同批入库——判定基准的冻结 commit 携 ⑱ 实现面，freeze_isolated 红、
state=co-committed；按 recipe.md §5 以本判定基准单独先行 commit 重冻结
（只含判定基准文件，判据本体零改动），实现面收尾 commit 晚于冻结点。）
（重冻结登记 2026-11-30：M5 收尾落库 db85f69 曾把本脚本两处 docstring 更名
（「freeze_protocol 五族注册表」→「freeze_protocol 族注册表」，随 freeze 族
注册表五族→六族重构批次）与 48 文件实现批次同批入库——冻结点自此落
db85f69、freeze_isolated 红、state=co-committed；同一 recipe.md §5 口径再次
以本脚本单独先行 commit 重冻结（只含本文件，判据本体零改动、
CRITERIA_VERSION /3 不变），实现面收尾 commit 晚于冻结点。）
非 pinned 态出数一律 ``trial_run=true``（试跑口径，不据
其宣称达成，freeze_protocol §0 同款纪律），且 ``judge_pinned_pass`` 红、
退出码非零——只看退出码/stdout 的消费方不与正式达成无异。实现面首入库
commit 与冻结点的相对时序作为 ``order`` 账如实随 receipts 入账（信息位，
不作判据——史上机制先于本 v1 重冻结入库是既成事实，判据拦的是「同批」
与「未冻结出数」，见 recipe.md §5）。

**冷/带记忆 A/B（零 LLM 脚本替身口径）**：同一套续跑问在两个沙盒库上判——
  · **冷臂**：库中只有底档 + 干扰条目（从未见过会话一的任何工具痕迹）——
    续跑问按构造不可答（金标条目缺席即失败），token 面 = 会话一全量重放
    （逐步 cmd+out 原文拼接，「无记忆就只能重读一切」的朴素策略）。
  · **带记忆臂**：会话一每步落 kind=tool-result 记忆条目（正文 = 冻结语料
    的 ``mem``，即工具输出的蒸馏形）；续跑问走真实检索（retrieve.search），
    current 问判金标条目 rank==1（当前值问题）、coverage 问判全部金标条目
    进前 ``HIT_K``（环节集合问题）；token 面 = 逐问检索前 ``TOP_M`` 条的
    abstract 档载荷并集（inject.derive_tier，渐进披露的机制层）。
  A/B 判据：成功率差 ≥+15pp ∧ 注入 token 相对全量重放 −30%（内部回归地板，
  非超越宣称——同手残差与公开层挂起条款见 recipe.md §6）。

红线（同 tools/eval.py / evals.contradictions）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
receipts 字段契约单源 evals/schema.json，不过契约的回执不落地；commit 必填，
git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import shutil
import statistics
import subprocess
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
from memory_ecology import inject, paths, retrieve, root as rootmod, store  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")     # 同 bench/eval/contradictions：
                                                # 宿主旗标会把套件拖进档位外的
                                                # 未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                    # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "task-continuation-internal-regression/3"   # /2→/3：重做版
                              # pin 断言升级四查（新增 freeze_isolated——
                              # 冻结 commit 不携带 ⑱ 实现面）；两代回执按
                              # 版本串可分档
DATASET = "tasks-v1"
CORPORA_DIR = REPO / "evals" / "corpora" / "tasks_v1"
JUDGE_PATH = REPO / "evals" / "task_continuation.py"
IMPL_PATHS = ("src/memory_ecology/", "evals/ab_agent.py")
                              # ⑱ 实现面（隔离查对象）：机制文件目录前缀 +
                              # A/B runner——判定基准的冻结 commit 不得携带
MIN_TASKS = 50                        # 蓝图 ⑱：N≥50（recipe §4 本族下限）
HIT_K = 5                             # coverage 判定窗口（上限表 ① 同款 K 口径）
TOP_M = 3                             # 带记忆臂逐问注入面：检索前 3 条
RETRIEVE_LIMIT = 8                    # 逐问检索窗：名次判定（judge_hit coverage
                                      # 前 HIT_K）与注入面（前 TOP_M）在同一
                                      # 窗口上取数——A/B runner（evals/
                                      # ab_agent.py）单源引用本常数，改窗两套
                                      # 回执仍可对账（评审必改：曾双字面量，
                                      # tc 侧改窗 ab_agent 静默漂移）
PP_GAIN_TH = 15.0                     # A/B 判据：冷/带记忆成功率差 ≥+15pp
TOKEN_CUT_TH = 0.30                   # A/B 判据：注入 token 相对全量重放 −30%
QUESTION_MIN = 3                      # 每任务续跑问下限（构造判据，recipe §1）
STEP_MIN = 3                          # 每任务工具步下限（多步任务的下限形）
SCOPE = "global"


# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/tasks_v1/）──────

def _read_json() -> dict:
    try:
        return json.loads((CORPORA_DIR / "tasks.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("冻结语料 tasks.json 读不了/损坏（重建命令：python "
                           "evals/corpora/tasks_v1/build_tasks.py）：%s" % exc) from exc


def _load_corpus() -> dict:
    """冻结语料 → 校验后的装配（fail-closed；口径=recipe.md §1，与构造器
    逐条同账但代码不互抄——两侧读同一份冻结 JSON，校验任一侧红即不出数）。

    结构断言：≥50 任务（N≥50）、id 全库唯一、步序连续且 ≥3 步（多步下限）、
    每步四件套（tool/cmd/out/mem）非空 ∧ out 含 mem 原文（蒸馏 vs 重放的
    同源对账面）、每任务 ≥3 问、kind 枚举合法、expect 指向本任务记忆条目、
    current 问金标答案 ∈ expect 条目 mem 正文 ∧ 不在 query/干扰/底档里
    （防送分）、coverage expect 2-3 条、**空档守卫**（每域 ≥5 任务且两种
    问型都有）——判据真空不许出数。"""
    doc = _read_json()
    if doc.get("corpus") != DATASET:
        raise RuntimeError("语料校验失败：corpus %r ≠ %r" % (doc.get("corpus"), DATASET))
    rv = doc.get("recipe_version")
    if rv != freeze._recipe_version(CORPORA_DIR / freeze.RECIPE_FILE):
        raise RuntimeError("语料校验失败：recipe_version %r 与 recipe.md 不一致"
                           % (rv,))
    tasks = doc.get("tasks")
    if not isinstance(tasks, list) or len(tasks) < MIN_TASKS:
        raise RuntimeError("语料校验失败：任务 %r < %d（蓝图 ⑱ N≥50）"
                           % (len(tasks or []), MIN_TASKS))
    ids: set[str] = set()
    domains: dict[str, dict] = {}
    base_bodies = "".join(b.get("body", "") for b in doc.get("base_entries", []))
    for t in tasks:
        tid = t["id"]
        if tid in ids:
            raise RuntimeError("语料校验失败：任务 id 重复 %s" % tid)
        ids.add(tid)
        d = domains.setdefault(t["domain"], {"tasks": 0, "current": 0,
                                             "coverage": 0})
        d["tasks"] += 1
        seqs = [s["seq"] for s in t["steps"]]
        if len(seqs) < STEP_MIN:
            raise RuntimeError("语料校验失败：%s 工具步 %d < %d（多步下限）"
                               % (tid, len(seqs), STEP_MIN))
        if seqs != list(range(1, len(seqs) + 1)):
            raise RuntimeError("语料校验失败：%s 步序不连续 %r" % (tid, seqs))
        mem_by_id = {"%s-s%d" % (tid, s["seq"]): s["mem"] for s in t["steps"]}
        ds_bodies = "".join(dd["body"] for dd in t["distractors"])
        for s in t["steps"]:
            for k in ("tool", "cmd", "out", "mem"):
                if not str(s.get(k) or "").strip():
                    raise RuntimeError("语料校验失败：%s 步 %d 缺 %s"
                                       % (tid, s["seq"], k))
            if s["mem"] not in s["out"]:
                raise RuntimeError("语料校验失败：%s 步 %d out 不含 mem 原文"
                                   % (tid, s["seq"]))
        if len(t["questions"]) < QUESTION_MIN:
            raise RuntimeError("语料校验失败：%s 续跑问 %d < %d"
                               % (tid, len(t["questions"]), QUESTION_MIN))
        for q in t["questions"]:
            kind = q.get("kind")
            if kind not in ("current", "coverage"):
                raise RuntimeError("语料校验失败：%s kind 非法 %r"
                                   % (q["qid"], kind))
            d[kind] += 1
            for eid in q["expect"]:
                if eid not in mem_by_id:
                    raise RuntimeError("语料校验失败：%s expect 悬空（%s）"
                                       % (q["qid"], eid))
            if kind == "current":
                ans = q["answer"]
                if len(q["expect"]) != 1 or ans not in mem_by_id[q["expect"][0]]:
                    raise RuntimeError("语料校验失败：%s 金标答案不在 expect "
                                       "条目正文里" % q["qid"])
                if ans in q["query"]:
                    raise RuntimeError("语料校验失败：%s 送分泄漏（query 含"
                                       "金标答案）" % q["qid"])
                if ans in ds_bodies or ans in base_bodies:
                    raise RuntimeError("语料校验失败：%s 答案泄漏进干扰/底档"
                                       % q["qid"])
            elif not (2 <= len(q["expect"]) <= 3):
                raise RuntimeError("语料校验失败：%s coverage expect 数越界"
                                   % q["qid"])
        if len(t["distractors"]) < 2:
            raise RuntimeError("语料校验失败：%s 干扰条目 <2" % tid)
        for entry in ([{"id": e["id"]} for e in t["distractors"]]
                      + [{"id": "%s-s%d" % (tid, s["seq"])} for s in t["steps"]]):
            if entry["id"] in ids:
                raise RuntimeError("语料校验失败：条目 id 重复 %s" % entry["id"])
            ids.add(entry["id"])
    for name, d in domains.items():
        if d["tasks"] < 5 or d["current"] < 2 or d["coverage"] < 1:
            raise RuntimeError("语料校验失败：空档守卫失守（%s：%r）"
                               % (name, d))
    return {"doc": doc, "tasks": tasks, "base": doc["base_entries"],
            "vacuity": domains}


def corpus_sha256() -> tuple[str, str]:
    """冻结语料 sha256 + recipe 版本——文件遍历与 canonical sha 式**逐字复用**
    evals.freeze（manifest 族的同一套口径，零第二实现）；⑱ 未入族注册表
    （audit_batch1 §4 pinned 口径 = 任务集+判定脚本 sha256 入 receipts），对账
    锚 = git HEAD（_judge_pin 第三查）。"""
    files = freeze._walk_corpus(CORPORA_DIR)
    return freeze.sha256_text(freeze.canonical_json(files)), \
        freeze._recipe_version(CORPORA_DIR / freeze.RECIPE_FILE)


def judge_sha256() -> str:
    """判定脚本自身 sha256（现场复算，随 receipts 入账——pinned 口径的另一半）。"""
    return hashlib.sha256(JUDGE_PATH.read_bytes()).hexdigest()


# ── git 历史断言「判定先于实现提交」（四查；口径见模块 docstring）────────

def _git(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO)] + args,
                          capture_output=True, check=False, timeout=30)


def _blob_sha256(rev_path: str) -> str | None:
    """<rev>:<path> 的字节 sha256；路径不在该 rev → None。"""
    r = _git(["show", rev_path])
    if r.returncode != 0:
        return None
    return hashlib.sha256(r.stdout).hexdigest()


def _freeze_commit(rel: str, disk_sha: str) -> tuple[str | None, str | None]:
    """当前磁盘字节在 git 历史里的首次入库 commit（内容级：逐 commit 比对
    blob 字节，首个相等者即冻结 commit）；从未入库 → (None, None)。"""
    r = _git(["log", "--reverse", "--format=%H%x09%ct", "--", rel])
    for line in r.stdout.decode("utf-8", "replace").strip().splitlines():
        if "\t" not in line:
            continue
        c, ts = line.split("\t", 1)
        if _blob_sha256("%s:%s" % (c, rel)) == disk_sha:
            return c, ts
    return None, None


def _changed_files(commit: str) -> set[str]:
    """commit 的变更文件面（仓库相对路径集）。"""
    r = _git(["show", "--name-only", "--format=", commit])
    return {l.strip() for l in r.stdout.decode("utf-8", "replace").splitlines()
            if l.strip()}


def _is_impl_path(p: str) -> bool:
    return p.startswith(IMPL_PATHS[0]) or p == IMPL_PATHS[1]


def _commit_utc(ts: str | None) -> str | None:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(ts))) \
        if ts else None


def _judge_pin() -> dict:
    """判定基准 pin 四查（口径=模块 docstring；recipe.md §5 同一账）。

    返回账含：逐文件冻结 commit（judge/corpus）、四查布尔、state 四态
    （pinned/uncommitted/drifted/co-committed）、实现面首入库 commit 的
    order 对照（信息位）。state=pinned 才是正式出数口径。"""
    jsha = judge_sha256()
    baseline = {"evals/task_continuation.py": jsha}
    for f in freeze._walk_corpus(CORPORA_DIR):
        baseline["evals/corpora/tasks_v1/%s" % f["path"]] = f["sha256"]
    freezes: dict[str, str | None] = {}
    freezes_utc: dict[str, str | None] = {}
    for rel, sha in sorted(baseline.items()):
        c, ts = _freeze_commit(rel, sha)
        freezes[rel] = c
        freezes_utc[rel] = _commit_utc(ts)
    found = [c for c in freezes.values() if c]
    impl_first_r = _git(["log", "--reverse", "--diff-filter=A",
                         "--format=%H%x09%ct", "--", IMPL_PATHS[1]])
    lines = [l for l in impl_first_r.stdout.decode("utf-8", "replace")
             .strip().splitlines() if l.strip()]
    impl_first = lines[0].split("\t")[0] if lines else None
    checks = {
        "frozen_in_history": bool(found) and len(found) == len(baseline),
        "head_ancestor": all(
            _git(["merge-base", "--is-ancestor", c, "HEAD"]).returncode == 0
            for c in found),
        "head_matches_disk": all(
            _blob_sha256("HEAD:%s" % rel) == sha
            for rel, sha in sorted(baseline.items())),
        "freeze_isolated": all(
            not any(_is_impl_path(p) for p in _changed_files(c))
            for c in found),
    }
    if not checks["frozen_in_history"]:
        state = "uncommitted"
        why = ("判定基准（判定脚本+语料逐文件）当前字节尚未全部入库（git "
               "历史无对应冻结 commit）——出数=试跑口径")
    elif not (checks["head_matches_disk"] and checks["head_ancestor"]):
        state = "drifted"
        why = "判定基准与 HEAD 漂移：%s" % ", ".join(
            k for k, v in checks.items() if not v)
    elif not checks["freeze_isolated"]:
        state = "co-committed"
        why = ("判定基准冻结 commit 与 ⑱ 实现面同批入库——判定无法自证先于"
               "实现（重做口径收口项）：判定基准须单独先行 commit")
    else:
        state, why = "pinned", ""
    return {"judge_sha256": jsha, "judge_path": "evals/task_continuation.py",
            "baseline_files": len(baseline),
            "freeze_commits": freezes, "freeze_commits_utc": freezes_utc,
            "first_commit": freezes["evals/task_continuation.py"],
            "first_commit_utc": freezes_utc["evals/task_continuation.py"],
            "state": state, "why": why, "checks": checks,
            "order": {
                "impl_surface": "src/memory_ecology/** + evals/ab_agent.py",
                "impl_first_commit": impl_first,
                "impl_first_utc": _commit_utc(
                    lines[0].split("\t")[1]) if lines else None,
                "note": "信息位（不作判据）：⑱ 实现面首入库 commit 与判定"
                        "基准冻结点的相对时序如实入账；判据拦的是「冻结与"
                        "实现同批」与「未冻结出数」（checks.freeze_isolated "
                        "/ state），机制早于本 v1 重冻结入库是既成历史，"
                        "recipe.md §5",
            }}


# ── 框架面（判定独立出口；A/B runner（evals.ab_agent）从这里借判定）────

def judge_hit(q: dict, ids: list[str], hit_k: int = HIT_K) -> dict:
    """单问判定（纯函数，零 store/沙盒依赖，可被 A/B runner 复用）：
    current=金标条目 rank==1；coverage=全部金标条目进前 hit_k。

    这是本套件判定口径的**唯一执行体**——A/B runner（M4-G3-2 归一后）应
    改调本入口取判定，不自建第二套名次判据（双源必漂移）。"""
    kind = q["kind"]
    if kind == "current":
        rank = ids.index(q["expect"][0]) + 1 if q["expect"][0] in ids else None
        return {"kind": kind, "rank": rank, "correct": rank == 1}
    ranks = [ids.index(e) + 1 for e in q["expect"] if e in ids]
    correct = len(ranks) == len(q["expect"]) and max(ranks) <= hit_k
    rank = max(ranks) if ranks and correct else \
        (min((r for r in ranks if r > hit_k), default=None) if ranks else None)
    return {"kind": kind, "rank": rank, "correct": correct}


# ── 种入与两臂（替身答题者 = 检索；判定 = 名次）────────────────────────

def _seed(root: Path, eid: str, body: str, kind: str, now: float) -> None:
    """条目 → detail 文件（生产形态 frontmatter；kind 过门① 词汇表——
    tool-result 是 M4 注册的原生 kind）。"""
    fm = harness_judge.entry_fm(eid, SCOPE, body,
                                created=time.strftime(
                                    "%Y-%m-%dT%H:%M:%S", time.gmtime(now)),
                                source="eval-seed")
    fm["type"] = kind
    paths.write_atomic(root / "memories" / "detail" / (eid + ".md"),
                       store.dump_frontmatter(fm, body))


def _load_items(root: Path) -> list[dict]:
    """detail → 条目行形（id/kind 补形，检索宇宙的事实源）。"""
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
    return items


def _replay_text(task: dict) -> str:
    """会话一全量重放（冷臂 token 面）：逐步命令行 + 工具原始输出原文拼接——
    「无记忆就只能重读一切」的朴素续跑策略，语料侧 out 字段即原始输出。"""
    return "\n".join("[%d] $ %s\n%s" % (s["seq"], s["cmd"], s["out"])
                     for s in task["steps"])


def _token_of(text: str) -> int:
    """token 记账 = chars // TOKEN_CHARS（inject.py 同一把尺，不另造第二套）。"""
    return len(text) // inject.TOKEN_CHARS


def _abstract_payload(eid: str, bodies: dict[str, str]) -> str:
    """注入面 = abstract 档载荷（inject.derive_tier 单源——渐进披露的机制层，
    注水会在 ㉔ 注入账翻车的地方如实反映到这里）。"""
    return inject.derive_tier(bodies[eid], "abstract")


def _run_arm(root: Path, tasks: list[dict], base: list[dict], arm: str) -> dict:
    """单臂全量对账：种入 → 逐问检索 → 名次判定 → token 账。

    warm 臂种入会话一记忆（tool-result 条目 + 干扰 + 底档）；cold 臂只种干扰
    与底档（库里有记忆、但从没见过本会话——续跑问按构造不可答）。"""
    rootmod.init_root(root)
    now = time.time()
    for b in base:
        _seed(root, b["id"], b["body"], "semantic", now)
    if arm == "warm":
        for t in tasks:
            for s in t["steps"]:
                _seed(root, "%s-s%d" % (t["id"], s["seq"]), s["mem"],
                      "tool-result", now)
    for t in tasks:
        for dd in t["distractors"]:
            _seed(root, dd["id"], dd["body"], "semantic", now)
    items = _load_items(root)
    bodies = {it["id"]: it["body"] for it in items}
    expect_n = len(base) + (sum(len(t["steps"]) for t in tasks) if arm == "warm"
                            else 0) + sum(len(t["distractors"]) for t in tasks)
    if len(items) != expect_n:
        raise RuntimeError("%s 臂种入失账：detail %d ≠ 语料 %d"
                           % (arm, len(items), expect_n))

    rows: list[dict] = []
    warm_ctx: dict[str, set[str]] = {t["id"]: set() for t in tasks}
    for t in tasks:
        for q in t["questions"]:
            t0 = time.perf_counter()
            meta: dict = {}   # 通道账出口（retrieve.search 契约）：档位逐问自证
            results = retrieve.search(items, q["query"], limit=RETRIEVE_LIMIT,
                                      meta=meta)
            ms = (time.perf_counter() - t0) * 1000.0
            ids = [r["id"] for r in results]
            verdict = judge_hit(q, ids)          # 判定单源（框架面出口）
            if arm == "warm":
                warm_ctx[t["id"]].update(ids[:TOP_M])
            rows.append({
                "task": t["id"], "qid": q["qid"], "kind": q["kind"],
                "expect": q["expect"], "rank": verdict["rank"],
                "correct": verdict["correct"],
                "ms": round(ms, 3), "backend": meta.get("backend"),
            })
    if arm == "warm":
        tok = sum(_token_of(_abstract_payload(eid, bodies))
                  for ids_ in warm_ctx.values() for eid in ids_)
    else:
        tok = sum(_token_of(_replay_text(t)) for t in tasks)
    ok = sum(1 for r in rows if r["correct"])
    return {"arm": arm, "entries": len(items),
            "questions": len(rows), "correct": ok,
            "rate": round(ok / len(rows), 4) if rows else None,
            "tokens": tok, "rows": rows,
            "backends": sorted({r["backend"] for r in rows if r.get("backend")}),
            "ms_median": round(statistics.median(r["ms"] for r in rows), 3)
            if rows else None,
            "sandbox_root": str(root)}


# ── run（分发契约同 evals.contradictions.run / evals.dream_delta.run）──

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑱ 内部任务集 v1 eval 的编程入口（外部套件分发契约）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/种入是就地写，误传
      生产根=写坏生产记忆，同 tools/eval.py 护栏）；冷/带记忆两臂沙盒建在其下。
    - ``out_dir``：receipts 落盘目录（receipts-task-continuation-<stamp>.json）。
    - ``limit``：**任务数切片**（开发自验；None=全量 60 正式口径，limit 随回执
      入账；正式判据恒跑全量）。
    - 返回 receipts record（判据账在 ``criteria``，判定基准账在 ``judge``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/种入"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 2:
        raise ValueError("limit 必须 ≥2 或 None（全量 ≥%d 任务），实得 %r"
                         % (MIN_TASKS, limit))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    corpus = _load_corpus()
    live_sha, recipe_version = corpus_sha256()
    pin = _judge_pin()
    n = len(corpus["tasks"]) if limit is None else min(
        len(corpus["tasks"]), int(limit))
    tasks = corpus["tasks"][:n]

    cold = _run_arm(root / "cold", tasks, corpus["base"], "cold")
    warm = _run_arm(root / "warm", tasks, corpus["base"], "warm")

    gain_pp = round((warm["rate"] - cold["rate"]) * 100, 2) \
        if warm["rate"] is not None and cold["rate"] is not None else None
    cut = round(1 - warm["tokens"] / cold["tokens"], 4) if cold["tokens"] else None
    misses = [{"task": r["task"], "qid": r["qid"], "kind": r["kind"],
               "rank": r["rank"], "expect": r["expect"]}
              for r in warm["rows"] if not r["correct"]]

    # 判据（挂上限表 ⑱ 内部回归层判据；阈值常数见上）。正式口径只认 pinned
    # （四查全绿）；uncommitted/drifted/co-committed 的出数如实带
    # trial_run=true 但判据同样红（fail-closed：只看退出码/stdout 的消费方
    # 读到的就是失败，不与正式达成无异）。
    criteria = {
        "version": CRITERIA_VERSION,
        "corpus_min_pass": len(tasks) >= MIN_TASKS,
        "ab_gain_pp_pass": gain_pp is not None and gain_pp >= PP_GAIN_TH,
        "ab_gain_pp_threshold": PP_GAIN_TH,
        "token_reduction_pass": cut is not None and cut >= TOKEN_CUT_TH,
        "token_reduction_threshold": TOKEN_CUT_TH,
        "judge_pinned_pass": pin["state"] == "pinned",
        "judge_freeze_isolated_pass": bool(
            pin["checks"]["freeze_isolated"]),
        "judge_pin_state": pin["state"],
        "judge_pin_why": pin["why"],
        "judge_pin_first_commit": pin["first_commit"],
        "judge_pin_first_commit_utc": pin["first_commit_utc"],
        "corpus_recipe_version": recipe_version,
        "corpus_vacuity": corpus["vacuity"],
        "adjudicator": {"name": "script-rank-judge（current=rank1 / "
                                "coverage=top%d 归位）" % HIT_K,
                        "llm_wired": False,
                        "note": "零 LLM 脚本替身：答题者=检索（名次判定，不读"
                                "语义）；接真答题模型后换实现重跑，两份数字"
                                "并留（适配条款，同 ⑤⑧⑨）"},
        "ab_caliber": "冷臂=库中零会话一痕迹（底档+干扰在场），续跑问按构造"
                      "不可答；带记忆臂=会话一逐步 tool-result 记忆 + 真实"
                      "检索名次判定。A/B 差即内部回归地板，非超越宣称（公开"
                      "层待 M0 二批审计，超越主张挂起）",
    }
    criteria["passed"] = all(v for k, v in criteria.items()
                             if k.endswith("_pass"))

    notes = (
        "⑱ agent 任务记忆专用能力 · 内部任务集 v1（M4-G3-1 重做版，%s）：N=%d "
        "确定性多步工具任务（5 域 × 12 实例，每任务 5 工具步 + 3 续跑问 + 2 "
        "干扰），冻结于 evals/corpora/tasks_v1/（build_tasks.py 字面量直书零"
        "随机，recipe_version=%s，corpus sha=%s…，judge sha256=%s…）。冷/带"
        "记忆 A/B（零 LLM 脚本替身）：冷臂库中只有底档+干扰（续跑问按构造不"
        "可答），token 面=会话一全量重放（逐步 cmd+out 原文）；带记忆臂逐步 "
        "tool-result 记忆 + 真实检索（current=rank1 / coverage=前 %d 全归位），"
        "token 面=逐问检索前 %d 条的 abstract 档载荷并集（inject.derive_tier "
        "单源）。判据（挂上限表 ⑱ 内部回归层）：A/B ≥+%.0fpp ∧ 注入 token "
        "−%.0f%% ∧ N≥%d ∧ git 历史断言「判定先于实现提交」（pin 四查=%s——"
        "内容级冻结 commit 入史 ∧ HEAD 祖先 ∧ 磁盘字节==HEAD ∧ 冻结 commit "
        "不携带 ⑱ 实现面；uncommitted/drifted/co-committed=试跑口径，达成"
        "宣称只认 pinned 态 receipts）。检索 backend=%s（实跑自证）；token "
        "记账=chars//%d（inject 同一把尺）。limit=%s（任务数切片；None=全量 "
        "%d）。"
        % (CRITERIA_VERSION, len(tasks), recipe_version, live_sha[:12],
           pin["judge_sha256"][:12], HIT_K, TOP_M, PP_GAIN_TH,
           TOKEN_CUT_TH * 100, MIN_TASKS,
           pin["state"],
           "+".join(warm["backends"]) or "（账失守）", inject.TOKEN_CHARS,
           limit, len(corpus["tasks"])))

    # 回执 mode 实跑自证：逐问通道账推导（harness_judge.mode_from_rows 单源，
    # 两臂同账）；全空 → 空串，由契约校验拦下（mode 必填非空）——不设具名
    # 回退：合成非空 mode 会把检索通道失守的运行放行成「回执照常发布」，
    # fail-closed 出口失守（评审必改，ab_agent 同款收口）。
    mode = harness_judge.mode_from_rows(warm["rows"], cold["rows"])
    record = harness_judge.base_record(
        suite="task-continuation", dataset=DATASET,
        dataset_version="tasks-v1/%s" % recipe_version,
        dataset_sha=live_sha, mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 自建合成语料（如实区分）
    record["metrics"] = {
        "questions": warm["questions"],
        "warm_success_rate": warm["rate"],
        "cold_success_rate": cold["rate"],
        "ab_gain_pp": gain_pp,
        "warm_tokens": warm["tokens"],
        "cold_tokens": cold["tokens"],
        "token_reduction": cut,
        "warm_ms_median": warm["ms_median"],
        "cold_ms_median": cold["ms_median"],
    }
    record["criteria"] = criteria
    record["judge"] = pin            # 判定脚本 sha256 + git 历史断言四查账
    record["trial_run"] = pin["state"] != "pinned"  # 试跑口径标注（达成宣称只认 pinned）
    record["caliber"] = "internal-regression"       # 内部口径标注（超越主张挂起条款）
    record["corpus_sha256"] = live_sha
    record["arm_table"] = [
        {k: v for k, v in arm.items() if k != "rows"} for arm in (cold, warm)]
    record["misses"] = misses
    record["limit"] = limit
    record["corpus_vacuity"] = corpus["vacuity"]
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "task-continuation")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """双臂账 → markdown（人工可读档；None 记 '-'，不编 0）。"""
    lines = ["| arm | 条目 | 问 | 答对 | 成功率 | token | backend |",
             "|---|---|---|---|---|---|---|"]
    for r in record["arm_table"]:
        fmt = lambda v: "-" if v is None else str(v)
        lines.append("| %s | %d | %d | %d | %s | %d | %s |" % (
            r["arm"], r["entries"], r["questions"], r["correct"],
            fmt(r["rate"]), r["tokens"], ",".join(r["backends"]) or "-"))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-<本套件前缀>-*.json 按 mtime 只留最近 keep 份，
    返回删除数（tools/eval.py 同款口径——tools 非 package、跨目录单源 import
    不成立，执行体以口径注释对账，改动必须同步；排序按 mtime 不按文件名）。
    glob 收窄到本套件前缀：宽配 receipts-*.json 时共享的 receipts/ 目录是
    同一个 50 窗，别套件跑满会把本族 pinned 回执一起删（gitignored 审计物，
    删了即无对账凭据）；收窄后互不相犯。其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-task-continuation-*.json"),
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
        description="记忆生态 · ⑱ 任务记忆内部任务集 v1 eval（M4-G3-1）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**任务数**切片（缺省=None=全量正式口径）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-task-continuation-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 语料失账/账不平/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支同样尊重 --keep（evals/contradictions main 同款）
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("⑱ 任务记忆内部任务集 v1（recipe %s）· 语料 sha %s… ｜ judge sha %s…"
          % (record["dataset_version"], record["corpus_sha256"][:12],
             record["judge"]["judge_sha256"][:12]))
    print(render_markdown(record))
    print("  判据（%s）：A/B 增益 %s pp（阈 ≥%.0f）%s ｜ token 压缩 %s（阈 ≥%.0f%%）"
          "%s ｜ N≥%d %s ｜ 判定先于实现（git 历史四查）%s（%s）"
          % (c["version"],
             "-" if record["metrics"]["ab_gain_pp"] is None
             else "%.2f" % record["metrics"]["ab_gain_pp"],
             c["ab_gain_pp_threshold"],
             "✓" if c["ab_gain_pp_pass"] else "✗",
             "-" if record["metrics"]["token_reduction"] is None
             else "%.1f%%" % (record["metrics"]["token_reduction"] * 100),
             c["token_reduction_threshold"] * 100,
             "✓" if c["token_reduction_pass"] else "✗",
             MIN_TASKS, "✓" if c["corpus_min_pass"] else "✗",
             "✓" if c["judge_pinned_pass"] else "✗（%s）" % c["judge_pin_state"],
             c["judge_pin_why"] or "判定基准已入史且未漂移（冻结 commit 不携带实现面）"))
    print("  判定 %s（llm_wired=%s） ｜ 判据 %s"
          % (c["adjudicator"]["name"], c["adjudicator"]["llm_wired"],
             "PASS" if c["passed"] else "FAIL"))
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
