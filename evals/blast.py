#!/usr/bin/env python3
"""evals.blast —— ㊱ 变更影响分析 eval（blast radius：edit 下游闭包 golden +
重物化 e2e；蓝图 §4㊱ / registry ㊱ B 级判据）。

判据（registry ㊱ 原文）：**闭包 golden；重物化 e2e 视图已变断言**。对
Trail-Code「只报告」的超越：**报告且修复**——impact.run 一体面走完
编辑→闭包→markdown 报告→受影响视图自动重物化，e2e 断言 catalog 真的变了。

五层闭包到既有账面的映射（零新存储，R9 §3 纪律；实现单源在
memory_ecology/impact.py，本文件只冻结语料与金标）：
    记忆        detail 条目 + rel 四类记忆边（superseded_by/derived_from/
                merged_into/contradicts）的无向闭包；
    技能        闭包内 type ∈ {procedural, lesson} 的条目（TYPES 词汇，
                不另造词）；
    物化视图    .eco/catalog/index.json 的 scopes 反向查（global 条目在
                每个圈视图都可见 → global 受影响 = 全部已物化视图）；
    激活层      inject_event 账行（ids 列 ∩ 受影响条目）；
    挂载会话    激活账行的 session ∪ rel.corroborates 边的会话端。

语料（blast-synth/2，字面量冻结在本文件，sha256 入回执对账）：
  端口决议场景 ×6 条——b-m-001（被编辑的端口决议，global）、b-s-001
  （部署技能，derived_from b-m-001 → 技能层命中）、b-m-002（proj-a 路由，
  contradicts 双向对 → 闭包命中且其圈视图受影响）、b-old-001（旧决议，经
  gates.supersede 真动作落 SUPERSEDE 账行 → 触发器产 superseded_by 边）、
  b-s-002（技能对照：无边，不在闭包——技能层是过滤不是全收）、b-x-001
  （proj-b 对照：与编辑目标零关系，不在闭包）。激活账两行：sess-a 行含
  b-m-001（受影响）、sess-b 行只含 b-x-001（对照，不在 b-m-001 的激活层）；
  REFER 账行一条（b-m-002 × sess-c）→ corroborates → 挂载会话层。外加
  circles.json 声明空圈 proj-c（/2 增，2026-11-16 评审：生产形态钉子——
  声明圈在沙盒缺席时「局部编辑只重物化本圈视图」判据真空）。

红线（同 tools/eval.py / evals/multihop.py）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理（单保险：成功路径与
失败早退都走到，--keep 反向摘除保留——2026-11-16 评审措辞对齐）；既有
.eco 根拒绝（本套件 init/建网/编辑/物化是就地写）；receipts 字段契约单源
evals/schema.json，不过契约的回执不落地。金标（GOLDEN_*）与正文全部零时间
戳零绝对路径——closure()/report_md() 是纯函数，golden 逐字节可钉。
"""
from __future__ import annotations

import argparse
import atexit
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

import evals  # noqa: E402
from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    gates, impact, ledger, paths, rel, retrieve, store)
from memory_ecology import root as rootmod  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/multihop：宿主
                                                     # 根指针会把 eval 写进真实记忆
                                                     # ——启动即摘
RUN_BASE: Path | None = None

# ── 判据常数（registry ㊱ / 蓝图 §4㊱）────────────────────────────────

CRITERIA_VERSION = "blast-closure/2"      # /2：声明空圈钉子入判据（2026-11-16
                                          # 评审——声明圈追加缺陷在无 circles.json
                                          # 沙盒上恒不可见，判据真空）
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）
GHOST_ID = "b-ghost-999"                  # 宇宙外 id 探针（fail-honest 断言用）
# 生产形态钉子（2026-11-16 评审）：circles.json 声明的**空圈**。此前沙盒从不种
# circles.json，materialize(scopes=子集) 对声明圈的无条件追加（retrieve.py 的
# for 循环在函数级）在该面上恒不可见——「局部编辑只重物化本圈视图」判据真空。
# 空圈无条目，受影响断言走目录文件字节差（载荷含 generated_at，重写即字节差）。
DECLARED_EMPTY_CIRCLE = "proj-c"

