#!/usr/bin/env python3
"""evals.ablation —— 消融阶梯 runner（蓝图 ① 钉 3：FTS→+vec→+graph→full 逐档 delta）。

蓝图 §4 ① 钉 3（行 268）：**机制归因 = 消融阶梯**——0.98 的来源可审计为各档
增量之和，不是黑箱跳变；数据面同 recipe_grid.py：冻结数据集 evals.ENTRIES/TASKS
（dataset_sha256 进 receipts 对账），种库 + ``fts_index.rebuild``，混合路径真跑
FTS 通道。两条跑法::

    python evals/ablation.py                       # 阶梯全档，delta 表打到 stdout
    python evals/ablation.py --out <目录>           # receipts 落 <目录>/receipts-ablation-*.json
    evals.ablation.run(root=…, out_dir=…)          # 编程入口（见下）

``--suite ablation`` 走 tools/eval.py 的**外部套件动态分发**（``_external_suites``
/``_run_external``：不在 ``evals.SUITES`` 的套件名 → import ``evals.<模块>`` →
调其 ``run(*, root, out_dir, limit)``；本文件 ``run()`` 即该契约的 ablation 侧
落点）。史注：初版按 recipe_grid.py:11-17 先例以「口径已挂、命令未通」收口、
直跑先行，编排复验不过后经裁定升级接线——分发钩子由 M1-G4-2 落地（tools/eval.py
归其经手，本脚本零触碰）。两条跑法等效：直跑种子沙盒吃生产形态 detail 行，
分发沙盒空根走冻结数据面（两面对账逐位一致，见 run()）。

阶梯语义（相邻两档恰差**一个能力**，delta 才可归因——单源定义在
``_channel_plan``，档位配方在 ``_TIER_RECIPES``）::

    fts    = 纯 FTS5 词面排名（scan 兜底退出融合：fusion.scan_join_max=0）
    +vec   = fts + 向量通道（eco[vec] sqlite-vec 精确 KNN；缺席则档位缺席）
    +graph = +vec + 图局部 hop 通道（M2-G1 未接入则档位缺席）
    full   = 全栈：引擎缺省参数面（scan 兜底回归融合）+ 全部已注册通道

缺席纪律（V5「extra 缺席 = 能力流关闭旗标，不假装等价」）：缺席档照跑照出数
（实测与上一档同通道、数字相同），但该行 ``delta_*`` 一律 **null 不编 0**，
``unavailable_reason`` 指名缺什么——0.0 会被读成「通道贡献为零」，null 才是
「通道不在场，delta 不作归因解读」。

嵌入锚点：M1 阶段没有真嵌入模型面（``eco models pull`` 属后继工作项），向量
通道用**占位嵌入器**（合成替身，md5 桶位 TF，确定性跨进程），receipts 如实带
``embedding_model_placeholder=true``——接真模型只换 ``hash_embed``/``EMBED_MODEL``
一处（同 ANSWER_MODEL 的锚点纪律）。质量判据不压在占位向量上（test_vec_tier
同款立场）：阶梯的机制价值在真数据集 + 真嵌入接入后兑现，本脚本先钉住
「逐档出数 + delta 入 receipts」的归因通路。

receipts：字段契约单源 = ``evals/schema.json``（校验走
``evals.receipts.validate_receipts``），不过契约的回执不许落地。mode 填
headline 全栈档 ``full``（schema 的 mode 是单值，吃不下整条阶梯；逐档数字在
扩展字段 ``ablation_ladder``，四档 delta 表随之入 receipts——验收口径）。

红线（同 tools/eval.py / recipe_grid.py，机制保证不靠自觉）：进程启动即摘
MEMORY_ECOLOGY_* 根指针 + 临时 DSH_HOME；沙盒建在临时目录，正常退出与 atexit
双保险清理；commit 是 schema 必填，git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import hashlib
import json
import math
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
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import evals  # noqa: E402
from evals import receipts as receipts_contract  # noqa: E402  (契约单源在 evals/schema.json)
from evals import recipe_grid  # noqa: E402  (冻结数据面的三形条目构建单源在彼处)
from memory_ecology import fts_index, ledger, paths, recipe, retrieve, similarity, store  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 检索面旗标（同 bench/eval.py——
                                                     # 宿主设 scan 时直跑阶梯整条滑进
                                                     # 降级档，归因表谎报通道档位；
                                                     # TOKENIZER/MODELS 读取面已存在
                                                     # 而消费方未接线，接线当天会复刻
                                                     # 同款「宿主 env 改行为、账无标注」
                                                     # 失败类，预摘净）
RUN_BASE: Path | None = None

# ── 阶梯定义（档位 × 配方 × 通道的单源账）─────────────────────────────

# 阶梯档序：归因表的行序，也是 delta 的比较序（后档 − 前档）。改名 = receipts
# 的 mode/阶梯行全变，动前先对账 schema.json 的 mode 字段注记与 ① 钉 3 原文。
TIERS = ("fts", "+vec", "+graph", "full")

# 每档一份配方（recipe/1 YAML 文本——阶梯跑一遍同时也是解析器的真实语料冒烟，
# recipe_grid 内置网格同款做法）。前三档显式 scan_join_max=0：scan 兜底退出
# 融合，档与档之间恰差一个通道；full 不声明融合旋钮 = 引擎缺省面（scan 兜底
# 回归融合），全栈口径与引擎默认路径一致。
_TIER_RECIPES: dict[str, str] = {
    "fts": """
