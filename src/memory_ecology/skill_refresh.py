"""skill_refresh —— 技能翻新三叉（M9-G2-1）：再蒸馏 / 修订 / 退役。

skills（M7-G1-1）回答「技能从哪来」、skill_health（M9-G1-1）回答「技能过得
好不好」，本模块回答「过不好的技能怎么办」——三叉各自一条路径，目标面都从
账面自证（stale 面 = skill_health 最新窗投影；零采纳面 = skill_event 逐窗
adopt 计数），生效权按蓝图纪律分层：

  ① **再蒸馏** ``redistill``——stale 技能从会话日志重新聚类（skills.cluster
     全支持档），同家族新工序过蒸馏闸（触发多数派非空 + verify_ratio 达标）
     → 生成新版本草案（主版本 +1、supersedes 旧版、status=pending）进 review
     inbox；旧版**就地归档不删**（status=retired + fate/superseded_* 标记，
     文件原处留档、正文原样保留——零物理删除）；账本写 gate1 SUPERSEDE 行
     ＋gate4 archive 行（note 前缀 ``skill-supersede`` 语义标记——复活轮次
     守卫的账面基准，gate1 行对 gate4 守卫不可见，无本行则 retire→revive
     →①归档→revive 的第二次复活零账行）。
  ② **修订** ``revise``——stale 技能在低支持档（REVISE_SUPPORT=2，低于蒸馏
     MIN_SUPPORT=3：漂移可见但证据不足自动重蒸馏）聚类出同家族漂移形 → 生成
     **diff 提案**进 review inbox 人审。review inbox 实际路径（以实际为准）=
     skills 的 pending 面 ``.eco/skills/``（M7-G1-1 的 review inbox；裁决走
     skills.review 唯一生效点）——提案零状态变更：不归档旧版、不写账行
     （提案无生效面，approve 才产生版本更替）。
  ③ **退役** ``retire``——连续 RETIRE_WINDOWS=3 窗零采纳（skill_event 的
     adopt 计数逐窗为 0；判定窗内零事件≠零采纳——采集活性自证才开裁，见
     已知边界）且不在 poignancy 保护名单 →
     status=retired + retired_at/retired_note → **os.replace 进 evicted 档**
     （``.eco/skills/evicted/``，零物理删除：内容随档保留，全程无 unlink/
     rmtree/os.remove——test_core 零删除调用扫描覆盖本模块）；账本写 gate4
     archive 行；``revive`` 复活（搬回 live 面 + status=approved + gate4
     revive 行）。

账本行形（不扩 ledger ACTIONS 枚举——skills.py/skill_health.py 红线继承，
CHECK 世代冻结的老库新动作 INSERT 即拒；retire/supersede 语义落**既有枚举
动作**，note/evidence 前缀承载语义）：
  · supersede 行 = gate1 ``SUPERSEDE``（subject_id=旧版 id、target=新版 id）。
    note 形刻意避开 rel_gate1_supersede_ins 触发器的 ``by=…reason=…
    invalid_from=…`` 产边形（rel 图是记忆条目关系面，技能 id 进 rel 即假边；
    触发器 WHEN 守卫解析不出边就不产边，rel.replay 同口径跳过）；
  · retire 行 = gate4 ``archive``（门④ 是 dream._job_skill_health 注册的
    技能失效裁决账面；review_log note 前缀 ``skill-retire``）；
  · revive 行 = gate4 ``revive``（既有枚举动作，note 前缀 ``skill-revive``）。
  幂等守卫：supersede 按 (subject_id, target) 对、retire/revive 按「同主语
  最后一条账行是哪类」判轮次（archive 侧基准统一取 skill-% 前缀——③退役
  skill-retire 与①归档 skill-supersede 都是「退出生效面」的 gate4 行；最后
  一行是 archive 侧且其后无 revive=本轮已在账 →跳过；revive 在后=复活后的
  新一轮 →照写）——重放班零重账、retire/①归档→revive 多轮循环逐轮各一行
  （账行 append-only，无主键，守卫是唯一幂等面）。

红线对账（不新增例外）：
  · **零物理删除**——三叉全部 write_atomic / os.replace（paths.
    _replace_with_retry，Windows 占用加固单源），零 unlink/rmtree/os.remove；
    归档=标记留档、evicted=整文件搬档，test_core 红线扫描同源；
  · **写面治理**——只读阀先答（readonly_payload 同载荷形状）+ proclock
    「gate」写者锁（与四门/dream/skills 同一位写者排队）+ 零目标零锁零写
    退出（skills.distill 零簇路径同款）+ 装载在锁内（预读只服务零目标早退/
    被挡回执，取锁后重载快照出权威裁决——skills._distill_locked 同款纪律）
    + own-conn 逐目标 commit（账行先于翻标/搬档持久——事务边界与文件效果
    边界对齐，中断不产生「已归档/已搬档无账行」）；
  · **poignancy 保护**——poignancy.assign + signals_of 单源复用（技能面
    投影：user_emphasis 旗标 / poignancy_manual 人工源 / gate1 SUPERSEDE 链
    =rework-supersede 规则），值 ≥ protect_floor 永不退役，回执 protected 行
    带融合账可对账；保护面读败 degraded 回执（signals_of 出账通道）——欠采
    按保护处理（与 adopt 面 fail-closed 同向），不静默零证据；
  · **幂等**——目标面收敛（旧版翻 retired / 搬 evicted 即退出 approved 目标
    面）+ 账行守卫 + 残稿续写（同 id 同 supersedes 的 pending 草案=本班上次
    中断的残稿，续写账行与归档收敛，不堆叠新稿）；
  · 纯 stdlib 顶层导入（test_core_imports_only_stdlib 同款约束）。

已知边界（如实登记，接线随批）：
  · 机制钉子已注册 run_tests GROUPS（skill-refresh 组，M9-G2-3 落地——本条
    原「未注册、注册随接线批」口径已被实注册超越，以 run_tests.py 为准）；
    量化门 evals/skill_refresh 另注册 eval-skill-refresh 组 + tools/eval.py
    --suite skill-refresh 分发面（M9-G2 组修批，注册授权=该评审必改条目）；
  · ①的旧版在草案人审前即翻 retired——stale 技能同步退出召回面（效用已低于
    基线，继续召回方向不对）；skills.review 的 reject 分支不自动 revive
    （人审驳回后**人工**走 revive() 恢复旧版生效面——reject→revive→recall
    恢复路径有钉测，自动回路仍归接线批）；
  · ③判据面 fail-closed 两级：skill_event 表缺席（skill_health.ingest/
    recompute 的既有面，本模块不代建），或**判定窗（末 RETIRE_WINDOWS 窗）
    内零事件**（表在而采集零流量——ensure 即建表，生产面接线前根上全库
    零行）→ ok:False unavailable（「未采集」不冒充「零采纳」，不带病裁决；
    判定窗内 ≥1 行任意种类事件=采集活性自证才开裁，接线批验收行须带此
    自证）；显式 windows < RETIRE_WINDOWS 同 fail-closed；
  · stale 面只消费投影（skill_health.health），本模块不重算——调用方先跑
    skill_health.recompute（dream skill-health 班同序）；cli/serve 接线随批。
"""
from __future__ import annotations

