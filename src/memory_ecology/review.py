"""review —— 记忆编辑与人工修正（⑲ 机制层：review inbox 统一入口 +
expected_version CAS + terminal states + 高危类型强制人审 + 延迟选项；
M8-G2-4）。

蓝图 §4⑲（上限表·⑲）的机制行逐条落点：

  · **review inbox 统一入口**：记忆的**编辑提案**（改正文 / 改 frontmatter
    键值——纠错、补充、措辞修正）不再各自私走 ``root.write_item``（那绕开
    账本与人审，且并发编辑互相覆盖），全部落本模块的提案队列
    ``.eco/review/*.md``（FS 真相源，skills/instinct 同款纪律），``inbox``
    一张清单、``decide`` 一个裁决口——统一入口指**写面**（生效只此一处），
    各来源的清单视图照旧可用。
  · **expected_version CAS**（乐观并发=revision 字段 CAS）：条目 frontmatter
    带 ``revision`` 计数（apply 一次 +1）；提案落单时**捕获当时的 revision**
    作为 expected_version，approve 写点现对账——盘上 revision ≠ expected
    即拒（version-mismatch，零写入）：两个编辑窗口并发时，后到的提案拿着
    旧相来翻状态会把先到窗口的编辑整个踩掉（check-then-act 的版本错位在
    写点显式炸响，而不是静默覆盖）。CAS 与写者锁（proclock「gate」，与
    四门/dream/skills.review 同一位写者排队）各管一段：锁串行化**写入**，
    CAS 拒绝**逻辑错位**——锁内竞态窗已收口，锁外（提案落单到裁决之间
    的人审时间窗）的漂移只有 CAS 拦得住。
  · **terminal states（记 reason）**：approved/rejected 是终态——终态提案
    不可再裁决（再批/再驳一律拒绝，exit 5），拒绝回执带 ``reason`` 位
    （{decision, reviewer, note, at} 四件）——「为什么不可改」对人审面
    可见，不是裸 not-pending 码。修订走**新提案**（re-propose 捕获新
    revision，旧提案留档零删除——V3 永不物理删除对提案面同样成立）。
  · **高危类型强制人审**：目标条目是 pinned（门④ 人工保留区）、fm_patch 触
    治理键（scope/pin/status——值变更即高危，_HIGH_RISK_FM_KEYS 对称闸）、
    或新正文
    过 ``pii.scan_credentials`` 命中（凭据原文差点从编辑口进库）的提案为
    高危——approve 必须带显式 reviewer（匿名/缺省一律拒绝）；且落账后须
    过**延迟窗**（defer_hours）方可 approve。reject 不受限（驳回零生效面）。
    单人维护者批判（蓝图⑲注「批判成立」）的四件缓解：裁决全落回执可审计
    （reviewer/note/at 进提案文件+账行）+ 可逆（apply 改 frontmatter/正文
    不删文件、旧版内容留账 note 可重放）+ 独立红线检查器在写入侧（pii.
    scan_credentials 现扫，命中即拒）+ 延迟选项（本模块 defer 窗）。
  · **延迟选项**：提案落账（created）后不足 defer_hours 小时不许 approve
    （「提案落账 24h 后方可 apply，默认可配」）。defer 读 eco.toml
    ``[review] defer_hours``（0=关闭；负值/坏值回缺省 24——
    config.effective_gate_stale_days 的「配错不炸门」姿态）。**不改
    config.py**（routes.py 同款裁决：`[review]` 段内键名 defer_hours 归一
    后只剩短名、config 扁平模型装不下段语义；路径口径仍走
    config.toml_path 单源），坏段 fail-open 回缺省。

账面（不扩 ledger ACTIONS 枚举——models.py/skills.py 同款红线，CHECK 世代
冻结的新动作 INSERT 即拒）：提案生命周期落 ``review_log`` 兼容视图？
不——propose/decide 的账行落 **gate4 既有动作枚举**走不通（枚举里没有
edit-approve）。处置：编辑生效走 gate1 ``UPDATE`` 行（内容变更的既有动作，
rel 触发器/门③ 增量按既有口径消费——编辑在账面上与门① UPDATE 归属变更
同形可审计）；提案自身的生命周期账（propose/裁决/拒收）落**本模块私有账**
``.eco/review/inbox_log.jsonl``（append-only JSONL，dream_queue 的「提案
工作台不是账」同款口径——私有遥测不进 ledger_events），单写入方（gate 锁）
下追加，读面全量重放。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import paths, pii, store

SCHEMA = "review/1"              # 提案文件格式版本（改布局必 bump）
REVISION_KEY = "revision"        # 条目 frontmatter 的乐观并发计数键
DEFER_HOURS_DEFAULT = 24.0       # 延迟窗缺省（小时；蓝图⑲「24h 后方可 apply」）
TERMINAL_STATES = ("approved", "rejected")
STATUSES = ("pending", "approved", "rejected")   # 提案状态枚举（pending 非终态）
DECISIONS = ("approve", "reject")
_MAX_NOTE = 200                  # note/reason 截断（store.one_line 前的语义上限）

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")   # 条目名 → 提案文件名段的安全化

_INBOX_DIR = ".eco/review"
_INBOX_LOG = "inbox_log.jsonl"

# patch-only 提案的正文占位符（propose 写 / decide 读同一常量——字面量散落
# 两处曾漂移出探针实证的正文污染：fm_patch-only 提案 approve 后哨兵+op 块
# 整段进了条目正文）。
_BODY_UNCHANGED = "（正文未变更）"

# fm_patch 治理键对称闸（⑲ 高危面对称扩展）：这批 frontmatter 键是治理轴，
# 编辑口改它们就是改治理语义——scope 是圈域授权轴（隔离矩阵的判定键），
# local→global 是「一圈内可见」到「全圈可见」的单向放宽；pin 是门④ 人工
# 保留区的提权位（--set pin=true 给非钉条目上钉＝绕过门④ 否决通道）；
# status 是生命周期轴（archived/active 归属由门④ 账面说了算）。**任何**
# 值变更（含收窄/摘钉——该走对应治理通道，编辑口静默改同样撕裂账）都按
# 高危档强制人审。评审必改 2026-11-27：此前只有 scope 有对称闸，pin/status
# 的 patch 零闸直达生效面（new_fm.update(patch) 无条件覆盖）。
_HIGH_RISK_FM_KEYS = {"scope": "scope-change",
                      "pin": "pin-change",
                      "status": "status-change"}


def _strip_op_block(text: str) -> str:
    """剥提案正文段尾部的暂存 op 块 → 纯新正文（与 propose 的指纹输入同体）。

    propose 把 fm_patch 平铺成 ``op.key: value`` 行 append 在正文段尾（前导
    空行 + ``---`` 分隔）；decide 读回时剥掉这一段——指纹重算与生效面都只
    认纯正文（op 块是暂存载荷，不是正文内容；op_keys 白名单解析在剥块后的
    同一份行表上逐键取）。"""
    marker = "\n\n---\n\n"
    i = text.find(marker)
    return text[:i] if i >= 0 else text


# ── 根与路径 ──────────────────────────────────────────────────────────

def _root_path(root) -> Path:
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（skills._readonly 同款）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        return bool(rootmod.Root(_root_path(root)).open(create=False).readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def inbox_dir(root) -> Path:
    """提案真相源目录：``<root>/.eco/review/``（.eco 协调区——编辑提案没过
    人审不是记忆，skill_dir 同款口径）。"""
    return _root_path(root) / _INBOX_DIR


def _log_path(root) -> Path:
    return inbox_dir(root) / _INBOX_LOG


# ── 条目 revision（CAS 的版本源）──────────────────────────────────────

def entry_revision(item: dict) -> int:
    """条目当前 revision（fm 缺位/手编非数值按 0 处理——旧条目没有这个键，
    0 是「从未经编辑口改过」的规范初态，首次编辑提案的 expected_version 也
    是 0，两侧同构）。"""
    try:
        return int(str(item.get("fm", {}).get(REVISION_KEY) or "0").strip() or 0)
    except (TypeError, ValueError):
        return 0


def _revision_of_path(root, target: str) -> int:
    """按名取条目现 revision；条目缺失/损坏 → -1（哨兵：CAS 必拒——目标
    都不在了，旧相提案不许在其上落笔）。"""
    from . import root as rootmod
    r = root if hasattr(root, "item") else rootmod.Root(_root_path(root)).open(create=False)
    it = r.item(str(target or "").strip())
    return -1 if it is None else entry_revision(it)


# ── 提案文件的读写 ────────────────────────────────────────────────────

def _proposal_id(target: str, revision: int, body: str, now: str,
                 patch: dict | None = None, high_risk: list[str] | None = None
                 ) -> str:
    """提案身份（确定性指纹）：目标+基相+新内容+**补丁面+高危判定**——同提案
    重放同 id（幂等面）。

    时刻口径勘误（评审必改 2026-11-26：注释曾称「时间戳不入 key（同窗重放
    不双行）」与实现矛盾——``now`` 实际在指纹域）：同**秒**内重放同 id（
    同窗不双行成立）；跨秒重提同内容 = 新提案新 id——跨秒重放会开出双
    pending（fail-closed 噪音面：两条都要人审，旧条不裁决即滞留；按设计
    「修订走新提案」的语义，重提本就该是新提案，如实登记不再称全窗幂等）。

    patch/high_risk 入指纹域（评审必改 2026-11-25）：提案文件只被本模块写
    的假设挡不住盘上手编——high_risk 不入指纹时，手编提案文件抹掉
    high_risk 行即可把 pinned 目标的提案洗成低危、跳过人审/延迟窗（裁决面
    risk 从提案文件读，文件被改判定跟着改）。指纹对上才认提案面。"""
    patch_canon = json.dumps(patch or {}, sort_keys=True, ensure_ascii=False)
    return "rev-" + paths.fingerprint("review", SCHEMA, target, revision,
                                      body, now, patch_canon,
                                      ",".join(sorted(high_risk or [])))[:12]


def _safe_target(target: str) -> str:
    """条目名 → 提案文件名段（名字来自 root.item 的 _SAFE_ID 域，本函数是
    提案文件拼路径的防御纵深——伪造 target 带路径段时文件名被安全化，带不
    出 inbox_dir；与 skills._SKILL_ID_RE 的 fail-closed 同方向）。"""
    return _SAFE_NAME_RE.sub("_", str(target or "").strip())[:60] or "unnamed"


def _load_all(root) -> tuple[list[dict], list[dict]]:
    """全部提案（按 id 序）→ (proposals, damaged)。

    坏文件跳过不猜不删但必须可见（skills._load_all 的 H2 纪律）——编辑提案
    从 inbox 无痕消失即人审面失明。"""
    d = inbox_dir(root)
    if not d.is_dir():
        return [], []
    out, damaged = [], []
    for p in sorted(d.glob("rev-*.md")):
        try:
            fm, body = store.parse_frontmatter(
                paths.read_text(p, strict=True))
        except (OSError, ValueError):
            damaged.append({"file": p.name, "why": "read-failed"})
            continue
        if fm.get("schema") != SCHEMA:
            damaged.append({"file": p.name, "why": "schema-mismatch"})
            continue
        out.append({"fm": fm, "body": body, "path": p})
    return out, damaged


# ── 配置（延迟窗；[review] 段自解析——routes.py 同款裁决）────────────

def defer_hours(root) -> float:
    """延迟窗（小时）：eco.toml ``[review] defer_hours`` 覆盖；0=关闭；
    负值/坏值回缺省 24（不炸门，回缺省）。**不改 config.py**——模块
    docstring「配置」节的裁决：段内短名在 config 扁平模型里装不下，
    config.toml_path 仍作路径单源。"""
    p = _root_path(root) / "configs" / "eco.toml"
    try:
        import tomllib
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFER_HOURS_DEFAULT
    seg = data.get("review") if isinstance(data, dict) else None
    raw = seg.get("defer_hours") if isinstance(seg, dict) else None
    try:
        out = float(raw)
    except (TypeError, ValueError):
        return DEFER_HOURS_DEFAULT
    return out if out >= 0 and out == out else DEFER_HOURS_DEFAULT


# ── 高危判定 ──────────────────────────────────────────────────────────

def is_high_risk(root, item: dict, new_body: str,
                 fm_patch: dict | None = None) -> list[str]:
    """提案高危面（任一命中即高危，返回命中理由清单）：
      · 目标条目 pinned（门④ 人工保留区——人对遗忘曲线的否决被编辑口改写
        需要过人，不是机器可以顺手翻的位）；
      · 新正文命中凭据模式（pii.scan_credentials——编辑口不许成为凭据入库
        的旁路；命中**位置不回显**，pii 同款纪律）；
      · fm_patch 触治理键（scope/pin/status——对称闸，见 _HIGH_RISK_FM_KEYS
        注；评审必改 2026-11-25 scope 先行，2026-11-27 扩到 pin/status：
        fm_patch-only 提案无新正文、凭据扫描扫不到它，治理键变更此前零闸）；
        任何治理键值变更都判高危，对称闸不猜方向。
    """
    out: list[str] = []
    if str(item.get("fm", {}).get("pin") or "").strip().lower() in ("true", "1", "yes"):
        out.append("pinned")
    if pii.scan_credentials(new_body or ""):
        out.append("credential")
    patch = fm_patch or {}
    # fm_patch 值面凭据扫描（评审必改 2026-11-25 探针实证：fm_patch={'note':
    # 'password: …'} 曾零拒收落条目 frontmatter——凭据扫描只吃 body，编辑口
    # 的值面旁路；patch 值要写进 frontmatter，与正文同待遇）。
    patch_text = "\n".join("%s: %s" % (k, v) for k, v in sorted(
        (patch or {}).items()))
    if pii.scan_credentials(patch_text):
        out.append("credential")
    for key, reason in _HIGH_RISK_FM_KEYS.items():
        if key in patch:
            cur = str(item.get("fm", {}).get(key) or "")
            if str(patch[key]).strip() != cur.strip():
                out.append(reason)
    return out


# ── 私有账（append-only JSONL）────────────────────────────────────────

def _log(root, event: dict) -> bool:
    """提案生命周期账（propose/approve/reject/reject-写失败各一行）。
    append-only；写失败不炸主流程但**不静默**——返回 bool，调用方回执带
    log_error 位（评审必改 2026-11-25：docstring 承诺过「回执带 log_error」
    而返回 None 零兑现，落账失败时生命周期账静默缺失）。"""
    p = _log_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        import os
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False,
                               sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return True
    except OSError:
        return False


def _propose_event(rp, proposal_id: str) -> dict | None:
    """inbox_log 里本提案的 propose 事件（**带外锚点**，评审必改 2026-11-26
    ——decide 的指纹对账只用提案文件自身字段重算，手编文件连 id 一起重算即
    可自洽洗白；propose 落账的 inbox_log.jsonl 事件是唯一不在提案文件里的
    锚）。取**最后一条** event=propose 且 id 匹配的事件；读失败/无行 → None
    （调用方 fail-closed 拒——propose 账行落不出来的提案不可裁决，propose
    回执的 log_error 位已如实带标）。"""
    p = _log_path(rp)
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    hit = None
    for ln in lines:
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        if (isinstance(ev, dict) and ev.get("event") == "propose"
                and str(ev.get("id") or "") == str(proposal_id or "").strip()):
            hit = ev
    return hit


# ── 统一入口·提案面 ───────────────────────────────────────────────────

def propose(root, target: str, *, body: str | None = None,
            fm_patch: dict | None = None, reason: str = "",
            editor: str = "") -> dict:
    """提一条编辑提案（review inbox 统一入口的**入队面**）。

    ``target``：detail 条目名（root.item 认的名）。``body``（新正文）与
    ``fm_patch``（frontmatter 键值变更——只收标量键，dump_frontmatter 同款
    约束）二选一或同给；全空 = 空提案拒绝。``reason``：为什么改（人读，
    落提案文件与账行）。``editor``：提案人（缺省 "agent"——机器提案形态；
    裁决面才强制人审身份）。

    提案落单时**捕获目标当时 revision** 为 expected_version（CAS 基相）；
    高危面（is_high_risk）当场判定并记进提案——裁决面按此强制人审+延迟窗
    （判定在提案时冻结：凭据扫描的是提案内容本身，裁决时正文不会变）。
    只读根 readonly 先答；写面持 proclock「gate」锁（写者锁，模块 docstring
    「CAS 与锁各管一段」）；被挡 {ok:false, locked:true} 零写入退出。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    target = str(target or "").strip()
    if not target:
        return {"ok": False, "error": "invalid",
                "detail": "propose 需要 target（detail 条目名）", "exit": 2}
    new_body = None if body is None else paths.norm_text(str(body))[:store.BODY_MAX]
    patch = {str(k): v for k, v in (fm_patch or {}).items()}
    if (new_body is None or not new_body) and not patch:
        return {"ok": False, "error": "invalid",
                "detail": "body 与 fm_patch 至少给一个（空提案不收）", "exit": 2}
    bad = [k for k in patch if not str(k).strip() or ":" in k or "\n" in k]
    if bad:
        # 键名注入面（fm 键直接拼 frontmatter 行）：带 ':'/换行的键会在
        # dump_frontmatter 拼行处造假键——fail-closed 拒在落盘前。
        return {"ok": False, "error": "invalid",
                "detail": "fm_patch 键非法（空/带冒号/换行）：%s"
                          % ",".join(bad[:3]), "exit": 2}
    badv = sorted(k for k, v in patch.items()
                  if "\n" in str(v) or "\r" in str(v))
    if badv:
        # 值面同闸（评审必改 2026-11-26 探针实证：键查了换行、值没查——
        # 带换行的值落进 op.<k> 行后读回只剩首行，指纹恒失配提案永卡
        # pending 且报因误导为 proposal-tampered；换行值本身也是 fm 键
        # 注入面——现全靠指纹失配碰巧挡住，fail-closed 拒在落盘前）。
        return {"ok": False, "error": "invalid",
                "detail": "fm_patch 值非法（带换行）：%s"
                          % ",".join(badv[:3]), "exit": 2}
    if new_body == _BODY_UNCHANGED:
        # 哨兵正文（评审必改 2026-11-26：新正文恰等于占位哨兵时，decide
        # 读回无法与 patch-only 的占位哨兵区分 → 指纹恒失配永卡 pending
        # ——哨兵是暂存载荷保留字，不是可提案的正文）。
        return {"ok": False, "error": "invalid",
                "detail": "新正文恰等于占位哨兵（%s）——不可提案；请改写"
                          "正文或走 fm_patch" % _BODY_UNCHANGED, "exit": 2}
    from . import root as rootmod
    r = root if hasattr(root, "item") else rootmod.Root(rp).open(create=False)
    it = r.item(target)
    if it is None:
        return {"ok": False, "error": "target-not-found", "target": target,
                "exit": 2}
    revision = entry_revision(it)
    risk = is_high_risk(r, it, new_body if new_body is not None else it["body"],
                        fm_patch=patch)
    from . import proclock   # 惰性（skills.review 同款——写面才需要）
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "exit": 5}
    try:
        now = paths.now()
        pid = _proposal_id(target, revision,
                           new_body if new_body is not None else "",
                           now, patch=patch, high_risk=risk)
        d = inbox_dir(rp)
        d.mkdir(parents=True, exist_ok=True)
        p = d / ("%s-%s.md" % (pid, _safe_target(target)))
        fm = {
            "schema": SCHEMA, "id": pid, "status": "pending",
            # target 存全名（评审必改 2026-11-26：此前截 60 字符——pid 用全
            # 名算、decide 用截断名重算，61-80 字符（_SAFE_ID 允许 ≤80）的
            # 合法提案指纹恒失配永卡 pending；截断只归文件名 _safe_target
            # 单源，frontmatter 携带对账用的全名）
            "target": target,
            "op": "edit",
            "expected_version": revision,      # ⑲ CAS 基相（落单时冻结）
            "high_risk": ",".join(risk),       # 提案时判定冻结
            "reason": store.one_line(reason, _MAX_NOTE),
            "editor": store.one_line(editor) or "agent",
            "created": now,
            "review_reviewer": "", "review_note": "", "review_at": "",
        }
        if new_body is not None:
            fm["op_body"] = "1"
            if new_body == "":
                fm["op_body_empty"] = "1"   # 显式空正文=清空（不落标记键则
                                            # 读回与 patch-only 占位同形卡死）
        if patch:
            fm["op_keys"] = ",".join(sorted(patch))
        payload = store.dump_frontmatter(
            fm,
            # 新正文放正文段（读侧从 body 位取）；fm_patch 落独立暂存块
            #（frontmatter 只吃标量——patch 逐键平铺成 op.key=<v> 行）。
            # patch-only 提案正文段写占位哨兵（decide 侧按 op_body/op_keys
            # 区分语义，哨兵绝不进条目正文）。
            (new_body if new_body is not None else _BODY_UNCHANGED))
        if patch:
            payload = payload.rstrip("\n") + "\n\n---\n\n" + "\n".join(
                "op.%s: %s" % (k, v) for k, v in sorted(patch.items())) + "\n"
        paths.write_atomic(p, payload)
        paths.sync_writes()   # 屏障：提案文件先落盘，账行后落
        ev = {"ts": now, "event": "propose", "id": pid, "target": target,
              "expected_version": revision, "high_risk": risk,
              "editor": fm["editor"], "reason": fm["reason"]}
        out = {"ok": True, "id": pid, "target": target,
               "expected_version": revision, "high_risk": risk,
               "file": str(p)}
        if not _log(rp, ev):
            out["log_error"] = "inbox-log-write-failed"   # 生命周期账缺口可见
        return out
    finally:
        proclock.release(rp, "gate")


