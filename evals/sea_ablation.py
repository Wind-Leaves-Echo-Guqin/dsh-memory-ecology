#!/usr/bin/env python3
"""evals.sea_ablation —— 海/网消融对照 eval（记忆海 开 vs 关；M2-G3-2）。

验收口径（M2-G3-2）：**海开启 recall@5 delta 出表入 receipts——记忆海价值的
第一份可跑证据**。registry 尚无海消融独立行（网侧的双对照已由 ③ multihop
承担，``--suite multihop``）——本套件只做海的开/关对照，registry 合轴归
M2-G3 组闸门后议。

两流（同一配方同一引擎，**唯一变量 = 检索候选宇宙是否含海面**，R9 §2
「海面 = 同一 store 的投影，零并行存储」的消融形态）::

    sea-off（关）  recipe 默认配方只吃 detail 宇宙——生产现状语义：海条目
                  不进 catalog / root.items()（R9 原则 2，sea.py 钉住），
                  沉底记忆对上下文不可见；
    sea-on（开）   同一默认配方吃 detail ∪ 海宇宙——海成员（is_sea 双钉）
                  并入候选面，唯一变量就是宇宙扩张，delta 可归因于海可见性。

外加 **sea 通道探测**（生产面 e2e）：逐海题调 ``sea.search``（生产海检索
入口：sea.load/is_sea/默认配方/唤醒计账全真路径），断言 expect 进前
``RECALL_K`` ∧ ``woken>0``（唤醒有账）∧ 零 drift——union 流是归因最小机器，
生产通道的可达性由探测单独出证（multihop「判据可归因的最低机器」同款
立场，两套口径的差异随注登记不掩盖）。

语料（sea-ablation-synth/1，字面量冻结在本文件，sha256 入回执对账）：
  · 海源 ×10（svc 连字符拉丁名=专属词面，retrieve.terms 整词一记）——
    以 dormant 前态直种 detail（tests/test_sea.py seed_pair 同款构造成），
    经 **sea.sink 生产原语**入海（gate4 demote 账真路径，非手工挪文件）；
  · 常驻对照 ×10（留 detail，模板同构不同 svc）——关→开不伤 detail 侧排序
    的非劣断言素材；
  · 干扰项 ×16 + 备份/数据词面干扰 ×4——部分海题在关流并非零命中（有「看着
    相关但错」的干扰命中），证明 miss 是**答案条目不可达**而非查询失效；其余
    海题关流零命中，两种 miss 形态对 recall@5 同值。

构造成分如实声明：海题的 expect 与查询词面重叠强（svc 专属 + 域词专属，跨题
零模板共享——唤醒加权会抬升先前被唤醒条目，模板共享会让探测序敏感，实测教训
登记在 _SEA_SVCS 注），本套件考的不是多跳/弱词面（那是 ③ multihop 的本体），
是**可见性**——关流 miss 的唯一原因是 expect 已随入海离场 detail 宇宙（setup
断言钉住，fail-closed）。
合成替身口径：冻结合成语料（dataset_placeholder=true）+ 脚本判定（非 LLM，
answering_model_placeholder=true）；接真语料后数字换血、归因通路不变。

判据（改判据 = bump CRITERIA_VERSION）：主指标 **recall@5**（验收口径钉
recall@5，判定 = expect 进前 5 名、无词面模糊；单源复用 harness_judge.HIT_K=5）：
  · 海题 Δrecall@5（开−关）≥ +50pp（关流对海题结构性零命中，delta 实质 =
    开流的唤醒可达率——阈值是「海把半数以上沉底记忆拉回前 5」的最低机制线）；
  · 对照组非劣：control recall@5（开）≥（关）；
  · sea 通道探测全绿；setup 断言（入海落账 + 宇宙分离）全绿。
判据不成立**不是异常**：回执如实带 criteria.passed=false 落地（挂账不虚报，
直跑 CLI 据此 exit 1）。

记账纪律（evals/ablation 同款立场）：两流的 hit_stats 恒传 {}——显著性因子
不把使用证据混进归因；海通道探测（写唤醒账）**后置**在两流之后，污染窗口为零。

分发注册状态：``--suite sea-ablation`` 的外部套件分发面注册在
tools/eval.py._EXTERNAL_SUITE_MODULES（"sea-ablation"→evals.sea_ablation，
无别名回退）。史注：初版按 M1-G4-2 先例（ablation.py 直跑先行、分发钩子归
经手 tools/eval.py 的批次）只落本文件、命名入口 exit 2；本批经升级裁定授权
自注册（「谁家的套件谁注册」）后接线，两跑法同一 run()。

红线（同 tools/eval.py / evals.ablation / evals.multihop）：进程启动即摘
MEMORY_ECOLOGY_* 根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理
（单保险：成功路径与失败早退都走到，--keep 反向摘除保留——2026-11-16 评审
措辞对齐）；既有 .eco 根拒绝（本套件 init/入海/重建 FTS 是就地写）；receipts
字段契约单源 evals/schema.json，不过契约的回执不落地；commit 必填，git 不可得
在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import json
import os
import platform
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
from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    fts_index, ledger, paths, recipe, root as rootmod, sea, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/ablation：
                                                     # 宿主旗标会把两流拖进同
                                                     # 一档位外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "sea-ablation-on-off/1"
CRITERIA_METRIC = "recall@5"
RECALL_K = harness_judge.HIT_K            # =5：验收口径 recall@5 的判定窗口单源
TH_SEA_DELTA_PP = 50.0                    # 海题 Δrecall@5（开−关）≥+50pp

# ── 冻结语料（字面量；不随机生成——dataset sha256 跨机器逐字节稳定）──────

DATASET = "sea-ablation-synth"
DATASET_VERSION = "sea-ablation-synth/1"

# 海源条目：svc 用连字符拉丁名（专属词面——查询命中它只能到本条目）、owner
# 二字汉名只出现在正文（查询不含 owner，命中等价于条目可达）、域词逐条互异
# 且 2-gram 不相交。**跨题零模板共享是硬要求**（实测教训入账）：海检索的唤醒
# 加权（retrieve.significance，对数尺度）会抬升先前被唤醒条目的显著性——首版
# 模板同词（10 题共用「数据库的备份窗口」），sea 通道探测逐题写唤醒账后，第
# 10 题（mist-parser）的 expect 被前 9 题唤醒的 9 个同模板条目推出前 8 窗口
# （探测 rank=None）；域词互异后每题的查询词面只匹配自己的 expect，唤醒账
# 不串题，探测确定性回绿。教训同款登记：跨题共享词面 × 累积加权 = 序敏感。
# 同类第二例：首版 mist-parser 用「巡检保养」，与常驻对照组模板的「例行巡检」
# 共享 2-gram 巡检——union 流里 10 条对照组条目吃 FTS 排名质量 + scan 命中，
# 双通道 RRF 并压把 expect 挤出 limit 窗口（rank=None）；域词与**全部**常驻
# 模板 2-gram 不相交后回绿——域词互异检查要对着整张语料做，不只海组内部。
_SEA_SVCS = (
    ("harbor-auth", "陈默", 30, "备份窗口"),
    ("tide-billing", "林澈", 21, "账单周期"),
    ("reef-search", "赵岚", 14, "归档期限"),
    ("gulf-gateway", "苏叶", 45, "轮值间隔"),
    ("bay-notify", "周砚", 7, "密钥轮换"),
    ("cove-media", "韩青", 60, "证书有效期"),
    ("fjord-geo", "郑北", 90, "熔断阈值"),
    ("strait-log", "何声", 10, "数据保留"),
    ("lagoon-queue", "沈舟", 5, "限流配额"),
    ("mist-parser", "顾南", 180, "保养工单"),
)

# 常驻对照条目（留 detail；模板同构、svc 不同——对照组与海组同分布，非劣
# 断言才可归因于「海可见性」而非语料差异）。
_KEEP_SVCS = (
    ("dune-auth", "李昀", 30),
    ("wave-billing", "高远", 21),
    ("shore-search", "袁舟", 14),
    ("delta-gateway", "姜宁", 45),
    ("atoll-notify", "傅川", 7),
    ("islet-media", "邵音", 60),
    ("cape-geo", "唐棣", 90),
    ("rift-log", "常晏", 10),
    ("channel-queue", "阮青", 5),
    ("basin-parser", "柳白", 180),
)

ENTRIES: list[dict] = []
for _svc, _owner, _days, _dom in _SEA_SVCS:
    ENTRIES.append({"id": "sa-%s" % _svc, "group": "sea", "sink": True,
                    "body": "运维决议：%s 的%s为 %d 天，逾期事项由 %s 复核。"
                            % (_svc, _dom, _days, _owner)})
for _svc, _owner, _days in _KEEP_SVCS:
    ENTRIES.append({"id": "sa-keep-%s" % _svc, "group": "control", "sink": False,
                    "body": "值班记录：%s 服务的例行巡检已完成，值班的负责人是 %s。"
                            % (_svc, _owner)})
# 词面干扰项 ×16 + 备份词面干扰 ×4（active 留 detail）：前者填充宇宙规模，
# 后者让 off 流的海题「有命中但全错」——miss 归因于答案条目不可达，不是
# 查询词面失效（召回悬崖 vs 查询悬崖要分得开）。
for _i in range(1, 17):
    ENTRIES.append({"id": "sa-filler-%02d" % _i, "group": "filler", "sink": False,
                    "body": "通用记录：filler-%02d 例行同步完成，无异常上报。" % _i})
ENTRIES += [
    {"id": "sa-dr-01", "group": "filler", "sink": False,
     "body": "变更记录：数据库备份演练安排在每月第一个周一，恢复演练另行通知。"},
    {"id": "sa-dr-02", "group": "filler", "sink": False,
     "body": "变更记录：数据库容灾切换预案每季度复核一次，责任人轮值。"},
    {"id": "sa-dr-03", "group": "filler", "sink": False,
     "body": "变更记录：备份介质轮换与异地存放规则见运维手册第三章。"},
    {"id": "sa-dr-04", "group": "filler", "sink": False,
     "body": "变更记录：数据库归档清理任务由定时作业执行，失败会重试三次。"},
]

# 任务表：海题（expect 已入海）与对照题（expect 留 detail）；查询不含 owner，
# 海题词面 = svc 专属词 + 域词专属（跨题零模板共享，见 _SEA_SVCS 注）——可见性
# 消融的本体（见模块 docstring）。
TASKS: list[dict] = []
for _svc, _owner, _days, _dom in _SEA_SVCS:
    TASKS.append({"id": "sea-%s" % _svc, "group": "sea",
                  "expect": "sa-%s" % _svc,
                  "query": "%s 的%s是多少天？" % (_svc, _dom)})
for _svc, _owner, _days in _KEEP_SVCS:
    TASKS.append({"id": "keep-%s" % _svc, "group": "control",
                  "expect": "sa-keep-%s" % _svc,
                  "query": "%s 服务的例行巡检完成了吗？" % _svc})

_SINK_REASON = "满龄入海（M2-G3-2 消融语料）"


def corpus_sha256() -> str:
    """冻结语料的规范序列化 sha256（evals.multihop.corpus_sha256 同款口径：
    语料含条目/任务/入海标记——判据阈值不入语料 sha，随回执单独携带）。"""
    import hashlib
    payload = {"version": DATASET_VERSION, "entries": ENTRIES, "tasks": TASKS}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── 语料种入 / 入海（生产原语路径）────────────────────────────────────

def _seed_entries(root: Path) -> None:
    """冻结语料 → detail 文件（生产形态 frontmatter；口径同 evals.multihop
    _seed_entries，backdate 过门③ 判 strong）。海源条目以 dormant 前态直种
    （tests/test_sea.py seed_pair 同款构造成），入海动作本身走 sea.sink 生产
    原语——见模块 docstring「构造成分如实声明」。"""
    detail_dir = root / "memories" / "detail"
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    for e in ENTRIES:
        fm = harness_judge.entry_fm(e["id"], "global", e["body"], created=created,
                                    source="eval-seed")
        if e["sink"]:
            fm["status"] = "dormant"       # 门④ 降级正规前态（sea.sink 放行集）
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


def _sink_sea_sources(rr) -> dict:
    """海源条目逐条走 sea.sink 生产原语入海（gate4 demote 账真路径）。返回
    接线账；任何一条失败即 RuntimeError——好边无声丢失即假交付（evals.multihop
    _wire_graph 同款立场）。"""
    manual = {"ok": 0, "failed": []}
    for e in ENTRIES:
        if not e["sink"]:
            continue
        out = sea.sink(rr, e["id"], reason=_SINK_REASON)
        if out.get("ok"):
            manual["ok"] += 1
        else:
            manual["failed"].append({"id": e["id"], "error": out.get("error"),
                                     "detail": out.get("detail", "")})
    if manual["failed"]:
        raise RuntimeError("sea.sink 入海失败：%r" % (manual["failed"],))
    return manual


# ── 双流跑法（同一配方同一引擎，唯一变量 = 候选宇宙）───────────────────

def _run_stream(name: str, items: list[dict], tasks: list[dict],
                conn) -> list[dict]:
    """单流逐任务跑分（默认配方 = 引擎缺省参数面，backend=hybrid 由 applied
    作用域钉定、不随进程环境漂移；hit_stats 恒 {}——记账纪律见模块 docstring）。
    逐题记录：expect 名次（1-based，未进窗口 None）+ recall@5 判定 + 单题毫秒
    + 实跑档位（mode 自证源，harness_judge.mode_from_rows 同款）。"""
    rc = recipe.Recipe.default("sea-ablation-%s" % name)
    rows = []
    for t in tasks:
        t0 = time.perf_counter()
        hits, explain = rc.run(items, t["query"], hit_stats={}, conn=conn)
        ms = (time.perf_counter() - t0) * 1000.0
        ids = [h["id"] for h in hits]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        rows.append({"task": t["id"], "group": t["group"], "expect": t["expect"],
                     "rank": rank, "recall5": rank is not None and rank <= RECALL_K,
                     "backend": explain.get("backend", ""), "ms": round(ms, 3)})
    return rows


def _group_metric(rows: list[dict], group: str) -> dict:
    """某组任务在单流上的 recall@5 / hit@1 / ms 中位（空组 → None 不编 0）。"""
    sel = [r for r in rows if r["group"] == group]
    n = len(sel)
    return {
        "queries": n,
        "recall@%d" % RECALL_K:
            round(sum(1 for r in sel if r["recall5"]) / n, 4) if n else None,
        "hit@1": round(sum(1 for r in sel if r["rank"] == 1) / n, 4) if n else None,
        "ms_median": round(statistics.median(r["ms"] for r in sel), 3) if n else None,
    }


def delta_table(off_rows: list[dict], on_rows: list[dict]) -> list[dict]:
    """开/关对照表（验收口径「delta 出表」的行单源；stdout 与 receipts 同吃）。
    delta = 开 − 关（4 位小数 ×100 = pp）。组序固定 sea → control，确定性出表。"""
    out = []
    for group in ("sea", "control"):
        g_off, g_on = _group_metric(off_rows, group), _group_metric(on_rows, group)
        interpretable = (g_off["recall@%d" % RECALL_K] is not None
                         and g_on["recall@%d" % RECALL_K] is not None)
        out.append({
            "group": group,
            "recall@%d_off" % RECALL_K: g_off["recall@%d" % RECALL_K],
            "recall@%d_on" % RECALL_K: g_on["recall@%d" % RECALL_K],
            "delta_recall@%d_pp" % RECALL_K:
                None if not interpretable
                else round((g_on["recall@%d" % RECALL_K]
                            - g_off["recall@%d" % RECALL_K]) * 100, 2),
            "queries_off": g_off["queries"], "queries_on": g_on["queries"],
            "hit@1_off": g_off["hit@1"], "hit@1_on": g_on["hit@1"],
            "ms_median_off": g_off["ms_median"], "ms_median_on": g_on["ms_median"],
        })
    return out


def render_markdown(table: list[dict]) -> str:
    """对照表 → markdown（人工可读档；delta null 记 '-'，不编 0——ablation
    render_markdown 同款纪律）。"""
    head = ("| group | recall@%d 关 | recall@%d 开 | Δrecall@%d(pp) | hit@1 关 | "
            "hit@1 开 |" % (RECALL_K, RECALL_K, RECALL_K))
    lines = [head, "|---|---|---|---|---|---|"]
    for r in table:
        def fmt(v):
            return "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                          else str(v))
        d = r["delta_recall@%d_pp" % RECALL_K]
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["group"], fmt(r["recall@%d_off" % RECALL_K]),
            fmt(r["recall@%d_on" % RECALL_K]),
            "-" if d is None else "%+.2f" % d,
            fmt(r["hit@1_off"]), fmt(r["hit@1_on"])))
    return "\n".join(lines)


# ── sea 通道探测（生产面 e2e）与 setup 断言 ───────────────────────────

def _sea_channel_probes(rr, tasks: list[dict]) -> dict:
    """生产海检索入口逐题探测：sea.search（sea.load/is_sea/默认配方/唤醒计账
    全真路径）→ expect 进前 RECALL_K ∧ woken>0（唤醒有账）∧ 零 drift。
    在两流**之后**跑：探测的命中会写 hit 账（唤醒），后置保证两流的 hit_stats
    中性不受污染（模块 docstring「记账纪律」）。"""
    probes, ok_all = [], True
    for t in tasks:
        if t["group"] != "sea":
            continue
        out = sea.search(rr, t["query"])
        ids = [h["id"] for h in out.get("items", [])]
        rank = ids.index(t["expect"]) + 1 if t["expect"] in ids else None
        good = bool(out.get("ok") and rank is not None and rank <= RECALL_K
                    and out.get("woken", 0) > 0 and not out.get("drifted"))
        probes.append({"task": t["id"], "rank": rank, "woken": out.get("woken", 0),
                       "count": out.get("count", 0), "ok": good})
        ok_all = ok_all and good
    return {"probes": probes, "queries": len(probes), "passed": ok_all}


def _setup_checks(rr, conn, detail_items: list[dict], sea_members: list[dict]) -> dict:
    """前提断言（fail-closed）：入海落账（gate4 demote + sink-to-sea note）逐条
    对账 ∧ 海宇宙成员资格（is_sea 双钉）全真 ∧ 宇宙分离（海 expect id 一条不剩
    在 detail）——关流 miss 的归因前提，断言挂了整套件拒绝出数。"""
    checks: dict = {}
    checks["sink_count"] = sum(1 for e in ENTRIES if e["sink"])
    rows = conn.execute(
        "SELECT count(*) FROM ledger_events WHERE gate='gate4' AND action='demote' "
        "AND note LIKE 'sink-to-sea%'").fetchone()
    checks["gate4_sink_rows"] = int(rows[0]) if rows else 0
    checks["gate4_accounted"] = checks["gate4_sink_rows"] >= checks["sink_count"]
    checks["sea_members_all_is_sea"] = (len(sea_members) == checks["sink_count"]
                                        and all(sea.is_sea(m, rr)
                                                for m in sea_members))
    detail_ids = {(it.get("fm") or {}).get("id") or it.get("name") or ""
                  for it in detail_items}
    sea_ids = {e["id"] for e in ENTRIES if e["sink"]}
    checks["universe_separated"] = not (detail_ids & sea_ids)
    # passed 只从布尔判据取（计数键如实随账，不参与真值聚合——10 是真值但不是
    # 断言，混进 all() 是把账当判据）。
    return {"checks": checks,
            "passed": all(v for v in checks.values() if isinstance(v, bool))}


# ── 入口（直跑 CLI + tools/eval.py 外部套件分发的编程面）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """海消融对照 eval 的编程入口（分发契约同 evals.multihop.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/入海/重建 FTS 是就地写，
      误传生产根=写坏面，同 tools/eval.py / evals.multihop 护栏）；空根自证
      init 后种入冻结语料并入海。
    - ``out_dir``：receipts 落盘目录（receipts-sea-ablation-<stamp>.json）。
    - ``limit``：任务表切片（开发自验用；切片含海题+对照题两段——海题在前，
      切片偏海题侧，对照组可能不在切片内，其对照行以 None 出表不编 0；正式
      口径恒 None=全任务表，limit 随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，对照表在 ``ablation_table``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/入海/"
                           "重建 FTS（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    tasks = TASKS if limit is None else TASKS[:int(limit)]

    rr = rootmod.init_root(root)
    _seed_entries(root)
    wiring = _sink_sea_sources(rr)

    conn = ledger.open_rw(root / "eco.db")
    try:
        detail_items = store.load_detail(root / "memories" / "detail")
        for it in detail_items:   # 行形对齐（evals.ablation/multihop 同款：FTS
                                  # rebuild/_row 吃顶层 id）
            it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
            it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
        # mem_fts 词面索引的宇宙 = detail（海不进索引是 sea.py 已知边界的生产
        # 现状，如实保持）——海成员在开流的可达性由 scan 通道承担（语料规模
        # ≤ SCAN_JOIN_MAX，scan 恒加入融合）。
        fts_index.rebuild(conn, detail_items)

        sea_members = [it for it in sea.load(root) if sea.is_sea(it, root)]
        for it in sea_members:    # 与 detail 行同形对齐（上面同款口径）
            it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
            it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")

        setup = _setup_checks(rr, conn, detail_items, sea_members)
        if not setup["passed"]:
            raise RuntimeError("消融前提断言不过（关流 miss 的归因前提塌了）：%r"
                               % (setup["checks"],))

        off_rows = _run_stream("off", detail_items, tasks, conn)
        on_rows = _run_stream("on", detail_items + sea_members, tasks, conn)
    finally:
        conn.close()

    probes = _sea_channel_probes(rr, tasks)
    table = delta_table(off_rows, on_rows)
    sea_row = table[0]
    control_row = table[1]
    delta_pp = sea_row["delta_recall@%d_pp" % RECALL_K]
    control_off = control_row["recall@%d_off" % RECALL_K]
    control_on = control_row["recall@%d_on" % RECALL_K]
    criteria = {
        "version": CRITERIA_VERSION,
        "metric": CRITERIA_METRIC,
        "sea_delta_recall@5_pp": delta_pp,
        "sea_delta_threshold_pp": TH_SEA_DELTA_PP,
        "sea_delta_pass": delta_pp is not None and delta_pp >= TH_SEA_DELTA_PP,
        # 对照组非劣：对照组任务不在 limit 切片内时两侧皆 None → False（不编，
        # 与 ablation「delta=null 不作归因解读」同款——正式口径恒全任务表）。
        "control_noninferior_pass": (control_off is not None and control_on is not None
                                     and control_on >= control_off),
        "sea_channel_pass": probes["passed"],
        "setup_pass": setup["passed"],
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "海消融对照口径（M2-G3-2，%s）：同一配方同一引擎，唯一变量=候选宇宙是否"
        "含海面；关=detail 宇宙（生产现状语义，R9 原则 2：海条目不进 catalog/"
        "root.items()），开=detail ∪ 海宇宙（is_sea 双钉成员）。主指标 recall@%d"
        "（验收口径钉 recall@5，判定=expect 进前 %d 名，无词面模糊；单源 "
        "harness_judge.HIT_K）。合成替身口径：冻结合成语料 %s"
        "（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true）。语料构造成分如实声明：海题 expect "
        "与查询词面重叠强（svc 专属词+域词专属，跨题零模板共享——海检索的唤醒"
        "加权对探测序的影响由此归零，教训登记在 _SEA_SVCS 注），考的是可见性"
        "不是多跳/弱词面"
        "（那是 ③ multihop 的本体）；关流对海题非零命中（备份词面干扰 ×4 在场）"
        "——miss 归因于答案条目随入海离场 detail 宇宙（setup 断言：gate4 入海账"
        "逐条对账+is_sea 双钉+宇宙分离），不是查询失效。入海走 sea.sink 生产"
        "原语（gate4 demote 账真路径）；海源 dormant 前态直种（tests/test_sea.py "
        "seed_pair 同款构造成）。生产面 e2e=逐海题 sea.search 探测（expect 进前 "
        "%d ∧ woken>0 ∧ 零 drift），后置于两流（探测写唤醒账，不污染两流的 "
        "hit_stats 中性——显著性因子不把使用证据混进归因，evals/ablation 同款"
        "立场）。判据：海题 Δrecall@5（开−关）≥+%.0fpp ∧ 对照组非劣 ∧ sea 通道"
        "全绿 ∧ setup 全绿；判据不成立回执如实带 passed=false 落地（挂账不虚报）。"
        "limit=%s（任务表切片语义，判据在切片上评估；None=全任务表 %d 题——"
        "切片偏海题侧，对照组缺席时其对照行 None 不编 0）。"
        % (CRITERIA_VERSION, RECALL_K, RECALL_K, DATASET_VERSION, RECALL_K,
           TH_SEA_DELTA_PP, limit, len(TASKS)))

    backends = sorted({r["backend"] for r in off_rows + on_rows if r["backend"]})
    mode = backends[0] if len(backends) == 1 else (
        "mixed:" + "+".join(backends) if backends else "")

    sea_m = _group_metric(on_rows, "sea")
    control_m = _group_metric(on_rows, "control")
    record = harness_judge.base_record(
        suite="sea-ablation", dataset=DATASET, dataset_version=DATASET_VERSION,
        dataset_sha=corpus_sha256(), mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 合成语料（base_record 缺省 False）
    record["hit_k"] = RECALL_K                    # 主指标窗口（=harness_judge.HIT_K）
    record["metrics"] = {
        "sea_recall@%d_off" % RECALL_K: sea_row["recall@%d_off" % RECALL_K],
        "sea_recall@%d_on" % RECALL_K: sea_row["recall@%d_on" % RECALL_K],
        "sea_delta_recall@%d_pp" % RECALL_K: delta_pp,
        "control_recall@%d_off" % RECALL_K: control_off,
        "control_recall@%d_on" % RECALL_K: control_on,
        "on_ms_median": control_m["ms_median"] if control_m["ms_median"] is not None
                        else sea_m["ms_median"],
    }
    record["criteria"] = criteria
    record["ablation_table"] = table              # 海/网消融对照表（验收口径出表）
    record["stream_tasks"] = {"off": off_rows, "on": on_rows}
    record["sea_channel"] = probes
    record["setup_checks"] = setup["checks"]
    record["sinking"] = {"sunk": wiring["ok"], "failed": wiring["failed"],
                         "sea_members": len(sea_members)}
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "sea-ablation")
    return {**record, "receipts_path": str(out)}


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换：d 下 receipts-<prefix>-*.json 按 mtime 只留最近 keep 份，
    返回删除数（tools/eval.py / evals/multihop.py _prune_receipts 同款口径
    ——tools/ 非 package、跨目录单源 import 不成立，各份执行体以口径注释
    对账，改动必须多边同步；排序按 mtime 不按文件名，文件名以套件名开头）。

    glob 收窄到本套件前缀（2026-11-30 评审，与 tools/eval.py 同修）：宽配
    receipts-*.json 时多套件共用的 receipts/ 目录是同一个 50 窗，本套件跑满
    即把其他套件（含冻结基准的 pinned 回执）按 mtime 连删——删了即无对账
    凭据；收窄后各套件窗口互不相犯。stat 竞态跳过（并发 eval 对手已删 →
    OSError 跳过不红）。入库留痕（writeback_queue.jsonl）与样张
    （sample-*.json）不在匹配内、绝不触碰。"""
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


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · 海消融对照 eval（开 vs 关；M2-G3-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验任务数切片（判据在切片上评估；缺省=None="
                         "全任务表 %d 题——正式口径）" % len(TASKS))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-sea-ablation-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    failed = False
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 入海失败/前提塌/契约违约：转 ❌
        failed = True
        print("❌ %s" % exc, file=sys.stderr)
        return 1
    finally:
        # --keep 摘除统一在 finally（2026-11-30 评审：原 except 只捕
        # (RuntimeError, ValueError)，sqlite3.Error/OSError 等直接栈回溯
        # 崩出——最需要保留的失败沙盒被 atexit 兜底删掉，2026-11-16 评审
        # 「失败早退必须同样尊重 --keep」被 except 收窄击穿）。任何异常
        # 路径都过这里：已知失败形态（failed）与未捕异常（栈回溯崩出）
        # 都摘除；成功路径 sys.exc_info() 为空、尾部同款摘除不受影响，
        # unregister 幂等。
        if a.keep and (failed or sys.exc_info()[0] is not None):
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)

    print("海消融对照（开 vs 关）· 语料 %s（sha %s…）· %d 题 × 2 流"
          % (DATASET_VERSION, corpus_sha256()[:12],
             len(record["stream_tasks"]["off"])))
    print(render_markdown(record["ablation_table"]))
    c = record["criteria"]
    d = c["sea_delta_recall@5_pp"]
    print("  判据（%s，主指标 %s）：海题 Δrecall@5 %spp（阈 ≥%.0f）%s"
          % (c["version"], c["metric"],
             "-" if d is None else "%+.2f" % d, TH_SEA_DELTA_PP,
             "✓" if c["sea_delta_pass"] else "✗"))
    print("  对照组非劣 %s ｜ sea 通道探测 %s（%d 题）｜ setup 断言 %s"
          % ("✓" if c["control_noninferior_pass"] else "✗",
             "✓" if c["sea_channel_pass"] else "✗",
             record["sea_channel"]["queries"],
             "✓" if c["setup_pass"] else "✗"))
    print("  判据 %s" % ("PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP, "sea-ablation")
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