# ── 冻结语料（字面量；不随机生成——dataset sha256 跨机器逐字节稳定）──────

DATASET = "blast-synth"
DATASET_VERSION = "blast-synth/2"

# 端口决议场景 ×6（scope 进条目——视图层的反向查按圈走；type 进条目——
# 技能层按 TYPES 词汇过滤）。
ENTRIES = [
    {"id": "b-m-001", "type": "semantic", "scope": "global",
     "body": "部署端口决议：api-gateway 的生产端口是 8443，灰度环境走 8444，"
             "改端口必须先改本决议再动配置，配置漂移按门④ 复核。"},
    {"id": "b-s-001", "type": "procedural", "scope": "global",
     "body": "部署流程（技能）：发布 api-gateway 前先核对端口决议与灰度端口，"
             "再按发布流水线跑冒烟，最后登记 receipts。"},
    {"id": "b-s-002", "type": "procedural", "scope": "global",
     "body": "回滚流程（技能）：发布失败先回滚产物再查账，回滚后补一条 lesson 说明根因。"},
    {"id": "b-m-002", "type": "semantic", "scope": "proj-a",
     "body": "proj-a 网关路由：api-gateway 的 prod 流量走 8443，与端口决议冲突时以决议为准。"},
    {"id": "b-old-001", "type": "semantic", "scope": "global",
     "body": "部署端口旧决议：api-gateway 的生产端口曾是 8080，迁移历史见变更单。"},
    {"id": "b-x-001", "type": "semantic", "scope": "proj-b",
     "body": "proj-b 数据保留：实验数据保留 14 天，过期由清理任务归档，不走门②。"},
]

# 手工三类边（无账行，rel.record 落；有账行的 superseded_by 不在这里——
# 经 SUPERSEDE 真动作落账由触发器产边，见 SUPERSEDE_PLAN）。contradicts 按
# 库词汇「双向成对」落两行。
EDGES = [
    {"kind": "derived_from", "src": "b-s-001", "dst": "b-m-001",
     "via": "rel.record"},
    {"kind": "contradicts", "src": "b-m-001", "dst": "b-m-002",
     "via": "rel.record"},
    {"kind": "contradicts", "src": "b-m-002", "dst": "b-m-001",
     "via": "rel.record"},
]

# 产边动作计划（真动作落账，触发器自动产边）：
#   SUPERSEDE：b-old-001 被 b-m-001 取代 → superseded_by 边（账行类）；
#   REFER：b-m-002 被会话 sess-c 重复印证 → corroborates 边（账行类，
#          dst=会话——挂载会话层的数据源，不进记忆闭包）。
SUPERSEDE_PLAN = [{"old": "b-old-001", "new": "b-m-001",
                   "reason": "端口决议修订", "invalid_from": "2026-11-01"}]
REFER_PLAN = [("b-m-002", "sess-c")]

# 激活账行（inject_event，inject._account 的落账口径：ids=逗号连接）：
#   sess-a 行含 b-m-001（编辑目标的激活面，受影响）；sess-b 行只含 b-x-001
#   （对照——不在 b-m-001 的激活层）。ts 冻结固定值：行序按 rowid 定死，
#   金标不带 ts（closure 输出零时间戳）。
INJECT_PLAN = [
    {"ts": "2026-11-15T10:00:00", "session": "sess-a", "source": "eco-inject",
     "form": "catalog", "items": 2, "chars": 120, "tokens": 30,
     "ids": "b-m-001,b-s-001"},
    {"ts": "2026-11-15T10:05:00", "session": "sess-b", "source": "eco-inject",
     "form": "catalog", "items": 1, "chars": 60, "tokens": 15,
     "ids": "b-x-001"},
]

# 编辑计划（e2e 的「编辑」步）：id → (旧片段, 新片段)。改头部词面——
# catalog 行 = norm_text(body)[:90]，改动必须落在行内才能过「视图已变」断言。
EDIT_PLAN = [
    {"id": "b-m-001", "find": "是 8443", "replace": "是 9443"},
    {"id": "b-x-001", "find": "保留 14 天", "replace": "保留 30 天"},
]

