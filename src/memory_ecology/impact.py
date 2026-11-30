"""impact —— 变更影响分析（蓝图 ㊱「blast radius」，M2-G3-1）。

目标（蓝图 §4㊱ 等级 B 原文）：**edit 下游闭包**（记忆→技能→物化视图→激活层→
挂载会话）+ markdown 报告 + 受影响视图自动重物化——对 Trail-Code「只报告」的
超越：**报告且修复**。证明口径（registry ㊱）：闭包 golden + 重物化 e2e
（编辑→报告→自动重物化→catalog 已变断言），golden/e2e 都在 evals/blast.py。

零新存储（R9 §3 纪律，本模块的立身前提）：闭包**全部从既有账面派生**，不建
表、不落新枚举、不存第二份图——
    记忆层      detail 条目（store.load_detail）+ rel 四类记忆边（rel 表）；
    技能层      闭包内技能类条目（TYPES 的 procedural/lesson，store.norm_type
                归一后判定——不另造「技能」词汇）；
    物化视图层  .eco/catalog/ 物化文件（retrieve.materialize 的产物）；
    激活层      inject_event 账行（inject._account 落的激活账，ids 列=逗号
                连接的注入条目）；
    挂载会话层  激活账行的 session ∪ rel.corroborates 边的会话端（REFER 账
                行的"重复印证 session="）。

三条设计取舍（先读这个，别再重新发明）：
  1. **编辑影响沿边双向传播**：rel 五边语义各异（superseded_by 的 src=旧、
     derived_from 的 src=新），但「任一端的编辑都牵动对端」对五边统一成立
     ——取代链改新版、旧版的时点真值面跟着变；演化链改来源、衍生技能要
     重审。记忆↔记忆的遍历因此取**无向闭包**（CLOSURE_KINDS 四类；五边的
     第五类 corroborates 的 dst 是会话不是条目，归挂载会话层、不进记忆遍历
     ——把它当记忆边会把会话 id 逆灌进条目闭包）。闭包是集合，输出全部
     排序——golden 逐字节钉测的前提。
  2. **视图映射 = materialize scope 索引反向查**（蓝图 ㊱ 机制原文）：受影响
     圈名单从闭包条目的 scope 归一得来；物化视图名单读 `.eco/catalog/
     index.json` 的 scopes（materialize 落的物化清单）反向求交——**global
     条目在每个圈视图都可见**（catalog_payload 的 scope 过滤口径），所以
     global 受影响 = 全部已物化视图受影响。索引不在场 = 从未物化过 → 视图层
     空（没有可重物化的东西，不猜不现造）；索引在解读不了 → RuntimeError
     （影响面清单读不出来还静默往下走 = 漏报 blast radius，绝不 fail-open）。
  3. **读库失败不上浮为「零影响」**：conn=None（调用方显式无账可查，如库
     文件尚未建）按「无图数据」处理——下游闭包/激活/会话三层为空，这是
     诚实（rel 数据只活在 eco.db，没有库就没有可派生的边）；但 sqlite3.Error
     （库在场却读不动）**向上抛**——把「账读不到」谎报成「零影响」比报不出
     更危险，与 rel.replay 的全段对称上抛纪律同款。

已知边界（如实写明）：门① 的 SUPERSEDE/REFER 账行 → rel 边由触发器自动产
（rel.ensure 建进库，随库文件持久）；本模块只读账面、不产边——编辑动作本
体（谁改了 detail、怎么改）归调用方，本模块从 edit_ids 出发向后看。
"""
from __future__ import annotations

import re
from pathlib import Path

from . import paths, retrieve, store

# 闭包五层（蓝图 ㊱ 原文的链序；closure() 输出的键序与此一致）
LAYERS = ("memories", "skills", "views", "activation", "sessions")

# 技能类条目：TYPES 词汇表内技能向的两型（store.TYPE_ALIASES 把 howto/process/
# decision 等别名归一进 procedural）。不另造「skill」类型词——词汇表单源。
SKILL_TYPES = ("procedural", "lesson")

