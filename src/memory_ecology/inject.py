"""inject —— 注入两通道组装（V4）+ 预算路由器 + 四档披露（M1-G3-2）。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §3「注入两通道」/ V4 / §4㉚「渐进式披露」/
北极星表 ㉔「总注入账」。三件事：

  1. **两通道组装（V4）**：载荷 = 字节稳定前缀（charter + 目录段）+ append-only
     尾段（标注行 + 升档披露 + 前缀降段）。什么进前缀由 **hash 封存**说了算：
     `seal()` 把一次组装的前缀段 hash 账交出去，下次组装带 `prefix_manifest`
     逐段核对——hash 与封存一致才准进前缀；不一致（内容中途变了）或未封存
     （新段）一律降尾段并显式标注。"可能中途变化的内容一律走 append-only
     尾段"由此从纪律变成路由结果：变者出前缀，未变段保持封存时的字节
     （tests/test_inject_tiers.py G1 钉死——hash 不稳即红）。
  2. **预算路由器**：token 预算下全员先落最便宜的 catalog 档，再按优先序
     逐条升档（abstract→overview→full），预算用尽即停；连 catalog 都放不下时
     从队尾丢弃并**显式标注**（标注行本身在尾段，计入注入账）。预算 ≤0 =
     路由器关闭（显式传参才可达，不做 eco.toml 配置面——config.load 只放行
     _DEFAULTS 登记过的键，不登记就是死配置）。
  3. **四档披露**：catalog 行 → abstract → overview → 全文。abstract/overview
     当前由本模块确定性派生（stdlib only，V5）；M3 睡眠引擎接手后派生物仍过
     同一道 hash 封存门——机制在 1. 里已就位。

口径注记（挂上限表 ㉚/㉔ 判据）：
  - token 记账 = chars // TOKEN_CHARS，与 cli.py 既有 inject_event 落账的
    `// 2` 同一把尺，不另造第二套。
  - 总注入账分列：accounting.resident_tokens（常驻=前缀）+ on_demand_tokens
    （按需=尾段）= total_tokens；tier_tokens（四档披露内容）+ overhead_tokens
    （渲染骨架/charter/标注行/段前缀装饰）= total_tokens——总账一分不藏。
    常驻面 ≤ RESIDENT_TARGET_TOKENS 是内部结构目标（㉔ r3 修订：总账 ≤522.9
    对表、常驻 ≤200 降为分列指路，超标只旗标不拦截）；冻结题集的 faithfulness
    曲线与 tier-accounting 表属 evals/token-accounting 工作项，本模块提供
    `faithfulness()` 单一算子供其复用，单元测试用合成语料钉机制下限。
  - **目录块头不含库规模**：前缀里的目录头只数封存段自身——库规模（total）
    是未封存的易变态，混进头里，封存后新落一条库条目前缀字节就漂（V4 的
    "前缀逐字节不动"就此破功）。行格式与 retrieve.render_catalog_text 一字
    不差，头的口径差异是刻意的且在这里写明。

不进本模块的（职责边界）：L1 常驻段走既有 `l1` 命令（预算独立，门② 管）；
L1 增量与 instinct 尾段挂点由后继项接入；PII 注入面掩码已由 pii 模块承接并在
assemble 入口挂入（V7/⑯，M5-G1-1）——FS 真相源不动，掩码机制见 pii docstring。
"""
from __future__ import annotations

import re
import sqlite3

from . import config, paths, pii, retrieve, store

# 四档披露：便宜 → 贵。TIERS 的次序就是预算路由器的升档路径，别倒。
TIERS = ("catalog", "abstract", "overview", "full")
TOKEN_CHARS = 2                 # token 记账口径：tokens = chars // 2（见模块 docstring）
DEFAULT_BUDGET_TOKENS = 500     # 默认总预算；总注入账对表目标 ≤522.9（㉔），留余量
RESIDENT_TARGET_TOKENS = 200    # 常驻面内部结构目标（㉔ r3 修订；超标只旗标不拦截）
ABSTRACT_CHARS = 120            # abstract 档字符帽
OVERVIEW_CHARS = 400            # overview 档字符帽


# ── 派生（四档披露的文本本体）────────────────────────────────────────