# ── 统一入口·清单面 ───────────────────────────────────────────────────

def inbox(root, status: str | None = None) -> dict:
    """review inbox 清单（统一入口的**读面**）：全部编辑提案按 id 序，
    status 过滤可选；damaged 随行可见（_load_all 的 H2 纪律）。每行带
    expected_version / high_risk / defer 剩余小时（pending 行）——人审面
    「还差多久可 apply」不用自己算。"""
    if status is not None and status not in STATUSES:
        return {"ok": False, "error": "unknown-status",
                "detail": "可用：%s" % ", ".join(STATUSES), "exit": 2}
    entries, damaged = _load_all(root)
    defer = defer_hours(root)
    now = paths.now()
    rows = []
    for e in entries:
        fm = e["fm"]
        if status is not None and fm.get("status") != status:
            continue
        row = {"id": fm.get("id"), "status": fm.get("status"),
               "target": fm.get("target"), "op": fm.get("op"),
               "expected_version": fm.get("expected_version"),
               "high_risk": [s for s in
                             str(fm.get("high_risk") or "").split(",") if s],
               "reason": fm.get("reason"), "editor": fm.get("editor"),
               "created": fm.get("created")}
        if fm.get("status") == "pending":
            created = paths.parse_ts(str(fm.get("created") or ""))
            elapsed = (paths.days_between(created, now) or 0.0) * 24.0 \
                if created is not None else None
            row["elapsed_hours"] = None if elapsed is None else round(elapsed, 2)
            row["defer_remaining_hours"] = (
                None if elapsed is None
                else round(max(0.0, float(defer) - elapsed), 2))
        else:
            row["review"] = {"decision": fm.get("status"),
                             "reviewer": fm.get("review_reviewer"),
                             "note": fm.get("review_note"),
                             "at": fm.get("review_at")}
        rows.append(row)
    return {"ok": True, "count": len(rows), "inbox": rows, "damaged": damaged,
            "defer_hours": defer}


