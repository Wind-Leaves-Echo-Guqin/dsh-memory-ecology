"""distill_md —— abstract/overview 的睡眠派生（M3-G1-3）。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §4㉚ 机制行「abstract/overview=睡眠引擎
派生（hash 稳定才发布）；两通道组装」+ 上限表 ㉚ 行（判据 `evals/tier-accounting`
+前缀测试：曲线入库；prefix 逐字节相等）。本模块是**四档披露的派生源**：

  - catalog 档 = 目录自身（retrieve.catalog_payload，无派生面）；full 档 = 正文
    自身（LOAD_MAX_CHARS 截断，无派生面）——需要「派生」的只有 abstract/overview
    两档，TIERS 只含这两档，别把目录和正文也当派生物。
  - 派生算子**单源复用 inject.tier_payload**（不另写第二套切句/装帽）：发布出去
    的 text/hash 与两通道组装当席派生的逐字节同值——后继把 inject 的取数源从
    当席派生换成本模块发布物时，逐字节与逐 hash 都不动，tier-accounting 曲线
    不会因换源而漂（tests/test_tier_accounting.py 曲线复验钉住）。

两道门（蓝图机制行的可执行化身，都 fail-closed）：
  1. **hash 稳定门**：同一条目同一档派生两遍，text/hash 不一致 → 派生不稳定，
     该条目两档都不发布（留 unstable 旗）。当前派生是确定性纯函数，此门由构造
     恒过——它在场是为派生面将来换血（门③ LLM 摘要等）时，「不稳不出盘」仍是
     机制而不是纪律（inject.py：「M3 睡眠引擎接手后派生物仍过同一道 hash 封存
     门」）。
  2. **发布门（内容寻址）**：派生 hash 与已发布文件里的一致 → **不发布**（不写
     盘，文件一个字节都不动）；不一致或无发布物 → 原子写（paths.write_atomic）。
     发布文件不带时间戳——同内容两次发布逐字节相等，「内容变更前 hash 不变→
     不发布」由此从口径变成文件系统里可断言的事实。

边界（如实）：
  - **不落账**：ledger_events 的 action 枚举（ledger.ACTIONS）只认登记过的
    kind，新增 kind 必须显式扩枚举——不在本项文件清单里。发布物本身是内容
    寻址的（无时间戳即无易变态），「门收尾调用 + 枚举扩项」的落账接线属后继项
    （rel.py / sea.py 的「先原语后接线」同节奏）。
  - **不接线**：inject 组装的当席派生原语义零变化（发布物缺席时组装侧 fail-open
    回 inject.tier_payload——本模块是可选派生源，不是组装的依赖）；CLI / 门
    收尾的调用点属后继项。impact.rematerialize 不认识 .eco/tiers/（编辑后的
    陈旧发布物由发布门 hash 核对兜底，下轮睡眠即翻新），接线属后继项。
  - **不删文件**：条目出宇宙后的孤儿发布物只 report（stale）不 unlink——物理
    删除是红线，孤儿处置（移 archive 树等）留后继项裁决。
  - 条目宇宙 = inject._universe 的 keep 谓词同款（active ∧ fate 未被取代/归档；
    海条目 status=sea 非 active，自然不进）。空正文的文件 load_detail 跳过，
    本模块看不见它们（披露载荷允许为空的形态由组装侧负责，到这里为止不存在）。

受影响：无——纯新增原语（.eco/tiers/ 新派生视图目录树），既有读写路径零变化。
"""
from __future__ import annotations

import json
from pathlib import Path

from . import inject, paths

SCHEMA = 1                        # 发布物文件 schema（与 inject 载荷 schema 同代）
# 睡眠派生只造这两档（四档披露 ㉚ 的中间两档；首尾两档无派生面，见模块 docstring）
TIERS = ("abstract", "overview")


def tiers_dir(root) -> Path:
    """发布物目录：`.eco/tiers/<条目名>.json`——与 .eco/catalog 同类的派生视图
    （可整目录删除重建，不是第二真相源；派生真相源=detail 正文+inject 算子）。"""
    return Path(root.path) / ".eco" / "tiers"


def _read_published(dir_path: Path, name: str) -> dict | None:
    """读单条发布物；缺失/损坏一律 None（fail-open——发布物缺席不制造错误，
    组装侧本来就有当席派生兜底）。损坏视同未发布：下一轮睡眠重发即自愈
    （发布门按 hash 判等，坏文件对不上新 hash 就重写）。"""
    try:
        d = json.loads(paths.read_text(dir_path / (name + ".json")) or "")
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict) or not isinstance(d.get("tiers"), dict):
        return None
    return d


