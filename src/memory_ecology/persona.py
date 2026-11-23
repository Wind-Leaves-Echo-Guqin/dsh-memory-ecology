"""persona —— 工作区画像（⑭ 机制层：门③ schema 填槽 + profile.json 派生缓存 +
脏 peer 增量重装 + schema 自扩展人审面；M7-G2-1）。

蓝图 §4⑭（行 449-467）/ 上限表·⑭；registry ⑭ 命令 = ``python tools/eval.py
--suite persona``（evals/persona.py，M7-G2-1 授权自注册）。

四轴的机制落点（对表蓝图⑭目标原文）：
  1. **延迟轴**（装配 p50 ≤50ms，同轴对表 supermemory profile API ~50ms）：
     profile.json 派生缓存——装配（assemble）= 一次缓存文件读 + 键选择，
     不碰 detail/候选/账本；门③ 蒸馏后的重装走增量：只重装账本增量归属到
     的脏 (peer, project) 键（rebuild(full=False)，gate3 rowid 水位制），
     全量重装只在冷启动（缓存缺席/损坏/full=True）。同轴口径：supermemory
     的 ~50ms 是「API 调用返回装配好的画像」，本面 assemble 是同形状操作
     （一次调用返回装配好的画像 dict）——实测数字与对表星号注记归
     evals/persona，本模块只供机制。
  2. **provenance 轴**（字段级 100%，holder 未发布轴）：每个字段值带
     provenance = {memory_id, ledger_rowid(gate1 ADD), distill_rowid(gate3
     promote), candidate, ts}——**构造性保证**：链不成不进字段（不成链的
     trait 落 unattributed 清单如实留账），不是事后过滤；100% 由构造成立。
  3. **schema 自扩展轴**（超 mem0 静态 schema）：核心 schema（CORE_SLOTS，
     规则填槽、llm 可选规则兜底）+ 扩展字段（.eco/persona/schema.json，
     人审生效）。缺口闭环：门③ 填槽配不进任何槽的 trait 在 rebuild 的
     unmatched 清单现身 → 睡眠引擎 profile 作业（dream._job_profile，已在
     库）对门③ 增量逐主语出 profile-slot 提案 → persona.review 人审
     approve → schema.json 登记扩展字段（词面 match 取 retrieve.terms
     单源）→ 下一轮 rebuild 按扩展 schema 填槽——schema 驱动且自我延伸；
     reject → 拒绝名单（同提案键不复活）。
  4. **键空间轴**（超 honcho per-peer 单键）：per-peer × per-project 二维
     键 key_of(peer, project)="peer|project"——peer 取 detail fm 的 `peer`
     键（norm_peer，缺省 default），project 取 store.norm_scope(scope)
     单源。**peer 键的写入面未接线**（门① deposit 管线不传 peer，接线
     留账，同 dream/curriculum 的「先原语后接线」节奏）：归属以 detail fm
     `peer` 键承载，归属变更走 gate1 UPDATE 账行（evals/persona.py 即此
     路径——归属变更可审计）。
  ⑥ ACL 联动：assemble 是读面——subject 经 root.acl_allows(…, "read")
     fail-closed（acl.json 损坏/形态畸形 → 全拒；deny 优先 + 默认拒绝；
     判定语义单源 root.acl_allows，本模块不复制）。

真相与派生（V2：派生物可重建）：FS 真相 = memories/USER.md（门③ 蒸馏面）
+ memories/user_candidates/*.md（候选，fm source=memory id）+ ledger_events
（gate1 ADD / gate3 promote 行）；.eco/persona/{profile,schema}.json 是
派生工作台——删掉整个 .eco/persona/ 后 rebuild(full=True) 从真相重建
（volatile 时间戳字段**与 diff 时间线**除外逐键一致：timeline 由 diff 再
生、真相源里没有，缓存 unlink 后历史丢失不可再生——缓存仍在场的冷重建
则照携带，rebuild docstring；evals/persona 钉住）。schema.json 的
扩展字段是**人审决定不是派生**——重建缓存不重建人审决定，故它在 .eco 下
独立成文件、不进 profile.json。

锁与写面边界（如实登记）：rebuild 零 eco.db 写（只读账本 + 自有派生文件
原子写），不取 proclock——并发 rebuild 是 write_atomic 整文件原子
（last-wins，无半写态；增量水位对 gate1 UPDATE 归属变更通道的覆盖见
rebuild docstring）；review 的 schema.json 是**读-改-写增量面**（整文件
原子写不救并发后写者覆盖），持 proclock「gate」锁串行化（instinct.review
同款，评审必改 2026-11-23），claim/complete 既有原语在同一锁内调用。
cli/serve 接线不在本项 files[]。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import contradiction, dream, gates, paths, retrieve, store

SCHEMA_VERSION = 1          # 核心+扩展 schema 的形态版本（schema.json schema_version）
PROFILE_SCHEMA = 1          # profile.json 缓存形态版本
DEFAULT_PEER = "default"    # fm 无 `peer` 键时的归属（单用户本地形态=单 peer）
TIMELINE_KEEP = 50          # 每 key diff 时间线保留条数（旧的丢弃，观测面不是账）
UNATTR_KEEP = 200           # 全局 unattributed 清单上限（超出截断，计数如实）
CONF_TRUTH_BASE = 0.80      # 真相值（USER.md 在场）基础置信
CONF_CORROB_STEP = 0.05     # 每一重独立印证（候选 corroborate-1）的加成
CONF_OBSERVING = 0.40       # 观察态候选（未晋升）置信——候选带不是裁决
CONF_CAP = 0.95             # 置信封顶（规则面不给满分，满分只归人审面）
SLOT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")

# 核心 schema（门③ 填槽的槽位表，**优先序=枚举序**：先专门后泛化，首个命中
# 即槽——「不要喜欢X」落 constraint 不落 preference 是行为的一部分）。词面
# 规则兜底是判稳口径的一部分（蓝图⑭「llm 可选规则兜底」）：fill_slot 的
# llm 参数缺席/抛错/给了未知槽名时逐字走这张表，零 LLM 也恒可填槽。
# 阈值常量不进 eco.toml（config._ALIASES 须与读取点同批登记，config.py 不在
# 本项 files[]）——与本模块其它常量同一张表，接线批再议配置化。
CORE_SLOTS = {
    "constraint": ("不要", "禁止", "必须", "红线", "绝不", "从不",
                   "never", "must not", "forbidden", "mandatory"),
    "identity": ("我是", "叫我", "称呼", "名字是", "身份", "角色是",
                 "my name", "i am", "call me"),
    "preference": ("喜欢", "偏好", "讨厌", "不喜欢", "偏爱", "最爱",
                   "prefer", "favorite", "like", "hate"),
    "environment": ("环境", "终端", "编辑器", "操作系统", "端口", "机器",
                    "windows", "linux", "macos", "editor", "terminal",
                    "port", "ide"),
    "workflow": ("习惯", "流程", "总是", "每天", "通常",
                 "always", "usually", "routine", "workflow"),
    "project": ("项目", "在做", "开发", "上线", "发布", "里程碑", "截止",
                "deadline", "project", "release", "milestone"),
}


# ── 根与路径 ──────────────────────────────────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（skills._root_path 同款口径）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（skills._readonly 同款：Root 对象读标记；路径形态补一次
    open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（原载荷形状；路径形态补建同一对象取同一载荷）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def persona_dir(root) -> Path:
    """画像派生工作台目录：``<root>/.eco/persona/``。

    放 .eco（协调区）不放 memories 活树：profile.json/schema.json 都是派生
    面或人审登记面，不是记忆（skills.skill_dir 同款判词）。"""
    return _root_path(root) / ".eco" / "persona"


def profile_path(root) -> Path:
    return persona_dir(root) / "profile.json"


def schema_path(root) -> Path:
    return persona_dir(root) / "schema.json"


def norm_peer(raw: str | None) -> str:
    """peer 归一：store.norm_scope 同一字符口径；归一剥空/非法 → default
    （fail 向最宽共享 peer？不——default 是「未归属」档，不是 global 圈；
    带字母数字却被剥空的 peer 名按未归属处理，绝不冒充别的 peer）。"""
    raw_s = str(raw or "").strip()
    s = store.norm_scope(raw_s)
    if s == "global" and raw_s.lower() != "global":
        return DEFAULT_PEER
    return s


def key_of(peer, project) -> str:
    """per-peer × per-project 二维键（键空间轴）：``peer|project``。
    peer=norm_peer，project=store.norm_scope（单源，缺省 global）。"""
    return "%s|%s" % (norm_peer(peer), store.norm_scope(project))


# ── schema（核心 + 扩展）─────────────────────────────────────────────

def _read_json(p: Path) -> dict | None:
    """小 JSON 读（缺席/损坏 → None——派生面损坏按缺席重建，不假装读出）。"""
    try:
        data = json.loads(paths.read_text(p) or "")
    except (OSError, ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def load_schema(root) -> dict:
    """生效 schema = 核心 + 扩展（schema.json fields，人审已生效的扩展字段
    merge 在核心之后——填槽优先序核心在前，扩展槽只接核心接不住的词面）。"""
    sch: dict[str, dict] = {}
    for name, kws in CORE_SLOTS.items():
        sch[name] = {"title": name, "match": list(kws), "extension": False}
    ext = _read_json(schema_path(root)) or {}
    for name, meta in (ext.get("fields") or {}).items():
        if not SLOT_NAME_RE.fullmatch(str(name)):
            continue
        kws = meta.get("match") if isinstance(meta, dict) else None
        sch[str(name)] = {
            "title": str((meta or {}).get("title") or name),
            "match": [str(k).lower() for k in (kws or []) if str(k)],
            "extension": True,
            "approved_by": str((meta or {}).get("approved_by") or ""),
            "decided_at": str((meta or {}).get("decided_at") or ""),
        }
    return sch


def fill_slot(trait: str, schema: dict, llm=None) -> str | None:
    """门③ schema 填槽（单 trait → 单槽名；配不进 → None=缺口）。

    llm 可选规则兜底：llm(trait) → 槽名，抛错/None/未知槽名一律落回词面
    规则（CORE_SLOTS 优先序=枚举序，首个命中即槽）——零 LLM 恒可填槽。"""
    if llm is not None:
        try:
            pick = llm(str(trait or ""))
        except Exception:  # noqa: BLE001 - llm 是外挂能力，坏了不挡填槽
            pick = None
        if isinstance(pick, str) and pick in schema:
            return pick
    t = str(trait or "").lower()
    for name, meta in schema.items():
        if any(kw in t for kw in meta.get("match") or ()):
            return name
    return None


# ── 溯源链（trait → 候选 → memory id → 账本行）───────────────────────

def _cands_index(rootp: Path) -> list[dict]:
    """user_candidates 一次读全（含改名终态文件——gates._load_candidate_index
    同款扫描面；本体/正文/源 id 在此归一，门③ 的查重索引不复用——那索引
    按 cand_key 去重，这里要的是每个候选文件的溯源账）。"""
    out = []
    d = rootp / "memories" / "user_candidates"
    if not d.is_dir():
        return out
    for cf in sorted(d.glob("*.md")):
        try:
            fm, body = store.parse_frontmatter(paths.read_text(cf))
        except OSError:
            continue
        out.append({"file": cf.name, "stem": cf.stem, "fm": fm,
                    "trait": paths.norm_text(body)})
    return out


def _is_promoted_form(stem: str, base: str) -> bool:
    """stem 是否 base 的 promoted 改名形态：``base.promoted`` 或
    ``base.promoted.<毫秒戳>``（gates._mark_candidate 改名枚举同款）。其余
    后缀（.rejected/.approved 终态、同名候选恰好以本名为前缀的别的段）一律
    不挂——宽前缀匹配会把别条的晋升账错挂到本候选头上（评审必改 2026-11-23
    低危边界：同名候选先 promoted 后 rejected 时，rejected 文件曾挂上前次
    晋升的 distill_rowid/ts，provenance 失真）。"""
    if not stem.startswith(base + "."):
        return False
    parts = stem[len(base) + 1:].split(".")
    return parts[0] == "promoted" and all(p.isdigit() for p in parts[1:])


def _promote_row_for(stem: str, promote_rows: list[dict]) -> dict | None:
    """候选 stem ↔ gate3 promote 账行匹配：promote 行 subject_id = 改名前
    候选名（gates.distill 落账在 _mark_candidate 之前），改名后 stem =
    原名 stem + ".promoted[.<stamp>]"——精确相等（_mark_candidate 改名
    OSError 失败的兜底形态）或终态改名后缀（_is_promoted_form）即同一候选；
    多条取最大 rowid（最新一次晋升）。匹配不到如实返 None。"""
    best = None
    for r in promote_rows:
        if stem == r["stem"] or _is_promoted_form(stem, r["stem"]):
            if best is None or r["rowid"] > best["rowid"]:
                best = r
    return best


def _chains(rootp: Path, conn) -> tuple[list[dict], list[dict]]:
    """溯源链一次扫全：返回 (chains, unattributed)。

    chain = {key, slot, value, truth, confidence, memory_id, candidate,
             ledger_rowid, distill_rowid, ts}——value 取 USER.md 真相行
    （FS 真相优先），链四要素（候选/条目/gate1 ADD 行/gate3 promote 行）
    缺一即落 unattributed（构造性 provenance 保证，见模块 docstring）。"""
    items = {}
    from . import root as rootmod
    for it in rootmod.Root(rootp).items():
        items[it["name"]] = it
    cands = _cands_index(rootp)
    # gate1 ADD 行（memory id → 首个 ADD 账行）与 gate3 promote 行（候选名）
    adds: dict[str, dict] = {}
    for rid, sid, ts in conn.execute(
            "SELECT rowid, subject_id, ts FROM ledger_events "
            "WHERE gate='gate1' AND action='ADD' ORDER BY rowid"):
        adds.setdefault(str(sid or ""), {"rowid": int(rid), "ts": str(ts or "")})
    promote_rows = [{"rowid": int(rid), "stem": str(sid or "")[:-3]
                     if str(sid or "").endswith(".md") else str(sid or ""),
                     "ts": str(ts or "")}
                    for rid, sid, ts in conn.execute(
            "SELECT rowid, subject_id, ts FROM ledger_events "
            "WHERE gate='gate3' AND action='promote' ORDER BY rowid")]
    # USER.md 真相行 ↔ 候选对表（gates._cand_key 单源：门③ 查重用什么键，
    # 这里就用什么键——双口径必漂移）
    truth: dict[str, str] = {}
    try:
        entries, _nl = gates._read_l1(rootp / "memories" / "USER.md")
    except OSError:
        entries = []
    matched_keys: set[str] = set()
    for e in entries:
        k = gates._cand_key(e)
        if k and k not in truth:
            truth[k] = e

    chains, unattr = [], []
    for c in cands:
        trait = c["trait"]
        if not trait:
            continue
        source = str(c["fm"].get("source") or "")
        it = items.get(source)
        add = adds.get(source)
        if it is None or add is None:
            unattr.append({"key": "", "trait": trait[:60],
                           "why": "source-gone" if it is None else "no-add-row",
                           "candidate": c["file"]})
            continue
        fm = it["fm"] or {}
        k = key_of(fm.get("peer"), fm.get("scope"))
        ck = gates._cand_key(trait)
        truth_hit = truth.get(ck)
        if truth_hit is not None:
            matched_keys.add(ck)
            value, is_truth = truth_hit, True
        else:
            value, is_truth = trait, False
        corr = 0
        try:
            corr = int(str(c["fm"].get("corroborate") or "0"))
        except ValueError:
            corr = 0
        if is_truth:
            conf = min(CONF_CAP, CONF_TRUTH_BASE + CONF_CORROB_STEP * max(0, corr - 1))
        else:
            conf = CONF_OBSERVING
        pr = _promote_row_for(c["stem"], promote_rows)
        chains.append({"key": k, "slot": None, "value": value,
                       "truth": is_truth, "confidence": round(conf, 2),
                       "memory_id": source, "candidate": c["file"],
                       "ledger_rowid": add["rowid"],
                       "distill_rowid": (pr or {}).get("rowid"),
                       "ts": (pr or {}).get("ts") or add["ts"]})
    # USER.md 真相行没有候选可对表的（手写行/候选已丢失）→ 如实留账，不进字段
    for ck, e in truth.items():
        if ck not in matched_keys:
            unattr.append({"key": "", "trait": e[:60], "why": "no-candidate",
                           "candidate": ""})
    return chains, unattr


# ── 字段装配（链 → 槽位字段 → 矛盾旗标）──────────────────────────────

def _fields_of(chains: list[dict], key: str, schema: dict) -> tuple[dict, list]:
    """一个键的链 → 槽位字段。配不进任何槽的链落 unmatched（缺口清单，
    供人审对读——提案通道在睡眠引擎 profile 作业，本模块不写 dream_queue）。
    矛盾旗标复用 contradiction.detect 单源信号（伪条目 scope=键|槽——只有
    同键同槽的值对才枚举，跨槽不判矛盾），truth+观察值同列（候选带不是
    裁决，但旗标本就是「提请人审注意」不是改写）。"""
    per_slot: dict[str, list[dict]] = {}
    unmatched = []
    for ch in chains:
        if ch["key"] != key:
            continue
        slot = fill_slot(ch["value"], schema)
        if slot is None:
            unmatched.append({"trait": ch["value"][:60],
                              "memory_id": ch["memory_id"]})
            continue
        ch["slot"] = slot
        per_slot.setdefault(slot, []).append(ch)
    fields: dict[str, dict] = {}
    for slot in sorted(per_slot):
        rows = per_slot[slot]
        pseudo = [{"id": ch["memory_id"], "scope": "%s|%s" % (key, slot),
                   "body": ch["value"], "fm": {}} for ch in rows]
        flags = contradiction.detect(pseudo)
        fields[slot] = {
            "values": [{"value": ch["value"], "truth": ch["truth"],
                        "confidence": ch["confidence"],
                        "provenance": {"memory_id": ch["memory_id"],
                                       "ledger_rowid": ch["ledger_rowid"],
                                       "distill_rowid": ch["distill_rowid"],
                                       "candidate": ch["candidate"],
                                       "ts": ch["ts"]}}
                       for ch in sorted(rows, key=lambda c: (not c["truth"],
                                                             -c["confidence"],
                                                             c["memory_id"]))],
            "contradicted": bool(flags),
            "contradictions": [{"pair": [f["a"], f["b"]],
                                "signal": f["signal"], "score": f["score"],
                                "evidence": f["evidence"]} for f in flags],
        }
    return fields, unmatched


# ── rebuild（派生缓存装配：全量 / 脏键增量）──────────────────────────

def _attr_key_of_row(subject: str, cands_by_stem: dict, items: dict) -> str | None:
    """账本行主语 → (peer, project) 键：主语是候选名（promote/rejected 行
    subject=候选名，含改名前形态）走候选→source→条目；主语是条目名
    （candidate/skip 行 subject=memory id）直走条目。都归不了 → None
    （孤儿行计数，不强归——强归会把脏键算错）。"""
    s = str(subject or "")
    stem = s[:-3] if s.endswith(".md") else s
    c = cands_by_stem.get(stem)
    if c is None:
        for stem2 in sorted(cands_by_stem):
            if stem2.startswith(stem + "."):
                c = cands_by_stem[stem2]
                break
    src = str((c or {}).get("fm", {}).get("source") or "") if c else s
    it = items.get(src)
    if it is None:
        return None
    fm = it["fm"] or {}
    return key_of(fm.get("peer"), fm.get("scope"))


def _diff_fields(old: dict, new: dict) -> list[dict]:
    """新旧字段 → diff 变更行（时间线的「diff」）。同一 memory_id 的值文本
    变了记 update（带 old/new），新增记 add，消失记 remove——按
    (slot, memory_id) 对账，值序无关。"""
    def _flat(fields):
        out = {}
        for slot, f in (fields or {}).items():
            for v in f.get("values") or []:
                mid = (v.get("provenance") or {}).get("memory_id") or ""
                out[(slot, str(mid))] = str(v.get("value") or "")
        return out
    fo, fn = _flat(old), _flat(new)
    changes = []
    for k in sorted(set(fo) | set(fn)):
        slot, mid = k
        if k not in fo:
            changes.append({"slot": slot, "op": "add", "memory_id": mid,
                            "new": fn[k]})
        elif k not in fn:
            changes.append({"slot": slot, "op": "remove", "memory_id": mid,
                            "old": fo[k]})
        elif fo[k] != fn[k]:
            changes.append({"slot": slot, "op": "update", "memory_id": mid,
                            "old": fo[k], "new": fn[k]})
    return changes


def rebuild(root, full: bool = False, llm=None) -> dict:
    """装配 profile.json 派生缓存（门③ 蒸馏后的重装通道）。

    - ``full=True``（或缓存缺席/损坏）：全量——全部溯源链重建全部键；
    - 缺省增量：只重装「账本增量（rowid > 缓存水位）归属到的脏键」——水位
      扫 **gate3 全部行**（promote/reject 等蒸馏增量）+ **gate1 UPDATE 行**
      （自述归属变更通道，评审必改 2026-11-23：peer/scope 改写只落 gate1
      UPDATE 账行，此前水位只扫 gate3 对它全盲——改归属后旧键画像永驻、
      新键 no-profile）。UPDATE 行的新键照 _attr_key_of_row 归属；**旧键**
      从缓存画像的 provenance.memory_id 反查（账行不记旧归属——缓存是唯一
      记住「这个 memory_id 曾归属哪键」的面），新旧一并标脏。归属不了的行
      计 orphan 不强归（脏键算错比多装一个键贵——多装是浪费，算错是脏画
      像）。零新行 → idle 零写（水位也不动）；
    - 冷重建的时间线（同评审必改，docstring「逐键一致」的例外项）：timeline
      只能由 diff 再生、真相源里没有——缓存仍在场（schema 指纹变更/full 触
      发的冷重建）时旧时间线照携带（对着旧字段算 diff，remove/add 如实记
      账）；缓存缺席（unlink/损坏）时间线无处再生，从零开始。

    已知边界（如实登记）：链扫描（_chains）是候选/条目/账本各一遍的全量
    读——增量省的是各键的槽位派生与写面，不是链扫描；大根上链扫描的成本
    挂 bench 后继批，装配判据（p50 ≤50ms）量的是 assemble 缓存读面，不受
    本边界影响。
    """
    t0 = time.perf_counter()
    if _readonly(root):
        return _readonly_payload(root)
    rootp = _root_path(root)
    from . import ledger
    conn = ledger.open_ro(rootp / "eco.db")
    if conn is None:
        return {"ok": False, "reason": "no-ledger"}
    try:
        schema = load_schema(root)
        cache = _read_json(profile_path(root))
        # schema 指纹：人审生效（review 写 schema.json）改变填槽结果，但 gate3
        # 账本增量不感知它——缓存记 schema 指纹，变了即全键重装（schema 驱动
        # 的填槽是全键语义，不是单键语义；指纹一致才走脏键增量）。
        schema_fp = paths.fingerprint(
            json.dumps(schema, ensure_ascii=False, sort_keys=True))
        cold = full or cache is None \
            or not isinstance(cache.get("profiles"), dict) \
            or cache.get("schema_fp") != schema_fp
        try:
            maxrow = int(conn.execute(
                "SELECT coalesce(max(rowid), 0) FROM ledger_events "
                "WHERE gate='gate3'").fetchone()[0] or 0)
        except Exception:  # noqa: BLE001 - 账本查询失败按空账处理（派生面零写）
            maxrow = 0
        chains, unattr = _chains(rootp, conn)
        orphan_rows = 0
        attr_rows = 0
        if cold:
            dirty = sorted({ch["key"] for ch in chains})
            wm = maxrow
        else:
            wm = int(cache.get("watermark") or 0)
            dirty = set()
            cands_by_stem = {c["stem"]: c for c in _cands_index(rootp)}
            from . import root as rootmod
            items = {it["name"]: it for it in rootmod.Root(rootp).items()}
            # gate1 UPDATE 归属变更通道（评审必改 2026-11-23，见 docstring）：
            # 旧键从缓存画像的 provenance.memory_id 反查——先建反查索引。
            mid_keys: dict[str, set] = {}
            for pk, prof in (cache.get("profiles") or {}).items():
                for f in (prof.get("fields") or {}).values():
                    for v in f.get("values") or []:
                        mid = str((v.get("provenance") or {}).get("memory_id")
                                  or "")
                        if mid:
                            mid_keys.setdefault(mid, set()).add(pk)
            max_upd = wm
            for rid, subject in conn.execute(
                    "SELECT rowid, subject_id FROM ledger_events "
                    "WHERE gate='gate1' AND action='UPDATE' AND rowid > ? "
                    "ORDER BY rowid", (wm,)):
                attr_rows += 1
                max_upd = max(max_upd, int(rid))
                k = _attr_key_of_row(str(subject or ""), cands_by_stem, items)
                if k is None and str(subject or "") not in mid_keys:
                    orphan_rows += 1
                    continue
                if k is not None:
                    dirty.add(k)
                dirty |= mid_keys.get(str(subject or ""), set())
            for rid, subject in conn.execute(
                    "SELECT rowid, subject_id FROM ledger_events "
                    "WHERE gate='gate3' AND rowid > ? ORDER BY rowid", (wm,)):
                k = _attr_key_of_row(str(subject or ""), cands_by_stem, items)
                if k is None:
                    orphan_rows += 1
                    continue
                dirty.add(k)
            dirty = sorted(dirty)
            if not dirty and maxrow <= wm and max_upd <= wm:
                elapsed = round((time.perf_counter() - t0) * 1000, 2)
                return {"ok": True, "idle": True, "cold": False,
                        "rebuilt": [], "watermark": wm,
                        "orphan_rows": 0, "attribution_updates": 0,
                        "elapsed_ms": elapsed}
            wm = max(wm, maxrow, max_upd)
        now = paths.now()
        # 冷重建的时间线延续（评审必改 2026-11-23，见 docstring）：缓存仍在场
        # 时旧 timeline 照携带（对着旧字段算 diff）；缓存缺席从零开始。冷档只
        # 保留本轮重建的键——缓存里链已消失的旧键不携带（陈旧画像不续命）。
        old_profiles = dict((cache or {}).get("profiles") or {})
        profiles = ({k: v for k, v in old_profiles.items() if k in set(dirty)}
                    if cache is not None and cold else
                    {} if cold else dict(old_profiles))
        for k in dirty:
            peer, _, project = k.partition("|")
            fields, unmatched = _fields_of(chains, k, schema)
            old = profiles.get(k) or {}
            changes = _diff_fields(old.get("fields") or {}, fields)
            timeline = list(old.get("timeline") or [])
            if changes:
                timeline.append({"ts": now, "watermark": wm, "changes": changes})
            profiles[k] = {
                "peer": peer, "project": project,
                "watermark": wm, "rebuilt_at": now,
                "fields": fields,
                "unmatched": unmatched,
                "timeline": timeline[-TIMELINE_KEEP:],
            }
        out = {"schema_version": PROFILE_SCHEMA, "watermark": wm,
               "schema_fp": schema_fp,
               "rebuilt_at": now, "profiles": profiles,
               "unattributed": unattr[:UNATTR_KEEP]}
        p = profile_path(root)
        p.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(p, json.dumps(out, ensure_ascii=False, indent=2))
        paths.sync_writes()
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        return {"ok": True, "cold": cold, "rebuilt": dirty,
                "keys": len(profiles), "watermark": wm,
                "orphan_rows": orphan_rows, "attribution_updates": attr_rows,
                "unattributed": len(unattr), "elapsed_ms": elapsed}
    finally:
        conn.close()


# ── assemble（装配读面；⑥ ACL 联动）─────────────────────────────────

def assemble(root, peer, project, *, subject: str | None = None) -> dict:
    """装配一个 (peer, project) 键的画像（延迟轴的计量面：一次调用返回
    装配好的画像 dict——同轴 supermemory profile API 形状；只读缓存，绝不
    在读路径上重装——重装是 rebuild 的事，读路径带写是延迟抖动源）。

    ⑥ ACL 联动：subject 经 root.acl_allows(…, "read") fail-closed 判定
    （acl.json 在场即显式声明模式：无 allow 命中=拒，deny 优先）。"""
    rootp = _root_path(root)
    from . import root as rootmod
    if not rootmod.acl_allows(rootp, subject, "read"):
        return {"ok": False, "denied": True, "subject": subject,
                "action": "read", "key": key_of(peer, project)}
    cache = _read_json(profile_path(rootp))
    if cache is None:
        return {"ok": False, "reason": "no-cache", "key": key_of(peer, project),
                "hint": "persona.rebuild(root) 先建派生缓存"}
    k = key_of(peer, project)
    prof = (cache.get("profiles") or {}).get(k)
    if prof is None:
        return {"ok": False, "reason": "no-profile", "key": k}
    return {"ok": True, "key": k,
            "peer": prof.get("peer"), "project": prof.get("project"),
            "fields": prof.get("fields") or {},
            "unmatched": prof.get("unmatched") or [],
            "timeline": (prof.get("timeline") or [])[-10:],
            "rebuilt_at": prof.get("rebuilt_at"),
            "watermark": prof.get("watermark")}


# ── review（schema 自扩展的人审生效面；睡眠引擎提案的消费者）─────────

def review(root, decision: str, reviewer: str = "", note: str = "") -> dict:
    """人审一条画像提案（dream_queue job="profile"，claim-once 单条领班）。

    approve → 提案主语（候选名或 memory id）的 trait 落 schema.json 扩展
    字段（字段名=trait 检索词 slug，match=词面检索词 retrieve.terms 单源）
    ——人审生效即 schema 自扩展；reject → 拒绝名单（同提案键不复活：
    dream INSERT OR IGNORE 同键幂等，本名单是人审语义的存证面）。
    trait 源已丢失的提案如实报 applied=False（不虚构字段）。

    写者锁（评审必改 2026-11-23，instinct.review 同款）：schema.json 是
    **读-改-写增量面**（整文件原子写不救并发——两个并发 review 的后写者整
    文件覆盖前写者，已批准扩展字段静默丢失且提案已被 complete 标完成、
    丢失无账），持 proclock「gate」锁串行化；被挡零消费退出（提案留队）。
    """
    if decision not in ("approve", "reject"):
        return {"ok": False, "error": "bad-decision",
                "detail": "决策只认 approve|reject"}
    if not str(reviewer or "").strip():
        return {"ok": False, "error": "no-reviewer",
                "detail": "人审必须带 reviewer（skills.review 同款语义）"}
    if _readonly(root):
        return _readonly_payload(root)
    rootp = _root_path(root)
    from . import proclock
    lock = proclock.acquire(rootp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "error": "locked", "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        return _review_locked(rootp, decision, reviewer, note)
    finally:
        proclock.release(rootp, "gate")


def _review_locked(rootp, decision: str, reviewer: str, note: str) -> dict:
    """人审写面（持「gate」锁内执行：claim→schema 读-改-写→complete 同锁）。"""
    from . import ledger
    conn = ledger.open_rw(rootp / "eco.db")
    try:
        if not dream.ensure(conn):
            return {"ok": False, "error": "dream-unavailable"}
        c = dream.claim(conn, job="profile", limit=1)
        if not c.get("ok") or not c.get("count"):
            return {"ok": True, "processed": 0, "claim": c.get("claim", "")}
        item = c["items"][0]
        schema_doc = _read_json(schema_path(rootp)) or {}
        fields = dict(schema_doc.get("fields") or {})
        rejected = dict(schema_doc.get("rejected") or {})
        applied, field_name = False, ""
        if decision == "approve":
            trait = _trait_of_proposal(rootp, item)
            if trait:
                # 幂等人审：同一 trait 的扩展槽已存在（同一事实会从候选名与
                # memory id 两个主语各来一条提案——dream 逐主语出提案的口径）
                # 不再造重复槽，回执带既有槽名与 applied=False。判同按 **全
                # 文精确相等**（schema.json 里存 trait 全文）——旧判据
                # title==trait[:40] 是前缀截断面：两个前 40 字符相同的不同
                # trait 会被误判成同槽（第二个永不登记，评审必改 2026-11-23
                # 低危边界）；存量无 trait 全文的条目只在 trait ≤40（截断无
                # 歧义）时才以 title 兜底判同。
                existing = next((n for n, m in fields.items()
                                 if str(m.get("trait") or "") == trait
                                 or (len(trait) <= 40
                                     and str(m.get("title") or "") == trait)), "")
                if existing:
                    field_name, applied = existing, False
                else:
                    field_name = _slot_name_for(trait, set(fields) | set(CORE_SLOTS))
                    if field_name:
                        kws = []
                        for t in retrieve.terms(trait):
                            t = str(t).lower()
                            if t and t not in kws:
                                kws.append(t)
                        fields[field_name] = {
                            "title": trait[:40], "trait": trait, "match": kws[:5],
                            "approved_by": str(reviewer), "decided_at": paths.now(),
                            "note": str(note or "")[:200],
                            "proposal": item["key"], "kind": item["kind"]}
                        applied = True
        else:
            rejected[item["key"]] = {"reviewer": str(reviewer),
                                     "note": str(note or "")[:200],
                                     "decided_at": paths.now()}
            applied = True
        doc = {"schema_version": SCHEMA_VERSION, "fields": fields,
               "rejected": rejected}
        p = schema_path(rootp)
        p.parent.mkdir(parents=True, exist_ok=True)
        paths.write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=2))
        paths.sync_writes()
        dream.complete(conn, c["claim"])
        return {"ok": True, "processed": 1, "decision": decision,
                "applied": applied, "field": field_name,
                "proposal": item, "reviewer": str(reviewer)}
    finally:
        conn.close()


def _trait_of_proposal(rootp: Path, item: dict) -> str:
    """提案主语 → trait 文本：主语是候选名（含改名前形态）读候选正文；
    是 memory id 读条目正文。都取不到返回 ""（上游如实报 applied=False）。"""
    subject = str(item.get("subject_id") or "")
    stem = subject[:-3] if subject.endswith(".md") else subject
    for c in _cands_index(rootp):
        if c["stem"] == stem or c["stem"].startswith(stem + "."):
            return c["trait"]
    from . import root as rootmod
    it = rootmod.Root(rootp).item(subject)
    if it is not None:
        return paths.norm_text(it["body"])
    return ""


def _slot_name_for(trait: str, taken: set[str]) -> str:
    """trait → 扩展字段名：检索词 slug（retrieve.terms 单源），冲突追加
    序号。全空（trait 无可留词）→ ""（上游如实报不虚构）。"""
    base = "-".join(str(t) for t in retrieve.terms(str(trait or ""))[:3])
    base = re.sub(r"[^a-z0-9_-]+", "-", base.lower()).strip("-_")[:32]
    if not base:
        return ""
    name = base
    n = 2
    while name in taken:
        name = "%s-%d" % (base, n)
        n += 1
    return name
