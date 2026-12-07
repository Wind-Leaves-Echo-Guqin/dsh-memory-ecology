#!/usr/bin/env python3
"""eval —— 统一评测 runner（蓝图 ㊴：in-repo 可复现评测 harness · M0-G1-1）。

套件与数据集全部注册在仓库根 ``evals/`` 包里——本文件只是薄壳：定名单、种沙盒、
跑 warm/cold 双档、产出 receipts。套件数据、prompt/解析器版本、答题模型锚点
的**唯一事实源**都在 ``evals/__init__.py``，这里不持有第二份口径（同 measure.py
薄壳的立场：两处写同一口径必然漂移）。

两档：
  python tools/eval.py --suite smoke          # 固定子集档（具名套件，可多值逗号分隔）
  python tools/eval.py --suite all            # 全集档（所有具名套件任务的并集）
未注册的套件名一律拒绝（exit 2），不猜、不静默跳过——receipts 的 suite 字段
必须能与 evals.SUITES 对上账。

外部套件分发（M1-G4-2 授权改动）：--suite 的名字全部命中显式分发面
_EXTERNAL_SUITE_MODULES 时分发到 ``evals/<模块>.run(root=, out_dir=, limit=)``
（longmemeval-s / longmemeval-v2 / halumem / ablation；种子/检索/判定/receipts
由套件模块经 evals.harness_judge 自管，本文件只做沙盒与调度、不持有第二份
口径）。分发不成立（混内置套件/all/未注册名）原样落回主管线原语义——未注册
套件名一律拒绝（exit 2），不猜、不静默跳过。

receipts（默认写 evals/receipts/，--out 可改）固定含：
  commit sha（+ 脏区标记）/ 平台与硬件 / dataset sha256 与版本 / 答题模型 id /
  prompt 版本 / 解析器版本 / warm+cold 双跑结果。必填字段契约的**单源**是
  evals/schema.json（校验走 evals.receipts.validate_receipts）——不过契约的
  回执不许落地，绝不静默发布坏回执。蓝图 ㊴ 上限表的全字段。

红线（同 bench.py，机制保证不靠自觉）：
  1. 进程启动即摘掉 MEMORY_ECOLOGY_ROOT / MEMORY_ECOLOGY_CONFIG /
     MEMORY_ECOLOGY_SIM_BACKEND / MEMORY_ECOLOGY_SEARCH_BACKEND；
  2. 默认临时沙盒根 + DSH_HOME 指进临时目录（--root 指定种子沙盒根时例外）；
  3. 沙盒数据由本进程从冻结数据集种入，正常退出与 atexit 双保险清理。

M0 口径注记：答题模型锚点是**合成替身**（脚本判定的检索基线，非 LLM），
receipts 如实带 placeholder 标——接真模型后只改 evals.ANSWER_MODEL 一处。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import io
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

import evals  # noqa: E402
from evals import receipts as receipts_contract  # noqa: E402  (契约单源在 evals/schema.json)
from memory_ecology import paths, store  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402
from memory_ecology import retrieve  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 根指针 + v3.5.0 检索面旗标
                                                     # （同 bench.py：宿主旗标
                                                     # 指挥评测档位——曾致回执
                                                     # 硬钉 mode=fts 却真跑 scan；
                                                     # 旗标启动即摘 + mode 实跑自证
                                                     # 双侧收口。2026-12-07 评审
                                                     # 必改：ECO_HOME 同摘，名单
                                                     # 与 quickstart_check 7 键
                                                     # 同款。TOKENIZER/MODELS
                                                     # 读取面已存在而消费方未接线，
                                                     # 接线当天会复刻同款失败类，
                                                     # 预摘净）

RUN_BASE: Path | None = None

# 回执磁盘保留窗口：每跑一次 eval 落一份 ~6KB 回执，无窗口会无限累积（评审实测
# 一天 37 份）且稀释 evals/receipts/ 目录信号——该目录同时承载必须入库的治理
# 留痕（writeback_queue.jsonl、样张 sample-*.json），回执工件只留最近 N 份。
RECEIPTS_KEEP = 50


def _setup_run_base() -> None:
    """进程级红线：摘宿主根指针 + 临时 RUN_BASE（同 bench.py _setup_run_base）。"""
    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-eval-run-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


# ── 沙盒与种数据 ──────────────────────────────────────────────────────

def init_root(root: Path) -> None:
    """自证建根（幂等；同 tests/test_core.py 的 cli_main 模式，进程内跑）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = cli_main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))