from pathlib import Path

from . import ledger, measure, paths, poignancy, retrieve, skill_health
from . import skills, store

RETIRE_WINDOWS = 3     # 退役阀：连续 3 窗零采纳（工作项 M9-G2-1 口径）
REVISE_SUPPORT = 2     # 修订档聚类支持阈（低于蒸馏 MIN_SUPPORT=3 的漂移档）
EVICTED_DIR = "evicted"            # evicted 档目录名（skill_dir 下的子目录）
SOURCE_DISTILL = "skill-refresh"   # ① 新版本草案 fm.source（provenance 面）
SOURCE_REVISE = "skill-refresh-revise"   # ② diff 提案 fm.source

_FM_SUPERSEDED_KEYS = ("fate", "superseded_by", "superseded_reason",
                       "superseded_at")            # ① 归档标记（gates.supersede 同族命名）
_FM_RETIRED_KEYS = ("retired_at", "retired_note")  # ③/revive 的退役标记（instinct 同族命名）


# ── 根与目录（skills/poignancy 同款契约）─────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（WritePipeline 的口径一致）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（Root 对象读标记；路径形态补一次 open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（Root 形态用原载荷；路径形态补建同一对象取同一载荷形状）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def _connect(root, conn):
    """conn 缺席自开（Root 对象/路径同收）→ (conn, own)。own 连接的事务边界
    归本班（逐目标 commit——账行先于翻标/搬档持久）；调用方传入则边界归
    调用方（账行随其 commit 才算数，本班零内部 commit）。"""
    if conn is not None:
        return conn, False
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).connect(), True


def evicted_dir(root) -> Path:
    """evicted 档：退役技能的归档目录 ``<root>/.eco/skills/evicted/``。

    skills._load_all 只 glob 顶层 skill-*.md——搬进子目录即退出 live 面
    （召回/清单/人审全不见），内容随档保留、revive 搬回即复活（零物理删除：
    os.replace 整文件搬档，不删内容）。"""
    return skills.skill_dir(root) / EVICTED_DIR


def stale_skills(conn) -> list[str]:
    """stale 技能面：skill_health 最新窗 stale 行的技能 id（升序）。conn
    None/表缺席 → []（fail-open——调用方拿空面自行判「无 stale」，health
    读面同口径）；本模块不重算投影，调用方先跑 skill_health.recompute。"""
    if conn is None:
        return []
    return sorted(skill_health.health(conn).get("stale_now") or [])


# ── 目标面与保护名单 ─────────────────────────────────────────────────

def _pending_proposals(entries: list[dict]) -> dict[str, list[str]]:
    """pending 提案面：{被取代 id: [提案 id, …]}（live 面 status=pending 且记
    supersedes 的草案）——①防堆叠/②幂等守卫/③退役避让共用的单一视图。"""
    out: dict[str, list[str]] = {}
    for e in entries:
        fm = e["fm"]
        if fm.get("status") != "pending":
            continue
        sup = str(fm.get("supersedes") or "")
        if sup:
            out.setdefault(sup, []).append(str(fm.get("id") or ""))
    return out


def _approved_stale(entries: list[dict], stale: set[str]) -> list[dict]:
    """①/② 目标面：live 面 status=approved ∩ stale 面（id 升序）。锁外预读
    只判「有无目标」（零目标零锁零写早退），锁内以重载快照重出权威写面——
    同一函数两班共用，目标面口径单源。"""
    return [e for e in sorted(entries,
                              key=lambda x: str(x["fm"].get("id") or ""))
            if e["fm"].get("status") == "approved"
            and str(e["fm"].get("id") or "") in stale]


def _protected(fm: dict, conn) -> tuple[bool, dict]:
    """poignancy 保护判定（技能面投影）：assign + signals_of 单源复用——
    user_emphasis 旗标 / poignancy_manual 人工源 / gate1 SUPERSEDE 链
    （rework-supersede 规则，subject_id=技能 id）三源融合，≥ protect_floor
    即保护。返回 (protected, 融合回执)——回执进 retire 的 protected 行
    （provenance 面可对账，宁高勿低口径由 poignancy 单源）。

    保护面读败自证（评审必改——fail-open 与 fail-closed 不对称收口）：
    signals_of 契约「绝不抛」，读败与真无证据在其返回值不可分——degraded
    出账通道收读败源名（candidate/cost/supersede/handoff），非空=保护证据
    欠采 → **按保护处理**（与 adopt 面 fail-closed 同向：欠采不裁退役）
    并把 degraded 随 protected 行回执（不静默零证据）。"""
    sid = str((fm or {}).get("id") or "")
    degraded: list[str] = []
    signals = poignancy.signals_of({"name": sid, "fm": fm or {}}, conn,
                                   degraded=degraded)
    res = poignancy.assign(fm or {}, signals)
    if degraded:
        res = dict(res)
        res["degraded"] = degraded
        return True, res     # 保护面欠采不裁退役（宁高勿低）
    return res["value"] >= poignancy.protect_floor(), res


# ── 账本行（既有枚举动作 + 幂等守卫）─────────────────────────────────

