#!/usr/bin/env python3
"""evals.bootstrap —— ㊵ 团队冷启动（save-file）eval（M6-G2-4 第 3 轮重做版）。

验收口径（上一轮反馈钉定）：**本仓自举 bench（docs+git log→检索 sanity）+
pack roundtrip——挂上限表 ㊵ 判据**（registry ㊵ 原文：「自举 bench+pack
roundtrip / sanity 断言」，等级 B；蓝图 §4㊵ 行 852-858 证明口径同源）。

三档（每档独立沙盒，互不串台；R/F 档先 ingest→门① integrate 再检索）：

  · **R 档（本仓自举 bench，真实语料）**：bootstrap.collect(本仓) → 摄取面
    如实账（doc 表面缺席如实 skip——本仓的 agent 指南在用户级，仓库根没有
    这三份，2026-11-22 实测；git log 是摄取主力：68 commit→99 chunk 种子，
    COMMIT_WINDOW=100 全覆盖）→ 门① → 冻结任务表 5 题（锚=真实 commit 的
    sha12 chunk，查询短语经全仓 commit 文本唯一性核对，2026-11-22；锚窗口
    余量登记见 REPO_TASKS 注）→ 检索 sanity（expect 进前 5 名）。
  · **F 档（docs+git 全路径，冻结语料）**：doc 摄取路径本仓无从承证（三份
    doc 缺席，R 档账已照录），由冻结字面量 fixture 仓承证：三份 doc + git
    init+3 commit（subprocess 真历史，sha 随运行时点漂——故 git 侧不入冻结
    任务表，判据落 R 档真 commit 锚）→ ingest → 门① → 逐条账（6 候选 6 new
    零 dup 零 merged 零跳过）→ 冻结任务表 4 题 → sanity。
  · **P 档（pack roundtrip，pack 通道零改动的全循环）**：F 档根 charter_
    preset + export_team_pack（charter 预设随包）→ packs.validate_pack →
    既有 packs.install(mode=both) 装进第二个空根 → mount 可见 6 条 ∧ 门①
    6 new → 安装根检索 sanity（期望条目按冻结正文 needle 定位——pack entry
    文件名是产物序号，冻结正文才是稳定锚）。

判据（改判据 = bump CRITERIA_VERSION；sanity 级——hit@5 窗口单源
harness_judge.HIT_K，不是精度主张）：逐档 ingest 账平（候选数=new 数，静默
丢失当场翻红）+ 冻结任务表全题 hit@5 + pack 全循环三段账平。判据不成立
**不是异常**：回执如实带 criteria.passed=false 落地（挂账不虚报，直跑 CLI
据此 exit 1）。

语料口径：R 档是**真实活语料**（本仓 docs+git log——活面随 commit 演进，
corpus sha 与 commit/dirty 双锚入回执，不做跨时点恒等主张）；F/P 档语料是
**冻结合成替身**（dataset_sha256 只覆盖冻结面：F 档字面量+三张任务表），
dataset_placeholder=true 指冻结面，caliber_notes 分账两档口径。

红线（同 tools/eval.py / evals.dream_delta）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理（成功路径与失败早退
都走到，--keep 反向摘除保留）；既有 .eco 根拒绝（本套件 init/ingest/integrate
是就地写）；receipts 字段契约单源 evals/schema.json，不过契约的回执不落地；
commit 必填，git 不可得在跑题之前 fail-fast。

分发注册状态：``--suite bootstrap`` 在 tools/eval.py._EXTERNAL_SUITE_MODULES
（registry ㊵ 行命令同串；「谁家的套件谁注册」先例，模块同名，无别名回退），
run_tests.py eval-bootstrap 组跑同串真判据。本套件无冻结语料目录（语料=本仓
活面+本文件字面量），不走 evals.freeze 族对账。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import platform
import re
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

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    bootstrap, fts_index, gates, gitops, ledger, packs, paths, recipe, store)
from memory_ecology import root as rootmod  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/dream-delta：
                                                     # 宿主旗标会把三档拖进同
                                                     # 一档位外的未知面——启动即摘
                                                     # （2026-12-07 评审必改：
                                                     # ECO_HOME 与 bench/eval 7 键
                                                     # 同名单）
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（registry ㊵ / 蓝图 §4㊵；改判据 = bump CRITERIA_VERSION）──
# /2 = 第 3 轮重做版判据账与任务表（/1 是上一轮版 receipts，不与本版混读）。

CRITERIA_VERSION = "bootstrap-self/2"
DATASET = "bootstrap-self"
DATASET_VERSION = "bootstrap-self/2"
SANITY_K = harness_judge.HIT_K            # =5：sanity 判定窗口（单源，不另造口径）
PACK_ID = "team-bootstrap"                # roundtrip 包 id（packs.id 契约字符集内）

# ── F 档冻结语料（字面量；不随机生成——三份 doc 恰 ≤CHUNK_MAX 单 chunk，
#    三个 commit 恰各 1 chunk → 6 候选 6 new 的逐条账是常数）。文案避开
#    packs.SUSPICIOUS 全部模式（fixture 要走 ingest 的零容忍闸，不测它跳过），
#    也不与 R 档语料同域（fixture 主题独立，两档检索互不借词）。──

FIXTURE_DOCS = {
    "CLAUDE.md": (
        "# 团队宪法（bootstrap fixture）\n\n"
        "## 发布纪律\n"
        "- 发布前必须跑冒烟清单，九形态全绿才允许打包。\n"
        "- 生产发布窗口只在周二与周四，其余日期一律只进预发。\n"
        "- 变更必须先审后动，未带单号的操作一律回滚。\n\n"
        "## 记忆纪律\n"
        "- 长期记忆永不物理删除，任何变更可回滚。\n"
        "- pin 条目为人工保留区，不被淘汰。\n"
    ),
    "AGENTS.md": (
        "# Agent 守则（bootstrap fixture）\n\n"
        "- 会话开工先读 detail 目录索引，长文按 memory_load(id) 取。\n"
        "- 跨圈投递前先查路由表，路由规则登记在 circles.json。\n"
        "- 评测出数一律走 tools/eval.py，回执先过契约校验再落盘。\n"
    ),
    "MEMORY.md": (
        "# 项目记忆（bootstrap fixture）\n\n"
        "- edge-gateway 端口决议：生产 9443，预发 9444；改端口先改决议再动配置。\n"
        "- 发布产物 zipapp 打包后哈希登记进回执，哈希不符一律拒发。\n"
        "- 账本保留 180 天，到期由清理任务归档。\n"
    ),
}
# F 档 git fixture：3 条 commit（subject, body）。sha 随运行时点漂（git commit
# 时间戳进对象 id），故 F 档 git 侧不入冻结任务表——git 侧判据在 R 档（真实
# commit 的 sha12 冻结锚）。
FIXTURE_COMMITS = (
    ("feat: edge-gateway 端口决议落定 prod 9443 预发 9444",
     "变更单 GS-1。改端口必须先改决议再动配置。"),
    ("fix: 发布流水线冒烟九形态全绿后才打 zipapp 包",
     "产物哈希登记进回执，哈希不符拒发。"),
    ("docs: 记忆纪律上墙",
     "长期记忆永不物理删除；写入只经候选区与四道门。"),
)
# charter 预设派生的对账锚（fixture CLAUDE.md 首条法则；charter_preset 按
# DOC_SOURCES 序取条目行，第一条必是它——纯派生，常数可冻结）。
FIXTURE_CHARTER_FIRST_RULE = "发布前必须跑冒烟清单，九形态全绿才允许打包。"

# ── 冻结任务表（sanity：expect 进前 SANITY_K 名；R 档锚=sha12 chunk，查询
#    短语的全仓 commit 文本唯一性 2026-11-22 已证（68 commit 逐一比对）；
#    F 档锚=doc chunk；P 档 expect 由 needle 在安装根现解析——pack entry 文
#    件名是产物序号，冻结正文才是稳定锚）────────────────────────────────

# R 档锚窗口余量（M6-G2 必改批 2026-11-22 登记）：5 题冻结锚现 rev-list 第
# 2/3/10/18/20 位（new→old，全仓 68 commit 实测）、COMMIT_WINDOW=100 → 余
# 量约 80 commit。锚出窗 = collect 的 git log 不再读到该 chunk → expect 解
# 析不到（_anchor_map 缺席）→ hit=False 判据红——fail-visible 设计，无静默
# 翻绿面；余量在此与 CHANGELOG M6-G2-4 条目留账，届时改锚策略（如按窗口相
# 对锚）或扩 COMMIT_WINDOW 须随批显式登记，不许已进全量门的判据无预警翻红。
REPO_TASKS = [
    {"id": "br-001", "query": "M5-G3 账本硬化与防写坏交付了什么？",
     "expect": "git/6d1eda5b6855#1"},
    {"id": "br-002", "query": "PII 双面与合规自证是哪个批次交付的？",
     "expect": "git/e799b2265a9c#1"},
    {"id": "br-003", "query": "Handoff 协议一等公民化与 claim-once 在哪个工作项？",
     "expect": "git/665916cdb121#1"},
    {"id": "br-004", "query": "图检索配方与 trace 可解释面在哪批落地？",
     "expect": "git/34f1a22ae974#1"},
    {"id": "br-005", "query": "消融阶梯与三套件跑分是哪个工作项出数的？",
     "expect": "git/d5bbad535a6e#1"},
]
FIXTURE_TASKS = [
    {"id": "bf-001", "query": "发布前必须跑什么冒烟才能打包？",
     "expect": "doc/CLAUDE.md#1"},
    {"id": "bf-002", "query": "跨圈投递前先查什么？路由规则登记在哪？",
     "expect": "doc/AGENTS.md#1"},
    {"id": "bf-003", "query": "edge-gateway 的生产端口和预发端口是多少？",
     "expect": "doc/MEMORY.md#1"},
    {"id": "bf-004", "query": "发布窗口只允许哪几天？",
     "expect": "doc/CLAUDE.md#1"},
]
PACK_TASKS = [
    {"id": "bp-001", "query": "发布前必须跑什么冒烟才能通过门禁？",
     "needle": "九形态全绿才允许打包"},
    {"id": "bp-002", "query": "edge-gateway 的预发端口是多少？改端口按什么顺序？",
     "needle": "改端口先改决议再动配置"},
]

# 冻结面 sha（dataset_sha256）：F 档字面量 + 三张任务表。R 档活面（本仓
# docs+git log）不进 sha——corpus sha 随 commit 演进，由回执 commit/dirty
# 双锚定可复跑时点，caliber_notes 分账。


def frozen_sha256() -> str:
    payload = {"version": DATASET_VERSION, "fixture_docs": FIXTURE_DOCS,
               "fixture_commits": [list(c) for c in FIXTURE_COMMITS],
               "tasks": {"repo": REPO_TASKS, "fixture": FIXTURE_TASKS,
                         "pack": PACK_TASKS}}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── 沙盒与跑法 ───────────────────────────────────────────────────────

def _build_fixture_repo(base: Path) -> Path:
    """F 档真仓：三份 doc 冻结字面量 + git init + 3 commit（subprocess 真历史，
    bootstrap._git_log 读的就是它）。git 不可得 → RuntimeError（F 档判据没
    法跑，如实炸响不静默空跑）。env 走 gitops._git_env()——定位族/GIT_CONFIG_*
    注入族剥离同口径（宿主残留指针会劫持 fixture 仓位置/喂假身份）。"""
    rp = base / "fixture-repo"
    rp.mkdir(parents=True, exist_ok=True)
    for rel, text in FIXTURE_DOCS.items():
        paths.write_atomic(rp / rel, text)
    ident = ["-c", "user.name=bootstrap-eval", "-c",
             "user.email=bootstrap-eval@example.invalid"]
    git = ["git", "-C", str(rp)] + ident
    env = gitops._git_env()
    for args in (["init", "-q", "-b", "main"], ["add", "--all"]):
        subprocess.run(git + args, check=True, capture_output=True,
                       timeout=60, env=env)
    for subj, body in FIXTURE_COMMITS:
        subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", subj,
                              "-m", body],
                       check=True, capture_output=True, timeout=60, env=env)
    return rp


def _load_universe(root: Path) -> list[dict]:
    """detail → 检索宇宙行形（evals.dream_delta 同款：FTS rebuild/_row 吃
    顶层 id/kind；检索宇宙过滤在 retrieve 核内）。"""
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
    return items


_MARK_RE = re.compile(r"^\[bootstrap:([^\]]+)\]")


def _anchor_map(items: list[dict]) -> dict:
    """检索宇宙 → {provenance 标: 条目 id}。bootstrap 种子的 body 以
    [bootstrap:<anchor>] 打头（门① 保留候选行 mark）；任务表 expect 是
    anchor（跨日稳定的源标识），经本表映射到当日 detail 的 mem-* id。映射
    不到 → expect=None → 该题 hit=False 翻红（fail-visible，不静默放过）。"""
    out = {}
    for it in items:
        m = _MARK_RE.match(str(it.get("body") or ""))
        if m:
            out[m.group(1)] = it["id"]
    return out


def _run_pass(rc: recipe.Recipe, items: list[dict], tasks: list[dict],
              expect_of, conn) -> list[dict]:
    """一遍任务：默认配方检索 → 逐题名次/hit@5（hit_stats 恒 {}——记账纪律
    同 evals.sea_ablation：显著性因子不进归因）。expect_of(query_row) →
    期望条目 id（anchor 经 _anchor_map 解析 / pack needle 现解析）。"""
    rows = []
    for t in tasks:
        t0 = time.perf_counter()
        hits, explain = rc.run(items, t["query"], hit_stats={}, conn=conn)
        ms = (time.perf_counter() - t0) * 1000.0
        expect = expect_of(t)
        ids = [h["id"] for h in hits]
        rank = ids.index(expect) + 1 if expect and expect in ids else None
        rows.append({"task": t["id"], "query": t["query"], "expect": expect,
                     "rank": rank,
                     "hit%d" % SANITY_K: rank is not None and rank <= SANITY_K,
                     "backend": explain.get("backend", ""), "ms": round(ms, 3)})
    return rows


def _metric(rows: list[dict]) -> dict:
    n = len(rows)
    return {"queries": n,
            "hit@%d" % SANITY_K:
                round(sum(1 for r in rows if r["hit%d" % SANITY_K]) / n, 4)
                if n else None,
            "ms_median": round(statistics.median(r["ms"] for r in rows), 3)
            if n else None}


def _ingest_tier(root: Path, collected: dict, tasks: list[dict],
                 recipe_name: str) -> dict:
    """R/F 档公共跑法：init 根 → ingest → 门① → FTS rebuild → 检索 sanity。
    返回 {ingest, gate1, items, rows, metric}。ingest 账与门① 账都不在此
    断言——判据账统一在 run() 装配（账先落地，判据后翻牌，失败明细可查）。"""
    rr = rootmod.init_root(root)
    ing = bootstrap.ingest(rr, collected=collected)
    rep = gates.integrate(rr)
    items = _load_universe(root)
    conn = ledger.open_rw(root / "eco.db")
    try:
        fts_index.rebuild(conn, items)
        anchors = _anchor_map(items)
        amap = lambda t: anchors.get(t["expect"])
        rc = recipe.Recipe.default(recipe_name)
        rows = _run_pass(rc, items, tasks, amap, conn)
    finally:
        conn.close()
    return {"ingest": ing, "gate1": rep, "items": len(items), "rows": rows,
            "metric": _metric(rows)}


# ── 入口（tools/eval.py 外部套件分发的编程面 + 直跑 CLI）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊵ 团队冷启动 eval 的编程入口（分发契约同 evals.dream_delta.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/ingest/integrate/git
      init 是就地写，误传生产根=写坏面，同 tools/eval.py 护栏）；R 档/F 档/
      安装根/fixture 仓/包目录都建在其下。
    - ``out_dir``：receipts 落盘目录（receipts-bootstrap-<stamp>.json）。
    - ``limit``：**各档任务表**切片（开发自验；None=全表——正式口径）。
    - 返回 receipts record（判据账在 ``criteria``，逐档账在 ``tiers``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/ingest/"
                           "integrate（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    limit = None if limit is None else int(limit)

    # ── R 档：本仓自举（真实语料；doc 表面缺席=如实账，git log 是摄取主力）──
    collected_r = bootstrap.collect(REPO)
    doc_skips = [s for s in collected_r["skipped"]
                 if s["surface"] in bootstrap.DOC_SOURCES]
    tier_r = _ingest_tier(root / "repo", collected_r,
                          REPO_TASKS if limit is None else REPO_TASKS[:limit],
                          "bootstrap-repo")

    # ── F 档：docs+git 全路径（冻结字面量 + 沙盒真仓）──────────────────
    fixture_repo = _build_fixture_repo(root / "fixture-src")
    collected_f = bootstrap.collect(fixture_repo)
    tier_f = _ingest_tier(root / "fixture", collected_f,
                          FIXTURE_TASKS if limit is None else FIXTURE_TASKS[:limit],
                          "bootstrap-fixture")

    # ── P 档：pack roundtrip（pack 通道零改动的全循环）─────────────────
    preset = bootstrap.charter_preset(collected_f)
    pack = bootstrap.export_team_pack(root / "fixture", root / "pack",
                                      pack_id=PACK_ID, charter=preset)
    pack_dir = Path(pack["out"]) if pack.get("ok") else None
    validated = packs.validate_pack(pack_dir) if pack_dir else {"ok": False,
                                                                "errors": ["export 失败"]}
    rr2 = rootmod.init_root(root / "install")
    installed = packs.install(rr2, pack_dir, mode="both",
                              enable=True) if pack_dir else {"ok": False}
    mounted = packs.mounted_entries(rr2) if installed.get("ok") else []
    rep2 = gates.integrate(rr2) if installed.get("ok") else {}
    items2 = _load_universe(root / "install")
    pack_rows: list[dict] = []
    if installed.get("ok"):
        def pack_expect(t: dict) -> str | None:
            for it in items2:
                if t["needle"] in str(it.get("body") or ""):
                    return it["id"]
            return None
        rc2 = recipe.Recipe.default("bootstrap-pack")
        conn2 = ledger.open_rw(root / "install" / "eco.db")
        try:
            fts_index.rebuild(conn2, items2)
            pack_rows = _run_pass(rc2, items2,
                                  PACK_TASKS if limit is None else PACK_TASKS[:limit],
                                  pack_expect, conn2)
        finally:
            conn2.close()

    # ── 判据账（registry ㊵「自举 bench+pack roundtrip sanity 断言」）────
    ing_r, rep_r = tier_r["ingest"], tier_r["gate1"]
    ing_f, rep_f = tier_f["ingest"], tier_f["gate1"]
    preset_rule_ok = (preset["source"].startswith("derived:")
                      and FIXTURE_CHARTER_FIRST_RULE in preset["rules"])
    cp_meta = (pack.get("manifest") or {}).get("charter_preset") or {}
    cp_file = (pack_dir / cp_meta.get("path", "")) if pack_dir else None
    criteria = {
        "version": CRITERIA_VERSION,
        "metric": "hit@%d sanity" % SANITY_K,
        # R 档①：本仓摄取账平——git 是摄取主力（commits_read>0）∧ 每份 doc
        #         表面要么摄取要么如实 skip（摄取面对账，doc 日后入库判据不翻），
        #         ∧ 门① 账平（候选数=new 数零 dup 零 merged 零跳过：种子无静默丢失）
        "repo_ingest_pass": bool(
            collected_r["ok"] and collected_r["commits_read"] > 0
            and collected_r["docs_found"] + len(doc_skips)
            == len(bootstrap.DOC_SOURCES)
            and ing_r["ok"]
            and ing_r["candidates"] == ing_r["doc_chunks"] + ing_r["commit_chunks"]
            and ing_r["skipped_suspicious"] == 0
            and rep_r.get("new") == ing_r["candidates"]
            and rep_r.get("dups") == 0 and rep_r.get("merged") == 0),
        # R 档②：冻结任务表全题 hit@5（锚=真实 commit sha12 chunk）
        "repo_sanity_pass": bool(tier_r["rows"])
                            and all(r["hit%d" % SANITY_K] for r in tier_r["rows"]),
        # F 档①：docs+git 全路径账平（3 doc+3 commit → 6 候选 6 new 零合并零跳过）
        "fixture_ingest_pass": bool(
            collected_f["ok"] and collected_f["docs_found"] == len(FIXTURE_DOCS)
            and collected_f["commits_read"] == len(FIXTURE_COMMITS)
            and ing_f["ok"] and ing_f["doc_chunks"] == len(FIXTURE_DOCS)
            and ing_f["commit_chunks"] == len(FIXTURE_COMMITS)
            and ing_f["candidates"] == len(FIXTURE_DOCS) + len(FIXTURE_COMMITS)
            and ing_f["skipped_suspicious"] == 0
            and rep_f.get("new") == ing_f["candidates"]
            and rep_f.get("dups") == 0 and rep_f.get("merged") == 0),
        # F 档②：冻结任务表全题 hit@5（锚=doc chunk）
        "fixture_sanity_pass": bool(tier_f["rows"])
                               and all(r["hit%d" % SANITY_K] for r in tier_f["rows"]),
        # P 档①：产包自证（validate_pack 三边界绿）∧ charter 预设派生正确
        #         ∧ charter-preset.toml 随包且 sha 对账
        "pack_export_pass": bool(
            pack.get("ok") and pack["entries"] == len(FIXTURE_DOCS)
            + len(FIXTURE_COMMITS) and validated.get("ok")
            and preset_rule_ok and cp_file and cp_file.is_file()
            and cp_meta.get("sha256") == packs.sha256_file(cp_file)),
        # P 档②：既有 packs.install 装载账平 ∧ mount 可见 ∧ 门① 账平
        "pack_install_pass": bool(
            installed.get("ok") and installed.get("integrated") == pack["entries"]
            and installed.get("integrate_skipped_suspicious") == 0
            and len(mounted) == pack["entries"]
            and rep2.get("new") == pack["entries"]),
        # P 档③：安装根检索 sanity（expect 按 needle 定位，不按文件名猜）
        "pack_retrieval_pass": bool(pack_rows) and all(
            r["hit%d" % SANITY_K] for r in pack_rows),
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    all_rows = tier_r["rows"] + tier_f["rows"] + pack_rows
    mode = harness_judge.mode_from_rows(all_rows)
    notes = (
        "㊵ 团队冷启动口径（M6-G2-4 第 3 轮重做版，%s）：验收=本仓自举 bench（docs+"
        "git log→检索 sanity）+pack roundtrip，sanity 断言（hit@%d 窗口单源 "
        "harness_judge.HIT_K，非精度主张）。三档：R 档=本仓自举（真实活语料：doc "
        "表面缺席 %d 份按 skip 照录、git log %d commit→%d chunk 种子过门①，冻结任务"
        "表 %d 题锚=真实 commit sha12 chunk，查询短语经全仓 commit 文本唯一性核对 "
        "2026-11-22）；F 档=docs+git 全路径（本仓 doc 表面缺席由冻结字面量 fixture "
        "仓承证：3 doc+3 commit→6 候选 6 new 零合并零跳过的逐条账）；P 档=pack "
        "roundtrip（export_team_pack→packs.validate_pack 三边界→既有 packs.install"
        "(mode=both)→mount 可见→门①→安装根检索 sanity；pack 通道零改动——安装侧"
        "就是生产 packs.install，charter 预设随包 charter-preset.toml 不进 entries）"
        "。检索默认配方（backend 实跑自证），hit_stats 恒 {}（显著性因子不进归因）"
        "。语料分账：R 档活语料（corpus sha %s…，随 commit 演进——可复跑时点由回执 "
        "commit/dirty 双锚定），F/P 档冻结合成替身（dataset_sha256 只覆盖冻结面："
        "F 档字面量+三张任务表，dataset_placeholder=true 指冻结面）；sha 随运行时点"
        "漂的面（F 档 fixture commit）不入冻结任务表，git 侧判据全部落在 R 档真 "
        "commit 冻结锚上。bootstrap 机制边界：⑳ 导入器特例（只走门①不直写 detail/"
        "L1，provenance=import 随行标记）；limit=%s。"
        % (CRITERIA_VERSION, SANITY_K, len(doc_skips),
           collected_r["commits_read"], ing_r["candidates"], len(tier_r["rows"]),
           collected_r["corpus_sha256"][:12], limit))

    record = harness_judge.base_record(
        suite="bootstrap", dataset=DATASET, dataset_version=DATASET_VERSION,
        dataset_sha=frozen_sha256(), mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 冻结面合成替身（R 档活面分账见 notes）
    record["answering_model_placeholder"] = True  # 零 LLM：脚本判定替身
    record["hit_k"] = SANITY_K
    record["metrics"] = {
        "repo_hit@%d" % SANITY_K: tier_r["metric"]["hit@%d" % SANITY_K],
        "fixture_hit@%d" % SANITY_K: tier_f["metric"]["hit@%d" % SANITY_K],
        "pack_hit@%d" % SANITY_K: _metric(pack_rows)["hit@%d" % SANITY_K]
        if pack_rows else None,
        "repo_seed_chunks": ing_r["candidates"],
        "fixture_seed_chunks": ing_f["candidates"],
        "pack_entries": pack.get("entries") if pack.get("ok") else None,
    }
    record["criteria"] = criteria
    record["tiers"] = {
        "repo": {"collected": {k: collected_r[k] for k in
                               ("docs_found", "commits_read", "git_available",
                                "corpus_sha256")},
                 "skipped": collected_r["skipped"],
                 "ingest": {k: ing_r[k] for k in
                            ("candidates", "doc_chunks", "commit_chunks",
                             "skipped_suspicious", "scope")},
                 "gate1": {k: rep_r.get(k) for k in ("scanned", "new", "dups",
                                                     "merged")},
                 "universe": tier_r["items"], "metric": tier_r["metric"],
                 "rows": tier_r["rows"]},
        "fixture": {"ingest": {k: ing_f[k] for k in
                               ("candidates", "doc_chunks", "commit_chunks",
                                "skipped_suspicious", "scope")},
                    "gate1": {k: rep_f.get(k) for k in ("scanned", "new", "dups",
                                                        "merged")},
                    "universe": tier_f["items"], "metric": tier_f["metric"],
                    "rows": tier_f["rows"]},
        "pack": {"export": {k: pack.get(k) for k in ("ok", "error", "entries",
                                                     "chars", "marked")},
                 "validate": bool(validated.get("ok")),
                 "install": {"ok": bool(installed.get("ok")),
                             "integrated": installed.get("integrated"),
                             "mounted": len(mounted)},
                 "gate1": {k: rep2.get(k) for k in ("new", "dups", "merged")},
                 "charter": {"source": preset["source"],
                             "rules": len(preset["rules"])},
                 "metric": _metric(pack_rows), "rows": pack_rows},
    }
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "bootstrap")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """三档对账表 → markdown（人工可读档；hit@5 值 null 记 '-'，不编 0）。"""
    lines = ["| 档 | 语料 | 种子 | 门① new | hit@%d | 题数 |" % SANITY_K,
             "|---|---|---|---|---|---|"]
    tiers = record["tiers"]
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    r, f, p = tiers["repo"], tiers["fixture"], tiers["pack"]
    lines.append("| R 本仓自举 | 真实（docs 缺席账+git log %d commit） | %d | %s | %s | %d |"
                 % (r["collected"]["commits_read"], r["ingest"]["candidates"],
                    r["gate1"]["new"], fmt(r["metric"]["hit@%d" % SANITY_K]),
                    r["metric"]["queries"]))
    lines.append("| F docs+git | 冻结字面量+沙盒真仓 | %d | %s | %s | %d |"
                 % (f["ingest"]["candidates"], f["gate1"]["new"],
                    fmt(f["metric"]["hit@%d" % SANITY_K]),
                    f["metric"]["queries"]))
    lines.append("| P pack roundtrip | F 档种子→包→安装根 | %s | %s | %s | %d |"
                 % (p["export"]["entries"], p["gate1"]["new"],
                    fmt(p["metric"]["hit@%d" % SANITY_K]),
                    p["metric"]["queries"]))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-bootstrap-*.json 按 mtime 只留最近 keep 份，返回
    删除数（tools/eval.py:208-225 / evals/dream_delta.py 同款口径——tools 非
    package、跨目录单源 import 不成立，执行体以口径注释对账；glob 收窄到本套件
    前缀，排序按 mtime 不按文件名）。只碰回执，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-bootstrap-*.json"), key=lambda p: p.stat().st_mtime)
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
        description="记忆生态 · ㊵ 团队冷启动 eval（本仓自举 bench + pack "
                    "roundtrip；M6-G2-4）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**各档任务表**切片（缺省=None=全任务表："
                         "repo %d + fixture %d + pack %d 题——正式口径）"
                         % (len(REPO_TASKS), len(FIXTURE_TASKS), len(PACK_TASKS)))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-bootstrap-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as exc:
        # 语料/契约/git 失账 + fixture 仓 git 子进程失败账（评审必改：
        # _build_fixture_repo 的 check=True git 调用裸抛
        # CalledProcessError/TimeoutExpired 曾直出 traceback 而非 ❌ 转译）
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支先于 --keep 处理 return——失败沙盒同样尊重 --keep
            #（evals/dream_delta main 同款：atexit unregister 幂等）。
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("㊵ 团队冷启动（本仓自举 bench + pack roundtrip）· 语料 %s（冻结面 sha %s…）"
          % (record["dataset_version"], record["dataset_sha256"][:12]))
    print(render_markdown(record))
    print("  判据（%s，sanity 窗口 hit@%d）" % (c["version"], SANITY_K))
    for key in ("repo_ingest_pass", "repo_sanity_pass", "fixture_ingest_pass",
                "fixture_sanity_pass", "pack_export_pass", "pack_install_pass",
                "pack_retrieval_pass"):
        print("    %-22s %s" % (key, "✓" if c[key] else "✗"))
    print("  判据 %s ｜ receipts → %s"
          % ("PASS" if c["passed"] else "FAIL", record["receipts_path"]))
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