def seed_entries(root: Path) -> None:
    """冻结数据集 → detail 文件（生产形态 frontmatter，含 fp；backdate 过门③ 判 strong）。"""
    detail_dir = root / "memories" / "detail"
    created = (time.time() - 30 * 86400)
    for e in evals.entries_for_tasks([]):
        fm = {
            "id": e["id"], "type": e.get("type", "semantic"),
            "status": "active", "fate": "retained", "scope": "global",
            "created": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(created)),
            "first_seen": time.strftime("%Y-%m-%d", time.gmtime(created)),
            "last_seen": time.strftime("%Y-%m-%d", time.gmtime(created)),
            "last_verified": time.strftime("%Y-%m-%d", time.gmtime(created)),
            "occurrences": "1", "session_count": "1", "sessions": "",
            "fp": store.candidate_fp("global", e["body"])[0],
            "source": "eval-seed", "superseded_by": "",
            "superseded_reason": "", "superseded_at": "",
        }
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


# ── 跑法（prompt/1 与 parser/1 的口径实现，版本锚点在 evals）─────────

def _run_pass(items: list[dict], tasks: list[dict]) -> list[dict]:
    """一遍任务：提问→检索（prompt/1 口径）→判定（parser/1 口径）。

    返回逐任务记录：hit@1 / hit@K / 期望条目的名次（1-based，未进窗口为 null）+
    单题毫秒 + 实跑检索档（backend）。
    """
    out = []
    for t in tasks:
        t0 = time.perf_counter()
        meta: dict = {}   # 通道账出口（retrieve.search 契约）：档位逐题自证
        results = retrieve.search(items, t["query"],
                                  limit=max(evals.HIT_K, retrieve.SEARCH_DEFAULT),
                                  meta=meta)
        ms = (time.perf_counter() - t0) * 1000.0
        ids = [r["id"] for r in results]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        out.append({
            "task": t["id"], "query": t["query"], "expect": t["expect"],
            "hit1": rank == 1, "hitk": rank is not None and rank <= evals.HIT_K,
            "rank": rank, "ms": round(ms, 3),
            "backend": meta.get("backend"),   # 评审必改收口：回执 mode 的自证源
                                              # （旧版硬钉 "fts"，真跑 scan 时谎报）
        })
    return out


def _pass_summary(rows: list[dict]) -> dict:
    n = len(rows)
    hit1 = sum(1 for r in rows if r["hit1"])
    hitk = sum(1 for r in rows if r["hitk"])
    return {
        "queries": n,
        "hit@1": round(hit1 / n, 4) if n else None,
        "hit@%d" % evals.HIT_K: round(hitk / n, 4) if n else None,
        "ms_median": round(statistics.median(r["ms"] for r in rows), 3) if n else None,
    }


# ── receipts 字段（契约单源 = evals/schema.json；本文件只装配）────────

def _commit() -> dict:
    """仓库 commit（sha + 脏区标记）。git 不可得时如实记 null 不编，why 随行带回。

    commit 是 schema.json 必填字段——sha 为 null 的 receipts 过不了
    validate_receipts。所以 main 在**跑题之前**先探测一次（fail-fast，不让
    10 题白跑后才报「缺必填字段 commit」），sha 为 null 直接 exit 1。
    """
    try:
        # 显式 encoding="utf-8"（run_tests.py 子进程同款）：GBK locale 主机上
        # 含非 ASCII 脏路径的 git status 输出按缺省码页解码即
        # UnicodeDecodeError→误报「git 不可得」（harness_judge.commit_probe
        # 同坑同修，评审必改；core.quotepath=false 下原始 UTF-8 直出）。
        sha = subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True, timeout=30,
            encoding="utf-8", errors="replace").stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "-C", str(REPO), "status", "--porcelain"],
            capture_output=True, text=True, check=True, timeout=30,
            encoding="utf-8", errors="replace").stdout.strip())
        return {"sha": sha, "dirty": dirty}
    except Exception as exc:  # noqa: BLE001 - why 带回给 fail-fast 报真实原因
        return {"sha": None, "dirty": None, "why": str(exc)[:120]}