def _supersede_row(conn, old_id: str, new_id: str, old_v, new_v) -> bool:
    """gate1 SUPERSEDE 行（既有枚举动作，ACTIONS 零扩）。note 形**刻意避开**
    rel_gate1_supersede_ins 触发器的 by=…reason=…invalid_from=… 产边形
    （首三字符 'ski'≠'by='，且无 invalid_from= 标记串——双守卫都不可能命中，
    rel 图不产技能假边，replay 同口径跳过）。幂等守卫：同 (subject_id,
    target) 对已入账 → 跳过。返回是否真写入。"""
    dup = conn.execute(
        "SELECT 1 FROM ledger_events WHERE gate='gate1' AND action='SUPERSEDE' "
        "AND subject_id=? AND target=? LIMIT 1", (old_id, new_id)).fetchone()
    if dup:
        return False
    ledger.log(conn, "ledger_events", {
        "ts": paths.now(), "gate": "gate1", "action": "SUPERSEDE",
        "target": new_id, "subject_id": old_id,
        "note": "skill-refresh: v%s supersedes v%s cause=stale"
                % (new_v, old_v),
        "evidence": "", "chain": ""})
    return True


def _last_skill_row(conn, action: str, prefix: str, sid: str):
    """同主语最近一条 retire/revive 侧账行的 rowid（无则 None）——轮次守卫的
    比较基准（ledger_events 普通 rowid 表，append-only 行号单调）。archive
    侧基准统一取 note LIKE 'skill-%'：skill-retire（③退役）与 skill-supersede
    （①就地归档标记）都是「技能退出生效面」的 gate4 行——守卫只见其一，
    另一侧的重新失效即成盲区（评审必改：retire→revive→①归档→revive 序列，
    ①归档零 gate4 踪迹 → 第二次真实复活被误判同轮重放零账行）。"""
    row = conn.execute(
        "SELECT rowid FROM ledger_events WHERE gate='gate4' AND action=? "
        "AND subject_id=? AND note LIKE ? ORDER BY rowid DESC LIMIT 1",
        (action, sid, prefix + "%")).fetchone()
    return row[0] if row else None


def _retire_row(conn, sid: str, evidence: str) -> bool:
    """gate4 archive 行（既有枚举动作——retire 语义落既有 archive 动作，note
    前缀 skill-retire 承载语义；门④=技能失效裁决账面，退役行入门④ 与增量面
    对账）。幂等守卫**按轮次**：同主语最后一行是 archive 侧（skill-retire/
    skill-supersede）且其后无 skill-revive=本轮已在账 → 跳过；最后一行是
    skill-revive（复活后的新一轮失效）→ 照写新行——retire/①归档→revive
    多轮循环逐轮各一行，重放班零重账。"""
    last_arch = _last_skill_row(conn, "archive", "skill-%", sid)
    if last_arch is not None:
        last_revive = _last_skill_row(conn, "revive", "skill-revive", sid)
        if last_revive is None or last_revive < last_arch:
            return False
    ledger.review_log(conn, "archive", sid,
                      "skill-retire cause=zero-adopt windows=%d %s"
                      % (RETIRE_WINDOWS, evidence))
    return True


def _supersede_archive_row(conn, sid: str, new_id: str) -> bool:
    """gate4 archive 行·①就地归档语义标记（既有枚举动作零扩；note 前缀
    skill-supersede 承载「superseded 归档」语义，与③的 skill-retire 区分）。
    gate1 SUPERSEDE 行对 gate4 轮次守卫不可见——①归档不落本标记行，
    retire→revive→①归档→revive 序列的第二次复活即零账行（评审必改）。
    幂等守卫同 _retire_row 轮次口径（①中断态续班重走零重账）。note 形避开
    rel 产边触发器同款（首三字符 'ski'≠'by='、无 invalid_from= 标记串）。"""
    last_arch = _last_skill_row(conn, "archive", "skill-%", sid)
    if last_arch is not None:
        last_revive = _last_skill_row(conn, "revive", "skill-revive", sid)
        if last_revive is None or last_revive < last_arch:
            return False
    ledger.review_log(conn, "archive", sid,
                      "skill-supersede cause=stale new=%s" % new_id)
    return True


def _revive_row(conn, sid: str) -> bool:
    """gate4 revive 行（既有枚举动作；note 前缀 skill-revive）。幂等守卫同
    _retire_row 的轮次口径：最后一行 revive 且其后无 archive 侧行（③退役/
    ①归档标记任一）=本轮已在账（row-only 中断态重试）；archive 侧在后=
    新一轮复活 → 照写。"""
    last_revive = _last_skill_row(conn, "revive", "skill-revive", sid)
    if last_revive is not None:
        last_arch = _last_skill_row(conn, "archive", "skill-%", sid)
        if last_arch is None or last_arch < last_revive:
            return False
    ledger.review_log(conn, "revive", sid, "skill-revive cause=manual")
    return True


# ── 输入面（挖掘；skills.distill 同款可见性账）───────────────────────

def _mine(sessions) -> tuple[list[dict], list, list]:
    """会话日志 → (traces, unreadable, dropped)。iter_session_files 单源 +
    measure.extract_tool_trace 单源；unreadable/dropped 分开计数（fail-open
    静默收窄禁再——skills.distill 第2次评审必改①同款纪律）。"""
    files = skills.iter_session_files(sessions)
    all_traces = [measure.extract_tool_trace(p) for p in files]
    unreadable = [t["path"] for t in all_traces if t.get("unreadable")]
    traces = [t for t in all_traces if t["events"]]
    dropped = [t["path"] for t in all_traces
               if not t["events"] and not t.get("unreadable")]
    return traces, unreadable, dropped


def _family_candidate(clusters: list[dict], fm: dict) -> dict | None:
    """聚类簇 → 技能同家族候选（skills 版本化两路同款：触发签名 Jaccard ≥
    VERSION_MATCH，或步骤连续扩形 _steps_family）。并列取 occurrences 大者、
    再取步数大者、再取模式串序（确定性——同输入恒同输出）。"""
    tset = set(retrieve.terms(str(fm.get("trigger") or "")))
    old_steps = skills._steps_of(fm)
    cands = []
    for c in clusters:
        mine = set(skills._trigger_tokens(c))
        jaccard = (len(mine & tset) / len(mine | tset)
                   if (tset and mine) else 0.0)
        if jaccard >= skills.VERSION_MATCH or \
                skills._steps_family(old_steps, [str(s) for s in c["steps"]]):
            cands.append(c)
    if not cands:
        return None
    cands.sort(key=lambda c: (-len(c["occurrences"]), -len(c["steps"]),
                              "\u241f".join(c["steps"])))
    return cands[0]


