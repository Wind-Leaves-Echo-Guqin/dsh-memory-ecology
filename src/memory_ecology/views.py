"""views —— 任务导向虚拟视图（/by-topic /timeline /skills 按需物化，M7-G4-3）。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §4㊺ 机制行「机制来源：任务导向虚拟
视图（/by-topic /timeline /skills 按需物化，视图选择挂㉚预算路由）」+「机制：
虚拟视图=物化视图家族新成员；视图选择挂㉚预算路由」。本项按验收口径「视图
物化 golden+路由联动测试——挂上限表 ㊺ 机制来源」落库（tests/test_views.py
是其可执行化身）。

视图家族第三面（前两面各司其职，谁也不替代谁）：
  - `.eco/catalog/`（retrieve.materialize）：圈（scope）导向的常驻目录——
    全量预热物化，插件热路径吃它；
  - `memories/` 虚拟视图（vfs.py）：FS 树的逐位映射——纯只读四原语，零落盘；
  - `.eco/views/`（本模块）：**任务导向**视图——按任务要用的轴（主题/时间
    线/技能）重组条目，**按需物化**：请求哪个视图才物化哪个，不预热不驻留
    ——任务面之外的组织成本一律不付，这就是 ㊺ xAFS token 效率轴的机制来
    源（对 naive full-context 的省，省在「只物化任务要的那一面」）。

两条机制边界（如实写明）：
  - **主题是词面派生，不冒充语义聚类**：topic = 条目正文里得分最高的任务词
    （retrieve.terms + retrieve.score 同一把尺，零 LLM 恒可算）；同义不同词
    的两条目会落不同组——语义归组归 P4 向量档，本面只承诺确定性。
  - **视图间选择（任务该带哪个视图）是调用方的编排决策**：任务查询在宿主
    手里，本模块不猜——提供 VIEWS 注册表与 serve(view=…) 显式入口；预算
    联动落在**视图内行选档**层，单源复用 ㉚ 预算路由器 inject.route（不私
    造第二个路由器）。CLI/serve 面接线随接线批（同 curriculum/persona 的
    「先原语后接线」节奏，显式留账）。

只读面与派生面纪律（与 .eco/catalog 同款）：
  - 物化文件是派生面（.eco/views/ 整目录可删可重建，非第二真相源——R9 §3）；
  - readonly 根照常出载荷，跳过落盘（读面零写，written=False 如实带标）；
  - 正文披露只走 serve 的四档路由，掩码网关（pii.inject_mask_enabled）在
    tier_payload 之前生效——与 inject.assemble 同一把尺；物化载荷只带
    id/计数不带正文行（line 面+掩码+截断归 catalog 家族，不双份付成本）；
  - 不落账：视图是只读派生面，ledger.ACTIONS 枚举零扩项（账行只在写面产生）。

受影响：无——纯新增原语（读 .eco/views/ 派生目录 + 写派生文件），既有读写
路径零变化。
"""
from __future__ import annotations

import json
import re

from . import config, inject, paths, pii, retrieve, skills, store

SCHEMA = 1                        # 视图 payload schema（载荷改形必 bump）
VIEWS = ("by-topic", "timeline", "skills")   # 注册表：fail-closed，表外不现造
UNTAGGED = "untagged"             # 无任务词条目的主题组（如实可见，不猜不丢）
UNDATED = "undated"               # created 解析不出的时间组（排序恒末位）


def views_dir(root):
    """派生视图目录：`.eco/views/`（与 catalog_dir 同族的派生面，root 不加
    属性——本模块自持路径，避免为派生面扩 Root 接口面）。"""
    return getattr(root, "path", root) / ".eco" / "views"


# ── 宇宙与行装配（payload 与 serve 共用的单源，杜绝两处拼装漂移）────────

def _universe(items: list[dict], scope: str | None) -> list[dict]:
    """宇宙过滤（inject._universe / retrieve._catalog_rows 同一口径）：
    active ∧ fate 未被取代/归档 ∧ 圈过滤（圈内 + global 条目同见）。"""
    keep = []
    for it in items:
        if it.get("status") != "active":
            continue
        if it.get("fm", {}).get("fate") in ("superseded", "archived"):
            continue
        if scope and it.get("scope") not in (scope, "global", ""):
            continue
        keep.append(it)
    return keep


_CJK_RUN = re.compile(r"[\u4e00-\u9fff]{2,}")