# ── 金标（闭包 golden 的本體；与语料一起冻结、随语料 sha 对账）────────────
# 手工可推导：b-m-001 的边邻居 = b-s-001（derived_from）/ b-m-002
#（contradicts 双向）/ b-old-001（superseded_by）；b-s-002 与 b-x-001 无边
# 不进闭包。b-m-001 是 global → 全部已物化视图受影响（含 circles.json 声明的
# 空圈 proj-c——global 条目在每个已物化圈视图都可见，空圈也不例外）。

GOLDEN_CLOSURE = {
    "edit": ["b-m-001"],
    "unknown": [],
    "rel_available": True,   # 语料建网 rel.ensure 过——缺席形态见 GOLDEN 的旗口径
    "memories": {"edited": ["b-m-001"],
                 "downstream": ["b-m-002", "b-old-001", "b-s-001"]},
    "scopes": ["global", "proj-a"],
    "skills": ["b-s-001"],
    "views": ["global", "proj-a", "proj-b", "proj-c"],
    "activation": [{"session": "sess-a", "form": "catalog",
                    "ids": ["b-m-001", "b-s-001"]}],
    "sessions": ["sess-a", "sess-c"],
}

# pre-rel 边界金标（2026-11-16 评审独立复现形态，缺陷钉死）：eco.db 在场
#（ledger.open_rw 建全表）而 rel 表缺席（未跑 rel.ensure——pre-rel 老库/新
# init 未跑 rel 特性的合法 schema 状态）曾在此裸抛 sqlite3.OperationalError。
# 修复口径：run 不裸抛，记忆层 fail-open（仅 edited 本体、无下游——不假装有
# 也不假装没有）+ rel_available=false 出旗；此时 index.json 尚未物化 → views=[]
# → 重物化空转（无库表可派生边，报告落旗行）。
GOLDEN_PRE_REL = {
    "edit": ["b-m-001"], "unknown": [], "rel_available": False,
    "memories": {"edited": ["b-m-001"], "downstream": []},
    "scopes": ["global"], "skills": [], "views": [],
    "activation": [], "sessions": [],
}

# 宇宙外 id 探针金标：请求了不存在条目 → 如实进 unknown（不猜不丢弃），
# 编辑集为空 → 其余各层全空。
GOLDEN_UNKNOWN = {
    "edit": [GHOST_ID], "unknown": [GHOST_ID], "rel_available": True,
    "memories": {"edited": [], "downstream": []},
    "scopes": [], "skills": [], "views": [], "activation": [], "sessions": [],
}

# 报告 golden：impact.report_md(GOLDEN_CLOSURE, 三视图重物化) 的逐字节金标
# （行清单冻结——正文零时间戳零绝对路径，纯函数输出恒定）。
GOLDEN_REPORT_LINES = (
    "# 变更影响分析（blast radius）",
    "",
    "- 编辑条目：b-m-001",
    "- 影响规模：记忆 4（下游 3）→ 技能 1 → 物化视图 4 → 激活 1 → 挂载会话 2",
    "",
    "## 记忆（memories）",
    "- 编辑：b-m-001",
    "- 下游闭包：b-m-002、b-old-001、b-s-001",
    "",
    "## 技能（skills）",
    "- b-s-001",
    "",
    "## 物化视图（views）",
    "- global、proj-a、proj-b、proj-c",
    "",
    "## 激活层（activation）",
    "- session=sess-a form=catalog ids=b-m-001,b-s-001",
    "",
    "## 挂载会话（sessions）",
    "- sess-a、sess-c",
    "",
    "## 修复动作（报告且修复）",
    "- 已重物化视图：global、proj-a、proj-b、proj-c（.eco/catalog/）",
)
GOLDEN_REPORT = "\n".join(GOLDEN_REPORT_LINES) + "\n"