def _draft_fm(cand: dict, old_fm: dict, new_id: str, new_v, source: str) -> dict:
    """新版本/提案草案 frontmatter（skills.distill 草案字段同形；title/example/
    steps 过 store.one_line——外部自由文本键注入防线同款）。version = 旧版
    主版本 +1（技能版本面是整数主版本轴，semver 主版本 +1 即 version+1；
    非数值按 1 处理——skills._fm_int 容错单源）。"""
    steps = [str(s) for s in cand["steps"]]
    trig = skills._trigger_tokens(cand)
    examples = sorted({o["task"] for o in cand["occurrences"] if o["task"]})[:2]
    now = paths.now()
    return {
        "schema": skills.SKILL_SCHEMA, "id": new_id, "status": "pending",
        "version": new_v,
        "title": (store.one_line(examples[0], 32) or new_id
                  if examples else new_id),
        "trigger": "、".join(trig),
        "example": store.one_line(examples[0]) if examples else "",
        "steps": ",".join(store.one_line(s) for s in steps),
        "step_count": len(steps),
        "support_occurrences": len(cand["occurrences"]),
        "support_sessions": cand["sessions"],
        "verify_ratio": cand["verify_ratio"],
        "verify_observed": len(cand["occurrences"]),
        "cost_mean_chars": cand["mean_chars"], "cost_max_chars": cand["max_chars"],
        "fp": skills._skill_fp(steps),
        "created": now, "updated": now, "source": source,
        "supersedes": str(old_fm.get("id") or ""),
        "review_reviewer": "", "review_decision": "",
        "review_note": "", "review_at": "",
    }


def _write_proposal(rp, fm: dict, body: str) -> Path:
    """②提案文件写面：正文带「修订 diff」段，不走 render_body 单形——id 形状
    闸与 skills._write_skill 同一道（_SKILL_ID_RE 单源复用，不另立第二份）。"""
    if not skills._SKILL_ID_RE.fullmatch(str(fm.get("id") or "")):
        raise ValueError("skill id 非法（须 skill-<12 位 hex>）：%r"
                         % (fm.get("id"),))
    p = skills.skill_dir(rp) / ("%s.md" % fm["id"])
    paths.write_atomic(p, store.dump_frontmatter(fm, body))
    return p


def _diff_section(old_steps: list[str], new_steps: list[str], old_v, new_v) -> str:
    """正文「修订 diff」段：旧序 → 新序 行级对照（步骤集合的增删逐行标注）。
    步骤名是**会话日志派生的原始 op 串**（skills.cluster 的 name 面，非词法
    收口内）——人审显示层收口：逐段过 store.one_line 单行化（评审必改），
    恶意/损坏日志的多行 op 名进不了正文注入面（fm/账行/生效面另有各自
    收口：_draft_fm 全字段 one_line、id 形状闸、note 前缀）。"""
    old_steps = [store.one_line(s) for s in old_steps]
    new_steps = [store.one_line(s) for s in new_steps]
    lines = ["", "## 修订 diff（v%s → v%s）" % (old_v, new_v), "",
             "- 旧步骤：%s" % ("→".join(s for s in old_steps if s) or "（空）"),
             "- 新步骤：%s" % ("→".join(s for s in new_steps if s) or "（空）")]
    removed = [s for s in old_steps if s and s not in new_steps]
    added = [s for s in new_steps if s and s not in old_steps]
    if removed:
        lines.append("- 移除：%s" % "、".join(removed))
    if added:
        lines.append("- 新增：%s" % "、".join(added))
    lines += ["", "> 本提案仅入人审（skills.review 裁决）——旧版未动、无账行；"
              "approve 后本版生效。"]
    return "\n".join(lines) + "\n"


# ── ① 再蒸馏 ─────────────────────────────────────────────────────────

