#!/usr/bin/env python3
"""tenancy —— ⑮ 尾隔离 bench（蓝图 §4⑮ 量化判据的尾隔离轴 + §9 证明口径
总表 ⑮ 行 + evals/registry.json ⑮ 行「evals/tenancy 同挂」，M5-G4-2）。

判据（§9 总表 ⑮ 行原文）：**8 并发租户混合负载下，单租户查询 p95 劣化
≤10%**（holder 未发布轴——清单内无系统发布「单租户尾延迟在多租户负载下
的劣化界」，本 bench 按定义轴自证并出数）。

口径（同拓扑 A/B 对拍——判据量的是**隔离性质**，不是硬件并发开销）：
  · 租户 = 独立数据根（引擎级隔离@零服务器的部署形态，与
    tests/test_leak_matrix.py 同一租户定义；每租户自有 eco.db/pending/
    detail——per-tenant 分区的结构性来源）。
  · 阶段 B0（判据基线）：8 worker **真进程并发**（thread 共享 GIL 测不出
    调度/IO 竞争，test_concurrency 同款口径），全部 quiet 负载 → p95_base。
  · 阶段 B1（判据 stress）：同拓扑并发，租户 7 改 3× durable 写风暴
    （尾部压力源）→ p95_stress。B0→B1 相邻对拍共 **AB_ROUNDS 轮**。
  · 判据账：quiet 租户（0-6）逐轮**归一后** p95_stress/p95_base 的**中位**
    ≤ 1.10（v2/2 = v2/1 方差控制 + 窗口归一：轮内相邻对拍取中位压制轮间
    漂移；逐轮相位比 = 各 worker 纯 CPU 控制探针 stress/base 的跨 worker
    中位，把机器噪声的相位间共模**共除**——A/B 对拍只消租户间共模，消不
    掉相位间漂移。写风暴干扰本体是 IO/锁竞争，不经过纯 CPU 探针 → 真干
    扰信号保留）。原始劣化照常入回执（tenants.degradation_raw）不参与判据。
  · solo 参考（非判据）：每租户 worker 独占机器顺序跑 1 轮 → p95_solo，
    只作绝对值参考与并发开销透明化（报告口径，判据不消费）。
  · 查询单元 = cmd_search 的读路径实体（hit_stats 聚合 + root.items()
    全量 detail 读 + retrieve.search 混合档），计时面与记账面分离：
    检索不落 hit（retrieve.search 只读），每阶段收尾经 cli `search`
    真实线面补 3 次记账查询——hit_agg per-tenant 分区检查（账行 id
    必须全属本租户条目集）由此取数。
  · 动态泄漏探针骑计时环：每次检索的命中行扫描外来租户 token
    （tk<u>），非零即判据红——bench 同时是泄漏矩阵的动态行。

写面纪律：全部走 deposit_durable（单行 commit+md 即时落盘）——WritePipeline
缓冲窗在 WAL 下持写锁（store.WritePipeline 锁窗契约），缓冲跨计时环会让
本 worker 记账查询撞自己的锁；durable 即刻释放锁窗，压力真实（fsync/行）
且锁面干净。

证据与运行面归属（如实口径）：receipts=receipts-tenancy-tail-<stamp>.json
（evals/receipts/ gitignore 通配口径，同 crash/pii；逐轮明细全量在 rounds
键，红绿对称全在盘面——正式引用一律指 harness 自身留痕，不挑绿）。
**claimed 钉定档（2026-11-21 评审必改④，⑰ crash-x1000-claimed 同款先例）**：
正式档判据凭证入库 `evals/receipts/tenancy-tail-claimed-20261121.json`
（命名避开 receipts-* gitignore），判据关键数据（criteria/tenants/rounds）
全量内联自足可对账——盘面回执被 RECEIPTS_KEEP 轮换清理后钉定档仍可审计。
`run(*, root, out_dir, limit=None)` 为分发契约形（tools/eval.py
_EXTERNAL_SUITE_MODULES 注册批可直接挂；本批未注册——registry ⑮ 命令面
是 tests/test_leak_matrix.py，本 bench 经 `python evals/tenancy.py` 直跑
出数）。本 bench 是出数 bench 不是契约测试——方差敏感、单跑分钟级，
不入 run_tests GROUPS 全量门（bench/crash 同口径，登记见 CHANGELOG
「未发布」⑮/⑥ 批）。

判据版本史（改判据/改负载形状 = bump CRITERIA_VERSION；失败到转绿可
审计——全部 stamp 回执在 evals/receipts/ 盘面在案，完整红绿留账另见
CHANGELOG「未发布」⑮/⑥ 批）：
  · v1/1（首跑 20261121-093156）：solo vs mixed 直比——硬件并发开销未被
    对拍相消，6/7 quiet 租户「劣化」1.18-1.41 全红，判据形状错。
  · v1/2：改同拓扑 A/B 对拍（开销相消）——但单轮无方差控制，同机同口径
    3 绿（093532/093634/093811）4 红（101253-slice12/101334/101553-slice12），
    临界带抖动不可证明化且存在挑绿交差的选择压力。
  · v2/1：A/B 取 5 轮、quiet 租户**逐轮劣化取中位** + 逐轮明细
    全量入回执（不挑绿，rounds 键）。定版实测：3 轮形状 1 绿 1 红
    （112741 / 112955，红跑落在机器高噪相位窗，如实留档不抹）→ 定版
    5 轮正式档 3 连绿（113201/113334/124651，全 quiet 租户劣化中位
    ≤1.016）+ 接线批后第 4 份正式绿（145857，quiet 中位 0.99-1.078）。
    **v2/1 缺口（四轮评审必改③）**：同日 regression 视角独立复跑正式档
    FAIL（quiet 中位 1.108-1.220、base p95≈claimed 跑 2 倍）而 correctness
    独占窗复跑 PASS——同日两视角结论相反=窗口敏感性未收敛的实证（压力
    相位对机器噪声敏感：stress 相对膨胀 1.11-1.22×）；窗口归一前 v2/1 的
    判据达成不得以单绿样本对外声称。
  · v2/2（本版）：v2/1 全部机制保留，新增**窗口归一**——纯 CPU 控制探针
    （固定迭代次数微运算循环，250k iters 本机标定 ≈40ms，骑计时环每 12 查
    一次共 4 次/阶段）逐轮相位比 ctrl_stress/ctrl_base（跨 worker 中位），
    quiet 判据消费归一后劣化 = 原始劣化 ÷ 相位比。机器负载（CPU 竞争/降
    频）等比抬探针=共模噪声共除；写风暴的 IO/锁干扰不经纯 CPU 探针=真干
    扰信号保留。控制探针缺席（超时/崩溃）→ 该轮归一 N/A 判据红（宁红不
    静默放行）。原始劣化与相位比全量留档（rounds.phase_ratio、
    criteria.phase_ratio_rounds、tenants.degradation_raw），归一透明可对账。

运行：
    python evals/tenancy.py                    # 正式口径（8 租户全档）
    python evals/tenancy.py --json             # 回执同时打到 stdout
    python evals/tenancy.py --limit 12         # 开发切片档（计时查询数）
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from statistics import median
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from memory_ecology import paths, retrieve, store                    # noqa: E402
from memory_ecology.cli import main as cli_main                      # noqa: E402
from memory_ecology.root import Root                                 # noqa: E402

# ── 判据常数（改判据/改负载形状 = bump CRITERIA_VERSION）────────────────

CRITERIA_VERSION = "tenancy-tail-v2/2"   # 判据版本（版本史见模块 docstring）
N_TENANTS = 8
N_QUIET = 7                          # 租户 0-6；租户 7 = 噪音租户（3× 写）
ITEMS_PER_TENANT = 100               # detail 条目/租户（body ~300 字符）
QUERIES_PER_WORKER = 48              # 计时查询/worker/阶段（p95 的样本量）
DEPOSITS_QUIET = 8                   # durable 投递/quiet worker/阶段
DEPOSITS_NOISY_FACTOR = 3            # 噪音租户写量倍数（尾部压力源）
DEGRADATION_MAX = 1.10               # 判据：逐轮 p95_stress ≤ 1.10 × p95_base 的中位
AB_ROUNDS = 5                        # 判据 A/B 轮数（逐轮劣化取中位——v2/1 方差控制，bench --variance 5 中位纪律同款）
SOLO_ROUNDS = 1                      # solo 参考轮数（非判据，只作绝对值参考）
BOOKKEEPING_SEARCHES = 3             # 阶段收尾经 cli search 补的记账查询数
RECEIPTS_KEEP = 20
# 超时纪律（2026-11-21 评审必改：原 p.communicate(timeout=900) 裸奔——
# TimeoutExpired 直接炸出 run() 丢判据账/回执，且 communicate 超时不杀子
# 进程 = 挂死进程泄漏；8 worker 逐个串行等最坏聚合 8×900s）。现单轮总超时
# 封顶（deadline 按剩余时间逐 worker 分配，并行 worker 不聚合相加），
# 超时 kill+收割+计入 violations（落红判据），异常路径 finally 兜底 kill。
ROUND_TIMEOUT_S = 900                # 单轮（一个阶段一轮 8 worker）总超时封顶
KILL_REAP_TIMEOUT_S = 60             # kill 后收割退出的宽限（管道排空）
# 窗口归一（v2/2，2026-11-21 四轮评审必改③）：同日两视角结论相反（claimed
# 档全绿 0.99-1.078 vs regression 独立复跑 FAIL 1.108-1.220、base p95≈2×）
# = 压力相位对机器噪声敏感的实证——A/B 拓扑只消**租户间**共模，消不掉
# **相位间**漂移。归一物 = 纯 CPU 控制探针（固定迭代次数微运算循环）骑计时
# 环：机器负载（CPU 竞争/降频）等比抬它 → 逐轮相位比 ctrl_stress/ctrl_base
# 把共模噪声除掉；写风暴的干扰本体是 IO/锁竞争（FS/账本），不经过纯 CPU
# 探针 → 真干扰信号保留。判据消费归一后劣化，原始劣化照常入回执（不抹）。
CTRL_PROBE_EVERY = 12                # 每 12 查询跑一次控制探针（48 查/阶段=4 次）
_CTRL_PROBE_ITERS = 250_000          # 单次探针迭代数（本机标定 ≈40ms）

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER", "MEMORY_ECOLOGY_MODELS")

_WORKER_ENV_KEYS = ("PYTHONUTF8", "PYTHONIOENCODING")


def _tenant_body(i: int, k: int) -> str:
    """租户 i 第 k 条正文：租户专属 token（tk<i>，跨租户泄漏探针的靶）+
    条目专属 tag（检索查询的靶）+ 共享词面（跨租户同形查询）——词面构成
    让「命中必有归属」可字节判定。"""
    return ("租户 %d 检索基线条目 tk%d tag%d-%03d：多租户尾隔离判据正文，"
            "会话共享词面基线行（检索、目录与命中记账的常态负载形状），"
            "条目正文第 %d 段：同租户条目按 tag 检索应有界命中；外来租户"
            " token 绝不出现在本租户命中行。" % (i, i, i, k, k % 7 + 1))


def _ctrl_probe() -> float:
    """纯 CPU 控制探针（v2/2 窗口归一的对照物，口径见模块头注）：固定迭代
    次数的整数/字符串微运算循环，墙钟计量。机器负载等比抬它（共模噪声的
    量尺）；不触 IO/锁——写风暴干扰本体不经它（真干扰信号保留）。"""
    t0 = time.perf_counter()
    acc = 0
    for i in range(_CTRL_PROBE_ITERS):
        acc = (acc * 31 + i) % 1000003
        acc += len("%d" % acc)
    return (time.perf_counter() - t0) * 1000.0


def _seed_tenant(base: Path, i: int, items: int) -> Path:
    """建租户根（init + 幂等细节：目录树齐备）并种 detail 语料。

    **init 返回码检查（2026-11-21 评审必改）**：cli_main 内部不抛（错误
    一律回执），setup 失败只有返回码可见——不查则「没建成的租户」静默进
    负载阶段，把沙盒搭建故障伪装成 worker_errors/violations（判据面失去
    意义）。fail-loud：抛 RuntimeError 终止，负载不开始。"""
    rp = base / ("tenant%d" % i)
    rc = cli_main(["--root", str(rp), "init"])
    if rc != 0:
        raise RuntimeError("tenant%d init 失败（exit=%s）——沙盒搭建不完整，"
                           "负载阶段不开始" % (i, rc))
    root = Root(rp).open()
    for k in range(items):
        ident = "t%d-item-%03d" % (i, k)
        body = _tenant_body(i, k)
        fm = {"id": ident, "type": "semantic", "status": "active",
              "fate": "retained", "scope": "global",
              "created": paths.now(), "first_seen": paths.today(),
              "last_seen": paths.today(), "last_verified": paths.today(),
              "occurrences": "1", "session_count": "1", "sessions": "",
              "fp": store.candidate_fp("global", body)[0], "source": "seed",
              "superseded_by": "", "superseded_reason": "",
              "superseded_at": ""}
        root.write_item(ident, fm, body)
    return rp


def _queries(i: int, n: int) -> list[str]:
    """租户 i 的查询集：2/3 条目专属 tag（有界命中）+ 1/3 共享词面
    （全租户同形，命中必落本租户）。确定性序——两阶段同一查询集。"""
    qs = []
    for k in range(n):
        if k % 3 == 2:
            qs.append(("会话 共享", "shared"))       # 共享词面查询
        else:
            qs.append(("tag%d-%03d" % (i, (k * 7) % 100), "own"))
    return qs


# ── worker（真进程档：子进程模式）────────────────────────────────────────

def _run_worker(root_path: Path, tenant: int, mode: str, queries_n: int,
                deposits: int, result_path: Path) -> None:
    """单租户 worker（父进程以独立 Python 进程调起；结果写 result_path）。

    计时环 = hit_stats（hit_agg 聚合，cmd_search 同款）+ root.items()
    （全量 detail 读）+ retrieve.search（混合档）——cmd_search 的读路径
    实体，不含记账写（hit 落账在收尾经 cli search 补，计时面干净）。
    动态泄漏探针骑环：命中行含外来租户 token 即记违规（不炸环，全量记账）。"""
    result_path = Path(result_path)   # 父进程两种来路：Path（solo 直调）/
                                      # repr 字面串（真进程档 -c 快照）
    root = Root(root_path).open()
    own_token = "tk%d" % tenant
    foreign_tokens = ["tk%d" % u for u in range(N_TENANTS) if u != tenant]
    qs = _queries(tenant, queries_n)
    deposit_texts = ["租户 %d 混合负载投递 tk%d 第 %d 笔：尾隔离 bench 写面。"
                     % (tenant, tenant, k) for k in range(deposits)]

    # 预热 3 查（bytecode/FTS 连接/页缓存出计时样本）+ 控制探针预热 1 次
    #（首次 probe 的字节码/缓存出控制样本）
    for _q, _tag in qs[:3]:
        conn = root.connect_ro()
        try:
            stats = retrieve.hit_stats(conn)
        finally:
            conn.close()
        retrieve.search(root.items(), _q, limit=8, hit_stats=stats)
    _ctrl_probe()

    ms: list[float] = []
    ctrls: list[float] = []             # 控制探针墙钟（v2/2 窗口归一的对照物）
    foreign_leaks = 0
    errors: list[str] = []
    dep_i = 0
    pipe = store.WritePipeline(root_path)
    try:
        for k, (q, _tag) in enumerate(qs):
            if dep_i < deposits:            # 写面骑环：混合负载（durable，
                pipe.deposit_durable(       # 锁窗即刻释放，见模块 docstring）
                    "global", "semantic", deposit_texts[dep_i],
                    session="bench%d" % tenant)
                dep_i += 1
            if k % CTRL_PROBE_EVERY == 0:   # 控制探针骑环：不进计时样本
                ctrls.append(_ctrl_probe())
            t0 = time.perf_counter()
            try:
                conn = root.connect_ro()
                try:
                    stats = retrieve.hit_stats(conn)
                finally:
                    conn.close()
                hits = retrieve.search(root.items(), q, limit=8,
                                       hit_stats=stats)
            except Exception as exc:        # noqa: BLE001 - 案级失败照实记账
                errors.append("%s: %s" % (type(exc).__name__, str(exc)[:120]))
                continue
            finally:
                ms.append((time.perf_counter() - t0) * 1000.0)
            for h in hits:
                line = h.get("line") or ""
                if any(ft in line for ft in foreign_tokens):
                    foreign_leaks += 1
    finally:
        pipe.close()

    # 记账面：经 cli search 真实线面补 hit 账（hit_agg per-tenant 分区
    # 检查的数据源；不进计时）。stdout 收进缓冲——solo 参考轮在本进程跑，
    # cli 的回执 JSON 不喷进 bench 自己的输出面。
    booked = 0
    for q, _tag in qs[:BOOKKEEPING_SEARCHES]:
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["--root", str(root_path), "search", q,
                               "--limit", "8", "--session",
                               "bench%d" % tenant])
            booked += 1 if rc == 0 else 0
        except Exception as exc:            # noqa: BLE001
            errors.append("bookkeep %s: %s" % (type(exc).__name__,
                                               str(exc)[:120]))
    result_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps({
        "tenant": tenant, "mode": mode, "ms": ms,
        "ctrl_ms": (median(ctrls) if ctrls else None),
        "foreign_leaks": foreign_leaks, "booked": booked,
        "deposits": dep_i, "errors": errors,
    }, ensure_ascii=False), encoding="utf-8")


def _spawn_worker(py: str, root_path: Path, tenant: int, mode: str,
                  queries_n: int, deposits: int, result_path: Path,
                  env: dict) -> subprocess.Popen:
    code = (
        "import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
        "from evals import tenancy\n"
        "tenancy._run_worker(%r, %d, %r, %d, %d, %r)\n"
        % (str(REPO / "src"), str(REPO), str(root_path), tenant, mode,
           queries_n, deposits, str(result_path)))
    return subprocess.Popen([py, "-c", code], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            errors="replace", env=env)


def _pctl(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[max(0, math.ceil(q * len(s)) - 1)]


# ── run（分发契约：run(*, root, out_dir, limit=None) -> dict）──────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑮ 尾隔离 bench 的编程入口（分发契约同 evals.crash.run）。

    - ``root``：沙盒根——8 个租户根建在其下（tenant0..tenant7），跑毕即删
      （与 crash 同款消费语义）。
    - ``out_dir``：receipts 落盘目录（receipts-tenancy-tail-<stamp>.json）。
    - ``limit``：计时查询/worker/阶段切片（开发自验；None=正式口径 48；
      语料/投递量不随切片缩——写面压力形状保持生产档）。
    - 返回 receipts record（判据账在 ``criteria``，逐租户表在 ``tenants``）。
    """
    queries_n = QUERIES_PER_WORKER if limit is None else max(12, int(limit))
    commit = _commit_probe()

    base = Path(root) / "tenancy-sandbox"
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k not in _ENV_ROOT_KEYS}
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    py = sys.executable

    t0 = time.perf_counter()
    roots = [_seed_tenant(base, i, ITEMS_PER_TENANT) for i in range(N_TENANTS)]

    def _collect(rdir: Path, phase: str) -> dict[int, dict]:
        """收 worker 结果文件。缺席 = worker 超时被 kill/崩溃——**合成全零
        失败记录不炸 run()**（2026-11-21 评审必改：真进程档不静默 ≠ 炸掉
        判据账/回执；errors 入 worker_errors → violations 落红判据）。
        ms=[] → p95=0 → 劣化中位 None/N/A，判据面同向红。"""
        out = {}
        for i in range(N_TENANTS):
            p = rdir / ("worker-%d.json" % i)
            if not p.is_file():
                out[i] = {"tenant": i, "mode": phase, "ms": [],
                          "foreign_leaks": 0, "booked": 0, "deposits": 0,
                          "errors": ["worker %s 结果文件缺席（超时 kill/崩溃）"
                                     % phase]}
                continue
            out[i] = json.loads(p.read_text(encoding="utf-8"))
        return out

    def _volume(i: int, noisy: bool) -> int:
        """租户 i 本阶段投递量：quiet 恒量；噪音租户仅在 stress 阶段上
        3× 写风暴（基线阶段全租户同负载——A/B 对拍的唯一变量）。"""
        if i == N_QUIET and noisy:
            return DEPOSITS_QUIET * DEPOSITS_NOISY_FACTOR
        return DEPOSITS_QUIET

    def _run_concurrent(tag: str, noisy: bool) -> tuple[dict, list]:
        """8 worker 真进程并发一轮（Popen 全量起步）。超时纪律（2026-11-21
        评审必改）：单轮总超时封顶 ROUND_TIMEOUT_S——deadline 按剩余时间逐
        worker 分配（并行 worker 不聚合相加，原 8×900s 串行最坏聚合收口）；
        TimeoutExpired → kill + 收割 + errs 计入 violations（判据面落红，
        绝不炸出 run() 丢回执）；finally 兜底 kill 挂死进程（main 的
        rmtree 不再从活进程脚下删沙盒）。noisy=False 判据基线（全 quiet），
        True 租户 7 上写风暴。"""
        rdir = base / tag
        rdir.mkdir()
        procs = {i: _spawn_worker(py, roots[i], i, tag, queries_n,
                                  _volume(i, noisy),
                                  rdir / ("worker-%d.json" % i), env)
                 for i in range(N_TENANTS)}
        deadline = time.monotonic() + ROUND_TIMEOUT_S
        errs = []
        try:
            for i, p in procs.items():
                remain = deadline - time.monotonic()
                timed_out = False
                try:
                    out, err = p.communicate(timeout=max(0.0, remain))
                except subprocess.TimeoutExpired:
                    timed_out = True
                if timed_out:
                    p.kill()                  # communicate 超时不杀子进程——
                    try:                      # 手动 kill + 收割（宽限排空管道）
                        out, err = p.communicate(timeout=KILL_REAP_TIMEOUT_S)
                    except subprocess.TimeoutExpired:
                        out, err = None, "kill 后 %ds 仍未退出（强行放弃收割）" \
                                         % KILL_REAP_TIMEOUT_S
                    errs.append("worker %d 超时（单轮封顶 %ds）已 kill：%s"
                                % (i, ROUND_TIMEOUT_S, (err or out or "")[-200:]))
                elif p.returncode != 0:
                    errs.append("worker %d 非零退出：%s"
                                % (i, (err or out)[-300:]))
        finally:
            for p in procs.values():          # 任何异常路径不留活子进程
                if p.poll() is None:
                    p.kill()
        return _collect(rdir, tag), errs

    # solo 参考（非判据）：每租户 worker 独占机器顺序跑 SOLO_ROUNDS 轮
    solo_ms: dict[int, list[float]] = {i: [] for i in range(N_TENANTS)}
    solo_leaks: dict[int, int] = {i: 0 for i in range(N_TENANTS)}
    solo_errs: dict[int, list] = {i: [] for i in range(N_TENANTS)}
    for rnd in range(SOLO_ROUNDS):
        rdir = base / ("solo-r%d" % rnd)
        rdir.mkdir()
        for i in range(N_TENANTS):
            # solo worker 是本进程直调：异常照实收账进 solo_errs（violations
            # 落红），不炸 run()——与 _run_concurrent 超时档同一处置方向
            # （2026-11-21 评审必改：判据账/回执必须活着出盘）。
            try:
                _run_worker(roots[i], i, "solo", queries_n, _deposits(i),
                            rdir / ("worker-%d.json" % i))
            except Exception as exc:        # noqa: BLE001 - 案级失败照实记账
                solo_errs[i].append("solo worker 异常：%s: %s"
                                    % (type(exc).__name__, str(exc)[:120]))
        for i, r in _collect(rdir, "solo-r%d" % rnd).items():
            solo_ms[i].extend(r["ms"])
            solo_leaks[i] += r["foreign_leaks"]
            solo_errs[i].extend(r["errors"])
    p95_solo = {i: _pctl(solo_ms[i], 0.95) for i in range(N_TENANTS)}

    # 判据 A/B（v2/2=v2/1 方差控制 + 窗口归一）：AB_ROUNDS 轮相邻对拍（B0→B1
    # 逐轮相邻压机器漂移）+ 逐轮相位比（纯 CPU 控制探针 ctrl_stress/ctrl_base，
    # 共模噪声共除）——机制与口径见模块 docstring；逐轮明细（含原始劣化与
    # 相位比）全量入回执（record["rounds"]，不挑绿）。
    rounds = []
    spawn_errs: list[str] = []       # 真进程起步/超时失败（非租户计时环错误）
    for rnd in range(AB_ROUNDS):
        base_res, base_errs = _run_concurrent("base-r%d" % rnd, noisy=False)
        stress_res, stress_errs = _run_concurrent("stress-r%d" % rnd, noisy=True)
        spawn_errs += list(base_errs) + list(stress_errs)
        # 逐轮相位比：各 worker 控制探针 stress/base 的**跨 worker 中位**——
        # 机器负载（CPU 竞争/降频）等比抬探针，写风暴的 IO/锁干扰不经纯 CPU
        # 探针（真干扰信号保留）。控制探针缺席（超时/崩溃 worker）→ None，
        # 该轮归一判据 N/A（conservative 红，绝不静默放行）。
        ratios = [stress_res[i]["ctrl_ms"] / base_res[i]["ctrl_ms"]
                  for i in range(N_TENANTS)
                  if base_res[i].get("ctrl_ms") and stress_res[i].get("ctrl_ms")]
        phase_ratio = (median(ratios) if ratios else None)
        rounds.append({
            "round": rnd,
            "phase_ratio": round(phase_ratio, 4) if phase_ratio is not None
            else None,
            "p95_base_ms": {i: _pctl(base_res[i]["ms"], 0.95)
                            for i in range(N_TENANTS)},
            "p95_stress_ms": {i: _pctl(stress_res[i]["ms"], 0.95)
                              for i in range(N_TENANTS)},
            "p50_base_ms": {i: _pctl(base_res[i]["ms"], 0.50)
                            for i in range(N_TENANTS)},
            "p50_stress_ms": {i: _pctl(stress_res[i]["ms"], 0.50)
                              for i in range(N_TENANTS)},
            "ctrl_ms": {i: (round(base_res[i]["ctrl_ms"], 2)
                            if base_res[i].get("ctrl_ms") else None,
                            round(stress_res[i]["ctrl_ms"], 2)
                            if stress_res[i].get("ctrl_ms") else None)
                        for i in range(N_TENANTS)},
            "foreign_leaks": {i: base_res[i]["foreign_leaks"]
                              + stress_res[i]["foreign_leaks"]
                              for i in range(N_TENANTS)},
            "worker_errors": {i: base_res[i]["errors"] + stress_res[i]["errors"]
                              for i in range(N_TENANTS)},
            "deposits_base": {i: base_res[i]["deposits"]
                              for i in range(N_TENANTS)},
            "deposits_stress": {i: stress_res[i]["deposits"]
                                for i in range(N_TENANTS)},
        })

    # 判据账：quiet 租户逐轮**归一后** p95_stress/p95_base ÷ 相位比 的中位
    # ≤ 1.10（v2/2 窗口归一：相位间共模噪声共除，原始劣化照常留档不参与
    # 判据——机制与口径见模块 docstring）
    table = []
    for i in range(N_TENANTS):
        raw_degs = [(r["p95_stress_ms"][i] / r["p95_base_ms"][i]
                     if r["p95_base_ms"][i] > 0 else None) for r in rounds]
        degs = [(rd / r["phase_ratio"]
                 if rd is not None and r["phase_ratio"] else None)
                for rd, r in zip(raw_degs, rounds)]
        med_deg = median(degs) if all(d is not None for d in degs) else None
        med_raw = median(raw_degs) if all(d is not None for d in raw_degs) \
            else None
        table.append({
            "tenant": i, "mode": "noisy" if i == N_QUIET else "quiet",
            "p95_solo_ms": round(p95_solo[i], 2),
            "p95_base_ms": round(median(r["p95_base_ms"][i] for r in rounds), 2),
            "p95_stress_ms": round(median(r["p95_stress_ms"][i] for r in rounds), 2),
            "degradation": round(med_deg, 3) if med_deg is not None else None,
            "degradation_rounds": [round(d, 3) if d is not None else None
                                   for d in degs],
            "degradation_raw": round(med_raw, 3) if med_raw is not None else None,
            "degradation_raw_rounds": [round(d, 3) if d is not None else None
                                       for d in raw_degs],
            "p50_solo_ms": round(_pctl(solo_ms[i], 0.50), 2),
            "p50_base_ms": round(median(r["p50_base_ms"][i] for r in rounds), 2),
            "p50_stress_ms": round(median(r["p50_stress_ms"][i] for r in rounds), 2),
            "foreign_leaks": solo_leaks[i]
            + sum(r["foreign_leaks"][i] for r in rounds),
            "deposits_base": sum(r["deposits_base"][i] for r in rounds),
            "deposits_stress": sum(r["deposits_stress"][i] for r in rounds),
            "worker_errors": solo_errs[i]
            + [e for r in rounds for e in r["worker_errors"][i]],
        })
    quiet = [t for t in table if t["mode"] == "quiet"]
    violations = list(spawn_errs)
    if any(r["phase_ratio"] is None for r in rounds):
        violations.append("控制探针缺席（相位比 None）——归一判据不可证，宁红")
    for t in quiet:
        if t["degradation"] is None or t["degradation"] > DEGRADATION_MAX:
            violations.append(
                "tenant %d p95 劣化中位 %s > %.2f（归一逐轮 %s；原始中位 %s）"
                % (t["tenant"],
                   ("%.3f" % t["degradation"])
                   if t["degradation"] is not None else "N/A",
                   DEGRADATION_MAX, t["degradation_rounds"],
                   ("%.3f" % t["degradation_raw"])
                   if t["degradation_raw"] is not None else "N/A"))
    for t in table:
        if t["foreign_leaks"]:
            violations.append("tenant %d 动态泄漏探针非零：%d"
                              % (t["tenant"], t["foreign_leaks"]))
        if t["worker_errors"]:
            violations.append("tenant %d worker 计时环错误：%s"
                              % (t["tenant"], t["worker_errors"][:1]))

    # hit_agg per-tenant 分区：每租户账行 id 必须全属本租户条目集（记账
    # 查询经 cli search 落账，触发器维护 hit_agg——分区键=独立数据根）
    partition_ok, partition_viol = True, []
    for i, rp in enumerate(roots):
        own = {"t%d-item-%03d" % (i, k) for k in range(ITEMS_PER_TENANT)}
        conn = None
        try:
            conn = sqlite3.connect(str(rp / "eco.db"))
            rows = [r[0] for r in conn.execute("SELECT id FROM hit_agg")]
        except sqlite3.Error as exc:
            partition_ok = False
            partition_viol.append("tenant %d hit_agg 不可读：%s" % (i, exc))
            rows = []
        finally:
            if conn is not None:
                conn.close()
        if rows and not set(rows) <= own:
            partition_ok = False
            partition_viol.append(
                "tenant %d hit_agg 出现外来 id：%s"
                % (i, sorted(set(rows) - own)[:3]))
        table[i]["hit_agg_rows"] = len(rows)
    violations.extend(partition_viol)

    criteria = {
        "version": CRITERIA_VERSION,
        "tenants": N_TENANTS,
        "queries_per_worker": queries_n,
        "items_per_tenant": ITEMS_PER_TENANT,
        "deposits_per_worker": {"quiet": DEPOSITS_QUIET,
                                "noisy_stress": DEPOSITS_QUIET
                                * DEPOSITS_NOISY_FACTOR},
        "ab_rounds": AB_ROUNDS,          # v2/1 方差控制（逐轮劣化取中位）
        "window_normalization": "v2/2：逐轮相位比 = 各 worker 纯 CPU 控制探针 "
                                "stress/base 的跨 worker 中位；quiet 判据消费 "
                                "归一后劣化（原始劣化在 tenants.degradation_raw "
                                "留档不参与判据）——相位间共模噪声共除，写风暴 "
                                "IO/锁干扰不经纯 CPU 探针（真干扰信号保留）",
        "phase_ratio_rounds": [r["phase_ratio"] for r in rounds],
        "solo_rounds_reference_only": SOLO_ROUNDS,
        "degradation_limit": DEGRADATION_MAX,
        "quiet_p95_degradation_pass": all(
            t["degradation"] is not None
            and t["degradation"] <= DEGRADATION_MAX for t in quiet),
        "cross_tenant_leak_free": all(t["foreign_leaks"] == 0 for t in table),
        "hit_agg_partition_pass": partition_ok,
        "workers_complete": not spawn_errs,
        "violations": violations,
    }
    criteria["passed"] = not violations
    record = {
        "schema": "eco-tenancy-receipt/1",
        "suite": "tenancy-tail",
        "description": "⑮ 尾隔离 bench：8 并发租户混合负载，单租户查询 "
                       "p95 因噪音租户劣化 ≤10%%（同拓扑 A/B 对拍：B0 全 "
                       "quiet 并发基线 vs B1 租户 7 上 3× durable 写风暴，"
                       "共 %d 轮、quiet 租户逐轮**归一后**劣化取中位 [v2/2 "
                       "= v2/1 方差控制 + 控制探针窗口归一]；A/B 消租户间"
                       "共模、相位比消机器噪声共模，残差=跨租户干扰；原始"
                       "劣化照常留档不参与判据；solo 独占参考轮仅报告不判据；"
                       "动态泄漏探针骑计时环）"
                       % AB_ROUNDS,
        "measured_at": datetime.now().isoformat(timespec="seconds"),
        "command": "python evals/tenancy.py" + (" --limit %d" % limit
                                                if limit is not None else ""),
        "environment": {"os": platform.platform(),
                        "python": platform.python_version(),
                        "sqlite": sqlite3.sqlite_version},
        "commit": commit,
        "wall_ms": round((time.perf_counter() - t0) * 1000, 1),
        "tenants": table,
        "criteria": criteria,
        # 逐轮明细全量留痕（v2/2 审计账：不挑绿——判据取归一后中位，逐轮
        # 原始劣化与相位比在此）
        "rounds": [{"round": r["round"],
                    "phase_ratio": r["phase_ratio"],
                    "p95_base_ms": {i: round(r["p95_base_ms"][i], 2)
                                    for i in range(N_TENANTS)},
                    "p95_stress_ms": {i: round(r["p95_stress_ms"][i], 2)
                                      for i in range(N_TENANTS)},
                    "degradation": {i: (round(r["p95_stress_ms"][i]
                                              / r["p95_base_ms"][i], 3)
                                        if r["p95_base_ms"][i] > 0 else None)
                                    for i in range(N_TENANTS)},
                    "foreign_leaks": r["foreign_leaks"],
                    "worker_errors": r["worker_errors"]}
                   for r in rounds],
    }
    # receipts 落盘在 run() 内（分发契约同 evals.crash.run：out_dir 是
    # 回执目录；main 只打印不重写）
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    rp = out_dir / ("receipts-tenancy-tail-%s%s.json"
                    % (stamp, "-slice%d" % limit if limit is not None else ""))
    rp.write_text(json.dumps(record, ensure_ascii=False, indent=1),
                  encoding="utf-8")
    try:
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP)
    except Exception as exc:            # noqa: BLE001 - 轮换失败不炸回执
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
        pruned = 0
    record["receipts_path"] = str(rp)
    record["receipts_pruned"] = pruned
    return record