# 记忆↔记忆的四类边（闭包遍历面）。corroborates 不在内：它的 dst 是会话 id
#（不是条目），由 _sessions 层单独消费——见模块 docstring 取舍 1。
CLOSURE_KINDS = ("superseded_by", "derived_from", "merged_into", "contradicts")

# 报告文件名里条目 id 的清洗口径（id 可能来自调用方任意串；只放行安全字符，
# 与 root._SAFE_ID 同一威胁模型：名字会拼进路径）
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def closure(conn, items: list[dict], edit_ids, root=None) -> dict:
    """edit 下游闭包（蓝图 ㊱）：{edit, unknown, rel_available, memories,
    scopes, skills, views, activation, sessions}——五层全排序，无时间戳
    （golden 可逐字节钉）。

    - ``conn``：eco.db 只读连接（None=无账可查，图/激活/会话三层如实为空）；
      sqlite3.Error 向上抛（取舍 3：绝不谎报零影响）——**唯一例外**：库在
      场但 rel 表缺席（pre-rel 老库/未跑 rel.ensure 的合法 schema 状态，
      2026-11-16 评审独立复现）不是账读不动，是账本还没有这一页：探测
      （sqlite_master 只读元查询，cli.cmd_trace 同款先例）不成立 → 记忆层
      fail-open 空 + ``rel_available=false`` 出旗，与「真没有下游」分开两
      种形态（缺席不假装）；除此之外的 sqlite3.Error 仍向上抛。
    - ``items``：宇宙（store.load_detail 的输出）——id 解析与技能层判定的
      单一依据；edit_ids 里宇宙外的 id 进 unknown（如实上报，不猜不丢弃）。
    - ``root``：给了才做视图层（materialize scope 索引反向查，取舍 2）；
      缺席时 views=[]（没法反向查，绝不猜）。
    - ``scopes``：受影响条目的圈名单——global 在场即「全部视图受影响」的
      信号（取舍 2），重物化面按它放大。
    """
    edit_ids = sorted({str(e or "").strip() for e in (edit_ids or []) if str(e or "").strip()})
    if not edit_ids:
        raise ValueError("impact.closure: edit_ids 为空——没有编辑对象就没有影响面")
    by_id = {(it.get("fm") or {}).get("id") or it["name"]: it for it in items}

    edited = [e for e in edit_ids if e in by_id]
    unknown = [e for e in edit_ids if e not in by_id]

    # ── rel 表在场探测（cli.cmd_trace 同款）：缺席 = 合法 schema 状态，──
    # 记忆层 fail-open 空 + 出旗；在场才走 BFS。探测只覆盖「表在不在」，
    # 表在场后的查询错误照常上抛（取舍 3 只收窄到缺席形态）。探测本身
    # 不吞 sqlite3.Error（2026-11-30 评审：缺席形态不抛——fetchone 只得
    # None；探测抛出的 sqlite3.Error 就是「库在场读不动（损坏/锁死）」
    # 形态，压成 rel_available=false 会把「账读不到」谎报成「零影响」，
    # 按取舍 3 向上抛）。
    rel_available = False
    if conn is not None:
        rel_available = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='rel'"
        ).fetchone() is not None

    # ── 记忆层：rel 四类边上的无向 BFS（取舍 1）────────────────────────
    # 全边一次载入（图规模 = rel 行数，无 IN 参数上限问题）、Python 侧 BFS
    # ——与 graphsearch._build_adj 同款读法。端点不在条目宇宙的边（已删条目
    # 的残迹）只到不了、不穿过（闭包路径不允许经幽灵节点续接）。
    downstream: set = set()
    if rel_available and edited:
        adj: dict = {}
        for _kind, src, dst in conn.execute(
                "SELECT kind, src, dst FROM rel WHERE kind IN (%s)"
                % ",".join("?" * len(CLOSURE_KINDS)), CLOSURE_KINDS):
            adj.setdefault(src, []).append(dst)
            adj.setdefault(dst, []).append(src)
        frontier = set(edited)
        while frontier:
            nxt: set = set()
            for node in frontier:
                for end in adj.get(node, ()):
                    if end in by_id and end not in downstream and end not in edited:
                        downstream.add(end)
                        nxt.add(end)
            frontier = nxt

    affected = set(edited) | downstream
    # ── 技能层：闭包内技能类条目（TYPES 词汇，不另造词）────────────────
    skills = sorted(e for e in affected
                    if store.norm_type(by_id[e].get("type") or "") in SKILL_TYPES)

    # ── 视图层：受影响圈 → materialize scope 索引反向查（取舍 2）───────
    scopes = sorted({by_id[e].get("scope") or "global" for e in affected})
    views = _affected_views(root, scopes) if root is not None else []

    # ── 激活层 + 挂载会话层（conn=None 时两层如实为空）─────────────────
    activation: list = []
    sessions: set = set()
    if conn is not None and affected:
        activation, sessions = _activation_and_sessions(
            conn, affected, rel_available)

    return {
        "edit": edit_ids, "unknown": unknown, "rel_available": rel_available,
        "memories": {"edited": sorted(edited), "downstream": sorted(downstream)},
        "scopes": scopes, "skills": skills, "views": views,
        "activation": activation, "sessions": sorted(sessions),
    }