def redistill(root, sessions=None, *, conn=None) -> dict:
    """①再蒸馏一班：stale 技能 × 会话日志重聚类（全支持档）→ 同家族新工序 →
    新版本草案（主版本 +1、supersedes 旧版）进 review inbox；旧版**就地归档
    不删**（status=retired + fate/superseded_* 标记——文件原处留档、正文原样
    保留）；账本写 gate1 SUPERSEDE 行（幂等守卫）。

    候选闸（skills 蒸馏闸同源）：触发多数派非空 + verify_ratio ≥
    VERIFY_MIN_RATIO + 同家族（触发签名 Jaccard ≥ VERSION_MATCH 或步骤连续
    扩形）。不达闸 → skipped（run 编排落 ② 修订面复审）；步序与现版全等 →
    skipped: no-drift。残稿收敛：pending 草案同 id 且 supersedes=本目标
    （=本班上次中断的残稿）→ 续写账行与归档；**异 id** 提案在场 → skipped:
    proposal-pending（防堆叠——skills.distill 版本化草案同受此保护，M9 不抢
    M7 的人审面）。

    目标面 = live 面 status=approved ∩ stale 面（_approved_stale 单源——锁外
    预读只判零目标早退，锁内重载快照重出权威写面：预读→取锁之间他进程
    distill 刷新/评审 approve 的落盘不回滚）；写序 = 草案落盘 → 屏障 →
    账行 → 旧版翻标 → 屏障（写文件+落账两动作间的 paths.sync_writes 纪律）。
    只读阀先答；真写面前持 proclock「gate」（被挡零写入退出）；conn 缺席
    自开并逐目标 commit（账行先于翻标持久——own-conn 事务边界与文件效果
    对齐），传入则事务边界归调用方。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    c, own = _connect(root, conn)
    try:
        entries, damaged = skills._load_all(rp)   # 锁外预读：只判零目标早退
        stale = set(stale_skills(c))
        targets = _approved_stale(entries, stale)
        if not targets:
            # 零目标零写面零挖掘（dream.run 基线班同款——被挡/无目标班的算力
            # 不浪费；输入面可见性账随真挖的班如实回执，零目标班未挖=空账）
            out = {"ok": True, "stale": sorted(stale), "targets": [],
                   "written": [], "archived": [], "supersede_rows": 0,
                   "skipped": [], "unreadable": [], "dropped": [],
                   "damaged": damaged, "skill_dir": str(skills.skill_dir(rp))}
            if own:
                c.commit()
            return out
        traces, unreadable, dropped = _mine(sessions)
        clusters = skills.cluster(traces, min_support=skills.MIN_SUPPORT)
        from . import proclock   # 惰性（写面才需要；纯 stdlib 顶层约束不破）
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {"ok": False, "locked": True, "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress",
                    "targets": [str(e["fm"].get("id") or "") for e in targets]}
        try:
            # 锁内重载（skills._distill_locked「装载在锁内」同款纪律）：预读
            # →取锁之间他进程 distill 刷新/评审 approve 的落盘不回滚——写面
            # 对账与翻标一律以取锁后快照为准。
            entries, damaged = skills._load_all(rp)
            stale = set(stale_skills(c))
            out = _redistill_locked(rp, c, clusters,
                                    _approved_stale(entries, stale),
                                    entries, unreadable, dropped, damaged,
                                    stale, commit_each=own)
            if own:
                c.commit()
            return out
        finally:
            proclock.release(rp, "gate")
    finally:
        if own:
            import sqlite3
            try:
                c.close()
            except sqlite3.Error:
                pass


def _redistill_locked(rp, c, clusters, targets, entries,
                      unreadable, dropped, damaged, stale,
                      commit_each=False) -> dict:
    """①写面（持「gate」锁内执行）：草案落盘 → 屏障 → SUPERSEDE 账行 →
    旧版翻标 → 屏障。账行守卫 + 残稿续写使重放班零新写零重账。
    commit_each（own-conn 班）逐目标先 commit 账行再翻标——账行先于不可逆
    文件效果持久，中断不产生「已归档无账行」（事务边界与文件效果对齐）。"""
    written, archived, skipped = [], [], []
    rows = 0
    live_ids = {str(e["fm"].get("id") or "") for e in entries}
    pending_by_old = _pending_proposals(entries)
    for e in targets:
        fm = e["fm"]
        sid = str(fm.get("id") or "")
        cand = _family_candidate(clusters, fm)
        if cand is None:
            skipped.append({"id": sid, "reason": "no-family-cluster"})
            continue
        steps_new = [str(s) for s in cand["steps"]]
        if steps_new == skills._steps_of(fm) or skills._skill_id(steps_new) == sid:
            skipped.append({"id": sid, "reason": "no-drift"})
            continue
        if not skills._trigger_tokens(cand):
            skipped.append({"id": sid, "reason": "no-trigger"})
            continue
        if cand["verify_ratio"] < skills.VERIFY_MIN_RATIO:
            skipped.append({"id": sid,
                            "reason": "verify-ratio:%.2f" % cand["verify_ratio"]})
            continue
        new_id = skills._skill_id(steps_new)
        mine = pending_by_old.get(sid) or []
        resumed = new_id in mine
        if not resumed and mine:
            skipped.append({"id": sid, "reason": "proposal-pending",
                            "pending": mine})
            continue
        if not resumed and new_id in live_ids:
            skipped.append({"id": sid, "reason": "id-exists"})
            continue
        old_v = skills._fm_int(fm.get("version"), 1)
        new_v = old_v + 1            # semver 主版本 +1（整数主版本轴）
        if not resumed:
            skills._write_skill(rp, _draft_fm(cand, fm, new_id, new_v,
                                              SOURCE_DISTILL))
            written.append({"id": new_id, "version": new_v,
                            "supersedes": sid, "source": SOURCE_DISTILL})
        paths.sync_writes()          # 草案落盘屏障（账行前）
        if _supersede_row(c, sid, new_id, old_v, new_v):
            rows += 1
        # ①归档语义标记（gate4 archive 行，skill-supersede 前缀）：gate1
        # SUPERSEDE 对 revive 轮次守卫不可见——无本行则 retire→revive→①归档
        # →revive 的第二次复活零账行（评审必改）。
        _supersede_archive_row(c, sid, new_id)
        if commit_each:
            c.commit()               # 账行先持久（翻标不可逆面零回滚窗）
        # 旧版就地归档（零删除）：正文原样保留（不走 render_body 重生成——
        # 人手编辑过的正文不丢），只翻状态面标记。
        fm2 = dict(fm)
        fm2.update({"status": "retired", "fate": "superseded",
                    "superseded_by": new_id, "superseded_reason": "stale",
                    "superseded_at": paths.now(), "updated": paths.now()})
        paths.write_atomic(e["path"], store.dump_frontmatter(fm2, e["body"]))
        archived.append({"id": sid, "by": new_id})
        paths.sync_writes()          # 归档落盘屏障
    return {"ok": True, "stale": sorted(stale),
            "targets": [str(e["fm"].get("id") or "") for e in targets],
            "written": written, "archived": archived, "supersede_rows": rows,
            "skipped": skipped, "unreadable": unreadable, "dropped": dropped,
            "damaged": damaged, "skill_dir": str(skills.skill_dir(rp))}


# ── ② 修订 ───────────────────────────────────────────────────────────

def revise(root, sessions=None, *, conn=None) -> dict:
    """②修订一班：stale 技能在低支持档（REVISE_SUPPORT=2）聚类出同家族漂移形
    → 生成 **diff 提案**进 review inbox 人审（实际路径 = skills pending 面，
    裁决走 skills.review——M7 review inbox 唯一生效点）。提案零状态变更：
    不归档旧版、不写账行（approve 才产生版本更替）。

    verify_ratio 不设闸（提案由人审裁决——低支持/低校验的证据账如实进
    frontmatter 与正文校验段）；触发多数派空 → skipped: no-trigger（与①同
    款同位闸——无触发边界的提案 approve 即成无边界生效技能，人审也没法裁决
    其边界）；幂等：pending 提案已 supersedes 该技能（任一 id——①残稿同样
    挡）→ skipped: proposal-pending；写面治理与 ① 同款（只读阀/写者锁/
    零目标零锁零写/锁内重载）。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    c, own = _connect(root, conn)
    try:
        entries, damaged = skills._load_all(rp)   # 锁外预读：只判零目标早退
        stale = set(stale_skills(c))
        targets = _approved_stale(entries, stale)
        if not targets:
            out = {"ok": True, "stale": sorted(stale), "targets": [],
                   "proposed": [], "skipped": [], "unreadable": [],
                   "dropped": [], "damaged": damaged,
                   "skill_dir": str(skills.skill_dir(rp))}
            if own:
                c.commit()
            return out
        traces, unreadable, dropped = _mine(sessions)
        clusters = skills.cluster(traces, min_support=REVISE_SUPPORT)
        from . import proclock
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {"ok": False, "locked": True, "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress",
                    "targets": [str(e["fm"].get("id") or "") for e in targets]}
        try:
            # 锁内重载（①同款）：写面以取锁后快照为准。
            entries, damaged = skills._load_all(rp)
            stale = set(stale_skills(c))
            out = _revise_locked(rp, clusters, _approved_stale(entries, stale),
                                 entries, unreadable, dropped, damaged, stale)
            if own:
                c.commit()
            return out
        finally:
            proclock.release(rp, "gate")
    finally:
        if own:
            import sqlite3
            try:
                c.close()
            except sqlite3.Error:
                pass