def load(root, ident: str) -> dict | None:
    """读已发布的派生档：ident（fm.id 或条目名）→ {tier: payload}。

    条目不在 / 发布物缺席 / 损坏 → None——调用方退回当席派生（inject 组装的
    既有语义），绝不返回半截结构。身份走 root.item 的双查（id 优先、落到
    条目名）；文件按条目名寻址（名字来自 detail 目录清单，天然不含路径分隔符）。
    """
    it = root.item(ident)
    if it is None:
        return None
    d = _read_published(tiers_dir(root), it["name"])
    return d["tiers"] if d else None


def _derive_stable(ident: str, tier: str, body: str) -> dict | None:
    """单条单档派生 + hash 稳定门：派生两遍，text/hash 恒一才交出 payload
    （不一致 → None，调用方 fail-closed）。见模块 docstring 门 1。"""
    p1 = inject.tier_payload(ident, tier, body)
    p2 = inject.tier_payload(ident, tier, body)
    if p1["text"] != p2["text"] or p1["hash"] != p2["hash"]:
        return None
    return p1


def _in_universe(it: dict) -> bool:
    """条目宇宙过滤：与 inject._universe 的 keep 谓词同一组检查（active ∧
    fate 未被取代/归档）。口径不在本模块另立——宇宙不同，曲线就对不上账。"""
    if it.get("status") != "active":
        return False
    return it.get("fm", {}).get("fate") not in ("superseded", "archived")


def run(root) -> dict:
    """睡眠派生一遍：全宇宙条目的 abstract/overview 派生 → 两道门 → 发布。

    返回 tier-accounting 取数面：
      - published / unchanged / unstable / stale 是**本轮动作账**（发布了谁、
        hash 未变没发布的有多少、不稳跳过的是谁、孤儿发布物名单）；
      - tiers[t] = {items, chars, tokens} 计的是**当前稳定派生状态**——发布门
        只决定写不写盘，不改变派生结果，故未发布（unchanged）条目照常计入，
        曲线复验从本报告与 load() 取数即可，不必重算派生。

    readonly 根：不出盘（ok=False + readonly 旗），报告其余字段空——睡眠派生
    是写面，只读降级时无事可做，但返回形状保持同构（调用方不用分叉判型）。
    """
    if getattr(root, "readonly", False):
        return {"ok": False, "schema": SCHEMA, "source": "distill-md",
                "readonly": True, "reason": root.reason, "scanned": 0,
                "published": [], "unchanged": 0, "unstable": [],
                "stale": [], "tiers": {}}
    d = tiers_dir(root)
    seen: set[str] = set()
    rep = {"ok": True, "schema": SCHEMA, "source": "distill-md",
           "readonly": False, "scanned": 0, "published": [],
           "unchanged": 0, "unstable": [], "stale": [],
           "tiers": {t: {"items": 0, "chars": 0, "tokens": 0} for t in TIERS}}
    for it in root.items():
        if not _in_universe(it):
            continue
        rep["scanned"] += 1
        name = it["name"]
        ident = it["fm"].get("id") or name    # 披露身份：与 inject._universe 同款
        seen.add(name)
        payloads: dict = {}
        for t in TIERS:
            p = _derive_stable(ident, t, it["body"])
            if p is None:
                payloads = {}
                break
            payloads[t] = p
        if not payloads:
            # fail-closed：一档不稳，整条不发布（半新半旧的披露面比旧的全套更糟）
            rep["unstable"].append(ident)
            continue
        stored = _read_published(d, name)
        if stored and all((stored["tiers"].get(t) or {}).get("hash")
                          == payloads[t]["hash"] for t in TIERS):
            rep["unchanged"] += 1             # hash 不变 → 不发布（发布门）
        else:
            # 发布物不带时间戳：内容寻址，同内容重发逐字节相等（模块 docstring 门 2）
            paths.write_atomic(d / (name + ".json"), json.dumps(
                {"schema": SCHEMA, "source": "distill-md", "id": ident,
                 "name": name, "tiers": payloads},
                ensure_ascii=False, indent=2, sort_keys=True))
            rep["published"].append(ident)
        for t, p in payloads.items():
            acc = rep["tiers"][t]
            acc["items"] += 1
            acc["chars"] += p["chars"]
            acc["tokens"] += p["tokens"]
    # 孤儿发布物：条目已出宇宙（被取代/归档/删除/不稳跳过不在其列——seen 含它，
    # 旧发布物保留）。只报告不删除（红线），处置留后继项裁决。
    if d.is_dir():
        known = {n + ".json" for n in seen}
        rep["stale"] = sorted(p.name for p in d.glob("*.json")
                              if p.name not in known)
    return rep
