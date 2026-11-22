"""bundle —— eco-bundle 全库导出/再导入（可携带控制 · 蓝图 ⑳ / 合规 C7）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4⑳ 目标行（「eco-bundle 开放格式
（manifest+content+graph+ledger 增量+sha256，secrets 置 null）」——本模块即该
格式行的落点）+ 机制行（「bundle 打包器复用 pack manifest 三边界；导入走门①
（provenance=import）」）；合规自证包 §1 C7 行 / §2 证明口径（导出/再导入
roundtrip）。

验收口径（上限表·⑳ 判据「无损；secrets null；向后一版导入器绿」↔ 本批承证面）：
  · **roundtrip 无损（本仓库自举）**——tests/test_bundle.py headline 组以本仓
    真实语料承证，不走合成替身顶数：bootstrap.collect(本仓)（docs 缺席如实账
    + git log 真实 commit 语料，㊵ 同款摄取面）→ bootstrap.ingest → 门① →
    export → 再导入（门① 入口）→ 内容/账行/图面三级逐字对拍 + 门① 闭环账平；
  · **secrets null 断言**——manifest.secrets 恒为 null，包内零密钥零密文
    （fixture 组与自举组双侧钉死，T6 vault 交叉面兑现「不只是声明」）；
  · 「向后一版导入器绿」（semver 演进契约）落 M6-G2-3 importers.py 版本闸
    +委托导入——不在本批文件清单，如实登记不假装。

开放格式（不依赖本库私有形态——没有 sqlite dump、没有 pickle、没有密文）：
    <bundle>/
      manifest.json   {schema_version, kind: "eco-bundle", id, version,
                       provenance, exported_at, counts, ledger:
                       {since_rowid, max_rowid, rows}, entries:
                       [{path, sha256, kind}], exclusions, secrets: null}
      content/detail/<name>.md       L2 条目逐字节原文（fm 是明文 md，非私有形）
      content/l1/MEMORY.md|USER.md   L1 蒸馏面原文
      content/pending/<scope>/<名>   未消费候选原文（.done/.rejected/archive
                                     已消费形态不携出——内容由 detail 承载）
      content/ledger/events.jsonl    ledger_events 八列+rowid 逐行 JSON（C4
                                     链值随根，携出追溯面；再导入**不并外链**
                                     ——本地链从本地 genesis 起链）。增量口径：
                                     只携 rowid>since_rowid 的账行，max_rowid
                                     是导出时账本尖（下次增量的续传水位）
      content/graph/edges.graphml    rel 表开放形快照（GraphML：节点=边端点，
                                     边五数据列 kind/ts/valid_at/invalid_at/
                                     evidence=rel 除端点外全量；手工三类边的
                                     唯一携出形态——它们无账行可 replay）

schema 演进（评审必改登记）：MANIFEST_SCHEMA 2 = 1 + additive 扩形（
manifest.ledger 水位块、entries[].kind="graph"）——同 schema 代内格式只增
不改（additive-only 政策）；本代导出写 2、读面兼容 1/2（上一代导出可读，
联邦同训线新旧实例互操作）。旧实例（只认 1）对新导出以 schema_version 信
号明确拒载——格式扩形必须带版本信号：schema 仍=1 时旧校验器只报 kind 非
法，与 importers 版本闸「同训线 patch 不改格式」自述矛盾，联邦互操作无
信号可分辨。

三边界（复用 packs.validate_pack 同款，蓝图⑳机制行的"复用"就是这个）：
  1. 来源边界：kind/schema_version/provenance 必须在场且合法——无来源的包不载；
  2. 内容哈希：每 entry sha256 对拍实文件，不符即整体拒（宁可拒载不可半载）；
  3. 路径越界：绝对形态/`..` 段/越出 content/ 一律拒（复用 packs 的越界判定）。

导入面纪律（与 packs._integrate_pack 同构）：
  · 只走门①：bundle 内容投成候选行（`- [type] [bundle:<id>/<rel>] 正文`）写入
    `pending/bundle-<scope>/`，由门① 消费——**不直写 detail/L1**（直写=绕门，
    破坏四道门治理内核）；
  · 注入模式零容忍：命中 packs.SUSPICIOUS 的 entry 整体跳过（mount 给免责
    前缀、integrate 直接拒的同一理由——bundle 是外来输入，同一条不受信内容
    不许走两条安全等级）;
  · provenance 标记随行（BUNDLE_MARK，PACK_MARK 同款机制），scope 目录按
    `bundle-<id>` 与本库原生候选天然分栏；
  · l1 entry 导入时跳过（如实计数）：L1 是门② 维护的蒸馏面，重投会与 detail
    候选经门①② 双计同一内容——L1 由 detail 候选经门重建，携出/携入不对称是
    设计而非缺失（manifest exclusions 同文）；
  · graph entry 同 ledger 不投（如实计数）：rel 是账本派生面（有账行的两类边
    在导入根由本地账行 replay 重建）；手工三类边虽只有 graphml 携出，但边端点
    是**他根的条目 id**，门① 消费后本根 id 对不上——并图即挂空边。graphml 是
    溯源/同步面的开放形（双克隆同 id 场景可对账），不是导入通道；
  · 导入不写 ledger_events：sys ACTIONS 枚举无 bundle kind，CHECK 世代冻结
    （老库 INSERT 即 IntegrityError，watermark 表 docstring 同款边界登记）——
    provenance 由候选行标记承载（pack integrate 同款），本地哈希链不并外链。

M6-G2-2 边界（如实登记，不假装全量）：⑳ 目标行的图面（graphml）与 ledger 增量
随本批落地；.af/MEMORY.md/CLAUDE.md 导入器与 semver+上一 MINOR 导入器是 M6-G2-3
（importers.py），不在本批文件清单。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from . import __version__, paths, store
from . import packs   # 复用面：sha256_file / SUSPICIOUS / 越界判定（⑳机制行）

# schema 演进（评审必改）：2 = 1 + additive 扩形（manifest.ledger 水位块、
# entries[].kind="graph"）。本代导出写 2，读面兼容 1/2（上一代导出可读——
# 联邦同训线新旧实例互操作，additive-only 政策：同 schema 代内格式只增不
# 改，见模块 docstring「schema 演进」）；旧实例（只认 1）对新导出以
# schema_version 信号明确拒载——格式扩形必须带版本信号，否则旧校验器只报
# kind 非法、与 importers 版本闸「同训线 patch 不改格式」自述矛盾。
MANIFEST_SCHEMA = 2
BUNDLE_KIND = "eco-bundle"
ENTRY_KINDS = ("detail", "pending", "l1", "ledger", "graph")
GRAPHML_NS = "http://graphml.graphdrawing.org/xmlns"
# graphml 边数据列 = rel 表除端点外的全量（顺序即 d0..d4，无损对拍判据的列序）
_GRAPHML_EDGE_KEYS = ("kind", "ts", "valid_at", "invalid_at", "evidence")
# provenance 随行标记（packs.PACK_MARK 同款机制）：候选正文里带
# [bundle:<id>/<rel>]，消费后进 detail 的读者与门① 判重都能看见来源。
BUNDLE_MARK = "[bundle:%s/%s]"
IMPORT_DIR_PREFIX = "bundle-"

# manifest.id 形状闸（packs.validate_pack id 契约同款字符集）：id 进候选行
# provenance 标（BUNDLE_MARK）与 scope 目录（IMPORT_DIR_PREFIX + id）——只
# 查非空时携带 \n 即拆行注入独立候选（携伪造 [bootstrap:…] 标洗白，评审必
# 改探针实锤）。validate_bundle 与 importers 版本闸共用 id_shape_error 单源。
ID_RE = re.compile(r"[A-Za-z0-9._-]{2,64}")

_EXCLUSIONS = (
    {"surface": "memories/quarantine/", "why":
        "C2 拒收面：高危凭据原文不外携——可携带权不覆盖被拒收内容（合规矩阵 C2 语义）"},
    {"surface": "memories/pending 已消费形态（.done/.rejected/archive/）", "why":
        "内容已由 detail 承载，重复携带=双份真相"},
    {"surface": ".eco/vault.key 与 keyring per-item 密钥", "why":
        "secrets 置 null（蓝图⑳）：密钥不随包走，C5 销钥语义不因导出破坏"},
    {"surface": ".eco/registry.json 与 .eco/acl.json", "why":
        "根本地治理面（租户归因/ACL）：导入根用自己的授权配置，外来 ACL 不随包生效"},
    {"surface": ".eco/catalog/ 与 .eco/costs.json", "why": "派生物化视图，可重建"},
    {"surface": "rel 表（sqlite 二进制）", "why":
        "图面以 content/graph/edges.graphml 开放形随包（⑳ M6 批）；再导入不并图"
        "——本地 rel 由本地账行 replay 重建（有账行两类），手工三类边仅随包可溯"},
    {"surface": "eco.db", "why":
        "私有二进制形态；账本以 content/ledger/events.jsonl 开放形承载（再导入不并外链）"},
)


def _root_path(root) -> Path:
    """root 接受数据根路径或 Root 对象（备份/管线同款双收口径）。"""
    return Path(getattr(root, "path", root))


def _bundle_rel(kind: str, rel: str) -> str:
    return "content/%s/%s" % (kind, rel)


def _graphml(edges: list[dict], nodes: list[str]) -> str:
    """rel 行集 → GraphML 文本（开放形，纯字符串拼装：列集固定、输出字节确定）。

    节点=边端点去重排序；边五数据列（_GRAPHML_EDGE_KEYS）= rel 除端点外全量，
    无损判据=「graphml 逐行对拍 rel 表」（tests/test_bundle.py 图面组）。evidence
    存账行原文（人写 reason），escape/quoteattr 防 XML 特殊字符注入结构；
    \\r 以字符引用 &#13; 携出——XML 1.0 行尾归一会把裸 \\r\\n 折成 \\n（解析器
    消费实体外的行尾），字符引用不归一，evidence 字节才能逐位对拍回来。
    """
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<graphml xmlns="%s">' % GRAPHML_NS]
    for i, name in enumerate(_GRAPHML_EDGE_KEYS):
        lines.append('  <key id="d%d" for="edge" attr.name="%s" attr.type="string"/>'
                     % (i, name))
    lines.append('  <graph edgedefault="directed">')
    for nid in nodes:
        lines.append('    <node id=%s/>' % quoteattr(nid))
    for e in edges:
        lines.append('    <edge source=%s target=%s>'
                     % (quoteattr(e["src"]), quoteattr(e["dst"])))
        for i, name in enumerate(_GRAPHML_EDGE_KEYS):
            lines.append('      <data key="d%d">%s</data>'
                         % (i, escape(e[name], {"\r": "&#13;"})))
        lines.append('    </edge>')
    lines.append('  </graph>')
    lines.append('</graphml>')
    return "\n".join(lines) + "\n"


# ── 导出 ─────────────────────────────────────────────────────────────

def export_bundle(root, out_dir, ledger_since=None) -> dict:
    """全库导出到开放格式 bundle。只读本库、只写 out_dir（新空目录，不覆盖）。
    中途 IO 失败 → {ok:False, error:"export-io-failed"} + 半包清理
    （discard_partial_export 只碰本次自产物，重跑幂等——评审必改：曾滞留
    撕裂目录让重跑撞 out-not-empty 需人手清）。

    `ledger_since`：账本增量水位——只携 rowid **严格大于**该值的账行（None/0
    =全量）。回执与 manifest.ledger 块都带 {since_rowid, max_rowid, rows}：
    max_rowid 是导出时账本尖（零新行也不回退），调用方把它存下来作下一次
    增量导出的续传水位（双克隆同步的记账口径）。内容面不做增量——detail/
    pending 快照全携（候选重投走门① 判重，幂等无害），增量只在账面。

    读面全走 store.md_read（vault 根透明解密——「密文落盘明文进内存」的同款
    挂点；C5 已销钥条目读不了 → skipped 照录，数学上不可解的内容不出包，两
    控制行交叉处如实）。损坏条目照原字节携出并进 warnings（损坏随文件走，
    导入侧再拦）；unreadable（错误密钥/占用）跳过并照录 why（H2 可见口径）。
    """
    rp = _root_path(root)
    out = Path(out_dir)
    # 不覆盖：目标已在且非空（或是文件）即拒——导出是携出，绝不踩既有数据。
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        return {"ok": False, "error": "out-not-empty", "out": str(out)}
    out_pre_existing = out.exists()   # 失败清理边界：既有空目录保目录不删
    created: list[Path] = []          # 本次自产物清单（评审必改：失败清理面）
    try:
        mid, entries, skipped, warnings, counts, ledger_block = \
            _export_collect(rp, out, created, ledger_since)
        if not entries:
            return {"ok": False, "error": "empty-root", "out": str(out),
                    "why": "全库空（无 detail/L1/pending/账本）：空包的全绿是假绿，不导出"}
        manifest = {
            "schema_version": MANIFEST_SCHEMA,
            "kind": BUNDLE_KIND,
            "id": mid,
            "version": __version__,
            "provenance": "eco-bundle export (memory_ecology %s, root %s)" % (__version__, mid),
            "exported_at": paths.now(),
            "counts": counts,
            "ledger": dict(ledger_block),
            "entries": entries,
            "exclusions": [dict(e) for e in _EXCLUSIONS],
            "secrets": None,
        }
        mf = out / "manifest.json"
        paths.write_atomic(mf, json.dumps(manifest, ensure_ascii=False,
                                          indent=2) + "\n")
        created.append(mf)
    except OSError as exc:
        # 中途 IO 失败 → 清理本次自产物（评审必改：半包目录曾让重跑撞
        # out-not-empty 需人手清——失败即净态，重跑幂等；manifest 最后写
        # 的次序不变，撕裂态不再滞留盘面）。只碰自产清单与空目录，绝不
        # 触碰 memories 活树（红线 1）——这里只有导出沙盒目录。
        discard_partial_export(out, created, out_pre_existing)
        return {"ok": False, "error": "export-io-failed", "out": str(out),
                "why": "导出中途 IO 失败（%s）——半包已清理，重跑即净态"
                       % str(exc)[:80]}
    return {"ok": True, "out": str(out), "id": mid, "manifest": manifest,
            "counts": counts, "ledger": dict(ledger_block),
            "skipped": skipped, "warnings": warnings}


def discard_partial_export(out, created, out_pre_existing: bool) -> None:
    """导出中途 IO 失败 → 清理本次自产物（bundle.export_bundle 与
    bootstrap.export_team_pack 共用单源）。只删 created 清单里的文件 +
    收敛其下变空的目录（rmdir 只对空目录成功，非空即跳过——误伤面为零：
    调用方前检已保证 out 起始为空/不存在）；out 非既有（本次新建）则整
    目录一并收走。绝不触碰 memories 活树（红线 1）——这里只有导出沙盒。"""
    for f in created:
        try:
            f.unlink()
        except OSError:
            pass   # 清理是尽力而为：失败残留如实留在盘面（可见、不冒充净态）
    try:
        dirs = sorted((p for p in out.rglob("*") if p.is_dir()),
                      key=lambda p: len(p.parts), reverse=True)
        for d in dirs:
            try:
                d.rmdir()
            except OSError:
                pass
    except OSError:
        pass
    if not out_pre_existing:
        try:
            out.rmdir()
        except OSError:
            pass


def _export_collect(rp: Path, out: Path, created: list, ledger_since) -> tuple:
    """导出收集面（export_bundle 的主体，OSError 向上冒由包装层回执化+
    清理——评审必改：曾半包目录滞留）。返回 (mid, entries, skipped,
    warnings, counts, ledger_block)。"""
    meta = {}
    if (rp / ".eco" / "root.json").is_file():
        try:
            meta = json.loads(paths.read_text(rp / ".eco" / "root.json") or "{}")
        except (ValueError, TypeError):
            meta = {}
    mid = str(meta.get("root_id") or "").strip() or "unclaimed"

    entries: list = []
    skipped: list = []
    warnings: list = []
    counts = {"detail": 0, "pending": 0, "l1": 0, "ledger_events": 0,
              "graph_edges": 0}

    def put(kind: str, rel: str, text: str) -> None:
        dest = out / _bundle_rel(kind, rel)
        paths.write_atomic(dest, text)
        created.append(dest)
        entries.append({"path": _bundle_rel(kind, rel),
                        "sha256": packs.sha256_file(dest), "kind": kind})

    d = rp / "memories" / "detail"
    if d.is_dir():
        for f in sorted(d.glob("*.md")):
            try:
                text = store.md_read(rp, f, strict=True)
            except OSError as exc:
                skipped.append({"path": f.name, "why": "读不了：%s" % str(exc)[:80]})
                continue
            why = store.damage_reason(text)
            if why:
                warnings.append("detail 损坏条目随包携出（%s：%s）" % (f.name, why))
            put("detail", f.name, text)
            counts["detail"] += 1

    for name in ("MEMORY.md", "USER.md"):
        f = rp / "memories" / name
        if f.is_file():
            try:
                put("l1", name, store.md_read(rp, f, strict=True))
                counts["l1"] += 1
            except OSError as exc:
                skipped.append({"path": name, "why": "读不了：%s" % str(exc)[:80]})

    pend = rp / "memories" / "pending"
    if pend.is_dir():
        for f in sorted(pend.rglob("*.md")):
            rel = f.relative_to(pend)
            if "archive" in rel.parts or not store.is_pending_active(f.name):
                continue   # 已消费形态：内容由 detail 承载（exclusions 同文）
            try:
                text = store.md_read(rp, f, strict=True)
            except OSError as exc:
                skipped.append({"path": rel.as_posix(),
                                "why": "读不了：%s" % str(exc)[:80]})
                continue
            put("pending", rel.as_posix(), text)
            counts["pending"] += 1

    db = rp / "eco.db"
    since = int(ledger_since or 0)
    ledger_block = {"since_rowid": since, "max_rowid": 0, "rows": 0}
    if db.is_file():
        from . import ledger   # 惰性（仓库惯例）：sqlite3 不进快路径 import 面
        rel_present = False
        try:
            conn = ledger.open_ro(db)
            rows: list = []
            tip = 0
            rel_rows: list = []
            if conn is not None:
                try:
                    rows = conn.execute(
                        "SELECT rowid, ts, gate, action, target, subject_id,"
                        " note, evidence, chain FROM ledger_events"
                        " WHERE rowid > ? ORDER BY rowid", (since,)).fetchall()
                    tip = int(conn.execute(
                        "SELECT max(rowid) FROM ledger_events").fetchone()[0] or 0)
                    # 图面只在 rel 表在场时携（pre-rel 老库无此表=正常态，不硬造
                    # 空图）；排序与 rel.fingerprint 同口径（kind,src,dst,ts）。
                    rel_present = conn.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table'"
                        " AND name='rel'").fetchone() is not None
                    if rel_present:
                        rel_rows = conn.execute(
                            "SELECT kind, src, dst, ts, valid_at, invalid_at,"
                            " evidence FROM rel ORDER BY kind, src, dst, ts"
                        ).fetchall()
                finally:
                    conn.close()
        except Exception as e:  # noqa: BLE001 - 账本/图面打不开是携出面缺口，不是炸点
            warnings.append("ledger/rel 携出失败（%s）——bundle 不含账本/图面" % str(e)[:80])
        else:
            ledger_block["max_rowid"] = tip
            ledger_block["rows"] = len(rows)
            if rows:
                lines = "".join(json.dumps(
                    {"rowid": r[0], "ts": r[1], "gate": r[2], "action": r[3],
                     "target": r[4], "subject_id": r[5], "note": r[6],
                     "evidence": r[7], "chain": r[8]},
                    ensure_ascii=False) + "\n" for r in rows)
                put("ledger", "events.jsonl", lines)
                counts["ledger_events"] = len(rows)
            if rel_present:
                edges = [{"kind": str(r[0] or ""), "src": str(r[1] or ""),
                          "dst": str(r[2] or ""), "ts": str(r[3] or ""),
                          "valid_at": str(r[4] or ""), "invalid_at": str(r[5] or ""),
                          "evidence": str(r[6] or "")} for r in rel_rows]
                # 端点空白的边进 graphml 是悬空边（GraphML 结构坏形）：跳过并
                # 照录条数——evidence（账行原文）在 rel 表里可对账，绝不静默丢。
                good = [e for e in edges if e["src"].strip() and e["dst"].strip()]
                if len(good) != len(edges):
                    warnings.append("rel 端点空白的 %d 条边未进图面"
                                    % (len(edges) - len(good)))
                nodes = sorted({e["src"] for e in good} | {e["dst"] for e in good})
                put("graph", "edges.graphml", _graphml(good, nodes))
                counts["graph_edges"] = len(good)
    return mid, entries, skipped, warnings, counts, ledger_block


# ── 校验（三边界；宁可拒载不可半载）────────────────────────────────────

def id_shape_error(mid) -> str | None:
    """manifest.id → None=形状合法；否则拒载文案（来源边界单源：
    validate_bundle 与 importers 版本闸共用——id 是候选行 provenance 标与
    scope 目录的落地面，携带换行/空白即拆行注入独立候选）。falsy 取值
    （None/空串/0/False）与 packs.validate_pack 同口径按「缺失」拒。"""
    s = str(mid or "").strip()
    if not s:
        return "manifest.id 缺失（provenance 不可追溯的包不载）"
    if not ID_RE.fullmatch(s):
        return ("manifest.id 形状非法（须 2..64 位字母数字._-，packs.id 同"
                "款契约——id 随候选行 provenance 标与 scope 目录落库，携带"
                "换行/空白即拆行注入独立候选）")
    return None


def validate_bundle(bundle_dir) -> dict:
    """校验一个 bundle 目录。返回 {ok, errors[], warnings[], manifest, entries[]}。

    与 packs.validate_pack 同形同纪律：任一条不过就整体失败，不留「一部分
    entry 已进候选区」的状态——校验是纯读面，通过后才动根。
    """
    bundle_dir = Path(bundle_dir)
    out = {"ok": False, "errors": [], "warnings": [], "manifest": None, "entries": []}
    mf = bundle_dir / "manifest.json"
    if not mf.is_file():
        out["errors"].append("缺 manifest.json")
        return out
    try:
        manifest = json.loads(paths.read_text(mf) or "{}")
    except (ValueError, TypeError):
        out["errors"].append("manifest.json 不是合法 JSON")
        return out
    if not isinstance(manifest, dict):
        out["errors"].append("manifest.json 顶层必须是对象")
        return out
    out["manifest"] = manifest

    if manifest.get("kind") != BUNDLE_KIND:
        out["errors"].append("manifest.kind 必须是 %s（其它包形一律拒载）" % BUNDLE_KIND)
    sv = manifest.get("schema_version")
    if not isinstance(sv, int) or isinstance(sv, bool) \
            or sv not in (1, MANIFEST_SCHEMA):
        out["errors"].append("manifest.schema_version 不支持（本导入器读 1/%d"
                             "——additive-only 演进见模块 docstring「schema"
                             " 演进」；semver+上一 MINOR 导入器在 ⑳ M6 批）"
                             % MANIFEST_SCHEMA)
    id_err = id_shape_error(manifest.get("id"))
    if id_err:
        out["errors"].append(id_err)
    if not str(manifest.get("provenance") or "").strip():
        out["errors"].append("manifest.provenance 缺失（来源不可追溯的包不载）")

    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        out["errors"].append("manifest.entries 必须是非空数组")
        return out
    for i, ent in enumerate(entries):
        if not isinstance(ent, dict):
            out["errors"].append("entries[%d] 不是对象" % i)
            continue
        rel = str(ent.get("path") or "")
        if not rel or packs._is_absolute_like(rel):
            out["errors"].append("entries[%d].path 越界或缺失：%r" % (i, rel))
            continue
        parts = rel.replace("\\", "/").split("/")
        if ".." in parts:
            out["errors"].append("entries[%d].path 含 `..`：%r" % (i, rel))
            continue
        if parts[0] != "content" or len(parts) < 3:
            out["errors"].append("entries[%d].path 必须在 content/ 下：%r" % (i, rel))
            continue
        kind = str(ent.get("kind") or "")
        if kind not in ENTRY_KINDS:
            out["errors"].append("entries[%d].kind 非法：%r（只认 %s）"
                                 % (i, kind, "/".join(ENTRY_KINDS)))
            continue
        p = bundle_dir / rel
        if not p.is_file():
            out["errors"].append("entries[%d] 文件不存在：%s" % (i, rel))
            continue
        want = str(ent.get("sha256") or "").strip().lower()
        got = packs.sha256_file(p)
        if not want:
            out["errors"].append("entries[%d] 缺 sha256（无法证明内容未被改动）" % i)
        elif want != got:
            out["errors"].append("entries[%d] 哈希不符：声明 %s 实得 %s"
                                 % (i, want[:12], got[:12]))
            continue
        try:
            text = paths.read_text(p, strict=True)
        except OSError as exc:
            out["errors"].append("entries[%d] 读不了：%s" % (i, str(exc)[:80]))
            continue
        out["entries"].append({"path": rel, "sha256": got, "kind": kind,
                               "text": text})
    out["ok"] = not out["errors"]
    return out


# ── 导入（只走门①）───────────────────────────────────────────────────

def import_bundle(root, bundle_dir) -> dict:
    """把 bundle 内容投成候选（门① 入口），返回导入回执。

    先 validate_bundle（整体拒载），再逐 entry 转候选行：
      · detail：fm 取 type 归一，正文 norm_text 截 BODY_MAX（candidate_fp
        同一正文口径），行形 `- [type] [bundle:<id>/<rel>] 正文`（packs
        integrate 同形）；损坏正文跳过照录（不给门① 喂解析残渣）；
      · pending：原文整文件追加（已是候选行形，非候选行被解析面忽略）；
      · l1 / ledger / graph：不投（见模块 docstring「导入面纪律」），如实计数。
    写面走 store._md_append（vault 根上候选密文落盘——C1 挂点同款透明）。
    """
    rp = _root_path(root)
    res = validate_bundle(bundle_dir)
    if not res["ok"]:
        return {"ok": False, "error": "bundle-invalid", "errors": res["errors"],
                "warnings": res["warnings"]}
    manifest = res["manifest"]
    mid = store.one_line(str(manifest["id"]), 64)   # 形状已过闸（来源边界
    # id_shape_error），one_line 是拼装面的单行收口——凡不受信串进候选行必收口
    scope = store.norm_scope(IMPORT_DIR_PREFIX + mid)
    folder = rp / "memories" / "pending" / scope
    target = folder / ("%s.md" % scope)

    lines: list[str] = []
    n_detail = n_pending = skip_l1 = skip_ledger = skip_graph = 0
    skip_suspicious = skip_damaged = 0
    for ent in res["entries"]:
        rel = ent["path"].split("/", 2)[2]   # content/<kind>/<rel> 的 <rel>
        if ent["kind"] == "l1":
            skip_l1 += 1
            continue
        if ent["kind"] == "ledger":
            skip_ledger += 1
            continue
        if ent["kind"] == "graph":
            skip_graph += 1
            continue
        if ent["kind"] == "pending":
            if packs.SUSPICIOUS.search(ent["text"]):
                skip_suspicious += 1
                continue
            # 候选行是单行契约：手植包缺尾 \\n 会让下一 entry 首行黏进上一行
            # （被解析面吞成一条假候选）——携入前补齐尾行。
            lines.append(ent["text"] if ent["text"].endswith("\n")
                         else ent["text"] + "\n")
            n_pending += 1
            continue
        # kind == detail：fm+正文 → 单行候选（deposit/packs 同一行形契约）
        why = store.damage_reason(ent["text"])
        if why:
            skip_damaged += 1
            continue
        _fm, body = store.parse_frontmatter(ent["text"])
        body = paths.norm_text(body)[:store.BODY_MAX]
        if not body:
            # 空正文与损坏同栏跳过（load_detail 对空正文同为不入目录口径）：
            # 都不给门① 喂解析残渣。
            skip_damaged += 1
            continue
        # 候选行**整条拼装后**单点过闸（评审必改）：mark 段（id/rel 拼装）
        # 同样是不受信串——曾只扫 body/rel，mark 段不在闸面；rel 先单行收口
        # （携带 \n 即拆行注入独立候选，携伪造 provenance 标洗白），拼装行
        # 整条过 SUSPICIOUS——同一条不受信内容不因通道不同获得两种安全等级。
        line = "- [%s] %s %s\n" % (
            store.norm_type((_fm or {}).get("type", "")),
            BUNDLE_MARK % (mid, store.one_line(rel, 120)), body)
        if packs.SUSPICIOUS.search(line):
            skip_suspicious += 1
            continue
        lines.append(line)
        n_detail += 1

    if lines:
        # 追加挂点（store._md_append）：vault 根密文落盘 + 锁窗串行，明文根
        # 逐字节 paths.append_line——与候选区其它写者同一把锁/同一形态自证。
        store._md_append(rp, target, "".join(lines))
    return {"ok": True, "id": mid, "file": target,
            "imported": n_detail + n_pending, "detail": n_detail,
            "pending": n_pending, "skipped_l1": skip_l1,
            "skipped_ledger": skip_ledger, "skipped_graph": skip_graph,
            "skipped_suspicious": skip_suspicious,
            "skipped_damaged": skip_damaged,
            "warnings": res["warnings"]}