# 任务表（limit 切片语义同 multihop：判据在切片上评估，正式口径恒全表）。
TASKS = [
    {"id": "golden-closure", "what": "闭包 golden：closure() == GOLDEN_CLOSURE"},
    {"id": "golden-report", "what": "报告 golden：report_md 逐字节 == GOLDEN_REPORT"},
    {"id": "unknown-honest", "what": "宇宙外 id fail-honest：unknown 上报、各层不猜"},
    {"id": "pre-rel-fail-open", "what": "pre-rel 边界（评审复现形态）：库在场 rel "
                                        "表缺席 → run 不裸抛，fail-open 出旗"},
    {"id": "e2e-edit-report-remat", "what": "e2e：编辑→报告→自动重物化→catalog 已变"},
    {"id": "e2e-partial-view", "what": "e2e 局部：非 global 编辑只重物化本圈视图"
                                        "∧声明空圈不动∧index 不缩"},
]


def corpus_sha256() -> str:
    """冻结语料的规范序列化 sha256（evals.dataset_sha256 同款口径；语料含
    条目/边/产边动作计划/激活账行/编辑计划/金标——golden 本体入 sha 对账）。"""
    import hashlib
    payload = {"version": DATASET_VERSION, "entries": ENTRIES, "edges": EDGES,
               "supersede_plan": SUPERSEDE_PLAN, "refer_plan": REFER_PLAN,
               "inject_plan": INJECT_PLAN, "edit_plan": EDIT_PLAN,
               "declared_empty_circle": DECLARED_EMPTY_CIRCLE,
               "golden_closure": GOLDEN_CLOSURE, "golden_unknown": GOLDEN_UNKNOWN,
               "golden_pre_rel": GOLDEN_PRE_REL,
               "golden_report_lines": list(GOLDEN_REPORT_LINES)}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


# ── 沙盒种入与建网 ────────────────────────────────────────────────────

def _seed_entries(root: Path) -> None:
    """冻结语料 → detail 文件（生产形态 frontmatter；口径同 evals/multihop
    _seed_entries，scope/type 按条目携带，backdate 过门③ 判 strong）。"""
    detail_dir = root / "memories" / "detail"
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    for e in ENTRIES:
        fm = harness_judge.entry_fm(e["id"], e["scope"], e["body"], created=created,
                                    source="eval-seed")
        fm["type"] = e["type"]
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


def _wire_graph(root: Path, conn) -> dict:
    """按冻结计划建网：手工三类边走 rel.record（返回值逐一检查——好边无声
    丢失即假交付，rel.record 契约）；SUPERSEDE/REFER 经真动作落账，触发器
    自动产账行类边（本函数不手落有账行的边，rel.LEDGER_BACKED_KINDS 契约）。
    激活账行经 ledger.log 直落 inject_event（inject._account 的落账口径）。"""
    rr = rootmod.Root(root).open(create=False)
    manual = {"ok": 0, "failed": []}
    for e in EDGES:
        if not rel.record(conn, e["kind"], e["src"], e["dst"],
                          valid_at="2026-01-01", evidence="blast-corpus"):
            # 失一即 raise（2026-11-30 评审：与同文件 SUPERSEDE 失败即
            # raise、sea_ablation._sink_sea_sources 失一即 RuntimeError 的
            # fail-fast 纪律对齐——本函数 docstring 自述「好边无声丢失即假
            # 交付」，之前只记 manual["failed"] 流程照走，好边丢失仅靠
            # golden-closure 兜底可见，判据真空期就是假绿）
            raise RuntimeError("手工边 rel.record 失败：%r" % (e,))
        manual["ok"] += 1
    conn.commit()   # 手工边先落定再开动作连接——未提交的写事务持锁，gates 的
                    # 独立连接会 database is locked（multihop._wire_graph 同序）
    sup = SUPERSEDE_PLAN[0]
    acted = gates.supersede(rr, sup["old"], sup["new"], reason=sup["reason"],
                            invalid_from=sup["invalid_from"])
    refers = []
    for ident, sess in REFER_PLAN:
        ledger.gate_log(conn, "REFER", ident, "重复印证 session=%s" % sess)
        refers.append({"id": ident, "session": sess})
    for row in INJECT_PLAN:
        ledger.log(conn, "inject_event", dict(row))
    conn.commit()
    return {"manual_edges": manual, "supersede": acted, "refer": refers,
            "inject_rows": len(INJECT_PLAN)}