def _materialized_scopes(root) -> list:
    """已物化视图清单：读 materialize 落的 `.eco/catalog/index.json` 的 scopes
    （蓝图 ㊱ 机制「materialize scope 索引反向查」的单点实现）。索引不在场 =
    从未物化过 → []（没有可重物化的东西，不猜不现造）；索引在解读不了 →
    RuntimeError（影响面清单读不出来还静默往下走 = 漏报 blast radius）。"""
    import json
    idx = getattr(root, "catalog_dir", None)
    if idx is None:
        return []
    p = idx / "index.json"
    if not p.is_file():
        return []
    try:
        data = json.loads(paths.read_text(p) or "{}")
        return [str(s) for s in (data.get("scopes") or [])]
    except (ValueError, TypeError, OSError):
        raise RuntimeError("impact: .eco/catalog/index.json 读不出来——影响面"
                           "视图清单不许静默漏报（root=%s）" % getattr(root, "path", root))


def _affected_views(root, scopes: list[str]) -> list:
    """受影响物化视图名单：已物化清单 ∩ 受影响圈（global 受影响 = 全部已
    物化视图——global 条目在每个圈视图都可见，取舍 2）。"""
    index_scopes = _materialized_scopes(root)
    if "global" in scopes:
        return sorted(set(index_scopes))
    return sorted(set(index_scopes) & set(scopes))


def _activation_and_sessions(conn, affected: set, rel_available: bool) -> tuple:
    """激活账行（inject_event.ids ∩ 受影响条目）+ 挂载会话（激活行 session
    ∪ corroborates 边的会话端）。ids 列是逗号连接的注入条目（inject._account
    落账口径）；账行损坏（ids 空串）跳过——空 ids 行不含任何条目，本就无影响。
    corroborates 半边随 closure 的 rel 表探测走（表缺席时跳过，同 fail-open
    口径——corroborates 也住在 rel 表里）；其余 sqlite3.Error 照常上抛。
    输出无时间戳（golden 可钉），行序按 (session, form, ids) 排序定死。"""
    rows = conn.execute(
        "SELECT session, form, ids FROM inject_event ORDER BY rowid").fetchall()
    activation: list = []
    sessions: set = set()
    for sess, form, ids in rows:
        hit = sorted((set(str(ids or "").split(",")) & affected) - {""})
        if not hit:
            continue
        activation.append({"session": str(sess or ""), "form": str(form or ""),
                           "ids": hit})
        if sess:
            sessions.add(str(sess))
    if rel_available:
        for src, sess in conn.execute(
                "SELECT src, dst FROM rel WHERE kind='corroborates' AND dst<>''"):
            if src in affected and sess:
                sessions.add(str(sess))
    activation.sort(key=lambda r: (r["session"], r["form"], r["ids"]))
    return activation, sessions


