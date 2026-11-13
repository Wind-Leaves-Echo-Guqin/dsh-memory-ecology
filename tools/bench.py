#!/usr/bin/env python3
"""bench —— 运行时性能基线（v3.4.1 升级前基线 · v3.4.2 交付物）。

对热点清单逐项建**可重复**的测量：tempfile 沙盒 + 合成数据（规模锚定仓库内
生产自述，见下方 SCALE 段）、先预热再多次迭代取中位数、输出每操作毫秒。
每轮优化后重跑同一口径即可对比。

红线（不碰生产数据——机制保证，不靠自觉）：
  1. 进程启动即摘掉 MEMORY_ECOLOGY_ROOT / MEMORY_ECOLOGY_CONFIG /
     MEMORY_ECOLOGY_SIM_BACKEND（同 run_tests.py ``child_env`` 的做法）；
  2. DSH_HOME 指进临时目录——即使哪里误调了无参 ``resolve_root()``，
     也读不到 ~/.dsh/memory-eco-root；
  3. 所有 cli_main / 子进程一律显式 ``--root`` 指向沙盒；
  4. 全部沙盒建在 RUN_BASE 临时目录下，正常退出与 atexit 双保险 rmtree。

用法：
    python tools/bench.py                          # 全量（约 2 分钟），表格
    python tools/bench.py --json                   # 机器可读：[{"target","ms","note"}]
    python tools/bench.py --only gate3,hit_stats   # 只跑名字含这些子串的 target
    python tools/bench.py --keep                   # 调试：保留沙盒并打印路径
    python tools/bench.py --variance 5             # 每 target 跑 5 轮，输出中位+全距
                                                    # （--json 行附 rounds/median/min/max/range；
                                                    #   单点失败行与成功行同形状：ms=median=min=max
                                                    #   =-1.0、range=0.0、rounds=配置轮数）

口径：
  · 规模锚点（生产自述，非猜测）：detail≈229-274 条、正文 ≤800 字符
    （CHANGELOG「生产 detail 229 篇」/ store.BODY_MAX）；声明圈典型 8 个；
    门① 候选上限 500、典型 100；hit 180 天保留且无自动 prune → 5k/50k/200k 三档。
  · 每个 target 先预热再计时：Windows Defender 对新建文件首读有 ~5ms/文件的
    冷扫描噪声（实测把 300 文件的第一跑抬高约 20 倍）——不预热会把环境噪声
    误判成热点。秒级大项的预热 = 一条 `stats` 只读命令把全部 detail/pending
    首读一遍（防御的是同一种冷扫描，比整个门跑一遍便宜一个量级）；沙盒文件
    一律由本进程写就（进程内新写文件的读不受冷扫描困扰，热点清单实测
    gate3 一轮 17.9s/134,851 次 read_text 即此口径）。
  · 对账计数挂在**第 1 个计时轮**上（monkeypatch 函数调用开销 ~0.1%，
    相对秒级测量可忽略）——省掉一整轮不计时的门跑来守 3 分钟总预算。
  · ms = statistics.median(迭代墙钟)，单位 ms/操作；随机数据固定种子（可重复）。
  · 对账计数（read_text / load_detail / PairIndex.best_match）用预热跑上的
    monkeypatch 计数，非 cProfile——同一口径、零测量开销。
  · ``--variance N``（默认 1=既有单轮口径逐字不变）：N>1 时每 target 完整跑
    N 轮（建议 ≥5，统计核见 tools/variance.py），ms = N 轮中位并附全距
    （max-min）——单轮中位仍受「这一轮赶上了什么毛刺」支配，多轮全距把
    离散度摆到台面上。总耗时按轮数等比放大（180s 预算指单轮）。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import importlib.util
import io
import json
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import (  # noqa: E402
    __version__, config, ledger, paths, retrieve, similarity, store)
from memory_ecology.cli import main as cli_main  # noqa: E402


def _load_variance():
    """spec 直载同目录 variance.py（--variance 的聚合层）：tools/ 不进 sys.path——
    目录前插会把未来落在 tools/ 的同名模块提到 stdlib/src 之前，静默劫持 bench
    及 spec 直载本模块的 test_bench_guardrail 的 import；锚定绝对路径两种加载
    形态（script 直跑 / spec 直载）同解。"""
    spec = importlib.util.spec_from_file_location(
        "eco_bench_variance", Path(__file__).resolve().parent / "variance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


variance = _load_variance()

# ── 合成规模锚点（改这里 = 换口径，基线不可比）────────────────────────

N_DETAIL = 300           # detail 条数（生产自述 229-274，取整档）
BODY_CHARS = 800         # 每条正文字符（store.BODY_MAX 上限档）
N_CIRCLES = 8            # 声明圈数
N_CANDIDATES = 100       # 门① 每轮候选（上限 500 的典型档）
N_HIT = 5000             # hit 表行数（典型档）
HIT_TIERS = (5_000, 50_000, 200_000)  # 账本增长曲线三档（180 天无 prune）
N_PENDING_FILES = 200    # 门① 归档段 pending 文件数
N_PENDING_LINES = 10     # 每 pending 文件候选行数
SEED = 20261110          # 固定随机种子（可重复）

ITERS_SLOW = 3           # 秒级 target 的计时迭代数（gate3 旗舰热点）
ITERS_G1SIM = 2          # 门① 相似度全对扫（单轮 ~20-25s，3 分钟总预算下取 2 轮中位）
ITERS_FAST = 5           # 毫秒级 target 的计时迭代数
ITERS_TIER = 3           # hit 大档（50k/200k）的计时迭代数（单查询 ~0.5s）
ITERS_MICRO = 3          # 微基准批次数（批内再循环 N 次折算单次）

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND")

RUN_BASE: Path | None = None
_READ_SB: "Sandbox | None" = None


# ── 沙盒与红线机制 ───────────────────────────────────────────────────

def _setup_run_base() -> None:
    """建总沙盒目录 + 摘掉宿主根指针（红线 1/2）。"""
    global RUN_BASE
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-bench-run-"))
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


class Sandbox:
    """临时沙盒数据根（init=True 时过一遍 `eco init` 自证建根）。"""

    def __init__(self, name: str, init: bool = True):
        if RUN_BASE is None:
            raise RuntimeError("先调用 _setup_run_base()")
        self.base = Path(tempfile.mkdtemp(prefix="%s-" % name, dir=RUN_BASE))
        self.root = self.base / "root"
        if init:
            with contextlib.redirect_stdout(io.StringIO()):
                cli_main(["--root", str(self.root), "init"])

    @property
    def detail(self) -> Path:
        return self.root / "memories" / "detail"

    @property
    def pending(self) -> Path:
        return self.root / "memories" / "pending"

    @property
    def user_candidates(self) -> Path:
        return self.root / "memories" / "user_candidates"

    @property
    def db(self) -> Path:
        return self.root / "eco.db"


def _child_env() -> dict:
    """子进程环境：run_tests.py child_env 同款（摘宿主根指针 + UTF-8 + src）。"""
    env = os.environ.copy()
    for key in _ENV_ROOT_KEYS:
        env.pop(key, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(REPO / "src")
    return env


# ── 计时与对账基建 ───────────────────────────────────────────────────

@contextlib.contextmanager
def counted(module, name: str, prefix: str | None = None):
    """monkeypatch 计数：块内 module.name 的调用次数（prefix 过滤首参路径）。

    用途 = 热点清单要求的「read_text / load_detail / ratio 调用对账」。
    只在预热跑上挂（计时跑零干扰），finally 保证还原。
    """
    orig = getattr(module, name)
    box = {"n": 0}

    def wrapper(*args, **kwargs):
        if prefix is None or (args and str(args[0]).startswith(prefix)):
            box["n"] += 1
        return orig(*args, **kwargs)

    setattr(module, name, wrapper)
    try:
        yield box
    finally:
        setattr(module, name, orig)


def median_ms(fn, iters: int, warmups: int = 1, between=None) -> float:
    """预热后迭代取中位墙钟（ms）。`between` 在每轮计时**外**做状态复位。"""
    for _ in range(warmups):
        fn()
    xs = []
    for _ in range(iters):
        t0 = time.perf_counter()
        fn()
        xs.append((time.perf_counter() - t0) * 1000.0)
        if between is not None:
            between()
    return statistics.median(xs)


def cli(sb: Sandbox, *argv) -> dict:
    """进程内跑一条 CLI 命令并解析单行 JSON（照 tests/test_core.py 的模式）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = cli_main(["--root", str(sb.root), *argv])
    lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
    if code != 0 or not lines:
        raise RuntimeError("命令失败 %r (exit=%s): %s"
                           % (argv, code, lines[-1] if lines else "<无输出>"))
    return json.loads(lines[-1])