# 行内终止符：中文 。！？ + 英文 ! ?。英文句号只在**后随空白/行尾**时算终止——
# 'v3.5.0'/小数这类句内点不能切（切了 abstract 就把版本号装成三段）。
_SENT_SPLIT = re.compile(r"(?<=[。！？!?])|(?<=\.)(?=\s|$)")


def sentences(body: str) -> list[str]:
    """正文 → 句子序列（行内按中英终止符切，跨行保留段落次序）。

    确定性纯函数：同正文恒同输出——abstract/overview 的"hash 稳定才发布"
    （㉚ 机制行）在当前派生档下由构造保证，发布门本身在两通道组装里。
    """
    out: list[str] = []
    for para in (body or "").splitlines():
        para = para.strip()
        if not para:
            continue
        for s in _SENT_SPLIT.split(para):
            s = s.strip()
            if s:
                out.append(s)
    return out


def _pack(parts: list[str], cap: int) -> str:
    """句子按原序装到字符帽为止（下一句装不下就停；首句超帽则硬截保底）。

    空正文（无句可装）→ 空串——披露载荷允许为空（tokens=0），绝不为凑文本
    造 IndexError（空 body 条目过 assemble 是常态不是异常）。
    """
    buf = ""
    for s in parts:
        cand = (buf + " " + s) if buf else s
        if len(cand) > cap:
            break
        buf = cand
    if not buf and parts:
        buf = parts[0][:cap] + "…"
    return buf


def derive_tier(body: str, tier: str, full_cap: int = 0) -> str:
    r"""四档披露的文本本体。catalog 行口径与 retrieve.catalog_payload 逐字一致
    （同一把 CATALOG_LINE_MAX 尺）；full 档受 full_cap 约束（cmd_load 的
    LOAD_MAX_CHARS 同款上限——手植超大 detail 不因换通道而绕过防线）。

    四档共用 paths.strip_ctrl 起手（M1-G3 评审必改）：披露载荷是注入 wire 面，
    \x02/\x1b 这类不可见字符在 norm_text（非空白）与 sentence 切分下都活到
    尾段——与 charter 面同一漏洞类，只在 charter 修过不算修。"""
    tier = tier if tier in TIERS else "catalog"
    body = paths.strip_ctrl(body)
    text = paths.norm_text(body)
    if tier == "catalog":
        if len(text) > retrieve.CATALOG_LINE_MAX:
            text = text[:retrieve.CATALOG_LINE_MAX - 1] + "…"
        return text
    if tier == "abstract":
        return _pack(sentences(body), ABSTRACT_CHARS)
    if tier == "overview":
        return _pack(sentences(body), OVERVIEW_CHARS)
    if full_cap and len(text) > full_cap:
        return text[:full_cap] + "…（超上限截断）"
    return text


def tier_payload(ident: str, tier: str, body: str, full_cap: int = 0) -> dict:
    """单条单档披露载荷：text + chars/tokens/hash——hash 是两通道组装的
    发布凭据（seal 核对的就是它）。"""
    text = derive_tier(body, tier, full_cap)
    return {"id": ident, "tier": tier, "text": text, "chars": len(text),
            "tokens": len(text) // TOKEN_CHARS,
            "hash": paths.fingerprint("inject", text)[:16]}


def faithfulness(facts: list[str], text: str) -> float:
    """披露保真率：facts 里 norm_key 后能在 text 里找到的比例。

    evals/token-accounting 的 faithfulness 曲线统一从本算子取数（口径单源，
    防止评测与机制各算一套）；facts 为空 = 没有可丢的事实 = 1.0。
    """
    if not facts:
        return 1.0
    hay = paths.norm_key(text)
    hit = sum(1 for f in facts
              if paths.norm_key(f) and paths.norm_key(f) in hay)
    return hit / len(facts)


# ── 预算路由器 ───────────────────────────────────────────────────────

