#!/usr/bin/env python3
"""M3-G1-1 · 睡眠引擎 dream（蓝图 §3 异步档 + 上限表⑧ 机制层）的测试矩阵。

验收口径（工作项 M3-G1-1；挂蓝图 §3 不变量 8「请求路径外的睡眠引擎」与
⑧「五作业+幂等+lease+续跑」，M3 里程碑行「dream 五作业」）：
  1. **事件驱动增量触发**：每作业一个 rowid 水位（基线制——首跑只立基线不回填
     全史）；`due()` 按水位差回答「有没有活干」，增量不在场 due=[]；作业各吃
     各的增量面（_CONCERN），水位推进与提案同事务；
  2. **幂等 diff 为空**：同窗重放零新行（确定性提案 key + INSERT OR IGNORE），
     第二班 scanned=0/emitted=0，dream_queue 与 dream_state 快照逐行相等；
  3. **lease 争用恰一持有**：dream 与四门共用 proclock「gate」写者锁（单写入方
     不变量 2）；他者持锁时本班零写入退出（连表都不建），放锁后照常成班；
  4. **kill 后续跑完成**：chunk 事务推进 + 水位同事务提交——子进程
     os._exit(9) 真实 kill 后，状态停格在最后提交的 chunk 末尾；下一班从水位
     续完，队列终态与「整跑参照根」逐行相等（key 全内容派生，与 chunk 切分
     无关的计数型作业是根基）；
  5. **claim-once 消费**：提案队列 pending→claimed→done，并发领班行集不相交，
     done 永不复领；
  6. **propose-only 红线**：dream 不写记忆条目、不写 rel、不写四门账（不新增
     ACTIONS 枚举——写面只有 dream_state/dream_queue 两张私有表）。

运行：python tests/test_dream.py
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
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import (  # noqa: E402
    dream, ledger, paths, proclock, root as rootmod)

# 相似度种子（ngram 后端实测标定，2026-11-16）：
#   带内对（≥0.86，门① MERGE_THRESHOLD 同带）0.9058；聚类带对 [0.72,0.86)
#   0.85 / 0.8333（两簇语料，互不粘连——跨簇最高 0.4216）。
BAND_A = "部署回滚手册：先停灰度流量，再回滚镜像，最后验证健康检查。"
BAND_B = "部署回滚手册：先停灰度流量，然后回滚镜像，最后验证健康检查。"
CLUST_A = "真空干燥箱的维护要点：定期换泵油并检查密封圈。"
CLUST_B = "真空干燥箱维护要点：定期更换泵油并检查密封圈。"
PUMP_A = "离心泵的检修要点：定期换润滑油并检查叶轮。"
PUMP_B = "离心泵检修要点：定期更换润滑油并检查叶轮。"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-dream-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 种子工具：detail 直写 + 账本增量（dream 的输入是账本增量流）----

    def write_item(self, name, body, kind="semantic", scope="global"):
        fm = {"id": name, "type": kind, "status": "active", "fate": "retained",
              "scope": scope, "created": "2026-11-01", "first_seen": "2026-11-01"}
        self.root.write_item(name, fm, body)
        return name

    def gate1(self, action, target, note=""):
        conn = self.root.connect()
        try:
            ledger.gate_log(conn, action, target, note)
            conn.commit()
        finally:
            conn.close()

    def gate3(self, action, subject, note=""):
        conn = self.root.connect()
        try:
            ledger.distill_log(conn, action, subject, note)
            conn.commit()
        finally:
            conn.close()

    def rows(self, sql, args=()):
        conn = self.root.connect()
        try:
            return conn.execute(sql, args).fetchall()
        finally:
            conn.close()

    def snapshot(self):
        """dream 私有面全量快照（幂等 diff 与 kill 续跑的比对基准）。

        时间戳列（ts/created_at/claimed_at）除外——它们随班次走，不是行为。"""
        q = self.rows("SELECT key, job, kind, subject_id, target, evidence, status "
                      "FROM dream_queue ORDER BY key")
        s = self.rows("SELECT job, last_rowid FROM dream_state ORDER BY job")
        return q, s

    def child_env(self) -> dict:
        e = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
             "PYTHONPATH": str(SRC)}
        e.pop("MEMORY_ECOLOGY_ROOT", None)
        return e


# ── 1. 五作业契约与作业名单 ─────────────────────────────────────────

class TestJobsContract(Base):
    def test_five_jobs_canonical_order(self):
        """「五作业」= §3 异步档七项 − 建网（rel 触发器已归属）− 配置提案
        （㉝ 第六作业）；名单即行为（次序进 JOBS 元组，同输入恒同输出）。"""
        self.assertEqual(
            dream.JOBS, ("consolidate", "dedup", "cluster", "distill", "profile"))

    def test_concern_covers_every_job(self):
        """每个作业都声明了增量消费面（消费账本增量的契约面，缺一即哑作业）。"""
        self.assertEqual(set(dream._CONCERN), set(dream.JOBS))
        self.assertEqual(set(dream._JOB_IMPL), set(dream.JOBS))
        for job, (gate, actions) in dream._CONCERN.items():
            self.assertIn(gate, ledger.ACTIONS)
            for a in actions:
                self.assertIn(a, ledger.ACTIONS[gate], (job, a))

    def test_unknown_job_rejected(self):
        """未知作业名不猜（run/due 同一错误分类学）。"""
        for fn in (lambda: dream.run(self.root, jobs=["nap"]),
                   lambda: dream.due(self.root.connect(), jobs=["nap"])):
            out = fn()
            self.assertFalse(out["ok"])
            self.assertEqual(out["error"], "unknown-job")
            self.assertEqual(out["unknown"], ["nap"])


# ── 2. 事件驱动增量触发（基线制 + 水位差）───────────────────────────

class TestEventDrivenIncrement(Base):
    def test_baseline_then_increment_then_idle(self):
        """首跑立基线（零提案、不回填全史）→ 增量到场 due → 消费 → 回到 idle。"""
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["emitted"], 0)
        self.assertEqual(out["ran"], [])          # 全部基线，无人扫描
        self.assertEqual(sorted(out["idle"]), sorted(dream.JOBS))
        self.assertEqual(dream.due(self.root.connect())["due"], [])

        # 增量到场：4 行 gate1 + 1 行 gate3
        self.write_item("m-a", "第一条记忆的内容甲。")
        self.gate1("ADD", "m-a")
        self.gate1("UPDATE", "m-a")
        self.gate1("ADD", "m-b", "引用计数")
        self.gate3("promote", "trait-x", "交叉印证")

        d = dream.due(self.root.connect())
        self.assertEqual(set(d["due"]),
                         {"consolidate", "dedup", "cluster", "distill", "profile"})
        # 每作业的 behind = 水位距账本头部的行数（同一增量流，各自的水位）：
        # 基线后新落 4 行增量（3×gate1 + 1×gate3）
        for job in ("consolidate", "dedup", "cluster", "distill", "profile"):
            self.assertEqual(d["jobs"][job]["behind"], 4, job)
            self.assertEqual(d["jobs"][job]["state"], "due", job)

        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["ran"], list(dream.JOBS))
        # 单次动作不达计数阈值；唯一提案 = profile（门③ promote → 槽位提案，
        # 提案不要求主语是 detail 条目——画像槽位挂在 trait 主语上）
        self.assertEqual(out["emitted"], 1)
        self.assertEqual({r[0] for r in self.rows(
            "SELECT DISTINCT kind FROM dream_queue")}, {"profile-slot"})
        # 消费完 → 回到 idle（事件驱动的空转面：due=[]）
        self.assertEqual(dream.due(self.root.connect())["due"], [])
        for job, st in dream.due(self.root.connect())["jobs"].items():
            self.assertEqual(st["state"], "idle", job)

    def test_due_without_ledger_fail_open(self):
        """只读口径：conn=None 绝不抛（触发方的代价最多是「这班不跑」）。"""
        d = dream.due(None)
        self.assertEqual(d["due"], [])
        self.assertEqual(d["reason"], "no-ledger")

    def test_jobs_subset_only_touches_own_watermark(self):
        """作业子集班：只动名单内作业的水位（作业粒度断点续跑的基础）。"""
        dream.run(self.root, jobs=["profile"])
        self.assertEqual(list(dream.watermarks(self.root.connect())), ["profile"])


# ── 3. 幂等 diff 为空（⑧ 验收口径 1）───────────────────────────────

class TestIdempotentDiffEmpty(Base):
    def seed(self):
        self.write_item("m-deep", "被反复印证的核心事实。")
        for a in ("ADD", "UPDATE", "UPDATE"):
            self.gate1(a, "m-deep", "重复印证")
        self.write_item("m-skill", "发版流程：跑测试、打标签、发灰度。", kind="procedural")
        self.gate1("ADD", "m-skill")
        self.gate1("UPDATE", "m-skill")
        self.write_item("m-band-a", BAND_A)
        self.write_item("m-band-b", BAND_B)
        self.gate1("ADD", "m-band-a")
        self.gate1("ADD", "m-band-b")
        self.write_item("m-clust-a", CLUST_A)
        self.write_item("m-clust-b", CLUST_B)
        self.gate1("ADD", "m-clust-a")
        self.gate1("ADD", "m-clust-b")
        self.gate3("promote", "trait-user-style", "自动蒸馏")

    def test_rerun_diff_is_empty(self):
        dream.run(self.root)                      # 基线班（不回填全史）
        self.seed()
        out1 = dream.run(self.root)
        self.assertTrue(out1["ok"])
        self.assertGreater(out1["emitted"], 0)
        snap1 = self.snapshot()
        out2 = dream.run(self.root)
        self.assertTrue(out2["ok"])
        # 同窗重放：无人扫描、无人入队（「幂等 diff 为空」的字面口径）
        self.assertEqual(out2["ran"], [])
        self.assertEqual(out2["emitted"], 0)
        for job, st in out2["jobs"].items():
            self.assertEqual(st["scanned"], 0, job)
            self.assertEqual(st["emitted"], 0, job)
        self.assertEqual(self.snapshot(), snap1, "第二班写入了任何东西——幂等被破坏")

    def test_all_five_kinds_fire(self):
        """五作业各出其提案：deep-consolidate / merge_candidate（exact+band）/
        cluster / skill / profile-slot——kind 是门侧裁决的对接位。"""
        dream.run(self.root)                      # 基线班
        self.seed()
        out = dream.run(self.root)
        kinds = {r[0] for r in self.rows(
            "SELECT DISTINCT kind FROM dream_queue")}
        self.assertEqual(kinds, {"deep-consolidate", "merge_candidate", "cluster",
                                 "skill", "profile-slot"})
        self.assertEqual(out["jobs"]["dedup"]["emitted"], 1)   # 带（0.906 ≥ 0.86）

    def test_exact_fp_stage_fires_before_band(self):
        """⑨ 第一段（指纹含 scope）与第二段（相似带）同对只出一提案——
        精确档优先，band 被幂等 key 挡下。"""
        body = "完全相同的正文只该有一条记忆。"
        dream.run(self.root)                      # 基线班
        self.write_item("m-exact-a", body)
        self.write_item("m-exact-b", body)
        self.gate1("ADD", "m-exact-a")
        self.gate1("ADD", "m-exact-b")
        dream.run(self.root)
        pairs = self.rows("SELECT subject_id, target, evidence FROM dream_queue "
                          "WHERE job='dedup'")
        self.assertEqual(len(pairs), 1, pairs)
        lo, hi = sorted(("m-exact-a", "m-exact-b"))
        self.assertEqual((pairs[0][0], pairs[0][1]), (lo, hi))
        self.assertTrue(pairs[0][2].startswith("exact-fp="), pairs[0][2])

    def test_cluster_cohesion_is_per_cluster(self):
        """双簇窗口：各簇 evidence 的 cohesion = **本簇成员对**的最高分，
        不是全窗最大值（评审修复钉子：曾两簇都写全窗最大值 0.850）。"""
        dream.run(self.root)                      # 基线班
        self.write_item("m-clust-a", CLUST_A)
        self.write_item("m-clust-b", CLUST_B)
        self.write_item("m-pump-a", PUMP_A)
        self.write_item("m-pump-b", PUMP_B)
        for n in ("m-clust-a", "m-clust-b", "m-pump-a", "m-pump-b"):
            self.gate1("ADD", n)
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        rows = self.rows("SELECT target, evidence FROM dream_queue "
                         "WHERE kind='cluster'")
        self.assertEqual(len(rows), 2, rows)      # 两簇互不粘连，各出一提案
        coh = {}
        for target, ev in rows:
            members = target.split(",")
            self.assertEqual(len(members), 2, target)
            coh["dry" if "m-clust-a" in members else "pump"] = ev
        # 各簇自己的带内分（0.850 / 0.833），绝不是全窗最大值 0.850 一份两抄
        self.assertIn("cohesion=0.850", coh["dry"], coh)
        self.assertIn("cohesion=0.833", coh["pump"], coh)

    def test_cross_scope_pairs_never_proposed(self):
        """跨圈不出提案（与门① 逐圈隔离同口径）：近文/同文跨 scope 不进
        merge_candidate / cluster——同一句话在两个圈里是两条独立记忆
        （candidate_fp 的 scope 口径、门① scope_index 分区同源）；同窗同圈的
        对照照常出提案（防「语料够不着阈值」的假通过）。"""
        dream.run(self.root)                      # 基线班
        self.write_item("x-a", BAND_A, scope="proj-a")
        self.write_item("x-b", BAND_B, scope="proj-b")   # 近文跨圈（merge 带内）
        self.write_item("x-c", CLUST_A, scope="proj-a")
        self.write_item("x-d", CLUST_B, scope="proj-b")  # 近文跨圈（聚类带）
        self.write_item("x-e", CLUST_A, scope="proj-a")  # 同圈同文对照
        for n in ("x-a", "x-b", "x-c", "x-d", "x-e"):
            self.gate1("ADD", n)
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        rows = self.rows("SELECT job, kind, subject_id, target FROM dream_queue")
        self.assertTrue(any(job == "dedup" and kind == "merge_candidate"
                            for job, kind, _s, _t in rows), rows)  # 对照对出了提案
        names = set()
        for _job, _kind, subject, target in rows:
            names.update((subject, *target.split(",")))
        self.assertNotIn("x-a", names, rows)      # 跨圈对/簇一个都不出
        self.assertNotIn("x-b", names, rows)
        self.assertNotIn("x-d", names, rows)

    def test_consolidate_counts_only_snapshot_subjects(self):
        """宇宙过滤：快照不在场的主语（账本引用过但条目不在）全史计数也不出
        deep-consolidate——与 distill 的快照内计数同口径（评审修复钉子）。"""
        dream.run(self.root)                      # 基线班
        for _ in range(3):
            self.gate1("ADD", "ghost-x", "主语没有对应条目")
        out = dream.run(self.root)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["jobs"]["consolidate"]["emitted"], 0, out)
        self.assertEqual(self.rows("SELECT count(*) FROM dream_queue "
                                   "WHERE job='consolidate'")[0][0], 0)


# ── 4. lease 争用恰一持有（⑧ 验收口径 2；真进程）───────────────────

HOLDER_CODE = r"""
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
from memory_ecology import proclock
r = proclock.acquire(sys.argv[2], "gate")
print(json.dumps({"ok": bool(r.get("ok")), "pid": os.getpid()}), flush=True)
time.sleep(float(sys.argv[3]))
proclock.release(sys.argv[2], "gate")
"""


class TestLeaseExactlyOneHolder(Base):
    def test_blocked_run_holds_nothing_then_proceeds(self):
        """他者持「gate」写者锁 → dream 零写入退出（连私有表都不建）；放锁
        后同一班照常完成——任一时刻恰一持有，且被挡方能看见持有者。"""
        p = subprocess.Popen(
            [sys.executable, "-c", HOLDER_CODE, str(SRC), str(self.root.path), "4"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            encoding="utf-8", errors="replace", env=self.child_env())
        try:
            line = p.stdout.readline()
            holder = json.loads(line)
            self.assertTrue(holder.get("ok"), holder)
            child_pid = holder["pid"]
            # 等到锁证据在场（proclock.status 的 30 分钟新鲜度口径）
            deadline = time.time() + 5
            while time.time() < deadline:
                st = proclock.status(self.root.path, "gate")
                if st.get("held"):
                    break
                time.sleep(0.05)
            self.assertTrue(st.get("held"), "子进程应已持有 gate 锁")

            out = dream.run(self.root)
            self.assertFalse(out["ok"])
            self.assertTrue(out["locked"])
            self.assertEqual(out["reason"], "another-gate-run-in-progress")
            self.assertEqual(out["holder"]["pid"], child_pid)
            # 恰一持有：被挡班零写入——dream 私有表根本没被建出来
            names = {r[0] for r in self.rows(
                "SELECT name FROM sqlite_master WHERE name LIKE 'dream_%'")}
            self.assertEqual(names, set())
        finally:
            p.wait(timeout=30)
            for stream in (p.stdout, p.stderr):   # 管道句柄收口（ResourceWarning 治理）
                try:
                    stream.close()
                except OSError:
                    pass
        out = dream.run(self.root)               # 放锁（进程退出自解）→ 成班
        self.assertTrue(out["ok"], out)
        self.assertEqual(sorted(out["idle"]), sorted(dream.JOBS))

    def test_lock_degraded_surfaced_in_receipt(self):
        """锁降级可见性：proclock fail-open（如 lock 目录只读）放行本班时，
        班次回执必须透出 degraded 旗——「锁坏了必须可见」在 dream 返回面
        不断链（评审修复钉子：run 曾只判 ok 照跑，载荷无降级痕迹）。"""
        real = dream.proclock.acquire

        def degraded_acquire(root_path, name, *a, **k):
            out = real(root_path, name, *a, **k)
            out["degraded"] = "lock-dir-unwritable:injected"
            return out

        dream.proclock.acquire = degraded_acquire
        try:
            out = dream.run(self.root)
        finally:
            dream.proclock.acquire = real
        self.assertTrue(out["ok"], out)
        self.assertEqual(out.get("degraded"), "lock-dir-unwritable:injected")


# ── 5. kill 后续跑完成（⑧ 验收口径 3；真进程 os._exit）─────────────

KILL_CODE = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import dream, root as rootmod

def killer(info):
    if info["job"] == sys.argv[3] and info["chunk"] == int(sys.argv[4]):
        os._exit(9)                              # 真实 kill：不做任何清理

out = dream.run(rootmod.Root(sys.argv[2]).open(create=False), chunk=1,
                progress=killer)
print("completed")                                # 活到这里 = 没被 kill 住
"""