# ── 统一入口·裁决面 ───────────────────────────────────────────────────

def decide(root, proposal_id: str, decision: str, reviewer: str = "",
           note: str = "") -> dict:
    """裁决一条编辑提案（统一入口的**生效面**，review inbox 唯一写生效点）。

    approve = CAS 对账（盘上 revision == expected_version，错位即
    version-mismatch 零写入）→ 高危闸（高危提案 reviewer 必须显式）→
    延迟窗（高危提案 created 未过 defer_hours 拒）→ 应用编辑
    （root.write_item + revision+1 + gate1 UPDATE 账行——内容变更既有动作，
    rel/门③ 按既有口径消费）→ 提案翻 approved（终态）。
    reject = 翻 rejected（终态）留档（零删除），不碰目标条目。

    **terminal states 记 reason**：终态提案的再裁决一律拒绝（exit 5），
    回执带 reason = {decision, reviewer, note, at}——修订走新提案。
    reviewer/note 过 store.one_line（键注入防线，skills.review 同款纪律）。
    只读根 readonly 先答；写面持 proclock「gate」锁（propose 同一把——
    单写入方不变量）。
    """
    import sqlite3   # 账行失败面的异常型（skills.review 同款惰性导入）
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if decision not in DECISIONS:
        return {"ok": False, "error": "unknown-decision",
                "detail": "approve|reject 二选一", "exit": 2}
    from . import ledger, proclock
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "id": proposal_id,
                "exit": 5}
    try:
        return _decide_locked(rp, proposal_id, decision, reviewer, note,
                              ledger)
    finally:
        proclock.release(rp, "gate")


