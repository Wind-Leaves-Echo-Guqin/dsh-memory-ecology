"""bundle —— eco-bundle 全库导出/再导入（可携带控制，C7，M5 收口批）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4⑯ 第 3 条（可携带=eco-bundle 是
合规矩阵第 7 行的机制落点）、§4⑳ 机制行（「bundle 打包器复用 pack manifest
三边界；导入走门①（provenance=import）」）、合规自证包 §1 C7 行 / §2 证明口径
（导出/再导入 roundtrip）。

开放格式（不依赖本库私有形态——没有 sqlite dump、没有 pickle、没有密文）：
    <bundle>/
      manifest.json   {schema_version, kind: "eco-bundle", id, version,
                       provenance, exported_at, counts, entries:
                       [{path, sha256, kind}], exclusions, secrets: null}
      content/detail/<name>.md       L2 条目逐字节原文（fm 是明文 md，非私有形）
      content/l1/MEMORY.md|USER.md   L1 蒸馏面原文
      content/pending/<scope>/<名>   未消费候选原文（.done/.rejected/archive
                                     已消费形态不携出——内容由 detail 承载）
      content/ledger/events.jsonl    ledger_events 八列+rowid 逐行 JSON（C4
                                     链值随根，携出追溯面；再导入**不并外链**
                                     ——本地链从本地 genesis 起链）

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
  · 导入不写 ledger_events：sys ACTIONS 枚举无 bundle kind，CHECK 世代冻结
    （老库 INSERT 即 IntegrityError，watermark 表 docstring 同款边界登记）——
    provenance 由候选行标记承载（pack integrate 同款），本地哈希链不并外链。

M5 批边界（如实登记，不假装是 M6）：⑳ 的 B 级全量目标（.af/MEMORY.md 导入器、
graphml 图面、semver+上一 MINOR 导入器）在 M6 行（蓝图 §6）；本批只交付控制行
C7 承证所需的最小闭环——全库携出（开放格式+哈希清单）+ 三边界校验 + 门① 导入
roundtrip。
"""
from __future__ import annotations

import json
from pathlib import Path

from . import __version__, paths, store
from . import packs   # 复用面：sha256_file / SUSPICIOUS / 越界判定（⑳机制行）

MANIFEST_SCHEMA = 1
BUNDLE_KIND = "eco-bundle"
ENTRY_KINDS = ("detail", "pending", "l1", "ledger")
# provenance 随行标记（packs.PACK_MARK 同款机制）：候选正文里带
# [bundle:<id>/<rel>]，消费后进 detail 的读者与门① 判重都能看见来源。
BUNDLE_MARK = "[bundle:%s/%s]"
IMPORT_DIR_PREFIX = "bundle-"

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
    {"surface": "关系/图派生面", "why": "派生面，从 detail 可重建（graphml 图面在 ⑳ M6 批）"},
    {"surface": "eco.db", "why":
        "私有二进制形态；账本以 content/ledger/events.jsonl 开放形承载（再导入不并外链）"},
)


def _root_path(root) -> Path:
    """root 接受数据根路径或 Root 对象（备份/管线同款双收口径）。"""
    return Path(getattr(root, "path", root))


def _bundle_rel(kind: str, rel: str) -> str:
    return "content/%s/%s" % (kind, rel)


# ── 导出 ─────────────────────────────────────────────────────────────

