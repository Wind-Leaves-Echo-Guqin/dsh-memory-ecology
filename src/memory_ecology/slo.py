"""slo —— 记忆生命周期 SLO 契约（蓝图 ⑪ · M8-G1-4）。

上限表 ⑪ 的 caveat（"无系统给出各段自动化 SLA"）由本模块兑现：**九态状态机
+ 机器可查的段级 SLO**。四件事：

  1) **每段 SLO 进 eco.toml**——九态的每条边（段）都登记一个 `SLO_*_DAYS`
     预算键（默认值在 config.py，`[slo]` 段小写覆盖，别名即常量名）；预算
     只在本模块 SEGMENTS 表与检查面消费，别处不许复制第二份口径。
  2) **实测汇报违反**——survey() 从账本与库存实测（只读）：可测段收集延迟
     /驻留样本，逐条对预算；违反逐条留证（fp/id/preview/age），不合并成
     一个计数。
  3) **违反即红灯**——overlay() 把 ledger.gate_status 的输出扩出第三档红灯
     `kind="sla-violated"`（与 dead/idle-spin/stale/starved 并列，**不复用
     dead 语义**——"跑得慢/跑超预算"不是"没在跑"；dead 门保持 dead——更红
     的一档优先，违反证据仍随行带出）。
  4) **各段 p50/p95 落 receipts**——write_receipts() 把实测分布写
     `<root>/.eco/slo_receipts.json`（green/红都落——green 是全链遍历绿的
     证明物，红是违反的快照）；fail-open，回执写不了不挡四门。

九态（全部取自既有库词汇——store.py 状态机两轴 `status/fate` + 候选/隔离/
L1 账面，**不自造同义词**）：
    candidate    候选区（pending 活树文件；门① 输入）
    quarantined  隔离区副本（memories/quarantine，只复制不删除）
    active       L2 活性条目（status=active）
    promoted     L1 常驻（MEMORY.md 在场行）
    extruded     evicted-extractive（被挤出 L1、压缩回 detail 的持久事实）
    dormant      门④ 降级休眠（status=dormant）
    superseded   新旧取代（fate=superseded）
    merged       同源合并（fate=merged；合并走 occurrences 吸收时 fate 不动，
                 本态留给显式标记与 importers/sync 合并面计账）
    archived     终态归档（status/fate=archived）

段（九态的边）与检查面——每段预算进 config，检查强度如实分级：
    integrate   candidate→active     dwell+latency 样本（pending 文件驻留；
                                     投递时刻在 md 排空后不留账，段延迟以
                                     驻留天数为口径——如实声明，不假装测到）
    quarantine  candidate→quarantined  structural（与 integrate 同一次消费
                                     事件；驻留违反归 integrate 一段报，
                                     不双报）
    promote     active→promoted     latency（detail created → promote 账行）
    extrude     promoted→extruded   latency+**persistence**（promote→extrude
                                     配对延迟；挤出账行必须留 detail 持久
                                     事实——"压缩为持久事实"的机器断言）
    supersede   active→superseded   structural（取代当场落账，无时延窗口）
    merged      active→merged       structural（occurrences 吸收即合并）
    demote      active→dormant      structural（门④ 按遗忘曲线判据触发，
                                     何时降级是判据不是 SLO）
    archive     dormant→archived    dwell（dormant_at 驻留超预算=门④ 停滞）

接线边界（如实留账，同 poignancy「先原语后接线」节奏）：cmd_health（cli.py
不在本工作项 files[]）透传 sla-violated 档随接线批；gates.maintain 已收尾
实测（有违反才带 `sla-violated` 键——条件出现键，sa 契约 golden[6] 逐字节
前提：无违反零新增键）。

纯 stdlib；只读实测（survey 不写任何文件），唯一的写点 receipts 且 fail-open。
账本查询走 R4 兼容视图（quota_log/gate_log/review_log，统一/旧形态两库同查，
同 gates.l1_reconcile 口径）；表缺列/库不可读如实降级成空样本，不猜。
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

from . import config, paths, store

# ── 九态（顺序 = 主链拓扑序；契约断言面用，别处引用本元组不许自抄）──────

STATES = ("candidate", "quarantined", "active", "promoted", "extruded",
          "dormant", "superseded", "merged", "archived")

# 段表：九态的边 = 生命周期的一段。`checks` 声明机器检查面（dwell/latency/
# persistence；空元组 = structural——预算进了 eco.toml 但该段是即时/判据驱动
# 转换，无驻留窗口可测，见模块 docstring 的分级理由）。
SEGMENTS = (
    {"segment": "integrate", "from": "candidate", "to": "active",
     "gate": "gate1", "slo_key": "SLO_INTEGRATE_DAYS", "checks": ("dwell",),
     "metric": "dwell_days"},
    {"segment": "quarantine", "from": "candidate", "to": "quarantined",
     "gate": "gate1", "slo_key": "SLO_QUARANTINE_DAYS", "checks": (),
     "metric": None},
    {"segment": "promote", "from": "active", "to": "promoted",
     "gate": "gate2", "slo_key": "SLO_PROMOTE_DAYS", "checks": ("latency",),
     "metric": "latency_days"},
    {"segment": "extrude", "from": "promoted", "to": "extruded",
     "gate": "gate2", "slo_key": "SLO_EXTRUDE_PERSIST_DAYS",
     "checks": ("latency", "persistence"), "metric": "latency_days"},
    {"segment": "supersede", "from": "active", "to": "superseded",
     "gate": "gate1", "slo_key": "SLO_SUPERSEDE_DAYS", "checks": (),
     "metric": None},
    {"segment": "merged", "from": "active", "to": "merged",
     "gate": "gate1", "slo_key": "SLO_MERGE_DAYS", "checks": (),
     "metric": None},
    {"segment": "demote", "from": "active", "to": "dormant",
     "gate": "gate4", "slo_key": "SLO_DEMOTE_DAYS", "checks": (),
     "metric": None},
    {"segment": "archive", "from": "dormant", "to": "archived",
     "gate": "gate4", "slo_key": "SLO_ARCHIVE_DAYS", "checks": ("dwell",),
     "metric": "dwell_days"},
)

RECEIPTS_SCHEMA_VERSION = 1


# ── 工具 ─────────────────────────────────────────────────────────────

def _budget(root, key: str) -> float:
    """段预算（天）。eco.toml `[slo]` 覆盖 → 坏值回代码默认（同
    config.effective_gate_stale_days 姿态：配错不炸门，回缺省）。非有限值
    （NaN/±inf，如 1e400 溢出浮点上界）同判坏值回缺省（M8-G1 第4轮评审
    必改，2026-11-25）：修前负值回缺省而 +inf 不回是不对称——`days >
    budget` 对 inf 恒 False，该段 SLO 违反被坏配置静默永久关闭（判据中毒，
    与 evolve.py _v_num_min 对旋钮值的 isfinite 闸同款判据）。"""
    default = float(getattr(config, key))
    raw = config.get(root.path, key, default)
    try:
        out = float(raw)
    except (TypeError, ValueError):
        return default
    return out if out > 0 and math.isfinite(out) else default


def _pct(samples: list, q: float) -> float | None:
    """最近秩百分位（samples 非空才有值）。"""
    if not samples:
        return None
    xs = sorted(samples)
    idx = min(len(xs) - 1, max(0, math.ceil(q / 100.0 * len(xs)) - 1))
    return round(xs[idx], 4)


def _l1_keys(root) -> set:
    """L1 在场行的同源键集（norm_key[:30]，与 promote/extrude 账行的
    同源判定同口径——gates._read_l1 单源复用，不抄第二份解析）。"""
    from . import gates   # 惰性（仓库惯例）：gates→slo（maintain 接线），
    entries, _nl = gates._read_l1(root.memory_md)
    return {paths.norm_key(e)[:30] for e in entries} - {""}


def _detail_keys(items: list) -> set:
    """detail 正文键集（同 norm_key[:30] 口径）：挤出持久事实的在场判据。"""
    return {paths.norm_key(it["body"])[:30] for it in items} - {""}


def _pending_dwell(root) -> list:
    """pending 活树候选文件的驻留天数（文件名 cand-YYYYMMDD-* 的日段；
    非该命名/坏日期 → 跳过不猜——与 store.iter_candidates 的 session 推断
    同一契约）。"""
    out: list = []
    pend = root.pending
    if not pend.is_dir():
        return out
    for f in sorted(pend.rglob("*.md")):
        try:
            rel = f.relative_to(pend)
        except ValueError:
            continue
        if "archive" in rel.parts or "quarantine" in rel.parts:
            continue
        if not store.is_pending_active(f.name):
            continue
        parts = f.name.split("-")
        day = parts[1] if len(parts) >= 2 and len(parts[1]) == 8 else ""
        age = paths.days_between(
            "%s-%s-%s" % (day[:4], day[4:6], day[6:8])) if day else None
        if age is not None and age >= 0:
            out.append({"file": rel.as_posix(), "age_days": round(age, 2)})
    return out


# ── 段实测 ───────────────────────────────────────────────────────────

def _latency_promote(root, items: list, budget: float, conn) -> tuple[list, list]:
    """active→promoted：promote 账行 ts − 该 detail 的 created（整合时刻，
    秒级）→ 延迟样本；逐条超预算 = 违反。"""
    rows = _rows(root, conn=conn, sql="SELECT ts, slug FROM quota_log WHERE action='promote'")
    by_name = {it["name"]: it for it in items}
    samples, viol = [], []
    for ts, slug in rows:
        it = by_name.get(str(slug or ""))
        lat = paths.days_between(str((it or {}).get("fm", {}).get("created") or ""),
                                 str(ts or "")) if it else None
        if lat is None or lat < 0:
            continue
        samples.append(round(lat, 4))
        if lat > budget:
            viol.append({"kind": "latency", "segment": "promote", "gate": "gate2",
                         "id": str(slug), "latency_days": round(lat, 2),
                         "slo_days": budget})
    return samples, viol


def _segment_extrude(root, items: list, l1: set, dkeys: set,
                     budget: float, conn) -> tuple[list, list]:
    """promoted→extruded：延迟（promote→extrude 同键配对）+ persistence
    （extrude 账行必须在 L1 或 detail 留有同源持久事实——evicted-extractive
    压缩为持久事实的机器断言，键口径与 gates.l1_reconcile 同源）。"""
    rows = _rows(root, conn=conn, sql=("SELECT ts, slug, l1_preview FROM quota_log "
                                       "WHERE action='extrude'"))
    promote_ts: dict = {}
    for ts, slug, preview in _rows(root, conn=conn, sql=(
            "SELECT ts, slug, l1_preview FROM quota_log "
            "WHERE action='promote'")):
        key = paths.norm_key(str(preview or ""))[:30]
        if key and (key not in promote_ts or str(ts) > promote_ts[key]):
            promote_ts[key] = str(ts)
    samples, viol = [], []
    for ts, slug, preview in rows:
        preview = str(preview or "")
        key = paths.norm_key(preview)[:30]
        # persistence：既不在 L1、也没有 detail 同源副本 = 压缩落空（内容
        # 只剩账行里的 80 字符残影）——永久违反，与延迟无关。
        if key and key not in l1 and key not in dkeys:
            viol.append({"kind": "persistence", "segment": "extrude",
                         "gate": "gate2", "slug": str(slug or ""),
                         "preview": preview[:80]})
        p_ts = promote_ts.get(key)
        lat = paths.days_between(p_ts, str(ts or "")) if p_ts else None
        if lat is not None and lat >= 0:
            samples.append(round(lat, 4))
            if lat > budget:
                viol.append({"kind": "latency", "segment": "extrude",
                             "gate": "gate2", "slug": str(slug or ""),
                             "latency_days": round(lat, 2), "slo_days": budget})
    return samples, viol


def _dwell_dormant(items: list, budget: float) -> tuple[list, list]:
    """dormant→archived：dormant_at 驻留天数 → 样本；逐条超预算 = 违反
    （门④ 停滞：休眠条目没按预算被复核归档）。"""
    samples, viol = [], []
    for it in items:
        fm = it["fm"]
        if (fm.get("status") or "").strip().lower() != "dormant":
            continue
        age = paths.days_between(str(fm.get("dormant_at") or ""))
        if age is None or age < 0:
            continue
        samples.append(round(age, 2))
        if age > budget:
            viol.append({"kind": "dwell", "segment": "archive", "gate": "gate4",
                         "id": it["name"], "age_days": round(age, 2),
                         "slo_days": budget})
    return samples, viol


def _rows(root, conn, sql: str) -> list:
    """兼容视图查询（quota_log 视图统一/旧形态两库都在）；表不存在/坏库
    → 空清单降级（实测缺证据 ≠ 违反，如实少报）。"""
    close = False
    if conn is None:
        try:
            conn = root.connect_ro()
            close = True
        except sqlite3.Error:
            return []
    try:
        return conn.execute(sql).fetchall()
    except sqlite3.Error:
        return []
    finally:
        if close:
            try:
                conn.close()
            except sqlite3.Error:
                pass


# ── 九态清点 ─────────────────────────────────────────────────────────

def _states(root, items: list, conn) -> dict:
    """九态在库实测计数（无库/无文件 → 0，键恒在场——receipts 契约面）。"""
    pend_files = user_cands = 0
    if root.pending.is_dir():
        pend_files = sum(
            1 for f in root.pending.rglob("*.md")
            if store.is_pending_active(f.name)
            and not ({"archive", "quarantine"} & set(f.relative_to(root.pending).parts)))
    if root.user_candidates.is_dir():
        # 门③ 观察态候选（status: observing）；终态改名文件（.promoted.md）
        # 不算在场候选——同 pending 的 skip 后缀口径。
        user_cands = sum(1 for f in root.user_candidates.rglob("*.md")
                         if not f.name.endswith((".promoted.md",
                                                 *store.PENDING_SKIP_SUFFIXES))
                         and f.name not in store.PENDING_SKIP_NAMES)
    counts = {"candidate": pend_files + user_cands,
              "quarantined": sum(1 for f in root.quarantine.rglob("*")
                                 if f.is_file()) if root.quarantine.is_dir() else 0}
    for it in items:
        fm = it["fm"]
        st = (fm.get("status") or "active").strip().lower()
        if st == "active":
            counts["active"] = counts.get("active", 0) + 1
        elif st == "dormant":
            counts["dormant"] = counts.get("dormant", 0) + 1
        elif st == "archived":
            counts["archived"] = counts.get("archived", 0) + 1
        fate = (fm.get("fate") or "").strip().lower()
        if fate == "superseded":
            counts["superseded"] = counts.get("superseded", 0) + 1
        elif fate == "merged":
            counts["merged"] = counts.get("merged", 0) + 1
    from . import gates   # 惰性（见 _l1_keys）
    entries, _nl = gates._read_l1(root.memory_md)
    counts["promoted"] = len([e for e in entries if e])
    try:
        counts["extruded"] = int(conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate2' "
            "AND action='extrude'").fetchone()[0] or 0)
    except (sqlite3.Error, AttributeError):
        counts["extruded"] = 0   # 无库/旧形态库/坏库：账面降级（如实少报）
    return {k: counts.get(k, 0) for k in STATES}


# ── 契约入口 ─────────────────────────────────────────────────────────

def survey(root, conn=None) -> dict:
    """九态全量实测（只读）。返回：

        {ok, states: {九态: 计数},
         segments: [{segment, from, to, gate, slo_days, metric, samples,
                     p50, p95, violated, violations: [...]}],
         violations: 违反总数, status: "ok" | "sla-violated"}

    `conn` 可传共享读连接（省一次开库）；不传自开只读连接自关。
    库不可读（缺库 open_ro 回 None 等）如实降级成空样本：账面段全空清单、
    九态只保留文件面计数（extruded=0）——不猜不炸（同 _rows 的 fail-open
    纪律；实测缺证据 ≠ 违反，violated 全 False）。
    """
    close = False
    if conn is None:
        try:
            conn = root.connect_ro()
            close = True
        except sqlite3.Error:
            conn = None
    try:
        items = root.items()
        states = _states(root, items, conn)
        l1 = _l1_keys(root)
        dkeys = _detail_keys(items)
        segs = []
        for seg in SEGMENTS:
            budget = _budget(root, seg["slo_key"])
            samples: list = []
            viol: list = []
            if "dwell" in seg["checks"]:
                if seg["segment"] == "integrate":
                    rows = _pending_dwell(root)
                    samples = [r["age_days"] for r in rows]
                    viol = [{"kind": "dwell", "segment": "integrate",
                             "gate": "gate1", "file": r["file"],
                             "age_days": r["age_days"], "slo_days": budget}
                            for r in rows if r["age_days"] > budget]
                else:   # archive
                    samples, viol = _dwell_dormant(items, budget)
            elif "latency" in seg["checks"]:
                if conn is None:
                    # 账面段（quota_log 查询）：无库时缺证据如实少报，
                    # 绝不把「没得测」记成「没违反」以外的任何形态——
                    # 空样本零违反（_rows 的 None-conn 分支同口径）。
                    samples, viol = [], []
                elif seg["segment"] == "promote":
                    samples, viol = _latency_promote(root, items, budget, conn)
                else:   # extrude（persistence 同段检查）
                    samples, viol = _segment_extrude(root, items, l1, dkeys,
                                                     budget, conn)
            segs.append({**seg, "slo_days": budget,
                         "samples": len(samples),
                         "p50": _pct(samples, 50), "p95": _pct(samples, 95),
                         "violated": bool(viol), "violations": viol[:50]})
        n = sum(len(s["violations"]) for s in segs)
        return {"ok": True, "states": states, "segments": segs,
                "violations": n,
                "status": "sla-violated" if n else "ok"}
    finally:
        if close and conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass


def overlay(gate: dict, sla: dict) -> dict:
    """gate_status 扩 sla-violated 档：吃 ledger.gate_status 的输出与
    survey() 的实测，**有违反的门**逐门亮第三档红灯。

    档位语义（不复用 dead）：
      · 门活着且违反 → kind="sla-violated"（health/GUI 按 kind≠ok 画红）；
      · 门本来 dead → 保持 dead（更红的一档优先，"没在跑"盖过"跑超了"），
        违反证据仍以 sla_violated/sla_violations 随行带出；
      · 无违反 → 原样返回（零新增键——sa 契约 golden 前提）。
    """
    by_gate: dict = {}
    for seg in sla.get("segments", []):
        for v in seg.get("violations", []):
            by_gate.setdefault(seg.get("gate"), []).append(v)
    if not by_gate:
        return gate
    out = dict(gate)
    gates_out, total = [], 0
    for g in gate.get("gates", []):
        g = dict(g)
        viols = by_gate.get(g.get("gate")) or []
        if viols:
            total += len(viols)
            g["sla_violated"] = True
            g["sla_violations"] = viols[:20]
            if not g.get("dead"):
                g["kind"] = "sla-violated"
                g["reason"] = ("；".join(x for x in (
                    g.get("reason") or "",
                    "SLO 违反 %d 处：%s" % (
                        len(viols),
                        "、".join("%s(%s)" % (v.get("kind"),
                                              v.get("id") or v.get("slug")
                                              or v.get("file") or "")
                                  for v in viols[:3]))) if x))
        gates_out.append(g)
    out["gates"] = gates_out
    # 条件出现键：有违反才带（调用方按键在场分流告警，无违反零新增键）。
    out["sla_violated_count"] = total
    return out


def receipts_path(root) -> Path:
    """SLO receipts 的唯一落点（.eco/slo_receipts.json）。"""
    return Path(root.path) / ".eco" / "slo_receipts.json"


def write_receipts(root, sla: dict) -> dict:
    """各段 p50/p95 落 receipts（fail-open：写不了收回执不外抛——维护链
    不能被证明物反过来挡住）。"""
    path = receipts_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema_version": RECEIPTS_SCHEMA_VERSION,
                   "generated_at": paths.now(),
                   "status": sla.get("status"),
                   "violations": sla.get("violations", 0),
                   "states": sla.get("states", {}),
                   "segments": [{k: s[k] for k in (
                       "segment", "from", "to", "gate", "slo_days", "metric",
                       "samples", "p50", "p95", "violated")}
                       for s in sla.get("segments", [])]}
        paths.write_atomic(path, json.dumps(payload, ensure_ascii=False,
                                            indent=1) + "\n")
        return {"ok": True, "file": str(path)}
    except OSError as exc:
        return {"ok": False, "error": str(exc)[:160]}