# ── 修复动作：受影响视图自动重物化（对 Trail-Code「只报告」的超越）──────

def rematerialize(root, views: list[str]) -> dict:
    """重物化受影响视图（retrieve.materialize 单源执行——本模块零第二份物化
    口径）。views 空 → 不动（无可修复面，不空跑全量物化）。

    注意：global 受影响时 views 已是全部已物化视图（closure 取舍 2 放大过），
    这里照单全收——不再自行放大或缩小，两层口径由 closure 单点承载。

    index 清单守护（本模块唯一的 materialize 后补写）：materialize(scopes=子集)
    会把 index.json 的 scopes 重写成本次写入的子集——而 index.json 是「全部
    已物化视图」的清单（GUI 与本模块 _affected_views 都按它反向查），重物化
    子集不许把未受影响的视图从清单上抹掉。物化前记下既有清单、物化后并集
    写回；载荷（圈目录内容）零参与，守护的只是清单完备性。"""
    if not views:
        return {"ok": True, "scopes": [], "written": 0,
                "why": "no-materialized-view-affected"}
    import json
    before = set(_materialized_scopes(root))
    mat = retrieve.materialize(root, scopes=list(views))
    written = list(mat.get("scopes") or [])
    if before - set(written):
        paths.write_atomic(root.catalog_dir / "index.json", json.dumps(
            {"schema": retrieve.CATALOG_SCHEMA,
             "scopes": sorted(before | set(written)),
             "generated_at": paths.now()}, ensure_ascii=False))
    return {"ok": bool(mat.get("ok")), "scopes": written,
            "written": len(written), "dir": str(mat.get("dir") or "")}


# ── markdown 报告（纯函数：golden 逐字节钉测的前提——正文零时间戳零路径）──

def report_md(clos: dict, remat: dict | None = None) -> str:
    """闭包 + 修复动作 → markdown 报告正文。

    纯函数：输入只取 closure() 的 dict 与 rematerialize() 的 dict，正文不含
    时间戳与绝对路径（报告按条目覆盖落盘、文件名即条目 id，见 run docstring）
    ——同一闭包恒同一正文，evals/blast.py 的 GOLDEN_REPORT 逐字节钉住。
    层序 = LAYERS（蓝图 ㊱ 链序）。
    """
    mem = clos.get("memories") or {}
    lines = ["# 变更影响分析（blast radius）", "",
             "- 编辑条目：%s" % ("、".join(clos.get("edit") or []) or "（无）")]
    if clos.get("unknown"):
        lines.append("- 宇宙外 id（未分析，如实上报）：%s" % "、".join(clos["unknown"]))
    lines.append("- 影响规模：记忆 %d（下游 %d）→ 技能 %d → 物化视图 %d → "
                 "激活 %d → 挂载会话 %d"
                 % (len(mem.get("edited") or []) + len(mem.get("downstream") or []),
                    len(mem.get("downstream") or []), len(clos.get("skills") or []),
                    len(clos.get("views") or []), len(clos.get("activation") or []),
                    len(clos.get("sessions") or [])))

    if not clos.get("rel_available", True):
        # 缺席不假装（cli.cmd_trace 同款纪律）：fail-open 空层在报告里出旗，
        # 与「真没有下游」分开两种形态——否则排障读报告会被空闭包误导。
        lines.append("- 谱系边不可用（rel_available=false）：rel 表不在场（库"
                     "未跑过 rel.ensure）或无库可查——下游闭包/挂载会话是 "
                     "fail-open 空值，不代表没有下游")

    lines += ["", "## 记忆（memories）",
              "- 编辑：%s" % ("、".join(mem.get("edited") or []) or "（无）"),
              "- 下游闭包：%s" % ("、".join(mem.get("downstream") or []) or "（无）"),
              "", "## 技能（skills）",
              "- %s" % ("、".join(clos.get("skills") or []) or "（无）"),
              "", "## 物化视图（views）",
              "- %s" % ("、".join(clos.get("views") or []) or "（无）"),
              "", "## 激活层（activation）"]
    if clos.get("activation"):
        lines += ["- session=%s form=%s ids=%s"
                  % (r["session"], r["form"], ",".join(r["ids"]))
                  for r in clos["activation"]]
    else:
        lines.append("- （无）")
    lines += ["", "## 挂载会话（sessions）",
              "- %s" % ("、".join(clos.get("sessions") or []) or "（无）"),
              "", "## 修复动作（报告且修复）"]
    if remat is None:
        lines.append("- （未执行——只报告模式）")
    elif remat.get("scopes"):
        lines.append("- 已重物化视图：%s（.eco/catalog/）" % "、".join(remat["scopes"]))
    else:
        lines.append("- 无需重物化（没有受影响的已物化视图）")
    return "\n".join(lines) + "\n"