def _decide_locked(rp, proposal_id, decision, reviewer, note, ledger) -> dict:
    """裁决写面（持「gate」锁内执行；锁账由 decide 管）。"""
    import sqlite3   # 账行失败面的异常型（decide 同款惰性导入——本函数自己
                     # 也要接 sqlite3.Error，except 求值发生在触发时刻，惰性
                     # 导入缺席时账行失败路会 NameError 顶掉真实报因）
    entries, damaged = _load_all(rp)
    hit = next((d for d in damaged
                if str(d["file"]).startswith(str(proposal_id))), None)
    if hit is not None:
        return {"ok": False, "error": "proposal-damaged", "id": proposal_id,
                "file": hit["file"], "why": hit["why"], "exit": 2}
    target = next((e for e in entries
                   if e["fm"].get("id") == str(proposal_id or "").strip()),
                  None)
    if target is None:
        return {"ok": False, "error": "proposal-not-found",
                "id": proposal_id, "exit": 2}
    fm = dict(target["fm"])
    status = fm.get("status")
    if status != "pending":
        # ⑲ terminal states（记 reason）：终态不可改判；回执带当时裁决四件。
        return {"ok": False, "error": "terminal", "id": proposal_id,
                "status": status,
                "reason": {"decision": str(fm.get("review_decision")
                                           or status),
                           "reviewer": str(fm.get("review_reviewer") or ""),
                           "note": str(fm.get("review_note") or ""),
                           "at": str(fm.get("review_at") or "")},
                "detail": "终态提案不可改判；修订走新提案（propose）",
                "exit": 5}
    reviewer_line = store.one_line(reviewer)
    note_line = store.one_line(note, _MAX_NOTE)
    now = paths.now()
    risk = [s for s in str(fm.get("high_risk") or "").split(",") if s]
    # 账锚软对账（评审必改 2026-11-26 探针实证：指纹对账只用提案文件自身
    # 字段重算，手编文件连 id 一起重算即自洽洗白——inbox_log 的 propose
    # 事件此前全程不被读）。读到本提案的 propose 事件即对账 high_risk 与
    # target，对不上 = proposal-tampered；事件缺席不挡（inbox_log 落账失败
    # 的提案「主流程照常」是既有契约，propose 回执 log_error 位如实带标，
    # 且下方现场重判是独立兜底）。
    ev = _propose_event(rp, proposal_id)
    if ev is not None and (
            [s for s in (ev.get("high_risk") or []) if s] != risk
            or str(ev.get("target") or "") != str(fm.get("target") or "")):
        return {"ok": False, "error": "proposal-tampered", "id": proposal_id,
                "detail": "提案文件与 inbox_log propose 账锚不一致（高危面/"
                          "目标被手编）——修订走新提案（propose）", "exit": 2}
    # 读回提案载荷（op 面：op_body=1 有新正文；op.* 行是 fm_patch）。
    # patch 解析按**落单时登记的 op_keys 白名单**逐键取——新正文里恰好长着
    # "op.x: y" 形的行不算 patch（提案内容是数据不是指令）。
    # 语义分区（评审必改 2026-11-25）：正文段与补丁块分位承载——op_keys 在场
    # 即 patch-only/混合提案，正文段只认 op_body=1 的显式新正文（占位哨兵
    # 连同 op 块整段是暂存载荷，绝不整段落进条目正文——此前 raw 无 op_body
    # 时被当作新正文，patch-only approve 后哨兵+op 块污染条目，探针实证）。
    raw = target["body"]
    patch: dict = {}
    op_keys = [k for k in str(fm.get("op_keys") or "").split(",") if k]
    if op_keys:
        lines = raw.splitlines()
        for k in op_keys:
            prefix = "op.%s: " % k
            # 取**末个**匹配（评审必改 2026-11-26 第二轮：op 块 append 在
            # 载荷尾部——混合提案新正文恰含 `op.<键>: …` 形的行时，首个
            # 匹配取到正文行而非真 op 行 → 指纹失配卡死且报因误导为手编；
            # op 块在行表末段，末个匹配必是暂存载荷行。fail-closed 形态，
            # 极端构造，仅报因/可裁决面）。
            v = next((ln[len(prefix):] for ln in reversed(lines)
                      if ln.startswith(prefix)), "")
            patch[k] = v
    new_body = None
    if str(fm.get("op_body") or "") == "1":
        # 混合提案（body+fm_patch 同给）：正文段尾部带暂存的 op 块——指纹
        # 重算与生效面都必须用**剥 op 块后的纯正文**（与 propose 指纹同体：
        # 上轮修复曾用含 op 块的 raw 重算，混合提案两侧恒失配 → 双拒
        # proposal-tampered，合法提案永卡 pending，探针实证）。
        # 显式空正文走标记键（评审必改 2026-11-26）：op_body_empty=1 时
        # 正文段是占位哨兵+op 块的暂存载荷，直接认 ""（与 propose 指纹同体
        # ——不做此分支则读回误剥出哨兵/裸 op 块，指纹恒失配永卡 pending）。
        if str(fm.get("op_body_empty") or "") == "1":
            new_body = ""
        else:
            new_body = "" if raw == _BODY_UNCHANGED else _strip_op_block(raw)
    # CAS：盘上现 revision 对账（落单时冻结的 expected_version）——数值形
    # 先验（手编非数值 = proposal-corrupt，A3 契约形态；指纹对账在其后用
    # 同一解析值，两闸不互抢报因）。
    expected = fm.get("expected_version")
    try:
        expected_i = int(str(expected or "0").strip() or 0)
    except (TypeError, ValueError):
        return {"ok": False, "error": "proposal-corrupt", "id": proposal_id,
                "detail": "expected_version 非数值（手编提案文件）", "exit": 2}
    # 提案指纹对账（评审必改 2026-11-25：high_risk 入指纹域的另一半）——
    # 手编提案文件抹掉 high_risk 行 = 同 id 换高危面，裁决前先对回 propose
    # 时冻结的四元组（target/revision/body/patch+high_risk），失配即拒
    # （不猜不洗白——与 patch.apply 的 payload-tampered 同立场）。
    cur_id = _proposal_id(str(fm.get("target") or ""), expected_i,
                          new_body if new_body is not None else "",
                          str(fm.get("created") or ""),
                          patch=patch, high_risk=risk)
    if cur_id != str(fm.get("id") or ""):
        # 报因区分（评审必改 2026-11-26）：载荷读回有损（op 键行缺失/正文位
        # 是占位哨兵——落盘形态在 round-trip 里丢失，propose 面的校验缺口）
        # 与手编（载荷完整、内容被换）分开报——此前一律 proposal-tampered，
        # 合法输入的校验缺口被误报为对抗行为，排障方向误导。
        lossy = any(
            not any(ln.startswith("op.%s: " % k) for ln in raw.splitlines())
            for k in op_keys)
        if not lossy and str(fm.get("op_body") or "") == "1" \
                and not str(fm.get("op_body_empty") or "") == "1" \
                and raw == _BODY_UNCHANGED:
            lossy = True   # op_body 在场但正文位只剩哨兵 = 载荷未回读成功
        return {"ok": False,
                "error": "proposal-payload-unreadable" if lossy
                         else "proposal-tampered",
                "id": proposal_id,
                "detail": ("提案载荷读回有损（op 面不完整——propose 落盘形态"
                           "在 round-trip 里丢失），重提（propose）") if lossy
                          else "提案文件与身份指纹不一致（高危面/载荷被手编）"
                               "——修订走新提案（propose）",
                "exit": 2}
    cur_rev = _revision_of_path(rp, str(fm.get("target") or ""))
    if cur_rev != expected_i:
        return {"ok": False, "error": "version-mismatch", "id": proposal_id,
                "expected_version": expected_i, "revision": cur_rev,
                "detail": "乐观并发冲突：目标条目 revision 已漂移"
                          "（expected_version CAS 必拒）；修订走新提案"
                          "（propose 捕获新基相）", "exit": 5}
    # 高危闸（提案时冻结的 risk + **现场重判并集**，评审必改 2026-11-26：
    # 高危判定此前只认提案文件冻结值——指纹域全来自提案文件自身字段，手编
    # 文件连 id 一起重算即可把 pinned 目标洗成低危匿名 approve（探针实证，
    # 人审与 defer 窗全空穿）。目标条目此刻重载，is_high_risk 现场重判成本
    # 一行——pinned/治理键（scope/pin/status）/凭据四族当场重认，两判并集取严）。
    if decision == "approve":
        from . import root as rootmod
        r = rootmod.Root(rp).open(create=False)
        it = r.item(str(fm.get("target") or ""))
        if it is None:
            return {"ok": False, "error": "target-not-found", "id": proposal_id,
                    "detail": "目标条目已不在（CAS 基相失效）；修订走新提案",
                    "exit": 2}
        live_risk = is_high_risk(
            r, it, new_body if new_body is not None else it["body"],
            fm_patch=patch)
        gate_risk = sorted(set(risk) | set(live_risk))
    else:
        gate_risk = risk
    if decision == "approve" and gate_risk:
        if not reviewer_line:
            return {"ok": False, "error": "reviewer-required",
                    "id": proposal_id,
                    "detail": "高危提案（%s）强制人审：approve 必须带显式 "
                              "reviewer（裁决凭据进 review_reviewer 位）"
                              % ",".join(gate_risk), "exit": 5}
        defer = defer_hours(rp)
        created = paths.parse_ts(str(fm.get("created") or ""))
        if created is not None and defer > 0:
            elapsed = (paths.days_between(created, now) or 0.0) * 24.0
            if elapsed < float(defer):
                return {"ok": False, "error": "defer-not-elapsed",
                        "id": proposal_id, "defer_hours": defer,
                        "elapsed_hours": round(elapsed, 2),
                        "remaining_hours": round(float(defer) - elapsed, 2),
                        "detail": "延迟选项（提案落账 %gh 后方可 apply）："
                                  "还差 %.2fh（0=eco.toml [review] "
                                  "defer_hours 关闭）"
                                  % (float(defer), float(defer) - elapsed),
                        "exit": 5}
    out = {"id": proposal_id, "target": fm.get("target")}
    if decision == "reject":
        fm["status"] = "rejected"
        fm["review_reviewer"] = reviewer_line or "human"
        fm["review_note"] = note_line
        fm["review_at"] = now
        paths.write_atomic(target["path"],
                           store.dump_frontmatter(fm, target["body"]))
        paths.sync_writes()
        out_ret = {"ok": True, **out, "status": "rejected"}
        if not _log(rp, {"ts": now, "event": "reject", "id": proposal_id,
                         "target": fm.get("target"), "reviewer": reviewer_line,
                         "note": note_line}):
            out_ret["log_error"] = "inbox-log-write-failed"
        return out_ret
    # approve：应用编辑 → 终态（目标条目已在上文高危闸前重载；root.item
    # 缺失时 CAS 哨兵 -1 已在上方挡掉）。
    new_fm = dict(it["fm"])
    new_fm.update(patch)
    # 正文三分：显式新正文生效（含显式空正文=清空，op_body_empty 标记键
    # 随行——评审必改 2026-11-26）/ patch-only 保持原正文逐字不变（评审必改
    # 2026-11-25 契约：patch-only approve 后 body 不变——占位哨兵与 op 块
    # 是暂存载荷，永不进条目正文）。
    if new_body is not None:
        body = new_body
    else:
        body = it["body"]
    new_fm[REVISION_KEY] = cur_rev + 1
    new_fm["edited_by"] = reviewer_line or fm.get("editor") or "agent"
    new_fm["edited_at"] = now
    new_fm["edit_reason"] = store.one_line(fm.get("reason") or "", _MAX_NOTE)
    # 编辑生效走 root.write_item（门① 管线之外的既有直写位——gates.supersede/
    # bring_back 同位）：凭据红线在写入侧独立复检（蓝图⑲「独立红线检查器」
    # ——提案时扫描的是提案文本，写入面再扫一次终稿，两道不互替）。终稿=
    # 正文**与 patch 值面**（评审必改 2026-11-25：fm_patch 值直接进条目
    # frontmatter，凭据从值面入库曾零拒收——探针实证；值面与正文同一道闸）。
    patch_text = "\n".join("%s: %s" % (k, v) for k, v in sorted(patch.items()))
    vr = pii.write_reject(r, body, "review-edit", source=proposal_id)
    vr_patch = (pii.write_reject(r, patch_text, "review-edit-fm",
                                 source=proposal_id)
                if patch_text else {"rejected": False})
    rules = list(vr.get("rules", [])) + list(vr_patch.get("rules", []))
    if vr.get("rejected") or vr_patch.get("rejected"):
        # 终稿（正文或 patch 值面）命中凭据 → 拒，提案保持 pending（修复后
        # 重裁）；pii 已留隔离副本与账行。
        return {"ok": False, "error": "credential-reject", "id": proposal_id,
                "rules": rules,
                "detail": "编辑终稿命中凭据模式（写入面红线检查器拒绝；"
                          "正文与 fm_patch 值面同闸）；提案保持 pending",
                "exit": 5}
    r.write_item(it["name"], new_fm, body)
    # gate1 UPDATE 账行（内容变更既有动作——rel/门③ 增量按既有口径消费）
    conn = None
    try:
        conn = ledger.open_rw(rp / "eco.db")
        ledger.gate_log(conn, "UPDATE", it["name"],
                        "review-edit=%s reason=%s revision=%d"
                        % (proposal_id,
                           store.one_line(fm.get("reason") or "", 60),
                           cur_rev + 1))
        conn.commit()
    except sqlite3.Error:
        # 账行失败（含 open_rw 的坏库/锁死——评审必改 2026-11-27：open_rw
        # 原在 try 之外，此处抛错时条目已写而提案未翻 approved，半态随
        # traceback 不可见）不回滚条目写（内容变更已落盘是事实）——缺口
        # 如实回执，提案仍翻终态（edit_reason/review_* 在提案文件与条目
        # fm 双面留痕）。
        out["ledger_error"] = "update-log-failed"
    finally:
        if conn is not None:
            try:
                conn.close()
            except sqlite3.Error:
                pass
    fm["status"] = "approved"
    fm["review_reviewer"] = reviewer_line or "human"
    fm["review_note"] = note_line
    fm["review_at"] = now
    paths.sync_writes()   # 屏障：条目重写已攒账（root.write_item→write_atomic）
    paths.write_atomic(target["path"],
                       store.dump_frontmatter(fm, target["body"]))
    paths.sync_writes()
    ret = {"ok": True, **out, "status": "approved",
           "revision": cur_rev + 1,
           **({"ledger_error": out["ledger_error"]}
              if out.get("ledger_error") else {})}
    if not _log(rp, {"ts": now, "event": "approve", "id": proposal_id,
                     "target": fm.get("target"), "reviewer": reviewer_line,
                     "note": note_line, "revision": cur_rev + 1}):
        ret["log_error"] = "inbox-log-write-failed"
    return ret