def topic_of(body: str) -> str:
    """条目主题词（任务导向分组的单点派生，确定性纯函数）。

    候选词位 = retrieve.terms 的任务词里**词级**的那部分：拉丁/符号整词原样、
    中文只取 2-gram（中文常用词恰是 2 字——retrieve.terms docstring 的同一
    立论），整句长 run 不作主题（它是句子不是词，拿整句当 topic 组名是噪音）；
    无任何字母数字的符号串（"..." 这类）也不作主题。权重 = retrieve.score
    （词频×词长÷√正文长，单源同一把尺）；并列 → 词长长者优先 → 词面字典序
    （确定性收口）。无候选（空正文/纯标点）→ ""（调用方归 UNTAGGED 组）。

    诚实边界（模块 docstring 同款）：同义不同词的条目落不同组——词面派生
    只承诺确定性，不冒充语义聚类（归 P4 向量档）。
    """
    text = body or ""
    best, best_key = "", None
    for t in retrieve.terms(text):
        if len(t) > 2 and _CJK_RUN.fullmatch(t):
            continue
        if not any(c.isalnum() for c in t):
            continue
        s = retrieve.score(text, [t])
        if s <= 0:
            continue
        key = (s, len(t))
        if (best_key is None or key > best_key
                or (key == best_key and t < best)):
            best, best_key = t, key
    return best


def _hits(root) -> dict:
    """命中账快照（retrieve.hit_stats 单源）：库缺席/读不动按空账（视图是
    派生面，账不可得时排序退化为 id 序，不炸出——与 materialize 同口径）。"""
    conn = root.connect_ro()
    try:
        return retrieve.hit_stats(conn) if conn is not None else {}
    finally:
        if conn is not None:
            conn.close()


def _created_of(it: dict) -> str:
    """条目时间键（_catalog_rows 同款 fallback 链，不另造口径）。"""
    return it["fm"].get("created") or it["fm"].get("first_seen") or ""


def _rows_by_topic(items: list[dict], scope: str | None,
                   stats: dict) -> list[dict]:
    """by-topic 行序（单源）：topic 字典序（UNTAGGED 恒末位——任务词组是
    主面）→ 组内 hits 降序 → id 字典序。行带 body 供 serve 取披露文本，
    payload 投影时剔除（物化文件不带正文，见模块 docstring）。"""
    rows = []
    for it in _universe(items, scope):
        mid = it["fm"].get("id") or it["name"]
        rows.append({
            "id": mid,
            "kind": it.get("type") or "semantic",
            "scope": it.get("scope", "global"),
            "topic": topic_of(it["body"]) or UNTAGGED,
            "hits": int(stats.get(mid, (0, ""))[0]),
            "created": _created_of(it),
            "body": it["body"],
        })
    rows.sort(key=lambda r: (r["topic"] == UNTAGGED, r["topic"],
                             -r["hits"], r["id"]))
    return rows


def _rows_timeline(items: list[dict], scope: str | None) -> list[dict]:
    """timeline 行序（单源）：**新在前**（时间线读法；paths.parse_ts 单源，
    解析失败归 UNDATED 恒末位）→ 同刻 id 字典序。行带 body，同
    _rows_by_topic。"""
    rows = []
    for it in _universe(items, scope):
        created = _created_of(it)
        dt = paths.parse_ts(created)
        rows.append({
            "id": it["fm"].get("id") or it["name"],
            "kind": it.get("type") or "semantic",
            "scope": it.get("scope", "global"),
            "date": dt.date().isoformat() if dt else UNDATED,
            "created": created,
            "body": it["body"],
        })
    rows.sort(key=lambda r: (r["date"] == UNDATED,
                             -paths.parse_ts(r["created"]).timestamp()
                             if r["date"] != UNDATED else 0.0,
                             r["id"]))
    return rows


def _rows_skills(root) -> tuple[list[dict], list[dict]]:
    """skills 行（skills.list_skills 单源出行）+ 正文（_load_all 单源出体）。

    两次调用都收敛到 skills._load_all 一份盘面读：list_skills 是它的行投影
    （载荷 golden 钉的就是这个公开面），_load_all 供 serve 取披露正文——
    不在本模块重拼行键（list_skills 改键，这里跟着改才不漂）。damaged 随
    载荷透出（H2「读不了必须可见」——坏 skill 从视图无痕消失即人审面失明，
    test_skills 同款纪律）；serve 不让 damaged 行进路由（不可服务的行不进
    选取），但随回执透出 damage 清单（2026-11-24 评审必改⑤：曾整只丢弃，
    坏 skill 在披露面无痕消失）。
    候选序：support_occurrences 降序 → id 字典序（蒸馏支持度=技能的优先序）。
    """
    listing = skills.list_skills(root, status="approved")
    if not listing.get("ok"):
        return [], []
    bodies = {e["fm"].get("id"): e["body"] for e in skills._load_all(root)[0]}
    rows = []
    for r in listing.get("skills") or []:
        rows.append({**r, "body": bodies.get(r["id"], "")})
    rows.sort(key=lambda r: (-int(r.get("support_occurrences") or 0),
                             str(r.get("id") or "")))
    return rows, listing.get("damaged") or []