# ── e2e 入口：闭包 → 报告 → 自动重物化（蓝图 ㊱ 证明口径的一体面）────────

def run(root, edit_ids, *, out_dir=None) -> dict:
    """编辑影响分析一体化入口：闭包 → markdown 报告落盘 → 受影响视图自动
    重物化（报告且修复）。返回 {ok, report, closure, rematerialized}。

    - ``root``：数据根路径或已 open 的 Root（只读自证不通过 → ok=False 带
      reason，绝不带病写报告/重物化——与 root 的只读降级契约同款）。
    - ``out_dir``：报告目录（缺省 `<root>/.eco/impact/`）；文件名
      ``blast-<edit_id>.md``——**按条目覆盖**（2026-11-16 评审「无界增长」的
      定案口径）：同一编辑目标的再分析覆盖上一份报告，.eco/impact/ 不随使用
      线性膨胀、只随条目宇宙有界增长。不用 unlink 轮换（keep-N 按龄删除），
      因为红线 1 的机制保证（tests/test_core.py 红线扫描）禁止核心包出现物理
      删除调用——报告本就可从账面随时重派生（closure 单源派生，非记忆本体），
      覆盖旧报告无损。文件名无时间戳，正文亦零时间戳（report_md 纯，golden
      可逐字节钉）。
    - 修复动作只在受影响视图非空时执行（rematerialize 内部同判）；闭包/报告
      在无库根、或库在场而 rel 表缺席的根上也成立（closure 的 conn=None /
      rel_available=false fail-open 口径）——分析不因账本缺席或 pre-rel 老
      schema 而拒绝，缺席形态在返回的 closure["rel_available"] 与报告出旗
      （2026-11-16 评审：no such table: rel 裸抛是缺陷，合法 schema 状态
      不许炸 e2e 面）。
    """
    from . import root as rootmod
    if isinstance(root, rootmod.Root):
        rr = root if root.meta else root.open(create=False)
    else:
        rr = rootmod.Root(root).open(create=False)
    if rr.readonly:
        return {"ok": False, "readonly": True, "reason": rr.reason,
                "root": str(rr.path)}
    items = rr.items()
    conn = rr.connect_ro()
    try:
        clos = closure(conn, items, edit_ids, root=rr)
    finally:
        if conn is not None:
            conn.close()
    remat = rematerialize(rr, clos["views"])
    first = _SAFE_NAME_RE.sub("-", str(clos["edit"][0] if clos["edit"] else "edit"))[:40]
    d = Path(out_dir) if out_dir else rr.path / ".eco" / "impact"
    d.mkdir(parents=True, exist_ok=True)
    report = d / ("blast-%s.md" % first)     # 按条目覆盖，见 run docstring
    paths.write_atomic(report, report_md(clos, remat))
    return {"ok": True, "report": str(report), "closure": clos,
            "rematerialized": remat}
