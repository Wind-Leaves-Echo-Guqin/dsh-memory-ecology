#!/usr/bin/env python3
"""M9-G1-2 · skill 健康对账注册进睡眠引擎作业注册表（M3-G1 dream 落地面）的测试矩阵。

验收口径（工作项 M9-G1-2；睡眠引擎实际路径 = M3 落地的
src/memory_ecology/dream.py，git log --name-status 核实，占位名即实名）：
  1. **作业注册后随账本增量触发**：注册前 unknown-job（五作业名单钉子不翻，
     tests/test_dream.py 逐字节不动）；注册后 due/run/基线面与五作业同权——
     门④ 增量到场 → due → 消费（对账单源 = skill_health.recompute，M9-G1-1
     机制层）→ skill-stale 提案入队（propose-only）→ 回到 idle；
  2. **lease 防并发重复**：他者持「gate」写者锁 → 本班零写入退出（连私有表
     都不建）；放锁后同一增量面只被消费一次（恰一份提案），重复班零新行；
  3. **崩溃后续跑不重算已完成增量**：真子进程 os._exit(9) 注入 kill → 水位
     停格在最后提交的 chunk 末尾；下一班从水位续（scanned 只覆盖剩余增量，
     不重扫已完成段），队列终态与无 kill 的整跑参照根逐行相等。

运行：python tests/test_skill_health_registry.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
REPO = SRC.parent
sys.path.insert(0, str(SRC))

from memory_ecology import (  # noqa: E402
    dream, ledger, root as rootmod, skill_health)

STALE_SKILL = "skill-stale-x"     # 两窗低于基线 → stale → skill-stale 提案
HEALTHY_SKILL = "skill-healthy-y"  # 效用在基线上 → 对账有账、零提案


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-skill-health-"))
        self.root = rootmod.init_root(self.tmp / "root")
        # 注册位是进程全局（JOBS/_CONCERN/_JOB_IMPL）：先存原面，tearDown
        # 原样归还——同进程后续测试看到的注册表不欠不胀（跨文件由 GROUPS
        # 逐文件子进程天然隔离）。
        self._saved = (dream.JOBS, dict(dream._CONCERN), dict(dream._JOB_IMPL))

    def tearDown(self):
        dream.JOBS, dream._CONCERN, dream._JOB_IMPL = self._saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def register(self):
        out = dream.register_skill_health()
        self.assertTrue(out["ok"], out)
        return out

    # ---- 种子工具：skill_event 效用增量 + 门④ 唤醒账本增量 ----

    def seed_utility(self, skill_id, hits=0, adopts=0, invalidates=0,
                     replay=0, when=None):
        """种一批 skill_event（ts 自带，乱序无关——窗口按 ts 归位）。when =
        距今天数（负=过去），落在 until=paths.today() 锚定的对数窗里。"""
        ts = (datetime.now() - timedelta(days=when)).isoformat(timespec="seconds")
        events = ([{"skill_id": skill_id, "kind": "hit", "ts": ts}] * hits +
                  [{"skill_id": skill_id, "kind": "adopt", "ts": ts}] * adopts +
                  [{"skill_id": skill_id, "kind": "invalidate", "ts": ts}] *
                  invalidates +
                  [{"skill_id": skill_id, "kind": "replay", "ts": ts,
                    "tokens": 0}] * replay)
        conn = self.root.connect()
        try:
            r = skill_health.ingest(conn, events)
            conn.commit()
        finally:
            conn.close()
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["rejected"], [], r)

    def seed_stale(self, skill_id=STALE_SKILL):
        """失养面种子：窗 idx2（hit+invalidate → utility 0.4 < 全局先验 0.5）、
        窗 idx3（invalidate → utility 0.2 < 本技能历史中位 0.4）——连续 2 窗
        below → stale（STALE_WINDOWS=2）。"""
        self.seed_utility(skill_id, hits=1, invalidates=1, when=10)
        self.seed_utility(skill_id, invalidates=1, when=3)

    def seed_healthy(self, skill_id=HEALTHY_SKILL):
        """对照面种子：两窗效用 0.75（hit+adopt）≥ 基线（先验 0.5 / 自身中位
        0.75）——不 below、不 stale。"""
        self.seed_utility(skill_id, hits=1, adopts=1, when=10)
        self.seed_utility(skill_id, hits=1, adopts=1, when=3)

    def gate4(self, action, subject, note=""):
        conn = self.root.connect()
        try:
            ledger.review_log(conn, action, subject, note)
            conn.commit()
        finally:
            conn.close()

    def rows(self, sql, args=()):
        conn = self.root.connect()
        try:
            return conn.execute(sql, args).fetchall()
        finally:
            conn.close()

    def queue_count(self, sql_extra=""):
        return self.rows("SELECT count(*) FROM dream_queue" + sql_extra)[0][0]

    def wms(self) -> dict:
        conn = self.root.connect()
        try:
            return dream.watermarks(conn)
        finally:
            conn.close()

    def due(self, jobs=None) -> dict:
        conn = self.root.connect()
        try:
            return dream.due(conn, jobs=jobs)
        finally:
            conn.close()

    def snapshot(self):
        """dream 私有面全量快照（kill 续跑与整跑参照的比对基准；时间戳列除外）。"""
        q = self.rows("SELECT key, job, kind, subject_id, target, evidence, "
                      "status FROM dream_queue ORDER BY key")
        s = self.rows("SELECT job, last_rowid FROM dream_state ORDER BY job")
        return q, s

    def child_env(self) -> dict:
        e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
             "PYTHONPATH": str(SRC)}
        e.pop("MEMORY_ECOLOGY_ROOT", None)
        return e


# ── 1. 注册契约（未注册 = 五作业原面）────────────────────────────────

class TestRegistrationContract(Base):
    def test_unregistered_registry_stays_five_jobs(self):
        """未注册进程里注册表仍是五作业（M3-G1-1 名单钉子不动）：skill-health
        不在 JOBS，due/run 都按 unknown-job 拒绝（不猜）。"""
        self.assertNotIn("skill-health", dream.JOBS)
        for out in (self.due(jobs=["skill-health"]),
                    dream.run(self.root, jobs=["skill-health"])):
            self.assertFalse(out["ok"])
            self.assertEqual(out["error"], "unknown-job")
            self.assertEqual(out["unknown"], ["skill-health"])

    def test_register_appends_last_and_is_idempotent(self):
        """注册一次：追加 JOBS 尾位（_select_jobs 规范序纪律）、增量面/实现
        接线进 _CONCERN/_JOB_IMPL 且 gate/action 在枚举内；重复注册零改动
        （already 旗如实回执）。"""
        r1 = dream.register_skill_health()
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["jobs"][-1], "skill-health")
        self.assertEqual(len(r1["jobs"]), 6)
        self.assertEqual(dream._CONCERN["skill-health"], ("gate4", ()))
        self.assertIn("gate4", ledger.ACTIONS)      # 增量面在枚举内（契约面）
        self.assertIs(dream._JOB_IMPL["skill-health"], dream._job_skill_health)
        r2 = dream.register_skill_health()
        self.assertTrue(r2["ok"])
        self.assertTrue(r2["already"])
        self.assertEqual(r2["jobs"], r1["jobs"])


# ── 2. 作业注册后随账本增量触发 ─────────────────────────────────────

class TestIncrementTrigger(Base):
    def setUp(self):
        super().setUp()
        self.register()

    def test_baseline_then_increment_then_idle(self):
        """首跑立基线（零提案、不回填、对账也不跑）→ 门④ 增量到场 due →
        消费出 skill-stale 提案 → 回到 idle；同增量重复班零新行（幂等）。"""
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertIn("skill-health", out["idle"])
        self.assertEqual(self.due()["due"], [])
        self.assertEqual(self.rows(
            "SELECT count(*) FROM sqlite_master WHERE name='skill_health'"
        )[0][0], 0, "基线班不跑对账（增量不在场零写入）")

        self.seed_stale()
        self.gate4("verify", "p-any")             # 唤醒行（增量只是钟）
        d = self.due()
        self.assertIn("skill-health", d["due"])
        self.assertEqual(d["jobs"]["skill-health"]["behind"], 1)

        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertIn("skill-health", out["ran"])
        row = self.rows("SELECT job, kind, subject_id, target, evidence "
                        "FROM dream_queue")[0]
        self.assertEqual(row[0], "skill-health")
        self.assertEqual(row[1], "skill-stale")
        self.assertEqual(row[2], STALE_SKILL)       # 提案主体 = stale 技能
        self.assertIn("utility=0.3000", row[4])     # 证据账可复算（窗口效用）
        self.assertIn("consecutive=2", row[4])
        self.assertEqual(self.due()["due"], [])
        # 健康账已立（recompute 的投影面）；再醒一次：对账 diff 为空、
        # 队列零新行（同窗重放同 key）
        self.assertGreater(self.rows("SELECT count(*) FROM skill_health"
                                     )[0][0], 0)
        self.gate4("verify", "p-any")
        out2 = dream.run(self.root)
        self.assertEqual(out2["jobs"]["skill-health"]["scanned"], 1)
        self.assertEqual(self.queue_count(), 1)

    def test_healthy_skill_has_account_but_no_proposal(self):
        """效用在线的技能：对账有账（skill_health 投影行在场）、零提案——
        对账抓的是「失养」不是「存在」（宁缺勿滥）。"""
        dream.run(self.root)                      # 基线班（对账班在其后）
        self.seed_healthy()
        self.gate4("verify", "p-any")
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertGreater(self.rows("SELECT count(*) FROM skill_health"
                                     )[0][0], 0)
        self.assertEqual(self.queue_count(), 0)

    def test_same_day_increment_is_inside_last_window(self):
        """评审必改①（off-by-one 复现钉）：当日产生的 skill_event（ts=当前
        时刻，正是本班增量）必须进末窗——原 until=paths.today() 解析为当日
        00:00，半开窗 (D-7, D 00:00] 把它整窗排除（健康账零投影行）。修后
        until 锚 = 当日末尾（次日 00:00），当日事件在窗。"""
        dream.run(self.root)                      # 基线班（首见作业只立水位）
        self.seed_utility(STALE_SKILL, invalidates=1, when=0)
        self.gate4("verify", "p-any")
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        self.assertIn("skill-health", out["ran"])
        n = self.rows("SELECT count(*) FROM skill_health")[0][0]
        self.assertGreater(n, 0, "当日增量必须落在末窗（until 锚=当日末尾）")

    def test_day_anchor_shift_converges_projection_and_key(self):
        """评审必改④：跨日锚平移不使投影/提案无界增长——派生窗 hid 锚定
        窗位（与日锚无关）跨日 REPLACE + 触及技能过期回收（投影行数不增）；
        提案 key 收敛技能级（stale 复发不逐日重复入队）。"""
        dream.run(self.root)                      # 基线班
        self.seed_stale()
        self.gate4("verify", "p-any")
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.queue_count(" WHERE job='skill-health'"), 1)
        n_rows = self.rows("SELECT count(*) FROM skill_health")[0][0]
        (key1,) = [r[0] for r in self.rows(
            "SELECT key FROM dream_queue WHERE job='skill-health'")]
        # 模拟次日班：日锚平移一天 + 新增量到场
        self.gate4("verify", "p-any")
        saved = dream.paths.today
        dream.paths.today = lambda: (
            datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        try:
            out2 = dream.run(self.root)
        finally:
            dream.paths.today = saved
        self.assertTrue(out2["ok"], out2)
        self.assertIn("skill-health", out2["ran"])
        self.assertEqual(
            self.rows("SELECT count(*) FROM skill_health")[0][0], n_rows,
            "跨日锚投影行不增（窗位 hid REPLACE + 过期回收）")
        self.assertEqual(self.queue_count(" WHERE job='skill-health'"), 1,
                         "技能级 key：跨日 stale 复发不重复提案")
        self.assertEqual(
            self.rows("SELECT key FROM dream_queue "
                      "WHERE job='skill-health'")[0][0], key1)

    def test_transient_dip_then_recovery_no_proposal(self):
        """评审必改①（2026-11-28）：仅**最新窗** stale 行出提案——idx1/idx2
        连续两窗 stale、idx3 末窗恢复 → 零提案（原实现对任意窗 stale 行都出
        提案：一次瞬态 dip+恢复即被技能级 key 的 OR IGNORE 永久占坑，此后真
        衰减永不重提；与 health().stale_now 读面「按每技能最新窗判」矛盾）。
        随后末窗真衰减回 stale → 提案恢复可得（过滤不欠采真衰减）。"""
        dream.run(self.root)                      # 基线班
        self.seed_utility(STALE_SKILL, hits=1, invalidates=1, when=17)
        self.seed_utility(STALE_SKILL, invalidates=1, when=10)
        self.seed_utility(STALE_SKILL, replay=1, when=3)  # 末窗恢复 0.5≥0.35
        self.gate4("verify", "p-any")
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        self.assertIn("skill-health", out["ran"])
        st = self.rows("SELECT stale FROM skill_health WHERE skill_id=? "
                       "ORDER BY until", (STALE_SKILL,))
        self.assertEqual([r[0] for r in st], [0, 1, 0],
                         "中途 stale 在账（投影如实）、末窗恢复不 stale")
        self.assertEqual(self.queue_count(), 0, "末窗已恢复 → 零提案")
        conn = self.root.connect()
        try:
            self.assertEqual(skill_health.health(conn)["stale_now"], [])
        finally:
            conn.close()
        # 末窗真衰减：replay+invalidate → 0.3 < 基线 0.35，连续 below →
        # stale（最新窗行），提案恢复可得
        self.seed_utility(STALE_SKILL, invalidates=1, when=0)
        self.gate4("verify", "p-any")
        out2 = dream.run(self.root)
        self.assertTrue(out2["ok"], out2)
        self.assertEqual(self.queue_count(" WHERE job='skill-health'"), 1,
                         "末窗真衰减 → 提案（最新窗过滤不欠采）")

    def test_ingest_without_gate4_row_never_wakes(self):
        """硬前置②·唤醒面耦合（2026-11-28 评审必改④升格守卫钉）：skill_event
        直写 ingest 不产生 ledger 门④行 → 作业永不 due、连私有表都不建——
        投影静默冻结的失败模式测试可见。接线批验收口径：采集点须伴随门④行
        或扩醒面（dream._job_skill_health docstring 硬前置；扩醒面的批须
        同批改写本钉）。"""
        dream.run(self.root)                      # 基线班（水位立）
        self.seed_stale()                         # 只种 skill_event，无门④行
        self.assertEqual(self.due()["due"], [])
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertIn("skill-health", out["idle"])
        self.assertEqual(self.rows(
            "SELECT count(*) FROM skill_health")[0][0], 0,
            "无门④行不消费——健康投影零行冻结"
            "（采集点须伴随门④行或扩醒面）")

    def test_recompute_failure_never_advances_watermark(self):
        """对账没跑成 → 作业失败回执（errors 在案、水位原地）——绝不带病
        推进水位把增量静默吞掉（run 的作业失败契约）。"""
        dream.run(self.root)                      # 基线班（水位先立）
        base_wm = self.wms()["skill-health"]
        self.gate4("verify", "p-any")
        import memory_ecology.dream as dm
        orig = dm.paths.today

        def bad_today():
            return "not-a-date"                     # until 解析不动 → fail-closed

        dm.paths.today = bad_today
        try:
            out = dream.run(self.root)
        finally:
            dm.paths.today = orig
        self.assertFalse(out["ok"])
        self.assertTrue(any(e["job"] == "skill-health" for e in out["errors"]))
        self.assertEqual(self.wms()["skill-health"], base_wm,
                         "对账失败的水位不得推进（增量留待下一班）")
        self.assertEqual(self.queue_count(), 0)


# ── 3. lease 防并发重复（真进程持锁）─────────────────────────────────

HOLDER_CODE = r"""
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
from memory_ecology import proclock
r = proclock.acquire(sys.argv[2], "gate")
print(json.dumps({"ok": bool(r.get("ok")), "pid": os.getpid()}), flush=True)
time.sleep(float(sys.argv[3]))
proclock.release(sys.argv[2], "gate")
"""


class TestLeaseBlocksDuplicateRuns(Base):
    def setUp(self):
        super().setUp()
        self.register()

    def test_blocked_run_zero_write_then_exactly_once(self):
        """他者持「gate」锁（四门/dream 同一位写者排队）→ 本班零写入退出
        （连私有表都不建）；放锁后同一增量面被消费**恰一次**——队列恰一份
        skill-stale，重复班零新行（防并发重复的两面：挡 + 幂等）。"""
        dream.run(self.root)                      # 基线班
        base_wm = self.wms()["skill-health"]
        self.seed_stale()
        self.gate4("archive", "p-any")

        p = subprocess.Popen(
            [sys.executable, "-c", HOLDER_CODE, str(SRC), str(self.root.path),
             "4"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace", env=self.child_env())
        try:
            holder = json.loads(p.stdout.readline())
            self.assertTrue(holder.get("ok"), holder)
            deadline = time.time() + 5
            while time.time() < deadline:
                st = dream.proclock.status(self.root.path, "gate")
                if st.get("held"):
                    break
                time.sleep(0.05)
            self.assertTrue(st.get("held"), "子进程应已持有 gate 锁")

            out = dream.run(self.root)
            self.assertFalse(out["ok"])
            self.assertTrue(out["locked"])
            self.assertEqual(out["holder"]["pid"], holder["pid"])
            # 被挡班零写入：水位未动、队列零行、健康账零投影行
            # （skill_event/skill_health 表在种子时已由 ingest 的 ensure 建出
            # ——被挡班没往里写过任何行）
            self.assertEqual(self.wms()["skill-health"], base_wm)
            self.assertEqual(self.queue_count(), 0)
            self.assertEqual(self.rows(
                "SELECT count(*) FROM skill_health")[0][0], 0)
        finally:
            p.wait(timeout=30)
            for stream in (p.stdout, p.stderr):   # 管道句柄收口
                try:
                    stream.close()
                except OSError:
                    pass
        out = dream.run(self.root)                # 放锁（进程退出自解）→ 成班
        self.assertTrue(out["ok"], out)
        self.assertIn("skill-health", out["ran"])
        self.assertEqual(self.queue_count(" WHERE job='skill-health'"), 1)
        out2 = dream.run(self.root)               # 同一增量面的重复班
        self.assertEqual(out2["jobs"]["skill-health"]["scanned"], 0)
        self.assertEqual(self.queue_count(" WHERE job='skill-health'"), 1)


# ── 4. kill 后续跑不重算已完成增量（真进程 os._exit）────────────────

KILL_CODE = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import dream, root as rootmod
dream.register_skill_health()

def killer(info):
    if info["job"] == sys.argv[3] and info["chunk"] == int(sys.argv[4]):
        os._exit(9)                              # 真实 kill：不做任何清理

dream.run(rootmod.Root(sys.argv[2]).open(create=False), chunk=1,
          progress=killer)
print("completed")                                # 活到这里 = 没被 kill 住
"""