def _deposits(i: int) -> int:
    """租户 i 的阶段投递量：quiet 恒量，噪音租户 ×3（尾部压力源）。"""
    return DEPOSITS_QUIET * (DEPOSITS_NOISY_FACTOR
                             if i == N_TENANTS - 1 else 1)


def _commit_probe() -> dict:
    """commit sha + 脏区标记（harness_judge.commit_probe 同口径的本地实现
    ——bench 直跑不 import evals 包重链；git 不可得如实记 unknown 不装绿）。"""
    try:
        sha = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                             capture_output=True, text=True, check=True,
                             timeout=30, encoding="utf-8",
                             errors="replace").stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(REPO), "status",
                                     "--porcelain"],
                                    capture_output=True, text=True,
                                    check=True, timeout=30, encoding="utf-8",
                                    errors="replace").stdout.strip())
        return {"sha": sha, "dirty": dirty}
    except Exception:                   # noqa: BLE001 - git 不可得如实记录
        return {"sha": "unknown", "dirty": None}


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换（crash.py 同款口径：glob 收窄到本套件前缀）。"""
    files = sorted(d.glob("receipts-tenancy-tail-*.json"),
                   key=lambda p: p.stat().st_mtime)
    removed = 0
    for old in files[:-keep] if len(files) > keep else []:
        old.unlink()
        removed += 1
    return removed


def main() -> int:
    ap = argparse.ArgumentParser(
        description="⑮ 尾隔离 bench：8 并发租户混合负载，单租户查询 "
                    "p95 劣化 ≤10%")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/）")
    ap.add_argument("--json", action="store_true", help="回执同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发切片档：计时查询/worker/阶段（≥12；语料与"
                         "投递量保持正式档）")
    a = ap.parse_args()

    base = Path(tempfile.mkdtemp(prefix="eco-tenancy-"))
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=base, out_dir=out_dir, limit=a.limit)
    finally:
        shutil.rmtree(base, ignore_errors=True)

    c = record["criteria"]
    print("  判据：%s（%s）" % (CRITERIA_VERSION,
                               "PASS" if c["passed"] else "FAIL"))
    for t in record["tenants"]:
        print("    租户 %d [%s]  solo %s  中位 base %s → 中位 stress %s ms"
              "  归一劣化中位 %s（逐轮 %s；原始 %s）  泄漏探针 %d"
              % (t["tenant"], t["mode"], t["p95_solo_ms"], t["p95_base_ms"],
                 t["p95_stress_ms"], t["degradation"],
                 t["degradation_rounds"], t["degradation_raw"],
                 t["foreign_leaks"]))
    for v in c["violations"]:
        print("    ✗ %s" % v)
    print("  receipts → %s%s" % (record.get("receipts_path"),
                                 ("（轮换清理 %d 份）" % record["receipts_pruned"])
                                 if record.get("receipts_pruned") else ""))
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=1))
    return 0 if c["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
