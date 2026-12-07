#!/usr/bin/env python3
"""evals.evolve —— ㊲ 检索配置自进化·五步闭环 eval（M8-G1-1）
（蓝图 §4㊲ 行 820-831 / 上限表·㊲；registry ㊲ 命令 =
``python tools/eval.py --suite evolve``）。

验收口径（挂上限表 ㊲ 判据，上一轮反馈钉定；重做代 =
``evolve-five-step/2``，held-out 分割按「非天花板 + 泛化兑现」重造）：

    recall@5 ≥+10% ∧ held-out 零回归；坏提案必回滚；propose-only 默认断言；
    全过程账本行；外部效度残差声明。

**机制 = src/memory_ecology/evolve.py（五步闭环：propose → guard → apply →
measure → rollback）**，本套件是它的判据面。断言的对账方式：

  1) **recall@5 ≥+10% ∧ held-out 零回归**：冻结语料（下方字面量表）+ 冻结
     命中账（净账 fixture）上跑默认候选网格。train 侧：基线把前 3 题目标
     压出前 5（长正文目标 vs 短密干扰项，RRF 排名压缩下 access 加权救不
     回来），train 选出的提案把 train recall@5 从 0.500 提到 1.000
     （+50pp，≥+10%）。held-out 侧（**v2 重造**）：6 题 = 2 难（train 难题
     同构克隆：锚+尾词条面与 train 全不相交，密集干扰把目标压出前 5）+
     4 易（目标第 1）——基线 held-out = 0.667 **非天花板**（v1 的 1.0 让
     「零回归」结构性恒真，守卫在主线上无区分力）；两 split 的目标 access
     条件对齐（各带同量 seed 命中——分割在选择面不在账面），train 选出的
     同一提案在 held-out 上 +33.3pp（**泛化兑现，≥+10%**——判据不再只在
     in-sample 成立）∧ 零回归以真实分差成立。held-out 分割强制：propose
     选择只读 train 分（候选账无 holdout 字段——结构性证据），held-out 只
     在 guard 当守卫。
  2) **坏提案必回滚**：两幕。幕 A（守卫拒）：同一网格跑在噪声命中账
     fixture 上（held-out 干扰位吃**重加权命中**——噪声必须压得过 access
     对齐后的目标，守卫拒演示才真实），train 最优提案在 held-out 上回归
     → guard 硬拒、零入队零写入；幕 B（复测回滚）：净账上守卫通过的提案
     人审 opt-in 生效后，命中账漂移（held-out 干扰项落新命中），measure
     用 apply 前全相快照当场重测基线（同一账面时刻两相比对）→ 检出回归
     → 自动回滚 → durable 面恢复、held-out 复测回到基线。守卫是第一道
     防线，measure 是第二道——两者之间的漂移正是回滚面存在的理由。
  3) **propose-only 默认断言**：默认班 propose+guard 即止——config 与
     durable 面**零写入**（eco.toml 逐字节未动、applied.json 不在场）+
     提案只入 dream_queue（㊲ 通道 pending）+ 默认班前后 held-out 分不变
     （零静默状态变化）；apply 缺省 auto=False 直接拒绝执行（propose-only
     说明，零写入）；生效必须显式 auto=True。
  4) **全过程账本行**：同一提案 id 的 evolve_log 五行齐全且有序
     （propose → guard → apply → measure → rollback，verdict 逐行断言）；
     idle 班（无候选达标）与守卫拒也各落其行（空转可观测）。

**内部口径（合成替身——如实标注，超越主张挂起）**：语料与命中账都是本
文件字面量表（同 instinct 冻结反事实账纪律：非随机生成，dataset sha256 对
这份字节负责）。held-out 难题与 train 难题**同构不同实例**（held-out 的
本义：同分布、不同样本——选择信息零共享：锚字符集与尾词条面两 split 全
不相交，候选打分只读 train 分（候选账无 holdout 字段；基线相的 holdout
照读——它是 guard 的零回归基线，不进选择序，排序键只有 train/canon））。**外部效度残差声明（蓝图㊲ 判据
原文）**：held-out 由出题人自造，与上限表引的 SimpleMem +25.7% 自报一样无
外部效度——蓝图㊲ 等级 B「终审成立」的残差在此如实声明；公开题集接入后
升级 A，接前超越主张挂起（dataset_placeholder=true 如实带标）。decay/
threshold 族旋钮在检索 recall 口径下无消费者（消费面在门④/门① 读
config/durable），它们的网格候选按实测 train 分（恒等基线）落选——机制面
照跑、套件如实记账不假装修正；threshold.merge 的 durable 写回面
（eco.toml [evolve] 段 ↔ config.get 活值）另做写回/回滚对账（回滚后
config.get 复原）。

红线（同 evals/instinct）：既有 .eco 根拒绝；commit fail-fast；receipts 契约
单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP。**limit 不
消费**：判据跑在固定语料+固定命中账上，无切片语义——非 None 显式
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
    config, evolve, fts_index, paths, retrieve, root as rootmod, store)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/instinct.py main 同款）：dev 直跑时宿主
# MEMORY_ECOLOGY_* 旗标会把检索档位拖出实测标定档。run() 启动即摘（官方
# 分发路在 tools/eval.py 已摘，此处幂等）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "evolve-five-step/2"
DATASET_VERSION = "evolve-synth/2"        # 冻结语料+命中账版本（字面量表）
TH_GAIN_PP = 10.0                         # recall@5 增量下限（百分点）
TH_REL = 1.10                             # 相对增量下限（基线 >0 时）
RECALL_WINDOW = 5                         # recall@5 窗口
TRAIN_HIT_COUNT = 1                       # 净账：目标命中数（train/held-out
                                          # access 条件对齐——见 _build_root）
NOISE_HIT_COUNT = 8                       # 噪声/漂移账：held-out 干扰项命中数
                                          # （须压过 access 对齐后的目标，
                                          # 守卫拒/漂移回滚演示才真实）

REVIEWER = "评审席替身"                    # 人审替身（skills/instinct 同款）
REVIEW_NOTE = "evolve 守卫过+held-out 净账（M8-G1-1 eval）"

# ── 冻结语料（字面量表——dataset sha256 对这份字节负责）────────────────
#
# 三组互斥字符集的锚（跨题零词面串扰——score 只数查询词面，字符集不相交
# 即互不命中），每题一个目标 + 若干干扰项。train 前三题干扰项密（基线把
# 目标压出前 5 = 负样本），后三题疏（基线命中 = 正样本）——基线 recall@5
# 恰 0.500。held-out（v2）：6 题 = 2 难 + 4 易——难题是 train 难题的**同构
# 不同实例**（尾词用 HTAILS，词面与 TAILS 全不相交：选择信息零共享，跨
# split 零词面串扰），基线把目标压出前 5；易题目标在两通道（fts/scan）
# 都是第 1（对融合旋钮稳健）——基线 held-out recall@5 恰 0.667，非天花板。

TRAIN_ANCHORS = ("焰蓝协议", "潮汐矩阵", "琥珀档案",
                 "霜刃调试", "雾锁缓存", "鲲鹏调度")
HOLD_ANCHORS = ("晨昏巡检", "灰雀部署", "流沙索引",
                "岛屿配置", "星轨回放", "盐桥加密")
TAILS = ("的退役流程", "的失效切换", "的归档口径",
         "的审批门槛", "的清理窗口", "的优先级序")
HTAILS = ("的值守安排", "的巡检路线")     # held-out 难题尾词（与 TAILS 不相交）
FILLER = ("本条记录存放于会话底稿区，正文用于演示长度效应，主题词仅出现一次，"
          "其余皆为中性垫句，仅供占位平衡篇幅之用。")
TRAIN_DENSE = 10          # train 前三题的干扰项数（目标被压出前 5）
TRAIN_SPARSE = 4          # train 后三题的干扰项数（目标留前 5）
HOLD_HARD_N = 2           # held-out 难题数（h0/h1：train 难题同构克隆）
HOLD_HARD_DENSE = 10      # held-out 难题的密集干扰项数（与 TRAIN_DENSE 同密度）
HOLD_CROWD = 12           # held-out 每题伴随条数（c07-c11 为干扰位）
HOLD_DRIFT_FROM = 7       # 干扰位起点（第 8-12 名的伴随条吃噪声/漂移命中）


def _corpus() -> list[tuple[str, str]]:
    """冻结语料 → [(id, body)]。id 即身份（文件名 = id.md）。held-out 难题
    （h0/h1）在常规伴随条之外追加与 train 难题同构的密集干扰（x 条目——
    同模板、不同锚与尾词；守卫通过的提案把这两题目标一并提回前 5，
    「泛化兑现」判据的语料基础）。"""
    out = []
    for i, anchor in enumerate(TRAIN_ANCHORS):
        out.append(("ev-t%d-target" % i,
                    "%s既有约定，走完%s五步才算闭环，别漏环节。%s"
                    % (anchor, TAILS[i].strip("的"), FILLER)))
        for j in range(TRAIN_DENSE if i < 3 else TRAIN_SPARSE):
            out.append(("ev-t%d-d%02d" % (i, j),
                        "%s%s怎么走：第%d项。" % (anchor, TAILS[i], j)))
    for i, anchor in enumerate(HOLD_ANCHORS):
        out.append(("ev-h%d-target" % i,
                    "%s守则：要点三步闭环，每日复核，%s异常即上报。"
                    % (anchor, anchor)))
        for j in range(HOLD_CROWD):
            out.append(("ev-h%d-c%02d" % (i, j),
                        "%s要点台账第%d条：事项逐条过目，留痕可查，异常即报。"
                        % (anchor, j)))
        if i < HOLD_HARD_N:
            for j in range(HOLD_HARD_DENSE):
                out.append(("ev-h%d-x%02d" % (i, j),
                            "%s%s怎么走：第%d项。" % (anchor, HTAILS[i], j)))
    return out


def _train_tasks() -> list[dict]:
    return [{"id": "qt-%d" % i, "query": "%s%s怎么走？" % (a, TAILS[i]),
             "expect": "ev-t%d-target" % i}
            for i, a in enumerate(TRAIN_ANCHORS)]


def _hold_tasks() -> list[dict]:
    """held-out 题：h0/h1 难题（train 难题同构——query 同形、尾词换
    HTAILS），h2-h5 易题（要点台账形）。"""
    out = []
    for i, a in enumerate(HOLD_ANCHORS):
        if i < HOLD_HARD_N:
            out.append({"id": "qh-%d" % i,
                        "query": "%s%s怎么走？" % (a, HTAILS[i]),
                        "expect": "ev-h%d-target" % i})
        else:
            out.append({"id": "qh-%d" % i, "query": "%s的要点" % a,
                        "expect": "ev-h%d-target" % i})
    return out


def _hold_drift_ids() -> list[str]:
    """held-out 干扰位条目 id（噪声/漂移命中的落点）。"""
    return ["ev-h%d-c%02d" % (i, j)
            for i in range(len(HOLD_ANCHORS))
            for j in range(HOLD_DRIFT_FROM, HOLD_CROWD)]


def _dataset_sha() -> str:
    blob = json.dumps({
        "corpus": _corpus(), "train": _train_tasks(), "holdout": _hold_tasks(),
        "drift_ids": _hold_drift_ids(),
        "train_hits": TRAIN_HIT_COUNT, "noise_hits": NOISE_HIT_COUNT,
    }, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── 沙盒装配（语料 + FTS 索引 + 命中账）──────────────────────────────

def _fm_of(eid: str, body: str) -> dict:
    return {"id": eid, "type": "semantic", "status": "active",
            "fate": "retained", "scope": "global",
            "created": "2026-11-01T00:00:00", "first_seen": "2026-11-01",
            "last_seen": "2026-11-01", "last_verified": "2026-11-01",
            "occurrences": "1", "session_count": "1", "sessions": "",
            "fp": store.candidate_fp("global", body)[0],
            "source": "eval-seed", "superseded_by": "",
            "superseded_reason": "", "superseded_at": ""}


def _build_root(path: Path, *, noisy: bool):
    """建 fixture 根：语料 + FTS 索引 + 命中账（noisy=True 额外给 held-out
    干扰位 NOISE_HIT_COUNT 次命中——守卫拒 fixture；净账根不带，漂移由
    后补命中注入）。返回 (Root, 写连接)。

    seed 命中给**全部目标**（train 与 held-out 各 TRAIN_HIT_COUNT 次）：
    两 split 的 access 条件对齐——分割在选择面（propose 只读 train 分），
    不在账面（命中账是使用遥测，不区分 split；held-out 目标零命中会让
    「泛化兑现」判据无从谈起——v3 原型实测 rrf_k 提升对零 access 目标
    无效）。"""
    r = rootmod.init_root(path)
    detail = r.path / "memories" / "detail"
    for eid, body in _corpus():
        paths.write_atomic(detail / (eid + ".md"),
                           store.dump_frontmatter(_fm_of(eid, body), body))
    items = store.load_detail(detail)
    conn = r.connect()
    try:
        if not fts_index.ensure(conn):
            raise RuntimeError("FTS 索引建不上（fts5 不可用？）——混合档无从谈起")
        fts_index.rebuild(conn, [{"id": it["fm"]["id"], "body": it["body"]}
                                 for it in items])
        for eid, _body in _corpus():
            if eid.endswith("-target"):
                for _ in range(TRAIN_HIT_COUNT):
                    conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                                 ("2026-11-02T00:00:00", eid, "semantic", "seed"))
        if noisy:
            for eid in _hold_drift_ids():
                for _ in range(NOISE_HIT_COUNT):
                    conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                                 ("2026-11-02T00:00:00", eid, "semantic", "noise"))
        conn.commit()
    except BaseException:
        # 异常路自查收（评审必改，2026-12-02）：conns 登记发生在本函数正常
        # 返回之后（run 的 finally 只收得到登记过的）——fts 建不上/种账中途
        # 抛错时这条连接走异常路漏关，半建沙盒照旧删不掉。close+上抛先例
        # 同 coord.py:228（BaseException 收 KeyboardInterrupt 面一并关）。
        conn.close()
        raise
    return r, conn


def _make_evaluate(r, conn):
    """评测面（机制 evaluate 契约）：state → {"train", "holdout"}——
    recipe 族旋钮经 evolve.applied_ctx 进引擎作用域，检索窗口 = RECALL_WINDOW；
    命中账每次现读（retrieve.hit_stats）——漂移对两相基线对称。holdout 分
    也在这里算，但** propose 选择只读 train 分是机制的结构**（见 run 内断言
    ——候选账无 holdout 字段）。"""
    items = store.load_detail(r.path / "memories" / "detail")
    tasks = {"train": _train_tasks(), "holdout": _hold_tasks()}

    def evaluate(state: dict) -> dict:
        stats = retrieve.hit_stats(conn)
        out = {}
        with evolve.applied_ctx(state):
            for tag in ("train", "holdout"):
                hits = 0
                for t in tasks[tag]:
                    res = retrieve.search(items, t["query"],
                                          limit=RECALL_WINDOW, conn=conn,
                                          hit_stats=stats)
                    ids = [x["id"] for x in res]
                    rank = ids.index(t["expect"]) + 1 \
                        if t["expect"] in ids else None
                    hits += rank is not None and rank <= RECALL_WINDOW
                out[tag] = hits / len(tasks[tag])
        return out
    return evaluate


def _recall_of(evaluate, split: str, state: dict) -> float:
    return float(evaluate(state)[split])


# ── run()（分发契约同 evals.instinct.run）────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊲ 五步闭环 eval 的编程入口。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/写语料/落命中账是
      就地写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-evolve-<stamp>.json）。
    - ``limit``：**不消费**（判据=固定语料+固定命中账全量跑，无切片语义）
      ——非 None 显式 ValueError，不假装修剪。

    fixture 连接生命周期（评审必改，2026-12-02）：三条写连接跨幕保活
    （evaluate 闭包现读命中账），建立即登记 ``conns``，finally 收敛关闭
    ——Windows 上未关连接锁住沙盒目录，tools/eval.py 的 atexit
    rmtree(ignore_errors=True) 会静默吃掉删除失败，沙盒逐跑净增。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/"
                           "写语料/落命中账（就地写），拒绝（同 tools/eval.py "
                           "护栏）" % root)
    if limit is not None:
        raise ValueError("本套件判据=固定语料+固定命中账全量跑，无 limit 切片"
                         "语义；正式口径恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    conns: list = []                        # fixture 连接登记（finally 收敛面）
    try:
        return _run_suite(root, out_dir, commit, conns)
    finally:
        for c in conns:
            c.close()


def _run_suite(root: Path, out_dir: Path, commit: str, conns: list) -> dict:
    """run() 的套件本体（判据与对账面）；返回值直接作为 run() 的回执。

    每条 fixture 连接建立即 ``conns.append`` 登记（异常路也被 run 的
    finally 关到——连接在套件中途炸掉时仍收敛，沙盒可删）。
    """
    # ── 幕 A：守卫拒（噪声命中账 fixture）────────────────────────────
    root_a, conn_a = _build_root(root / "guard", noisy=True)
    conns.append(conn_a)
    ev_a = _make_evaluate(root_a, conn_a)
    cyc_a = evolve.run_cycle(root_a, evaluate=ev_a)
    base_train_a = cyc_a["baseline_train"]
    base_hold_a = cyc_a["baseline_holdout"]
    pid_a = cyc_a.get("proposal_id") or ""
    guard_reject_pass = (
        cyc_a.get("ok") and cyc_a.get("verdict") == "reject"
        and not cyc_a.get("queued")
        and cyc_a.get("proposal", {}).get("holdout", 1.0) < base_hold_a)
    conn = root_a.connect()
    try:
        reject_rows = evolve.history(conn)
        reject_pending = evolve.pending(conn)
    finally:
        conn.close()
    guard_reject_pass = guard_reject_pass and (
        [h["step"] for h in reject_rows] == ["propose", "guard"]
        and reject_rows[-1]["verdict"] == "reject"
        and reject_pending == []
        and not evolve._applied_path(root_a).exists())
    # 提案身份与命中账无关：同语料同网格 → 同 diff 同 id（两幕是同一提案
    # 的两种守卫结局——差异来自账，不来自提案换了模样）
    same_pid = pid_a != ""      # 幕 B 起跑后再对账（见下 same_pid_across_fixtures_pass）

    # ── 幕 B：净账 fixture，propose-only 默认班 ──────────────────────
    root_b, conn_b = _build_root(root / "main", noisy=False)
    conns.append(conn_b)
    ev_b = _make_evaluate(root_b, conn_b)
    toml_before = b""
    if config.toml_path(root_b.path).exists():
        toml_before = config.toml_path(root_b.path).read_bytes()
    cyc_b = evolve.run_cycle(root_b, evaluate=ev_b)
    toml_after = b""
    if config.toml_path(root_b.path).exists():
        toml_after = config.toml_path(root_b.path).read_bytes()
    base_train = cyc_b["baseline_train"]
    base_hold = cyc_b["baseline_holdout"]
    pid = cyc_b.get("proposal_id") or ""
    same_pid = same_pid and pid != "" and pid == pid_a

    # 默认班 = propose-only：config 与 durable 零写入 + 提案只入队 +
    # held-out 分不变（默认班前后零静默状态变化——分不减即状态未动）
    state_default = evolve.snapshot(root_b)
    hold_default = _recall_of(ev_b, "holdout", state_default)
    propose_only_pass = (
        cyc_b.get("ok") and cyc_b.get("verdict") == "pass"
        and cyc_b.get("queued")
        and toml_before == toml_after
        and not evolve._applied_path(root_b).exists()
        and state_default.get("recipe.sig_weight") == retrieve.SIG_WEIGHT
        and hold_default >= base_hold - evolve.EPS_REGRESSION)
    conn = root_b.connect()
    try:
        pend = evolve.pending(conn)
        hist = evolve.history(conn, proposal_id=pid)
        # held-out 强制分割的结构性证据：候选账只有 train 分，无 holdout 字段
        cand_rows = cyc_b.get("candidates") or []
        split_clean = bool(cand_rows) and all(
            "holdout" not in c for c in cand_rows)
        families = sorted({evolve.KNOBS[list(c["diff"])[0]]["family"]
                           for c in cand_rows})
    finally:
        conn.close()
    propose_only_pass = propose_only_pass and (
        len(pend) == 1 and pend[0]["proposal_id"] == pid
        and [h["step"] for h in hist] == ["propose", "guard"]
        and hist[0]["verdict"] == "pending-guard"
        and hist[1]["verdict"] == "pass"
        and bool(split_clean))

    # 提案幂等（同账重跑 propose）：同 pid、队列总行数（任意状态）仍恰 1
    # ——INSERT OR IGNORE 挡下重入，done 行不复活、不新立。**本断言在五行账
    # 取数之后执行**（重跑会再落本提案的 propose/guard 账行——五行的「恰五
    # 行有序」读的是首班账，重跑行的存在性由 account 的原始行数披露）。

    # apply 缺省（auto=False）拒绝执行——propose-only 默认的生效面断言
    refuse = evolve.apply(root_b, proposal_id=pid)
    refuse_pass = (not refuse.get("ok")
                   and refuse.get("error") == "propose-only-default"
                   and not evolve._applied_path(root_b).exists())

    # ── 人审 opt-in 生效 → measure keep → 漂移 → 复测回滚 ────────────
    ap = evolve.apply(root_b, proposal_id=pid, auto=True, reviewer=REVIEWER,
                      note=REVIEW_NOTE)
    applied_pass = (ap.get("ok") and ap.get("diff")
                    == cyc_b.get("proposal", {}).get("diff"))
    conn = root_b.connect()
    try:
        pend3 = evolve.pending(conn)
    finally:
        conn.close()
    applied_pass = applied_pass and pend3 == []     # 队列行已消费（claim-once）

    state_applied = evolve.snapshot(root_b)
    train_applied = _recall_of(ev_b, "train", state_applied)
    hold_applied = _recall_of(ev_b, "holdout", state_applied)
    gain_pp = (train_applied - base_train) * 100.0
    recall_gain_pass = (gain_pp >= TH_GAIN_PP
                        and (base_train <= 0 or train_applied
                             >= base_train * TH_REL))
    holdout_zero_regression_pass = hold_applied >= base_hold - evolve.EPS_REGRESSION
    # 泛化兑现（v2 新增判据）：+10% 不再只在 in-sample（train 选择分）成立
    # ——train 选出的提案在 held-out 上同阈兑现（held-out 分割的意义面）。
    hold_gain_pp = (hold_applied - base_hold) * 100.0
    holdout_gain_pass = (hold_gain_pp >= TH_GAIN_PP
                         and (base_hold <= 0 or hold_applied
                              >= base_hold * TH_REL))

    ms_keep = evolve.measure(root_b, evaluate=ev_b)
    keep_pass = (ms_keep.get("ok") and not ms_keep.get("regression")
                 and not ms_keep.get("rolled_back"))

    # 漂移注入：held-out 干扰位落新命中（真实世界的账面漂移）→ 复测
    conn = root_b.connect()
    try:
        for eid in _hold_drift_ids():
            for _ in range(NOISE_HIT_COUNT):
                conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                             ("2026-11-03T00:00:00", eid, "semantic", "drift"))
        conn.commit()
    finally:
        conn.close()
    ms_rb = evolve.measure(root_b, evaluate=ev_b)
    state_rolled = evolve.snapshot(root_b)
    hold_rolled = _recall_of(ev_b, "holdout", state_rolled)
    rollback_pass = (
        ms_rb.get("ok") and ms_rb.get("regression") and ms_rb.get("rolled_back")
        and not evolve._applied_path(root_b).exists()
        and abs(state_rolled["recipe.sig_weight"] - retrieve.SIG_WEIGHT) < 1e-12
        and hold_rolled >= base_hold - evolve.EPS_REGRESSION)
    # 坏提案的守卫拒 + 生效后回滚两幕齐了才算「坏提案必滚」
    bad_proposal_pass = guard_reject_pass and rollback_pass

    # ── 全过程账本行：同一提案 id 五行有序（回滚之后取——五行此齐；
    # 幂等重跑/idle/threshold 演示落的是各自的账行，不混入本提案五行）──
    conn = root_b.connect()
    try:
        five = evolve.history(conn, proposal_id=pid)
    finally:
        conn.close()
    ledger_pass = (
        [(h["step"], h["verdict"]) for h in five]
        == [("propose", "pending-guard"), ("guard", "pass"),
            ("apply", "applied"), ("measure", "keep"),
            ("rollback", "rolled-back")]
        and five[0]["baseline_train"] is not None
        and five[2]["diff_obj"] == cyc_b.get("proposal", {}).get("diff")
        and five[4]["baseline_holdout"] is not None)

    # 提案幂等（同账重跑 propose）：同 pid、队列总行数（任意状态）仍恰 1
    # ——INSERT OR IGNORE 挡下重入，done 行不复活、不新立。verdict 不入断言：
    # 重跑此刻在漂移账上（rollback 前注入的 held-out 噪声还在），提案合法地
    # 被守卫拒——幂等断言的是队列行的不变性，不是守卫结论的不变性。
    cyc_b2 = evolve.propose(root_b, evaluate=ev_b)
    conn = root_b.connect()
    try:
        n_queue = int(conn.execute(
            "SELECT COUNT(*) FROM dream_queue WHERE job=?",
            (evolve.JOB,)).fetchone()[0])
    finally:
        conn.close()
    idempotent_pass = (cyc_b2.get("ok")
                       and cyc_b2.get("proposal_id") == pid
                       and n_queue == 1)

    # idle 班也落账：无候选达标的 propose 行（verdict=no-candidate）
    idle = evolve.propose(root_b, evaluate=ev_b,
                          candidates=[{"decay.pi": 2.0}])   # 检索惯性候选
    idle_pass = (idle.get("ok") and idle.get("verdict") == "no-candidate")
    conn = root_b.connect()
    try:
        idle_rows = evolve.history(conn, step="propose")
    finally:
        conn.close()
    idle_pass = idle_pass and any(
        h["proposal_id"] == "" and h["verdict"] == "no-candidate"
        for h in idle_rows)

    # ── threshold 族的 durable 写回面（eco.toml [evolve] 段 ↔ config 活值）──
    def _toml_bytes(rp) -> bytes:
        p = config.toml_path(rp)
        return p.read_bytes() if p.exists() else b""

    ap_th = evolve.apply(root_b, diff={"threshold.merge": 0.7}, auto=True,
                         reviewer=REVIEWER, note="阈值写回面演示")
    th_applied_val = config.get(root_b.path, "MERGE_THRESHOLD")
    toml_t0 = _toml_bytes(root_b.path)      # apply 之后的段（生效态）
    rb_th = evolve.rollback(root_b, note="阈值试滚")
    th_rolled_val = config.get(root_b.path, "MERGE_THRESHOLD")
    toml_t1 = _toml_bytes(root_b.path)      # rollback 之后的文件（撤除态）
    threshold_face_pass = (
        ap_th.get("ok") and rb_th.get("ok")
        and abs(th_applied_val - 0.7) < 1e-12
        and abs(th_rolled_val - config.MERGE_THRESHOLD) < 1e-12
        and "merge_threshold = 0.7" in toml_t0.decode("utf-8")
        and "[evolve]" not in toml_t1.decode("utf-8"))

    # ── 全自动班（显式 opt-in 的 run_cycle auto=True）：一次到位五行───
    root_c, conn_c = _build_root(root / "auto", noisy=False)
    conns.append(conn_c)
    ev_c = _make_evaluate(root_c, conn_c)
    cyc_c = evolve.run_cycle(root_c, evaluate=ev_c, auto=True,
                             reviewer=REVIEWER, note="全自动 opt-in 班")
    conn = root_c.connect()
    try:
        five_c = evolve.history(conn)
    finally:
        conn.close()
    steps_c = [h["step"] for h in five_c if h["proposal_id"]
               == cyc_c.get("proposal_id")]
    auto_optin_pass = (
        cyc_c.get("ok") and cyc_c.get("verdict") == "pass"
        and (cyc_c.get("apply") or {}).get("ok")
        and (cyc_c.get("measure") or {}).get("ok")
        and not (cyc_c.get("measure") or {}).get("regression")
        and steps_c == ["propose", "guard", "apply", "measure"])

    # ── measure 无生效相的如实报错（机械面）──────────────────────────
    ms_na = evolve.measure(root_a, evaluate=ev_a)
    not_applied_pass = (not ms_na.get("ok")
                        and ms_na.get("error") == "not-applied")

    # ── 判据（挂上限表 ㊲）────────────────────────────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "recall_gain_pp": round(gain_pp, 2),
        "recall_gain_pp_threshold": TH_GAIN_PP,
        "recall_gain_relative": round(train_applied / base_train, 4)
                                if base_train > 0 else None,
        "recall_gain_pass": recall_gain_pass,
        "holdout_base": base_hold, "holdout_applied": hold_applied,
        "holdout_gain_pp": round(hold_gain_pp, 2),
        "holdout_gain_pp_threshold": TH_GAIN_PP,
        "holdout_gain_relative": round(hold_applied / base_hold, 4)
                                 if base_hold > 0 else None,
        "holdout_gain_pass": holdout_gain_pass,
        "holdout_after_rollback": hold_rolled,
        "holdout_zero_regression_pass": holdout_zero_regression_pass,
        "guard_reject_pass": guard_reject_pass,
        "rollback_pass": rollback_pass,
        "bad_proposal_pass": bad_proposal_pass,
        "propose_only_default_pass": propose_only_pass,
        "apply_refuse_pass": refuse_pass,
        "applied_pass": applied_pass,
        "keep_pass": keep_pass,
        "auto_optin_pass": auto_optin_pass,
        "five_step_ledger_pass": ledger_pass,
        "idle_ledger_pass": idle_pass,
        "idempotent_pass": idempotent_pass,
        "split_clean_pass": bool(split_clean),
        "family_coverage_pass": families == ["decay", "recipe", "threshold"],
        "threshold_face_pass": threshold_face_pass,
        "not_applied_pass": not_applied_pass,
        "winner_diff": cyc_b.get("proposal", {}).get("diff"),
        # 提案身份指纹（内容绑定不变量）入闸（M8-G1 第4轮组修必改，2026-12-02）：
        # 键名此前不带 _pass 后缀，被 passed = all(endswith('_pass')) 排除在
        # 闸外——指纹绑定面回退时套件仍全绿。升为判据键（v2 判据形状尚无
        # 回执固化，随本批 /2 版生效；旧 /1 回执里的旧键名是历史档不动）。
        "same_pid_across_fixtures_pass": same_pid,
        "external_validity_residual": (
            "held-out 由出题人自造（本文件冻结语料+冻结命中账），与上限表引的 "
            "SimpleMem +25.7% 自报一样无外部效度——蓝图㊲ 等级 B 的残差如实"
            "声明；公开题集接入后升级 A，接前超越主张挂起"),
        "internal_caliber": {
            "account": "冻结语料+冻结命中账（本文件字面量表；净账/噪声账两 "
                       "fixture；seed 命中对 train/held-out 全部目标 access "
                       "条件对齐）——非生产命中真账，dataset_placeholder=true "
                       "如实带标",
            "split": "held-out 强制分割：propose 只读 train 分（候选账无 "
                     "holdout 字段），holdout 只在 guard 当守卫；难题=同构"
                     "不同实例（HTAILS 尾词与 TAILS 全不相交，选择信息零共"
                     "享）；复测基线=apply 前全相快照当场重测（同一账面时刻"
                     "两相比对）",
            "inert_families": "decay/threshold 族在检索 recall 口径下无消费"
                              "者（消费面在门④/门①），网格候选按实测 train "
                              "分恒等基线落选——机制面照跑、如实记账；"
                              "threshold.merge 的 durable 写回面另做对账",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    winner = cyc_b.get("proposal") or {}
    notes = (
        "㊲ 检索配置自进化口径（M8-G1-1，%s；冻结语料+命中账 %s dataset_sha=%s）："
        "机制层 src/memory_ecology/evolve.py 五步闭环（propose→guard→apply→"
        "measure→rollback）——提案=recipe/衰减/阈值 diff（KNOBS 注册表+确定性"
        "候选网格，多样性约束 ≤%d 旋钮）；guard=held-out 零回归（propose 只读 "
        "train 分的强制分割）；apply=config 写回（applied.json+eco.toml "
        "[evolve] 段，propose-only 默认，auto=True 显式 opt-in）；measure 用 "
        "apply 前全相快照当场重测基线、回归即自动回滚（坏提案必滚）。判据："
        "train recall@5 %.3f→%.3f（+%.1fpp ≥+%.0f）∧ held-out 泛化兑现 %.3f→"
        "%.3f（+%.1fpp ≥+%.0f）∧ held-out 零回归（基线 %.3f 非天花板，守卫在"
        "主线有区分力）；守卫拒 fixture（噪声账，干扰位重加权命中）同一提案被"
        "硬拒零写入；漂移后复测回滚复原；全过程账本行（同一提案五行有序 + "
        "idle/拒班留账）。外部效度残差如实声明：held-out 自造、无外部效度"
        "（蓝图㊲ 等级 B），公开题集接入后升级。limit 不消费（无切片语义）。"
        % (CRITERIA_VERSION, DATASET_VERSION, _dataset_sha()[:12],
           evolve.MAX_DIFF_KNOBS, base_train, train_applied, gain_pp,
           TH_GAIN_PP, base_hold, hold_applied, hold_gain_pp, TH_GAIN_PP,
           base_hold))

    record = harness_judge.base_record(
        suite="evolve", dataset="evolve", dataset_version=DATASET_VERSION,
        dataset_sha=_dataset_sha(),
        mode="evolve:%s" % retrieve.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结语料+命中账（合成替身）
    record["metrics"] = {
        "train_recall5_base": round(base_train, 4),
        "train_recall5_applied": round(train_applied, 4),
        "recall_gain_pp": criteria["recall_gain_pp"],
        "holdout_recall5_base": round(base_hold, 4),
        "holdout_recall5_applied": round(hold_applied, 4),
        "holdout_gain_pp": criteria["holdout_gain_pp"],
        "holdout_recall5_after_rollback": round(hold_rolled, 4),
        "candidates_evaluated": len(cand_rows),
        "winner_knobs": sorted(winner.get("diff", {})),
        "guard_fixture_verdict": cyc_a.get("verdict"),
        "idle_verdict": idle.get("verdict"),
    }
    record["criteria"] = criteria
    record["account"] = {
        "corpus_entries": len(_corpus()),
        "train_tasks": len(_train_tasks()), "holdout_tasks": len(_hold_tasks()),
        "fixtures": {
            "guard_reject": {"baseline": {"train": base_train_a,
                                          "holdout": base_hold_a},
                             "verdict": cyc_a.get("verdict"),
                             "rows": [h["step"] for h in reject_rows]},
            "main": {"baseline": {"train": base_train, "holdout": base_hold},
                     "five_steps": [h["step"] for h in five]},
            "auto_optin": {"steps": steps_c},
        },
        "candidates_main": [{"diff": c["diff"], "train": round(c["train"], 4)}
                            for c in cand_rows],
    }
    record["mechanism"] = {
        "schema": evolve.SCHEMA, "job": evolve.JOB,
        "steps": list(evolve.STEPS), "knobs": sorted(evolve.KNOBS),
        "max_diff_knobs": evolve.MAX_DIFF_KNOBS,
        "eps_regression": evolve.EPS_REGRESSION,
        "winner_diff": winner.get("diff"),
        "apply_files": (ap.get("files") or {}),
        "rollback_files": (ms_rb.get("files") or {}),
        "threshold_face": {"applied": th_applied_val, "rolled_back": th_rolled_val},
    }
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "evolve")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """判据账 → markdown（人工可读档；None 记 '-'，不编 0）。"""
    m = record["metrics"]
    c = record["criteria"]
    lines = [
        "| 判据 | 值 |",
        "|---|---|",
        "| train recall@5 | %s → %s（+%s pp）|" % (
            m["train_recall5_base"], m["train_recall5_applied"],
            m["recall_gain_pp"]),
        "| held-out recall@5（泛化兑现） | %s → %s（+%s pp，回滚后 %s）|" % (
            m["holdout_recall5_base"], m["holdout_recall5_applied"],
            m["holdout_gain_pp"], m["holdout_recall5_after_rollback"]),
        "| 守卫拒 fixture | %s |" % c["guard_reject_pass"],
        "| propose-only 默认 | %s |" % c["propose_only_default_pass"],
        "| 坏提案必滚 | %s |" % c["bad_proposal_pass"],
        "| 五步账本行 | %s |" % c["five_step_ledger_pass"],
    ]
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-evolve-*.json 按 mtime 只留最近 keep 份，返回
    删除数（tools/eval.py:208-225 / evals/instinct.py 同款口径——tools 非
    package、跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；
    排序按 mtime 不按文件名）。

    glob 收窄到本套件前缀（2026-11-24 评审必改⑦，tools/eval.py / multilingual
    / model_tiers 同款口径）：宽配 receipts-*.json 时多套件共用的 receipts/
    是同一个 50 窗，dev 直跑入口对共享目录调用即按 mtime 连删他套件（含
    冻结基准 pinned 回执）——收窄后各套件窗口互不相犯；入库留痕与样张等
    非 receipts-evolve-*.json 文件不在匹配内、绝不触碰。"""
    files = sorted(d.glob("receipts-evolve-*.json"),
                   key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/evolve.py）
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-evolve-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
