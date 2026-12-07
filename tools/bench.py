#!/usr/bin/env python3
"""bench —— 运行时性能基线（v3.4.1 升级前基线 · v3.4.2 交付物）。

对热点清单逐项建**可重复**的测量：tempfile 沙盒 + 合成数据（规模锚定仓库内
生产自述，见下方 SCALE 段）、先预热再多次迭代取中位数、输出每操作毫秒。
每轮优化后重跑同一口径即可对比。

红线（不碰生产数据——机制保证，不靠自觉）：
  1. 进程启动即摘掉 MEMORY_ECOLOGY_ROOT / MEMORY_ECOLOGY_CONFIG /
     MEMORY_ECOLOGY_SIM_BACKEND / MEMORY_ECOLOGY_SEARCH_BACKEND
     （同 run_tests.py ``child_env`` 的做法；第 4 个是 v3.5.0 检索后端旗标，
     宿主若设 scan 会让 read_latency 系 target 静默测成降级档）；
  2. DSH_HOME 指进临时目录——即使哪里误调了无参 ``resolve_root()``，
     也读不到 ~/.dsh/memory-eco-root；
  3. 所有 cli_main / 子进程一律显式 ``--root`` 指向沙盒；
  4. 全部沙盒建在 RUN_BASE 临时目录下，正常退出与 atexit 双保险 rmtree。

用法：
    python tools/bench.py                          # 全量（旧 12 项约 2 分钟
                                                    # + M1-G4-3 规模块约 6-8 分钟），表格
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
    M1-G4-3 规模块锚点（上限表参照系，见各 target note）：FTS 摄取 279k 条
    （ai-memory 实测 278,946 items 取整档）、延迟矩阵 5k/50k/500k/1M 四档、
    向量档 50k 条分区（registry ②㉒㉓ 口径）。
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
  · 行注协议（裁决 2026-11-15 A 方案；评审必改 S_eff=73 起单源化）：行注受
    蓝图全局硬约束冻结（「既有 12 项 TARGETS 名单与 note 逐字不变」）；内嵌
    实测值的行注按 NOTE_VALUE_SLOTS 值槽模板归一比对——登记表**只活在
    tools/variance.py**（护栏测试与 merge_rounds 轮间口径同源取用，两处不各
    养一份），两档语义：「每跑必变」（cli_startup 的裸解释器中位/开销，
    bench_cli_startup 注——单跑对基线就归一）与「轮内确定、仅 --variance
    轮间漂」（health 对账计数，bench_health 注——护栏对基线仍逐字，仅轮间
    通配）；槽位须命中带符号合法数值形态（%.1f，可负——负载下双独立中位可
    真实倒置出负开销）、其余文本逐字，跨次/跨轮实测漂移不红、口径文本漂移
    照红；数值真实性由行 ms 的 2× 护栏与槽位形态合法性双守
    （tests/test_bench_guardrail.py）。
  · ``--variance N``（默认 1=既有单轮口径逐字不变）：N>1 时每 target 完整跑
    N 轮（建议 ≥5，统计核见 tools/variance.py），ms = N 轮中位并附全距
    （max-min）——单轮中位仍受「这一轮赶上了什么毛刺」支配，多轮全距把
    离散度摆到台面上。总耗时按轮数等比放大（180s 预算指单轮）。进程内缓存
    型靶（vec 回填/warm p50，见 _FRESH_ROUND 注）逐轮绕过缓存重测——否则
    第 2..N 轮复用第 1 轮读数，输出 range=0.0，把「只测一轮」谎报成
    「N 轮完美复现」（评审必改实锤）。
  · 护栏消费方注意（评审必改 2026-11-27 第二/三轮，判据实现在
    tests/test_bench_guardrail.py）：fts_query@*_warm 四行及读侧轮换红族
    （hybrid_query@50k×{cold,warm}、hit_stats_groupby_growth 族、
    vec_query@50k_partitioned、health_double_read_detail——全集见
    LOAD_SENSITIVE_ROWS，逐行翻转凭证随名单登记）是**负载敏感行**——
    同命令多窗 1-3 绿 : 1-3 红的窗级翻转（翻转单位=窗口整段；负载窗
    50k/1M_warm 中位持续 ~2.2× 而同窗纯 CPU 标定靶仅 1.18-1.27×，非等比=
    ⑪⑥「持续性 I/O 环境态」签名；三态 probe 同窗 0.127/0.138/0.141 证
    代码无罪）。护栏侧按「首跑红→3 跑中位确认」收口（
    LOAD_SENSITIVE_ROWS/median_confirm_rows）+ 中位仍红时窗口诊断打印
    （报告面不放行）——单跑本工具拿到的该族单轮值不构成回归结论，复跑
    取中位再判。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import importlib.util
import io
import json
import math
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

# ── M1-G4-3 规模块锚点（registry ②㉒㉓ 命令钉的 target 名单，见各 note）──

FTS_INGEST_N = 279_000   # fts_ingest@279k：ai-memory 实测 278,946 items 取整档
WP_ROWS = 5_000          # write_pipeline_endtoend_{durable,buffered}@5k 行数
WP_TEXT_CHARS = 160      # 候选正文字符（deposit 按 BODY_MAX=800 截断的上限档内）
WP_ITERS = 3             # 写入管线的计时批次数（durable 单批 ~3-4s，守总预算）
SCALE_TIERS = (5_000, 50_000, 500_000, 1_000_000)   # 延迟矩阵四档（registry ㉒）
SCALE_TIER_NAMES = {5_000: "5k", 50_000: "50k", 500_000: "500k", 1_000_000: "1M"}
SCALE_TAG_HITS = 40      # 每主题标签的命中条数（有界——事实型查询选择性，见
                         # _scale_body 的口径注）
SCALE_BODY_CHARS = 160   # 规模块语料正文字符（800 字符生产档在 1M 行 = 800MB 内存
                         # 与 ~6 分钟建库，矩阵档取 160——口径注在各 note）
SCALE_WARM_ROUNDS = 20   # 延迟矩阵 warm 计时轮数（×6 查询 = 120 样本取 p50）
VEC_ITEMS = 50_000       # 向量档条数（registry ②「50k 分区档」）
VEC_DIM = 384            # 伪嵌入维度（对齐 384 维小模型的生产形态）
VEC_K = 10               # KNN 取近邻数
VEC_QUERY_ROUNDS = 15    # vec_query warm 计时查询数

ITERS_SLOW = 3           # 秒级 target 的计时迭代数（gate3 旗舰热点）
ITERS_G1SIM = 2          # 门① 相似度全对扫（单轮 ~20-25s，3 分钟总预算下取 2 轮中位）
ITERS_FAST = 5           # 毫秒级 target 的计时迭代数
ITERS_TIER = 3           # hit 大档（50k/200k）的计时迭代数（单查询 ~0.5s）
ITERS_MICRO = 3          # 微基准批次数（批内再循环 N 次折算单次）

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")   # 根指针（2026-12-07 评审必改：
                                             # paths.resolve_root 自 2026-12-06
                                             # 也认插件侧 ECO_HOME 且优先于
                                             # 配置文件——名单漏摘 = 宿主 env
                                             # 仍可改判据根；7 键与
                                             # quickstart_check 同款）+ v3.5.0
                                             # 检索面旗标（TOKENIZER/MODELS
                                             # 读取面已存在而消费方未接线——
                                             # 接线当天会复刻「宿主 env 改行为、
                                             # 账无标注」失败类，预摘净；同
                                             # eval/ablation）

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
    # （_READ_SB 建一次），但 `circles` 预热跑每轮都重新加载一次（修复判据 = 1），
    # 轮间逐字稳定——--variance 2 实测可照常聚合（不同于 health 靠 scandir 签名
    # 缓存把第 2 轮起计数归零）。note 文本受蓝图全局硬约束逐字冻结（「既有 12 项
    # TARGETS 名单与 note 逐字不变」，docs/超越SOTA蓝图-v3.5.0-设计.md §5.1，
    # 0da869e 冻结）——实测值内嵌 note 是 v3.4.2 交付口径，M0 不得改写；实测
    # 计数另随跑打 stderr 留打点（输出语义变化登记见 CHANGELOG 未发布节）。
    print("  · circles 对账：load_detail=%d 次（修复判据 = 1）"
          % box["n"], file=sys.stderr, flush=True)
    return [row(
        "cmd_circles_perscope_full_reread", ms,
        "读侧沙盒（%d detail 分布 global+%d 圈 +%d 声明圈+%d hit）；`circles`；"
        "预热跑对账 load_detail=%d 次（1 次计数 + 每圈 catalog_payload 各重读一遍 "
        "root.items()，cli.py:332——修复判据 = 1）；端到端参照见 "
        "hit_stats@search_e2e（同沙盒同规模 search）"
        % (N_DETAIL, N_CIRCLES, N_CIRCLES, N_HIT, box["n"]))]


# ── catalog 掩码面两盲区靶（2026-11-19 评审必改追加）────────────────────
#
# cmd_circles 破线评审同时点名：materialize 与 inject._universe 排序面与
# circles 同款逐圈 catalog_payload 成本，但无专属 bench 靶 = 2× 护栏盲区。
# 同批两动作：① 代码面收敛（retrieve.catalog_payload 只对出 wire 行掩；
# inject._universe 排序面改走 catalog_rank 免掩）② 补靶扩基线（护栏按行
# 自动覆盖，tests/test_bench_guardrail.py T-Coverage 钉「新靶必须同步补基线
# 行」）。两靶共用 _read_sandbox（与 circles/search/health 同沙盒同规模，
# 跨靶可比）。

def bench_materialize() -> list[dict]:
    sb = _read_sandbox()
    ms = median_ms(lambda: cli(sb, "materialize"), ITERS_FAST)
    return [row(
        "cmd_materialize_perscope_rebuild", ms,
        "读侧沙盒（同 circles：%d detail 分布 global+%d 圈 +%d 声明圈+%d hit）；"
        "`materialize`（全部圈物化视图逐圈重建重写 .eco/catalog/*.json）；"
        "catalog 掩码面盲区靶一（2026-11-19 评审必改：materialize 与 circles "
        "同款逐圈 catalog_payload 成本、此前无专属 bench 靶）"
        % (N_DETAIL, N_CIRCLES, N_CIRCLES, N_HIT))]


def bench_inject_universe() -> list[dict]:
    sb = _read_sandbox()
    ms = median_ms(lambda: cli(sb, "inject", "--no-log"), ITERS_FAST)
    return [row(
        "inject_universe_catalog_sort", ms,
        "读侧沙盒（同 circles）；`inject --no-log`（无 query=目录排序面 "
        "inject._universe，取数原语 retrieve.catalog_rank——排序只认 hits/时间"
        "不认掩码，行文在披露段统一掩码；此前借 catalog_payload 取序全量掩码"
        "成本白付，2026-11-19 评审必改补靶）；端到端参照见 "
        "hit_stats@search_e2e（同沙盒同规模 search）")]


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
    # 裸解释器中位与 CLI 自身开销是**每轮实测值**，轮间必变（--variance N>1 下
    # 由 variance.merge_rounds 按 NOTE_VALUE_SLOTS「每跑必变」档值槽归一通配
    # ——固定文本段漂移仍宁停不凑；单源 tools/variance.py）。note 文本受蓝图
    # 全局硬约束逐字冻结（「既有 12 项 TARGETS 名单与 note 逐字不变」，
    # docs/超越SOTA蓝图-v3.5.0-设计.md §5.1，0da869e 冻结）——实测值内嵌 note
    # 是 v3.4.2 交付口径，M0 不得改写；实测值另随跑打 stderr 留打点（逐轮可
    # 归因，输出语义变化登记见 CHANGELOG 未发布节）。
    print("  · cli_startup：裸解释器 `python -c pass` 中位 %.1f ms → "
          "CLI 自身开销 ≈ %.1f ms" % (ms_bare, ms_full - ms_bare),
          file=sys.stderr, flush=True)
    return [
        row("cli_startup_import_chain", ms_full,
            "子进程 `python -m memory_ecology --root <沙盒> version` 8 次取中位"
            "（runpy + import 链 + version 自检读版本位文件，--root 只指沙盒；"
            "快路径无 root.open 探针写删）；"
            "裸解释器 `python -c pass` 中位 %.1f ms → CLI 自身开销 ≈ %.1f ms；"
            "插件每次 search/load/catalog/circles 都要付（核心自述子进程预算 80ms）"
            % (ms_bare, ms_full - ms_bare)),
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
    # 建一次（_READ_SB），第 1 轮冷路径 1/300、第 2 轮起 scandir 签名缓存已热
    # 归零——单跑内逐字确定（护栏对基线仍逐字钉死）、仅 --variance 轮间漂，
    # merge_rounds 按 NOTE_VALUE_SLOTS「轮内确定」档值槽归一通配（固定文本段
    # 漂移仍宁停不凑；单源 tools/variance.py——此前逐字断言使全靶 --variance
    # N>1 结构性 exit 1，评审必改 S_eff=73）。note 文本受蓝图全局硬约束
    # 逐字冻结（「既有 12 项 TARGETS 名单与 note 逐字不变」，docs/超越SOTA蓝图-
    # v3.5.0-设计.md §5.1，0da869e 冻结）——实测值内嵌 note 是 v3.4.2 交付口径，
    # M0 不得改写；实测计数另随跑打 stderr 留打点（输出语义变化登记见 CHANGELOG
    # 未发布节）。
    print("  · health 对账：load_detail=%d 次、detail 文件 read_text=%d"
          "（修复判据 = 1 次 + 1×%d）" % (box["n"], rt["n"], N_DETAIL),
          file=sys.stderr, flush=True)
    return [row(
        "health_double_read_detail", ms,
        "读侧沙盒（%d detail+%d hit+注入/门账噪音+物化视图在场）；`health`；"
        "预热跑（=计数轮，冷路径）对账 load_detail=%d 次、detail 文件 "
        "read_text=%d（修复判据 = 1 次 + 1×%d）；计时轮走 _detail_snapshot 的 "
        "scandir 签名快照——GUI-G2 轮询口径：签名(名,大小,mtime_ns)一致零重读，"
        "实测校验 ~1ms/300 条；inject ids 聚合带 14 天 ts 水位"
        % (N_DETAIL, N_HIT, box["n"], rt["n"], N_DETAIL))]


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


# ── 规模块：FTS 摄取 / 向量档 / 写入管线 / 延迟矩阵 / 规模斜率（M1-G4-3）──
#
# registry ②㉑㉒㉓ 四行 A 级数字的生产路径（evals/registry.json dims.command 钉死
# --only 名单）。与旧 12 项热点靶的分工：旧靶测「单点函数的每操作成本」，本块测
# 「上限表口径的端到端量纲」——靶粒度从函数升到管线，规模从数百条升到 1M。

# 主题标签字母表（有界命中的关键，先读这个）：
#   语料每条挂一个 2 字中文标签，每 ~SCALE_TAG_HITS 条共享一个标签 → 任一标签查询
#   的命中数**不随语料规模增长**（事实型查询的选择性守恒——语料多样性增长而非重复
#   增长，与上限表参照系 ai-memory 12ms / beads 12.5ms@10k 的口径同源）。
#   字符取 U+4E00.. 的已赋值区段且整体落在 retrieve.terms 的 [\u4e00-\u9fff] 词法
#   区间内——实测越界（>U+9FFF）会让查询分词产出空 → MATCH 空集 → 静默零命中
#   （fts_index.search 对 sqlite3.Error 静默返 []，假绿不自知），每次建库都有
#   命中数自证（见 _scale_sandbox）兜底。
_SCALE_TAG_BASE = 0x4E00
_SCALE_TAG_SPAN = 500    # 第二字符偏移上限（首字符 × 500 = 25k 个标签 ≥ 1M/40）


def _scale_tag(k: int) -> str:
    """标签序号 → 2 字中文标签（确定性；k 需 < _SCALE_TAG_SPAN²）。"""
    return (chr(_SCALE_TAG_BASE + k // _SCALE_TAG_SPAN)
            + chr(_SCALE_TAG_BASE + k % _SCALE_TAG_SPAN))


def _scale_body(i: int, chars: int = SCALE_BODY_CHARS) -> str:
    """规模矩阵语料正文：标签（每 40 条共享一个，见 _SCALE_TAG_BASE）+
    _POOL 背景词。标签独占行首、以「、」隔断——中文 run 恰 2 字，
    retrieve.terms 产出单 token（不与背景词的 2-gram 相撞）。"""
    rng = random.Random(SEED + 1 + i)
    words = rng.sample(_POOL, 12)
    parts = ["%s、%s：%s。" % (_scale_tag(i // SCALE_TAG_HITS), words[0],
                              "、".join(rng.choice(words) for _ in range(14)))]
    n = len(parts[0])
    while n < chars:
        line = "%s：%s。" % (words[0], "、".join(rng.choice(words) for _ in range(16)))
        parts.append(line)
        n += len(line)
    return "".join(parts)[:chars]


def _scale_queries(n: int) -> list[str]:
    """规模 n 上的固定查询集：6 个标签，均布在标签空间（每查询命中 ~40 条）。"""
    ntags = n // SCALE_TAG_HITS
    return [_scale_tag(round((ntags - 1) * j / 5)) for j in range(6)]


def _scale_items(n: int) -> list[dict]:
    """规模矩阵的轻量条目列表（load_detail 行形的合成交替形：fm.id/scope/body
    齐备——hybrid 融合的 by_id 映射与 vec_backfill 的分区键都从这些键取）。"""
    out = []
    for i in range(n):
        out.append({
            "fm": {"id": "d-%07d" % i, "fate": "retained",
                   "created": "2026-%02d-%02dT00:00:00" % (i % 12 + 1, i % 28 + 1)},
            "body": _scale_body(i),
            "type": "semantic",
            "scope": "c%d" % (i % 8),   # 8 圈均布（对齐 N_CIRCLES；vec 圈分区键）
            "name": "d-%07d" % i,
        })
    return out


_SCALE_SBS: dict = {}     # n → Sandbox（进程内建一次；FTS 库随 RUN_BASE 清理）
_SCALE_ITEMS: dict = {}   # n → items 列表（50k 档 ~70MB 内存，仅该档缓存）
_VEC_BUILD: dict | None = None   # 50k 档向量档的回填计时与统计（建一次）
_FRESH_ROUND = False      # --variance N>1 置位（main 装配处）：**被计量的量**缓存
                          # （_VEC_BUILD 回填墙钟、_WARM_P50 warm p50）逐轮绕过——
                          # 沙盒/语料等**建库成本**缓存（_SCALE_SBS/_SCALE_ITEMS）
                          # 不受影响，其量纲不在任何靶的计时区内（评审必改：
                          # 缓存复用令第 2..N 轮 range 恒 0，--variance 谎报）


def _scale_sandbox(n: int) -> Sandbox:
    """规模 n 的 FTS 语料沙盒（建一次）：词面经 fts_index._row 单源投影直灌
    （跳过 rebuild 的全量 list 形——1M 行的条目列表内存不可行；_row 保证行形
    与生产重建逐键一致）。查询侧走真 retrieve.terms，量纲 = 索引查询，非摄取
    （摄取口径见 bench_fts_ingest）。"""
    if n in _SCALE_SBS:
        return _SCALE_SBS[n]
    sb = Sandbox("scale-%d" % n, init=False)
    from memory_ecology import fts_index
    conn = paths.connect(sb.db)
    try:
        fts_index.ensure(conn)
        print("  · scale@%s 建库中（词面直灌 %d 行）…" % (SCALE_TIER_NAMES[n], n),
              file=sys.stderr, flush=True)
        t0 = time.perf_counter()
        conn.executemany(
            "INSERT INTO %s(body, id, kind, scope, line, chars) VALUES (?,?,?,?,?,?)"
            % fts_index.FTS_TABLE,
            (fts_index._row({"id": "d-%07d" % i, "body": _scale_body(i),
                             "kind": "semantic", "scope": "c%d" % (i % 8)})
             for i in range(n)))
        conn.commit()
        # 命中数自证：标签查询零命中 = 语料/词法错位（假绿不自知的洞，见
        # _SCALE_TAG_BASE 注）——宁停不凑。
        for q in _scale_queries(n):
            if not fts_index.search(conn, q, limit=32):
                raise RuntimeError("规模 %d 语料自证失败：标签查询 %r 零命中"
                                   "（词法/语料错位）" % (n, q))
        print("  · scale@%s 建库 %.1fs" % (SCALE_TIER_NAMES[n],
                                           time.perf_counter() - t0),
              file=sys.stderr, flush=True)
    finally:
        conn.close()
    _SCALE_SBS[n] = sb
    return sb


def _scale_items_cached(n: int) -> list[dict]:
    if n not in _SCALE_ITEMS:
        _SCALE_ITEMS[n] = _scale_items(n)
    return _SCALE_ITEMS[n]


def _vec_ready(fresh: bool = False) -> tuple:
    """50k 档向量档建一次：similarity.vec_backfill 全量首嵌（计时）。
    返回 (整批墙钟 ms, 回填统计 dict)。embed = 确定性伪嵌入查表（zlib.crc32
    种子 + array('f') 预生成，计时区外完成）——嵌入回调成本不在口径内
    （蓝图 ②「嵌入不在热路径」，本靶量纲 = 账本/vec0 写入管线吞吐）。
    fresh=True（--variance N>1 的 vec_backfill_rate 传入 _FRESH_ROUND）：绕过
    _VEC_BUILD 逐轮重测——回填是内容寻址增量，同一沙盒第 2..N 轮会整批 skip
    成 ~0ms 假读数，须先删派生索引再全量回填（similarity.vec_rebuild，删表
    重放 = 生产重建原语）才是同口径的整批墙钟；每轮统一走 vec_rebuild（空库
    首轮 DROP/DELETE 空转，量纲与首嵌逐字节一致）；沙盒/伪嵌入表仍建一次复用。"""
    global _VEC_BUILD
    if _VEC_BUILD is not None and not fresh:
        return _VEC_BUILD["ms"], _VEC_BUILD["stats"]
    import array
    import zlib
    sb = _scale_sandbox(VEC_ITEMS)
    items = _scale_items_cached(VEC_ITEMS)
    print("  · vec@50k 伪嵌入预生成（%d 条×dim=%d，计时区外）…"
          % (VEC_ITEMS, VEC_DIM), file=sys.stderr, flush=True)
    cache = {it["body"]: array.array(
        "f", (random.Random(zlib.crc32(it["body"].encode("utf-8"))).uniform(-1.0, 1.0)
              for _ in range(VEC_DIM))) for it in items}

    def embed(texts: list[str]) -> list:
        return [cache[t] for t in texts]

    print("  · vec@50k 回填中（dim=%d）…" % VEC_DIM, file=sys.stderr, flush=True)
    t0 = time.perf_counter()
    if fresh:
        # fresh 口径每轮统一走删表重放：空库上 DROP/DELETE 均空转 = 首嵌同量纲，
        # 非空库上绕过内容寻址增量（否则第 2..N 轮整批 skip 成 ~0ms 假读数）
        stats = similarity.vec_rebuild(sb.root, embed, items=items)
    else:
        stats = similarity.vec_backfill(sb.root, embed, items=items)
    ms = (time.perf_counter() - t0) * 1000.0
    if stats.get("embedded") != VEC_ITEMS:
        raise RuntimeError("向量档回填自证失败：embedded=%s ≠ %d"
                           % (stats.get("embedded"), VEC_ITEMS))
    _VEC_BUILD = {"ms": ms, "stats": stats}
    return ms, stats


# ── registry ②：FTS 摄取与向量档 ─────────────────────────────────────

def bench_fts_ingest() -> list[dict]:
    """fts_ingest@279k：279k 条×800 字符正文过 fts_index.rebuild（删表重放重建
    = 生产摄取原语，词面化 + FTS5 倒排单事务）。验收 <500s（registry ②）；
    重建逐位一致（fingerprint）与 core 旗标断言归 tests/test_fts_index.py /
    tests/test_vec_tier.py，不在本靶口径。单发口径（整批墙钟，无预热——摄取是
    一次性批作业，预热无意义）；279k = ai-memory 实测 278,946 items 取整档。"""
    from memory_ecology import fts_index, ledger
    sb = Sandbox("fts-ingest")
    print("  · fts_ingest 语料生成中（%d 条×800 字符）…" % FTS_INGEST_N,
          file=sys.stderr, flush=True)
    items = [{"id": "d-%06d" % i, "body": make_body(i), "kind": "semantic",
              "scope": "global"} for i in range(FTS_INGEST_N)]
    conn = ledger.open_rw(sb.db)
    try:
        t0 = time.perf_counter()
        n = fts_index.rebuild(conn, items)
        ms = (time.perf_counter() - t0) * 1000.0
    finally:
        conn.close()
    if n != FTS_INGEST_N:
        raise RuntimeError("摄取自证失败：rebuild 落表 %d ≠ %d" % (n, FTS_INGEST_N))
    return [row(
        "fts_ingest@279k", ms,
        "fts_index.rebuild 整批墙钟（单发，无预热——一次性批作业）：%d 条×800 字符"
        "（生产上限档，同既有 bench 口径）词面化+FTS5 倒排单事务；"
        "279k = ai-memory 实测 278,946 items 取整档；验收 <500s（registry ②），"
        "同口径 2× 护栏见基线行；重建逐位一致与 core 旗标断言归 "
        "tests/test_fts_index.py / tests/test_vec_tier.py（不在本靶口径）"
        % FTS_INGEST_N)]


def bench_vec_backfill_rate() -> list[dict]:
    # fresh=_FRESH_ROUND：回填墙钟是本靶被计量量，--variance N>1 时逐轮重测
    # （fresh=False 的 vec_query 走建一次缓存——回填不是它的量纲，见其 docstring）
    ms, stats = _vec_ready(fresh=_FRESH_ROUND)
    return [row(
        "vec_backfill_rate", ms,
        "similarity.vec_backfill 全量首嵌 %d 条整批墙钟 ms → rate = %d/ms×1000"
        " rows/s（registry ② 判据 ≥30/s）；embed = 确定性伪嵌入（zlib.crc32 种子、"
        "dim=%d）——嵌入回调成本不在口径内（蓝图 ②「嵌入不在热路径」，本靶量纲 = "
        "账本/vec0 写入管线吞吐）；--variance N>1 每轮统一走 vec_rebuild 删表重放"
        "全量重嵌（空库首嵌同量纲，评审必改：缓存复用曾令全距恒 0）；"
        "内容寻址增量/幂等续跑归 tests/test_vec_tier.py"
        % (VEC_ITEMS, VEC_ITEMS, VEC_DIM))]


def bench_vec_query() -> list[dict]:
    """vec_query@50k_partitioned：vec0 精确 KNN（sqlite-vec 0.1.x 无 ANN——
    MATCH 即全分区暴力扫，这正是「精确」的来源）+ 圈分区预过滤。warm p50 为
    registry ② 的判据口径（<50ms@50k 分区档）。"""
    _vec_ready()
    sb = _SCALE_SBS[VEC_ITEMS]
    qs = [[random.Random(SEED + 2 + j).uniform(-1.0, 1.0) for _ in range(VEC_DIM)]
          for j in range(VEC_QUERY_ROUNDS)]
    xs = []
    for qv in qs:                                # 首查询付分区/句柄冷启动，计入
        t0 = time.perf_counter()
        hits = similarity.vec_query(sb.root, qv, k=VEC_K, circle="c3")
        xs.append((time.perf_counter() - t0) * 1000.0)
        if len(hits) != VEC_K:
            raise RuntimeError("vec 查询自证失败：命中 %d ≠ k=%d" % (len(hits), VEC_K))
    ms = statistics.median(xs)
    return [row(
        "vec_query@50k_partitioned", ms,
        "similarity.vec_query 精确 KNN（vec0 0.1.x 无 ANN，MATCH 即全分区暴力扫）："
        "%d 条×8 圈分区，k=%d + circle 预过滤（约 1/8 分区扫），%d 查询取 p50；"
        "验收 p50 <50ms（registry ② 分区档）；嵌入不在查询路径（查询向量由调用方"
        "供给，similarity.vec_query 不碰模型）"
        % (VEC_ITEMS, VEC_K, VEC_QUERY_ROUNDS))]


# ── registry ㉑：写入管线双口径 ───────────────────────────────────────

def _wp_bench(mode: str) -> list[dict]:
    """write_pipeline_endtoend_{durable,buffered}@5k：5k 行候选过 WritePipeline
    （deposit 按 BODY_MAX 截断、账本先行 + md 批 flush）。durable =
    deposit_durable（每行 commit + md 即时落盘，无缓冲窗口）；buffered =
    deposit（512 行自动 flush + 批末收尾）。行速率 = 行数/整批墙钟，验收
    durable ≥1,000 rows/s ∧ 缓冲 ≥5,000 rows/s（registry ㉑）；缓冲崩溃零丢失
    断言归 tests/test_write_pipeline.py（replay_pending 对账），不在本靶口径。
    轮间重置：清空 candidate_stage + pending/（回到空账本起点，幂等）。"""
    sb = Sandbox("wp-%s" % mode)
    texts = [_scale_body(i, WP_TEXT_CHARS) for i in range(WP_ROWS)]
    pipe = store.WritePipeline(sb.root)
    conn = pipe._connection()
    # try/finally 收口（同 evals/ablation.py:471-487）：自证 RuntimeError 中途
    # 抛不泄漏连接——Windows 下被锁 eco.db 会让 atexit rmtree 静默失败、沙盒残留。
    try:

        def reset() -> None:
            conn.execute("DELETE FROM candidate_stage")
            conn.commit()
            shutil.rmtree(sb.pending, ignore_errors=True)
            pipe.deposited = pipe.md_lines = 0
            pipe._md.clear()

        reset()
        xs: list[float] = []
        deposited = 0
        for _ in range(WP_ITERS):
            t0 = time.perf_counter()
            for i, t in enumerate(texts):
                if mode == "durable":
                    pipe.deposit_durable("global", "semantic", t, "bench")
                else:
                    pipe.deposit("global", "semantic", t, "bench")
            if mode == "buffered":
                pipe.flush()
            xs.append((time.perf_counter() - t0) * 1000.0)
            deposited = pipe.deposited
            reset()
    finally:
        conn.close()
    if deposited != WP_ROWS:
        raise RuntimeError("写入管线自证失败：deposited=%d ≠ %d" % (deposited, WP_ROWS))
    ms = statistics.median(xs)
    return [row(
        "write_pipeline_endtoend_%s@5k" % mode, ms,
        "store.WritePipeline %s 口径：%d 行×%d 字符/行，%d 批取中位 → rate = "
        "%d/ms×1000 rows/s（registry ㉑ 判据：durable ≥1,000 ∧ 缓冲 ≥5,000，"
        "两口径分列，--variance N ≥5 轮得全距）；durable=deposit_durable（每行 "
        "commit+md 即时落盘，无缓冲窗口），buffered=deposit（512 行自动 flush+"
        "批末收尾）；账本先行+md 异步，崩溃零丢失归 replay_pending 对账 "
        "（tests/test_write_pipeline.py，不在本靶口径）"
        % ("deposit_durable" if mode == "durable" else "deposit+flush",
           WP_ROWS, WP_TEXT_CHARS, WP_ITERS, WP_ROWS))]


def bench_wp_durable() -> list[dict]:
    return _wp_bench("durable")


def bench_wp_buffered() -> list[dict]:
    return _wp_bench("buffered")


# ── registry ㉒㉓：延迟矩阵与规模斜率 ─────────────────────────────────

_WARM_P50: dict = {}     # n → warm p50（fts_query 与 scale_curve 共享一次测量）


def _fts_warm_p50(n: int) -> float:
    """规模 n 的 FTS warm p50（建一次测一次，fts_query 与 scale_curve 共享）：
    20 轮 × 6 查询的样本中位。查询 = 主题标签（有界命中 ~40 条，口径注见
    _SCALE_TAG_BASE）。_FRESH_ROUND（--variance N>1）时绕过缓存逐轮重测并覆写
    （评审必改：缓存令第 2..N 轮复用第 1 轮读数，warm 行与斜率行 range 恒 0）；
    共享语义只服务单轮口径。"""
    if n in _WARM_P50 and not _FRESH_ROUND:
        return _WARM_P50[n]
    from memory_ecology import fts_index
    sb = _scale_sandbox(n)
    qs = _scale_queries(n)
    conn = paths.connect(sb.db)
    try:
        warm: list[float] = []
        for _ in range(SCALE_WARM_ROUNDS):
            for q in qs:
                t0 = time.perf_counter()
                hits = fts_index.search(conn, q, limit=32)
                warm.append((time.perf_counter() - t0) * 1000.0)
                if len(hits) < 1:
                    raise RuntimeError("延迟矩阵自证失败：查询 %r 零命中" % q)
    finally:
        conn.close()
    ms = statistics.median(warm)
    _WARM_P50[n] = ms
    return ms


def bench_read_latency() -> list[dict]:
    """fts_query@{5k,50k,500k,1M}×{cold,warm}（registry ㉒ 矩阵）：生产查询路径
    fts_index.search（词面单源分词 + bm25 降序 LIMIT 32，与 _fts_channel 同参）。
    cold = 新连接首查询（sqlite 页缓存冷态；OS 页缓存不逐出——硬件口径注记同
    ㉒ A*：环境差异以 receipts 注记处理，不逐库清页缓存）；warm = 常驻连接
    多轮中位。验收：FTS p50 <10ms@50k / <50ms@1M。"""
    from memory_ecology import fts_index
    rows: list[dict] = []
    for n in SCALE_TIERS:
        sb = _scale_sandbox(n)
        qs = _scale_queries(n)
        warm_ms = _fts_warm_p50(n)
        colds: list[float] = []
        for q in qs:
            c2 = paths.connect_ro(sb.db)             # 新连接 = 页缓存冷态
            try:
                t0 = time.perf_counter()
                hits = fts_index.search(c2, q, limit=32)
                colds.append((time.perf_counter() - t0) * 1000.0)
            finally:
                c2.close()
            if len(hits) < 1:
                raise RuntimeError("延迟矩阵自证失败：cold 查询 %r 零命中" % q)
        cold_ms = statistics.median(colds)
        rows.append(row(
            "fts_query@%s_cold" % SCALE_TIER_NAMES[n], cold_ms,
            "fts_index.search 新连接首查询（sqlite 页缓存冷态；OS 页缓存不逐出——"
            "硬件口径注记同 registry ㉒ A*）：语料 %d 行×%d 字符（词面直灌，量纲 = "
            "索引查询非摄取），6 标签查询取 p50（每查询有界命中 ~%d 条）；"
            "语料词面行形经 fts_index._row 单源投影"
            % (n, SCALE_BODY_CHARS, SCALE_TAG_HITS)))
        rows.append(row(
            "fts_query@%s_warm" % SCALE_TIER_NAMES[n], warm_ms,
            "fts_index.search 常驻连接 %d 轮×6 标签查询样本中位（bm25 降序 LIMIT 32，"
            "与 retrieve._fts_channel 同参）；验收 p50 <10ms@50k / <50ms@1M "
            "（registry ㉒）；查询选择性=主题标签（有界命中，事实型查询口径，"
            "见 _SCALE_TAG_BASE 注）" % SCALE_WARM_ROUNDS))
    return rows


def bench_hybrid_query() -> list[dict]:
    """hybrid_query@50k×{cold,warm}（registry ㉒ 混合路径）：retrieve.search
    混合默认档（FTS 通道 + RRF 融合 + 显著性加权；50k > SCAN_JOIN_MAX，
    scan 兜底不加入融合）。by_id 映射构建是本路径唯一的全量代价
    （retrieve.py:265-325，50k 实测 ~12ms）。验收 hybrid p50 <30ms。"""
    sb = _scale_sandbox(VEC_ITEMS)
    items = _scale_items_cached(VEC_ITEMS)
    qs = _scale_queries(VEC_ITEMS)
    conn = paths.connect_ro(sb.db)
    try:
        warm: list[float] = []
        meta: dict = {}
        for _ in range(SCALE_WARM_ROUNDS):
            for q in qs:
                t0 = time.perf_counter()
                hits = retrieve.search(items, q, limit=32, conn=conn, meta=meta)
                warm.append((time.perf_counter() - t0) * 1000.0)
            if meta.get("backend") != "hybrid" or meta.get("degraded"):
                raise RuntimeError("混合档自证失败：backend=%r degraded=%r reason=%r"
                                   % (meta.get("backend"), meta.get("degraded"),
                                      meta.get("reason")))
        colds: list[float] = []
        for q in qs:
            c2 = paths.connect_ro(sb.db)
            try:
                t0 = time.perf_counter()
                hits = retrieve.search(items, q, limit=32, conn=c2, meta=meta)
                colds.append((time.perf_counter() - t0) * 1000.0)
            finally:
                c2.close()
            if len(hits) < 1:
                raise RuntimeError("混合档自证失败：cold 查询 %r 零命中" % q)
    finally:
        conn.close()
    return [
        row("hybrid_query@50k_cold", statistics.median(colds),
            "retrieve.search 混合档新连接首查询（%d items 内存列表 + FTS 通道；"
            "50k > SCAN_JOIN_MAX=2000，scan 兜底不加入融合）；by_id 映射构建 = "
            "本路径唯一全量代价（retrieve.py:265-325）" % VEC_ITEMS),
        row("hybrid_query@50k_warm", statistics.median(warm),
            "retrieve.search 混合档常驻连接 %d 轮×6 查询中位（FTS+RRF+显著性，"
            "backend/degraded 旗标逐轮自证）；验收 hybrid p50 <30ms（registry ㉒）；"
            "向量/图通道缺席不假装——core 档本靶 = fts 单路 + 融合" % SCALE_WARM_ROUNDS),
    ]


def bench_scale_curve() -> list[dict]:
    """scale_curve@1M（registry ㉓）：warm p50 对 {5k,50k,500k,1M} 四档做
    log-log 最小二乘，斜率 <1 断言（≥1 = 查询成本线性化，蓝图 ㉓ 亚线性判据红
    ——宁停不凑，抛错走 bench 失败行路径）。ms 列 = 斜率（无量纲，非 ms/op——
    护栏按斜率行专口判：固定判据 <1 + 专口倍数（tests/test_bench_guardrail.py
    的 SLOPE_* 与基线 guardrail.slope_row 互钉）；普通 2× 在亚毫秒 p50 拟合出的
    斜率上噪声脆弱——单点 ±0.02ms 抖动即摆动斜率 ±0.07（评审必改）。"""
    xs = [math.log(n) for n in SCALE_TIERS]
    # p50 一次取齐（_FRESH_ROUND 时 _fts_warm_p50 逐轮重测并覆写缓存——错误路径
    # 再调一遍会重测出另一组数，红行回显的就不是判红用的那组测量）
    p50s = [_fts_warm_p50(n) for n in SCALE_TIERS]
    ys = [math.log(max(v, 1e-4)) for v in p50s]
    xbar = sum(xs) / len(xs)
    ybar = sum(ys) / len(ys)
    slope = (sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys))
             / sum((x - xbar) ** 2 for x in xs))
    if slope >= 1.0:
        raise RuntimeError("规模斜率 %.3f ≥ 1（查询成本线性化——registry ㉓ 亚线性"
                           "判据红：各档 warm p50 = %s）"
                           % (slope, ["%.3f" % v for v in p50s]))
    return [row(
        "scale_curve@1M", slope,
        "warm p50 对 {5k,50k,500k,1M} 四档 log-log 最小二乘斜率（<1 断言，≥1 抛错"
        "→本靶红——registry ㉓ 亚线性判据）；1M 行 FTS 索引实测在场（语料见 "
        "_scale_sandbox 口径注）；**ms 列 = 斜率（无量纲，非 ms/op）**，护栏按"
        "斜率行专口判（基线经 --variance 5 重归档；固定判据 <1 + 专口倍数，见"
        "基线 guardrail.slope_row——p50 原值另有 fts_query@*_warm 四行 2× 逐行覆盖，"
        "普通 2× 在亚毫秒 p50 拟合的斜率上噪声脆弱）")]


# ── ⑫/㊳ 附件管线两靶（M7-G3-1 追加）：20k 量级 ingest/清理速率 ──────────
#
# registry ⑫「20k 速率发布（bench attachment_ingest@20k）」与 ㊳「20k 清理
# 速率（bench attachment_retention@20k）」的 bench 落点（MIRIX 量级 20,000
# 附件）。机制单源 attachment.py：sha256 内容寻址+六模态统一管线+caption
# 宿主供给入 FTS5/门①（eco[vision] 自动生成是 extra 档，core 缺席=旗标关
# ——速率口径不含模型调用）。与 fts_ingest 同款单发口径（整批墙钟，无预热
# ——一次性批作业）；两靶同沙盒同语料（建一次缓存，retention 复用 ingest
# 的沙盒；--variance N>1 时逐轮重置重摄——tombstone 是终态行，不重置第
# 2..N 轮扫零行就是假读数，_FRESH_ROUND 纪律同 _VEC_BUILD）。

ATTACH_N = 20_000        # 附件规模锚点（registry ⑫/㊳：MIRIX 量级 20,000）
ATTACH_BYTES = 1024      # fixture 载荷字节（小二进制档——截图/trace 片段的典型档）
_ATTACH_SUFFIXES = ("txt", "pdf", "png", "wav", "mp4", "trace")  # 六模态轮转
_ATTACH_STATE: dict = {}   # {"sb","inbox","captions"}（建一次；量纲不在计时区外泄）
# retention 账行谓词（单一事实源）：retention 每清一行附件就落一行 sys prune
# 账行（note 前缀 attachment-tombstone），_attach_wipe 的清账与
# bench_attachment_retention 出口四计数的累计口径必须同一份谓词——两处各写
# 一份就是漂移温床（评审必改 2026-11-28 的根因之一：清账面漏掉了计数面）。
_ATTACH_PRUNE_WHERE = ("gate='sys' AND action='prune' AND "
                       "note LIKE 'attachment%'")


def _attach_corpus() -> dict:
    """20k 附件 fixture（确定性字节+宿主供给 caption；计时区外建一次缓存）。"""
    if _ATTACH_STATE:
        return _ATTACH_STATE
    sb = Sandbox("attach", init=False)
    inbox = sb.base / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    captions = []
    for i in range(ATTACH_N):
        f = inbox / ("fixture-%05d.%s" % (i, _ATTACH_SUFFIXES[i % 6]))
        f.write_bytes(random.Random(SEED + 7 + i).randbytes(ATTACH_BYTES))
        captions.append("附件基准 %d：%s%s 的现场留档。"
                        % (i, _POOL[i % len(_POOL)], _POOL[(i * 7) % len(_POOL)]))
    _ATTACH_STATE.update({"sb": sb, "inbox": inbox, "captions": captions})
    return _ATTACH_STATE


def _attach_wipe(sb: Sandbox) -> None:
    """回到空账起点（--variance N>1 逐轮重测用）：attachment 表/FTS 行/二进制/
    候选文件/本轮 prune 账行全清——tombstone 与内容寻址二进制都是终态，不重置
    就没得可测。裸沙盒（--only 单跑且写路径从未走过）没有 candidate_stage 表
    ——DROP IF EXISTS 同款存在性守卫，缺表不是错（评审①附带项，--variance≥2
    单跑实测在 DELETE 处撞 no such table）。

    prune 账行同清（评审必改 2026-11-28）：retention 每轮落 ATTACH_N 行 sys
    prune 账行，出口四计数按 ledger_events 全量累计钉死 ==ATTACH_N——漏清则
    第 2 轮累计翻倍必炸（--variance 2 attachment_retention@20k 实测
    ledger-prunes=40000 ≠ (0,20000,20000,20000)），与靶注/模块头注「--variance
    N>1 逐轮重置」自相矛盾。合成沙盒无审计诉求（评审批注原话），链行随账行
    同清——ledger_chain.event_rowid 钉本批账行 rowid，只删账行会留悬空链行
    （verify_chain 平白注记缺口）；两表同出 ledger.open_rw 一次引导
    （_SCHEMA+_LEDGER_EVENTS_SCHEMA+_LEDGER_CHAIN_SCHEMA 同一列表），在场性
    同进退，守卫一份即够。"""
    from memory_ecology import fts_index
    conn = paths.connect(sb.db)
    try:
        conn.execute("DROP TABLE IF EXISTS attachment")
        conn.execute("DROP TABLE IF EXISTS %s" % fts_index.FTS_TABLE)
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='candidate_stage'").fetchone():
            conn.execute("DELETE FROM candidate_stage")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='ledger_events'").fetchone():
            # 链行先删：子查询还钉得到本批账行 rowid（账行删后无处可钉）。
            conn.execute("DELETE FROM ledger_chain WHERE event_rowid IN "
                         "(SELECT rowid FROM ledger_events WHERE %s)"
                         % _ATTACH_PRUNE_WHERE)
            conn.execute("DELETE FROM ledger_events WHERE %s"
                         % _ATTACH_PRUNE_WHERE)
        conn.commit()
    finally:
        conn.close()
    shutil.rmtree(sb.root / "attachments", ignore_errors=True)
    shutil.rmtree(sb.pending, ignore_errors=True)


def _attach_ingested(sb: Sandbox) -> bool:
    """沙盒里的 attachment 表是否已有全量活跃行（ingest 靶跑过且自证过的形态
    ——retention 靶 --only 单跑时据此决定复用还是 wipe+重摄；表缺席/行数不符
    一律 False，宁重摄不凑）。"""
    conn = paths.connect_ro(sb.db)
    if conn is None:
        return False
    try:
        n = int(conn.execute(
            "SELECT count(*) FROM attachment WHERE tombstone=''").fetchone()[0])
    except Exception:  # noqa: BLE001 - 表缺席等一切形态都按「未摄取」走重摄
        return False
    finally:
        conn.close()
    return n == ATTACH_N


def _attach_ingest_all(sb: Sandbox, inbox: Path, captions: list[str]) -> float:
    """整批摄取（计时本体）：六模态轮转过 attachment.ingest 统一管线（共享
    WritePipeline 缓冲口），返回墙钟 ms；出口自证行数/FTS 行数/二进制数
    （宁停不凑）。

    计时前**预热首读**全部 fixture（同 bench_gate1_pending.warm_read 与模块
    头注口径：Windows Defender 对新建文件首读有 ~5-8ms/文件的冷扫描，实测
    把 20k 摄取从 ~50s 抬到 370s）——冷扫描税付在计时区外，摄取本体量纲
    （sha256+落盘+账行+FTS+候选投递）才是本靶口径。"""
    for i in range(ATTACH_N):
        (inbox / ("fixture-%05d.%s" % (i, _ATTACH_SUFFIXES[i % 6]))).read_bytes()
    from memory_ecology import attachment, fts_index, store
    pipe = store.WritePipeline(sb.root)
    try:
        t0 = time.perf_counter()
        for i in range(ATTACH_N):
            r = attachment.ingest(sb.root, inbox / ("fixture-%05d.%s"
                                                    % (i, _ATTACH_SUFFIXES[i % 6])),
                                  caption=captions[i], pipe=pipe)
            if not r.get("ok"):
                raise RuntimeError("attachment 摄取自证失败：第 %d 件 %r"
                                   % (i, r))
        pipe.close()
        ms = (time.perf_counter() - t0) * 1000.0
    finally:
        pipe.close()
    conn = paths.connect_ro(sb.db)
    try:
        n_rows = int(conn.execute("SELECT count(*) FROM attachment").fetchone()[0])
        n_fts = fts_index.count(conn)
    finally:
        conn.close()
    n_bins = len(list((sb.root / "attachments").rglob("*.bin")))
    if (n_rows, n_fts, n_bins) != (ATTACH_N, ATTACH_N, ATTACH_N):
        raise RuntimeError("attachment 摄取自证失败：rows=%d fts=%d binaries=%d ≠ %d"
                           % (n_rows, n_fts, n_bins, ATTACH_N))
    return ms


def bench_attachment_ingest() -> list[dict]:
    """attachment_ingest@20k：六模态统一管线整批墙钟（registry ⑫「20k 速率
    发布」——无固定阈值，实数入基线行；同口径 2× 护栏自动覆盖）。摄取本体
    单发整批墙钟（批作业，fixture 预热首读在计时区外——Defender 冷扫描口径
    见 _attach_ingest_all）；--variance N>1 逐轮 wipe 重摄（内容寻址去重会让
    第 2..N 轮整批 already 成 ~0ms 假读数）。"""
    if _ATTACH_STATE:
        _attach_wipe(_ATTACH_STATE["sb"])   # 多轮/复跑：回到空账起点
    state = _attach_corpus()
    ms = _attach_ingest_all(state["sb"], state["inbox"], state["captions"])
    print("  · attachment_ingest@%dk：%.0f rows/s" % (ATTACH_N // 1000,
                                                      ATTACH_N / ms * 1000),
          file=sys.stderr, flush=True)
    return [row(
        "attachment_ingest@20k", ms,
        "attachment.ingest 六模态统一管线整批墙钟（摄取本体单发；fixture 预热"
        "首读在计时区外——Defender 冷扫描口径同模块头注）：%d 附件×~%d 字节"
        "（%s 六模态轮转，caption 宿主供给入 FTS5+门① 候选——eco[vision] 自动"
        "生成是 extra 档不在 core 速率口径）；rate = %d/ms×1000 rows/s"
        "（registry ⑫ 速率发布，无固定阈值，实数入基线行）；sha256 内容寻址"
        "幂等去重与行数/FTS 行数/二进制数自证在本靶出口（宁停不凑）；清理速率"
        "见 attachment_retention@20k（同沙盒同语料）"
        % (ATTACH_N, ATTACH_BYTES, "/".join(_ATTACH_SUFFIXES), ATTACH_N))]


def bench_attachment_retention() -> list[dict]:
    """attachment_retention@20k：保留期 sweep 整批墙钟（registry ㊳「20k 清理
    速率」；V3 例外条款的机制原语——二进制删/attachment 行 tombstone 永留/
    ledger sys prune 账行随 ledger.log 入哈希链）。语料复用 ingest 靶沙盒
    （--only 单跑时先建语料并补整批摄取，摄取成本在计时区外——表里没有
    全量活跃行就 wipe+重摄，评审①）；--variance N>1 逐轮重置重摄（tombstone
    是终态行，第 2..N 轮不重置就扫零行=假读数）。"""
    state = _attach_corpus()
    if _FRESH_ROUND:
        _attach_wipe(state["sb"])
        _attach_ingest_all(state["sb"], state["inbox"], state["captions"])
    elif not _attach_ingested(state["sb"]):
        # --only 单跑时 ingest 靶不在场：语料建了但从未摄取，水位回拨的
        # UPDATE 直接撞 no such table: attachment（评审①，--only 实跑复现
        # 的红）。摄取在本靶计时区外完成——表里已有全量活跃行（ingest 靶
        # 先跑且出口自证过）才复用，否则 wipe+整批重摄（复用前态也幂等收敛
        # 回可测态）。
        _attach_wipe(state["sb"])
        _attach_ingest_all(state["sb"], state["inbox"], state["captions"])
    from memory_ecology import attachment
    old = (datetime.now() - timedelta(days=7.5)).isoformat(timespec="seconds")
    conn = paths.connect(state["sb"].db)
    try:
        conn.execute("UPDATE attachment SET created=?", (old,))
        conn.commit()
    finally:
        conn.close()
    t0 = time.perf_counter()
    rep = attachment.retention(state["sb"].root)
    ms = (time.perf_counter() - t0) * 1000.0
    if rep.get("removed") != ATTACH_N or not rep.get("ok"):
        raise RuntimeError("保留期 sweep 自证失败：%r ≠ removed=%d"
                           % (rep, ATTACH_N))
    n_bins = len(list((state["sb"].root / "attachments").rglob("*.bin")))
    conn = paths.connect_ro(state["sb"].db)
    try:
        n_rows = int(conn.execute("SELECT count(*) FROM attachment").fetchone()[0])
        n_tombs = int(conn.execute(
            "SELECT count(*) FROM attachment WHERE tombstone<>''").fetchone()[0])
        n_prunes = int(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE %s"
            % _ATTACH_PRUNE_WHERE).fetchone()[0])
    finally:
        conn.close()
    if (n_bins, n_rows, n_tombs, n_prunes) != (0, ATTACH_N, ATTACH_N, ATTACH_N):
        raise RuntimeError("保留期 sweep 自证失败：binaries=%d rows=%d tombs=%d "
                           "ledger-prunes=%d ≠ (0,%d,%d,%d)"
                           % (n_bins, n_rows, n_tombs, n_prunes,
                              ATTACH_N, ATTACH_N, ATTACH_N))
    print("  · attachment_retention@%dk：%.0f rows/s" % (ATTACH_N // 1000,
                                                         ATTACH_N / ms * 1000),
          file=sys.stderr, flush=True)
    return [row(
        "attachment_retention@20k", ms,
        "attachment.retention 保留期 sweep 整批墙钟（单发）：%d 行 created 回拨 "
        "7.5 天 → 删二进制+行写 tombstone（V3 例外：行永留，hash/kind/时间在账）"
        "+ledger sys prune 账行（动作在既有枚举内，随 ledger.log 入哈希链）；"
        "rate = %d/ms×1000 rows/s（registry ㊳ 20k 清理速率锚点）；二进制清零/"
        "行保留/tombstone/账行四计数自证在本靶出口（宁停不凑）；语料同 "
        "attachment_ingest@20k（同沙盒建一次，摄取成本在计时区外；--variance "
        "N>1 逐轮重置重摄）" % (ATTACH_N, ATTACH_N))]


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
    # ── M1-G4-3 规模块（registry ②㉑㉒㉓ 的 --only 名单钉死下列主名）──
    ("fts_ingest@279k", bench_fts_ingest),
    ("vec_backfill_rate", bench_vec_backfill_rate),
    ("vec_query@50k_partitioned", bench_vec_query),
    ("write_pipeline_endtoend_durable@5k", bench_wp_durable),
    ("write_pipeline_endtoend_buffered@5k", bench_wp_buffered),
    ("fts_query", bench_read_latency),      # 8 行：SCALE_TIERS × {cold,warm}
    ("hybrid_query", bench_hybrid_query),   # 2 行：50k × {cold,warm}
    ("scale_curve", bench_scale_curve),     # 1 行：斜率断言（<1，≥1 抛错即红）
    # ── 2026-11-19 评审必改追加：catalog 掩码面盲区靶（circles 破线同批）──
    ("cmd_materialize_perscope_rebuild", bench_materialize),
    ("inject_universe_catalog_sort", bench_inject_universe),
    # ── ⑫/㊳ 附件管线两靶（M7-G3-1）：20k 量级 ingest/清理速率 ──────────
    ("attachment_ingest@20k", bench_attachment_ingest),
    ("attachment_retention@20k", bench_attachment_retention),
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
    global _FRESH_ROUND
    _FRESH_ROUND = args.variance > 1   # 缓存型靶（_VEC_BUILD/_WARM_P50）逐轮重测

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
    # 失败行（-1.0）之外，唯一合法负值行是斜率行（ms 列 = 无量纲斜率，非
    # ms/op——4 个亚毫秒 p50 全在抖动带内时可合法过 0，护栏以 ==-1.0 单判
    # 失败、其余负值照常绿）：exit 闸门此前把合法负斜率也拦成 bench 红，
    # 护栏测试 T-Live 的 returncode 断言先于 violations() 红——斜率行专口的
    # 「负值合法」口径到不了判据（2026-11-15 实测 flakes：T-Live 间歇
    # FAILED 于 returncode，17 靶全跑完无 traceback，纯负斜率触发）。
    def _exit_bad(r: dict) -> bool:
        if r["target"].startswith("scale_curve@"):
            return r["ms"] == -1.0
        return r["ms"] < 0
    return 0 if not any(_exit_bad(r) for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