# ── 探针（golden 三题 + pre-rel 边界一题 + e2e 两题）──────────────────

def _view_snapshot(rr) -> dict:
    """已物化视图快照：{scope: {id: line}}（「视图已变」断言的对照面）。
    ``rr``：已 open 的 Root（读 root.catalog_dir）。"""
    scopes = []
    idx = rr.catalog_dir / "index.json"
    if idx.is_file():
        scopes = [str(s) for s in
                  (json.loads(paths.read_text(idx) or "{}").get("scopes") or [])]
    out: dict = {}
    for sc in scopes:
        data = retrieve.read_materialized(rr, sc) or {}
        out[sc] = {it["id"]: it["line"] for it in data.get("items") or []}
    return out


def _apply_edit(rr, plan: dict) -> dict:
    """e2e 的「编辑」步：生产写路径改 detail 正文（root.write_item——与门/
    命令同一写入口），fp 随新正文重算（frontmatter 指纹与正文同源，candidate_fp
    单源）。返回 {id, changed}（改前正文里找不到旧片段 → 改动失败，如实报）。"""
    it = rr.item(plan["id"])
    if it is None or plan["find"] not in it["body"]:
        return {"id": plan["id"], "changed": False}
    body = it["body"].replace(plan["find"], plan["replace"])
    fm = dict(it["fm"])
    fm["fp"] = store.candidate_fp(fm.get("scope") or "global", body)[0]
    rr.write_item(it["name"], fm, body)
    return {"id": plan["id"], "changed": True}


def _probe_golden_closure(conn, items: list, rr) -> dict:
    got = impact.closure(conn, items, ["b-m-001"], root=rr)
    return {"task": "golden-closure", "pass": got == GOLDEN_CLOSURE,
            "got": got}


def _probe_golden_report() -> dict:
    remat = {"ok": True, "scopes": list(GOLDEN_CLOSURE["views"]),
             "written": len(GOLDEN_CLOSURE["views"])}
    got = impact.report_md(GOLDEN_CLOSURE, remat)
    return {"task": "golden-report", "pass": got == GOLDEN_REPORT}


def _probe_unknown(conn, items: list, rr) -> dict:
    got = impact.closure(conn, items, [GHOST_ID], root=rr)
    return {"task": "unknown-honest", "pass": got == GOLDEN_UNKNOWN, "got": got}


def _probe_pre_rel(root: Path) -> dict:
    """pre-rel 边界（2026-11-16 评审独立复现形态，缺陷钉死）：eco.db 在场
    （ledger.open_rw 建全表）而 rel 表缺席（未跑 rel.ensure——pre-rel 老库/
    新 init 未跑 rel 特性的合法 schema 状态）曾在此裸抛 sqlite3.Operational
    Error: no such table: rel。修复口径（impact.run docstring 同源）：run 一体
    面照常成立——closure 记忆层 fail-open（== GOLDEN_PRE_REL：仅 edited 本体、
    无下游）+ rel_available=false 出旗 + 报告落旗行 + 重物化空转（views=[]）。
    在 rel.ensure 之前调（ensure 后本形态在语料根上不可再构造）。"""
    out = impact.run(root, ["b-m-001"])
    clos = out.get("closure") or {}
    report = Path(out.get("report") or "")
    checks = {
        "run_ok": out.get("ok") is True,
        "closure_matches_golden": clos == GOLDEN_PRE_REL,
        "report_flagged": (report.is_file() and
                           "谱系边不可用（rel_available=false）" in
                           paths.read_text(report)),
        "remat_noop": ((out.get("rematerialized") or {}).get("written") == 0),
    }
    return {"task": "pre-rel-fail-open", "checks": checks,
            "pass": all(checks.values())}