def row(target: str, ms: float, note: str) -> dict:
    return {"target": target, "ms": round(ms, 3), "note": note}


# ── 合成数据 ─────────────────────────────────────────────────────────

_POOL = ("记忆", "目录", "会话", "检索", "配置", "插件", "沙盒", "候选", "条目",
         "整合", "配额", "蒸馏", "复核", "账本", "指纹", "归档", "命中", "预算",
         "圈层", "路由", "物化", "降级", "印证", "观察", "交叉", "稳定", "事实",
         "正文", "摘要", "注入")


def make_body(i: int, chars: int = BODY_CHARS) -> str:
    """确定性中文正文。条目 i 独享 12 词子集 → 不同条目相似度低（词面+改写双低），
    只有近似重复变体才过 MERGE_THRESHOLD——门① 的相似度扫描因此不短路。"""
    rng = random.Random(SEED + i)
    words = rng.sample(_POOL, 12) + ["条目%d" % i]
    parts: list[str] = []
    n = 0
    while n < chars:
        line = "%s：%s。" % (words[0], "、".join(rng.choice(words) for _ in range(16)))
        parts.append(line)
        n += len(line)
    return "".join(parts)[:chars]


def make_variant(i: int) -> str:
    """条目 i 正文的近似重复（尾段 ~12 字符改写）→ similarity ≥ MERGE_THRESHOLD。"""
    return make_body(i)[:-12] + "（复述变体%d）" % i