def route(cands: list[dict], budget_tokens: int) -> tuple:
    """预算路由器：→ (selected, dropped, over_budget, used_tokens)。

    `cands` = [{id, tiers: {tier: tier_payload}}]，**已按优先序排列**（调用方
    排序，本函数不重排——排序口径单源在 _universe）。三步：
      1. 全员先落 catalog 档（最便宜的兜底披露）；
      2. 预算内连 catalog 行都放不下 → 从队尾丢弃（优先级序），over_budget=True；
         **锐角（如实写明）**：队首（最高优先）条目连 catalog 档都超预算 ⇒
         while 循环连队首也 pop → 返回**全弃**（sel 空、全员进 dropped）——
         不做「跳过放不下的、保住放得下的」：优先序语义下队首必须保，保不住
         即全体让位；换语义（乱序披露）是行为变更，先过裁决再改。
      3. **顺序贪心升档**：按优先序逐条走，每条沿 abstract→overview→full 尽量
         升到预算允许的最高档，花掉的不回头——预算优先花在优先序靠前的条目上，
         但单条封顶由**自身**的逐档差价决定：各条差价不均时结果档位**可以**
         沿优先序递增（后条便宜升满、前条贵升不动；反例见
         tests/test_inject_tiers.py G2），单调不增只在同构差价语料上成立，
         不做承诺。
    预算按**披露内容 token** 计（四档 payload 的 tokens）；wire 上的骨架/charter/
    标注行/段前缀装饰不参与路由决策，在 accounting.overhead_tokens 单列——
    对表时总账（resident+on_demand）才是 ㉔ 口径，overhead 是它的构成披露。
    预算 ≤0 = 关闭路由器（全员升满档，显式传参才可达）。
    """
    by_id = {c["id"]: c for c in cands}
    sel = [{"id": c["id"], "tier": "catalog"} for c in cands]
    used = sum(by_id[s["id"]]["tiers"]["catalog"]["tokens"] for s in sel)
    dropped: list[str] = []
    over = False
    if budget_tokens <= 0:
        # 路由器关闭 = 全量披露：不设预算就不装省，全员升满档（显式传参才可达）
        for s in sel:
            s["tier"] = "full"
        used = sum(by_id[s["id"]]["tiers"]["full"]["tokens"] for s in sel)
        return sel, dropped, over, used
    while sel and used > budget_tokens:
        s = sel.pop()
        used -= by_id[s["id"]]["tiers"]["catalog"]["tokens"]
        dropped.append(s["id"])
    over = bool(dropped)
    for s in sel:
        cur = by_id[s["id"]]["tiers"][s["tier"]]
        for nxt_tier in TIERS[TIERS.index(s["tier"]) + 1:]:
            nxt = by_id[s["id"]]["tiers"][nxt_tier]
            if used + (nxt["tokens"] - cur["tokens"]) > budget_tokens:
                break            # 这条升不动了 → 轮到下一条（不回头）
            used += nxt["tokens"] - cur["tokens"]
            s["tier"] = nxt_tier
            cur = nxt
    return sel, dropped, over, used


# ── 两通道组装 ───────────────────────────────────────────────────────

def charter_text(root) -> dict:
    """charter 段文本（cli.cmd_charter 的单源实现——前缀字节稳定层，同配置下
    字节恒定）。返回 {text, chars, rules}；为什么 charter 不进会话中段、eco.toml
    键名为什么要带 charter_ 前缀，见 cmd_charter 的 docstring（不在这里复制）。
    """
    rules = config.get(root.path, "CHARTER_RULES", config.CHARTER_RULES)
    if not isinstance(rules, (list, tuple)):
        rules = [str(rules)]
    # 控制字符/内嵌换行清洗（漏洞扫描低#8，cli.cmd_charter 同款）。C1 段
    # \x80-\x9f 与 paths._CTRL_RE 同批收录（评审 security 视角必改）：\x9b/\x9d
    # 是单字符 CSI/OSC、不需要 ESC 引导，8-bit 形态同样混淆 charter wire 面；
    # 两个正则是「同漏洞类、不同档位」（这里连 \t\n 一起折=法则单行契约，
    # paths 那边保留换行=正文多行契约），不能共用一个对象，改口径必须同步改。
    clean = [re.sub(r"[\x00-\x1f\x7f\x80-\x9f]+", " ", str(r)).strip() for r in rules]
    lines = [l for l in clean if l]
    text = "\n".join("· " + l for l in lines)
    try:
        cap = int(config.get(root.path, "CHARTER_MAX_CHARS", config.CHARTER_MAX_CHARS))
    except (TypeError, ValueError):
        cap = config.CHARTER_MAX_CHARS
    if len(text) > cap:
        text = text[:cap] + "\n…（超 CHARTER_MAX_CHARS 截断）"
        lines = text.splitlines()
    return {"text": text, "chars": len(text),
            "rules": [l[2:] if l.startswith("· ") else l for l in lines
                      if l and not l.startswith("…")]}