class TestKillResumeCompletes(Base):
    def seed(self):
        # 一批 gate1 增量（≥2 chunk）+ 一条 gate3——各作业都有活干
        self.write_item("m-deep", "被反复印证的核心事实。")
        for a in ("ADD", "UPDATE", "UPDATE"):
            self.gate1(a, "m-deep", "重复印证")
        self.write_item("m-skill", "发版流程：跑测试、打标签、发灰度。", kind="procedural")
        self.gate1("ADD", "m-skill")
        self.gate1("UPDATE", "m-skill")
        self.gate3("promote", "trait-user-style", "自动蒸馏")

    def test_kill_then_resume_matches_uninterrupted_run(self):
        dream.run(self.root)                      # 基线班（kill 班之前）
        base_wm = 1                               # 基线 = 账本头（init 事件 rowid 1）
        self.seed()                               # 6 行增量（3+2 gate1、1 gate3）
        mx = self.rows("SELECT max(rowid) FROM ledger_events")[0][0]
        self.assertEqual(mx, base_wm + 6, mx)

        p = subprocess.run(
            [sys.executable, "-c", KILL_CODE, str(SRC), str(self.root.path),
             "consolidate", "1"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120, env=self.child_env())
        self.assertEqual(p.returncode, 9, (p.returncode, p.stderr[-300:]))

        # kill 后停格点：consolidate 恰好吃完第 1 个 chunk（水位 = 基线+1），
        # 其余作业仍停在基线——断点粒度 = chunk（作业内）/ 作业（作业间）
        wms = dream.watermarks(self.root.connect())
        self.assertEqual(wms["consolidate"], base_wm + 1, wms)
        self.assertTrue(all(w in (base_wm, base_wm + 1) for w in wms.values()), wms)
        self.assertLess(max(wms.values()), mx, "kill 应留下未消费增量")

        out = dream.run(self.root, chunk=1)      # 下一班：从水位续完
        self.assertTrue(out["ok"], out)
        wms = dream.watermarks(self.root.connect())
        self.assertEqual(set(wms.values()), {mx}, "续跑后各作业应追平账本头")
        resumed = self.snapshot()

        # 参照根：同一套种子、同一 chunk 口径、无 kill 的整跑——终态逐行相等
        ref_tmp = Path(tempfile.mkdtemp(prefix="eco-dream-ref-"))
        try:
            ref_root = rootmod.init_root(ref_tmp / "root")
            dream.run(ref_root)                   # 基线班（与被 kill 的班对齐）
            self._reseed_into(ref_root)
            out_ref = dream.run(ref_root, chunk=1)
            self.assertTrue(out_ref["ok"], out_ref)
            self.assertEqual(resumed, TestKillResumeCompletes._snap_of(ref_tmp),
                             "kill 续跑终态 ≠ 整跑参照——断点续跑改变了结果")
        finally:
            shutil.rmtree(ref_tmp, ignore_errors=True)

    # ---- 参照根的种子（用独立 root 重建同一批账本增量）----

    def _reseed_into(self, root):
        old = self.root
        self.root = root
        try:
            self.seed()
        finally:
            self.root = old

    @staticmethod
    def _snap_of(tmp: Path):
        r = rootmod.Root(tmp / "root").open(create=False)
        conn = r.connect()
        try:
            return (conn.execute("SELECT key, job, kind, subject_id, target, "
                                 "evidence, status FROM dream_queue "
                                 "ORDER BY key").fetchall(),
                    conn.execute("SELECT job, last_rowid FROM dream_state "
                                 "ORDER BY job").fetchall())
        finally:
            conn.close()


# ── 6. claim-once 消费 ──────────────────────────────────────────────

class TestClaimOnce(Base):
    def seed_and_run(self):
        dream.run(self.root)                      # 基线班
        self.write_item("m-deep", "被反复印证的核心事实。")
        for a in ("ADD", "UPDATE", "UPDATE"):
            self.gate1(a, "m-deep", "重复印证")
        self.gate3("promote", "trait-x", "自动蒸馏")
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        return out

    def test_claim_complete_lifecycle(self):
        self.seed_and_run()
        conn = self.root.connect()
        try:
            c1 = dream.claim(conn, limit=100)
            self.assertGreater(c1["count"], 0)
            self.assertTrue(all(i["key"] and i["job"] and i["kind"]
                                for i in c1["items"]), c1["items"])
            # 并发领班（串行化后）：claimed 永不复领
            c2 = dream.claim(conn, limit=100)
            self.assertEqual(c2["count"], 0, c2)
            # 整批完成 → done；done 也不复领
            n = dream.complete(conn, c1["claim"])
            self.assertEqual(n, c1["count"])
            self.assertEqual(dream.claim(conn, limit=100)["count"], 0)
            st = dream.stats(conn)
            self.assertEqual(st["jobs"]["consolidate"]["done"], 1)
            self.assertEqual(st["total"], c1["count"])
        finally:
            conn.close()

    def test_claim_id_unique_within_same_millisecond(self):
        """claim_id 唯一性钉子：同进程毫秒内连发两班领班，凭据不得相撞——
        撞了 = 第二班的 SELECT 把第一班的行读成自己的领走账（claim-once 破产，
        评审实测 c2 顶回 c1 的行）。两班各领一行、行集不相交。"""
        conn = self.root.connect()
        try:
            self.assertTrue(dream.ensure(conn))
            now = paths.now()
            conn.executemany(
                "INSERT INTO dream_queue(key, job, kind, status, created_at) "
                "VALUES (?,?,?,'pending',?)",
                [("k1", "profile", "profile-slot", now),
                 ("k2", "profile", "profile-slot", now)])
            conn.commit()
            c1 = dream.claim(conn, job="profile", limit=1)
            c2 = dream.claim(conn, job="profile", limit=1)
            self.assertEqual(c1["count"], 1, c1)
            self.assertEqual(c2["count"], 1, c2)   # 撞 id 时这里会是 2
            self.assertNotEqual(c1["claim"], c2["claim"])
            self.assertEqual({i["key"] for i in c1["items"]}
                             & {i["key"] for i in c2["items"]}, set())
        finally:
            conn.close()

    def test_claim_filters_by_job(self):
        self.seed_and_run()
        conn = self.root.connect()
        try:
            c = dream.claim(conn, job="profile", limit=100)
            self.assertTrue(all(i["job"] == "profile" for i in c["items"]))
            self.assertGreater(c["count"], 0)
            other = dream.claim(conn, job="consolidate", limit=100)
            self.assertTrue(all(i["job"] == "consolidate" for i in other["items"]))
            self.assertGreater(other["count"], 0)
            # 两批不相交（claim-once 的字面口径）
            self.assertEqual({i["key"] for i in c["items"]}
                             & {i["key"] for i in other["items"]}, set())
        finally:
            conn.close()

    def test_explicit_claim_id_reuse_refused(self):
        """显式 claim_id 一经使用（含已 done）即拒绝：回读 SELECT 按 claim
        圈行，复用会读回他人领走的账（评审修复钉子）——拒绝载荷零圈行、
        零写入。"""
        conn = self.root.connect()
        try:
            self.assertTrue(dream.ensure(conn))
            conn.execute("INSERT INTO dream_queue(key, job, kind, status, "
                         "created_at) VALUES ('k1','profile','profile-slot',"
                         "'pending',?)", (paths.now(),))
            conn.commit()
            c1 = dream.claim(conn, claim_id="worker-a")
            self.assertEqual(c1["count"], 1, c1)
            c2 = dream.claim(conn, claim_id="worker-a")     # 在领中复用
            self.assertFalse(c2["ok"], c2)
            self.assertEqual(c2["reason"], "claim-id-reused")
            self.assertEqual(c2["count"], 0)
            self.assertEqual(dream.complete(conn, "worker-a"), 1)
            c3 = dream.claim(conn, claim_id="worker-a")     # done 后复用同拒
            self.assertFalse(c3["ok"], c3)
            self.assertEqual(c3["reason"], "claim-id-reused")
            self.assertEqual(c3["count"], 0)
            # 被拒的领班没圈走任何行（k1 仍归 c1 的账，状态不被改动）
            self.assertEqual(self.rows(
                "SELECT status, claim FROM dream_queue WHERE key='k1'"),
                [("done", "worker-a")])
        finally:
            conn.close()


# ── 7. propose-only 红线与只读根 ────────────────────────────────────

class TestProposeOnlyRedline(Base):
    def test_dream_writes_only_private_tables(self):
        """dream 跑完：写面只有 dream_state/dream_queue——不写记忆条目、
        不写 rel、不写四门账（ledger_events 行数纹丝不动）。"""
        self.write_item("m-deep", "被反复印证的核心事实。")
        for a in ("ADD", "UPDATE", "UPDATE"):
            self.gate1(a, "m-deep", "重复印证")
        ledger_before = self.rows("SELECT count(*) FROM ledger_events")[0][0]
        rel_before = self.rows("SELECT count(*) FROM sqlite_master "
                               "WHERE name='rel'")[0][0]
        detail_before = sorted(p.name for p in self.root.detail.glob("*.md"))
        out = dream.run(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(self.rows("SELECT count(*) FROM ledger_events")[0][0],
                         ledger_before)
        self.assertEqual(self.rows("SELECT count(*) FROM sqlite_master "
                                   "WHERE name='rel'")[0][0], rel_before)
        self.assertEqual(sorted(p.name for p in self.root.detail.glob("*.md")),
                         detail_before)

    def test_readonly_root_never_writes(self):
        """只读根（未初始化）：run 走只读降级载荷，绝不写、绝不抛（不变量 4）。"""
        bare = rootmod.Root(self.tmp / "bare")
        bare.open(create=False)
        self.assertTrue(bare.readonly)
        out = dream.run(bare)
        self.assertFalse(out["ok"])
        self.assertTrue(out["readonly"])
        self.assertEqual(out["reason"], "root-not-initialized")
        self.assertFalse((self.tmp / "bare" / "eco.db").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