def _probe_e2e(root: Path, rr) -> dict:
    """e2e（蓝图 ㊱ 证明口径原文）：编辑→报告→自动重物化→catalog 已变断言。

    相位一：编辑 b-m-001（global）→ impact.run 一体面 → 报告 golden 逐字节
    ∧ 全部已物化视图（含声明空圈）重物化 ∧ 逐视图断言 b-m-001 的 catalog 行
    8443→9443。相位二：编辑 b-x-001（proj-b）→ 只重物化 proj-b ∧ 声明空圈
    文件字节不动 ∧ index.json 四圈不缩（rematerialize 的 index 清单守护）。"""
    def _declared_bytes() -> bytes:
        p = rr.catalog_dir / (DECLARED_EMPTY_CIRCLE + ".json")
        return p.read_bytes() if p.is_file() else b""

    checks: dict = {}
    declared_pre = _declared_bytes()
    pre = _view_snapshot(rr)
    edited = _apply_edit(rr, EDIT_PLAN[0])
    out = impact.run(root, ["b-m-001"])
    post = _view_snapshot(rr)
    report_path = Path(out.get("report") or "")
    checks["edit_applied"] = bool(edited.get("changed"))
    checks["run_ok"] = out.get("ok") is True
    checks["report_written"] = report_path.is_file()
    checks["report_matches_golden"] = (report_path.is_file() and
                                       paths.read_text(report_path) == GOLDEN_REPORT)
    checks["remat_all_views"] = ((out.get("rematerialized") or {}).get("scopes")
                                 == GOLDEN_CLOSURE["views"])
    checks["closure_matches_golden"] = out.get("closure") == GOLDEN_CLOSURE
    changed = {}
    for sc, lines in post.items():
        old = (pre.get(sc) or {}).get("b-m-001")
        new = lines.get("b-m-001")
        changed[sc] = (old is not None and new is not None and old != new
                       and "9443" in new and "8443" not in new)
    checks["catalog_changed"] = (set(changed) == set(GOLDEN_CLOSURE["views"])
                                 and all(changed[sc] for sc in GOLDEN_CLOSURE["views"]
                                         if sc != DECLARED_EMPTY_CIRCLE))
    # 声明空圈受 global 编辑影响（取舍 2：global 条目每圈可见）→ 一并重物化是
    # 正语义；空圈无条目、行差空转——用文件字节差钉（重写即 generated_at 变）。
    checks["declared_empty_circle_remat"] = declared_pre != _declared_bytes()
    phase1 = {"task": "e2e-edit-report-remat", "checks": checks,
              "catalog_changed_by_view": changed,
              "report": report_path.name, "pass": all(checks.values())}

    # 相位二：非 global 编辑 → 只重物化本圈视图；声明空圈**不在**受影响名单
    #（proj-c 无条目，b-x-001 又是圈条目非 global）→ 文件字节必须不动；
    # index.json 不缩（清单守护）。
    declared_pre2 = _declared_bytes()
    pre2 = _view_snapshot(rr)
    edited2 = _apply_edit(rr, EDIT_PLAN[1])
    out2 = impact.run(root, ["b-x-001"])
    post2 = _view_snapshot(rr)
    line = (post2.get("proj-b") or {}).get("b-x-001", "")
    checks2 = {
        "edit_applied": bool(edited2.get("changed")),
        "run_ok": out2.get("ok") is True,
        "remat_only_proj_b": ((out2.get("rematerialized") or {}).get("scopes")
                              == ["proj-b"]),
        "unaffected_circle_untouched": declared_pre2 == _declared_bytes(),
        "index_scopes_intact": sorted(post2) == sorted(GOLDEN_CLOSURE["views"]),
        "catalog_changed": ("14 天" not in line and "30 天" in line
                            and line != (pre2.get("proj-b") or {}).get("b-x-001")),
    }
    phase2 = {"task": "e2e-partial-view", "checks": checks2,
              "pass": all(checks2.values())}
    return {"phase1": phase1, "phase2": phase2}