def _revise_locked(rp, clusters, targets, entries,
                   unreadable, dropped, damaged, stale) -> dict:
    """②写面（持「gate」锁内执行）：diff 提案落盘（零状态变更、零账行）。"""
    proposed, skipped = [], []
    live_ids = {str(e["fm"].get("id") or "") for e in entries}
    pending_by_old = _pending_proposals(entries)
    for e in targets:
        fm = e["fm"]
        sid = str(fm.get("id") or "")
        cand = _family_candidate(clusters, fm)
        if cand is None:
            skipped.append({"id": sid, "reason": "no-family-drift"})
            continue
        steps_new = [str(s) for s in cand["steps"]]
        if steps_new == skills._steps_of(fm) or skills._skill_id(steps_new) == sid:
            skipped.append({"id": sid, "reason": "no-drift"})
            continue
        if not skills._trigger_tokens(cand):
            skipped.append({"id": sid, "reason": "no-trigger"})
            continue
        if pending_by_old.get(sid):
            skipped.append({"id": sid, "reason": "proposal-pending",
                            "pending": pending_by_old[sid]})
            continue
        new_id = skills._skill_id(steps_new)
        if new_id in live_ids:
            skipped.append({"id": sid, "reason": "id-exists"})
            continue
        old_v = skills._fm_int(fm.get("version"), 1)
        new_v = old_v + 1
        draft = _draft_fm(cand, fm, new_id, new_v, SOURCE_REVISE)
        body = skills.render_body(draft) + _diff_section(
            skills._steps_of(fm), steps_new, old_v, new_v)
        _write_proposal(rp, draft, body)
        proposed.append({"id": new_id, "version": new_v, "supersedes": sid,
                         "source": SOURCE_REVISE})
    paths.sync_writes()
    return {"ok": True, "stale": sorted(stale),
            "targets": [str(e["fm"].get("id") or "") for e in targets],
            "proposed": proposed, "skipped": skipped,
            "unreadable": unreadable, "dropped": dropped, "damaged": damaged,
            "skill_dir": str(skills.skill_dir(rp))}


# ── ③ 退役与复活 ─────────────────────────────────────────────────────

def _resolve_windows(windows):
    """显式窗序列归一校验（skill_health.recompute 同口径：_norm_ts 归一、
    since<until fail-closed）；缺省 = WINDOW_DAYS×RETIRE_WINDOWS 向历史回铺
    （_derive_windows 单源）。→ (wins, None) 或 (None, reason)。"""
    if windows is None:
        try:
            return skill_health._derive_windows(
                skill_health.WINDOW_DAYS, RETIRE_WINDOWS, paths.now()), None
        except OverflowError:
            return None, "bad-until"
    wins = []
    for win in windows or []:
        try:
            s, e = win          # 定长解包：长度≠2 直接 ValueError
        except (TypeError, ValueError):
            return None, "bad-windows"
        s, e = skill_health._norm_ts(s), skill_health._norm_ts(e)
        if s is None or e is None or s >= e:
            return None, "bad-windows"
        wins.append((s, e))
    wins.sort(key=lambda x: (x[0], x[1]))
    if len(wins) < RETIRE_WINDOWS:
        return None, "bad-windows"      # 判据不足（不足 3 窗）不带病裁决
    for (_s1, e1), (s2, _e2) in zip(wins, wins[1:]):
        if e1 > s2:
            # 重叠窗 fail-closed（评审必改·一行修）：重叠区间内事件按排序首窗
            # 归桶，尾窗可被误读零采纳而触发退役；首尾相接（e==下一窗 since）
            # 是合法邻接不在拦面
            return None, "bad-windows"
    return wins, None


def _zero_adopt(conn, wins: list[tuple[str, str]]):
    """逐窗 adopt 计数面：{skill_id: [窗内 adopt 数, …]}（窗序同 wins，半开窗
    (since, until] 与 skill_health 归窗口径一致）。fail-closed 两形 → None：
    skill_event 表缺席（未建面），或**判定窗（末 RETIRE_WINDOWS 窗）内零
    事件**——ensure 即建表，生产面接线前根上表在全库零行，「未采集」不冒充
    「零采纳」：判定窗内 ≥1 行任意种类事件=采集活性自证，才开裁（判据面由
    skill_health.ingest/recompute 建，本模块不代建）。"""
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                        "AND name='skill_event'").fetchone() is None:
            return None
        judge = wins[-RETIRE_WINDOWS:]   # 活性判据与裁决同窗（trailing 语义）
        off = len(wins) - len(judge)
        counts: dict[str, list[int]] = {}
        collected = False
        # 事件面按判定窗下推（评审必改：全表整载量纲随生态寿命无界增长——
        # 活性旗标与 adopt 计数都只消费 trailing 窗，窗前事件一律不出库；
        # 量纲随窗数挂钩而非表总量，剪枝归蓝图 M9 行留账不依赖它）。ts 归一
        # 裸串字典序=时刻序（_norm_ts 单源），WHERE 与窗比较同域。
        for ts, sid, kind in conn.execute(
                "SELECT ts, skill_id, kind FROM skill_event WHERE ts > ?",
                (judge[0][0],)).fetchall():
            collected = collected or any(s < str(ts) <= e for s, e in judge)
            acc = counts.setdefault(str(sid), [0] * len(wins))
            if str(kind) != "adopt":
                continue
            for wi, (s, e) in enumerate(judge):
                if s < str(ts) <= e:
                    acc[off + wi] += 1
                    break
        if not collected:
            return None
        return counts
    except Exception:  # noqa: BLE001 - 判据面读不了不带病裁决（fail-closed）
        return None