def _ago(days: float) -> str:
    return (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")


def _ago_date(days: float) -> str:
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")


def detail_fm(i: int, scope: str = "global", days_ago: float = 30.0) -> dict:
    """生产形态的 detail frontmatter（字段集对齐 gates.integrate 的写入，含 fp）。"""
    body = make_body(i)
    return {"id": "d-%04d" % i, "type": "semantic", "status": "active",
            "fate": "retained", "scope": scope,
            "created": _ago(days_ago), "first_seen": _ago_date(days_ago),
            "last_seen": _ago_date(days_ago), "last_verified": _ago_date(days_ago),
            "occurrences": "1", "session_count": "1", "sessions": "",
            "fp": store.candidate_fp(scope, body)[0], "source": "seed",
            "superseded_by": "", "superseded_reason": "", "superseded_at": ""}


def write_detail(sb: Sandbox, i: int, scope: str = "global",
                 days_ago: float = 30.0) -> None:
    """写一条 detail（frontmatter + ~800 字符正文；backdate 使门③ 判 strong）。"""
    paths.write_atomic(sb.detail / ("d-%04d" % i + ".md"),
                       store.dump_frontmatter(detail_fm(i, scope, days_ago),
                                              make_body(i)))


def seed_details(sb: Sandbox, n: int, scopes: list[str] | None = None) -> None:
    scopes = scopes or ["global"]
    for i in range(n):
        write_detail(sb, i, scope=scopes[i % len(scopes)])


def _hit_rows(n: int, start: int, distinct_ids: int):
    """hit 表合成行（生成器：200k 档不占内存）。ts 沿时间轴回溯，id 均布。"""
    base = datetime.now()
    for k in range(start, start + n):
        yield ((base - timedelta(seconds=k * 37)).isoformat(timespec="seconds"),
               "d-%04d" % (k % distinct_ids), "semantic", "检索词%d" % (k % 50))


def seed_hits(sb: Sandbox, n: int, distinct_ids: int = N_DETAIL,
              start: int = 0) -> None:
    conn = ledger.open_rw(sb.db)
    try:
        conn.executemany("INSERT INTO hit VALUES (?,?,?,?)",
                         _hit_rows(n, start, distinct_ids))
        conn.commit()
    finally:
        conn.close()


def seed_ledger_noise(sb: Sandbox, injects: int = 300, gates: int = 5) -> None:
    """注入账/门账的常态噪音行（health 的聚合面才有东西可算）。"""
    conn = ledger.open_rw(sb.db)
    try:
        conn.executemany(
            "INSERT INTO inject_event VALUES (?,?,?,?,?,?,?,?)",
            [(paths.now(), "s%d" % (k % 7), "eco-search", "search", 8, 640,
              "d-%04d,d-%04d" % (k % N_DETAIL, (k + 1) % N_DETAIL), 320)
             for k in range(injects)])
        for k in range(gates):
            ledger.gate_log(conn, "ADD", "d-%04d" % k, "seed")
            ledger.quota_log(conn, "idle", "", "", "seed")
            ledger.distill_log(conn, "idle", "", "seed")
            ledger.review_log(conn, "verify", "", "seed")
        conn.commit()
    finally:
        conn.close()


def seed_circles(sb: Sandbox, n: int = N_CIRCLES) -> None:
    cfg = {"global_budget_chars": 600,
           "circles": [{"id": "c%d" % k, "display_name": "圈%d" % k,
                        "budget_chars": 600, "catalog_limit": 20}
                       for k in range(1, n + 1)]}
    store.save_circles(sb.root, cfg)


def seed_pending_files(sb: Sandbox, texts: list[str], lines_per_file: int = 10,
                       scope: str | None = None) -> None:
    """候选行直接写 pending/ 文件（deposit 命名契约：cand-YYYYMMDD-<session>.md）。"""
    folder = sb.pending if scope is None else sb.pending / scope
    folder.mkdir(parents=True, exist_ok=True)
    day = paths.today().replace("-", "")
    for fi in range(0, len(texts), lines_per_file):
        chunk = texts[fi:fi + lines_per_file]
        f = folder / ("cand-%s-bench-%04d.md" % (day, fi // lines_per_file))
        paths.write_atomic(f, "".join("- [semantic] %s\n" % t for t in chunk))


def _read_sandbox() -> Sandbox:
    """circles / search / health 共用的读侧沙盒（建一次，随 RUN_BASE 清理）。"""
    global _READ_SB
    if _READ_SB is None:
        sb = Sandbox("read")
        seed_details(sb, N_DETAIL,
                     ["global"] + ["c%d" % k for k in range(1, N_CIRCLES + 1)])
        seed_circles(sb, N_CIRCLES)
        seed_hits(sb, N_HIT)
        seed_ledger_noise(sb)
        cli(sb, "materialize")   # 生产常态：物化视图在场（health/插件只读它）
        _READ_SB = sb
    return _READ_SB


# ── 热点 1：门③ 双重 O(N×M) 重读 ────────────────────────────────────

def bench_gate3() -> list[dict]:
    """每个强条目把全部 user_candidates 重读查重（gates.py:731→_candidate_exists），
    每个 observing 候选再 root.items() 全量重读 detail 查源活性
    （gates.py:767→_source_still_active）。

    口径照热点清单实测：300 detail 全部 strong（backdate 30 天 + 每条 ≥1 hit）
    + 5k hit，user_candidates 清空起点跑 `gate 3 --dry-run`。预热 = `stats`
    把 detail 首读一遍（防 Defender 冷扫描）；read_text 对账挂第 1 计时轮
    （参照 134,851）。**注（v3.4.2 后口径）**：① distill 已改单遍索引
    （cand_idx/_source_status_index，gates.py:729-735/943/995），134,851 次的
    O(N×M) 重读面已不存在；② 候选 write_atomic 已受 dry_run 保护
    （gates.py:799-805），预演不再净增候选文件。本数值保留作回归参照，
    与修复前基线**不可直接比**（量纲已变）。
    """
    sb = Sandbox("gate3")
    seed_details(sb, N_DETAIL, ["global"])
    seed_hits(sb, N_HIT)
    cli(sb, "stats")                                 # 预热：全量首读 detail
    xs: list[float] = []
    read_count = 0
    for i in range(ITERS_SLOW):
        cm = counted(paths, "read_text") if i == 0 else contextlib.nullcontext()
        with cm as box:
            t0 = time.perf_counter()
            cli(sb, "gate", "3", "--dry-run")
            xs.append((time.perf_counter() - t0) * 1000.0)
        if box is not None:
            read_count = box["n"]
        shutil.rmtree(sb.user_candidates, ignore_errors=True)
    ms = statistics.median(xs)
    return [row(
        "gate3_distill_quadratic_reread", ms,
        "%d detail×~800字符全strong（30天前+每条≥1 hit）+%d hit；`gate 3 --dry-run`"
        "（%d 轮中位——单轮 ~20s，守 3 分钟总预算）；user_candidates 清空起点，"
        "第 1 计时轮对账 read_text=%d（修复前热点 134,851 = 已修掉的 O(N×M) 重读，"
        "仅作量纲对照）；候选写入受 dry_run 保护（gates.py:799-805），"
        "每轮计时后清空重置（幂等兜底）"
        % (N_DETAIL, N_HIT, ITERS_SLOW, read_count))]


# ── 热点 2：门① 候选×条目 相似度全对扫 ──────────────────────────────

def bench_gate1_similarity() -> list[dict]:
    """门① 相似度判定：旧实现每候选拿它与同圈全部 active 条目逐对算
    similarity.ratio（gates.py:119-127）——O(候选×条目) 纯 Python 2-gram 余弦
    + 改写归一，无早退；v3.4.2 已改为 PairIndex（条目只准备一次，候选走倒排
    点积取 argmax，gates.py:84-101/146），对账单位相应换成 best_match。
    dry-run 零写入，各计时轮同态。"""
    sb = Sandbox("gate1-sim")
    seed_details(sb, N_DETAIL, ["global"])
    dup_n = N_CANDIDATES // 2
    texts = ([make_variant(i) for i in range(dup_n)]
             + [make_body(10_000 + i) for i in range(N_CANDIDATES - dup_n)])
    seed_pending_files(sb, texts)
    cli(sb, "stats")                                 # 预热：全量首读 detail+pending
    xs: list[float] = []
    match_count, res = 0, {}
    for i in range(ITERS_G1SIM):
        cm = (counted(similarity.PairIndex, "best_match")
              if i == 0 else contextlib.nullcontext())
        with cm as box:
            t0 = time.perf_counter()
            res = cli(sb, "gate", "1", "--dry-run")
            xs.append((time.perf_counter() - t0) * 1000.0)
        if box is not None:
            match_count = box["n"]
    ms = statistics.median(xs)
    return [row(
        "gate1_integrate_similarity_pairs", ms,
        "%d detail 全 global + pending/ 投 %d 候选（%d 近似重复/%d 新造）；"
        "`gate 1 --dry-run`（隔离计算成本，%d 轮中位——单轮 ~20s，守 3 分钟总预算）；"
        "第 1 计时轮对账 PairIndex.best_match=%d 次（每候选一次；旧逐对 "
        "similarity.ratio=候选×同圈条目 已由索引内联，公式不再成立）；"
        "门内 scanned=%s merged=%s new=%s"
        % (N_DETAIL, N_CANDIDATES, dup_n, N_CANDIDATES - dup_n, ITERS_G1SIM,
           match_count, res.get("scanned"), res.get("merged"), res.get("new")))]


# ── 热点 3：circles 每圈重读全部 detail ─────────────────────────────

def bench_circles() -> list[dict]:
    sb = _read_sandbox()
    with counted(store, "load_detail") as box:
        cli(sb, "circles")                           # 预热 + 计数
    ms = median_ms(lambda: cli(sb, "circles"), ITERS_FAST)
    # 对账计数（load_detail 实测次数）是**每轮实测值**：与 health 同一读侧沙盒
    # （_READ_SB 建一次），第 1 轮冷路径、第 2 轮起 scandir 签名缓存已热归零——
    # 轮间必变，只随跑打 stderr 不进 note（同 cli_startup/health 先例：note 必须
    # 逐轮逐字一致，variance.merge_rounds 的 note 断言前提，实测值进 note 会让
    # --variance N 在本 target 恒红）。
    print("  · circles 对账：load_detail=%d 次（修复判据 = 1）"
          % box["n"], file=sys.stderr, flush=True)
    return [row(
        "cmd_circles_perscope_full_reread", ms,
        "读侧沙盒（%d detail 分布 global+%d 圈 +%d 声明圈+%d hit）；`circles`；"
        "预热跑（=计数轮，冷路径）对账 load_detail 实测计数随跑打 stderr"
        "（1 次计数 + 每圈 catalog_payload 各重读一遍 root.items()，"
        "cli.py:332——修复判据 = 1）；端到端参照见 "
        "hit_stats@search_e2e（同沙盒同规模 search）"
        % (N_DETAIL, N_CIRCLES, N_CIRCLES, N_HIT))]


# ── 热点 4：hit 表全表 GROUP BY 的无界增长税 ─────────────────────────

def bench_hit_stats() -> list[dict]:
    rows: list[dict] = []
    sb = Sandbox("hit-stats", init=False)
    conn = ledger.open_rw(sb.db)
    try:
        seeded = 0
        for tier in HIT_TIERS:
            conn.executemany("INSERT INTO hit VALUES (?,?,?,?)",
                             _hit_rows(tier - seeded, seeded, N_DETAIL))
            conn.commit()
            seeded = tier
            ro = ledger.open_ro(sb.db)
            try:
                ms = median_ms(lambda: retrieve.hit_stats(ro),
                               ITERS_FAST if tier <= 5_000 else ITERS_TIER,
                               warmups=2)
            finally:
                ro.close()
            rows.append(row(
                # 裸名 = 典型档（N_HIT=5k）——对账口按 target 精确匹配热点名，
                # 其余档位（增长曲线）与端到端参照挂 @ 后缀，避免解析歧义。
                ("hit_stats_groupby_growth" if tier == N_HIT
                 else "hit_stats_groupby_growth@%dk" % (tier // 1000)), ms,
                "纯 sqlite 层，%d 行 hit 统计聚合（retrieve.hit_stats，retrieve.py:91-112；"
                "v3.4.2 起读 hit_agg 汇总表——ledger 触发器维护，老库首次写路径一次性回填，"
                "正常读不再触全表 GROUP BY；生产同 schema：ledger.open_rw 建 hit 表"
                "+ix_hit_id/ix_hit_ts）；id 基数 %d（对齐 detail 量级）；"
                "search/catalog/circles/materialize 每次都付"
                % (tier, N_DETAIL)))
    finally:
        conn.close()
    # 端到端对账：同规模读侧沙盒上的整条 search（含 hit_stats 聚合 + 命中落账）
    sb2 = _read_sandbox()
    ms = median_ms(lambda: cli(sb2, "search", "记忆"), ITERS_FAST)
    rows.append(row(
        "hit_stats_groupby_growth@search_e2e", ms,
        "端到端 `search`（读侧沙盒：%d detail+%d hit，含 hit_stats 聚合与命中落账）；"
        "命中>0 走完整写路径，每轮 +8 hit/+1 inject（%d 基数下可忽略）"
        % (N_DETAIL, N_HIT, N_HIT)))
    return rows


# ── 热点 5：CLI 子进程启动链 ─────────────────────────────────────────

def bench_cli_startup() -> list[dict]:
    """插件每次域操作都 spawn `python -m memory_ecology`；量 import 链 +
    runpy + version 自检读版本位文件的每次固定成本（快路径不做 root.open
    探针写删——report 只读 root 路径字符串）。"""
    sb = Sandbox("startup")
    env = _child_env()
    py = sys.executable

    def spawn(argv: list[str]) -> None:
        r = subprocess.run(argv, cwd=str(REPO), env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=120)
        if r.returncode != 0:
            raise RuntimeError("子进程失败 %r: %s"
                               % (argv, r.stderr.decode("utf-8", "replace")[:200]))

    full = [py, "-m", "memory_ecology", "--root", str(sb.root), "version"]
    import_only = [py, "-m", "memory_ecology", "--version"]
    bare = [py, "-c", "pass"]
    ms_full = median_ms(lambda: spawn(full), 8)
    ms_import = median_ms(lambda: spawn(import_only), 6)
    ms_bare = median_ms(lambda: spawn(bare), 6)
    # 裸解释器中位与 CLI 自身开销是**每轮实测值**，只随跑打 stderr 不进 note：
    # note 必须逐轮逐字一致（variance.merge_rounds 的 note 断言前提——每轮 ms
    # 是唯一的随机量；实测值进 note 会让 --variance N 在本 target 恒红）。
    print("  · cli_startup：裸解释器 `python -c pass` 中位 %.1f ms → "
          "CLI 自身开销 ≈ %.1f ms" % (ms_bare, ms_full - ms_bare),
          file=sys.stderr, flush=True)
    return [
        row("cli_startup_import_chain", ms_full,
            "子进程 `python -m memory_ecology --root <沙盒> version` 8 次取中位"
            "（runpy + import 链 + version 自检读版本位文件，--root 只指沙盒；"
            "快路径无 root.open 探针写删）；裸解释器 `python -c pass` 同法取中位"
            "作对照（实测值每轮只打 stderr，不进 note）；"
            "插件每次 search/load/catalog/circles 都要付（核心自述子进程预算 80ms）"),
        row("cli_startup_import_chain@import_only", ms_import,
            "`python -m memory_ecology --version` 6 次取中位——argparse 短路、"
            "不触任何数据根；即 cli.py:25-26 顶层 import gates/packs 等的 import 链观测点"),
    ]


# ── 热点 6：health 双读 detail ───────────────────────────────────────

def bench_health() -> list[dict]:
    sb = _read_sandbox()
    with counted(store, "load_detail") as box, \
            counted(paths, "read_text", prefix=str(sb.detail)) as rt:
        cli(sb, "health")                            # 预热 + 计数
    ms = median_ms(lambda: cli(sb, "health"), ITERS_FAST)
    # 对账计数（load_detail/read_text 实测次数）是**每轮实测值**：读侧沙盒进程内
    # 建一次（_READ_SB），第 1 轮冷路径 1/300、第 2 轮起缓存已热归零——轮间必变，
    # 只随跑打 stderr 不进 note（同 cli_startup 先例：note 必须逐轮逐字一致，
    # variance.merge_rounds 的 note 断言前提，实测值进 note 会让 --variance N
    # 在本 target 恒红）。
    print("  · health 对账：load_detail=%d 次、detail 文件 read_text=%d"
          "（修复判据 = 1 次 + 1×%d）" % (box["n"], rt["n"], N_DETAIL),
          file=sys.stderr, flush=True)
    return [row(
        "health_double_read_detail", ms,
        "读侧沙盒（%d detail+%d hit+注入/门账噪音+物化视图在场）；`health`；"
        "预热跑（=计数轮，冷路径）对账实测计数随跑打 stderr（修复判据 = "
        "load_detail 1 次 + detail 文件 read_text 1×%d）；计时轮走 "
        "_detail_snapshot 的 scandir 签名快照——GUI-G2 轮询口径：签名(名,大小,"
        "mtime_ns)一致零重读，实测校验 ~1ms/300 条；inject ids 聚合带 14 天 ts 水位"
        % (N_DETAIL, N_HIT, N_DETAIL))]


# ── 热点 7：逐条 fsync 原子写 ────────────────────────────────────────

def bench_write_atomic() -> list[dict]:
    sb = Sandbox("write-atomic", init=False)
    target = sb.base / "item.md"
    data = store.dump_frontmatter(detail_fm(0), make_body(0))
    per_batch = 100
    wa = paths.write_atomic

    def batch() -> None:
        for _ in range(per_batch):
            wa(target, data)

    ms = median_ms(batch, ITERS_MICRO) / per_batch
    return [row(
        "write_atomic_fsync_per_item", ms,
        "paths.write_atomic×%d/批 ×%d 批取中位折算单次（open+write+flush+"
        "os.replace，paths.py:308-353，内容 ~830 字符）；**v3.4.2 起单次成本"
        "不含 fsync**——持久化合批进 sync_writes 屏障（paths.py:266-305），"
        "与修复前基线（逐条 fsync ~0.45ms/条）不可直接比；门① 的 dup/merge/"
        "新建先进本轮写缓冲按条目合并、统一 flush 一次落盘"
        "（gates.py:106-110/224-230）" % (per_batch, ITERS_MICRO))]


# ── 热点 8：damage_reason 重复全文 splitlines ────────────────────────

def bench_damage_reason() -> list[dict]:
    text = store.dump_frontmatter(detail_fm(0), make_body(0))
    per_batch = 10_000
    dr = store.damage_reason

    def batch() -> None:
        for _ in range(per_batch):
            dr(text)

    ms = median_ms(batch, ITERS_MICRO) / per_batch
    return [row(
        "damage_reason_repeated_splitlines", ms,
        "store.damage_reason×1e4/批 ×%d 批（合法 detail 全文 ~830 字符，走全部检查"
        "含 4 键多块检测的逐键 splitlines，store.py:192-197）；load_detail 每文件调一次"
        "（store.py:259）——乘在热点 1/3/6 每次重读上的固定税" % ITERS_MICRO)]


# ── 热点 9：门① 归档段 pending 三读 ─────────────────────────────────

def bench_gate1_pending() -> list[dict]:
    """iter_candidates 消费一遍、unconsumed_in_file 判「消费完没有」再读一遍、
    判定后 H3 防回退第三遍读（gates.py:88 / 205-211 / 219-225）。

    **必须非 dry-run**：归档段整段在 `if archive and not dry_run` 里
    （gates.py:201），dry-run 下三读根本不执行。为隔离出纯重读成本：
    candidate 表预置全部行指纹 → 每行走 dup 分支（零相似度计算、零 detail
    写入），文件每轮被消费改名，计时轮之间重种 pending（+ 预读一遍付掉
    Defender 冷扫描）。

    实测补记（200 文件×10 行 = 2000 行 > 门① limit 500）：主循环在 500 行上限
    提前 break（gates.py:89-91）→ iter_candidates 只读前 51 个文件；且 H3 的
    第三读打在已被 mark_consumed 改名的原路径上（读失败落空）。实测组合
    = 前 51 文件 3 读 + 其余 149 文件 2 读，见 note。
    """
    sb = Sandbox("gate1-pending")
    texts = [make_body(20_000 + i) for i in range(N_PENDING_FILES * N_PENDING_LINES)]
    conn = ledger.open_rw(sb.db)
    try:
        conn.executemany(
            "INSERT OR IGNORE INTO candidate VALUES (?,?,?,?,?,?,?)",
            [(store.candidate_fp("global", t)[0], "seed-%05d" % k, "semantic",
              "global", t, "bench", paths.now()) for k, t in enumerate(texts)])
        conn.commit()
    finally:
        conn.close()

    def reseed() -> None:
        shutil.rmtree(sb.pending, ignore_errors=True)
        seed_pending_files(sb, texts)

    def warm_read() -> None:
        for f in sorted(sb.pending.rglob("*.md")):
            paths.read_text(f)

    reseed()
    with counted(paths, "read_text", prefix=str(sb.pending)) as box:
        res = cli(sb, "gate", "1")                   # 预热 + 计数
    reseed()
    warm_read()
    ms = median_ms(lambda: cli(sb, "gate", "1"), ITERS_FAST,
                   between=lambda: (reseed(), warm_read()))
    return [row(
        "gate1_pending_triple_reread", ms,
        "pending/ %d 文件×%d 行（指纹预置 candidate 表→全走 dup，隔离重读成本）；"
        "非 dry `gate 1`（dry-run 跳过归档段，gates.py:201）；预热跑对账 pending "
        "read_text=%d——实测形态：iter_candidates 在 500 行上限处提前 break"
        "（gates.py:89-91，%d 文件×%d 行 >500），前 %d 文件 3 读 + 其余 2 读"
        "（H3 第三读读的是已被改名消费的原路径，落空）；修复判据 = 只读在场上限内的文件"
        % (N_PENDING_FILES, N_PENDING_LINES, box["n"], N_PENDING_FILES,
           N_PENDING_LINES, min(N_PENDING_FILES, 500 // N_PENDING_LINES + 1)))]


# ── 热点 10：目录载荷逐行 parse_ts ───────────────────────────────────

def bench_parse_ts() -> list[dict]:
    ts = paths.now()
    per_batch = 10_000
    pt = paths.parse_ts

    def batch() -> None:
        for _ in range(per_batch):
            pt(ts)

    ms = median_ms(batch, ITERS_MICRO) / per_batch
    return [row(
        "catalog_payload_parse_ts_per_row", ms,
        "paths.parse_ts×1e4/批 ×%d 批（paths.now() 形态、首格式命中；最坏 4 次 "
        "strptime 尝试，paths.py:64-75）；catalog_payload 每行 _sort 调 "
        "_neg_time→parse_ts（retrieve.py:264-265），circles/materialize 场景 = "
        "行数×圈数 重复解析同一批时间串" % ITERS_MICRO)]


# ── 热点 11：config.get 每调用重解析 TOML ────────────────────────────
# （v3.4.2 已修：_TOML_CACHE 按 (mtime_ns,size) 缓存解析结果，config.py:97-143
#   ——本基准实测的是缓存命中路径，作回归参照，不再复现旧热点量纲。）

def bench_config() -> list[dict]:
    per_batch = 1_000
    present = Sandbox("config-toml", init=False)
    toml = present.root / "configs" / "eco.toml"
    toml.parent.mkdir(parents=True, exist_ok=True)
    toml.write_text("[gate]\ngate_stale_days = 30\n\n[quota]\nmemory_quota = 3000\n",
                    encoding="utf-8")
    missing = Sandbox("config-empty", init=False)
    get = config.get

    def batch(root: Path) -> None:
        for _ in range(per_batch):
            get(root, "BODY_MAX", config.BODY_MAX)

    ms_present = median_ms(lambda: batch(present.root), ITERS_MICRO) / per_batch
    ms_missing = median_ms(lambda: batch(missing.root), ITERS_MICRO) / per_batch
    return [
        row("config_toml_reparse_per_call", ms_present,
            "config.get×1e3/批 ×%d 批；<root>/configs/eco.toml 存在——**v3.4.2 起"
            "带进程内 (mtime_ns,size) 解析缓存（config.py:97-143）**：批内除首次"
            "重解析外全部命中，单次只花一次 stat + dict 查（旧「每次 tomllib "
            "全量重解析」量纲已不成立，不可与旧基线直接比）" % ITERS_MICRO),
        row("config_toml_reparse_per_call@no_toml", ms_missing,
            "同上但 eco.toml 缺失（fail-open：每次 stat 落空 + 默认表全量拷贝；"
            "缺失/损坏不缓存——config.py:112-119，改好配置立即生效）"),
    ]


# ── 热点 12：ledger.log 每行 PRAGMA ──────────────────────────────────

def bench_ledger_log() -> list[dict]:
    sb = Sandbox("ledger-log", init=False)
    conn = ledger.open_rw(sb.db)
    try:
        per_batch = 1_000
        log = ledger.log

        def batch() -> None:
            for k in range(per_batch):
                log(conn, "inject_event", {
                    "ts": paths.now(), "session": "s%d" % (k % 7),
                    "source": "eco-search", "form": "search", "items": 8,
                    "chars": 640, "ids": "d-%04d,d-%04d" % (k % 300, (k + 1) % 300),
                    "tokens": 320})

        ms = median_ms(batch, ITERS_MICRO) / per_batch
        conn.rollback()   # 批内不 commit（生产门① 也是批末一次 commit）
        return [row(
            "ledger_log_pragma_per_row", ms,
            "ledger.log×1e3/批 ×%d 批写入 inject_event；v3.4.2 起按 (连接,表,行键集)"
            "缓存列名+INSERT 串+取值器（ledger._LOG_PLAN/log，PRAGMA 每连接每表一次，"
            "行内零现拼）——修复前每行先 PRAGMA table_info 查列名，门① 500 候选轮 "
            "≈500+ 次；批末一次 commit 不计入（同生产批量口径）" % ITERS_MICRO)]
    finally:
        conn.close()


# ── 装配与输出 ───────────────────────────────────────────────────────

TARGETS = [
    ("gate3_distill_quadratic_reread", bench_gate3),
    ("gate1_integrate_similarity_pairs", bench_gate1_similarity),
    ("cmd_circles_perscope_full_reread", bench_circles),
    ("hit_stats_groupby_growth", bench_hit_stats),
    ("cli_startup_import_chain", bench_cli_startup),
    ("health_double_read_detail", bench_health),
    ("write_atomic_fsync_per_item", bench_write_atomic),
    ("damage_reason_repeated_splitlines", bench_damage_reason),
    ("gate1_pending_triple_reread", bench_gate1_pending),
    ("catalog_payload_parse_ts_per_row", bench_parse_ts),
    ("config_toml_reparse_per_call", bench_config),
    ("ledger_log_pragma_per_row", bench_ledger_log),
]


def _print_table(rows: list[dict], elapsed: float, rounds: int = 1) -> None:
    width = max([len(r["target"]) for r in rows] + [6]) + 2
    print("记忆生态 v%s · 运行时性能基线（tools/bench.py）" % __version__)
    print("Python %s · %s · %s" % (platform.python_version(),
                                   platform.platform(), paths.now()))
    if rounds > 1:
        print("口径：tempfile 沙盒合成数据（规模见各 note）；%d 轮取中位数+全距"
              "（统计核 tools/variance.py）；单位 ms/操作；绝不触碰生产根"
              % rounds)
        print("=" * 100)
        print("%s%s%s  %s" % ("target".ljust(width), "median".rjust(12),
                              "range".rjust(10), "note"))
        print("-" * 100)
        for r in rows:
            if "median" not in r:
                # 单轮形状的行（无 median 键，如调试直调本函数塞进来的失败行）
                # 回退单轮格式打 ms 列、range 列留白——主路径的失败行已由 main
                # except 补齐 median/range，这里兜底保证行形状不再能炸掉整份表。
                print("%s%s%s  %s" % (r["target"].ljust(width),
                                      "%.3f".rjust(12) % r["ms"], " ".rjust(10),
                                      r["note"]))
                continue
            print("%s%s%s  %s" % (r["target"].ljust(width),
                                  "%.3f".rjust(12) % r["median"],
                                  "%.3f".rjust(10) % r["range"], r["note"]))
        print("-" * 100)
        print("总耗时 %.1fs（单轮预算 180s × %d 轮）· %d 项"
              % (elapsed, rounds, len(rows)))
        return
    print("口径：tempfile 沙盒合成数据（规模见各 note）；先预热后计时取中位数；"
          "单位 ms/操作；绝不触碰生产根")
    print("=" * 100)
    print("%s%s  %s" % ("target".ljust(width), "ms/op".rjust(12), "note"))
    print("-" * 100)
    for r in rows:
        print("%s%s  %s" % (r["target"].ljust(width),
                            "%.3f" % r["ms"], r["note"]))
    print("-" * 100)
    print("总耗时 %.1fs（预算 180s）· %d 项" % (elapsed, len(rows)))


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - 管道/pythonw 下可能没有 reconfigure
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · 运行时性能基线（沙盒合成数据，绝不碰生产根）")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON 数组")
    ap.add_argument("--only", default="",
                    help="只跑名字含这些子串的 target（逗号分隔）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径")
    ap.add_argument("--variance", type=int, default=1, metavar="N",
                    help="每 target 完整跑 N 轮（建议 ≥5），输出中位+全距"
                         "（统计核 tools/variance.py）；默认 1=既有单轮口径不变")
    args = ap.parse_args(argv)
    if args.variance < 1:
        ap.error("--variance 需 ≥1（默认 1=既有单轮口径）")

    _setup_run_base()
    t0 = time.perf_counter()
    rows: list[dict] = []
    for name, fn in TARGETS:
        if args.only and not any(s and s in name for s in args.only.split(",")):
            continue
        t1 = time.perf_counter()
        print("▶ %s " % name, file=sys.stderr, flush=True, end="")
        try:
            if args.variance > 1:
                rounds: list[list[dict]] = []
                for k in range(args.variance):
                    print("… 第 %d/%d 轮" % (k + 1, args.variance),
                          file=sys.stderr, flush=True, end=" ")
                    rounds.append(fn())
                rows.extend(variance.merge_rounds(rounds))
            else:
                rows.extend(fn())
        except Exception as exc:  # noqa: BLE001 - 单点失败不让整份基线缺失
            fail = row(name, -1.0,
                       "执行失败：%s: %s" % (type(exc).__name__, str(exc)[:300]))
            if args.variance > 1:
                # variance 口径的成功行由 merge_rounds 附 rounds/median/min/max/range，
                # 人读表与 --json 消费方在该口径读同形状——失败行补齐全键：测量键
                # （ms/median/min/max）全取失败标记 -1.0（无成功轮可计量，min/max
                # 不虚构测量值，max-min=0.0 与 range 自洽），range=0.0，rounds=配置
                # 轮数如实回显。缺键先是 _print_table 读 median 即 KeyError，单点
                # 失败反把整份报告连同其余 target 的测量全弃掉；median/range 补了
                # 而 rounds/min/max 不补，--json 第三方按 docstring 形状读失败行
                # 仍 KeyError——同根残余一并堵死（与上方不变量注释直接矛盾）。
                fail["rounds"] = args.variance
                fail["median"] = fail["ms"]
                fail["min"] = fail["ms"]
                fail["max"] = fail["ms"]
                fail["range"] = 0.0
            rows.append(fail)
            traceback.print_exc(file=sys.stderr)
        print("%.1fs" % (time.perf_counter() - t1), file=sys.stderr, flush=True)
    elapsed = time.perf_counter() - t0

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        _print_table(rows, elapsed, rounds=args.variance)
    if args.keep:
        atexit.unregister(_cleanup_run_base)
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    else:
        _cleanup_run_base()
    return 0 if all(r["ms"] >= 0 for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
