"""evolve_config —— ㊲ 检索配置自进化：提案（config diff）+ guard + apply 写回
+ rollback（M8-G1-2；真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4㊲ + §5 验收
矩阵行 ㊲「+10% ∧ held-out 零回归；propose-only 默认；坏提案必滚」；验收
口径两条挂上限表·㊲ 守卫条款（引据文件=内部竞品库文件，v3.5.0-pre 撤回本仓不含；真源=蓝图 §4㊲）
「五步闭环+held-out 分割+propose-only 默认」——config 写回 diff 测试与
guard 注入必滚是该条款在本模块的可执行化身，tests/test_evolve_config.py
C2/B2 组号）。

**验收口径 ↔ 交付面**（五步闭环「度量→提案→guard→应用→回滚」中本模块承载
后四步的原语；上一轮反馈钉的两条各有其钉，tests/test_evolve_config.py 组号）：

  ①「提案=diff」→ `propose`：信号（键→建议值）夹界去噪成 config diff——
     只动 `TUNABLES` 白名单键、越界夹回、与现值相同者丢弃；提案身份 =
     canonical diff 的确定性指纹（同 diff 同 id，幂等与防重提的地基）。
  ②「guard=held-out 零回归+多样性约束」→ `guard`：held-out 指标逐项
     candidate ≥ baseline（零回归，任一指标倒退即红）；多样性=diff 非空
     ∧ 每键改动 ≥ 相对步长 ∧ 同 diff 提案未入过 guard/apply 账（防循环
     重提——已评估过的提案不再是新知识）。
  ③「应用=config 写回+git commit」→ `apply`：propose-only 默认（不带
     allow_apply=True 一律拒绝，蓝图「人审 apply」的字面兑现）；账面裁定
     ——apply 只认 `evolve_log` 里的 guard 绿行（不认调用方口头），且写
     回前用账内凭据重算一遍零回归+夹界（防御纵深）；写回走 eco.toml 行
     编辑（只动目标键行，其余逐字节不动）+ `configs/` pathspec git commit；
  ④「坏提案必滚」→ 两道：guard 红行在场时 apply 必拒（写回零发生），
     B 组钉；apply 后才发现的坏提案走 `rollback` 显式回程（base 值写回+
     rollback commit），D 组钉。

**可调面白名单 = 死配置红线的正面应用**（config.py 模块 docstring 的教训
在本模块的第一道闸）：检索引擎常量（`SEARCH_LIMIT`/`CATALOG_LIMIT` 等）
在 retrieve.py 是 **import-time 绑定**（retrieve.py:21-24 `CATALOG_DEFAULT
= _config.CATALOG_LIMIT`），写进 eco.toml 没有任何运行时消费者——死配置。
所以 `TUNABLES` 只收**每次调用现读 `config.get` 的活消费者键**（每键行注
消费者位点）；门① MERGE_THRESHOLD、注入预算族、charter 总闸、LOAD_MAX_CHARS
等**治理内核/安全总闸键明确排除**——四道门是全局硬约束，不进自进化面
（㊲ propose-only 的人审是第二道闸，这里进不了白名单是第一道）。衰减参数
并入（蓝图 §4④「衰减参数调参并入㊲半自动提案」）待 DECAY_* 键有 eco.toml
读取点后随批登记，现在收进来就是造死配置，不做。

**边界与留账（如实登记）**：
  - 度量面归 evals/evolve（registry ㊲ 行命令 `python tools/eval.py --suite
    evolve`）——baseline/candidate 两份 held-out 指标由调用方测得传入，本
    模块只own判定与账，不own度量（「held-out 由出题人自造、无外部效度」
    的 B 级残差声明在蓝图 §4㊲ 原文，随验收矩阵行发布时携带）；
  - 「提案=recipe diff」的 recipe 参数面（㉘ 的 YAML 配方）是另一形态，
    随后继批接入；本批是 config 键面；
  - 账行落 `evolve_log` 专账（ACTIONS["sys"] 枚举世代冻结，ledger.py 顶部
    注——gitops git_log 专账同款裁决），五阶段（propose/guard/apply/
    rollback）全走这张表，「全过程账本行」的落地；
  - git 面复用 gitops 子进程收口（`_git` 无 shell/argv 直传/env 剥离/
    hooksPath 结构性收口——sync.py 先例，不复制第二份安全关键代码）；
    **git 缺席=写回 fail-closed**（配置写回+commit 必须同生同死，V5 旗标
    语义——不假装等价、不留无账突变，与 auto_commit 的 fail-open 相反：
    那是收尾装饰，这是真相源突变）；
  - config 写回生效时机 = 下一命令/进程（config.py「改配置=重开命令」的
    既有语义），本模块不热载；
  - run_tests.py GROUPS 组登记**已落**（run_tests.py:475「evolve-config」组，
    M8-G1 第1轮评审批 2026-11-24 补注册）；evals/evolve 接线、CLI 面
    （`eco evolve …`）随接线批（本批文件清单只授权本模块+测试）。
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import config, gitops, paths

# ── 可调面白名单（提案只许动这里的键）─────────────────────────────────
# toml 键 → (config 默认常量名, 下界, 上界)；全 int 档。每键必须是运行时
# config.get 活消费者（见模块 docstring「可调面白名单」）；缺省值必须落
# 在界内（否则全新根从默认值出发 propose 必撞界）。
TUNABLES = {
    # → ledger.prune_hit()（gates._auto_prune 经 config.get 实读，gates.py:1466
    #   ——maintain 非 dry-run 收尾顺带，gates.py:1503/1515；cli `eco prune`
    #   同款 cli.py:1224）
    "hit_keep_days": ("HIT_KEEP_DAYS", 30, 365),
    # → ledger.prune_inject_event()（gates.py:1476；cli.py:1228 同款）
    "inject_keep_days": ("INJECT_KEEP_DAYS", 30, 365),
    # → 同一 prune 链（gates.py:1470；cli.py:1226 同款）
    "circle_hit_keep_days": ("CIRCLE_HIT_KEEP_DAYS", 30, 365),
    # → cli.cmd_circles_stats()（cli.py:858）
    "circle_attach_suggest_after": ("CIRCLE_ATTACH_SUGGEST_AFTER", 1, 10),
}

# 写回的 toml 段（config._eco_by_name 只按末段键名归一，段名是组织面；
# 统一一段，写回 diff 测试好对账）。
_SECTION = "evolve"

# 多样性约束：每键改动幅度下限（相对现值；int 键再取 max(1, ·)）——微扰
# 凑数的「假提案」在 guard 就滚，不进 apply。
DIVERSITY_MIN_REL = 0.05

# 零回归判定的浮点容差（指标相等不算倒退）。
_EPS = 1e-12

# 全过程账（专账裁决见模块 docstring「边界与留账」；表名过 ledger.log 的
# ^[a-z_][a-z0-9_]*$ 白名单；append-only 无淘汰——guard/apply 裁定史是
# 多样性与 apply-once 的数据面，剪了防重提就失效）。
#
# **单源收敛（2026-11-24 评审必改②）**：evolve_log 是全库同名表，DDL 只许
# evolve._LOG_SCHEMA 一份（10+1 列五步表，step CHECK 枚举含本模块全部四
# 阶段）——本模块初版自带的 7 列窄表（phase/proposal 口径）与它同名异构，
# 接线批同根同跑双向 OperationalError（评审双向实锤）。本模块写面做列名
# 映射（phase→step、proposal→proposal_id；verdict JSON 文本照 TEXT 列落）
# 后复用 evolve.ensure 建表——绝不 here 建第二份 DDL。
EVOLVE_LOG_TABLE = "evolve_log"

_GIT_MSG_PREFIX = "eco evolve"   # commit subject 识别前缀（对账面，与
                                 # gitops._AUTO_COMMIT_PREFIX 的 "eco auto
                                 # commit (" 不同形，reconcile 不误接）


# ── 基础面 ──────────────────────────────────────────────────────────────

def _root(root) -> Path:
    """Root 或任意路径 → 根路径（gitops._root 同款口径）。"""
    return Path(getattr(root, "path", root))


def current(root) -> dict[str, int]:
    """白名单键的现生效值（config.get 运行时实读——白名单的消费语义就是
    「每键有活 config.get 读取点」，这里也走同一入口，不走 getattr 常量）。"""
    out = {}
    for key, (const, _lo, _hi) in TUNABLES.items():
        default = getattr(config, const)
        try:
            out[key] = int(config.get(_root(root), const, default))
        except (TypeError, ValueError):
            out[key] = int(default)   # 坏值回缺省（config.effective_gate_
                                      # stale_days 同款纪律），提案不踩字符串
    return out


def _clamp(key: str, value, cur: dict) -> tuple[int, bool]:
    """建议值 → 夹界 int。返回 (值, 是否被夹)。"""
    _const, lo, hi = TUNABLES[key]
    try:
        v = int(value)
    except (TypeError, ValueError):
        v = cur[key]
    if v < lo:
        return lo, True
    if v > hi:
        return hi, True
    return v, False


def _canonical(diff: dict) -> str:
    """diff 的确定性串形态（提案身份的原料；sorted 保证键序稳定）。"""
    return ";".join("%s=%d" % (k, diff[k]) for k in sorted(diff))


def _log(root, conn, row: dict, rec: dict) -> bool:
    """evolve_log 账行（「全过程账本行」的落点）。conn=None 自开自关自提交；
    传打开的连接只写行不代提交（接线批事务内形态）。fail-open（gitops.
    _log_commit 同款）：账写失败落 rec["ledger_error"] 不回收执——git/写回
    面先说真，账缺口如实可见，不冒充落账。"""
    from . import evolve, ledger   # 惰性（仓库惯例）：读面/无账路径不付 import 面
    # 列名映射到 evolve_log 单源 schema（见模块顶部「单源收敛」注）：
    # phase→step、proposal→proposal_id；其余列名两口径本就同名。
    mapped = {
        "ts": row["ts"],
        "step": row["phase"],
        "proposal_id": row["proposal"],
        "diff": row["diff"],
        "verdict": row["verdict"],
        "ref": row["ref"],
        "note": row["note"],
    }
    own = conn is None
    try:
        if own:
            conn = ledger.open_rw(_root(root) / "eco.db")
        if not evolve.ensure(conn):   # 建账单源（evolve._LOG_SCHEMA）
            rec["ledger_error"] = "evolve-log-table-unavailable"
            return False
        ledger.log(conn, EVOLVE_LOG_TABLE, mapped)
        if own:
            conn.commit()
        return True
    except Exception as exc:   # noqa: BLE001 - fail-open（见 docstring）
        rec["ledger_error"] = "%s:%s" % (type(exc).__name__, str(exc)[:120])
        return False
    finally:
        if own and conn is not None:
            conn.close()   # open_rw 中途抛错时 conn 仍 None，不空关


def _history(root, conn, proposal_id: str,
             phases: tuple[str, ...]) -> list[dict]:
    """同 id 提案在指定阶段的既有账行（repeat / apply-once 判据）。conn
    为 None 时自开只读连接（库缺席 open_ro 回 None——新根首提案没有历史
    是常态不是错误）；表未建/查询失败一律空史 fail-open。行取值用
    zip(列名)——不依赖连接的 row_factory（调用方传入的裸连接也要能用）。
    列名按单源 schema（step/proposal_id，见模块顶部「单源收敛」注）。"""
    try:
        own = conn is None
        if own:
            from . import ledger
            conn = ledger.open_ro(_root(root) / "eco.db")
            if conn is None:
                return []
        q = ("SELECT step, diff, verdict, ref FROM evolve_log "
             "WHERE proposal_id=? AND step IN (%s) ORDER BY rowid"
             % ",".join("?" * len(phases)))
        cols = ("phase", "diff", "verdict", "ref")
        rows = [dict(zip(cols, r)) for r in
                conn.execute(q, (proposal_id, *phases)).fetchall()]
        if own:
            conn.close()
        return rows
    except Exception:   # noqa: BLE001 - 空史兜底（fail-open，见 docstring）
        return []


# ── ① 提案（信号 → config diff；「提案=diff」的字面兑现）────────────────

def propose(root, signal: dict, conn=None, note: str = "") -> dict:
    """把调参信号（{toml 键: 建议值}）夹界去噪成 config diff 提案。

    规则：白名单外的键 ValueError 炸响（信号面拼错是调用方 bug，当场炸好
    过落一份永不生效的假提案）；建议值夹进 [lo, hi]（被夹的键如实回执）；
    与现值相同的键丢弃（no-op 提案零账行零产出）。提案身份 = canonical
    diff 指纹（同 diff 同 id——幂等与 guard 防重提的地基）。

    propose-only：本函数绝不碰 eco.toml（写回权在 apply，且默认拒绝）。

    回执：{ok, noop, clamped, proposal?, why?}；proposal =
    {id, diff, base, ts, note}。"""
    rec: dict = {"ok": True, "noop": False, "clamped": []}
    bad = [k for k in (signal or {}) if k not in TUNABLES]
    if bad:
        raise ValueError("evolve_config.propose: 信号键 %s 不在 TUNABLES 白名单 "
                         "(%s)——提案只动白名单键" % (sorted(bad), sorted(TUNABLES)))
    cur = current(root)
    diff: dict[str, int] = {}
    for key, value in (signal or {}).items():
        v, clamped = _clamp(key, value, cur)
        if clamped:
            rec["clamped"].append("%s:=%d" % (key, v))
        if v != cur[key]:
            diff[key] = v
    if not diff:
        rec["noop"] = True   # 无事件不落账：空提案不是过程，是「无事发生」
        return rec
    proposal = {
        "id": "ev-" + paths.fingerprint("evolve-config/1", _canonical(diff)),
        "diff": diff,
        "base": {k: cur[k] for k in diff},   # 回滚面（rollback 写回 base）
        "ts": paths.now(),
        "note": note,
    }
    rec["proposal"] = proposal
    _log(root, conn, {
        "ts": proposal["ts"], "phase": "propose", "proposal": proposal["id"],
        "diff": json.dumps(diff, sort_keys=True), "verdict": "proposed",
        "ref": "", "note": note[:200],
    }, rec)
    return rec


# ── ② guard（held-out 零回归 + 多样性约束；「坏提案必滚」的第一道）──────

def guard(root, proposal: dict, baseline: dict, candidate: dict,
          conn=None) -> dict:
    """提案裁定：零回归 + 多样性，落 guard 账行（apply 只认这里的绿行）。

    held-out 零回归：baseline/candidate 是调用方在 **held-out 分割**上测得
    的指标（本模块不own度量——evals/evolve 的事），逐指标
    `candidate[m] ≥ baseline[m] − ε`，任一倒退即红（regressions 逐项列账，
    「+10% 提升」判据是评测面的事，guard 只守下界）。
    多样性三则：diff 非空；每键 |Δ| ≥ max(1, |base|·DIVERSITY_MIN_REL)
    （微扰凑数即滚）；同 id 提案已有 guard/apply/rollback 账行 → repeat
    （已评估过的不再是新知识，防循环重提空转）。

    回执：{ok, why, regressions, proposal, verdict}；裁定全文（含两份指标
    凭据）落 verdict 列——apply 的复核凭据就是这行账，不留第二个真源。"""
    rec = {"ok": False, "why": "", "regressions": {}, "proposal": "",
           "verdict": {}}
    pid = str((proposal or {}).get("id", ""))
    diff = dict((proposal or {}).get("diff") or {})
    rec["proposal"] = pid
    verdict: dict = {"ok": False, "why": "", "regressions": {},
                     "baseline": {}, "candidate": {}}

    def _finish(why: str) -> dict:
        verdict["why"] = why
        verdict["ok"] = not why
        rec["why"] = why
        rec["ok"] = not why
        rec["regressions"] = verdict["regressions"]   # 逐项倒退列账（回执面）
        rec["verdict"] = verdict
        _log(root, conn, {
            "ts": paths.now(), "phase": "guard", "proposal": pid,
            "diff": json.dumps(diff, sort_keys=True),
            "verdict": json.dumps(verdict, sort_keys=True),
            "ref": "", "note": why[:200],
        }, rec)
        return rec

    if not pid or not diff:
        return _finish("empty-diff" if not diff else "no-id")
    unknown = [k for k in diff if k not in TUNABLES]
    if unknown:
        return _finish("unknown-key:%s" % ",".join(sorted(unknown)))
    base = dict((proposal or {}).get("base") or {})
    for k, v in diff.items():
        _const, lo, hi = TUNABLES[k]
        if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
            return _finish("out-of-bounds:%s" % k)
        if not isinstance(base.get(k), int):
            # base 缺键/坏键：回滚没有坐标（rollback 盲恢复会覆盖别人的
            # 合法改动），宁可在这里滚，不把残缺提案放进 apply 候选。
            return _finish("no-base:%s" % k)

    # 指标凭据形态：两份非空 dict、同键集、值可 float 且**有限**——形态
    # 不对不是「零回归通过」，是「没得判」，fail-closed 宁拒不猜。非有限
    # 值（NaN/±inf）单列判据（2026-11-24 评审必改）：float() 对它们不抛，
    # 但 NaN 的一切比较恒 False → `cd[m] < bl[m] - _EPS` 不成立 → 零回归
    # 假绿（探针实跑 guard(..., {'recall@5': nan}, ...) 返回 ok=True 且在
    # 有 eco.toml 的根上 apply 真实写盘）——与 evolve.py:115 _v_num_min 对
    # 旋钮值的 isfinite 闸同判据（同仓库两个 guard 不许一边修一边漏）。
    try:
        bl = {m: float(v) for m, v in (baseline or {}).items()}
        cd = {m: float(v) for m, v in (candidate or {}).items()}
    except (TypeError, ValueError):
        return _finish("bad-metrics")
    if not bl or set(bl) != set(cd) or any(
            not (math.isfinite(bl[m]) and math.isfinite(cd[m])) for m in bl):
        return _finish("bad-metrics")

    # 零回归（逐指标下界；ε 容差=相等不算倒退）
    regressions = {m: [bl[m], cd[m]] for m in sorted(bl)
                   if cd[m] < bl[m] - _EPS}
    verdict["regressions"] = regressions
    verdict["baseline"], verdict["candidate"] = bl, cd
    if regressions:
        return _finish("regression")

    # 多样性①：非平凡步长
    for k in sorted(diff):
        old = base.get(k, current(root).get(k, 0))
        step = max(1, round(abs(old) * DIVERSITY_MIN_REL))
        if abs(diff[k] - old) < step:
            return _finish("diversity-step:%s" % k)
    # 多样性②：防重提（本提案已评估/已应用过 → 不是新提案）
    if _history(root, conn, pid, ("guard", "apply", "rollback")):
        return _finish("repeat")

    return _finish("")   # 绿：why 空串 = 无异议


# ── ③ apply（config 写回 + git commit；propose-only 默认）────────────────

def apply(root, proposal: dict, allow_apply: bool = False,
          conn=None) -> dict:
    """guard 绿提案 → eco.toml 写回 + configs/ git commit。

    三道闸（顺序即防线）：
      1. propose-only 默认阀：`allow_apply` 缺省 False 一律拒——蓝图「默认
         propose-only（人审 apply），全自动需显式 opt-in」的字面兑现；
      2. 账面裁定：只认 `evolve_log` 里本提案的 **guard 绿行**（裁定凭据含
         两份指标，落账时冻结——apply 不接受调用方口头传新指标），无行拒
         （no-guard）、红行拒（guard-red）、账行 diff 与提案不一致拒
         （diff-tampered——提案身份只锚 id，内容凭据以账行为准）；
      3. 复核纵深：写回前用**账内凭据**重算零回归 + 白名单/夹界 + base 漂
         移（现值 ≠ 提案 base → base-drifted，说明 base 快照后有人动过配置，
         必须重新 propose 而不是拿旧提案覆写）。

    写回 = eco.toml 行编辑（`_edit_toml`：只动目标键行，注释与其余行逐字节
    不动——「config 写回 diff 测试」的对账面）+ `configs/` pathspec commit
    （add/commit 双侧限定，与 gitops.auto_commit 的 memories pathspec 同款
    纪律：不夹带他人暂存杂物）。**git 缺席 fail-closed**（模块 docstring
    「边界与留账」：写回与 commit 同生同死，不产生无账突变）。

    回执：{ok, applied, committed, ref, changed, why?, skipped?, rolled?,
    ledger_error?}。commit 失败但已写盘 → ok=False + written 事实如实回执
    （不回收执、不假装没写）。"""
    rec = {"ok": False, "applied": False, "committed": False, "ref": "",
           "changed": [], "written": False, "why": "", "rolled": False}
    pid = str((proposal or {}).get("id", ""))
    diff = dict((proposal or {}).get("diff") or {})
    base = dict((proposal or {}).get("base") or {})

    if not allow_apply:
        rec["why"] = "propose-only"   # 默认阀：不落账不写盘（申请被拒不是事件）
        rec["rolled"] = True
        return rec
    unknown = [k for k in diff if k not in TUNABLES]
    no_base = [k for k in diff if not isinstance(base.get(k), int)
               or isinstance(base.get(k), bool)]
    if not pid or not diff or unknown or no_base:
        # base 残缺同 guard 的 no-base 判据先收口（guard 侧的防线只守 guard
        # 的入参——写回面的提案 dict 未必过了那道，见下方 tamper 判据注）：
        # 盲恢复没有坐标，写回会以崩溃或覆写收场，拒在触盘之前。
        rec["why"] = ("no-base:%s" % ",".join(sorted(no_base)) if no_base
                      else "unknown-key" if unknown else
                      ("empty-diff" if not diff else "no-id"))
        rec["rolled"] = True
        return rec

    # 闸 2+3：账面裁定 + 账内凭据复核
    guard_rows = _history(root, conn, pid, ("guard",))
    if not guard_rows:
        rec["why"] = "no-guard"
        rec["rolled"] = True
        return rec
    # repeat 行不进裁定（L3，M8-G1 第4轮评审必改，2026-11-25）：同提案重复
    # guard 会落 verdict=repeat 的红行（防重提的多样性判据②）——apply 认
    # last-row 时首绿行被 repeat 行永久屏蔽（绿行在场也 guard-red 拒绝，
    # 且每次重试 repeat 行再多一行自强化）。裁定凭据 = 最新的**非 repeat**
    # guard 行（绿行/实质红行都在此列）；全 repeat = 从未有过实质裁定，
    # 仍按 no-guard 拒。
    def _is_repeat(row) -> bool:
        # verdict 列存裁定全文 JSON（guard 落账形态）——why 字段才是判定位；
        # 非 JSON 形态（旧账/坏账）按字面包含判，同样不误放。
        try:
            return json.loads(row["verdict"] or "{}").get("why") == "repeat"
        except ValueError:
            return "repeat" in (row["verdict"] or "")

    substantive = [r for r in guard_rows if not _is_repeat(r)]
    if not substantive:
        rec["why"] = "no-guard"
        rec["rolled"] = True
        return rec
    try:
        verdict = json.loads(substantive[-1]["verdict"] or "{}")
    except ValueError:
        verdict = {}
    if not verdict.get("ok"):
        rec["why"] = "guard-red"      # 坏提案必滚第一道：绿行不在场必不写
        rec["rolled"] = True
        return rec
    bl = verdict.get("baseline") or {}
    cd = verdict.get("candidate") or {}
    # 复核判据同样先过有限值闸（评审必改，2026-11-24）：账行 verdict 是
    # JSON 文本，json.loads 默认接受 NaN 字面量——手植 NaN 凭据在账内复核
    # 路上不闸，`float(cd[m]) < float(bl[m]) - _EPS` 恒 False 又是假绿。
    if not bl or set(bl) != set(cd) or any(
            not (math.isfinite(float(bl[m])) and math.isfinite(float(cd[m])))
            for m in bl):
        rec["why"] = "recheck-regression"   # 账内凭据复核不过（被篡改/坏账）
        rec["rolled"] = True
        return rec
    if any(float(cd[m]) < float(bl[m]) - _EPS for m in bl):
        rec["why"] = "recheck-regression"   # 账内凭据复核不过（被篡改/坏账）
        rec["rolled"] = True
        return rec
    for k, v in diff.items():
        _const, lo, hi = TUNABLES[k]
        if not isinstance(v, int) or not lo <= v <= hi:
            rec["why"] = "out-of-bounds:%s" % k
            rec["rolled"] = True
            return rec
    # diff 篡改判据（提案身份只锚 id，不锚内容——同 id 换 diff 的偷改提案
    # 会越过 guard 的裁定直接写盘，提案身份形同虚设）：账行 diff 是 propose
    # 时刻冻结的 canonical 串，与本提案不一致 = 内容被换，必拒。verdict 里
    # 也没有 diff（凭据只载指标），这行账是唯一的内容凭据。
    if substantive[-1]["diff"] != json.dumps(diff, sort_keys=True):
        rec["why"] = "diff-tampered"
        rec["rolled"] = True
        return rec

    # 已在目标态（幂等重放）/ base 漂移——先于 git 面 fail fast 不惊动仓库；
    # 判序：先看是否已在目标态（apply 过的提案重放不该误判 base-drifted），
    # 再看 base 漂移（base 全键在场由 guard 的 no-base 判据保证，这里不静默
    # 容忍缺键）。
    cur = current(root)
    if all(cur[k] == diff[k] for k in diff):
        rec["ok"] = True
        rec["skipped"] = "already-applied"
        _log(root, conn, {
            "ts": paths.now(), "phase": "apply", "proposal": pid,
            "diff": json.dumps(diff, sort_keys=True),
            "verdict": "already-applied", "ref": "", "note": "",
        }, rec)
        return rec
    if any(cur[k] != base[k] for k in diff):
        rec["why"] = "base-drifted"
        rec["rolled"] = True
        return rec

    # git 面（fail-closed，见 docstring）
    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["why"] = "root-readonly"
        return rec
    if not gitops.available():
        rec["why"] = "no-git"
        return rec
    try:
        gitops.ensure_allowed(root, "add")
        gitops.ensure_allowed(root, "commit")   # vault 白名单外炸响（调用方不吞）
    except gitops.GitRestrictedError as exc:
        rec["why"] = "git-restricted:%s" % str(exc)[:150]
        return rec
    repo = gitops.ensure_repo(rp)
    if not repo["ok"]:
        rec["why"] = "repo:%s" % repo.get("why", "")[:100]
        return rec
    rc, tracked, err = gitops._git(rp, "ls-files", "--", "configs")
    if rc != 0:
        rec["why"] = "ls-files:%s" % err.strip()[:100]   # 失败态收口——rc 被
        return rec                                       # 下一行覆盖曾静默放行
    rc, dirty, err = gitops._git(rp, "status", "--porcelain", "--", "configs")
    if rc != 0:
        rec["why"] = "status:%s" % err.strip()[:100]
        return rec
    if tracked.strip() and dirty.strip():
        rec["why"] = "worktree-dirty"   # 不裹挟用户未快照的配置改动
        return rec
    if not tracked.strip() and dirty.strip():
        # L2（M8-G1 第4轮评审必改，2026-11-25）：configs 从未 commit 时
        # tracked=''，原判据整体跳过脏检查——untracked 的 eco.toml 手改被
        # 写回直接覆写。tracked 空但 status 有输出（?? 行）= 用户手配尚未
        # 入库，同样不裹挟（与 tracked 档同一立场：写回只收快照过的改动）。
        rec["why"] = "worktree-dirty:untracked"
        return rec

    paths.sync_writes()   # commit 快照磁盘字节（屏障语义见 paths.sync_writes）
    changed = _edit_toml(config.toml_path(rp), diff)
    rec["written"] = bool(changed)
    if not changed:
        rec["why"] = "no-op-write"   # 行编辑零改动（diff 全为同值不可能到此——
        return rec                   # already-applied 先拦；防呆收口）
    msg = "%s apply (%s) %s keys=%s" % (_GIT_MSG_PREFIX, paths.now(), pid[:16],
                                        ",".join(sorted(changed)))
    rc, _out, err = gitops._git(rp, "add", "-A", "--", "configs")
    if rc != 0:
        rec["why"] = "add:%s" % err.strip()[:100]
        return rec
    rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                "commit", "-m", msg, "--", "configs")
    if rc != 0:
        rec["why"] = "commit:%s" % err.strip()[:100]   # 写盘已成无 commit：回执
        return rec                                     # 如实，不假装没写
    rc, ref, _e = gitops._git(rp, "rev-parse", "HEAD")
    rec.update(ok=True, applied=True, committed=True, ref=ref.strip(),
               changed=sorted(changed))
    _log(root, conn, {
        "ts": paths.now(), "phase": "apply", "proposal": pid,
        "diff": json.dumps(diff, sort_keys=True), "verdict": "applied",
        "ref": rec["ref"], "note": "keys=%s" % ",".join(sorted(changed)),
    }, rec)
    return rec


# ── ④ rollback（apply 后才发现的坏提案的显式回程；「必滚」第二道）────────

def rollback(root, proposal: dict, allow_apply: bool = False,
             conn=None) -> dict:
    """把提案写回的键恢复成 base 值 + rollback commit。

    前置：apply 账行在场（没应用过就无所谓回滚——no-apply-record）；现值
    仍等于提案目标值（否则配置已漂移，盲恢复会覆盖别人的合法改动——
    drifted 拒绝，由人重新 propose）。propose-only 阀/git fail-closed 与
    apply 同口径。

    回执：{ok, rolled_back, committed, ref, changed, why?, ledger_error?}。"""
    rec = {"ok": False, "rolled_back": False, "committed": False, "ref": "",
           "changed": [], "written": False, "why": ""}
    pid = str((proposal or {}).get("id", ""))
    diff = dict((proposal or {}).get("diff") or {})
    base = dict((proposal or {}).get("base") or {})
    if not allow_apply:
        rec["why"] = "propose-only"
        return rec
    if not pid or not diff or any(k not in TUNABLES for k in diff):
        rec["why"] = "bad-proposal"
        return rec
    if not _history(root, conn, pid, ("apply",)):
        rec["why"] = "no-apply-record"   # 回滚的对象是已应用的提案，账为准
        return rec
    cur = current(root)
    drifted = [k for k in diff if cur.get(k) != diff[k]]
    if drifted:
        rec["why"] = "drifted:%s" % ",".join(sorted(drifted))
        return rec

    rp = _root(root)
    if getattr(root, "readonly", False):
        rec["why"] = "root-readonly"
        return rec
    if not gitops.available():
        rec["why"] = "no-git"
        return rec
    try:
        gitops.ensure_allowed(root, "add")
        gitops.ensure_allowed(root, "commit")
    except gitops.GitRestrictedError as exc:
        rec["why"] = "git-restricted:%s" % str(exc)[:150]
        return rec
    repo = gitops.ensure_repo(rp)
    if not repo["ok"]:
        rec["why"] = "repo:%s" % repo.get("why", "")[:100]
        return rec
    rc, tracked, err = gitops._git(rp, "ls-files", "--", "configs")
    if rc != 0:
        rec["why"] = "ls-files:%s" % err.strip()[:100]   # 失败态收口——rc 被
        return rec                                       # 下一行覆盖曾静默放行
    rc, dirty, err = gitops._git(rp, "status", "--porcelain", "--", "configs")
    if rc != 0:
        rec["why"] = "status:%s" % err.strip()[:100]
        return rec
    if tracked.strip() and dirty.strip():
        rec["why"] = "worktree-dirty"
        return rec

    paths.sync_writes()
    missing = [k for k in diff if not isinstance(base.get(k), int)
               or isinstance(base.get(k), bool)]
    if missing:
        # 部分缺 base 与全缺同判（no-base）：写回要么全键有坐标、要么不动盘
        # ——半还原的 toml 比不还原更难对账（apply 侧 no-base 同款判据）。
        rec["why"] = "no-base:%s" % ",".join(sorted(missing))
        return rec
    changed = _edit_toml(config.toml_path(rp),
                         {k: base[k] for k in diff})
    rec["written"] = bool(changed)
    if not changed:
        rec["why"] = "no-op-write"
        return rec
    msg = "%s rollback (%s) %s keys=%s" % (_GIT_MSG_PREFIX, paths.now(),
                                           pid[:16],
                                           ",".join(sorted(changed)))
    rc, _out, err = gitops._git(rp, "add", "-A", "--", "configs")
    if rc != 0:
        rec["why"] = "add:%s" % err.strip()[:100]
        return rec
    rc, _out, err = gitops._git(rp, "-c", "commit.gpgsign=false",
                                "commit", "-m", msg, "--", "configs")
    if rc != 0:
        rec["why"] = "commit:%s" % err.strip()[:100]
        return rec
    rc, ref, _e = gitops._git(rp, "rev-parse", "HEAD")
    rec.update(ok=True, rolled_back=True, committed=True, ref=ref.strip(),
               changed=sorted(changed))
    _log(root, conn, {
        "ts": paths.now(), "phase": "rollback", "proposal": pid,
        "diff": json.dumps({k: base[k] for k in diff}, sort_keys=True),
        "verdict": "rolled-back", "ref": rec["ref"],
        "note": "keys=%s" % ",".join(sorted(changed)),
    }, rec)
    return rec


# ── eco.toml 行编辑写回（「config 写回 diff 测试」的对账面）──────────────

def _edit_toml(path: Path, updates: dict[str, int]) -> list[str]:
    """目标段内既有键原位替换（注释与其余行逐字节不动），缺键补到段内
    （段不在场则文件尾起新段）。返回实际改动的键名（diff 测试对账用）。

    只承载 int 值（白名单全 int 档）；行编辑不做 TOML 全量重写——tomllib
    只读不写，第三方 tomlwt 不进依赖（core 纯 stdlib 档）。**字节保真**：
    从 bytes 读（不走 read_text 的通用换行翻译——Windows 上会把 \r\n 静默
    归一成 \n，违反「其余行逐字节不动」）、逐行保留原行尾、utf-8 解码失败
    一律不碰盘（坏编码文件不是本模块的改写对象，宁拒不猜）。"""
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, ValueError):
        return []
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True) if text else []
    header = "[%s]" % _SECTION
    pending = dict(updates)
    changed: list[str] = []
    in_section = False
    sec_start = -1        # 段头行的下标（段头在场但段内零键行时补插用）
    sec_end = -1          # 段内最后一**键**行的下标（缺键补段尾用）
    for i, ln in enumerate(lines):
        s = ln.strip()
        # 段头判定剥注释尾（L1，M8-G1 第4轮评审必改，2026-11-25）：
        # '[evolve] # machine' 这类装饰段头此前不认——缺键时去文件尾
        # 另起一段 → 同名双段头 → tomllib 'Cannot declare … twice' →
        # config.load fail-open 全默认、用户全部既有配置静默失效。
        # （剥尾须在 endswith(']') 之前——装饰段头整行 strip 后不以 ]
        # 结尾，先判形状会把它挡在段头分支外。）
        s = s.split("#", 1)[0].strip()
        if s.startswith("[") and s.endswith("]"):
            if s == header:
                in_section = True
                sec_start = i   # 段头命中即记位——段内可以没有任何键行
            else:
                in_section = False
            continue
        if not in_section or "=" not in s:
            continue
        sec_end = i
        key = s.split("=", 1)[0].strip()
        if key in pending:
            new_ln = "%s = %d%s" % (key, pending.pop(key),
                                    "\r\n" if ln.endswith("\r\n") else "\n")
            if lines[i] != new_ln:
                lines[i] = new_ln
                changed.append(key)
    if pending:
        block = ["%s = %d%s" % (k, pending.pop(k), eol)
                 for k in sorted(pending)]
        changed.extend(b.split(" ", 1)[0] for b in block)
        if sec_end >= 0:   # 段在场且有键行：补段尾
            if not lines[sec_end].endswith("\n"):
                # 目标段末行无尾换行（文件末行被截）：先补齐行尾再插——
                # 与「段不在场」分支的补齐守卫同款；否则插入块直接拼进
                # 末行（`hit_keep_days = 60inject_keep_days = 45`）坏整个
                # toml，而 config.load 对坏 toml fail-open 回全默认。
                lines[sec_end] += eol
            lines[sec_end + 1:sec_end + 1] = block
        elif sec_start >= 0:
            # 段头在场但段内零键行（只有注释/空行，或段头是文件末行）：
            # 补插在段头行**之后**——若去文件尾起新段，会在同文件里写出
            # 第二个 [evolve] 段头（tomllib 'Cannot declare … twice'，且
            # rollback 走同一函数只会改到坏段、永不自愈）。
            if not lines[sec_start].endswith("\n"):
                lines[sec_start] += eol   # 裸段头无尾换行：先补齐再插
            lines[sec_start + 1:sec_start + 1] = block
        else:              # 段不在场（含空文件）：文件尾起新段
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += eol   # 无尾换行的既有内容先补齐再起新段
            elif lines:
                lines.append(eol)  # 与既有内容隔一空行（段的组织惯例）
            lines.append(header + eol)
            lines.extend(block)
    if not changed:
        return []   # 逐字节零改动（防呆：不动盘不返回假 changed）
    path.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(path, "".join(lines))
    return sorted(changed)