class TestKillResumeNoRecompute(Base):
    def setUp(self):
        super().setUp()
        self.register()

    def test_kill_then_resume_without_recompute(self):
        """chunk=1 + 真 kill（skill-health 第 1 个 chunk 提交后）：水位停格、
        剩 1 行未消费；续班 scanned=1（若重算已完成段会是 2——不重算的计量
        凭据），队列终态与整跑参照根逐行相等。"""
        dream.run(self.root)                      # 基线班（kill 班之前）
        base_wm = 1                               # 基线 = 账本头（init 事件）
        self.seed_stale()
        self.gate4("demote", "p-any")
        self.gate4("archive", "p-any")            # 2 行门④增量（2 个 chunk）
        mx = self.rows("SELECT max(rowid) FROM ledger_events")[0][0]
        self.assertEqual(mx, base_wm + 2, mx)

        p = subprocess.run(
            [sys.executable, "-c", KILL_CODE, str(SRC), str(self.root.path),
             "skill-health", "1"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120, env=self.child_env())
        self.assertEqual(p.returncode, 9, (p.returncode, p.stderr[-300:]))

        wms = self.wms()
        self.assertEqual(wms["skill-health"], base_wm + 1, wms)
        # 未消费增量留在 skill-health 名下（其余作业的增量面吃不到门④ 行，
        # 但 chunk 事务照样把水位推平——断点粒度是「作业内 chunk / 作业间」）
        self.assertLess(wms["skill-health"], mx, "kill 应留下未消费增量")

        out = dream.run(self.root, chunk=1)       # 下一班：从水位续完
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["jobs"]["skill-health"]["scanned"], 1, out)
        self.assertEqual(self.wms()["skill-health"], mx)
        resumed = self.snapshot()
        self.assertEqual(self.queue_count(" WHERE kind='skill-stale'"), 1)

        # 参照根：同一套种子、同一 chunk 口径、无 kill 的整跑——终态逐行相等
        ref_tmp = Path(tempfile.mkdtemp(prefix="eco-skill-health-ref-"))
        try:
            ref_root = rootmod.init_root(ref_tmp / "root")
            dream.register_skill_health()
            dream.run(ref_root)                   # 基线班（与被 kill 的班对齐）
            old = self.root
            self.root = ref_root
            try:
                self.seed_stale()
                self.gate4("demote", "p-any")
                self.gate4("archive", "p-any")
            finally:
                self.root = old
            out_ref = dream.run(ref_root, chunk=1)
            self.assertTrue(out_ref["ok"], out_ref)
            conn = ref_root.connect()
            try:
                ref = (conn.execute(
                    "SELECT key, job, kind, subject_id, target, evidence, "
                    "status FROM dream_queue ORDER BY key").fetchall(),
                    conn.execute("SELECT job, last_rowid FROM dream_state "
                                 "ORDER BY job").fetchall())
            finally:
                conn.close()
            self.assertEqual(resumed, ref,
                             "kill 续跑终态 ≠ 整跑参照——断点续跑改变了结果")
        finally:
            shutil.rmtree(ref_tmp, ignore_errors=True)