def _event_unavailable() -> dict:
    """③判据面 fail-closed 回执（表缺席/判定窗内零事件同因同形）。"""
    return {"ok": False, "reason": "skill-event-unavailable",
            "detail": "skill_event 判据面缺席或判定窗内零事件（未采集不冒充"
                      "零采纳）——先接 skill_health 增量面再退役"}


def _retire_receipt(rp, wins, plan, damaged) -> dict:
    """③零写回执（预锁零目标班与锁内竞态清空班同形）。"""
    return {"ok": True, "windows": wins, "targets": len(plan["candidates"]),
            "retired": [], "protected": plan["protected"],
            "skipped": plan["skipped"], "recovered": 0, "damaged": damaged,
            "evicted_dir": str(evicted_dir(rp))}


def _retire_plan(c, entries, wins) -> dict | None:
    """③裁决面（纯读，零写零账）：候选/避让/保护/零采纳/残留恢复面一次判齐。
    预锁班（fail-closed 先答+判写面有无——零写零锁零排队）与锁内班（重载
    快照出权威裁决——预读到取锁之间他进程 distill/评审/遥测的落盘不回滚）
    共用同一函数。counts 判据面 fail-closed → None。"""
    pending_by_old = _pending_proposals(entries)
    candidates = [e for e in sorted(entries,
                                    key=lambda x: str(x["fm"].get("id") or ""))
                  if e["fm"].get("status") == "approved"]
    # 判据面只在确有 approved 候选要裁决时才要求在场（fail-closed：
    # 「未采集」不冒充「零采纳」）；残留恢复面（中断态收敛）不依赖它。
    counts = _zero_adopt(c, wins) if candidates else []
    if candidates and counts is None:
        return None
    retired, protected, skipped = [], [], []
    for e in candidates:
        fm = e["fm"]
        sid = str(fm.get("id") or "")
        if pending_by_old.get(sid):
            skipped.append({"id": sid, "reason": "proposal-pending",
                            "pending": pending_by_old[sid]})
            continue
        prot, res = _protected(fm, c)
        if prot:
            row = {"id": sid, "value": res["value"], "winner": res["winner"]}
            if res.get("degraded"):
                row["degraded"] = res["degraded"]   # 保护面欠采标记（可见回执）
            protected.append(row)
            continue
        trail = (counts.get(sid) or [0] * len(wins))[-RETIRE_WINDOWS:]
        if any(v for v in trail):
            skipped.append({"id": sid, "reason": "adopted-in-window",
                            "adopt_counts": trail})
            continue
        retired.append(e)
    # 残留恢复面：翻标后搬档两步之间的中断态（retired+retired_at 在 live 面）
    to_move = [e for e in entries
               if e["fm"].get("status") == "retired"
               and str(e["fm"].get("retired_at") or "")]
    return {"candidates": candidates, "retired": retired, "to_move": to_move,
            "protected": protected, "skipped": skipped}


def retire(root, *, conn=None, windows=None) -> dict:
    """③退役一班：连续 RETIRE_WINDOWS 窗零采纳且不在 poignancy 保护名单 →
    status=retired + retired_at/retired_note → os.replace 进 evicted 档
    （零物理删除：内容随档保留）；账本写 gate4 archive 行；revive() 复活。

    目标面 = live 面 status=approved；pending 提案在场（①/②任一）→ 避让
    （人审在裁决其命运，退役不抢跑）；poignancy 保护 → 永不退役（protected
    行留融合账）；窗判据 = 给定窗序列的**末 RETIRE_WINDOWS 窗**逐窗零 adopt
    （更长序列只看尾窗——「连续 3 窗」的 trailing 语义）。残留恢复面：
    retired+retired_at 仍在 live 面的（翻标后搬档两步间的中断态）→ 只补搬档
    （账行守卫幂等）。判据面 fail-closed：skill_event 表缺席**或判定窗内
    零事件** → ok:False unavailable（零采集根不裁零采纳——采集活性自证才
    开裁）；显式 windows < RETIRE_WINDOWS → bad-windows。裁决两班制：锁外
    预读班 fail-closed 先答+判写面有无（零写零锁零排队），锁内重载快照出
    权威裁决再落笔；conn 缺席自开并逐目标 commit（账行先于搬档持久——
    own-conn 事务边界与文件效果对齐），传入则事务边界归调用方。
    """
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    wins, werr = _resolve_windows(windows)
    if werr:
        return {"ok": False, "reason": werr,
                "detail": "判据窗须 ≥%d 个 (since, until) 且可解析、since<until"
                          % RETIRE_WINDOWS}
    c, own = _connect(root, conn)
    try:
        entries, damaged = skills._load_all(rp)   # 锁外预读班：fail-closed
        plan = _retire_plan(c, entries, wins)     # 先答+判写面有无
        if plan is None:
            return _event_unavailable()
        if not plan["retired"] and not plan["to_move"]:
            out = _retire_receipt(rp, wins, plan, damaged)
            if own:
                c.commit()
            return out
        from . import proclock
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {"ok": False, "locked": True, "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress"}
        try:
            # 锁内重载再裁（skills._distill_locked「装载在锁内」同款纪律）：
            # 权威裁决与写面以取锁后快照为准；竞态清空（目标被并行班处理/
            # 判据面翻缺）如实回执零写。
            entries, damaged = skills._load_all(rp)
            plan = _retire_plan(c, entries, wins)
            if plan is None:
                out = _event_unavailable()
            elif not plan["retired"] and not plan["to_move"]:
                out = _retire_receipt(rp, wins, plan, damaged)
            else:
                out = _retire_locked(rp, c, wins, plan, damaged,
                                     commit_each=own)
            if own:
                c.commit()
            return out
        finally:
            proclock.release(rp, "gate")
    finally:
        if own:
            import sqlite3
            try:
                c.close()
            except sqlite3.Error:
                pass