def _universe(root, scope: str | None, limit: int, query: str,
              meta: dict | None = None) -> tuple[list[tuple], int]:
    """候选宇宙：active + 未 superseded/archived + 圈过滤 →（按优先序的
    [(id, item)], 过滤后总数）。有 query 走 retrieve.search 的混合默认路径
    （与 eco search 同一条路，排序口径不另造；meta 回填通道/降级旗标——
    宿主拿到空注入必须能分辨索引落后还是真没有）；无 query 走目录排序
    （hits 降序 → 新近降序，catalog_payload 同款）。"""
    keep = []
    for it in root.items():
        if it.get("status") != "active":
            continue
        if it.get("fm", {}).get("fate") in ("superseded", "archived"):
            continue
        if scope and it.get("scope") not in (scope, "global", ""):
            continue
        keep.append(it)
    total = len(keep)
    by_id = {it["fm"].get("id") or it["name"]: it for it in keep}
    if query.strip():
        # 池深有界（pool=全库条数在 50k 库热路径上失控）：与 cmd_search 同口径
        # max(1, limit, _POOL_MIN)——FTS 通道拿这个池深，宇宙过滤与 [:limit]
        # 截断在下面照常做。
        hits = retrieve.search(keep, query, limit=max(1, limit, retrieve._POOL_MIN),
                               scope=scope, meta=meta)
        ranked = [h["id"] for h in hits if h["id"] in by_id]
    else:
        conn = root.connect_ro()
        try:
            stats = retrieve.hit_stats(conn) if conn is not None else {}
        finally:
            if conn is not None:
                conn.close()
        # 排序面取 catalog_rank（与 catalog_payload 同一条 _catalog_rows 单源，
        # 排序口径一字不差）：本面只要序不要行——排序键是 hits/时间，掩码只改
        # line 不改序，行文随后在披露段统一掩码（PII_INJECT_MASK 对本面无意义，
        # 2026-11-19 评审必改 7 的旗标口径随之收敛到真正出 wire 的披露段）。
        # 此前借 catalog_payload 取序，全量掩码+norm_text 成本白付一遍
        # （同批评审必改的破线主项）。
        ranked = [r for r in retrieve.catalog_rank(
            keep, scope=scope, stats=stats, limit=max(1, limit, total))
            if r in by_id]
    return [(i, by_id[i]) for i in ranked[:max(1, limit)]], total


def seal(payload: dict) -> dict:
    """前缀封存：一次组装的前缀段 hash 账（{key: hash}）。宿主把它带到下一次
    assemble(prefix_manifest=…)——V4 的"前缀 hash 稳定"由此变成机制：谁变了
    谁出前缀，前缀本身逐字节不动。回路出口：CLI `eco inject --prefix-manifest
    <json 串>`、serve 的 inject params 原生传 dict（cmd_inject 归一两种形态）。"""
    return {s["key"]: s["hash"]
            for s in (payload.get("prefix") or {}).get("segments", [])}