# ── 入口（直跑 CLI + tools/eval.py 外部套件分发的编程面）────────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊱ blast radius eval 的编程入口（分发契约同 evals.multihop.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/建网/编辑/物化是就地
      写，误传生产根=写坏面）；空根自证 init 后种入冻结语料。
    - ``out_dir``：receipts 落盘目录（receipts-blast-<stamp>.json）。
    - ``limit``：任务表切片（开发自验用；**判据在切片上评估**——正式口径恒
      None=全任务表，limit 随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，金标/e2e 逐题账在
      ``probes``）。判据不成立**不是异常**：回执如实带 criteria.passed=false
      落地（挂账不虚报，直跑 CLI 据此 exit 1）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/建网/"
                           "编辑/物化（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（全任务表），实得 %r" % (limit,))
    tasks = TASKS if limit is None else TASKS[:int(limit)]
    task_ids = [t["id"] for t in tasks]

    rootmod.init_root(root)
    _seed_entries(root)
    # 声明空圈（生产形态钉子，见 DECLARED_EMPTY_CIRCLE）：full materialize 会把
    # 声明圈物化进 index（GUI「空圈也显示」语义），rematerialize 不得把声明圈
    # 放大进受影响名单——e2e-partial-view 面在该形态上钉死（评审：无 circles.json
    # 的沙盒上该面恒绿=判据真空）。
    store.save_circles(root, {"circles": [{"id": DECLARED_EMPTY_CIRCLE}]})
    probes: dict = {}
    conn = ledger.open_rw(root / "eco.db")
    try:
        # pre-rel 边界探测（必须先于 rel.ensure——ensure 之后「库在场表缺席」
        # 形态在语料根上不可再构造）：评审复现的裸抛缺陷钉死在这里，run 一体
        # 面在 pre-rel 合法 schema 状态上照常成立（fail-open 出旗，不炸 e2e）。
        if "pre-rel-fail-open" in task_ids:
            probes["pre-rel-fail-open"] = _probe_pre_rel(root)
        # 产边触发器随库文件持久（ensure 幂等）——SUPERSEDE/REFER 账行的
        # 自动产边靠它，不需要本连接活着。
        if not rel.ensure(conn):
            raise RuntimeError("rel.ensure 失败（触发器建不进 eco.db），"
                               "账行将不产边——拒绝带病跑分")
        conn.commit()
        wiring = _wire_graph(root, conn)
        if not wiring["supersede"].get("ok"):
            raise RuntimeError("SUPERSEDE 动作失败：%r" % (wiring["supersede"],))
        rr = rootmod.Root(root).open(create=False)
        # 先物化再编辑：视图层反向查的对照面（.eco/catalog/index.json）必须
        # 在编辑前就在场——否则 views=[] 与「无需修复」不可区分。
        materialized = retrieve.materialize(rr)
        items = store.load_detail(root / "memories" / "detail")

        if "golden-closure" in task_ids:
            probes["golden-closure"] = _probe_golden_closure(conn, items, rr)
        if "golden-report" in task_ids:
            probes["golden-report"] = _probe_golden_report()
        if "unknown-honest" in task_ids:
            probes["unknown-honest"] = _probe_unknown(conn, items, rr)
        if "e2e-edit-report-remat" in task_ids or "e2e-partial-view" in task_ids:
            e2e = _probe_e2e(root, rr)
            if "e2e-edit-report-remat" in task_ids:
                probes["e2e-edit-report-remat"] = e2e["phase1"]
            if "e2e-partial-view" in task_ids:
                probes["e2e-partial-view"] = e2e["phase2"]
    finally:
        conn.close()

    checks = {t: bool((probes.get(t) or {}).get("pass")) for t in task_ids}
    criteria = {"version": CRITERIA_VERSION, **checks,
                "passed": all(checks.values())}
    metrics = {
        "tasks_passed": sum(1 for v in checks.values() if v),
        "tasks_total": len(checks),
        "closure_layers": len(impact.LAYERS),
        "golden_downstream_ids": len(GOLDEN_CLOSURE["memories"]["downstream"]),
        "golden_views_rematerialized": len(GOLDEN_CLOSURE["views"]),
        "golden_report_lines": len(GOLDEN_REPORT_LINES),
    }

    notes = (
        "㊱ 变更影响分析判据（registry ㊱ B 级，%s）：闭包 golden ∧ 重物化 e2e "
        "（编辑→报告→自动重物化→catalog 已变断言）；对 Trail-Code「只报告」"
        "的超越=报告且修复（impact.run 一体面）。合成替身口径：冻结合成语料 "
        "%s（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true）——本套件零检索零模型：闭包五层全部"
        "从既有账面派生（rel 四类边无向 BFS / TYPES 技能词汇 / materialize "
        "scope 索引反向查 / inject_event 激活账 / corroborates+激活行的会话），"
        "零新存储（R9 §3）。金标（GOLDEN_CLOSURE/GOLDEN_REPORT）随语料 sha "
        "对账；报告正文与 closure 输出零时间戳零绝对路径（纯函数，golden 逐字"
        "节可钉）。已知边界如实登记：编辑本体（谁改、怎么改）归调用方，本套件"
        "经 root.write_item 生产写路径执行冻结编辑计划；修复动作只覆盖物化视图"
        "重物化（下游正文/技能的重审是报告的职责，不自动改写——改写下游正文"
        "超出 ㊱ 口径）。边界形态随套件钉死：库在场而 rel 表缺席（pre-rel 老"
        "库/新 init 未跑 rel.ensure 的合法 schema 状态）→ run 不裸抛，"
        "rel_available=false 出旗 + 记忆层 fail-open（2026-11-16 评审复现缺陷"
        "的修复证明面）。limit=%s（任务表切片语义，判据在切片上评估；None=全"
        "任务表 %d 题）。"
        % (CRITERIA_VERSION, DATASET_VERSION, limit, len(TASKS)))

    record = harness_judge.base_record(
        suite="blast", dataset=DATASET, dataset_version=DATASET_VERSION,
        dataset_sha=corpus_sha256(), mode="blast/1", caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 合成语料（base_record 缺省 False）
    record["metrics"] = metrics
    record["criteria"] = criteria
    record["probes"] = probes
    record["golden"] = {"closure": GOLDEN_CLOSURE, "unknown": GOLDEN_UNKNOWN,
                        "pre_rel": GOLDEN_PRE_REL}
    record["wiring"] = {"manual_edges": wiring["manual_edges"],
                        "supersede": wiring["supersede"],
                        "refer": wiring["refer"],
                        "inject_rows": wiring["inject_rows"],
                        "materialized_scopes": materialized.get("scopes") or []}
    record["limit"] = limit
    record["platform"] = {
        "system": platform.system(), "machine": platform.machine(),
        "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "blast")
    return {**record, "receipts_path": str(out)}


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换：d 下 receipts-<prefix>-*.json 按 mtime 只留最近 keep 份，
    返回删除数（tools/eval.py _prune_receipts 同款口径——tools 非 package、
    跨目录单源 import 不成立，各份执行体以口径注释对账，改动必须同步）。

    glob 收窄到本套件前缀（2026-11-30 评审，与 tools/eval.py 同修）：宽配
    receipts-*.json 时多套件共用的 receipts/ 目录是同一个 50 窗，本套件跑满
    即把其他套件（含冻结基准的 pinned 回执）按 mtime 连删——删了即无对账
    凭据；收窄后各套件窗口互不相犯。stat 竞态跳过（并发 eval 对手已删 →
    OSError 跳过不红）。入库留痕（writeback_queue.jsonl）与样张
    （sample-*.json）不在匹配内、绝不触碰；排序按 mtime 不按文件名——
    文件名以套件名开头，字典序≠时间序。"""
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
        description="记忆生态 · ㊱ 变更影响分析 eval（blast radius）")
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
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-blast-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    failed = False
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 建网失败/契约违约：直跑转 ❌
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

    print("㊱ blast radius eval · 语料 %s（sha %s…）· %d 题"
          % (DATASET_VERSION, corpus_sha256()[:12], len(record["probes"])))
    for tid, probe in record["probes"].items():
        detail = ""
        if not probe.get("pass") and probe.get("got") is not None:
            detail = "  got=%s" % json.dumps(probe["got"], ensure_ascii=False)[:300]
        print("  %-24s %s%s" % (tid, "✓" if probe.get("pass") else "✗", detail))
    c = record["criteria"]
    print("  判据（%s）：闭包 golden ∧ 重物化 e2e %s"
          % (c["version"], "PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP, "blast")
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
