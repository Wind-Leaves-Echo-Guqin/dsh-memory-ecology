#!/usr/bin/env python3
"""evals.decay_sweep —— ④ 时序记忆与衰减遗忘 · 三因子 salience 敏感性网格 +
门④ 衰减序断言 + half-life 回归 eval（M3-G3-3）。

蓝图 §4 ④（行 317-326）/ 上限表·④：三因子模型
``salience = exp(−λt)·(1+σ·log(1+access))·(1+π·poignancy)`` + per-tier half-life
可配 + 敏感性扫描表。验收口径（挂上限表 ④ 判据，上一轮反馈钉定）：

    evals/decay-sweep 网格表 + 构造说明入库 + 门④ 衰减序断言 + half-life 回归。

单源实现：``src/memory_ecology/decay.py``（公式/per-tier 缺省/排序联动），
门④ 消费点 ``gates.review``（decay.review_order，salience 升序处理）。

═══ 语料构造说明（入库判据本体；构造常数 sha 与本节互证）══════════════

本套件**无冻结语料文件**——被测对象是参数化模型与门④ 的排序语义，语料由
下方常数（CONSTRUCTION 键，全部钉在模块级）经确定性公式直接生成；
``dataset_sha256`` = 对 CONSTRUCTION 规范 JSON 的 sha256（构造常数任何一处
改动都会翻 sha——说明与常数互证，不许只改一边）。

  · 网格轴（Part A，5×4×4=80 格）：half_life ∈ {7,15,30,45,90}（覆盖
    episodic 15 / semantic 45 / procedural 90 三个出厂档）、σ ∈ {0,0.10,
    0.25,0.50}、π ∈ {0,0.5,1.0,2.0}；探针矩阵 age ∈ {1,15,45,100} 天 ×
    access ∈ {0,50,200} × poignancy ∈ {0,0.5,1.0}。每格出表行：锚点值
    salience@age=half_life、四条序断言（年龄严格降 / access 非降且 σ>0 时
    严格 / poignancy 非降且 π>0 时严格 / half-life 锚点 |tf(h)−0.5|≤1e-9
    ∧ |tf(2h)−0.25|≤1e-9）。
  · 门④ e2e 语料（Part C，8 条合成条目，每条独占一个沙盒根）：
      d1-e-old-cold   episodic age=300d access=0  poig=0.0   （最不显著）
      d2-e-mid-used   episodic age=100d access=50 poig=0.0   （access 档）
      d3-s-mid-poig   semantic age=100d access=0  poig=0.5   （poig 档）
      d4-s-young-hot  semantic age=20d  access=200 poig=1.0  （最显著）
      d5/d6-tie       semantic age=80d  access=0  poig=0.0（两条全同——
                      稳定序回归对：salience 相等必须保持种入序，sa 契约
                      golden[6] gate4 载荷顺序靠同一条机制保字节不变）
      r1-per-tier-b-sem / r2-per-tier-a-epi   age=60d access=0 poig=0
                      —— half-life 回归对：per-tier（epi 15/sem 45）下
                      r2 显著低于 r1；单一共享 half-life 下两者相等 → 稳定
                      序 = 种入序（r1 文件名在前）= r1 先。生产序必须是
                      r2 先于 r1——同时异于种入序与单 λ 预测，证明 per-tier
                      half-life 真的改了门④ 的结果（不是参数摆设）。
    全部条目 last_verified/last_hit 统一 backdate 200 天（> 任何 use window
    与降级阈值 → 每条都被门④ 降级，demoted 序 = 处理序 = salience 升序；
    access 用 hit 账行落（hit 表直插、hit_agg 触发器维护——生产写语义，
    不手搓 hit_agg）。age 的 first_seen 与 last_verified 的 200 天回溯刻意
    不一致：门④ 超期判定只看 last_verified、salience 只看 first_seen，两轴
    独立正是本套件要分离的变量。

**外部效度边界（如实声明，上限表·④ 注同款）**：无跨系统衰减参数对比数据
——本网格是**自家三因子模型**的敏感性刻画，不与外部系统对表；同手残差：
判据与实现同一批作者（模型、门④ 接线、本套件同属 M3-G3-3），序断言对
"实现即判据"的循环性只有 half-life 锚点（t=h → 0.5 的解析事实）与稳定序
（sa 契约独立钉）两处外部锚。合成替身口径：参数化合成语料
（dataset_placeholder=true）+ 脚本判定（非 LLM，answering_model_placeholder
恒真，判据是纯函数序断言，无答题模型）。

分发注册状态：``--suite decay-sweep`` 的外部套件分发面注册在
tools/eval.py._EXTERNAL_SUITE_MODULES（"decay-sweep"→evals.decay_sweep，
无别名回退；M3-G3-3 授权自注册——「谁家的套件谁注册」先例）。
registry ④ 行命令同串（--suite decay-sweep）。

红线（同 tools/eval.py / evals.dream_delta）：进程启动即摘 MEMORY_ECOLOGY_*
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

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    config, decay, gates, paths, retrieve, root as rootmod, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")          # 同 bench/eval/dream-delta：
                                                    # 宿主旗标会把网格拖进档位
                                                    # 外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "decay-sweep-threefactor/1"
DATASET = "decay-sweep"
MODE = "gate4-review"                     # 本套件零检索：跑的是模型序断言+门④ e2e

# 网格轴 + 探针矩阵（构造常数；sha256(CONSTRUCTION) 是 dataset_sha256 单源）
GRID_HALF_LIVES = (7.0, 15.0, 30.0, 45.0, 90.0)
GRID_SIGMAS = (0.0, 0.10, 0.25, 0.50)
GRID_PIS = (0.0, 0.5, 1.0, 2.0)
PROBE_AGES = (1.0, 15.0, 45.0, 100.0)     # 天（覆盖三个出厂 half-life 档内外）
PROBE_ACCESSES = (0, 50, 200)             # 200=封顶档（ACCESS_CAP）
PROBE_POIGNANCIES = (0.0, 0.5, 1.0)
ANCHOR_EPS = 1e-9                         # half-life 锚点容差（解析值 0.5/0.25）

# 门④ e2e 语料（name → (type, age_days, hits, poignancy)；backdate 见 _seed）
GATE4_ITEMS = (
    ("d1-e-old-cold", "episodic", 300, 0, 0.0),
    ("d2-e-mid-used", "episodic", 100, 50, 0.0),
    ("d3-s-mid-poig", "semantic", 100, 0, 0.5),
    ("d4-s-young-hot", "semantic", 20, 200, 1.0),
    ("d5-tie-a", "semantic", 80, 0, 0.0),      # 稳定序对：d5/d6 全同
    ("d6-tie-b", "semantic", 80, 0, 0.0),
    # half-life 回归对：文件名序 r1 < r2（load_detail sorted）= 种入序 r1 先
    ("r1-per-tier-b-sem", "semantic", 60, 0, 0.0),
    ("r2-per-tier-a-epi", "episodic", 60, 0, 0.0),
)
BACKDATE_DAYS = 200        # last_verified/last_hit 回溯天数（> 全部窗口/阈值）

CONSTRUCTION = {
    "grid": {"half_lives": GRID_HALF_LIVES, "sigmas": GRID_SIGMAS,
             "pis": GRID_PIS},
    "probes": {"ages": PROBE_AGES, "accesses": PROBE_ACCESSES,
               "poignancies": PROBE_POIGNANCIES, "anchor_eps": ANCHOR_EPS},
    "gate4_items": [list(x) for x in GATE4_ITEMS],
    "backdate_days": BACKDATE_DAYS,
}


def construction_sha256() -> str:
    """构造常数规范 JSON 的 sha256（dataset_sha256 单源；docstring 构造说明
    与本 sha 互证——常数改一处必翻 sha，不许只改说明不改数）。"""
    blob = json.dumps(CONSTRUCTION, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


# ── Part A：敏感性网格（纯函数；decay 单源公式）──────────────────────

def _grid_cell(half_life: float, sigma: float, pi: float) -> dict:
    """一个网格单元：锚点值 + 四条序断言（断言语义见 docstring 构造说明）。"""
    row = {"half_life": half_life, "sigma": sigma, "pi": pi}
    row["salience@half_life"] = round(decay.salience(
        half_life, 0, 0.0, half_life, sigma=sigma, pi=pi), 9)
    # half-life 锚点（解析事实）：t=h → 0.5，t=2h → 0.25
    row["half_life_anchor_pass"] = (
        abs(decay.time_factor(half_life, half_life) - 0.5) <= ANCHOR_EPS
        and abs(decay.time_factor(2.0 * half_life, half_life) - 0.25) <= ANCHOR_EPS)
    # 年龄序：固定 access=0/poig=0，探针年龄升 → salience 严格降（λ>0 恒真）
    sals = [decay.salience(a, 0, 0.0, half_life, sigma=sigma, pi=pi)
            for a in PROBE_AGES]
    row["age_order_pass"] = all(b < a for a, b in zip(sals, sals[1:]))
    # access 序：固定 age=45/poig=0，非降；σ>0 时必须严格（加权真起效）
    sals = [decay.salience(45.0, a, 0.0, half_life, sigma=sigma, pi=pi)
            for a in PROBE_ACCESSES]
    row["access_order_pass"] = (
        all(b >= a for a, b in zip(sals, sals[1:]))
        and (sigma <= 0 or all(b > a for a, b in zip(sals, sals[1:]))))
    # poignancy 序：固定 age=45/access=0，非降；π>0 时必须严格
    sals = [decay.salience(45.0, 0, p, half_life, sigma=sigma, pi=pi)
            for p in PROBE_POIGNANCIES]
    row["poignancy_order_pass"] = (
        all(b >= a for a, b in zip(sals, sals[1:]))
        and (pi <= 0 or all(b > a for a, b in zip(sals, sals[1:]))))
    row["ordering_pass"] = all(row[k] for k in
                               ("half_life_anchor_pass", "age_order_pass",
                                "access_order_pass", "poignancy_order_pass"))
    return row


def run_grid(limit: int | None) -> tuple[list[dict], bool]:
    """网格全扫（limit=None 正式口径；limit=N 只扫前 N 格——开发自验档，
    回执如实带 limit 并在判据里注明切片口径）。"""
    cells = [(h, s, p) for h in GRID_HALF_LIVES
             for s in GRID_SIGMAS for p in GRID_PIS]
    if limit is not None:
        cells = cells[:int(limit)]
    rows = [_grid_cell(h, s, p) for h, s, p in cells]
    return rows, all(r["ordering_pass"] for r in rows) and bool(rows)


# ── Part B：half-life 回归（纯函数断言 + 与 retrieve 同参互证）────────

def half_life_regressions() -> dict:
    """half-life 回归判据账：per-tier 序（episodic 最快 / procedural 最慢）+
    access 因子与 retrieve.significance 同式同参互证（docstring 边界条款）。
    retrieve 这里 import 但只读常量（检索热路径不背门④ 账的立场不变）。"""
    checks = {
        # per-tier：60 天处 episodic(15) 衰得比 semantic(45) 快、procedural(90) 最慢
        "per_tier_epi_faster_than_sem": (decay.time_factor(60.0, 15.0)
                                         < decay.time_factor(60.0, 45.0)),
        "per_tier_proc_slowest": (decay.time_factor(60.0, 90.0)
                                  > decay.time_factor(60.0, 45.0)),
        # 锚点回归（docstring 判据原文：t=half_life → 时间因子恰 0.5）
        "anchor_half": abs(decay.time_factor(45.0, 45.0) - 0.5) <= ANCHOR_EPS,
        "anchor_double": abs(decay.time_factor(90.0, 45.0) - 0.25) <= ANCHOR_EPS,
        # access 因子与 retrieve.significance 同式同参（σ 缺省同值、cap 同 200）
        "access_parity_with_retrieve": all(
            decay.access_factor(a, retrieve.SIG_WEIGHT) == retrieve.significance(a)
            for a in (0, 1, 10, 200, 500)),
    }
    checks["passed"] = all(checks.values())
    return checks


# ── Part C：门④ 衰减序断言（e2e；生产 gates.review 真跑）─────────────

def _seed(root: Path, today: str) -> None:
    """合成条目 → detail（生产形态 frontmatter）+ hit 账行（access 走生产写
    语义：hit 直插、hit_agg 触发器维护）。first_seen 按条目表回溯，
    last_verified/last_hit 统一回溯 200 天（> 全部 use window/降级阈值）。"""
    rr = rootmod.init_root(root)
    ts_old = time.strftime("%Y-%m-%dT%H:%M:%S",
                           time.gmtime(time.time() - BACKDATE_DAYS * 86400))
    old_day = time.strftime("%Y-%m-%d", time.gmtime(time.time() - BACKDATE_DAYS * 86400))
    age_day = time.strftime("%Y-%m-%d",
                            time.gmtime(time.time() - 300 * 86400))
    for name, mtype, age, hits, poig in GATE4_ITEMS:
        seen = time.strftime("%Y-%m-%d",
                             time.gmtime(time.time() - age * 86400))
        fm = {
            "id": name, "type": mtype, "status": "active", "fate": "retained",
            "scope": "global",
            "created": ts_old, "first_seen": seen, "last_seen": old_day,
            "last_verified": old_day,
            "occurrences": "1", "session_count": "1", "sessions": "",
            "poignancy": ("%.1f" % poig),
            "fp": store.candidate_fp("global", name)[0],
            "source": "decay-sweep-seed", "superseded_by": "",
            "superseded_reason": "", "superseded_at": "",
        }
        rr.write_item(name, fm, "decay-sweep 语料：%s（%s age=%dd hits=%d p=%s）"
                      % (name, mtype, age, hits, poig))
    conn = rr.connect()
    try:
        for name, _mtype, _age, hits, _poig in GATE4_ITEMS:
            for _ in range(hits):
                # hit 直插（cli.load 同款写面）：hit_agg 由触发器维护——
                # access 读面单源 hit_agg，评测侧不手搓汇总表
                conn.execute("INSERT INTO hit(ts,id,kind,query) VALUES (?,?,?,?)",
                             (ts_old, name, "load", "decay-sweep"))
        conn.commit()
    finally:
        conn.close()


def _expected_order(root: Path) -> list[str]:
    """门④ 衰减序的**期望序**：salience 升序（稳定排序，与 decay.review_order
    同一口径）。access 按门④ 同一读面取（hit_agg，键单源 gates._hit_key），
    cfg 同源 config.load——期望序与生产实现共享全部口径函数，本断言钉的是
    "排序真接进了门④"，不是第二份模型。"""
    rr = rootmod.init_root(root)
    cfg = config.load(rr.path)
    conn = rr.connect_ro()
    try:
        stats = retrieve.hit_stats(conn)
    finally:
        conn.close()
    items = rr.items()
    ordered = decay.review_order(
        items, lambda it: int(stats.get(gates._hit_key(it), (0, ""))[0] or 0), cfg)
    return [it["name"] for it in ordered]


def run_gate4(root: Path) -> dict:
    """门④ 衰减序断言 e2e：种入 → 期望序（同口径函数现算）→ gates.review
    真跑 → demoted 序对账 + 稳定序对 + per-tier 回归对。"""
    _seed(root, paths.today())
    expected = _expected_order(root)
    rr = rootmod.init_root(root)
    out = gates.review(rr)
    demoted = [d["id"] for d in out["demoted"]]
    names = [n for n, *_ in GATE4_ITEMS]
    seeded_all = set(names)
    ok_shape = (set(demoted) == seeded_all and len(demoted) == len(seeded_all))
    order_ok = ok_shape and demoted == expected
    # 稳定序对：d5/d6 全同 → salience 相等 → 保持种入序（sa golden 同机制）
    tie_ok = (order_ok
              and demoted.index("d5-tie-a") < demoted.index("d6-tie-b"))
    # per-tier 回归对：生产序 r2(epi) 先于 r1(sem)，且同时异于
    #   · 种入序（r1 文件名在前）与
    #   · 单一共享 half-life 的预测（两者相等 → 稳定序 = r1 先）
    # ——证明 per-tier half-life 真的改了门④ 的结果（参数不是摆设）。
    per_tier_ok = (order_ok
                   and demoted.index("r2-per-tier-a-epi") < demoted.index("r1-per-tier-b-sem")
                   and demoted.index("r2-per-tier-a-epi") < names.index("r2-per-tier-a-epi"))
    return {"demoted": demoted, "expected": expected,
            "seed_order": names,
            "shape_ok": ok_shape, "order_ok": order_ok,
            "tie_stability_ok": tie_ok, "per_tier_ok": per_tier_ok,
            "kept_count": out.get("kept_count", 0)}


# ── 入口（直跑 CLI + tools/eval.py 外部套件分发的编程面）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """④ decay-sweep 的编程入口（分发契约同 evals.dream_delta.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/review 是就地写）；
      门④ e2e 沙盒建在其下（gate4/）。
    - ``out_dir``：receipts 落盘目录（receipts-decay-sweep-<stamp>.json）。
    - ``limit``：**网格**切片（开发自验；门④ e2e 恒全量 8 条；正式口径恒
      None=80 格，limit 随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，网格表在 ``grid``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/review"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全网格），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    grid, grid_pass = run_grid(limit)
    hl_reg = half_life_regressions()
    gate4 = run_gate4(root / "gate4")

    n_cells = len(grid)
    notes = (
        "④ 三因子 salience 敏感性网格 + 门④ 衰减序 + half-life 回归（M3-G3-3，%s）："
        "网格 half_life×σ×π=5×4×4（出厂档 15/45/90 全覆盖）×探针矩阵 "
        "age{1,15,45,100}×access{0,50,200}×poignancy{0,0.5,1.0}，每格四条序断言"
        "（年龄严格降 / access 非降且 σ>0 严格 / poignancy 非降且 π>0 严格 / "
        "half-life 锚点 t=h→0.5、t=2h→0.25）。构造说明入库=本套件模块 docstring"
        "（无冻结语料文件——语料由构造常数经确定性公式生成，dataset_sha256=常数"
        "规范 JSON 的 sha256，说明与常数互证）。门④ 衰减序断言：8 条合成条目"
        "（backdate 200 天全部超期）经生产 gates.review 真跑，demoted 序必须等于"
        "同口径函数现算的 salience 升序（access 读面 hit_agg、键单源 gates."
        "_hit_key）；稳定序对（d5/d6 全同保种入序——sa 契约 golden[6] 同机制）"
        "与 per-tier 回归对（r2(epi) 先于 r1(sem)，同时异于种入序与单 λ 预测）"
        "双钉。half-life 回归：per-tier 序（episodic 最快/procedural 最慢）+ "
        "access 因子与 retrieve.significance 同式同参互证（σ/cap 双同值）。"
        "外部效度边界（上限表·④ 注同款）：无跨系统衰减参数对比数据——本网格是"
        "自家三因子模型的敏感性刻画；同手残差如实声明（判据与实现同批作者，"
        "外部锚只有解析锚点与 sa 独立钉的稳定序）。合成替身口径：参数化合成"
        "语料（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true，判据为纯函数序断言）。mode=%s"
        "（零检索——跑的是模型序断言+门④ e2e）。limit=%s（**网格**切片语义，"
        "门④ e2e 恒全量；None=全网格 %d 格）。"
        % (CRITERIA_VERSION, MODE, limit,
           len(GRID_HALF_LIVES) * len(GRID_SIGMAS) * len(GRID_PIS)))

    criteria = {
        "version": CRITERIA_VERSION,
        "grid_cells": n_cells,
        "grid_full": limit is None,
        "grid_ordering_pass": grid_pass,
        "half_life_regression_pass": hl_reg["passed"],
        "gate4_decay_order_pass": gate4["order_ok"],
        "gate4_tie_stability_pass": gate4["tie_stability_ok"],
        "gate4_per_tier_pass": gate4["per_tier_ok"],
        "half_life_regressions": hl_reg,
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    record = harness_judge.base_record(
        suite=DATASET, dataset=DATASET,
        dataset_version="%s/v1" % DATASET,
        dataset_sha=construction_sha256(), mode=MODE,
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 参数化合成语料
    record["metrics"] = {
        "grid_cells": n_cells,
        "grid_ordering_pass_ratio": round(
            sum(1 for r in grid if r["ordering_pass"]) / n_cells, 4) if n_cells else None,
        "gate4_demoted": len(gate4["demoted"]),
        "half_life_anchor_max_err": max(
            abs(decay.time_factor(h, h) - 0.5) for h in GRID_HALF_LIVES),
    }
    record["criteria"] = criteria
    record["grid"] = grid                         # 敏感性网格表（验收口径出表）
    record["gate4"] = gate4                       # 门④ 衰减序账（demoted/期望/种入序）
    record["construction"] = CONSTRUCTION         # 构造常数（与 dataset_sha256 互证）
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, DATASET)
    return {**record, "receipts_path": str(out)}


def render_markdown(grid: list[dict], gate4: dict) -> str:
    """网格表（人工可读档：全格×锚点列）+ 门④ 序对账摘要。grid 空不编 0。"""
    lines = ["| half_life | σ | π | salience@h | 锚点 | 年龄序 | access序 | poig序 |",
             "|---|---|---|---|---|---|---|---|"]
    for r in grid:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["half_life"], r["sigma"], r["pi"], r["salience@half_life"],
            "✓" if r["half_life_anchor_pass"] else "✗",
            "✓" if r["age_order_pass"] else "✗",
            "✓" if r["access_order_pass"] else "✗",
            "✓" if r["poignancy_order_pass"] else "✗"))
    lines.append("")
    lines.append("门④ demoted 序（生产）：%s" % " → ".join(gate4["demoted"]))
    lines.append("期望序（同口径现算）　：%s" % " → ".join(gate4["expected"]))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换（tools/eval.py:202-214 同款口径；tools 非 package、跨目录单源
    import 不成立，执行体以口径注释对账，改动必须同步；排序按 mtime）。"""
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
        description="记忆生态 · ④ 三因子 salience 敏感性网格 + 门④ 衰减序 eval"
                    "（M3-G3-3）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**网格**切片（门④ e2e 恒全量 8 条；缺省=None="
                         "全网格 %d 格——正式口径）"
                         % (len(GRID_HALF_LIVES) * len(GRID_SIGMAS) * len(GRID_PIS)))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-decay-sweep-"))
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
    print("④ decay-sweep · 网格 %d 格（构造 sha %s…）"
          % (c["grid_cells"], record["dataset_sha256"][:12]))
    print(render_markdown(record["grid"][:8], record["gate4"]))
    if len(record["grid"]) > 8:
        print("  …（全网格 %d 行见回执 grid 字段）" % len(record["grid"]))
    print("  网格序断言 %s ｜ half-life 回归 %s ｜ 门④ 衰减序 %s ｜ "
          "稳定序对 %s ｜ per-tier 对 %s"
          % ("✓" if c["grid_ordering_pass"] else "✗",
             "✓" if c["half_life_regression_pass"] else "✗",
             "✓" if c["gate4_decay_order_pass"] else "✗",
             "✓" if c["gate4_tie_stability_pass"] else "✗",
             "✓" if c["gate4_per_tier_pass"] else "✗"))
    print("  判据 %s（%s）" % ("PASS" if c["passed"] else "FAIL", c["version"]))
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