# ── 5. 接线批硬前置守卫钉（2026-11-28 评审必改④：文档纪律升格可拦钉子）──

class TestWiringHardPrerequisites(unittest.TestCase):
    """生产接线（启动班调 register_skill_health + due() 触发）硬前置的守卫：
    接线一旦发生而前置未兑现，本类必红——前置不再是只写在 docstring 里的
    文档纪律（dream._job_skill_health / skill_health docstring 双处登记的
    升格落点）。接线判据 = src 源面（除 dream.py 定义面）的
    register_skill_health( 调用形态引用——docstring 裸名注记不算（接线未
    发生时空转放行，2026-11-28 grep 实证零调用面）。"""

    def test_wiring_requires_bench_target(self):
        """硬前置①：接线发生（src 源面出现 register_skill_health( 调用）→
        tools/bench.py 必须已有 skill_health 靶（未扩护栏不得上线；基线
        JSON 同批扩由护栏「新 target 未扩基线必红」纪律在 bench 跑时拦，
        本钉拦「靶缺席」半边）。"""
        src_dir = REPO / "src" / "memory_ecology"
        wired = [p.name for p in sorted(src_dir.glob("*.py"))
                 if p.name != "dream.py"
                 and "register_skill_health(" in p.read_text(encoding="utf-8")]
        if not wired:
            self.skipTest("生产接线未发生（src 零 register_skill_health 引用）"
                          "——硬前置未触发")
        bench = (REPO / "tools" / "bench.py").read_text(encoding="utf-8")
        self.assertIn("skill_health", bench,
                      "接线已发生（%s）而 tools/bench.py 无 skill_health 靶"
                      "——硬前置①违约，生产调用方不得上线" % ",".join(wired))


if __name__ == "__main__":
    unittest.main(verbosity=2)
