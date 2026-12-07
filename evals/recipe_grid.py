#!/usr/bin/env python3
"""evals.recipe_grid —— ㉘ 网格 eval：配方 × 冻结任务 → 网格表（每配方自带数字）。

蓝图 §4 ㉘（行 665-672）目标「配方与 evals 联动（每配方自带数字）」+ §9 行 1083
「recipe 测试+``evals/recipe-grid`` → 网格表产出」。跑法（独立 eval 脚本，同
evals/freeze.py 的自足风格）::

    python evals/recipe_grid.py                     # 内置网格（GRID，参数轴消融）
    python evals/recipe_grid.py --recipes <目录|文件>  # 外部配方（*.yaml/*.yml）
    python evals/recipe_grid.py --out evals/receipts/recipe-grid  # 落 .json + .md

注记（挂账不虚报）：registry ㉘ 的 command 是 ``python tools/eval.py --suite
recipe-grid``——把 recipe-grid 登记进 ``evals.SUITES`` / tools/eval.py 属后继
接线批次（SUITES 的套件名要带任务名单，与本脚本的「配方为行」口径不同形），
在那之前该命令是「口径已挂、命令未通」，本脚本以 ``python evals/recipe_grid.py``
先行兑现「网格表产出」。

数据面：冻结数据集 evals.ENTRIES/TASKS（smoke-synth/1，dataset_sha256 进表
对账）——进程内种库 + ``fts_index.rebuild``，混合路径真跑 FTS 通道，不是降级
替身；条目不带 hit 账（hit_stats 空），显著性因子走 access=0 的中性值 1.0。

联动（「每配方自带数字」）：**内置网格每档配方都带 ``evals.metrics`` 声明
数字**（hit@1 / hit@3，取冻结数据集上的参考实测定格——词面基线全 1.0、
过滤演示档全 0.0；ms_median 是计时值不声明），出表时与实测逐项对账，表的
evals_check 列给 ok / drift(<键>) / -（外部配方无声明时）——声明漂移不许
静默，引擎改动让实测离开声明数字，表当场红，改配方文件才算数。

红线（同 tools/eval.py）：进程启动摘 MEMORY_ECOLOGY_* 根指针 + 临时 DSH_HOME；
沙盒建在临时目录、正常退出与 atexit 双保险清理。
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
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

import evals  # noqa: E402
from memory_ecology import fts_index, ledger, paths, recipe  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND")
RUN_BASE: Path | None = None

# ── 内置网格：参数轴逐轴消融（每档只动一轴，读表可归因）────────────────
# 全部写成配方 YAML 文本——网格跑一遍同时也是解析器的真实语料冒烟。
# 每档自带 evals.metrics（蓝图 ㉘「每配方自带数字」）：声明值 = 冻结数据集
# smoke-synth/1 上参考运行的实测定格；引擎/检索改动让实测漂移 → 表上
# evals_check 当场 drift，改声明必须走配方文件（不许静默跟跑）。

GRID: dict[str, str] = {
    "default": """
name: default
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: 基线档（引擎缺省参数面，全默认回退）
""",
    "scan-degraded": """
name: scan-degraded
backend: scan
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: 显式 scan 降级档（消融阶梯的 FTS-off 同款旗标）
""",
    "rrf-k30": """
name: rrf-k30
fusion: {rrf_k: 30}
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: RRF 平滑常数下探（排名头部权重更大）
""",
    "rrf-k120": """
name: rrf-k120
fusion: {rrf_k: 120}
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: RRF 平滑常数上探（通道间更拉平）
""",
    "sig-off": """
name: sig-off
fusion: {sig_weight: 0.0}
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: 显著性加权关闭（access 因子归零，纯排名融合）
""",
    "no-scan-join": """
name: no-scan-join
fusion: {scan_join_max: 0}
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: scan 通道退出融合（纯 FTS 排名，小库兜底关闭）
""",
    "limit-3": """
name: limit-3
limit: 3
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 1.0, hit@3: 1.0}
notes: 结果窗口收窄到 3（期望命中在第 1 位，窗口钳制不伤 hit@3；再窄才会伤）
""",
    "kinds-procedural": """
