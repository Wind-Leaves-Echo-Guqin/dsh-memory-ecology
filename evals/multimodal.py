#!/usr/bin/env python3
"""evals.multimodal —— ⑫ 跨模态 eval（M7-G3-1；registry ⑫ 命令=
``python tools/eval.py --suite multimodal``，挂上限表 ⑫ 四轴判据）。

四段判据（蓝图 §4⑫ 证明口径逐字：六模态 roundtrip+哈希校验 + caption 检索
hit@1 ≥0.95 + core 旗标断言 + tool-trace×poignancy 联动 e2e；规模轴
（20k 速率发布）归 bench ``attachment_ingest@20k``/``attachment_retention@20k``
——本套件不重复计速率，判据账里如实引用 bench 靶名）：

  · **段① 六模态 roundtrip+哈希校验**：text/PDF/图/音/视/tool-trace 六个
    fixture（每模态一文件）过 ``attachment.ingest`` 统一管线 → 行/二进制/
    sha256 复算三面 roundtrip；同内容再摄取 → already（内容寻址去重）；
    二进制单字节翻转 → verify 必红（哈希校验判据的可执行化身）、还原即绿。
  · **段② caption 检索 hit@1 ≥0.95**：20 个冻结 caption 任务（宿主供给
    caption/OCR 文本——截图/录音/文档各自带独有锚点：错误码/工单号/数字）+
    每任务 1 条词面部分重叠的干扰条目 + 4 条背景条目，全部经门① 整合进
    detail 后按生产检索（retrieve.search）逐题判定 hit@1——判据轴有判别力：
    干扰条目与查询共享次要词面，锚点 token 只在正确 caption 派生条目里。
  · **段③ core 旗标断言**：``attachment.vision_probe().available=False``
    （core 档无 eco[vision] extra——自动 caption/OCR 生成关闭、旗标显式），
    且 caption 宿主供给的摄取/FTS5 索引/检索全链 core 档可用（不假装等价）。
  · **段④ tool-trace×poignancy 联动 e2e**：失败工具 trace 附件（failed=True）
    摄取 → cost 账本桥（attachment.ingest 写实账）→ 门① 整合 →
    ``poignancy.assign_root`` 真班 → 派生条目 poignancy ≥0.6 且 provenance
    规则=tool-failure（机制在环，非手植）→ 生产检索命中该事件条目 →
    ``attachment.chain`` 回放附件链（marker → 行 → 二进制哈希复算）。

公开 fixture 口径（蓝图 ⑫「公开 fixture 优先，不可得则自建冻结集+recipe
公开——同手残差按 §0 声明」）：公开跨模态记忆 fixture 在 M0 二批审计判可得
前**不可得**——本套件为自建内联冻结集（本文件字节即语料，
dataset_placeholder=true，同 ⑱/㊻/㊼ 口径）；fixture 二进制是合成载荷、
caption 是宿主供给文本（机制层零模型调用，自动生成属 eco[vision] extra 档）。

红线（同 tools/eval.py / evals.poignancy）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
commit 必填，git 不可得在跑题之前 fail-fast。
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import (attachment, fts_index, gates, paths,  # noqa: E402
                            poignancy, retrieve, root as rootmod, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")     # 同 bench/eval/poignancy：宿主旗标
                                               # 启动即摘（评测恒跑缺省档）
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                     # 回执轮换窗口（tools/eval.py 同款口径）
HIT1_FLOOR = 0.95                      # 蓝图 ⑫ 质量轴判据（registry ⑫ 同值）

# ── 版本锚点（语料/判据口径改动必 bump；receipts 与此同源）────────────

CRITERIA_VERSION = "multimodal-criteria/1"
DATASET = "multimodal"                 # 回执 suite 名/文件名前缀（=registry ⑫ 正名）
SET_VERSION = "multimodal-inline-v1"   # 内联 fixture+任务表版本（本文件字节即语料）

# ── 冻结语料（内联；dataset sha256 = 本节规范 JSON 的 sha256）───────────
#
# 段② 的 20 个 caption 任务：fixture 按模态命名后缀（载荷是确定性合成字节
# ——caption 才是检索语义的载体，机制层不解析二进制）；query 是自然提问；
# distractor 与查询共享次要词面（判据轴有判别力），锚点 token 只在 caption。
# 模态覆盖：image×8 / pdf×4 / audio×3 / video×3 / text×2 / tool-trace×1
# ——六模态全在 20 任务表内（模态数轴的检索面见证）。

CAPTION_TASKS = [
    {"id": "cap-01", "modality": "image",
     "caption": "登录页截图：输入工号后点登录，页面弹红色横幅『认证失败 E-4172』，浏览器 Chrome 120。",
     "query": "认证失败 E-4172 的报错截图说的是哪次登录",
     "distractor": "认证体系的历史：早期用短信验证码登录，后来统一切到工号加密码，提示语改过三轮。"},
    {"id": "cap-02", "modality": "image",
     "caption": "部署流水线截图：订单服务 v2.3 发布卡在灰度 10% 那一步，控制台报 Gateway Timeout。",
     "query": "订单服务 v2.3 灰度发布卡住是哪张图",
     "distractor": "发版归档的口径：这半年的发布各有各的故事，灰度策略本季度调过两轮，"
                   "当时的审批记录都扫进周报附件里存着。"},
    {"id": "cap-03", "modality": "image",
     "caption": "监控大盘截图：支付网关 p99 延迟 3.2 秒，队列积压 14000 条，时间 11 月 18 日 14:05。",
     "query": "支付网关 p99 延迟三秒多的监控大盘截图",
     "distractor": "监控大盘的布局说明：左列是延迟曲线，右列是队列深度，顶部一排是圈层切换按钮。"},
    {"id": "cap-04", "modality": "image",
     "caption": "错误弹窗截图：导出报表时提示『磁盘空间不足』，路径 D:\\backup，剩余 0 字节。",
     "query": "磁盘空间不足导出失败的弹窗截图",
     "distractor": "备份目录的清理约定：backup 目录走保留期 sweep，导出临时文件当天手工清。"},
    {"id": "cap-05", "modality": "image",
     "caption": "白板照片：迁移方案讨论写了『先补账、后重放』，右下角是老周签名。",
     "query": "先补账后重放那次白板讨论的照片",
     "distractor": "迁移方案文档的目录：背景、目标、风险清单、回滚预案，共四节附录两张图。"},
    {"id": "cap-06", "modality": "pdf",
     "caption": "季度合同 PDF：供应商为青云物流，结算周期 45 天，违约金按日千分之三。",
     "query": "青云物流的结算周期是多少天",
     "distractor": "供应商名册：北岭印刷、望江传媒、青云物业三家今年的合同都在续签流程里。"},
    {"id": "cap-07", "modality": "pdf",
     "caption": "架构评审 PDF：网关层限流阈值 800 QPS，超限走队列削峰，附录有压测曲线。",
     "query": "网关限流阈值 800 QPS 出自哪份文档",
     "distractor": "网关层的模块划分：路由、鉴权、限流三个插件位，压测脚本归运维仓库管。"},
    {"id": "cap-08", "modality": "pdf",
     "caption": "入职协议 PDF：保密期两年，竞业补偿按月工资百分之三十，签署人是林晓。",
     "query": "林晓签的竞业补偿比例是多少",
     "distractor": "人事流程备忘：入职材料含协议、保密承诺与设备清单，签署人各执一份。"},
    {"id": "cap-09", "modality": "audio",
     "caption": "站会录音转写：前端说联调环境今晚重建，后端确认 mock 服务继续开到周五。",
     "query": "联调环境哪天重建的站会录音",
     "distractor": "站会的固定议程：昨日进展、今日计划、阻塞项三段，录音归档按周命名。"},
    {"id": "cap-10", "modality": "audio",
     "caption": "客户电话录音转写：王经理要求发票抬头改成『云帆科技』，税号以邮件为准。",
     "query": "发票抬头改成云帆科技的客户电话录音",
     "distractor": "开票流程说明：抬头信息以系统档案为准，修改要走邮件确认并抄送财务。"},
    {"id": "cap-11", "modality": "audio",
     "caption": "复盘会录音转写：值班级承认告警静音了一小时，承诺下次双人值班。",
     "query": "告警被静音一小时的复盘会录音",
     "distractor": "值班制度条文：告警分级响应，P1 十分钟内应答，静音需组长审批。"},
    {"id": "cap-12", "modality": "video",
     "caption": "操作录屏：数据库主从切换演练，从库提升主耗时 42 秒，画面右下角有计时器。",
     "query": "主从切换耗时 42 秒的演练录屏",
     "distractor": "数据库本季度的运维演练排了切换、恢复、扩容三项，每项完成后都要"
                   "出报告与时间线记录，录屏归档另有索引。"},
    {"id": "cap-13", "modality": "video",
     "caption": "会议录像：Q4 规划会上白板写了『降本 15%』，讨论集中在采购合并。",
     "query": "降本 15% 的 Q4 规划会议录像",
     "distractor": "Q4 的 OKR 草案：目标一是稳定性，目标二是交付效率，成本目标挂在 O3。"},
    {"id": "cap-14", "modality": "video",
     "caption": "复现录屏：并发下单时库存出现负数，第 37 秒画面刷新后重现为负三。",
     "query": "库存变负数的复现录屏出现在第几秒",
     "distractor": "库存模块的并发设计：扣减走乐观锁，重试三次仍失败就落补偿队列。"},
    {"id": "cap-15", "modality": "text",
     "caption": "交接备忘：路由表迁移脚本要跑两遍，第一遍 dry-run，第二遍才真正切换。",
     "query": "路由表迁移脚本要跑几遍的交接备忘",
     "distractor": "路由表的日常维护约定：新增圈先在测试圈演练，一周后并入生产路由。"},
    {"id": "cap-16", "modality": "text",
     "caption": "会议纪要：搜索相关性优化立项，负责人陈默，里程碑下月十五号验收。",
     "query": "搜索相关性优化的负责人是谁",
     "distractor": "本季度的立项清单：向量召回、图扩展、相关性优化三条线并行推进。"},
    {"id": "cap-17", "modality": "tool-trace",
     "caption": "CI 日志 trace：integration 测试套件在第 214 秒超时退出，exit code 124。",
     "query": "integration 测试超时退出的 CI 日志",
     "distractor": "CI 流水线说明：单测五分钟、集成二十分钟两档超时，超时自动重跑一次。"},
    {"id": "cap-18", "modality": "image",
     "caption": "工单系统截图：SRE-2841 工单标记为待复核，指派给值班组，SLA 剩 4 小时。",
     "query": "SRE-2841 工单的状态是什么",
     "distractor": "工单流转规则：新建、处理中、待复核、已关闭四态，复核归值班组。"},
    {"id": "cap-19", "modality": "pdf",
     "caption": "验收报告 PDF：冷启动 4.2 秒达标，签收方运维组，备注写着 12 月复测。",
     "query": "冷启动 4.2 秒达标出自哪份验收报告",
     "distractor": "性能预算一览：冷启动预算五秒，注入预算 80 毫秒，检索预算 30 毫秒。"},
    {"id": "cap-20", "modality": "video",
     "caption": "演示录像：新目录面板的拖拽排序，末尾演示了批量圈选功能。",
     "query": "拖拽排序演示的是哪段录像",
     "distractor": "目录面板的交互规范：单选点击、双击进入、右键菜单三档，拖拽排序在规划里。"},
]

# 段② 背景条目（无锚点；让检索宇宙不是只有任务相关条目）
BACKGROUND = [
    "记忆生态的圈层模型：主圈放物理法则，副圈按项目分野，跨圈命中要落账。",
    "四道门的分工：写入整合、配额巩固、画像蒸馏、复核降级，门间走账本对账。",
    "检索预算的分档：目录、注入、披露各有字符上限，超限按显著性截断。",
    "会话交接的四步：立契、预备、领走、收口，断在半程的任务会挂显著性。",
]

# 段④ 的失败工具 trace fixture（≥ poignancy.TOOLFAIL_COST_CHARS=4000 字符——
# cost 账本桥的阈值语义归 poignancy 单源；trace 文本自带独特锚点）
TRACE_ANCHOR = "ECO-TRACE-7F3A"
_TRACE_HEAD = (
    "Traceback (most recent call last):\n"
    "  File \"deploy_worker.py\", line 88, in run_pipeline\n"
    "    result = stage.compile(plan)\n"
    "  File \"stages/compile.py\", line 143, in compile\n"
    "    raise BuildError(\"灰度阶段编译失败：连接池上限配置错误，\"\n"
    "                     \"网关超时率从 0.2% 升到 7.4%，p99 延迟突破 3 秒\")\n"
    "BuildError: [ANCHOR] 灰度阶段编译失败：连接池上限配置错误，网关超时率从 "
    "0.2% 升到 7.4%，p99 延迟突破 3 秒，值班决定整版回滚到上一版本。\n"
).replace("[ANCHOR]", TRACE_ANCHOR)
TRACE_TEXT = _TRACE_HEAD + "".join(
    "at retry loop %d: worker %d aborted after health probe timeout; see "
    "incident channel for the rollback decision record.\n" % (k, k // 2)
    for k in range(42))


# ── fixture 载荷（确定性合成字节；caption 是检索语义载体——机制层不解析
#    二进制，载荷保真由 sha256 roundtrip 承担）───────────────────────────

def _payload(task_id: str, modality: str) -> bytes:
    head = {
        "text": b"", "pdf": b"%PDF-1.4\n", "image": b"\x89PNG\r\n\x1a\n",
        "audio": b"RIFF\x24\x00\x00\x00WAVE", "video": b"\x00\x00\x00\x18ftypisom",
        "tool-trace": b"",
    }[modality]
    body = TRACE_TEXT if modality == "tool-trace" else (
        "fixture %s 载荷（合成——dataset_placeholder）\n" % task_id * 24)
    return head + body.encode("utf-8")


_SUFFIX = {"text": "txt", "pdf": "pdf", "image": "png", "audio": "wav",
           "video": "mp4", "tool-trace": "trace"}


def _fixture(root, task_id: str, modality: str) -> Path:
    d = getattr(root, "path", root) / "inbox"
    d.mkdir(parents=True, exist_ok=True)
    f = d / ("%s.%s" % (task_id, _SUFFIX[modality]))
    f.write_bytes(_payload(task_id, modality))
    return f


# ── 种入 helpers（evals.poignancy 同款口径）───────────────────────────

def _seed(root, eid: str, body: str, *, kind: str = "semantic") -> None:
    root = getattr(root, "path", root)
    fm = harness_judge.entry_fm(eid, "global", body,
                                created="2026-11-01T00:00:00",
                                source="eval-seed")
    fm["type"] = kind
    paths.write_atomic(root / "memories" / "detail" / (eid + ".md"),
                       store.dump_frontmatter(fm, body))


def _load(root) -> list[dict]:
    root = getattr(root, "path", root)
    return store.load_detail(root / "memories" / "detail")


def _entry_by_fp(root, fp: str) -> str | None:
    """候选指纹 → 门① 派生条目 id（gate1 的 id = mem-<日>-<fp[:8]>，按 fm.fp
    精确对账，不靠词面猜）。"""
    for it in _load(root):
        if (it.get("fm") or {}).get("fp") == fp:
            return it.get("fm", {}).get("id") or it.get("name")
    return None


# ── 段① 六模态 roundtrip+哈希校验 ────────────────────────────────────

def _phase_roundtrip(sandbox: Path) -> dict:
    rt = rootmod.init_root(sandbox / "roundtrip")
    inbox = sandbox / "inbox-roundtrip"
    inbox.mkdir(parents=True, exist_ok=True)
    rows, ok_all = [], True
    for mod in attachment.MODALITIES:
        tid = "rt-%s" % mod
        f = inbox / ("%s.%s" % (tid, _SUFFIX[mod]))
        payload = _payload(tid, mod)
        f.write_bytes(payload)
        r = attachment.ingest(rt, f,
                              caption="roundtrip 用例 %s（%s 模态）" % (tid, mod),
                              failed=(mod == "tool-trace"))
        sha = r.get("sha256", "")
        want = hashlib.sha256(payload).hexdigest()
        v = attachment.verify(rt, sha)
        bp = attachment.binary_path(rt, sha)
        row_ok = bool(r.get("ok") and not r.get("already")
                      and r.get("modality") == mod
                      and sha == want and bp.is_file()
                      and bp.read_bytes() == payload
                      and v.get("ok") and v.get("hash_ok"))
        # 内容寻址去重：同内容再摄取 → already
        r2 = attachment.ingest(rt, f, caption="再次摄取")
        dedup_ok = bool(r2.get("already") and r2.get("sha256") == sha)
        rows.append({"case": tid, "modality": mod, "sha256": sha[:12],
                     "verify": v.get("hash_ok"), "dedup": dedup_ok,
                     "ok": row_ok and dedup_ok})
        ok_all = ok_all and row_ok and dedup_ok

    # 哈希校验必红必绿：单字节翻转 → verify 红；还原 → 绿
    png = next(r for r in rows if r["modality"] == "image")
    sha_full = hashlib.sha256(_payload(png["case"], "image")).hexdigest()
    bp = attachment.binary_path(rt, sha_full)
    orig = bp.read_bytes()
    bp.write_bytes(orig[:-1] + bytes([orig[-1] ^ 0x01]))
    tamper = attachment.verify(rt, sha_full)
    tamper_ok = (tamper.get("binary_present")
                 and tamper.get("hash_ok") is False)
    bp.write_bytes(orig)
    restored = attachment.verify(rt, sha_full).get("hash_ok") is True
    stats = attachment.stats(rt.connect_ro())
    return {"rows": rows, "roundtrip_pass": ok_all,
            "tamper_detect_pass": bool(tamper_ok and restored),
            "modalities": len(rows), "stats": stats}


# ── 段② caption 检索 hit@1 ≥0.95（+ FTS5 直查自证）───────────────────

def _phase_caption(sandbox: Path, tasks: list[dict]) -> dict:
    croot = rootmod.init_root(sandbox / "caption")
    rows, misses = [], []
    for t in tasks:
        f = _fixture(croot, t["id"], t["modality"])
        r = attachment.ingest(croot, f, caption=t["caption"])
        fp = (r.get("candidate") or {}).get("fp")
        if not fp:
            return {"pass": False, "why": "cap-%s 候选未落（%r）" % (t["id"], r)}
        rows.append({"task": t, "fp": fp})
    for bi, bg in enumerate(BACKGROUND):
        _seed(croot, "bg-%d" % bi, bg)
    n_d = 0
    for t in tasks:
        _seed(croot, "dis-%s" % t["id"], t["distractor"])
        n_d += 1
    rep = gates.integrate(croot)               # 门① 整合：caption 候选 → detail
    items = _load(croot)
    for row in rows:
        row["expect"] = _entry_by_fp(croot, row["fp"])
    fts_hits = 0
    conn = croot.connect_ro()
    try:
        for row in rows:                       # caption 入 FTS5 的直接自证
            if any(str(h.get("id", "")).startswith(attachment.FTS_ID_PREFIX)
                   for h in fts_index.search(conn, row["task"]["caption"][:12],
                                             limit=8)):
                fts_hits += 1
    finally:
        conn.close()
    hits1, backends = 0, set()
    for row in rows:
        t = row["task"]
        meta: dict = {}
        res = retrieve.search(items, t["query"], limit=8, meta=meta)
        backends.add(meta.get("backend"))
        ids = [h["id"] for h in res]
        rank = ids.index(row["expect"]) + 1 if row["expect"] in ids else None
        row["hit1"] = rank == 1
        row["rank"] = rank
        hits1 += 1 if rank == 1 else 0
        if rank != 1:
            misses.append({"task": t["id"], "rank": rank, "top": ids[:2]})
    n = len(rows)
    hit1 = round(hits1 / n, 4) if n else None
    return {"pass": hit1 is not None and hit1 >= HIT1_FLOOR,
            "hit1": hit1, "tasks": n, "distractors": n_d,
            "background": len(BACKGROUND), "fts_hits": fts_hits,
            "gates_new": rep.get("new"), "backend": sorted(b for b in backends if b),
            "misses": misses[:10], "rows":
                [{"task": r["task"]["id"], "modality": r["task"]["modality"],
                  "hit1": r.get("hit1"), "rank": r.get("rank")} for r in rows]}


# ── 段④ tool-trace×poignancy 联动 e2e ────────────────────────────────

def _phase_poignancy(sandbox: Path) -> dict:
    froot = rootmod.init_root(sandbox / "failure")
    f = froot.path / "inbox-fail"
    f.mkdir(parents=True, exist_ok=True)
    trace_file = f / "deploy-failure.trace"
    trace_file.write_text(TRACE_TEXT, encoding="utf-8")
    r = attachment.ingest(froot, trace_file, modality="tool-trace",
                          caption="工具失败现场：%s 构建崩溃，连接池上限配置错误" % TRACE_ANCHOR,
                          failed=True, session="sess-fail")
    bridge = r.get("bridge") or {}
    if not (r.get("ok") and bridge.get("cost_bridge") and bridge.get("expected")):
        return {"pass": False, "why": "cost 桥未按预期接通：%r" % r}
    rep = gates.integrate(froot)
    fp = (r.get("candidate") or {}).get("fp")
    expect = _entry_by_fp(froot, fp) if fp else None
    assign = poignancy.assign_root(froot)      # 真班：规则源信号 → poignancy
    items = _load(froot)
    it = next((i for i in items if (i.get("fm") or {}).get("id") == expect), None)
    if it is None:
        return {"pass": False, "why": "派生条目未入 detail（fp=%r）" % fp}
    fm = it["fm"]
    prov = json.loads(fm.get(poignancy.FM_PROV) or "{}")
    got_rules = set((prov.get("sources", {}).get("rule") or {}).get("rules") or {})
    poi_ok = (float(fm.get(poignancy.FM_KEY) or 0)
              >= poignancy.RULE_WEIGHTS["tool-failure"]
              and "tool-failure" in got_rules)
    # 检索该事件 → 命中派生条目 → 回放附件链（marker → 行 → 哈希复算）
    meta: dict = {}
    res = retrieve.search(items, "构建崩溃 连接池 上限 现场回放", limit=5, meta=meta)
    ids = [h["id"] for h in res]
    hit_ok = expect in ids
    ch = attachment.chain(froot, it["body"])
    chain_ok = bool(ch.get("ok") and ch.get("markers")
                    and ch["markers"][0] == r.get("sha256"))
    conn = froot.connect_ro()
    try:
        ledger_cost = int(conn.execute(
            "SELECT count(*) FROM cost WHERE session='sess-fail'").fetchone()[0])
    finally:
        conn.close()
    return {"pass": bool(poi_ok and hit_ok and chain_ok and ledger_cost >= 1),
            "poignancy": fm.get(poignancy.FM_KEY), "rules": sorted(got_rules),
            "poignancy_pass": poi_ok, "retrieval_hit": hit_ok,
            "chain_pass": chain_ok, "chain_markers": len(ch.get("markers") or []),
            "ledger_cost_rows": ledger_cost, "gates_new": rep.get("new"),
            "assign_assigned": assign.get("assigned"),
            "entry": expect, "sha256": r.get("sha256", "")[:12],
            "bridge_chars": bridge.get("chars")}


# ── 段③ core 旗标断言 ────────────────────────────────────────────────

def _phase_core_flag() -> dict:
    probe = attachment.vision_probe()
    core_off = probe.get("available") is False
    reason_ok = "eco[vision]" in str(probe.get("reason") or "")
    # 旗标只关「自动生成」，不关「管线本体」：宿主供给 caption 的摄取+FTS5+
    # 检索全链 core 档可用——由段② 全程在无 captioner 的本进程内完成背书，
    # 这里再钉一次「注册了 captioner 旗标才翻」的契约面。
    attachment.register_captioner(lambda payload, name: "临时 caption")
    probe_on = attachment.vision_probe(refresh=True).get("available") is True
    attachment.register_captioner(None)
    probe_reset = attachment.vision_probe(refresh=True).get("available") is False
    return {"pass": bool(core_off and reason_ok and probe_on and probe_reset),
            "core_available": probe.get("available"),
            "reason_mentions_extra": reason_ok,
            "register_toggle_pass": bool(probe_on and probe_reset)}


# ── run（外部套件分发契约）+ 回执 ─────────────────────────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑫ multimodal eval 的编程入口（run(root=, out_dir=, limit=)）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/种入就地写）。
    - ``out_dir``：receipts 落盘目录（receipts-multimodal-<stamp>.json）。
    - ``limit``：caption 任务表切片（开发自验；None=全 20 任务正式口径；
      切片随回执入账，dataset sha 恒为全量冻结语料的）。
    - 返回 receipts record（判据账在 ``criteria``，逐段对账表在 record 顶层）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/种入"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    n_tasks = len(CAPTION_TASKS) if limit is None else min(len(CAPTION_TASKS),
                                                           int(limit))
    tasks = CAPTION_TASKS[:n_tasks]

    root.mkdir(parents=True, exist_ok=True)   # 沙盒父目录（mkdtemp 需在场）
    sandbox = Path(tempfile.mkdtemp(prefix="multimodal-", dir=root))
    rt = _phase_roundtrip(sandbox)
    cap = _phase_caption(sandbox, tasks)
    core = _phase_core_flag()
    poi = _phase_poignancy(sandbox)

    criteria = {
        "version": CRITERIA_VERSION,
        "glyph": "⑫", "grade": "C",
        "source": ("蓝图 §4 ⑫（docs/超越SOTA蓝图-v3.5.0-设计.md:422-435）+ §9 判据表"
                   "（:1147）+ 上限表·⑫"),
        "roundtrip_modalities": rt["modalities"],
        "roundtrip_pass": bool(rt["roundtrip_pass"]),
        "hash_tamper_detect_pass": bool(rt["tamper_detect_pass"]),
        "caption_tasks": cap["tasks"],
        "caption_hit1": cap["hit1"],
        "caption_hit1_threshold": HIT1_FLOOR,
        "caption_hit1_pass": bool(cap["pass"]),
        "caption_fts_hits": cap["fts_hits"],
        "core_flag_pass": bool(core["pass"]),
        "tool_trace_poignancy_pass": bool(poi["pass"]),
        "tool_trace_poignancy_value": poi.get("poignancy"),
        "chain_markers": poi.get("chain_markers"),
        "scale_axis": ("bench attachment_ingest@20k / attachment_retention@20k"
                       "（tools/bench.py；registry ⑫「20k 速率发布」）——本套件"
                       "不重复计速率"),
        "internal_caliber": {
            "fixture_state": "公开跨模态记忆 fixture 不可得（M0 二批审计判可得性）"
                            "→ 自建内联冻结集（%s，本文件字节即语料；"
                            "dataset_placeholder=true），recipe=本套件即公开"
                            % SET_VERSION,
            "caption_source": "caption/OCR 由宿主供给（机制层零模型调用）；自动"
                              "生成=eco[vision] extra 由 register_captioner 注入，"
                              "core 档旗标显式关（不假装等价）",
            "vector_tier": "caption 入向量随 eco[vec] 接线批——本批如实留账未落",
            "discriminative": "干扰条目与查询共享次要词面，锚点 token 只在正确 "
                              "caption 派生条目——hit@1 判据轴有判别力",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    corpus_canon = json.dumps(
        {"tasks": [{k: t[k] for k in ("id", "modality", "caption", "query",
                                      "distractor")} for t in CAPTION_TASKS],
         "background": BACKGROUND,
         "trace_anchor": TRACE_ANCHOR},
        ensure_ascii=False, sort_keys=True)
    notes = (
        "⑫ 跨模态口径（M7-G3-1，%s）：四段判据=六模态 roundtrip（text/PDF/图/音/"
        "视/tool-trace 各一 fixture：行/二进制/sha256 复算三面 roundtrip+内容寻址"
        "去重+单字节翻转 verify 必红还原即绿）+caption 检索 hit@1（%d 冻结任务："
        "宿主供给 caption 经门① 派生条目，干扰条目共享次要词面、锚点只在正确条目"
        "，判 ≥%.2f）+core 旗标断言（vision_probe available=False 且 reason 指名 "
        "eco[vision]；captioner 注册/注销旗标翻转契约自证）+tool-trace×poignancy "
        "联动 e2e（失败 trace 附件→cost 账本桥（chars=%s 实测）→门① 整合→"
        "assign_root 真班→派生条目 poignancy=%s 规则=tool-failure→检索命中→"
        "chain 回放附件链哈希复算）。规模轴=bench attachment_ingest@20k/"
        "attachment_retention@20k（不重复计速率）。公开 fixture 不可得→自建内联"
        "冻结集（dataset_placeholder=true），机制层零模型调用（"
        "answering_model_placeholder=true）；caption 入向量随 eco[vec] 接线批"
        "（如实留账）。limit=%s（caption 任务表切片；None=全 %d 任务正式口径）。"
        % (CRITERIA_VERSION, cap["tasks"], HIT1_FLOOR,
           poi.get("bridge_chars"), poi.get("poignancy"),
           limit, len(CAPTION_TASKS)))

    mode = "+".join(cap.get("backend") or []) or "scan"
    record = harness_judge.base_record(
        suite=DATASET, dataset=DATASET, dataset_version=SET_VERSION,
        dataset_sha=hashlib.sha256(corpus_canon.encode("utf-8")).hexdigest(),
        mode=mode, caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True           # 自建内联冻结合成语料
    record["metrics"] = {
        "roundtrip_modalities": rt["modalities"],
        "roundtrip_pass": bool(rt["roundtrip_pass"]),
        "hash_tamper_detect_pass": bool(rt["tamper_detect_pass"]),
        "caption_tasks": cap["tasks"],
        "caption_hit1": cap["hit1"],
        "caption_fts_hits": cap["fts_hits"],
        "core_flag_pass": bool(core["pass"]),
        "tool_trace_poignancy_pass": bool(poi["pass"]),
        "chain_markers": poi.get("chain_markers"),
    }
    record["criteria"] = criteria
    record["roundtrip_table"] = rt["rows"]
    record["caption_table"] = cap["rows"]
    record["caption_misses"] = cap.get("misses", [])
    record["caption_summary"] = {k: cap[k] for k in
                                 ("hit1", "tasks", "distractors", "background",
                                  "fts_hits", "gates_new", "backend")}
    record["core_flag"] = core
    record["poignancy_e2e"] = poi
    record["limit"] = limit
    record["platform"] = {"system": platform.system(),
                          "machine": platform.machine(),
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, DATASET)
    return {**record, "receipts_path": str(out),
            "scores": {"caption_hit1": cap["hit1"],
                       "roundtrip": rt["modalities"],
                       "poignancy": poi.get("poignancy")}}


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换（tools/eval.py:208-225 同款口径；glob 收窄到本套件前缀——
    tools 非 package、跨目录单源 import 不成立，执行体以口径注释对账）。"""
    files = sorted(d.glob("receipts-%s-*.json" % DATASET),
                   key=lambda p: p.stat().st_mtime)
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
        description="记忆生态 · ⑫ 跨模态 eval（M7-G3-1）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验 caption 任务表切片（前 N；缺省=None=全 %d 任务"
                         "正式口径）" % len(CAPTION_TASKS))
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-multimodal-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=RUN_BASE / "sandbox", out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 契约违约/失账：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("⑫ multimodal eval · %d 模态 roundtrip + %d caption 任务（%s）"
          % (c["roundtrip_modalities"], c["caption_tasks"],
             record["dataset_sha256"][:12]))
    print("  roundtrip %s ｜ 哈希篡改检出 %s ｜ caption hit@1=%s（判 ≥%s）：%s"
          % ("PASS" if c["roundtrip_pass"] else "FAIL",
             "PASS" if c["hash_tamper_detect_pass"] else "FAIL",
             c["caption_hit1"], c["caption_hit1_threshold"],
             "PASS" if c["caption_hit1_pass"] else "FAIL"))
    print("  caption 入 FTS5 %d/%d ｜ core 旗标 %s ｜ 联动 e2e %s"
          "（poignancy=%s rules=%s markers=%d）"
          % (c["caption_fts_hits"], c["caption_tasks"],
             "PASS" if c["core_flag_pass"] else "FAIL",
             "PASS" if c["tool_trace_poignancy_pass"] else "FAIL",
             c["tool_trace_poignancy_value"],
             (record["poignancy_e2e"].get("rules") or []),
             c["chain_markers"]))
    print("  判据 %s（%s，挂上限表 ⑫）" % ("PASS" if c["passed"] else "FAIL",
                                           c["version"]))
    print("  receipts → %s" % record["receipts_path"])
    try:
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