# ── 视图载荷（golden 的被钉物）────────────────────────────────────────

def payload(root, view: str, scope: str | None = None) -> dict:
    """视图载荷单源（materialize 与 serve 共用；不含易变态——无时间戳、无
    绝对路径，golden 可逐位钉）。unknown view → ok=False（VIEWS 注册表外
    fail-closed，不现造）。载荷只带 id/计数，正文披露走 serve 的四档路由。"""
    if view not in VIEWS:
        return {"ok": False, "error": "unknown-view", "view": view,
                "detail": "可用：%s" % ", ".join(VIEWS)}
    if view == "skills":
        rows, damaged = _rows_skills(root)
        # 物化载荷不带正文（body 是 serve 披露面的取数物，见模块 docstring）
        return {"ok": True, "schema": SCHEMA, "view": view,
                "count": len(rows),
                "skills": [{k: v for k, v in r.items() if k != "body"}
                           for r in rows],
                "damaged": damaged}
    sc = store.norm_scope(scope) if scope else None
    items = root.items()
    if view == "by-topic":
        rows = _rows_by_topic(items, sc, _hits(root))
        groups: list[dict] = []
        for r in rows:
            if not groups or groups[-1]["topic"] != r["topic"]:
                groups.append({"topic": r["topic"], "count": 0, "ids": []})
            groups[-1]["count"] += 1
            groups[-1]["ids"].append(r["id"])
        return {"ok": True, "schema": SCHEMA, "view": view,
                "total": len(rows), "groups": groups}
    # timeline
    rows = _rows_timeline(items, sc)
    days: list[dict] = []
    for r in rows:
        if not days or days[-1]["date"] != r["date"]:
            days.append({"date": r["date"], "count": 0, "ids": []})
        days[-1]["count"] += 1
        days[-1]["ids"].append(r["id"])
    return {"ok": True, "schema": SCHEMA, "view": view,
            "total": len(rows), "days": days}


# ── 按需物化（物化视图家族新成员）────────────────────────────────────

def materialize(root, view: str, scope: str | None = None) -> dict:
    """按需物化一个任务导向视图 → `.eco/views/<view>.json` + index.json。

    「按需」与 catalog 家族的分野：retrieve.materialize 全量预热每个圈；
    这里请求哪个视图才物化哪个——任务不需要的组织面不付物化成本（㊺ 机制
    来源的字面义）。物化文件是派生面（整目录可删可重建，非第二真相源）；
    readonly 根照常回载荷、跳过落盘（written=False 如实带标，读面零写）。
    index.json = 已物化视图清单（并集合并，视图名单排序定死——impact 视图
    层「索引反向查」同形态，后继重物化接线消费它）。unknown view 原样透传
    payload 的 fail-closed 回执。
    """
    pl = payload(root, view, scope)
    if not pl.get("ok"):
        return pl
    written = False
    file = ""
    # ⚠ 挂账（2026-11-24 评审三轮 carry-over ②，接线批必须收口）：readonly
    # 判定用 getattr(root,"readonly",False) 弱于 models._readonly 的同源自证
    # （路径形态根拿不到标记时会误判可写）；收口=并入 models._readonly 同款。
    if not getattr(root, "readonly", False):
        d = views_dir(root)
        d.mkdir(parents=True, exist_ok=True)
        out = {**pl, "scope": str(scope or ""), "generated_at": paths.now()}
        p = d / (view + ".json")
        paths.write_atomic(p, json.dumps(out, ensure_ascii=False))
        file = str(p)
        # index.json 并集合并（按需物化是增量动作，index 是累计清单——
        # 重写丢视图 = impact 反向查漏报）
        known: set = set()
        idx = d / "index.json"
        if idx.is_file():
            try:
                known = {str(v) for v in (json.loads(
                    paths.read_text(idx) or "{}").get("views") or [])}
            except (ValueError, TypeError, OSError):
                known = set()   # 派生索引损坏：重建为仅含本次（fail-open）
        known.add(view)
        paths.write_atomic(idx, json.dumps(
            {"schema": SCHEMA, "views": sorted(known),
             "generated_at": paths.now()}, ensure_ascii=False))
        written = True
    return {"ok": True, "view": view, "written": written, "file": file}


def read_materialized(root, view: str) -> dict | None:
    """同步读一份物化视图。**损坏/过期/未知视图一律返回 None**（fail-open：
    宁可少注一段，也不能把半截 JSON 塞进系统提示词——retrieve.read_materialized
    同款口径；unknown view 先答连路径都不拼，view 名不进文件系统）。"""
    if view not in VIEWS:
        return None
    p = views_dir(root) / (view + ".json")
    if not p.is_file():
        return None
    try:
        data = json.loads(paths.read_text(p) or "{}")
    except (ValueError, TypeError):
        return None
    # ⚠ 挂账（2026-11-24 评审三轮 carry-over ①，接线批必须收口）：OSError
    # 不在 fail-open 面——paths.read_text 对被占/权限异常的物化文件会裸穿，
    # 违背本 docstring「损坏/过期/未知一律 None」的承诺；收口=并入 except。
    if not isinstance(data, dict) or not data.get("ok"):
        return None
    if data.get("schema") != SCHEMA:
        return None
    return data


