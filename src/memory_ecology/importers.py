"""importers —— 外部格式导入器（.af + 上一 MINOR eco-bundle；M6-G2-3）。

蓝图挂点：docs/超越SOTA蓝图-v3.5.0-设计.md §4⑳（「导入 .af/…；no-compat 边界
澄清：内部 legacy vs 对外 semver 契约+上一 MINOR 导入器」）、§4㊸（「.af 导入器；
schema 演进同⑳（semver+上一 MINOR 导入器）」）；证明口径对应上限表两行：
⑳「.af fixture+上一 MINOR 导入｜无损；secrets null；向后一版导入器绿」、
㊸「.af 导入｜无损；导入绿；license 记录」。本模块承接两判据的**导入半边**
（导出/roundtrip 半边在 bundle.py；格式 spec 独立成文已落 specs/
eco-bundle-format.md——人读契约面，与代码漂移由 tests/test_bundle.py
TestFormatSpec 互钉必红；此处曾悬空引用不存在的 specs/，评审两轮收口）。
license 与 fixture 的审计真源：evals/datasets/audit_batch2.md §0 第 6 行 /
§5（M0 二批审计，2026-11-12 取证）。

验收口径 ↔ 交付面：

  ①「.af fixture 导入绿」（⑳/㊸ 判据）→ `import_af`：letta agent-file（.af，
     单文件 JSON 序列化，官方样例 loop.af 同构）的**记忆块**投成候选行
     （`- [type] [af:<agent>/<label>] 正文`）落 `pending/af-<agent>/`，由门①
     消费——不直写 detail/L1（bundle.import_bundle 同一条纪律）；tools/
     mcp_servers/messages 不导入（source_code 可执行面——packs「不含可执行
     内容」红线的导入侧 / 连接配置面 / 会话流水），计数照录；
  ②「license 记录入 M0 审计表」（㊸ 判据）→ `AF_LICENSE`：导入回执随行
     license 记录（format/upstream/license/审计锚点）；锚点串与 M0 审计表
     audit_batch2.md §0 第 6 行（Apache-2.0，LICENSE 现场实证）由
     tests/test_importers.py 逐字互钉——单侧漂移必红；
  ③「secrets null」（⑳ 判据）→ 硬闸：任一 agent 的 secrets 字段非空即
     **整体拒载**（官方导出自述 secrets 置 null，本闸把官方自觉升格为导入
     硬闸——凭据面不进候选区，C2 邻接；宁可拒载不可半载）；
  ④「向后一版导入器绿 / semver 契约」（⑳ 判据「上一 MINOR 导入回归」）→
     `import_bundle`：eco-bundle 导入加版本闸——manifest.version 必须严格
     semver X.Y.Z 且训线（major.minor）∈ {当前, 上一}：更老训线不接
     （no-compat 边界就在这里，内部 legacy 不接）、未来训线不接（格式演进
     未知，不猜）；同训线任意 patch 放行（patch 不改既有格式面；additive
     扩形以 manifest.schema_version 信号承载——bundle MANIFEST_SCHEMA 2
     起，读面兼容 1/2）。三边界校验与
     门① 投递**零复制**，全权委托 bundle.import_bundle——导入器只加演进契约。

接线状态（如实登记）：本模块只落机制层。CLI 面（`eco import …`）与 bootstrap
（㊵，⑳ 导入器特例：MEMORY.md/CLAUDE.md 摄取）不属本工作项文件清单，未接线。
run_tests.py 全量门组（importers）已注册（S18-a 教训：契约测试必须入组，
全量门才拦得住）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import __version__, bundle, paths, store
from . import packs   # 注入模式同源：同一不受信内容不因通道不同获得两种安全等级

# provenance 随行标记（packs.PACK_MARK / bundle.BUNDLE_MARK 同款机制）：候选
# 正文带 [af:<agent>/<label>]，门① 判重与消费后的读者都能看见来源；scope
# 目录按 af-<agent> 与本库原生候选天然分栏（iter_candidates 按 rglob 兜住
# 子目录，圈由目录天然表达）。
AF_MARK = "[af:%s/%s]"
AF_DIR_PREFIX = "af-"

# ㊸ license 记录（M0 审计表锚点：evals/datasets/audit_batch2.md §0 第 6 行，
# 2026-11-12 取证「Apache-2.0（LICENSE 现场实证）」；pinned fixture 本体与
# sha256 在同文件 §5）。本常量随导入回执出行——测试把它与审计表行互钉，
# 改审计表不改这里（或反之）必红。
AF_LICENSE = {
    "format": "letta agent-file (.af)",
    "upstream": "GitHub letta-ai/agent-file（官方格式仓）",
    "license": "Apache-2.0",
    "anchor": "evals/datasets/audit_batch2.md §0 第 6 行（M0 二批审计）",
}

_SEMVER_RE = re.compile(r"\d+\.\d+\.\d+")


def _root_path(root) -> Path:
    """root 收数据根路径或 Root 对象（bundle/备份/管线同款双收口径）。"""
    return Path(getattr(root, "path", root))


def _len_list(x) -> int:
    """列表长度（非列表按 0 计——.af 字段类型不保证，残渣不虚报计数）。"""
    return len(x) if isinstance(x, list) else 0


# ── semver 演进契约（⑳「对外 semver 契约+上一 MINOR 导入器」）────────────

def _semver(text) -> tuple[int, int, int] | None:
    """严格三段 semver X.Y.Z → (major, minor, patch)；非 semver → None。

    「严格」是契约的一半：带前缀/后缀（v3.4、3.4.2a1）一律不认——版本闸
    只放认得出的形态，认不出的宁可拒载。
    """
    s = str(text or "").strip()
    return tuple(int(x) for x in s.split(".")) if _SEMVER_RE.fullmatch(s) else None


def version_gate(exporter_version) -> str | None:
    """导出版本 → None=放行；否则拒载原因串（⑳ semver 契约的判定单源）。

    训线（major.minor）∈ {当前, 上一} 即放行：
      · 当前训线：同 MINOR 任意 patch（patch 不改格式）；
      · 上一训线：minor>0 → (major, minor-1)；minor==0 → 上一 major 的任意
        minor（X.0.z 的「向后一版」是上一条发布训线）。
    更老训线不接（no-compat 边界在 ⑳：内部 legacy 不接，对外只保一版）；
    未来训线不接（比当前训线新的一版即未来，格式演进未知）。
    """
    v = _semver(exporter_version)
    if v is None:
        return ("manifest.version 缺失或非 semver（严格 X.Y.Z 三段）：%r"
                "——semver 契约自 ⑳ M6 批生效" % (exporter_version,))
    cur = _semver(__version__)
    if v[:2] == cur[:2]:
        return None
    if cur[1] > 0:
        prev: tuple = (cur[0], cur[1] - 1)
        if v[:2] == prev:
            return None
        allow = "%d.%d.x/%d.%d.x" % (cur[0], cur[1], prev[0], prev[1])
    else:
        if v[0] == cur[0] - 1:
            return None
        allow = "%d.%d.x/%d.*.x" % (cur[0], cur[1], cur[0] - 1)
    return ("导出版本 %s 超出 semver 契约（本导入器只保上一 MINOR：%s）"
            "——no-compat 边界在 ⑳：内部 legacy 不接，对外只保一版"
            % ("%d.%d.%d" % v, allow))


def import_bundle(root, bundle_dir) -> dict:
    """eco-bundle 导入（⑳ 版本闸 + 门① 投递委托 bundle.import_bundle）。

    版本闸与 id 形状闸在读 manifest 后、结构校验前跑——演进契约是第一道
    门：过时/未来导出没有再验结构的必要，拒载理由直接给版本；id 形状
    （bundle.id_shape_error 单源）同面拒——id 是候选行 provenance 标的落
    地面，形状不收口即拆行注入入口。manifest 缺失/读不出/不是
    对象时不抢答，委托 bundle 出 canonical 结构错误（文案单源在
    bundle.validate_bundle）。放行后回执补记 exporter_version 与
    semver_train（current/previous——receipts 侧对账用）。
    """
    mf = None
    mf_path = Path(bundle_dir) / "manifest.json"
    if mf_path.is_file():
        try:
            mf = json.loads(paths.read_text(mf_path) or "{}")
        except (ValueError, TypeError):
            mf = None
        if isinstance(mf, dict):
            why = version_gate(str(mf.get("version") or ""))
            if why:
                return {"ok": False, "error": "version-unsupported", "why": why,
                        "got": str(mf.get("version") or "")}
            id_err = bundle.id_shape_error(mf.get("id"))
            if id_err:
                # id 形状闸与版本闸同面（评审必改）：id 携带 \n 即拆行注入
                # 独立候选（伪造 provenance 标洗白链入口）——闸在委托前拒，
                # 回执形状与委托面 bundle-invalid 同形。
                return {"ok": False, "error": "bundle-invalid",
                        "errors": [id_err], "warnings": []}
    res = bundle.import_bundle(root, bundle_dir)
    if res.get("ok"):
        res["exporter_version"] = str((mf or {}).get("version") or "")
        v = _semver(res["exporter_version"])
        cur = _semver(__version__)
        res["semver_train"] = ("current" if v and v[:2] == cur[:2]
                               else "previous" if v else "unknown")
    return res


# ── .af 导入器（㊸：letta agent-file 单文件序列化）───────────────────────

def _af_blocks(agent: dict, top_blocks: list) -> tuple[list, set, int]:
    """agent 的记忆块（block_ids 引用顶层 blocks + inline memory_blocks，
    按 id 去重保序）→ (块表, 本 agent 已引用的顶层块 id 集, inline 残渣数)。

    letta 导出两种形态都在架（loop.af 实测：memory_blocks=[] + block_ids
    引用顶层 9 块）：引用序是 agent 的块序；inline 是内嵌档——先收引用，
    再补未被引用覆盖的 inline；同 id 只收一次（同一块身份不得双计）。
    inline 里的非对象成员不入块表（残渣不给门①），数量如实返回交计数。
    """
    by_id: dict = {}
    for b in top_blocks:
        if isinstance(b, dict) and str(b.get("id") or "").strip():
            by_id[str(b["id"]).strip()] = b
    used: set = set()
    out: list = []
    for bid in agent.get("block_ids") or []:
        bid = str(bid).strip()
        if bid in by_id:
            used.add(bid)
            out.append(by_id[bid])
    malformed = 0
    for b in agent.get("memory_blocks") or []:
        if not isinstance(b, dict):
            malformed += 1
            continue
        bid = str(b.get("id") or "").strip()
        if bid and bid in used:
            continue          # 引用与内嵌同块：只收一次
        if bid:
            used.add(bid)
        out.append(b)
    return out, used, malformed


def import_af(root, af_path) -> dict:
    """把 .af（letta agent-file）的记忆块投成候选（门① 入口），返回导入回执。

    纪律（bundle.import_bundle 同构，宁可拒载不可半载）：
      · secrets 硬闸：任一 agent 的 secrets 非空（None/空容器之外）→ 整体
        拒载——凭据面不进候选区（③，C2 邻接）；
      · 注入模式零容忍：块 value 或 label 命中 packs.SUSPICIOUS → 该块跳过
        照录（同一条不受信内容不因通道不同获得两种安全等级）；
      · 空 value/无 label 无 id/inline 非对象残渣 → 跳过并如实计数
        （不给门① 喂解析残渣）；
      · 只投记忆块：tools/mcp_servers（可执行与连接面）/messages（会话
        流水）不导入，计数照录——「不导入什么」与「导入了什么」同一张
        回执说清。
    写面走 store._md_append（vault 根上候选密文落盘——C1 挂点透明）。
    """
    rp = _root_path(root)
    af = Path(af_path)
    out = {"ok": False, "error": "", "license": dict(AF_LICENSE)}
    if not af.is_file():
        out["error"] = "af-missing"
        return out
    try:
        data = json.loads(paths.read_text(af) or "{}")
    except (ValueError, TypeError):
        out["error"] = "af-invalid"
        return out
    if not isinstance(data, dict):
        out["error"] = "af-invalid"
        return out
    agents = data.get("agents")
    if not isinstance(agents, list) or not agents:
        out["error"] = "af-invalid"
        return out
    for a in agents:
        if not isinstance(a, dict):
            out["error"] = "af-invalid"
            return out
        # 块载体类型闸（评审必改）：`or []` 只兜 None，block_ids/
        # memory_blocks 类型垃圾（数字/对象等非列表）裸炸 TypeError——
        # 同模块残渣口径整体拒 af-invalid，不半载。
        if any(a.get(k) is not None and not isinstance(a.get(k), list)
               for k in ("block_ids", "memory_blocks")):
            out["error"] = "af-invalid"
            return out
        # secrets 硬闸：非 None 且非空容器即在场（官方导出是 null；空容器
        # 不算在场——容器在而内容空，与「置 null」的语义距离如实对待）。
        if a.get("secrets"):
            out["error"] = "af-carries-secrets"
            return out
    top_blocks = data.get("blocks") if isinstance(data.get("blocks"), list) else []

    # 不导入面计数（顶层+agent 内嵌两种载体合计；loop.af 实测 tools 在顶层、
    # messages 在 agent——按载体计数，不做 id 去重的拓扑断言）。
    n_tools = _len_list(data.get("tools")) + sum(
        _len_list(a.get("tools")) for a in agents)
    n_msgs = _len_list(data.get("messages")) + sum(
        _len_list(a.get("messages")) + _len_list(a.get("initial_message_sequence"))
        for a in agents)
    n_mcp = _len_list(data.get("mcp_servers"))

    # 孤儿计数按全 agent 口径：顶层块未被**任何** agent 引用才是真孤儿
    # （多 agent 共享同一顶层块时按 agent 各算一遍会虚增）；无 id/非对象的
    # 顶层块永远不可被引用，同计为孤儿。
    used_all: set = set()
    per_agent: list[tuple[str, list]] = []
    n_malformed = 0
    for a in agents:
        blocks, used, malformed = _af_blocks(a, top_blocks)
        n_malformed += malformed
        used_all |= used
        per_agent.append((paths.norm_text(str(a.get("name") or "")) or "unnamed",
                          blocks))
    n_orphan = sum(1 for b in top_blocks if not isinstance(b, dict)
                   or str(b.get("id") or "").strip() not in used_all)

    n_imported = n_susp = n_empty = n_unlabeled = 0
    files: list[str] = []
    for name, blocks in per_agent:
        lines: list[str] = []
        for b in blocks:
            label = paths.norm_text(str(b.get("label") or b.get("id") or ""))
            if not label:
                n_unlabeled += 1
                continue
            body = paths.norm_text(str(b.get("value") or ""))[:store.BODY_MAX]
            if not body:
                n_empty += 1
                continue
            if packs.SUSPICIOUS.search(body) or packs.SUSPICIOUS.search(label):
                n_susp += 1
                continue
            lines.append("- [%s] %s %s\n" % (store.norm_type(label),
                                             AF_MARK % (name, label), body))
        if lines:
            # 追加挂点（store._md_append）：vault 根密文落盘 + 锁窗串行，
            # 明文根逐字节 paths.append_line——bundle 导入同款写面。
            scope = store.norm_scope(AF_DIR_PREFIX + name)
            target = rp / "memories" / "pending" / scope / ("%s.md" % scope)
            store._md_append(rp, target, "".join(lines))
            files.append(str(target))
            n_imported += len(lines)
    out.update({"ok": True, "agents": len(agents), "imported": n_imported,
                "files": files, "file": files[0] if files else "",
                "skipped_suspicious": n_susp, "skipped_empty": n_empty,
                "skipped_unlabeled": n_unlabeled, "skipped_malformed": n_malformed,
                "skipped_tools": n_tools, "skipped_messages": n_msgs,
                "skipped_mcp_servers": n_mcp, "blocks_orphan": n_orphan,
                "warnings": (["无记忆块可导入（agents=%d）" % len(agents)]
                             if n_imported == 0 else [])})
    return out
