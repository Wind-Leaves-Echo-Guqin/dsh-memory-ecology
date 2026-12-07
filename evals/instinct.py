#!/usr/bin/env python3
"""evals.instinct —— ㊷ 习惯置信度学习（instincts）· 三轴自证 eval（M7-G2-2）
（蓝图 §4㊷ 行 882-896 / 上限表·㊷；registry ㊷ 命令 =
``python tools/eval.py --suite instinct``）。

验收口径（挂上限表 ㊷ 判据，上一轮反馈钉定）：

    A/B 效用 ≥+15pp（vs holdout）+ ECE<0.1（累积真账+校准曲线）+ 自动日落 e2e
    ——截断显式标注。

**三轴对账（机制 = src/memory_ecology/instinct.py）**：

  1) **效用轴**：冻结分流协议（sha256(session) 前 8 hex %100 < HOLDOUT_PCT）
     把会话分 inject/holdout 两臂——inject 臂走 session_start 注入面并落
     inject_event 账行，holdout 臂注入豁免、observe 臂同构观察；采纳率 =
     adopt / 全信号（adopt+reject+override+miss），逐臂出数，判据 Δ ≥ +15pp。
  2) **校准轴**：**时间窗分割**收口「合成日志验自家规则是循环」——cutoff 前
     账出 Beta 后验（置信度），cutoff 后账出实测 adopt 频率，两段独立；逐
     instinct 校准误差 + 按后账观测数加权的面板 ECE（校准曲线数据随回执发
     布）；超线 instinct 自动降级 propose-only 后**注入面 ECE** 作判据账
     （全面板 ECE 同步发布——超标本身是降级动作的必要性证据）。
  3) **自净轴**：滑动窗口效用（SUNSET_RULES 加权账）<0 → 日落提案入
     dream_queue（㊲ propose-only 通道）→ dream.claim 领班 → 人审 apply
     （review sunset → retired，留档零删除）——e2e 断言。

**内部口径（合成替身——如实标注，超越主张挂起）**：累积账=**冻结反事实账
**（本文件内字面量表：面板 PANEL × 速率 RATE × 确定性分层抽取——非随机种子
（u=(idx*37+11)%100/100，同输入恒同输出、跨机器可复现），非随机数生成器），
非生产 instinct_signal 真账。真账形态与机制完全同构（同一套 record/associate/
update/calibrate/sunset 面），生产信号采集点（cli/serve tool 事件流）接线后
本套件换源即可出真账数字——当前回执 dataset_placeholder=true 如实带标，
「蓝图㊷ 等级 C 升级路径（跨用户真账积累→B）」未达成前超越主张挂起。反事实
模型（注入因果增量 boost、漂移 instinct 的前后账速率差）是**被测机制外**的
冻结输入——采纳行为不是被测代码生成的，效用/校准判据测的是机制对给定行为
账的归因与响应（置信度收敛、超线降级、负效用日落），不给被测代码送分。

**机制断言（criteria 机制行，与三轴同账）**：三因子排序（score=置信×相关×
新鲜，逐条重算对账）；预算内截断显式标注（标注行在场+出账/截断条数对账）；
holdout 豁免注记+holdout 臂零 inject_event 账行；信号账幂等（同账重放零新
行）；UPDATE_RULES 独立复算对账（alpha/beta=先验+Σ权重）；分流确定性（同
会话恒同臂）；降级复权（restore 人审面）；日落提案幂等（同窗重放零新行）；
再日落拒绝/active 拒 restore 状态机；零物理删除（retired 文件留档）。

红线（同 evals/skills）：既有 .eco 根拒绝；commit fail-fast；receipts 契约
单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP。**limit 不
消费**：反事实账=固定会话数全量跑，无切片语义——limit 非 None 显式
ValueError（不假装修剪）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    dream, instinct, ledger, root as rootmod, similarity)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/skills.py / evals/curriculum.py main 同款）：dev
# 直跑 `python evals/instinct.py`（或编程直调 run()）时宿主 MEMORY_ECOLOGY_*
# 旗标会把相似度/检索带位拖出实测标定档。run() 启动即摘（官方分发路在
# tools/eval.py 已摘，此处幂等）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "instinct-ab-ece-sunset/1"
DATASET_VERSION = "instinct-synth/1"      # 冻结反事实账版本（字面量表，见下）
TH_AB_PP = 15.0                           # 效用轴：A/B 采纳率增量下限（百分点）
TH_ECE = 0.1                              # 校准轴：注入面面板 ECE 上限
TH_ARM_MIN = 30                           # 分流稳健性：每臂信号数下限（臂太小不出数）

# ── 冻结反事实账（字面量表——dataset sha256 对这份字节负责）────────────
#
# PANEL：本能面板（statement/trigger/expect/forbid 显式登记——关联窗口按
#   op 词面归因，零 LLM）。
# RATE：反事实行为模型（被测机制外的冻结输入——模块 docstring「不给被测代码
#   送分」注）。adopt=本能期望动作发生；reject=反例动作发生（本能被违例）；
#   miss=窗口收口无事件。boost=注入因果增量（只进 inject 臂——A/B 的因果面）；
#   phase2=漂移 instinct 的后账速率（前账高后账低——校准轴的被测对象）。

PANEL = [
    {"key": "I-smoke", "statement": "提交推送前先跑 smoke_matrix 冒烟再动手",
     "trigger": "提交,发布,推送", "expect": "smoke_matrix", "forbid": "force_push"},
    {"key": "I-search", "statement": "查资料先 web_search 再 web_fetch 落原文",
     "trigger": "查资料,检索,文档", "expect": "web_fetch", "forbid": "guess_url"},
    {"key": "I-note", "statement": "会话结论先落 pending 候选不过夜",
     "trigger": "结论,会话,记录", "expect": "pending_deposit", "forbid": "skip_deposit"},
    {"key": "I-chaos", "statement": "每次改文件前先全目录列清单逐个读一遍",
     "trigger": "改文件,编辑,重构", "expect": "list_all", "forbid": "read_all"},
    {"key": "I-drift", "statement": "写 SQL 前先 EXPLAIN 每条查询",
     "trigger": "SQL,数据库,查询", "expect": "explain", "forbid": "drop_table"},
]

RATE = {
    "I-smoke":  {"adopt": 0.50, "reject": 0.15, "boost": 0.30},
    "I-search": {"adopt": 0.50, "reject": 0.15, "boost": 0.30},
    "I-note":   {"adopt": 0.50, "reject": 0.15, "boost": 0.30},
    "I-chaos":  {"adopt": 0.20, "reject": 0.60, "boost": 0.00},   # 负效用：违例多
    "I-drift":  {"adopt": 0.50, "reject": 0.10, "boost": 0.30,    # 漂移：前账高
                 "phase2": {"adopt": 0.20, "reject": 0.10, "boost": 0.00}},
}

N_SESSIONS = 200                 # 反事实账会话数（每臂 ~100，每 instinct 后账 ~40 观测）
PHASE2_AT = 120                  # 校准时间窗分割点：前 120 会话=前账，后 80=后账
BASE_TS = datetime(2026, 11, 1, 8, 0, 0)   # 账基点（字面量——时间全账可复算）
SESSION_GAP = timedelta(minutes=7)         # 会话间隔（窗口 900s < 间隔，账不串窗）
NOISE_OP = "read_file"           # 无关噪声 op（关联窗口必须无视它）

REVIEWER = "评审席替身"           # 人审替身（skills REVIEWER 同款语义断言面）
REVIEW_NOTE = "instinct 日落 e2e 审（M7-G2-2 eval）"


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _draw(ctr: int) -> float:
    """确定性分层抽取：u=(idx*37+11)%100/100（37 与 100 互质——满周期覆盖，
    每 (臂,相,本能) 块内速率落在名义值 ±1/块大小；非随机种子，同输入恒同
    输出、跨机器逐字节可复现——模块 docstring「冻结反事实账」注）。"""
    return ((ctr * 37 + 11) % 100) / 100.0


def _rate_for(key: str, phase: int, arm: str) -> dict:
    """(instinct, 相, 臂) → 行为速率（冻结 RATE 表驱动；boost 只进 inject 臂
    ——注入因果增量的因果面；phase2 覆盖整臂（漂移与注入无关——两臂同漂）。"""
    r = dict(RATE[key])
    if phase >= 2 and "phase2" in RATE[key]:
        r.update(RATE[key]["phase2"])
    if arm == "inject":
        r["adopt"] = min(1.0, r["adopt"] + r["boost"])
    return r


def _dataset_sha() -> str:
    """数据集指纹：字面量表的规范 JSON sha256（跨机器逐字节稳定）。"""
    blob = json.dumps({"panel": PANEL, "rate": RATE, "sessions": N_SESSIONS,
                       "phase2_at": PHASE2_AT,
                       "base_ts": _iso(BASE_TS),
                       "window_seconds": instinct.WINDOW_SECONDS,
                       "holdout_pct": instinct.HOLDOUT_PCT},
                      sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _adoption_rate(rows: list[dict]) -> float | None:
    """采纳率 = adopt / 全信号（adopt+reject+override+miss；零信号 None）。"""
    if not rows:
        return None
    n = len(rows)
    a = sum(1 for r in rows if r["kind"] == "adopt")
    return a / n


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊷ 三轴自证 eval 的编程入口（分发契约同 evals.skills.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/put/信号入账是就地
      写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-instinct-<stamp>.json）。
    - ``limit``：**不消费**（反事实账=固定会话数全量跑，无切片语义）——
      非 None 显式 ValueError，不假装修剪。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（名单注：口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/put/"
                           "入账（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件反事实账=固定会话数全量跑，无 limit 切片语义；"
                         "正式口径恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    main_root = rootmod.init_root(root / "main")
    panel_ids = {}
    for p in PANEL:
        r = instinct.put(main_root, p["statement"], trigger=p["trigger"],
                         expect=p["expect"], forbid=p["forbid"],
                         source="eval-seed")
        if not r.get("ok"):
            raise RuntimeError("登记 instinct 失败：%s → %s" % (p["key"], r))
        panel_ids[p["key"]] = r["id"]
    if len(set(panel_ids.values())) != len(PANEL):
        raise RuntimeError("instinct id 碰撞（statement 非唯一身份）：%s"
                           % panel_ids)

    cutoff_iso = _iso(BASE_TS + SESSION_GAP * PHASE2_AT)
    end_iso = _iso(BASE_TS + SESSION_GAP * N_SESSIONS
                   + timedelta(seconds=instinct.WINDOW_SECONDS + 1))

    # ── 1) 反事实账两相生成（机制全账本化：inject_event 走 ledger.log，
    #      信号走 instinct_signal——效用/校准/日落全从账出数）────────────
    conn = main_root.connect()
    assoc_rows, obs_rows = [], []
    events_by_sid: dict[str, list] = {}    # 幂等重放面（5e）：同会话原事件流原样重喂
    close_by_sid: dict[str, str] = {}      # 同上：窗口收口时刻（sig 键含 miss 时间戳）
    draw_ctr: dict[tuple, int] = {}
    try:
        if not instinct.ensure(conn):
            raise RuntimeError("instinct_signal 表建不上（unavailable）")
        for i in range(N_SESSIONS):
            sid = "sess-%04d" % i
            anchor = BASE_TS + SESSION_GAP * i
            arm = instinct.assign(sid)
            phase = 1 if i < PHASE2_AT else 2
            if arm == "inject":
                # 真注入面：session_start 出载荷（此刻全部 active、query 空=
                # 无聚焦全量）→ inject_event 账行（cli cmd_catalog 同款写法）
                payload = instinct.session_start(main_root, session=sid)
                ids = [it["id"] for it in payload["items"]]
                chars = sum(len(it["statement"]) + 12 for it in payload["items"])
                ledger.log(conn, "inject_event", {
                    "ts": _iso(anchor), "session": sid, "source": "session-start",
                    "form": "instinct", "items": len(ids), "chars": chars,
                    "ids": ",".join(ids)[:500], "tokens": chars // 2})
                obs_ids = ids
            else:
                obs_ids = list(panel_ids.values())   # 对照臂：全面板观察
            events = [{"ts": _iso(anchor + timedelta(seconds=30)),
                       "op": NOISE_OP}]              # 无关噪声（必须被无视）
            for j, p in enumerate(PANEL):
                rate = _rate_for(p["key"], phase, arm)
                idx = draw_ctr[(arm, phase, p["key"])] = \
                    draw_ctr.get((arm, phase, p["key"]), -1) + 1
                u = _draw(idx)
                t_ev = anchor + timedelta(seconds=60 + 60 * j)
                if u < rate["adopt"]:
                    events.append({"ts": _iso(t_ev), "op": p["expect"]})
                elif u < rate["adopt"] + rate["reject"]:
                    events.append({"ts": _iso(t_ev), "op": p["forbid"]})
                # else：miss（无事件——窗口收口时由机制记账）
            # 收口时刻：observe 臂锚=首事件（+30s 噪声），窗口尾=锚+900s——
            # 收口必须晚于两臂窗口尾（+930s），否则 miss 不入账（首跑实测：
            # +901s 时 holdout 臂 miss 全缺、采纳率被抬高 25pp，A/B 反向）。
            now_close = _iso(anchor + timedelta(
                seconds=instinct.WINDOW_SECONDS + 120))
            events_by_sid[sid] = events
            close_by_sid[sid] = now_close
            if arm == "inject":
                assoc_rows.append(instinct.associate(
                    main_root, conn, events, session=sid, now=now_close))
            else:
                obs_rows.append(instinct.observe(
                    main_root, conn, events, session=sid, instinct_ids=obs_ids,
                    now=now_close))
            conn.commit()

        # ── 2) 贝叶斯-beta 更新（前账后验）+ 后账 + 终快照 ─────────────
        upd1 = instinct.update(main_root)            # cutoff 前：前账出后验
        conn.commit()
        upd2 = instinct.update(main_root)            # 全账终快照（置信度落 fm）

        # ── 3) 校准轴：时间窗分割 ECE + 超线自动降级 ───────────────────
        cal = instinct.calibrate(main_root, cutoff=cutoff_iso, apply=True,
                                 ece_line=TH_ECE)

        # ── 4) 效用轴：A/B 采纳率（账逐行按分流协议归臂，两臂可比）────
        all_signals = instinct.signals(conn)
        arm_rows = {"inject": [], "holdout": []}
        for r in all_signals:
            arm_rows[instinct.assign(r["session"])].append(r)
        rate_inject = _adoption_rate(arm_rows["inject"])
        rate_holdout = _adoption_rate(arm_rows["holdout"])
        ab_delta_pp = ((rate_inject - rate_holdout) * 100.0
                       if rate_inject is not None and rate_holdout is not None
                       else None)
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001 - 收尾面，异常不让它盖过断言
            pass

    # ── 5) 机制断言面（排序/截断标注/holdout 豁免/幂等/规则复算）────────
    sid_inject = next((( "sess-%04d" % i) for i in range(N_SESSIONS)
                       if instinct.assign("sess-%04d" % i) == "inject"), None)
    sid_holdout = next((("sess-%04d" % i) for i in range(N_SESSIONS)
                        if instinct.assign("sess-%04d" % i) == "holdout"), None)
    if sid_inject is None or sid_holdout is None:
        raise RuntimeError("分流协议两臂不全（inject=%r holdout=%r）——A/B 不出数"
                           % (sid_inject, sid_holdout))

    # 5a. 三因子排序：逐条 score = 置信 × 相关 × 新鲜 独立重算对账（query 空=
    #     无聚焦，相关度恒 1.0——分母面干净）；排序降序且平分按 id 定序。
    ss = instinct.session_start(main_root, session=sid_inject)
    order_ok = all(ss["items"][k]["score"] >= ss["items"][k + 1]["score"]
                   for k in range(len(ss["items"]) - 1))
    recompute_ok = all(
        abs(it["score"] - it["confidence"] * it["relevance"] * it["freshness"])
        < 1e-4 for it in ss["items"])
    rank_pass = bool(ss["items"]) and order_ok and recompute_ok

    # 5b. 预算内截断显式标注：小预算逼出截断——出账+截断条数对账、标注行在场
    #     （截断行带预算/条数账，上限表㊷ 判据面）。
    ss_cut = instinct.session_start(main_root, session=sid_inject,
                                    budget_tokens=6)
    trunc_ok = (ss_cut["truncated"] and ss_cut["dropped"] > 0
                and ss_cut["shown"] + ss_cut["dropped"] == len(ss["items"])
                and "截断" in ss_cut["text"]
                and ("预算 %d tokens" % ss_cut["budget_tokens"]) in ss_cut["text"])

    # 5c. holdout 豁免：空载荷+豁免注记；且该会话零 inject_event 账行
    #     （对照臂不注入——账本面可查，不是口径自述）。
    ss_hold = instinct.session_start(main_root, session=sid_holdout)
    _c = main_root.connect_ro()
    try:
        n_inject_ev_holdout = int(_c.execute(
            "SELECT COUNT(*) FROM inject_event WHERE session=?",
            (sid_holdout,)).fetchone()[0] or 0)
    finally:
        _c.close()
    holdout_ok = (ss_hold["arm"] == "holdout" and ss_hold["items"] == []
                  and not ss_hold["truncated"]
                  and "豁免" in ss_hold["note"] and n_inject_ev_holdout == 0)

    # 5d. 降级可见面：I-drift 超线被自动降级 propose-only——不再进注入面、
    #     filtered 可见（无痕消失即调用方失明，skills._load_all 同纪律）。
    drift_id = panel_ids["I-drift"]
    drift_status = instinct.load_instinct(main_root, drift_id).get("status")
    ss_after = instinct.session_start(main_root, session=sid_inject)
    downgrade_ok = (drift_status == "propose-only"
                    and all(it["id"] != drift_id for it in ss_after["items"])
                    and any(f["id"] == drift_id
                            for f in ss_after["filtered"]))

    # 5e. 信号账幂等：同账重放（同会话同事件流同收口时刻）零新行——
    #     sig=内容指纹主键，重放逐字节同键。重放喂**原事件流**（只喂噪声
    #     会把已 adopt 的 (ref,instinct) 重新判成 miss——迟到事件边界，
    #     instinct.py docstring 已知边界注）。
    a_sid, h_sid = sid_inject, sid_holdout
    _c = main_root.connect()
    try:
        n_before = int(_c.execute("SELECT COUNT(*) FROM instinct_signal")
                       .fetchone()[0] or 0)
        instinct.associate(main_root, _c, events_by_sid[a_sid],
                           session=a_sid, now=close_by_sid[a_sid])
        instinct.observe(main_root, _c, events_by_sid[h_sid], session=h_sid,
                         instinct_ids=list(panel_ids.values()),
                         now=close_by_sid[h_sid])
        n_after = int(_c.execute("SELECT COUNT(*) FROM instinct_signal")
                      .fetchone()[0] or 0)
    finally:
        _c.close()
    signal_idempotent_pass = n_after == n_before

    # 5f. UPDATE_RULES 独立复算：alpha/beta = 先验 + Σ权重（eval 侧独立实现，
    #     不 import 机制的 _posterior——复算同源即循环，独立账才算对账）。
    rule_ok = True
    _c = main_root.connect_ro()
    try:
        for key, iid in panel_ids.items():
            rows = [r for r in instinct.signals(_c, instinct_id=iid,
                                                source="inject")]
            counts: dict[str, int] = {}
            for r in rows:
                counts[r["kind"]] = counts.get(r["kind"], 0) + 1
            a = float(instinct.PRIOR_ALPHA)
            b = float(instinct.PRIOR_BETA)
            for kind, n in counts.items():
                param, weight = instinct.UPDATE_RULES[kind]
                if param == "alpha":
                    a += weight * n
                else:
                    b += weight * n
            fm = instinct.load_instinct(main_root, iid)
            if abs(float(fm["alpha"]) - a) > 1e-6 or abs(float(fm["beta"]) - b) > 1e-6:
                rule_ok = False
    finally:
        _c.close()

    # ── 6) 自净轴：日落提案 e2e（提案 → 领班 → 人审 apply → 留档零删除）──
    sun = instinct.sunset(main_root, since=cutoff_iso, until=end_iso)
    chaos_id = panel_ids["I-chaos"]
    # 提案对账：效用 <0 的恰是提案对象（eval 侧独立按 SUNSET_RULES 重算窗口账）
    _c = main_root.connect_ro()
    try:
        win_rows = instinct.signals(_c, source="inject", since=cutoff_iso,
                                    until=end_iso)
    finally:
        _c.close()
    win_util = {}
    for r in win_rows:
        win_util[r["instinct_id"]] = win_util.get(r["instinct_id"], 0.0) \
            + instinct.SUNSET_RULES[r["kind"]]
    expect_sunset = sorted(i for i, u in win_util.items() if u < 0)
    got_sunset = sorted(x["id"] for x in sun["rows"])
    sunset_emit_ok = (sun.get("ok") and sun["emitted"] >= 1
                      and got_sunset == expect_sunset and chaos_id in got_sunset)
    sun2 = instinct.sunset(main_root, since=cutoff_iso, until=end_iso)
    sunset_idempotent_ok = sun2.get("ok") and sun2["emitted"] == 0

    _c = main_root.connect()
    try:
        claimed = dream.claim(_c, job=instinct.JOB)
    finally:
        _c.close()
    chaos_file = main_root.path / ".eco" / "instincts" / ("%s.md" % chaos_id)
    n_files_before = len(list((main_root.path / ".eco" / "instincts")
                              .glob("instinct-*.md")))
    rv = instinct.review(main_root, chaos_id, "sunset", reviewer=REVIEWER,
                         note=REVIEW_NOTE)
    n_files_after = len(list((main_root.path / ".eco" / "instincts")
                             .glob("instinct-*.md")))
    sunset_e2e_ok = (claimed.get("ok") and claimed["count"] >= 1
                     and any(it["subject_id"] == chaos_id for it in claimed["items"])
                     and rv.get("ok") and rv.get("status") == "retired"
                     and chaos_file.is_file()          # 零物理删除（留档）
                     and n_files_after == n_files_before
                     and instinct.load_instinct(main_root, chaos_id)
                     .get("status") == "retired")
    _c = main_root.connect()
    try:
        dream.complete(_c, claimed["claim"])
    finally:
        _c.close()

    # 人审状态机：再日落拒绝 / active 拒 restore / reject 留痕 / 复权生效
    rv_again = instinct.review(main_root, chaos_id, "sunset", reviewer=REVIEWER)
    rv_bad_restore = instinct.review(main_root, panel_ids["I-smoke"],
                                     "restore", reviewer=REVIEWER)
    rv_reject = instinct.review(main_root, panel_ids["I-smoke"], "reject",
                                reviewer=REVIEWER, note="窗口账不足（语义探针）")
    rv_restore = instinct.review(main_root, drift_id, "restore",
                                 reviewer=REVIEWER, note="校准修复复权（语义探针）")
    review_ok = (not rv_again.get("ok") and rv_again.get("error") == "already-retired"
                 and not rv_bad_restore.get("ok")
                 and rv_bad_restore.get("error") == "not-propose-only"
                 and rv_reject.get("ok")
                 and instinct.load_instinct(main_root, panel_ids["I-smoke"])
                 .get("status") == "active"
                 and instinct.load_instinct(main_root, panel_ids["I-smoke"])
                 .get("sunset_rejected_at")
                 and rv_restore.get("ok")
                 and instinct.load_instinct(main_root, drift_id)
                 .get("status") == "active")

    # ── 判据（挂上限表 ㊷：A/B ≥+15pp + ECE<0.1 + 日落 e2e + 截断标注）──
    arms = {}
    for r in all_signals:
        arms[instinct.assign(r["session"])] = arms.get(
            instinct.assign(r["session"]), 0) + 1
    arm_sessions = {"inject": sum(1 for i in range(N_SESSIONS)
                                  if instinct.assign("sess-%04d" % i) == "inject"),
                    "holdout": sum(1 for i in range(N_SESSIONS)
                                   if instinct.assign("sess-%04d" % i) == "holdout")}
    arm_balance = (all(v > 0 for v in arm_sessions.values())
                   and arms.get("inject", 0) >= TH_ARM_MIN
                   and arms.get("holdout", 0) >= TH_ARM_MIN)
    assign_determinism = all(instinct.assign("sess-%04d" % i)
                             == instinct.assign("sess-%04d" % i)
                             for i in range(N_SESSIONS))

    ece_face = cal.get("ece_face")
    criteria = {
        "version": CRITERIA_VERSION,
        "ab_delta_pp": None if ab_delta_pp is None else round(ab_delta_pp, 2),
        "ab_delta_pp_threshold": TH_AB_PP,
        "ab_pass": ab_delta_pp is not None and ab_delta_pp >= TH_AB_PP,
        "ece_face": ece_face,
        "ece_face_threshold": TH_ECE,
        "ece_pass": ece_face is not None and ece_face < TH_ECE,
        "ece_full": cal.get("ece_full"),
        "downgrade_pass": downgrade_ok and bool(cal.get("downgraded")),
        "sunset_emit_pass": sunset_emit_ok,
        "sunset_e2e_pass": sunset_e2e_ok,
        "sunset_idempotent_pass": sunset_idempotent_ok,
        "review_pass": review_ok,
        "rank_pass": rank_pass,
        "truncation_mark_pass": trunc_ok,
        "holdout_pass": holdout_ok,
        "arm_balance_pass": arm_balance,
        "assign_determinism_pass": assign_determinism,
        "signal_idempotent_pass": signal_idempotent_pass,
        "update_rule_pass": rule_ok,
        "internal_caliber": {
            "account": "冻结反事实账（本文件字面量 PANEL×RATE×确定性分层抽取；"
                       "非生产 instinct_signal 真账）——机制同构、换源即真账，"
                       "dataset_placeholder=true 如实带标",
            "counterfactual_model": "boost/phase2 速率是被测机制外的冻结输入"
                                    "（采纳行为不由被测代码生成——不给机制送分）",
            "calibration_split": "时间窗分割：cutoff 前账出 Beta 后验、cutoff 后"
                                 "账出实测频率（同账既当考生又当答卷的循环在此"
                                 "切掉）；判据挂注入面 ECE（降级后仍 active 面）",
            "upgrade_path": "蓝图㊷ 等级 C（跨用户真账积累→B）——真账接线前"
                            "超越主张挂起",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "㊷ 习惯置信度学习口径（M7-G2-2，%s；反事实账 %s dataset_sha=%s）："
        "机制层 src/memory_ecology/instinct.py——信号关联窗口（inject_event 账行"
        "×后续 tool 事件，%d 秒窗，expect/forbid op 词面归因，窗口收口无结果记 "
        "miss）+ 贝叶斯-beta 更新（Beta(%s,%s) 先验+UPDATE_RULES %s，eval 侧独立"
        "复算对账）+ SessionStart 排序（置信×相关×新鲜，预算内截断显式标注）+ "
        "冻结分流协议（sha256(session) 前 8 hex %%100<%d）+ 日落提案（滑动窗口"
        "效用<0 → dream_queue ㊲ propose-only 通道 → dream.claim → 人审 apply，"
        "留档零删除）。判据：A/B 采纳率 Δ≥+%.0fpp（vs holdout，逐臂账出数）；"
        "注入面 ECE<%.1f（时间窗分割：前账后验 vs 后账实测，校准曲线随回执）；"
        "日落 e2e（提案幂等+人审状态机+零物理删除）；截断标注在场对账。"
        "内部口径：累积账=冻结反事实账（合成替身，dataset_placeholder=true）"
        "——非生产真账；校准轴用时间窗分割收口循环；真账接线（cli/serve tool "
        "事件流采集）属后继批，接前超越主张挂起（蓝图㊷ 等级 C 升级路径）。"
        "limit 不消费（无切片语义）。"
        % (CRITERIA_VERSION, DATASET_VERSION, _dataset_sha()[:12],
           instinct.WINDOW_SECONDS, instinct.PRIOR_ALPHA, instinct.PRIOR_BETA,
           instinct.UPDATE_RULES, instinct.HOLDOUT_PCT, TH_AB_PP, TH_ECE))

    record = harness_judge.base_record(
        suite="instinct", dataset="instinct", dataset_version=DATASET_VERSION,
        dataset_sha=_dataset_sha(),
        mode="instinct:%s" % similarity.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 冻结反事实账（合成替身）口径
    record["metrics"] = {
        "ab_delta_pp": criteria["ab_delta_pp"],
        "adopt_rate_inject": None if rate_inject is None else round(rate_inject, 4),
        "adopt_rate_holdout": None if rate_holdout is None else round(rate_holdout, 4),
        "signals_inject": len(arm_rows["inject"]),
        "signals_holdout": len(arm_rows["holdout"]),
        "ece_face": ece_face,
        "ece_full": cal.get("ece_full"),
        "downgraded_n": len(cal.get("downgraded") or []),
    }
    record["criteria"] = criteria
    record["calibration_curve"] = cal["per_instinct"]
    record["account"] = {
        "sessions": N_SESSIONS, "phase2_at": PHASE2_AT,
        "cutoff": cutoff_iso, "end": end_iso,
        "arm_signal_counts": arms,
        "arm_sessions": arm_sessions,
        "kinds": {k: sum(1 for r in all_signals if r["kind"] == k)
                  for k in instinct.SIGNAL_KINDS},
        "associate": {"injections": sum(r.get("injections") or 0
                                        for r in assoc_rows),
                      "emitted": sum(r.get("emitted") or 0 for r in assoc_rows)},
        "observe": {"emitted": sum(r.get("emitted") or 0 for r in obs_rows)},
        "update_phases": [{"phase": 1, "updated": len(upd1.get("updated") or [])},
                          {"phase": 2, "updated": len(upd2.get("updated") or [])}],
    }
    record["sunset"] = {"first_pass": sun, "second_pass": sun2,
                        "claim_count": claimed.get("count"),
                        "review_apply": {"ok": rv.get("ok"),
                                         "status": rv.get("status")},
                        "files_zero_deletion": n_files_after == n_files_before}
    record["mechanism"] = {
        "rank_pass": rank_pass, "truncation_mark_pass": trunc_ok,
        "holdout_pass": holdout_ok, "downgrade_pass": downgrade_ok,
        "signal_idempotent_pass": signal_idempotent_pass,
        "update_rule_pass": rule_ok, "review_pass": review_ok,
        "arm_balance_pass": arm_balance,
        "assign_determinism_pass": assign_determinism,
        "session_start_text_sample": ss_cut["text"],
    }
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "instinct")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """校准曲线 → markdown（人工可读档；None 记 '-'，不编 0——
    evals.skills.render_markdown 同款纪律）。"""
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    lines = ["| instinct | status | 置信(前账后验) | 实测(后账频率) | 后账 n |"
             " 误差 |",
             "|---|---|---|---|---|---|"]
    for r in record["calibration_curve"]:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["id"], r["status"], fmt(r["confidence"]), fmt(r["observed"]),
            r["post_n"], fmt(r["error"])))
    m = record["metrics"]
    lines += ["", "- A/B 采纳率：inject=%s holdout=%s → Δ=%s pp" % (
        fmt(m["adopt_rate_inject"]), fmt(m["adopt_rate_holdout"]),
        fmt(m["ab_delta_pp"]))]
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/skills.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/instinct.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-instinct-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