def _retire_locked(rp, c, wins, plan, damaged, commit_each=False) -> dict:
    """③写面（持「gate」锁内执行）：账行（守卫幂等）→ 翻标就地 → 屏障 →
    os.replace 搬档 → 屏障。全程零 unlink/rmtree/os.remove（test_core 红线
    扫描同源）。commit_each（own-conn 班）逐目标先 commit 账行再搬档——账行
    先于不可逆文件效果持久，中断不产生「已搬档无账行」（to_move 恢复面只
    扫 live 面，evicted 件不回 entries，回滚即不可收敛）。"""
    ev = evicted_dir(rp)
    ev.mkdir(parents=True, exist_ok=True)
    moved = []
    for e in plan["retired"] + plan["to_move"]:
        fm = e["fm"]
        sid = str(fm.get("id") or "")
        trail = "trail=%s..%s" % (wins[-RETIRE_WINDOWS][0], wins[-1][1])
        _retire_row(c, sid, trail)
        if commit_each:
            c.commit()               # 账行先持久（搬档不可逆面零回滚窗）
        now = paths.now()
        fm2 = dict(fm)
        fm2.update({"status": "retired", "retired_at": now,
                    "retired_note": "skill-refresh: zero-adopt %d windows"
                                    % RETIRE_WINDOWS, "updated": now})
        paths.write_atomic(e["path"], store.dump_frontmatter(fm2, e["body"]))
        paths.sync_writes()          # 翻标落盘屏障（搬档前——档案态先持久）
        paths._replace_with_retry(e["path"], ev / ("%s.md" % sid))
        moved.append({"id": sid,
                      "recovered": e in plan["to_move"]})
        paths.sync_writes()          # 搬档屏障
    return {"ok": True, "windows": wins, "targets": len(plan["candidates"]),
            "retired": moved, "protected": plan["protected"],
            "skipped": plan["skipped"],
            "recovered": sum(1 for m in moved if m["recovered"]),
            "damaged": damaged, "evicted_dir": str(ev)}


def revive(root, skill_id: str, *, conn=None) -> dict:
    """复活退役/归档技能：evicted 档（③）或 live 面 retired（①就地归档/
    翻标后搬档中断态）→ 搬回 live 面（evicted 件 os.replace 回来，零删除）
    + status=approved + 摘 retired/superseded 标记（revived_at 留痕；账行面
    append-only 历史不动）+ gate4 revive 行（幂等守卫）。

    写序 = 账行 → 搬回（如在 evicted）→ 翻标——中断态可收敛：row-only 重试
    重走、搬回未翻标走 live-retired 支路翻标、全成重试得 not-retired。写面
    治理同三叉（只读阀/写者锁；own-conn 账行先于搬回 commit——账行先于
    不可逆文件效果持久，事务边界与文件效果对齐）。"""
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    sid = str(skill_id or "").strip()
    if not skills._SKILL_ID_RE.fullmatch(sid):
        # id 形状闸（skills._SKILL_ID_RE 单源）：sid 直接拼文件路径，伪造
        # '../../x' 可把复活读面带出 skill_dir——fail-closed 全匹配封死
        # （_write_skill/_load_all 同款防御纵深）。
        return {"ok": False, "error": "skill-id-malformed", "id": sid, "exit": 2}
    c, own = _connect(root, conn)
    try:
        ev_path = evicted_dir(rp) / ("%s.md" % sid)
        live_path = skills.skill_dir(rp) / ("%s.md" % sid)
        src, from_face = (None, "")
        for p, face in ((ev_path, "evicted"), (live_path, "live")):
            if p.is_file():
                src, from_face = p, face
                break
        if src is None:
            return {"ok": False, "error": "skill-not-found", "id": sid,
                    "detail": "evicted 档与 live 面均无此 id", "exit": 2}
        try:
            fm, body = store.parse_frontmatter(
                paths.read_text(src, strict=True))
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": "skill-damaged", "id": sid,
                    "detail": str(exc)[:120], "exit": 2}
        if fm.get("status") != "retired":
            return {"ok": False, "error": "not-retired", "id": sid,
                    "status": fm.get("status"), "exit": 5}
        from . import proclock
        lock = proclock.acquire(rp, "gate")
        if not lock.get("ok"):
            return {"ok": False, "locked": True, "holder": lock.get("holder"),
                    "reason": "another-gate-run-in-progress", "id": sid}
        try:
            row = _revive_row(c, sid)
            if own:
                c.commit()   # 账行先持久（搬回/翻标不可逆面零回滚窗）
            if from_face == "evicted":
                paths._replace_with_retry(ev_path, live_path)
                paths.sync_writes()   # 搬回落盘屏障（翻标前——件先回 live 面）
            fm2 = dict(fm)
            for k in _FM_SUPERSEDED_KEYS + _FM_RETIRED_KEYS:
                fm2.pop(k, None)
            fm2["status"] = "approved"
            fm2["revived_at"] = paths.now()
            fm2["updated"] = paths.now()
            paths.write_atomic(live_path, store.dump_frontmatter(fm2, body))
            paths.sync_writes()
            if own:
                c.commit()
            return {"ok": True, "id": sid, "status": "approved",
                    "from": from_face, "revive_row": row,
                    "skill_dir": str(skills.skill_dir(rp))}
        finally:
            proclock.release(rp, "gate")
    finally:
        if own:
            import sqlite3
            try:
                c.close()
            except sqlite3.Error:
                pass


# ── 三叉一班（编排）──────────────────────────────────────────────────

def run(root, sessions=None, *, conn=None, windows=None) -> dict:
    """三叉一班：redistill → revise → retire 依序编排（各叉目标面自治——
    ①归档的旧版即退出②/③目标面；①/②的 pending 提案使 ③ 避让）。conn
    缺席时三叉各自自开连接（own-conn 逐目标 commit——账行先于文件效果持久，
    叉间零跨班回滚窗）；传入则三叉共用、事务边界归调用方（账行随其 commit
    才算数，各叉零内部 commit）。任一叉 ok=False → 整班 ok=False（叉回执
    原样随行，调用方按叉取因）。"""
    if _readonly(root):
        return _readonly_payload(root)
    if conn is not None:
        r = redistill(root, sessions, conn=conn)
        v = revise(root, sessions, conn=conn)
        t = retire(root, conn=conn, windows=windows)
    else:
        r = redistill(root, sessions)
        v = revise(root, sessions)
        t = retire(root, windows=windows)
    return {"ok": bool(r.get("ok") and v.get("ok") and t.get("ok")),
            "redistill": r, "revise": v, "retire": t}