def assemble(root, scope: str | None = None, query: str = "",
             budget_tokens: int | None = None, session: str = "",
             limit: int = 0, prefix_manifest: dict | None = None,
             log_event: bool = True) -> dict:
    """注入两通道组装的唯一入口（V4 + ㉚ + ㉔ 的可执行化身）。

    - 前缀（常驻）：charter 段 + 目录段（入选者的 catalog 行，行格式与
      retrieve.render_catalog_text 一字不差）。`prefix_manifest` 给出时逐段
      核对封存 hash：不一致（内容中途变了）或未封存（新条目/新段）→ 该段降
      尾段并显式标注，前缀保持封存时的字节。
    - 尾段（按需，append-only）：标注行 → 升档披露段（abstract/overview/full）
      → 前缀降段。次序固定，同会话内只追加不重排。
    - accounting：常驻/按需分列（㉔ 总注入账），tiers 四档各出 items/chars/
      tokens（㉚ tier-accounting）；overhead = 渲染骨架 + charter + 标注行 +
      段前缀装饰这些不在四档披露内的注入字节。

    `budget_tokens=None` → 用 DEFAULT_BUDGET_TOKENS；≤0 = 关闭路由器（全量
    披露）。readonly 根照常出载荷、不落账。
    """
    if budget_tokens is None:
        budget_tokens = DEFAULT_BUDGET_TOKENS
    if scope is not None:
        scope = store.norm_scope(scope)
    _c_budget, c_limit = store.circle_budget(root.path, scope or "global")
    meta: dict = {}     # retrieve.search 的通道/降级旗标回填（degraded 洞评审修法）
    universe, total = _universe(root, scope, limit or c_limit, query or "", meta)
    try:
        full_cap = int(config.get(root.path, "LOAD_MAX_CHARS", config.LOAD_MAX_CHARS))
    except (TypeError, ValueError):
        full_cap = config.LOAD_MAX_CHARS
    cands: list[dict] = []
    masked: list[str] = []   # 命中注入面掩码的条目 id（accounting 透账，见 _account）
    # 注入面掩码网关（V7/⑯，M5-G1-1）：披露载荷出 wire 前掩码，FS 真相源逐字节
    # 不动（⑱ 任务记忆不受损）。掩码确定性纯函数 → 掩码后 hash 与未掩码同样
    # 稳定，V4 前缀封存不受影响；掩码发生在 tier_payload 之前——四档披露与目录
    # 行同一份掩码正文，不会出现"目录行掩了、正文没掩"的双源。charter 段不掩：
    # 法则行是运维配置不是记忆内容（机制边界在 pii docstring 写明）。
    mask_on = pii.inject_mask_enabled(root)
    for ident, it in universe:
        body = it["body"]
        if mask_on:
            body, _rules = pii.mask(body)
            if _rules:
                masked.append(ident)
        cands.append({"id": ident, "kind": it.get("type") or "semantic",
                      "tiers": {t: tier_payload(ident, t, body, full_cap)
                                for t in TIERS}})
    sel, dropped, over, _used = route(cands, budget_tokens)
    row_by_id = {c["id"]: c for c in cands}

    # ---- 前缀段：charter + 目录行（逐段内容寻址，受 manifest 核对）----
    # 前缀候选段先全部算出 hash，再按 manifest 决定去留：核对不一致（内容中途
    # 变了）或 manifest 里没有（新段）→ 记入 unstable，稍后降尾段——**先核对
    # 后拼接**，前缀里永远只有封存时见过的字节。
    ch = charter_text(root)
    ch_hash = paths.fingerprint("inject", ch["text"])[:16]
    prefix_segs: list[dict] = []
    unstable: list[str] = []
    if ch["text"]:
        if prefix_manifest is not None and prefix_manifest.get("charter") != ch_hash:
            unstable.append("charter")   # 配置中途变了 → charter 也出前缀（V4）
        else:
            prefix_segs.append({"key": "charter", "text": ch["text"],
                                "hash": ch_hash, "chars": ch["chars"],
                                "tokens": ch["chars"] // TOKEN_CHARS})
    for s in sel:
        if s["tier"] != "catalog":
            continue
        p = row_by_id[s["id"]]["tiers"]["catalog"]
        key = "cat:" + s["id"]
        if prefix_manifest is not None and prefix_manifest.get(key) != p["hash"]:
            unstable.append(key)
            continue
        prefix_segs.append({"key": key, "id": s["id"],
                            "kind": row_by_id[s["id"]]["kind"],
                            "text": p["text"], "hash": p["hash"],
                            "chars": p["chars"], "tokens": p["tokens"]})
    # 预算变更维度（V4 观测洞）：manifest 封存过的段本次升档离开前缀——既非
    # hash 不一致也非未封存，不进 unstable（那是"内容变了"的语义）；单独出旗
    # + 尾段标注：宿主以 seal→manifest 维护前缀缓存时，改预算导致的缓存全
    # miss 必须可观测，不许静默换前缀。
    left_prefix: list[str] = []
    if prefix_manifest is not None:
        for s in sel:
            key = "cat:" + s["id"]
            if s["tier"] != "catalog" and prefix_manifest.get(key) == \
                    row_by_id[s["id"]]["tiers"]["catalog"]["hash"]:
                left_prefix.append(key)
        # 复合场景：封存段本次升档**且**内容也变了——过不了上面 unstable 的
        # catalog 扫描（非 catalog 直接 continue），又进不了 left_prefix（要求
        # hash 相等），宿主的旧封存键会零旗标失配。在升档段上比对封存 hash
        # 记入 unstable（内容已变语义成立；新内容已在尾段 disc 段带新 hash，
        # 收尾对已升档的 unstable 键不重复物化 moved 段）。
        for s in sel:
            key = "cat:" + s["id"]
            if s["tier"] != "catalog" and key in prefix_manifest and \
                    prefix_manifest[key] != \
                    row_by_id[s["id"]]["tiers"]["catalog"]["hash"]:
                unstable.append(key)
    return _finish(root, scope, query, session, budget_tokens, row_by_id, total,
                   sel, dropped, over, prefix_segs, unstable, left_prefix,
                   meta, log_event, masked, mask_on)


def _finish(root, scope, query, session, budget_tokens, row_by_id, total, sel,
            dropped, over, prefix_segs, unstable, left_prefix, meta,
            log_event, masked=(), mask_on=True) -> dict:
    """组装收尾：目录块渲染、尾段次序与标注行、分账与落账。

    独立成函数只为让 assemble 主干读起来是"路由→分通道→分账"三步；
    输出形状全部由 tests/test_inject_tiers.py 钉住。尾段 hash 统一 =
    fingerprint("inject", 段全文)[:16]（段文本含 [tier·id] 装饰——凭据对象
    就是 wire 上的这段字节，与前缀段/标注行同一口径，不搞 payload/装饰二义）。
    """
    # ---- 前缀 wire 文本：charter 行 + 目录块（行格式复用 render_catalog_text
    # 的 "- id │ kind │ line"，与插件既有注入格式一字不差；头的条数只数封存
    # 段自身——库规模是未封存易变态，混进头里前缀字节就随新条目漂，见模块
    # docstring「目录块头不含库规模」；渲染骨架不属任何一档，进 overhead）----
    cat_segs = [s for s in prefix_segs if s["key"].startswith("cat:")]
    charter_segs = [s for s in prefix_segs if s["key"] == "charter"]
    block = ""
    if cat_segs:
        block = _render_dir_block(cat_segs)
    prefix_text = "\n".join([s["text"] for s in charter_segs]
                            + ([block] if block else []))

    # ---- 尾段（append-only 次序：标注行 → 升档披露 → 前缀降段）----
    notes: list[str] = []
    if dropped:
        shown = "、".join(dropped[:5]) + ("…" if len(dropped) > 5 else "")
        notes.append("（超预算：目录省略 %d 条 %s；本标注行计入注入账）"
                     % (len(dropped), shown))
    if unstable:
        notes.append("（前缀隔离：以下内容 hash 与前次封存不一致或未封存，"
                     "按 V4 移入尾段：%s）" % "、".join(unstable[:5]))
    if left_prefix:
        shown = "、".join(left_prefix[:5]) + ("…" if len(left_prefix) > 5 else "")
        notes.append("（预算变更：上次封存于前缀的 %s 本次升档离开前缀——"
                     "内容未变不属前缀隔离，前缀缓存按本轮 prefix.segments 重建）"
                     % shown)
    tail_segs: list[dict] = [{"key": "note:%d" % i, "text": n,
                              "hash": paths.fingerprint("inject", n)[:16],
                              "chars": len(n), "tokens": len(n) // TOKEN_CHARS,
                              "why": "annotation"}
                             for i, n in enumerate(notes)]
    for s in sel:
        if s["tier"] == "catalog":
            continue
        p = row_by_id[s["id"]]["tiers"][s["tier"]]
        text = "[%s·%s] %s" % (s["tier"], s["id"], p["text"])
        tail_segs.append({"key": "disc:" + s["id"], "id": s["id"],
                          "tier": s["tier"], "text": text,
                          "hash": paths.fingerprint("inject", text)[:16],
                          "chars": p["chars"],
                          "tokens": p["tokens"], "why": "promotion"})
    promoted_ids = {s["id"] for s in sel if s["tier"] != "catalog"}
    for key in unstable:
        if key == "charter":
            ch = charter_text(root)
            text = "[charter] %s" % ch["text"]
            tail_segs.append({"key": "moved:charter", "tier": "charter",
                              "text": text,
                              "hash": paths.fingerprint("inject", text)[:16],
                              "chars": ch["chars"],
                              "tokens": ch["chars"] // TOKEN_CHARS,
                              "why": "unstable"})
            continue
        if key[4:] in promoted_ids:
            # 升档段的变动内容已在尾段 disc 段（新内容+新 hash）——unstable
            # 旗保留（宿主旧封存键失配可见），moved 段不再重复物化
            continue
        ident = key[4:]
        p = row_by_id[ident]["tiers"]["catalog"]
        text = "[catalog·%s] %s" % (ident, p["text"])
        tail_segs.append({"key": "moved:" + key, "id": ident,
                          "tier": "catalog", "text": text,
                          "hash": paths.fingerprint("inject", text)[:16],
                          "chars": p["chars"],
                          "tokens": p["tokens"], "why": "unstable"})
    tail_text = "\n".join(s["text"] for s in tail_segs)
    return _account(root, scope, query, session, budget_tokens, sel, dropped,
                    over, total, prefix_segs, prefix_text, tail_segs,
                    tail_text, unstable, left_prefix, meta, log_event,
                    masked, mask_on)


def _render_dir_block(cat_segs: list[dict]) -> str:
    """目录段 → 前缀 wire 文本。行格式与 retrieve.render_catalog_text 逐字同款
    （"- id │ kind │ line"，kind 左对齐 8 列截断）；头里的条数 = 封存段数——
    库规模（total）不进头，理由见模块 docstring「目录块头不含库规模」。"""
    lines = []
    for s in cat_segs:
        kind = str(s.get("kind") or "semantic")[:8].ljust(8, " ")
        lines.append("- %s │ %s │ %s" % (s["id"], kind,
                                         paths.norm_text(s["text"])))
    head = "记忆目录（共 %d 条；正文用 memory_load(id) 取）" % len(cat_segs)
    return "\n".join([head] + lines)


def _account(root, scope, query, session, budget_tokens, sel, dropped, over,
             total, prefix_segs, prefix_text, tail_segs, tail_text,
             unstable, left_prefix, meta, log_event, masked=(),
             mask_on=True) -> dict:
    """分账与落账：resident/on_demand 分列（㉔）、四档 tokens（㉚）、inject_event。

    tier_tokens 只计四档披露的**内容字节**；wire 总账（resident+on_demand）里
    多出来的渲染骨架/charter/标注行/段前缀装饰全部落 overhead——总账一分不藏。
    catalog 档的行既可能在前缀（常态）也可能在尾段（V4 降段）——分账按内容档位，
    不按通道；通道归属看 segments[].key 前缀（cat:/disc:/moved:/note:）。
    """
    resident = len(prefix_text) // TOKEN_CHARS
    on_demand = len(tail_text) // TOKEN_CHARS
    tiers: dict = {}
    for t in TIERS:
        if t == "catalog":
            rows = ([s for s in prefix_segs if s["key"].startswith("cat:")]
                    + [s for s in tail_segs if s.get("tier") == "catalog"])
        else:
            rows = [s for s in tail_segs if s.get("tier") == t]
        tiers[t] = {"items": len(rows),
                    "chars": sum(s["chars"] for s in rows),
                    "tokens": sum(s["tokens"] for s in rows)}
    tier_tokens = sum(tiers[t]["tokens"] for t in TIERS)
    total_tokens = resident + on_demand
    out = {
        "ok": True, "schema": 1, "source": "inject",
        "scope": scope or "global", "query": query, "session": session,
        "count": len(sel), "total": total,
        "prefix": {"text": prefix_text, "chars": len(prefix_text),
                   "tokens": resident,
                   "hash": paths.fingerprint("inject-prefix", *[
                       s["hash"] for s in prefix_segs])[:16],
                   "segments": [{k: s[k] for k in
                                 ("key", "id", "text", "hash", "chars", "tokens")
                                 if k in s} for s in prefix_segs],
                   "unstable": unstable},
        "tail": {"text": tail_text, "chars": len(tail_text),
                 "tokens": on_demand,
                 "segments": [{k: s[k] for k in
                               ("key", "id", "tier", "text", "hash", "chars",
                                "tokens", "why") if k in s} for s in tail_segs]},
        "tiers": tiers,
        "accounting": {"budget_tokens": budget_tokens if budget_tokens > 0 else 0,
                       "resident_tokens": resident,
                       "on_demand_tokens": on_demand,
                       "total_tokens": total_tokens,
                       "tier_tokens": tier_tokens,
                       "overhead_tokens": total_tokens - tier_tokens,
                       "resident_target": RESIDENT_TARGET_TOKENS,
                       "resident_over_target": resident > RESIDENT_TARGET_TOKENS,
                       "over_budget": over,
                       "omitted": dropped,
                       # 降级旗标透传：--query 走混合检索时，FTS 通道不可用/
                       # 大库零命中的 degraded/reason 原样出账——与 eco search
                       # 输出面同一条旗（cmd_search 同样直传 meta 透账，不读
                       # 模块级 LAST_SEARCH），宿主拿到空注入能分辨索引
                       # 落后还是真空，不再静默 fail-open。
                       **({"degraded": True, "reason": meta.get("reason", "")}
                          if meta.get("degraded") else {}),
                       **({"note": "超预算 %d 条被省略（见 tail 标注行）" % len(dropped)}
                          if over else {}),
                       # 预算变更旗：封存段升档离前缀（内容未变、非 unstable），
                       # 宿主的前缀缓存按本轮 prefix.segments 重建（见 assemble）
                       **({"prefix_left": left_prefix} if left_prefix else {}),
                       # PII 注入面透账（V7/⑯）：pii_masked = 命中掩码的条目 id
                       # （FS 真相源未动，被掩的只是 wire 载荷）；pii_mask=off 只
                       # 在显式配置关闭时出现（默认开，构造上不存在"默认关"）。
                       **({"pii_masked": list(masked)} if masked else {}),
                       **({"pii_mask": "off"} if not mask_on else {})},
    }
    if log_event and not getattr(root, "readonly", False):
        # 落账边界（评审必改 S_eff=88 如实登记，行为不改——方向安全）：
        # inject_event 落账失败（sqlite3.OperationalError：locked/磁盘满等）
        # 异常**向上穿透**，令整次注入作废——已组装好的披露载荷一并丢弃，
        # 且失败无「注入成功但未落账」的降级旗标可辨。调用方视角：cli 的
        # traceback / serve 的 `except Exception` → "internal" 形状（sqlite3.Error
        # 不是 OSError，进不了 io-error 分支）——而账本锁/磁盘类失败本质是
        # **可重试的 io**，宿主按 internal 当 bug 处理就归错了类。要改（吞错
        # 降级出账 / 归 io-error）是行为变更，先过裁决再动；当前契约 = 落账
        # 失败 = 注入未发生，宁可宿主重试整次。
        from . import ledger
        conn = root.connect()
        try:
            if not mask_on:
                # 关闭留账（V7）：掩码被 eco.toml 显式关闭时，每次真注入落一笔
                # sys 账——关闭态不静默，审计面可查。**尽力而为**：老库 CHECK
                # 世代冻结不含 pii.mask-off（handoff 同款边界，ledger.ACTIONS
                # 注记），IntegrityError 吸收不外抛——注入绝不因审计行炸掉，
                # 关闭态仍由 accounting.pii_mask 旗标兜底可见（新库硬保证，
                # 老库 accounting 兜底：tests/test_pii_planes.py I2 两用例钉住）。
                try:
                    ledger.event(conn, "pii.mask-off", "inject",
                                 "PII_INJECT_MASK=false（eco.toml 显式配置）")
                except sqlite3.Error:
                    pass
            ledger.log(conn, "inject_event", {
                "ts": paths.now(), "session": session, "source": "eco-inject",
                "form": "inject", "items": len(sel),
                "chars": len(prefix_text) + len(tail_text),
                "tokens": total_tokens,
                "ids": ",".join(s["id"] for s in sel)[:500]})
            conn.commit()
        finally:
            conn.close()
    return out