name: ablation-fts
fusion: {scan_join_max: 0}
notes: 词面基线档——纯 FTS5 排名（scan 兜底退出融合，归因干净）
""",
    "+vec": """
name: ablation-plus-vec
fusion: {scan_join_max: 0}
notes: 基线 + 向量通道（eco[vec] sqlite-vec 精确 KNN；extra 缺席则档位缺席）
""",
    "+graph": """
name: ablation-plus-graph
fusion: {scan_join_max: 0}
notes: 上一档 + 图局部 hop 通道（M2-G1 未接入则缺席行，delta null 不编 0）
""",
    "full": """
name: ablation-full
notes: 全栈档——引擎缺省参数面（scan 兜底回归融合）+ 全部已注册通道
""",
}

# 图通道缺席的口径串（receipts 与 stdout 同源，改动两边一起对账）。
GRAPH_ABSENT_WHY = "M2-G1 图局部 hop 通道未接入（蓝图 §5 M1 后继项）"

# ── 占位嵌入锚点（合成替身，如实带 placeholder 标——见模块 docstring）──

EMBED_DIM = 32
EMBED_MODEL = "builtin-hash-embed/1"   # 与 evals.ANSWER_MODEL 同款命名纪律


def hash_embed(texts: list[str]) -> list[list[float]]:
    """占位嵌入器：检索词 → md5 桶位 TF 向量（L2 归一）。

    确定性是硬要求：内置 hash() 有 PYTHONHASHSEED 随机化，跨进程不稳定，
    会把「重放逐位一致」的派生索引口径打穿——必须用 hashlib。分词复用
    retrieve.terms（中文整串+2-gram / 拉丁整词）：查询与正文过同一个函数，
    词面重叠才会落进同桶——这正是占位锚点能产出**真 delta** 的最小机制，
    质量语义（语义相似度）不在它身上。
    """
    out = []
    for text in texts:
        vec = [0.0] * EMBED_DIM
        for t in retrieve.terms(text):
            bucket = int(hashlib.md5(t.encode("utf-8")).hexdigest()[:8], 16)
            vec[bucket % EMBED_DIM] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        out.append([v / norm for v in vec])
    return out


def _vec_channel(root, embed):
    """向量通道工厂：retrieve.register_channel 契约形——
    `fn(items, query, limit, scope) -> list[str]`，按通道内置信度降序。

    正文嵌入已在 ladder 起跑前由 vec_backfill 批量落库（写入热路径零嵌入的
    红线在 similarity 侧由「没人从写入路径调 backfill」保证），通道内只嵌
    查询侧一行。vec_query 的圈/月/元数据预过滤与 retrieve 的 scope 语义
    （global 在每个圈可见）还不是一回事，本通道暂不接圈预过滤——阶梯恒
    scope=None、smoke 数据集全 global；圈语义接线属后继批次，先如实不装。
    """
    def _fn(items, query, limit, scope):
        qvec = embed([query])[0]
        rows = similarity.vec_query(root, qvec, k=max(1, int(limit)))
        return [r["id"] for r in rows]
    return _fn


def _channel_plan(root, embed, pre_registered: dict) -> dict[str, dict]:
    """档位 → 该档在 retrieve._CHANNELS 里暴露的通道表（阶梯的机制定义单源）。

    `pre_registered` 是阶梯起跑前的通道快照（今天恒空；M2-G1 之后图通道
    若已接入即可从这里被 full 档收编，阶梯代码零改动）。vec 通道由本脚本
    供给（eco[vec] 探测可用才建），**只在快照里没有同名 "vec" 通道时注入**——
    宿主进程已注册的真 vec 通道绝不许被本脚本的占位嵌入器静默顶替（评审必改：
    旧写法 {**pre_registered, **({"vec": vec}…)} 占位后写胜出、且无账，击穿
    「full=全部已注册通道」声明）；graph 通道只认快照里现成的——阶梯绝不
    替缺席的能力编一个替身通道（缺席行就是缺席行）。
    """
    host_vec = pre_registered.get("vec")
    vec = host_vec if host_vec is not None else (
        _vec_channel(root, embed) if similarity.vec_probe()["available"] else None)
    graph = pre_registered.get("graph")
    return {
        "fts": {},
        "+vec": {"vec": vec} if vec else {},
        "+graph": ({"vec": vec} if vec else {})
                  | ({"graph": graph} if graph is not None else {}),
        "full": {**pre_registered,
                 **({} if host_vec is not None else
                    ({"vec": vec} if vec else {})),
                 **({"graph": graph} if graph is not None else {})},
    }


def _tier_added(tier: str, plan: dict) -> tuple:
    """档位 → (本档新增能力, 能力是否在场, 缺席原因)。

    full 档的「新增」是 scan 兜底回归融合（配方不再声明 scan_join_max）；
    它不依赖任何 extra，恒在场。
    """
    if tier == "fts":
        return None, True, ""                      # 基线档：无新增，delta 列为 null
    if tier == "+vec":
        ok = "vec" in plan[tier]
        return "vec", ok, "" if ok else similarity.vec_probe()["reason"]
    if tier == "+graph":
        ok = "graph" in plan[tier]
        return "graph", ok, "" if ok else GRAPH_ABSENT_WHY
    return "scan_join", True, ""


# ── 阶梯跑法 ─────────────────────────────────────────────────────────

@contextlib.contextmanager
def _tier_channels(plan_row: dict):
    """作用域换场：with 块内 retrieve._CHANNELS 恰为该档的通道表，退出还原。

    retrieve.register_channel 只有「加」没有「撤」——而阶梯的归因正确性
    恰恰要求档位隔离（fts 档绝不能带着上一档的 vec 残留跑）。这里直接操作
    _CHANNELS 字典是阶梯的**分内事**（隔离是归因的前提），快照/还原走
    try/finally，异常路径不漏；并发无保护（runner 是单进程脚本，同
    recipe.applied 的口径）。熔断计数（retrieve._CHANNEL_BREAKER）随表同进
    同退：阶梯不经 register_channel 换通道（没有复位路径），某档的连续超时
    连击会把毒化带进后继档——同一 vec 闭包跨 +vec/+graph/full 三档复用，
    上一档的超时会让本档健康通道在闸门处直接记「熔断」缺席（通道函数根本
    不跑、账面引用的超时次数属上一档，delta 在静默缺席下计算）。所以档位
    进入时清掉本档通道名的连击（保证 with 块内该档从零计数起跑），退出还原
    全量快照（档内连击不许泄漏给进程/后继档）——与 tests/test_core.py 的
    _channels 隔离助手同款纪律。
    """
    table = {k: v for k, v in plan_row.items() if v is not None}
    saved = dict(retrieve._CHANNELS)
    saved_breaker = dict(retrieve._CHANNEL_BREAKER)
    retrieve._CHANNELS.clear()
    retrieve._CHANNELS.update(table)
    for k in table:                       # 本档通道名从零计数起跑（档位隔离）
        retrieve._CHANNEL_BREAKER.pop(k, None)
    try:
        yield
    finally:
        retrieve._CHANNELS.clear()
        retrieve._CHANNELS.update(saved)
        retrieve._CHANNEL_BREAKER.clear()
        retrieve._CHANNEL_BREAKER.update(saved_breaker)


def _tier_recipe_text(tier: str, limit: int | None) -> str:
    """档位配方文本；limit 给定时以**声明**落进配方（source=recipe 的解释账
    诚实记账），None = 引擎缺省窗口。"""
    text = _TIER_RECIPES[tier]
    if limit is not None:
        text += "limit: %d\n" % int(limit)
    return text


def run_ladder(tasks: list[dict], items: list[dict], conn,
               plan: dict[str, dict], hit_stats: dict | None = None,
               limit: int | None = None) -> list[dict]:
    """逐档跑一遍冻结任务 → 阶梯行（保持 TIERS 序，确定性出表）。

    每档恰一遍计时（recipe_grid 同款单遍口径；warm/cold 双档归 tools/eval.py
    常规套件）——归因关心的是**排序 delta**，不是冷热延迟。delta 规则：基线
    档与「新增能力缺席」的档 delta=null（缺席不假装，见模块 docstring），
    其余 = 本档实测 − 紧邻前档实测（四舍五入 4 位，与全仓 hit 口径一致）。
    """
    hit_stats = hit_stats or {}
    rows: list[dict] = []
    prev: dict | None = None
    for tier in TIERS:
        with _tier_channels(plan[tier]):
            r = recipe.Recipe.parse(_tier_recipe_text(tier, limit),
                                    source="ablation[%s]" % tier)
            per_task, mss, degraded, channels = [], [], 0, set()
            errors: dict = {}                      # 本档通道失败账（逐任务 explain
                                                   # 的条件键跨任务 update 聚合，
                                                   # 行级语义见下方行注释）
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
                errors.update(explain.get("channel_errors") or {})
        n = len(per_task)
        hit1 = sum(1 for x in per_task if x["hit1"])
        hitk = sum(1 for x in per_task if x["hitk"])
        measured = {
            "hit@1": round(hit1 / n, 4) if n else None,
            "hit@%d" % evals.HIT_K: round(hitk / n, 4) if n else None,
            "ms_median": round(statistics.median(mss), 3) if mss else None,
        }
        added, avail, why = _tier_added(tier, plan)
        # delta 减法守卫（评审必改，与 n=0 除法守卫同款纪律）：空任务表时
        # measured 与 prev 的 hit@1 同为 None，round(None - None) 崩溃——
        # 任何一侧 None（分母 0 的 n/a）都不可归因，delta=null 不编。
        interpretable = (prev is not None and avail
                         and measured["hit@1"] is not None
                         and prev["hit@1"] is not None)
        rows.append({
            "tier": tier,
            "added": added,
            "added_available": avail,
            "unavailable_reason": why,
            "channels_registered": sorted(plan[tier]),
            "channels": sorted(channels),          # 本档逐任务 channels 的并集：
                                                   # 曾成功 ≥1 次的通道（引擎侧旗标：
                                                   # 成功即披露，零命中 ≠ 缺席）
            # 通道失败账（条件键，行级聚合语义——单次检索内与 channels 互斥的三态
            # 钉在 retrieve.register_channel，跨任务 update 聚合后**行级不再互
            # 斥**）：曾失败 ≥1 次的通道在此，值为**最后一个**失败任务的消息
            #（更早的被覆盖，无失败次数）；两处皆在 = 部分任务失败部分成功，
            # 皆无 = 本档从未成功也从未失败（没注册，或注册了但整档未被咨询——
            # scan 降级档不咨询扩展通道的盲区）。
            **({"channel_errors": dict(errors)} if errors else {}),
            "degraded_runs": degraded,
            "queries": n,
            **measured,
            "delta_hit@1": None if not interpretable
                           else round(measured["hit@1"] - prev["hit@1"], 4),
            "delta_hit@%d" % evals.HIT_K: None if not interpretable
                           else round(measured["hit@%d" % evals.HIT_K]
                                      - prev["hit@%d" % evals.HIT_K], 4),
            "tasks": per_task,
        })
        prev = rows[-1]
    return rows


# ── 出表 ─────────────────────────────────────────────────────────────

def render_markdown(rows: list[dict]) -> str:
    """阶梯行 → markdown 表（人工可读档；delta 列 null 记 '-'，不编 0）。"""
    head = ("| tier | added | channels | hit@1 | hit@%d | Δhit@1 | Δhit@%d "
            "| ms_median | degraded |" % (evals.HIT_K, evals.HIT_K))
    lines = [head, "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        def fmt(v):
            return "-" if v is None else ("%.4f" % v if isinstance(v, float) else str(v))

        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %d |" % (
            r["tier"], r["added"] or "-",
            ",".join(r["channels"]) or "-", fmt(r["hit@1"]),
            fmt(r["hit@%d" % evals.HIT_K]), fmt(r["delta_hit@1"]),
            fmt(r["delta_hit@%d" % evals.HIT_K]), fmt(r["ms_median"]),
            r["degraded_runs"]))
    return "\n".join(lines)


def _strip_local_path(p: str | None, what: str) -> str | None:
    """本机绝对路径 → 占位串（评审必改：消融回执曾带出本机临时沙盒绝对路径
    ——RUN_BASE 是 tempfile.mkdtemp 的宿主 Temp 目录（eco-ablation-*/…），
    5 份历史回执全中招；sample-smoke-synth-tier-all.json 的 sandbox_root
    剥离是同款先例。保留文件名占位（形状可读），路径本体不入库。"""
    if p is None:
        return None
    return "<已剥离：%s（本机路径不入库）/%s>" % (what, Path(p).name)


def build_receipt(rows: list[dict], commit: dict, plat: dict,
                  vec_probe: dict, vec_backfill: dict | None,
                  out_path: Path, limit: int | None = None) -> dict:
    """装配一份 receipts record——字段契约单源是 ``evals/schema.json``
    （``evals.receipts.validate_receipts`` 负责校验），这里只装配。

    mode = headline 全栈档 ``full``（0.98 承诺口径所在档；schema 的 mode 是
    单值，逐档数字在扩展字段 ablation_ladder——四档 delta 表随之入 receipts）。
    limit 入回执补验收溯源（评审必改：--limit 曾只进配方不进账）。
    """
    full = rows[-1]
    vec_ok = bool(vec_probe.get("available"))
    notes = (
        "消融阶梯归因口径（① 钉 3）：相邻档恰差一个能力，delta=后档−前档；"
        "缺席档 delta=null 不编 0（缺席不假装）。合成替身口径：冻结合成数据集"
        "（dataset_placeholder=true）+ 脚本判定的检索基线（非 LLM，"
        "answering_model_placeholder=true）+ 占位嵌入锚点"
        "（embedding_model_placeholder=%s，%s）%s；"
        "词面基线档 = 纯 FTS5（scan 兜底由配方退出融合）；阶梯单遍计时"
        "（recipe-grid 同款），warm/cold 双档归 tools/eval.py 常规套件；"
        "limit=%s（逐档检索窗口=配方 limit，source=recipe 诚实记账；None=引擎"
        "缺省，恒跑全任务表 evals.TASKS）；"
        "词面基线满分是合成数据集的性质，后续档 delta 是占位嵌入锚点参与融合的"
        "**实测定格**（质量语义不在锚点身上）——接真嵌入面/真数据集"
        "（longmemeval-s 等）后数字随锚点换血，逐档归因通路不变"
        % (vec_ok, EMBED_MODEL,
           "" if vec_ok else "；eco[vec] extra 缺席：%s" % vec_probe.get("reason", ""),
           limit))
    return {
        # ── 契约必填 12 字段 ──
        "schema_version": receipts_contract.load_schema()["schema_version"],
        "suite": "ablation",
        "dataset": "smoke-synth",
        "dataset_version": evals.DATASET_VERSION,
        "dataset_sha256": evals.dataset_sha256(),
        "commit": commit["sha"],
        "hardware": "%s-%s %s cpu=%s" % (plat["system"], plat["release"],
                                         plat["machine"], plat["cpu_count"]),
        "mode": full["tier"],
        "answering_model": evals.ANSWER_MODEL,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "metrics": {
            "hit@1": full["hit@1"],
            "hit@%d" % evals.HIT_K: full["hit@%d" % evals.HIT_K],
            "ms_median": full["ms_median"],
        },
        "caliber_notes": notes,
        # ── 扩展字段（契约只校验必填，不封顶）──
        "dataset_placeholder": True,
        "answering_model_placeholder": True,
        "embedding_model": EMBED_MODEL,
        "embedding_model_placeholder": True,
        "ladder_tiers": list(TIERS),
        "limit": limit,                                # 逐档检索窗口（验收溯源；
                                                       # 与三套件的题数切片语义不同
                                                       # 档，口径在 caliber_notes）
        "ablation_ladder": rows,                       # 四档 delta 表（验收口径）
        "receipts_path": _strip_local_path(str(out_path), "回执落盘点"),
        "vec_tier": {"available": vec_ok,
                     "reason": "" if vec_ok else vec_probe.get("reason", ""),
                     "backfill": ({**vec_backfill,
                                   "db": _strip_local_path(vec_backfill.get("db"),
                                                           "eco-vec.db 落盘点")}
                                  if vec_backfill else None)},
        "commit_dirty": commit["dirty"],
        "platform": plat,
    }


# ── 沙盒与 commits（同 tools/eval.py 的红线与 fail-fast，薄复制见 docstring）──

def _setup_run_base() -> None:
    """进程级红线：摘宿主根指针 + 临时 RUN_BASE（同 bench.py/eval.py）。"""
    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-ablation-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)


def _commit() -> dict:
    """仓库 commit（sha + 脏区标记），同 tools/eval.py _commit 的 fail-fast 契约：
    sha 是 schema 必填，git 不可得在跑题之前报，不让全档白跑。"""
    try:
        sha = subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True, timeout=30).stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "-C", str(REPO), "status", "--porcelain"],
            capture_output=True, text=True, check=True, timeout=30).stdout.strip())
        return {"sha": sha, "dirty": dirty}
    except Exception as exc:  # noqa: BLE001 - why 带回给 fail-fast 报真实原因
        return {"sha": None, "dirty": None, "why": str(exc)[:120]}


def _platform() -> dict:
    """平台与硬件（receipts 必填 hardware 的原料），同 tools/eval.py _platform。"""
    return {
        "system": platform.system(), "release": platform.release(),
        "version": platform.version(), "machine": platform.machine(),
        "processor": platform.processor(), "cpu_count": os.cpu_count(),
        "python": sys.version.split()[0],
    }


# ── 入口（直跑 CLI + G4-2 动态分发的编程面）──────────────────────────

def _seed_entries(root: Path) -> None:
    """冻结数据集 → detail 文件（生产形态 frontmatter，含 fp；口径同 tools/eval.py
    seed_entries，backdate 过门③ 判 strong）——直跑时给 run() 一个生产形态的
    沙盒根，让阶梯吃 load_detail 行形而非内联条目面。"""
    detail_dir = root / "memories" / "detail"
    created = time.time() - 30 * 86400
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


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """消融阶梯的编程入口——M1-G4-2 动态分发（未注册套件名 → ``evals.<模块>``
    → ``run()``）的落点，套件名 ``ablation`` 与本模块名直接匹配。

    - ``root``：沙盒根。有 ``memories/detail`` 就吃生产形态的 load_detail 行
      （直跑的种子沙盒 / eval 家族的沙盒都是这个形）；空根回退冻结数据面的
      ``recipe_grid.build_items()`` 行——两条面同源冻结数据集，逐字节同文。
      FTS 索引与向量档在 root 上**就地重建/回填**（派生索引可重建口径，幂等，
      不动 detail 事实源）。
    - ``out_dir``：receipts 落盘目录（``receipts-ablation-<stamp>.json``）。
    - ``limit``：逐档检索窗口（配方 limit，source=recipe 诚实记账）；
      None = 引擎缺省（SEARCH_DEFAULT）。
    - 返回 receipts record dict（四档 delta 表在 ``ablation_ladder``，落盘点在
      ``receipts_path``）。不过契约校验的回执**抛 ValueError 不落地**（直跑
      CLI 把它转成 ❌ + exit 1，同 eval.py 的立场）。

    hit 账恒中性（access=0）：显著性因子不把使用证据混进归因——阶梯量的是
    通道结构对排序的贡献，不是某条记忆被翻牌多少次的马太效应。
    """
    root, out_dir = Path(root), Path(out_dir)
    # --root 指向既有 .eco 根拒绝（同 tools/eval.py 分发三套件的护栏，评审必改
    # 补齐第四个实现）：本套件 open_rw + fts_index.rebuild 是就地重建——误传
    # 生产根会把既有索引原地重写（写坏面），fail-fast。
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会在其上就地重建"
                           "FTS 索引（写坏面），拒绝（同 tools/eval.py 护栏）" % root)
    # commit 是 schema 必填——git 探测前移到跑题之前 fail-fast（同 eval.py）。
    commit = _commit()
    if commit["sha"] is None:
        raise RuntimeError("git 不可得，receipts 必填字段 commit 无法填：%s"
                           % commit.get("why", ""))

    detail = root / "memories" / "detail"
    items = (store.load_detail(detail)
             if detail.is_dir() and any(detail.glob("*.md"))
             else recipe_grid.build_items())
    # 行形对齐（recipe_grid.build_items「三形齐备」的同款纪律）：FTS 通道的
    # rebuild/_row 吃**顶层 id**——load_detail 行的 id 在 fm 里，不对齐会被
    # rebuild 的 id 去重塌成一行（实测 12 条塌 1 条，FTS 通道空转还探针过闸）。
    # 混合映射吃 fm.id、scan 吃 name——setdefault 只补缺列不动既有键，
    # 三条通道各吃各的列，谁都不吃错行。
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")

    conn = ledger.open_rw(root / "eco.db")
    # 连接活到阶梯跑完：FTS 通道吃它——提前 close 会让 _fts_channel 通道探测
    # 失败、整条阶梯静默滑进 scan 降级档（归因表全错还不出错）。
    try:
        fts_index.rebuild(conn, items)   # 混合路径真跑 FTS 通道（recipe_grid 同款）

        # 向量档起跑前批量落库（通道内零嵌入，见 _vec_channel）；extra 缺席照走——
        # 对应档位出缺席行，阶梯的形状不因 extra 缺席而塌。
        probe = similarity.vec_probe()
        backfill = None
        if probe["available"]:
            backfill = similarity.vec_backfill(root, hash_embed, items=items)

        plan = _channel_plan(root, hash_embed, dict(retrieve._CHANNELS))
        rows = run_ladder(evals.TASKS, items, conn, plan, limit=limit)
    finally:
        conn.close()

    out = out_dir / ("receipts-ablation-%s.json" % paths.stamp_ms().replace(":", ""))
    receipts = build_receipt(rows, commit, _platform(), probe, backfill, out,
                             limit=limit)
    # 契约自证：不过 validate_receipts 的 receipts 不许落地（同 eval.py 的立场）
    errors = receipts_contract.validate_receipts(receipts)
    if errors:
        raise ValueError("receipts 违反契约（evals/schema.json）：%s" % "; ".join(errors))
    out_dir.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(out, json.dumps(receipts, ensure_ascii=False, indent=2))
    # 返回给调用方（main/分发）的内存副本带真实落盘点——剥离只进落盘回执
    # （本机路径不入库），stdout 汇报照常可用。
    return {**receipts, "receipts_path": str(out)}


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="记忆生态 · 消融阶梯 eval（蓝图 ① 钉 3）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    a = ap.parse_args()

    _setup_run_base()
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    _seed_entries(sandbox)
    try:
        receipts = run(root=sandbox,
                       out_dir=Path(a.out) if a.out else REPO / "evals" / "receipts")
    except (RuntimeError, ValueError) as exc:   # commit 不可得 / 契约违约：直跑转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        return 1

    print("消融阶梯 · 数据集 %s（sha %s…）· %d 档 × %d 题"
          % (evals.DATASET_VERSION, evals.dataset_sha256()[:12],
             len(TIERS), len(evals.TASKS)))
    print(render_markdown(receipts["ablation_ladder"]))
    print("  receipts → %s" % receipts["receipts_path"])
    if a.keep:
        atexit.unregister(_cleanup_run_base)
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(receipts, ensure_ascii=False, indent=2))
    return 0


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