def export_bundle(root, out_dir) -> dict:
    """全库导出到开放格式 bundle。只读本库、只写 out_dir（新空目录，不覆盖）。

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
    meta = {}
    if (rp / ".eco" / "root.json").is_file():
        try:
            meta = json.loads(paths.read_text(rp / ".eco" / "root.json") or "{}")
        except (ValueError, TypeError):
            meta = {}
    mid = str(meta.get("root_id") or "").strip() or "unclaimed"

    entries: list[dict] = []
    skipped: list[dict] = []
    warnings: list[str] = []
    counts = {"detail": 0, "pending": 0, "l1": 0, "ledger_events": 0}

    def put(kind: str, rel: str, text: str) -> None:
        dest = out / _bundle_rel(kind, rel)
        paths.write_atomic(dest, text)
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
    if db.is_file():
        from . import ledger   # 惰性（仓库惯例）：sqlite3 不进快路径 import 面
        try:
            conn = ledger.open_ro(db)
            rows = []
            if conn is not None:
                try:
                    cur = conn.execute(
                        "SELECT rowid, ts, gate, action, target, subject_id,"
                        " note, evidence, chain FROM ledger_events ORDER BY rowid")
                    rows = cur.fetchall()
                finally:
                    conn.close()
        except Exception as e:  # noqa: BLE001 - 账本打不开是携出面缺口，不是炸点
            warnings.append("ledger_events 携出失败（%s）——bundle 不含账本面" % str(e)[:80])
        else:
            lines = "".join(json.dumps(
                {"rowid": r[0], "ts": r[1], "gate": r[2], "action": r[3],
                 "target": r[4], "subject_id": r[5], "note": r[6],
                 "evidence": r[7], "chain": r[8]},
                ensure_ascii=False) + "\n" for r in rows)
            put("ledger", "events.jsonl", lines)
            counts["ledger_events"] = len(rows)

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
        "entries": entries,
        "exclusions": [dict(e) for e in _EXCLUSIONS],
        "secrets": None,
    }
    paths.write_atomic(out / "manifest.json",
                       json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True, "out": str(out), "id": mid, "manifest": manifest,
            "counts": counts, "skipped": skipped, "warnings": warnings}


# ── 校验（三边界；宁可拒载不可半载）────────────────────────────────────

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
    if not isinstance(sv, int) or isinstance(sv, bool) or sv != MANIFEST_SCHEMA:
        out["errors"].append("manifest.schema_version 不支持（本导入器只认 %d；"
                             "semver+上一 MINOR 导入器在 ⑳ M6 批）" % MANIFEST_SCHEMA)
    if not str(manifest.get("id") or "").strip():
        out["errors"].append("manifest.id 缺失（provenance 不可追溯的包不载）")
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
      · l1 / ledger：不投（见模块 docstring「导入面纪律」），如实计数。
    写面走 store._md_append（vault 根上候选密文落盘——C1 挂点同款透明）。
    """
    rp = _root_path(root)
    res = validate_bundle(bundle_dir)
    if not res["ok"]:
        return {"ok": False, "error": "bundle-invalid", "errors": res["errors"],
                "warnings": res["warnings"]}
    manifest = res["manifest"]
    mid = str(manifest["id"])
    scope = store.norm_scope("bundle-" + mid)
    folder = rp / "memories" / "pending" / scope
    target = folder / ("%s.md" % scope)

    lines: list[str] = []
    n_detail = n_pending = skip_l1 = skip_ledger = 0
    skip_suspicious = skip_damaged = 0
    for ent in res["entries"]:
        rel = ent["path"].split("/", 2)[2]   # content/<kind>/<rel> 的 <rel>
        if ent["kind"] == "l1":
            skip_l1 += 1
            continue
        if ent["kind"] == "ledger":
            skip_ledger += 1
            continue
        if ent["kind"] == "pending":
            if packs.SUSPICIOUS.search(ent["text"]):
                skip_suspicious += 1
                continue
            lines.append(ent["text"])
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
        if packs.SUSPICIOUS.search(body) or packs.SUSPICIOUS.search(rel):
            skip_suspicious += 1
            continue
        lines.append("- [%s] %s %s\n" % (
            store.norm_type((_fm or {}).get("type", "")),
            BUNDLE_MARK % (mid, rel), body))
        n_detail += 1

    if lines:
        # 追加挂点（store._md_append）：vault 根密文落盘 + 锁窗串行，明文根
        # 逐字节 paths.append_line——与候选区其它写者同一把锁/同一形态自证。
        store._md_append(rp, target, "".join(lines))
    return {"ok": True, "id": mid, "file": target,
            "imported": n_detail + n_pending, "detail": n_detail,
            "pending": n_pending, "skipped_l1": skip_l1,
            "skipped_ledger": skip_ledger,
            "skipped_suspicious": skip_suspicious,
            "skipped_damaged": skip_damaged,
            "warnings": res["warnings"]}