def _platform() -> dict:
    return {
        "system": platform.system(), "release": platform.release(),
        "version": platform.version(), "machine": platform.machine(),
        "processor": platform.processor(), "cpu_count": os.cpu_count(),
        "python": sys.version.split()[0],
    }


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换（RECEIPTS_KEEP）：d 下 receipts-<prefix>-*.json 按 mtime 只留
    最近 keep 份。

    glob 收窄到本套件前缀（评审必改）：宽配 receipts-*.json 时多套件共用的
    receipts/ 目录是同一个 50 窗，任一套件跑满即连其他套件（含冻结基准的
    pinned 回执，gitignored 审计物）一起按 mtime 删掉——删了即无对账凭据。
    收窄后各套件窗口互不相犯。入库留痕（writeback_queue.jsonl）与样张
    （sample-*.json）不在匹配内、绝不触碰；排序按 mtime 不按文件名——文件名
    以套件名开头（receipts-all-…/receipts-smoke-…），字典序≠时间序。
    返回删除数。
    """
    def _mtime(p: Path):
        try:
            return p.stat().st_mtime
        except OSError:          # 竞态消失（并发 eval 对手已删）——跳过不红
            return None
    files = sorted((p for p in d.glob("receipts-%s-*.json" % prefix)
                    if _mtime(p) is not None),
                   key=_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


# ── CLI ───────────────────────────────────────────────────────────────

# ── 外部套件分发（M1-G4-2 授权改动；evals/__init__.py 不动）──────────
#
# 蓝图 ① 行的三套件（longmemeval-s / longmemeval-v2 / halumem）+ 消融阶梯
#（ablation，M1-G4-2 授权落点）实现在 evals/，各自暴露
# run(*, root, out_dir, limit=None) -> dict（receipts 装配/校验/落盘由模块经
# evals.harness_judge 自管）。分发规则：--suite 的每个名字都必须命中下面的
# **显式分发面**才逐套件独立临时沙盒跑分；否则返回空 dict 落回主管线原语义
#（未注册名照旧由 parse_suites 报 exit 2）。判定/口径单源在套件模块，本文件
# 只做沙盒与调度，不持有第二份。
#
# 评审必改：旧实现按「连字符→下划线 import 成功即准入 + removesuffix("_s")
# 别名回退」分发——halumem_s / 裸 longmemeval 照跑（击穿「未注册套件名一律
# 拒绝」不变量，回执 suite 标签还与命令行输入不一致），且任何未来长出 run()
# 的 evals.* 自动进分发面。现在准入 = 显式白名单，不猜。

_EXTERNAL_SUITE_MODULES = {
    # 套件名 → evals 模块名。唯一不等名映射是 longmemeval-s→longmemeval：
    # 模块名不带档位后缀（audit_batch1 一批语料族文件名口径），M 档未钉。
    "longmemeval-s": "longmemeval",
    "longmemeval-v2": "longmemeval_v2",
    "halumem": "halumem",
    "ablation": "ablation",
    "multihop": "multihop",   # ③ 双对照 eval（registry ③ 命令=--suite multihop；
                              # M2-G2-2 授权登记——模块同名，无别名映射）
    "sea-ablation": "sea_ablation",   # 海消融对照（开 vs 关；M2-G3-2 授权登记——
                                      # 套件名连字符→模块名下划线，无别名回退）。
                                      # registry 无此行=显式搁置非缺席（2026-11-30
                                      # 评审登记）：蓝图 §9 r3 无此维、恰 47 维是
                                      # 冻结对账面（registry.validate 拦增删维），
                                      # 落行=解冻，待蓝图升级批次合轴——本分发面
                                      # +run_tests.py eval-sea-ablation 组是其
                                      # 命令单源
    "blast-radius": "blast",  # ㊱ 变更影响分析（registry ㊱ 命令=--suite
                              # blast-radius；M2-G3-1 授权登记——模块同名）
    "blast": "blast",         # ㊱ 别名（工作项 M2-G3-1 最小验证入口 --suite
                              # blast；registry ㊱ 正名 blast-radius，2026-11-16
                              # 命名不一致由本注记显式声明——已披露别名）
    "dream-delta": "dream_delta",   # ⑧ 双档对账门（registry ⑧ 命令=--suite
                              # dream-delta；M3-G1-2 授权自注册——套件名
                              # 连字符→模块名下划线，无别名回退）
    "dedup": "dedup",         # ⑨ 去重 P/R+分档 F1（registry ⑨ 命令=--suite
                              # dedup；M3-G2-1 授权自注册——「谁家的套件
                              # 谁注册」先例，模块同名，无别名回退）
    "decay-sweep": "decay_sweep",   # ④ 三因子 salience 网格+门④ 衰减序
                              # （registry ④ 命令=--suite decay-sweep；
                              # M3-G3-3 授权自注册——套件名连字符→模块名
                              # 下划线，无别名回退）
    "contradictions": "contradictions",   # ⑤ 矛盾处理与一致性（registry ⑤ 命令=
                              # --suite contradictions；M3-G3-2 授权自注册——
                              # 同 G1-2/G2-1/G3-3「谁家的套件谁注册」先例，
                              # 模块同名，无别名回退）
    "task-continuation": "task_continuation",   # ⑱ agent 任务记忆内部任务集 v1
                              # （registry ⑱ 命令=--suite task-continuation；
                              # M4-G3-1 授权自注册，M4-G3-2 并行注册的同名行经
                              # 仲裁撤下归一——套件名属冻结判定基准持有方，
                              # evals/task_continuation.py=任务集+判定脚本单源；
                              # A/B runner（evals.ab_agent）改由判定脚本出口取
                              # 判定，不自建第二套。套件名连字符→模块名下划线，
                              # 无别名回退）
    "pii": "pii",             # ⑯ PII 红队集三指标 eval（registry ⑯ 命令=
                              # --suite pii；M5-G1-2 授权自注册——同 G2-1/
                              # G3-2/G3-3「谁家的套件谁注册」先例，模块同名，
                              # 无别名回退）
    "crash": "crash",         # ⑰ 数据安全与防写坏 crash 注入 ×1,000 property
                              # eval（registry ⑰ 命令=--suite crash；M5-G3-4
                              # 授权自注册——同上「谁家的套件谁注册」先例，
                              # 模块同名，无别名回退）
    "bootstrap": "bootstrap",  # ㊵ 团队冷启动（registry ㊵ 命令=--suite bootstrap；
                              # M6-G2-4 授权自注册（dwfq-d6110370-1）——同上
                              # 「谁家的套件谁注册」先例，模块同名，无别名回退）
    "curriculum": "curriculum",  # ㊼ 自动课程（registry ㊼ 命令=--suite curriculum；
                              # M7-G1-2 授权自注册（dwfq-83f5e66e-2）——同上
                              # 「谁家的套件谁注册」先例，模块同名，无别名回退）
    "skills": "skills",       # ⑬ 技能蒸馏闭环（registry ⑬ 命令=--suite skills；
                              # M7-G1-1 授权自注册（dwfq-83f5e66e-1）——同上
                              # 「谁家的套件谁注册」先例，模块同名，无别名回退）
    "poignancy": "poignancy",  # ㊻ 任务显著性三源赋值（registry ㊻ 命令=
                              # --suite poignancy；M7-G2-3 授权自注册——授权=
                              # 先例链「谁家的套件谁注册」（M3-G2-1→M5-G1-2→
                              # M6-G2-4→M7-G1 系列）+ 工作项 M7-G2-3 自含权限；
                              # **无 dwfq 号**——dwfq 号仅在实施者升级提问时
                              # 签发，本处按先例直接落地未升级（2026-11-23
                              # 评审必改补注记，授权路线以此为准）。模块同名，
                              # 无别名回退）
    "persona": "persona",     # ⑭ 工作区画像（registry ⑭ 命令=--suite persona；
                              # M7-G2-1 授权自注册——授权=先例链「谁家的套件
                              # 谁注册」（M3-G2-1→M5-G1-2→M6-G2-4→M7-G1 系列）
                              # + 工作项 M7-G2-1 自含权限；**无 dwfq 号**——
                              # dwfq 号仅在实施者升级提问时签发，本处按先例
                              # 直接落地未升级（2026-11-23 评审必改补注记，
                              # 授权路线以此为准）。模块同名，无别名回退；
                              # 工作项最小验证命令即
                              # --suite persona，机制层 src/memory_ecology/
                              # persona.py，判据面见 evals/persona.py docstring）
    "evolve": "evolve",       # ㊲ 检索配置自进化·五步闭环（registry ㊲ 命令=
                              # --suite evolve；M8-G1-1 授权自注册——同上
                              # 「谁家的套件谁注册」先例，模块同名，无别名
                              # 回退；机制层 src/memory_ecology/evolve.py，
                              # 判据面见 evals/evolve.py docstring）
    "instinct": "instinct",   # ㊷ 习惯置信度学习（registry ㊷ 命令=--suite
                              # instinct；M7-G2-2 授权自注册（dwfq-ce38dc52-1）
                              # ——同上「谁家的套件谁注册」先例，模块同名，
                              # 无别名回退）
    "screenqa": "screenqa",   # ㊳ 屏幕活动/视觉记忆（registry ㊳ 命令=--suite
                              # screenqa；M7-G3-2 授权自注册——授权=先例链
                              # 「谁家的套件谁注册」（M3-G2-1→M7-G2 系列）+
                              # 工作项最小验证命令即 --suite screenqa（自含
                              # 权限，persona 同款注记）；**无 dwfq 号**——
                              # dwfq 号仅在实施者升级提问时签发。模块同名，
                              # 无别名回退；机制层 src/memory_ecology/
                              # screenforensics.py，判据面见 evals/screenqa.py
                              # docstring；规模轴速率由 G3-1
                              # bench attachment_retention@20k 出数）
    "multimodal": "multimodal",  # ⑫ 跨模态记忆（registry ⑫ 命令=--suite
                              # multimodal；M7-G3-1 授权自注册——授权=先例链
                              # 「谁家的套件谁注册」（M3-G2-1→M7-G2 系列）+
                              # 工作项自含权限（persona 同款注记）；**无 dwfq
                              # 号**——dwfq 号仅在实施者升级提问时签发。模块
                              # 同名，无别名回退；机制层 src/memory_ecology/
                              # attachment.py，判据面见 evals/multimodal.py
                              # docstring；规模轴速率由本项 bench
                              # attachment_ingest@20k / attachment_retention@20k
                              # 出数）
    "model-tiers": "model_tiers",  # ㉛ 三档对照表（registry ㉛ 命令=--suite
                              # model-tiers；M7-G4-2 授权自注册——授权=先例
                              # 链「谁家的套件谁注册」（M3-G2-1→M7-G3 系列）
                              # + 工作项最小验证命令即 --suite model-tiers
                              # （自含权限，persona 同款注记）；**无 dwfq
                              # 号**——dwfq 号仅在实施者升级提问时签发。模块
                              # 同名（连字符→下划线），无别名回退；机制层
                              # training/（冻结数据+两件判别模型训练 recipe
                              # +开放权重），判据面见 evals/model_tiers.py
                              # docstring）
    "multilingual": "multilingual",  # ㊶ 多语言端到端保留（registry ㊶ 命令=
                              # --suite multilingual；M7-G4-5 授权自注册——授权=
                              # 先例链「谁家的套件谁注册」（M3-G2-1→M7-G3 系列）
                              # + 工作项自含权限（persona 同款注记）；**无 dwfq
                              # 号**——dwfq 号仅在实施者升级提问时签发。模块同名，
                              # 无别名回退；机制层 src/memory_ecology/tokenize.py，
                              # 判据面见 evals/multilingual.py docstring）
    "xafs": "xafs_harness",   # ㊺ xAFS token 效率·公开 harness（registry ㊺ 命令=
                              # --suite xafs；M7-G4-4 授权自注册 dwfq-ce38dc52-1
                              # ——同上「谁家的套件谁注册」先例。模块名不等：
                              # xafs→evals.xafs_harness（蓝图 ㊺ 原文「evals/xafs
                              # 入仓」的 harness 主体，supermemory 同台适配器
                              # evals/adapters_supermemory.py 由其消费），无别名
                              # 回退；机制层 src/memory_ecology/inject.py 组装
                              # 管线，判据面见 evals/xafs_harness.py docstring）
    "selfimprove": "selfimprove",  # ㊹ 自改进 harness（registry ㊹ 命令=
                              # --suite selfimprove；M8-G2-3 授权自注册——授权=
                              # 先例链「谁家的套件谁注册」（M3-G2-1→M8-G1-1）+
                              # 工作项最小验证命令即 --suite selfimprove（自含
                              # 权限，persona 同款注记）；**无 dwfq 号**——
                              # dwfq 号仅在实施者升级提问时签发。模块同名，无
                              # 别名回退；机制面=evolve_config/evolve/recipe/
                              # review（四级补丁的已落库面），判据面见
                              # evals/selfimprove.py docstring；语料
                              # evals/corpora/improve_tasks_v1/）
    "skill-refresh": "skill_refresh",  # ⑬续 技能翻新闭环两期漂移量化门
                              # （registry ⑬续 命令=--suite skill-refresh；
                              # M9-G2 组修批授权自注册——授权=该评审必改条目
                              # 本身（七判据此前不在任何闸内，判据漂移全量门
                              # 拦不住——S18-a「契约/判据测试必须入组」家族，
                              # 注册授权=条目本身的 eval-skills/eval-persona
                              # 等十二套件先例）。模块同名（连字符→下划线），
                              # 无别名回退；机制层 src/memory_ecology/
                              # skill_refresh.py，判据面见 evals/skill_refresh.
                              # py docstring；语料 evals/corpus/
                              # skill_refresh_v1.jsonl）
}


def _external_suites(raw: str) -> dict:
    """--suite → {套件名: 模块}。仅当全部名字都命中显式分发面
    _EXTERNAL_SUITE_MODULES 时非空（内置套件名/all 都不在面上 → {}，原语义
    接管，未注册名由 parse_suites 报 exit 2）。

    已注册名模块却坏（import 失败/无 run()）不回退主管线——那会把已注册名
    谎报成「未注册套件」exit 2，报因全错；RuntimeError 带真因，main 转 ❌。"""
    import importlib
    names = [s.strip() for s in raw.split(",") if s.strip()]
    if not names or any(n not in _EXTERNAL_SUITE_MODULES for n in names):
        return {}
    mods = {}
    for n in names:
        try:
            mod = importlib.import_module("evals.%s" % _EXTERNAL_SUITE_MODULES[n])
        except Exception as exc:  # noqa: BLE001 - why 带回给 main 的 fail-fast
            raise RuntimeError("外部套件 %s 已注册分发面但模块不可用：%s"
                               % (n, exc)) from exc
        if not hasattr(mod, "run"):
            raise RuntimeError("外部套件 %s 模块 evals.%s 无 run() 契约入口"
                               % (n, _EXTERNAL_SUITE_MODULES[n]))
        mods[n] = mod
    return mods


def _run_external(mods: dict, a: argparse.Namespace) -> int:
    """逐外部套件跑分。红线与主管线同款（_setup_run_base 摘根指针+临时
    RUN_BASE；atexit 双保险清理）；每套件独立临时沙盒（套件间零串台）。
    receipts 落 out_dir（--out 可改，此处 = **目录**语义），回执轮换同主管线。"""
    # --out 语义显式拆义（评审必改）：本档收**目录**（套件模块自装配 receipts-*
    # .json 文件名），主管线同旗标是文件路径。旧实现不校验，--out 指向已存在
    # 文件时套件 mkdir 落盘炸 WinError 183，被泛 except 包成「套件失败」exit 1，
    # 报因全误导——这里在进沙盒之前 fail-fast（exit 2 用法错），不让 N 题白跑。
    if a.out:
        out_dir = Path(a.out)
        if out_dir.suffix.lower() == ".json" or (out_dir.exists()
                                                 and not out_dir.is_dir()):
            print("❌ 外部套件分发下 --out 是回执**目录**（套件自装配 "
                  "receipts-<套件>-*.json 文件名），收到文件路径：%s\n"
                  "   要指文件请走主管线（内置套件/all）；外部套件请给目录"
                  % a.out, file=sys.stderr)
            return 2
    _setup_run_base()
    atexit.register(_cleanup_run_base)
    if a.root:
        print("❌ 外部套件分发不支持 --root（每套件独立临时沙盒，跑完即清）",
              file=sys.stderr)
        return 2
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    ok = True
    for name, mod in mods.items():
        sandbox = Path(tempfile.mkdtemp(prefix="eco-eval-%s-" % name, dir=RUN_BASE))
        print("== 外部套件 %s（沙盒 %s）" % (name, sandbox))
        try:
            summary = mod.run(root=sandbox, out_dir=out_dir,
                              limit=a.limit)
        except Exception as exc:  # noqa: BLE001 - 套件失败要报因，不静默吞
            print("❌ 套件 %s 失败：%s" % (name, exc), file=sys.stderr)
            ok = False
            continue
        # 判据账回读（评审必改）：套件抛异常只盖「运行失败」；判据 FAIL
        # （criteria.passed is False，如 pin=uncommitted/drifted、阈值未达）
        # 曾经照样打「完成」并 exit 0——官方分发路静默绿，只看退出码的消费方
        # 读起来与正式达成无异。回执里明确判 false 才置败（无 criteria 账的
        # 套件不误伤——账在不在由各套件契约自管）。
        criteria = summary.get("criteria") or {}
        if criteria.get("passed") is False:
            print("❌ 套件 %s 判据 FAIL：%s" % (
                name, criteria.get("version", "（无版本串）")), file=sys.stderr)
            ok = False
            continue
        scores = " ".join("%s=%s" % (k, v) for k, v in (summary.get("scores")
                                                        or {}).items())
        print("== %s 完成：%s（%s）" % (name, scores,
                                        summary.get("receipts_path", "")))
    try:
        pruned = sum(_prune_receipts(out_dir, RECEIPTS_KEEP, name)
                     for name in mods)   # 逐套件前缀轮换（glob 收窄，评审必改）
    except OSError as exc:
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
    else:
        if pruned:
            print("  receipts 轮换：清理 %d 份超出保留窗口（%d）的旧回执"
                  % (pruned, RECEIPTS_KEEP))
    return 0 if ok else 1


def parse_suites(raw: str) -> tuple[list[str], list[str], str]:
    """--suite 值 → (套件名, 任务名单, 档位)。名单校验不过抛 ValueError。

    规则：逗号分隔多值；每个名字必须在 evals.SUITES 里；``all`` 是全集档，
    只能单独出现（它本身就是全部，不与具名套件组队）。
    """
    names = [s.strip() for s in raw.split(",") if s.strip()]
    if not names:
        raise ValueError("--suite 为空；可用：%s, all" % ", ".join(sorted(evals.SUITES)))
    if "all" in names:
        if len(names) > 1:
            raise ValueError("all 是全集档，只能单独出现；具名套件：%s"
                             % ", ".join(sorted(evals.SUITES)))
        return ["all"], evals.all_task_ids(), "all"
    unknown = [s for s in names if s not in evals.SUITES]
    if unknown:
        raise ValueError("未注册的套件：%s；可用：%s, all"
                         % (", ".join(unknown), ", ".join(sorted(evals.SUITES))))
    seen, task_ids = set(), []
    for s in names:
        for tid in evals.SUITES[s]:
            if tid not in seen:
                seen.add(tid)
                task_ids.append(tid)
    return names, task_ids, "fixed-subset"


def build_receipts(suites: list[str], task_ids: list[str], tier: str,
                   cold: list[dict], warm: list[dict], sandbox: Path,
                   model_id: str, model_placeholder: bool) -> dict:
    """装配一份 receipts record——字段契约单源是 ``evals/schema.json``（M0-G1-2 落的
    ``evals.receipts.validate_receipts`` 负责校验），这里只装配：必填 12 字段 +
    本 runner 的扩展字段（platform / warm-cold 逐题记录 / prompt 解析器版本）。
    mode 从逐题实跑账自证（_run_pass 收的 meta[backend]），不硬钉。"""
    commit = _commit()
    plat = _platform()
    cold_sum, warm_sum = _pass_summary(cold), _pass_summary(warm)
    # mode 实跑自证（评审必改）：旧版硬钉 "fts"，而本 runner 全文不建 FTS、不传
    # conn——M1-G2 后默认 hybrid、沙盒无 FTS 索引时实跑落降级 scan 档，回执谎报
    # 档位。现在按逐题 meta[backend] 推导：单档如实记；混档（同跑内逐题不同档）
    # 显式标 mixed 不挑一个谎报；全空（meta 契约出口失守）→ ""，由
    # validate_receipts 按缺必填拦下，绝不静默发布坏回执。
    backends = sorted({r["backend"] for r in cold + warm if r.get("backend")})
    if len(backends) == 1:
        mode = backends[0]
    elif backends:
        mode = "mixed:" + "+".join(backends)
    else:
        mode = ""
    return {
        # ── 契约必填 12 字段 ──
        "schema_version": receipts_contract.load_schema()["schema_version"],
        "suite": ",".join(suites),
        "dataset": "smoke-synth",
        "dataset_version": evals.DATASET_VERSION,
        "dataset_sha256": evals.dataset_sha256(),
        "commit": commit["sha"],
        "hardware": "%s-%s %s cpu=%s" % (plat["system"], plat["release"],
                                         plat["machine"], plat["cpu_count"]),
        "mode": mode,
        "answering_model": model_id,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metrics": {
            "cold_hit@1": cold_sum["hit@1"], "cold_hit@%d" % evals.HIT_K: cold_sum["hit@%d" % evals.HIT_K],
            "warm_hit@1": warm_sum["hit@1"], "warm_hit@%d" % evals.HIT_K: warm_sum["hit@%d" % evals.HIT_K],
            "cold_ms_median": cold_sum["ms_median"],
            "warm_ms_median": warm_sum["ms_median"],
        },
        "caliber_notes":
            "M0 合成替身口径：冻结合成数据集（dataset_placeholder=true）+ 脚本判定的"
            "检索基线（非 LLM，answering_model_placeholder=%s）；检索 backend=%s"
            "（实跑自证）；tier=%s（%d 题）；消融阶梯与真模型接入待 M0 后续批次"
            % (model_placeholder, mode, tier, len(task_ids)),
        # ── 扩展字段（契约只校验必填，不封顶）──
        "prompt_version": evals.PROMPT_VERSION,
        "parser_version": evals.PARSER_VERSION,
        "dataset_placeholder": True,
        "answering_model_placeholder": model_placeholder,
        "commit_dirty": commit["dirty"],
        "platform": plat,
        "runs": {"cold": cold_sum, "warm": warm_sum},
        "tasks": {"cold": cold, "warm": warm},
        "sandbox_root": str(sandbox),
    }


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="记忆生态 · 统一评测 runner（蓝图 ㊴）")
    ap.add_argument("--suite", required=True,
                    help="套件名单，逗号分隔（具名=固定子集档）；all=全集档。"
                         "可用：%s" % ", ".join(sorted(evals.SUITES)) + ", all")
    ap.add_argument("--root", default=None,
                    help="种子沙盒数据根（默认临时沙盒，跑完即清）。含 .eco/root.json"
                         " 的既有根一律拒绝——防止合成条目混进真实记忆（除非显式给"
                         " --allow-existing-root）")
    ap.add_argument("--allow-existing-root", action="store_true",
                    help="确认旗标：--root 指向既有 .eco 根时放行（后果自负）")
    ap.add_argument("--model", default=None,
                    help="答题模型 id 标识（仅记入 receipts；本 runner 全程脚本判定、"
                         "不调用任何模型，故 placeholder 标不因旗标在场而翻转）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出（默认 evals/receipts/）。两义随档：主管线="
                         "回执文件路径；外部套件分发=回执目录（套件自装配文件名）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="外部套件开发自验规模（仅外部套件分发生效；缺省=None"
                         "=全集。内置套件/all 不消费该旗标）。语义按套件："
                         "longmemeval-s/v2/halumem=题数/用户数切片；ablation="
                         "逐档检索窗口（落进配方 limit，恒跑全任务表）；"
             "multihop/blast=任务表切片（判据在切片上评估，正式口径恒跑"
             "全任务表）——各档语义都随回执入账（caliber_notes + "
             "limit 字段）")
    a = ap.parse_args()

    # 外部套件分发（M1-G4-2 授权改动）：先探测——探测不成立（混内置套件/all/
    # 未注册名）原样落回主管线，未注册名由 parse_suites 报 exit 2，smoke 主管线
    # 一行未动；已注册名模块坏则 RuntimeError 带真因，fail-fast 不谎报。
    try:
        ext = _external_suites(a.suite)
    except RuntimeError as exc:
        print("❌ %s" % exc, file=sys.stderr)
        return 1
    if ext:
        return _run_external(ext, a)

    _setup_run_base()
    atexit.register(_cleanup_run_base)
    try:
        suites, task_ids, tier = parse_suites(a.suite)
    except ValueError as exc:
        print("❌ %s" % exc, file=sys.stderr)
        return 2

    # commit 是 schema 必填——git 探测前移到跑题之前 fail-fast（_commit 的 why
    # 如实带回真实原因），不让 N 题白跑后才被契约校验拦成「缺必填字段 commit」。
    probe = _commit()
    if probe["sha"] is None:
        print("❌ git 不可得，receipts 必填字段 commit 无法填：%s"
              % probe.get("why", ""), file=sys.stderr)
        return 1

    tasks = [evals.task_by_id(tid) for tid in task_ids]
    sandbox_temp = a.root is None
    if a.root:
        sandbox = Path(a.root).expanduser().resolve()
        if (sandbox / ".eco" / "root.json").is_file() and not a.allow_existing_root:
            # 护栏（bench.py 刻意不提供 --root，同款立场）：既有根里可能是真实
            # 记忆，合成条目混进去无确认、不清理——复用既有评测根必须显式确认。
            print("❌ --root 指向既有 .eco 根（找到 .eco/root.json）：%s\n"
                  "   拒绝把合成条目混进既有记忆；确要复用请显式加 "
                  "--allow-existing-root" % sandbox, file=sys.stderr)
            return 2
        # 指定的种子沙盒根不归本进程清；RUN_BASE（DSH_HOME 指针）照常清理
    else:
        sandbox = Path(tempfile.mkdtemp(prefix="eco-eval-root-", dir=RUN_BASE))
        if not a.keep:
            atexit.register(lambda: shutil.rmtree(sandbox, ignore_errors=True))
    init_root(sandbox)
    seed_entries(sandbox)
    items = store.load_detail(sandbox / "memories" / "detail")

    # cold：落盘后首查（零预热）；warm：先整遍预热丢弃，再计时整遍
    cold = _run_pass(items, tasks)
    _run_pass(items, tasks)  # 预热（不计）
    warm = _run_pass(items, tasks)

    # placeholder 挂实际执行路径（不再仅凭 --model 旗标在场翻标）：_run_pass
    # 只走 retrieve.search 脚本判定，零模型调用——实际答题者恒为锚点替身，
    # placeholder 恒真。--model 只改 receipts 的标识 id；旧口径
    # `a.model is None` 下传任意字符串（gpt-4o）即虚报「真模型答题」，堵死。
    # 接真模型执行路径时这里与 evals.ANSWER_MODEL 一起改（单一事实源）。
    receipts = build_receipts(suites, task_ids, tier, cold, warm, sandbox,
                              model_id=a.model or evals.ANSWER_MODEL,
                              model_placeholder=True)

    # 契约自证：不过 validate_receipts 的 receipts 不许落地（不许静默发布坏回执）
    errors = receipts_contract.validate_receipts(receipts)
    if errors:
        print("❌ receipts 违反契约（evals/schema.json）：", file=sys.stderr)
        for e in errors:
            print("  - %s" % e, file=sys.stderr)
        return 1

    out = Path(a.out) if a.out else REPO / "evals" / "receipts" / (
        "receipts-%s-%s.json" % ("-".join(suites), paths.stamp_ms().replace(":", "")))
    out.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(out, json.dumps(receipts, ensure_ascii=False, indent=2))
    try:
        pruned = _prune_receipts(out.parent, RECEIPTS_KEEP, "-".join(suites))
    except OSError as exc:
        # 轮换是记账杂务，失败不许作废一次已成功的评测与回执——提示即走。
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
    else:
        if pruned:
            print("  receipts 轮换：清理 %d 份超出保留窗口（%d）的旧回执"
                  % (pruned, RECEIPTS_KEEP))

    print("套件 %s（%s）：%d 题" % (",".join(suites), tier, len(task_ids)))
    print("  cold  hit@1=%s hit@%d=%s" % (receipts["runs"]["cold"]["hit@1"],
                                          evals.HIT_K,
                                          receipts["runs"]["cold"]["hit@%d" % evals.HIT_K]))
    print("  warm  hit@1=%s hit@%d=%s" % (receipts["runs"]["warm"]["hit@1"],
                                          evals.HIT_K,
                                          receipts["runs"]["warm"]["hit@%d" % evals.HIT_K]))
    print("  receipts → %s" % out)
    if a.keep:
        # 对齐 bench.py --keep：temp 沙盒建在 RUN_BASE 内，_cleanup_run_base 会
        # 连它一起 rmtree——必须 unregister 整个清理，并打印保留路径（不然
        # --keep 是静默空操作，与帮助文案矛盾）。
        if sandbox_temp:
            atexit.unregister(_cleanup_run_base)
        print("沙盒保留在：%s" % sandbox, file=sys.stderr)
    if a.json:
        print(json.dumps(receipts, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
