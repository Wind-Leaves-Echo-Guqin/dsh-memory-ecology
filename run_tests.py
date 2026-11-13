#!/usr/bin/env python3
"""run_tests.py —— 一条命令跑完全部测试（任一失败 → 退出码非 0）。

分组（与交付物一一对应）：
  1. core         tests/test_core.py          核心：四门/圈/包/数据安全
  2. plugin       plugin/test_plugin.mjs      插件：目录稳定/fail-open/多圈/渲染一致
  3. compat       tests/test_compat.py        与旧 Hermes 线数据面的兼容/只读挂载
  4. sa-contract  tests/test_sa_contract.py   sa 兼容契约：no-role 基线逐字节重放（必绿）
  5. regress      tests/test_regressions.py   回归（含多生态圈）
  6. equiv        tests/test_scanner_equivalence.py  版本扫描器 vs re/json 的等价 harness
  7. concurrency  tests/test_concurrency.py   多进程并发只追加（--fast 跳过）
  8. stability    tests/test_stability.py     稳定性
  9. mutation     tests/test_mutation.py      变异测试（证明前几套真的能抓 bug）——默认跑，`--no-mutation` 跳过
  10. eval-receipts tests/test_eval_receipts.py  评测回执契约：必填/锚点/星号 + 判不可得回写队列（㊴/㉓）
  11. eval-registry tests/test_eval_registry.py  评测注册表契约：registry.json 与 schema/常量互证
  12. eval-freeze    tests/test_freeze_manifest.py    冻结协议契约：装配/幂等/漂移判据（M0-G2-3）
  13. eval-batch2    evals/datasets/fetch_batch2.py --check  二批 pinned sha256 + 回写队列断言（M0-G2-2）
  14. eval-batch1    evals/datasets/fetch_longmemeval.py / fetch_halumem.py --check
                                                  一批 pinned sha256 + 审计表↔PINNED 逐行断言（M0-G2-1）
  15. bench-guardrail tests/test_bench_guardrail.py  bench 护栏 2×：基线钉死/超限必红/新 target 必补基线行（M0-G3-2）

用法：
    python run_tests.py                    # 全量
    python run_tests.py --fast             # 跳过变异与并发（改一行代码时的快反馈）
    python run_tests.py --no-mutation      # 只跳过变异组
    python run_tests.py -k core            # 只跑名字含 core 的组

**假绿治理（S18，2026-11-05）**：「通过」与「没跑成」严格分开——
  - `-k` 匹配 0 组 → 红；
  - 交付组文件缺失 / 没有 node → 红（环境缺失不是合法跳过，打出 ✅ 就是撒谎）；
  - unittest 输出 `Ran 0 tests` → 红（整文件被 skip 的假绿拦截）；
  - 汇总横幅的版本号从 src/memory_ecology/__init__.py 读取，不再硬编码。
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
PY = sys.executable


def _bootstrap() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw/管道下可能没有 reconfigure
            pass


def child_env() -> dict:
    """子进程环境：UTF-8 + **摘掉宿主 MEMORY_ECOLOGY_ROOT**。

    测试全部自带沙盒；宿主的全局根反而可能把子进程指到真实生态根（那是最坏的一种
    "测试通过但写坏了生产数据"）。2026-10-26 起强制摘除。
    """
    env = os.environ.copy()
    env.pop("MEMORY_ECOLOGY_ROOT", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(REPO / "src")
    return env


GROUPS = [
    # 行形状 = (组名, 命令, cwd, 超时秒)。曾有第 5 元「always」标记是否必跑，
    # 但解包后从未被引用（--fast 跳过集另按组名硬编码）——形似开关实为死字段，
    # 2026-11-12 清掉：可跳过的组只在下方 slow/fast_skipped 点名，不藏元组位。
    ("core", [PY, str(REPO / "tests" / "test_core.py")], REPO, 300),
    ("plugin", ["node", str(REPO / "plugin" / "test_plugin.mjs")], REPO / "plugin", 300),
    ("compat", [PY, str(REPO / "tests" / "test_compat.py")], REPO, 300),
    # sa 兼容契约（与 C 仓 core/tests/test_sa_contract.py 同源）：no-role 基线
    # 逐字节重放现在必须全绿 + role 套件按真契约 enforcement（ROLE_PENDING 已翻
    # False）——「逐字节向后兼容」的受控执行点，任何实现改动后都要过这一关。
    ("sa-contract", [PY, str(REPO / "tests" / "test_sa_contract.py")], REPO, 300),
    ("regress", [PY, str(REPO / "tests" / "test_regressions.py")], REPO, 300),
    ("equiv", [PY, str(REPO / "tests" / "test_scanner_equivalence.py")], REPO, 300),
    ("concurrency", [PY, str(REPO / "tests" / "test_concurrency.py")], REPO, 300),
    ("stability", [PY, str(REPO / "tests" / "test_stability.py")], REPO, 900),
    ("mutation", [PY, str(REPO / "tests" / "test_mutation.py")], REPO, 1800),
    # 评测 harness 契约（M0-G1）：schema/registry 漂移只有这两套能拦，必须随
    # 全量门跑——不注册进来，python run_tests.py 就拦不住契约漂移。
    ("eval-receipts", [PY, str(REPO / "tests" / "test_eval_receipts.py")], REPO, 300),
    ("eval-registry", [PY, str(REPO / "tests" / "test_eval_registry.py")], REPO, 300),
    # 冻结协议契约（M0-G2-3）：manifest 装配/幂等/漂移判据只有这套能拦。
    ("eval-freeze", [PY, str(REPO / "tests" / "test_freeze_manifest.py")], REPO, 300),
    # 二批 pinned + 回写队列断言（M0-G2-2）：--check 离线，UNAVAILABLE ↔
    # writeback_queue.jsonl ↔ audit_batch2.md ↔ evals/receipts.DATASETS
    # 四处一致性漂移必红。exit 2=数据未下载（新克隆先跑一次下载）同样拦——
    # 门要的是「语料在位且账平」。
    ("eval-batch2", [PY, str(REPO / "evals" / "datasets" / "fetch_batch2.py"), "--check"],
     REPO, 120),
    # 一批 pinned（M0-G2-1）：--check 离线，2/2 sha256 + 审计表↔PINNED 逐行断言
    # （执行抄本↔判定源漂移必红；评审必改：该断言此前只有手工 --check 才跑，
    # 全量门拦不住批1 漂移，与批2 口径不对称）。exit 2=数据未下载（新克隆先跑
    # 一次下载）同样拦——门要的是「语料在位且账平」，与 eval-batch2 同款。
    ("eval-batch1-longmemeval",
     [PY, str(REPO / "evals" / "datasets" / "fetch_longmemeval.py"), "--check"],
     REPO, 120),
    ("eval-batch1-halumem",
     [PY, str(REPO / "evals" / "datasets" / "fetch_halumem.py"), "--check"],
     REPO, 120),
    # bench 护栏 2×（M0-G3-2）：基线/护栏判据漂移只有这套能拦——ms<0 失败行、
    # 超 2× 基线+slack、实测行在基线无对应行（新 target 未同步扩基线）都必红；
    # 不注册进来，python run_tests.py 拦不住基线与护栏漂移（护栏只能靠手工跑）。
    ("bench-guardrail", [PY, str(REPO / "tests" / "test_bench_guardrail.py")], REPO, 300),
]
# 观测舱测试**不在本仓库**：GUI 真源是 companion 仓库（C:/Users/qy160/dsh-memory-ecology）
# 的 `integrations/gui-v3`（Vite/React，构建产物 dist 不入库），其断言随那个仓库
# 自己的测试跑。这里曾经有一组 `gui` 指向本仓库的 `gui/`（我一度把服务端复制过来，
# 目标错了），那份已归档到 `_archive/gui-wrong-target-v0.4/`，测试组同步移除——
# 留着它只会指向一个不存在的目录并超时（实测 300s 超时）。


def main() -> int:
    _bootstrap()
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="跳过变异与并发（快反馈）")
    ap.add_argument("--no-mutation", action="store_true",
                    help="只跳过变异组（docstring 曾承诺、argparse 曾漏掉）")
    ap.add_argument("-k", default="", help="只跑名字含该串的组")
    args = ap.parse_args()
    # 跳过集按组名点名（--fast=变异+并发、--no-mutation=变异，与上方用法承诺
    # 逐字一致）：这是唯一真源，GROUPS 行里没有跳过开关位。
    slow = {"mutation", "concurrency"}
    fast_skipped = {"mutation"} if args.no_mutation else set()
    if args.fast:
        fast_skipped |= slow
    results = []
    print("=" * 72)
    try:
        sys.path.insert(0, str(REPO / "src"))
        from memory_ecology import __version__
    except Exception:  # noqa: BLE001 - 横幅版本号拿不到不该挡住测试本身
        __version__ = "unknown"
    print("记忆生态 v%s · 全量测试" % __version__)
    print("=" * 72)
    matched = 0
    env_missing: list[str] = []
    zero_case: list[str] = []
    for name, cmd, cwd, timeout in GROUPS:
        if args.k and args.k not in name:
            continue
        matched += 1
        if name in fast_skipped:
            print("▶ %-12s 跳过（--fast / --no-mutation）" % name)
            continue
        path = Path(cmd[1] if cmd[0] == PY else cmd[1])
        if not path.is_file():
            # S18-b：文件缺失曾打出「全部通过 ✅」——交付组文件缺失是部署
            # 事故，必须红，不是合法跳过。
            print("▶ %-12s ❌ 文件不存在：%s" % (name, path))
            env_missing.append(name)
            continue
        if cmd[0] == "node":
            try:
                subprocess.run(["node", "--version"], capture_output=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                # S18-c：没有 node 曾打出「全部通过 ✅」——核心交付组没跑成
                # 的运行不完整，同样必须红。
                print("▶ %-12s ❌ 没有 node（插件组无法运行）" % name)
                env_missing.append(name)
                continue
        t0 = time.time()
        print("▶ %-12s" % name, end="", flush=True)
        try:
            r = subprocess.run(cmd, cwd=str(cwd), env=child_env(), timeout=timeout,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            dt = time.time() - t0
            ok = r.returncode == 0
            allout = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
            fails = [x.strip() for x in allout
                     if x.lstrip().startswith(("FAIL:", "ERROR:"))]
            tail = fails[:8] if fails else allout[-4:]
            # S18-d：unittest 整文件被 skip 时 exit 0 但 `Ran 0 tests`——假绿拦截。
            m = re.search(r"Ran (\d+) tests?", "\n".join(allout))
            if ok and m and int(m.group(1)) == 0:
                ok = False
                zero_case.append(name)
                tail = ["假绿拦截：exit=0 但 Ran 0 tests（整组被 skip / 未收集）"]
            print("\r✅ %-12s %5.1fs" % (name, dt) if ok
                  else "\r❌ %-12s %5.1fs (exit=%s)" % (name, dt, r.returncode))
            if not ok:
                for line in tail:
                    print("     " + line)
            results.append((name, ok, "\n".join(tail)))
        except subprocess.TimeoutExpired:
            print("\r⌛ %-12s 超时（>%ss）" % (name, timeout))
            results.append((name, False, "timeout"))

    print()
    ran = [r for r in results if r[1] is not None]
    bad = [r for r in ran if not r[1]]
    fast_skipped_n = len(fast_skipped)
    print("=" * 72)
    print("汇总: %d/%d 通过，%d 失败，%d 预期跳过，%d 环境缺失，%d 空转拦截"
          % (len(ran) - len(bad), len(ran), len(bad), fast_skipped_n,
             len(env_missing), len(zero_case)))
    if bad:
        print("失败组：" + "、".join(n for n, _, _ in bad))
    if env_missing:
        print("环境缺失组：" + "、".join(env_missing))
    if zero_case:
        print("空转拦截组：" + "、".join(zero_case))
    if matched == 0:
        print("❌ -k %r 没有匹配到任何组（S18-a：0 组匹配不许报绿）" % args.k)
        return 1
    all_green = not bad and not env_missing and not zero_case
    print("全部通过 ✅" if all_green else "有失败 ❌")
    return 0 if all_green else 1


if __name__ == "__main__":
    sys.exit(main())