name: kinds-procedural
filters: {kinds: [procedural]}
evals:
  dataset: smoke-synth/1
  metrics: {hit@1: 0.0, hit@3: 0.0}
notes: 过滤代数演示——数据集全 semantic，声明全零且与实测对上（证明过滤器真的在筛）
""",
}


# ── 数据面 ───────────────────────────────────────────────────────────

def build_items() -> list[dict]:
    """冻结 ENTRIES → 检索条目形。**三形齐备**：fts_index._row 吃顶层
    id/kind/scope，混合映射吃 fm.id，scan 降级档吃 name（load_detail 行形）——
    各通道都不吃错列。"""
    items = []
    for e in evals.ENTRIES:
        kind = e.get("type", "semantic")
        items.append({
            "id": e["id"], "name": e["id"], "kind": kind, "type": kind,
            "scope": "global", "body": e["body"], "fm": {"id": e["id"]},
        })
    return items


def _check_declared_dataset(r: recipe.Recipe) -> None:
    """配方声明的 dataset 必须与本脚本的冻结数据集同版——声明数字是对着
    哪套题说的一直径不明，对账就无意义（坏值报错，不静默）。"""
    declared = (r.evals or {}).get("dataset")
    if declared is not None and declared != evals.DATASET_VERSION:
        raise recipe.RecipeError(
            "配方 %r：evals.dataset %r 与冻结数据集 %r 不符（声明数字换数据集"
            "即失效，须随 DATASET_VERSION 一起改）" % (r.name, declared,
                                                      evals.DATASET_VERSION))


def load_recipes(spec: str | None) -> list[recipe.Recipe]:
    """--recipes 值 → 配方表；None → 内置 GRID。目录收 *.yaml/*.yml（按文件名
    序，确定性），文件单收；一个文件一份配方，解析失败如实报 RecipeError。"""
    if spec is None:
        recipes = [recipe.Recipe.parse(text, source="GRID[%s]" % name)
                   for name, text in GRID.items()]
    else:
        p = Path(spec).expanduser()
        files = sorted([*p.glob("*.yaml"), *p.glob("*.yml")]) if p.is_dir() else [p]
        if not files:
            raise recipe.RecipeError("%s：没有可加载的配方（目录须含 *.yaml/*.yml）" % p)
        recipes = [recipe.Recipe.from_file(f) for f in files]
    for r in recipes:
        _check_declared_dataset(r)
    return recipes


# ── 网格跑法 ─────────────────────────────────────────────────────────

def evals_check(declared_metrics: dict | None, measured: dict) -> str:
    """声明数字 ↔ 实测数字对账：ok / drift(<键名>) / -（无声明）。无同名指标
    也算 drift（声明了却对不上账，不许静默放过）。"""
    if not declared_metrics:
        return "-"
    common = [k for k in declared_metrics if k in measured]
    if not common:
        return "drift(无同名指标)"
    bad = [k for k in common
           if round(float(declared_metrics[k]), 4) != round(float(measured[k]), 4)]
    return "ok" if not bad else "drift(%s)" % ",".join(bad)


def run_grid(recipes: list, tasks: list[dict], items: list[dict], conn,
             hit_stats: dict | None = None) -> list[dict]:
    """逐配方 × 逐任务跑一遍 → 网格行（保持配方传入序，确定性出表）。"""
    hit_stats = hit_stats or {}
    rows = []
    for r in recipes:
        per_task, mss, degraded, channels = [], [], 0, set()
        for t in tasks:
            t0 = time.perf_counter()
            hits, explain = r.run(items, t["query"], hit_stats=hit_stats, conn=conn)
            mss.append((time.perf_counter() - t0) * 1000.0)
            ids = [h["id"] for h in hits]
            rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
            per_task.append({"task": t["id"], "hit1": rank == 1,
                             "hitk": rank is not None and rank <= evals.HIT_K})
            degraded += 1 if explain["degraded"] else 0
            channels.update(explain["channels"])
        n = len(per_task)
        hit1 = sum(1 for x in per_task if x["hit1"])
        hitk = sum(1 for x in per_task if x["hitk"])
        measured = {
            "hit@1": round(hit1 / n, 4) if n else None,
            "hit@%d" % evals.HIT_K: round(hitk / n, 4) if n else None,
            "ms_median": round(statistics.median(mss), 3) if mss else None,
        }
        declared = (r.evals or {}).get("metrics")
        rows.append({
            "recipe": r.name,
            "backend": r.backend,
            "notes": r.notes,
            "queries": n,
            **measured,
            "degraded_runs": degraded,
            "channels": sorted(channels),
            "declared_evals": declared,
            "evals_check": evals_check(declared, measured),
            "tasks": per_task,
        })
    return rows


# ── 出表 ─────────────────────────────────────────────────────────────

def render_markdown(rows: list[dict]) -> str:
    """网格行 → markdown 表（人工可读档；数字列缺值记 '-'，不编 0）。"""
    head = ("| recipe | backend | queries | hit@1 | hit@%d | ms_median | "
            "degraded | declared | evals_check |" % evals.HIT_K)
    sep = "|---|---|---|---|---|---|---|---|---|"
    lines = [head, sep]
    for r in rows:
        def fmt(v):
            return "-" if v is None else ("%.4f" % v if isinstance(v, float) else str(v))

        def fmt_declared(d):
            if not d:
                return "-"
            return "/".join("%.1f" % float(d[k]) for k in sorted(d))

        lines.append("| %s | %s | %d | %s | %s | %s | %d | %s | %s |" % (
            r["recipe"], r["backend"], r["queries"], fmt(r["hit@1"]),
            fmt(r["hit@%d" % evals.HIT_K]), fmt(r["ms_median"]),
            r["degraded_runs"], fmt_declared(r["declared_evals"]),
            r["evals_check"]))
    return "\n".join(lines)


def render_json(rows: list[dict]) -> dict:
    """网格行 → 可机读档（口径元数据与表体同一对象，落盘即自证）。"""
    return {
        "eval": "recipe-grid",
        "glyph": "㉘",
        "schema": recipe.RECIPE_SCHEMA,
        "dataset": evals.DATASET_VERSION,
        "dataset_sha256": evals.dataset_sha256(),
        "hit_k": evals.HIT_K,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "rows": rows,
    }


# ── CLI ──────────────────────────────────────────────────────────────

def _setup_run_base() -> None:
    """进程级红线：摘宿主根指针 + 临时 RUN_BASE（同 tools/eval.py）。"""
    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-recipe-grid-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="记忆生态 · 配方网格 eval（蓝图 ㉘）")
    ap.add_argument("--recipes", default=None,
                    help="外部配方目录（*.yaml/*.yml）或单文件；缺省用内置网格 GRID")
    ap.add_argument("--out", default=None,
                    help="输出前缀：写 <out>.json + <out>.md（默认只打印不落盘）")
    ap.add_argument("--json", action="store_true", help="网格 JSON 同时打到 stdout")
    a = ap.parse_args()

    _setup_run_base()
    atexit.register(lambda: shutil.rmtree(RUN_BASE, ignore_errors=True))

    try:
        recipes = load_recipes(a.recipes)
    except recipe.RecipeError as exc:
        print("❌ %s" % exc, file=sys.stderr)
        return 2

    items = build_items()
    tmpdb = RUN_BASE / "eco.db"
    conn = ledger.open_rw(tmpdb)
    try:
        fts_index.rebuild(conn, items)   # 混合路径真跑 FTS 通道（见模块 docstring）
        rows = run_grid(recipes, evals.TASKS, items, conn)
    finally:
        conn.close()

    table = render_json(rows)
    print("recipe-grid · 数据集 %s（sha %s…）· %d 配方 × %d 题"
          % (evals.DATASET_VERSION, evals.dataset_sha256()[:12],
             len(recipes), len(evals.TASKS)))
    print(render_markdown(rows))
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(out.with_suffix(".json"),
                           json.dumps(table, ensure_ascii=False, indent=2))
        paths.write_atomic(out.with_suffix(".md"), render_markdown(rows) + "\n")
        print("  网格表 → %s.json / %s.md" % (out, out))
    if a.json:
        print(json.dumps(table, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