# ── 视图选择挂㉚预算路由（serve）─────────────────────────────────────

def serve(root, view: str, budget_tokens: int | None = None,
          scope: str | None = None) -> dict:
    """视图服务：行 → ㉚ 预算路由器选档 → 披露文本 + 路由账。

    「视图选择挂㉚预算路由」的可执行化身：视图决定**候选序**（任务导向的
    优先序——by-topic 主题字典序/组内 hits 优先、timeline 新者优先、skills
    支持度优先），预算路由器决定**每行的档位与去留**（inject.route 单源，
    assemble 同款四档披露：先全员落 catalog 兜底档，预算内顺序贪心升档，
    放不下的从队尾丢并 over_budget=True）。两件事各归其位，本模块不私造
    第二个路由器——tests/test_views.py 的路由联动测试钉住：serve 的档位/
    丢弃/记账与独立调用 inject.route 逐位一致。

    正文披露前的掩码网关与 assemble 同一把尺（pii.inject_mask_enabled 单点
    读取）：视图行是注入 wire 面，目录/物化面掩了、这里出明文就是旁路。
    full_cap 同款 LOAD_MAX_CHARS 上限（手植超大 detail 不因换通道绕过防线）。
    budget_tokens=None → DEFAULT_BUDGET_TOKENS（㉔ 同一默认）；≤0 = 路由器
    关闭（全员满档，显式传参才可达）。可写根顺手按需物化（请求即物化，
    written 照实透出；readonly 根跳过）。
    """
    pl = payload(root, view, scope)
    if not pl.get("ok"):
        return pl
    if budget_tokens is None:
        budget_tokens = inject.DEFAULT_BUDGET_TOKENS
    try:
        full_cap = int(config.get(root.path, "LOAD_MAX_CHARS",
                                  config.LOAD_MAX_CHARS))
    except (TypeError, ValueError):
        full_cap = config.LOAD_MAX_CHARS
    mask_on = pii.inject_mask_enabled(root)
    # ⚠ 挂账×2（2026-11-24 评审三轮 carry-over，接线批必须收口）：
    # ③ 本函数单次调用 3-4 遍全量扫描（payload→units 重算→materialize 内
    #    再 payload），O(3n) 资源放大且无 bench 靶——收口=单元一次装配复用
    #    + 补 serve 扫描面 bench 靶；
    # ④ skills 分支静默忽略 scope 参数，与 by-topic/timeline 两支（norm_scope
    #    过滤）口径不一——收口=skills 支同接 scope（或显式注记不适用）。
    damaged: list[dict] = []
    if view == "skills":
        units, damaged = _rows_skills(root)
    elif view == "by-topic":
        units = _rows_by_topic(root.items(),
                               store.norm_scope(scope) if scope else None,
                               _hits(root))
    else:
        units = _rows_timeline(root.items(),
                               store.norm_scope(scope) if scope else None)
    cands: list[dict] = []
    masked: list[str] = []
    for u in units:
        body = u["body"]
        if mask_on:
            body, _rules = pii.mask(body)
            if _rules:
                masked.append(u["id"])
        cands.append({"id": u["id"],
                      "tiers": {t: inject.tier_payload(u["id"], t, body,
                                                       full_cap)
                                for t in inject.TIERS}})
    sel, dropped, over, used = inject.route(cands, budget_tokens)
    tier_of = {s["id"]: s["tier"] for s in sel}
    text_of = {c["id"]: c["tiers"][tier_of[c["id"]]] for c in cands
               if c["id"] in tier_of}
    rows = []
    for u in units:
        if u["id"] not in tier_of:
            continue      # 被路由器丢弃的行不进披露（dropped 账已有它）
        extra = {k: u[k] for k in ("topic", "date", "title", "version")
                 if k in u}
        p = text_of[u["id"]]
        rows.append({"id": u["id"], "tier": p["tier"], "text": p["text"],
                     "chars": p["chars"], "tokens": p["tokens"], **extra})
    mat = materialize(root, view, scope)
    return {"ok": True, "schema": SCHEMA, "view": view,
            "total": len(units), "count": len(rows), "rows": rows,
            "dropped": dropped, "over_budget": over,
            "budget_tokens": budget_tokens, "used_tokens": used,
            **({"masked": sorted(set(masked))} if masked else {}),
            **({"damaged": damaged} if damaged else {}),
            "materialized": mat.get("written", False)}
