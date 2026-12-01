#!/usr/bin/env python3
"""curriculum 盲区探测 + 课程生成（M7-G1-2，蓝图㊼）机制契约测试。

评审必改（2026-11-23 第2次，S_eff=86）落钉——此前 tests/ 对 curriculum 零引用
（S18-a「契约测试必须入组」同族敞口；GROUPS 注册=本批评审必改条目）。

钉面：
  1. 三源探测：零命中成簇（≥MIN_CLUSTER）/单发不成簇/命中对照不进盲区；
     悬而未决 handoff 未闭合报盲区、四步全落不报；过期断言超窗报、新鲜不报。
  2. handoff_available 可见性位（第2次评审必改①）：源 2 投影异常按缺席口径
     计数但**必须可见**（此前整吞无位，源缺席对调用方失明）——attempts_
     available 同口径。
  3. evidence 截断真生效（第2次评审必改③）：evidence 组装曾把 [:400] 绑在
     元组上（no-op，568 字符原样出账）——超长 summary 现截到 ≤400。
  4. generate：每盲区一行候选任务（dream_queue job=curriculum）、幂等二遍
     零新行（key 全内容派生 OR IGNORE）、propose-only（detail 零改写）、
     被挡 {ok:false, locked:true} 零写入（写者锁 gate）。
  5. 连接账（评审实证 %TEMP% 残留 645 目录的回归钉）：detect 自开连接
     try/finally close——detect 返回后 rmtree（Windows 句柄钉死则静默败）
     必须成功；显式传入 conn 归调用方管。

运行：python tests/test_curriculum.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import curriculum, dream, handoff, proclock  # noqa: E402
from memory_ecology import root as rootmod                       # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-curriculum-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed_entry(self, eid: str, body: str, created: str) -> None:
        from memory_ecology import paths, store
        fm = {"schema": "entry/1", "id": eid, "scope": "global",
              "type": "fact", "status": "active", "created": created,
              "source": "test-curriculum"}
        paths.write_atomic(self.root.detail / (eid + ".md"),
                           store.dump_frontmatter(fm, body))


class TestDetect(Base):
    """三源探测 + 可见性位。"""

    def test_zero_hit_cluster_and_singleton(self):
        curriculum.ensure(self.conn)
        # 查询对借用冻结语料 zh1 的带内对（簇内相似度 ≥CLUSTER_THRESHOLD 已由
        # evals/curriculum._load_set 机器断言的实测对——本测试不另标定带位）
        for q in ("对外接口的限流阈值是多少？", "对外接口的限流阈值数值是多少？"):
            for _ in range(2):
                self.assertTrue(curriculum.record_query(
                    self.conn, q, session="s1")["ok"])
        # 单发零命中（噪声下限）：不成簇
        self.assertTrue(curriculum.record_query(
            self.conn, "量子纠缠暗物质", session="s2")["ok"])
        self.conn.commit()
        rep = curriculum.detect(self.root)
        self.assertTrue(rep["ok"])
        self.assertTrue(rep["attempts_available"])
        zhit = [b for b in rep["blindspots"] if b["source"] == "zero-hit"]
        self.assertEqual(len(zhit), 1)
        self.assertEqual(sorted(zhit[0]["_members"]),
                         ["对外接口的限流阈值数值是多少？",
                          "对外接口的限流阈值是多少？"])
        self.assertEqual(rep["counts"]["zero_hit_singletons"], 1)

    def test_hit_query_not_blindspot(self):
        self.seed_entry("d-hit", "芙宁娜的中文配音声线特征是清亮少女音",
                        "2026-11-01")
        curriculum.ensure(self.conn)
        self.assertTrue(curriculum.record_query(
            self.conn, "芙宁娜配音声线", session="s1")["ok"])
        self.conn.commit()
        rep = curriculum.detect(self.root)
        self.assertEqual([b for b in rep["blindspots"]
                          if b["source"] == "zero-hit"], [])

    def test_handoff_open_task_and_closed_control(self):
        curriculum.ensure(self.conn)
        handoff.contract(self.conn, "task-cur-1", "sess-a", text="未决任务")
        handoff.prepare(self.conn, "task-cur-1", "sess-a")
        handoff.contract(self.conn, "task-cur-2", "sess-a", text="已闭合")
        handoff.prepare(self.conn, "task-cur-2", "sess-a")
        handoff.ack(self.conn, "task-cur-2", "sess-a")
        handoff.outcome(self.conn, "task-cur-2", "sess-a", "completed")
        self.conn.commit()
        rep = curriculum.detect(self.root)
        otask = [b for b in rep["blindspots"] if b["source"] == "open-task"]
        self.assertEqual([b["label"] for b in otask], ["task-cur-1"])
        self.assertTrue(rep["handoff_available"])

    def test_stale_entry_reported_fresh_not(self):
        self.seed_entry("d-old", "很久没验证的断言", "2026-01-01")
        self.seed_entry("d-new", "昨天验证过的断言", "2026-11-22")
        rep = curriculum.detect(self.root, now=1764000000.0)  # 2025-11 附近
        # now 缺省当前时刻：d-old（远超 90d）报、d-new（1d）不报
        rep_now = curriculum.detect(self.root)
        labels = {b["label"] for b in rep_now["blindspots"]
                  if b["source"] == "stale"}
        self.assertIn("d-old", labels)
        self.assertNotIn("d-new", labels)

    def test_handoff_available_visible_when_projection_fails(self):
        """源 2 投影异常 → 按缺席口径（tasks=[]）但 handoff_available=False
        （第2次评审必改①：整吞无可见位禁再——attempts_available 同口径）。
        用 handoff.report 抛（root 形异常——detect 兜的正是这一类）单测源 2
        路径；attempts 源用真连接照常可用（两源可见性独立断言）。"""
        curriculum.ensure(self.conn)
        self.assertTrue(curriculum.record_query(
            self.conn, "对外接口的限流阈值是多少？", session="s1")["ok"])
        self.conn.commit()
        orig_report = handoff.report
        try:
            def boom(conn, *a, **k):
                raise RuntimeError("boom")
            handoff.report = boom
            rep = curriculum.detect(self.root, conn=self.conn)
        finally:
            handoff.report = orig_report
        self.assertTrue(rep["ok"])
        self.assertFalse(rep["handoff_available"])
        self.assertEqual(rep["counts"]["open_tasks"], 0)
        self.assertTrue(rep["attempts_available"])   # 源 1 独立可用

    def test_evidence_truncation_effective(self):
        """evidence [:400] 真截断（第2次评审必改③：曾绑在元组上 no-op）。"""
        curriculum.ensure(self.conn)
        long_summary = "长" * 600
        handoff.contract(self.conn, "task-cur-long", "sess-a",
                         text="长证据任务")
        handoff.prepare(self.conn, "task-cur-long", "sess-a",
                        text=long_summary)
        self.conn.commit()
        rep = curriculum.detect(self.root)
        otask = [b for b in rep["blindspots"] if b["source"] == "open-task"]
        self.assertEqual(len(otask), 1)
        self.assertLessEqual(len(otask[0]["evidence"]), 400)
        self.assertGreater(len(otask[0]["evidence"]), 0)
        # 回执面可见性（第4次评审必改③①）：criteria 消费 rep1 的双 available
        # 位——机制面载荷字段在场的形状钉（evals/curriculum.py 组装点对号）
        self.assertIn("handoff_available", rep)
        self.assertIn("attempts_available", rep)
        self.assertTrue(rep["handoff_available"])


class TestConnectionAccount(Base):
    """detect 连接账（%TEMP% 残留 645 目录实证的回归钉）。"""

    def test_detect_self_opened_connection_released(self):
        """detect（缺省自开 connect_ro）返回后沙盒可 rmtree——泄漏曾把句柄
        钉到进程退出，Windows rmtree(ignore_errors=True) 静默败。"""
        r = rootmod.init_root(self.tmp / "leak")
        rep1 = curriculum.detect(r)
        rep2 = curriculum.detect(r)
        self.assertTrue(rep1["ok"] and rep2["ok"])
        # 显式传入 conn 归调用方管（不被动 close）
        conn = r.connect()
        try:
            rep3 = curriculum.detect(r, conn=conn)
            self.assertTrue(rep3["ok"])
            conn.execute("SELECT 1")   # 句柄仍活着=未被代管关闭
        finally:
            conn.close()
        shutil.rmtree(self.tmp / "leak")   # 不 ignore_errors——句柄在就炸
        self.assertFalse((self.tmp / "leak").exists())

    def test_detect_db_less_root_ok_absent_sources_visible(self):
        """db-less 根（Root.open(create=False)，paths.connect_ro 对不存在
        eco.db 返回 None）→ detect 零崩按缺席口径出数（第4次评审必改①：
        own_conn finally close 曾 AttributeError——docstring 自述纯读投影
        可直接调，新初始化未跑过门班的根恰是此形态）。"""
        r = rootmod.Root(self.tmp / "fresh").open(create=False)
        rep = curriculum.detect(r)
        self.assertTrue(rep["ok"])
        self.assertFalse(rep["attempts_available"])   # 零命中源缺席可见
        self.assertFalse(rep["handoff_available"])    # 悬而未决源缺席可见
        self.assertEqual(rep["blindspots"], [])       # 零盲区（两账源缺席）
        self.assertEqual(rep["counts"]["attempts_rows"], 0)
        # db-less 根上源 3（过期断言）照常工作——detail 是文件面不依赖 db
        from memory_ecology import paths, store
        paths.write_atomic(r.detail / "d-stale.md", store.dump_frontmatter(
            {"schema": "entry/1", "id": "d-stale", "scope": "global",
             "type": "fact", "status": "active", "created": "2026-01-01",
             "source": "test-curriculum"}, "旧断言"))
        rep2 = curriculum.detect(r)
        self.assertTrue(rep2["ok"])
        self.assertEqual([b["label"] for b in rep2["blindspots"]
                          if b["source"] == "stale"], ["d-stale"])


class TestGenerate(Base):
    """generate：候选任务行 / 幂等 / propose-only / 写者锁。"""

    def _seed_gap(self):
        curriculum.ensure(self.conn)
        for _ in range(2):
            for q in ("对外接口的限流阈值是多少？",
                      "对外接口的限流阈值数值是多少？"):
                self.assertTrue(curriculum.record_query(
                    self.conn, q, session="s1")["ok"])
        self.conn.commit()

    def test_generate_rows_idempotent_and_propose_only(self):
        self._seed_gap()
        from memory_ecology import paths
        before = {f.name: f.read_bytes() for f in
                  sorted(self.root.detail.glob("*.md"))}
        g1 = curriculum.generate(self.root)
        self.assertTrue(g1["ok"])
        self.assertEqual(g1["emitted"], 1)
        self.assertEqual(g1["pending"], 1)
        g2 = curriculum.generate(self.root)
        self.assertTrue(g2["ok"])
        self.assertEqual(g2["emitted"], 0)
        self.assertEqual(g2["pending"], 1)
        after = {f.name: f.read_bytes() for f in
                 sorted(self.root.detail.glob("*.md"))}
        self.assertEqual(before, after)   # propose-only
        # claim-once：dream.claim 领走
        c1 = dream.claim(self.conn, job=curriculum.JOB)
        self.assertEqual(c1["count"], 1)
        self.assertEqual(c1["items"][0]["kind"], curriculum.TASK_KIND)
        self.assertEqual(dream.complete(self.conn, c1["claim"]), 1)

    def test_generate_locked_zero_write(self):
        self._seed_gap()
        from memory_ecology import paths
        # 先拉一遍生成建 dream_queue 表（ensure 在 generate 锁内——被挡班
        # 前表必须已在），再占锁验证零写入
        g0 = curriculum.generate(self.root)
        self.assertTrue(g0["ok"])
        n0 = self.conn.execute(
            "SELECT COUNT(*) FROM dream_queue WHERE job=?",
            (curriculum.JOB,)).fetchone()[0]
        self.conn.commit()
        lock = proclock.acquire(self.root.path, "gate")
        self.assertTrue(lock["ok"])
        try:
            out = curriculum.generate(self.root)
            self.assertFalse(out["ok"])
            self.assertTrue(out["locked"])
            self.assertEqual(out["emitted"], 0)
            n = self.conn.execute(
                "SELECT COUNT(*) FROM dream_queue WHERE job=?",
                (curriculum.JOB,)).fetchone()[0]
            self.assertEqual(n, n0)   # 零写入
        finally:
            proclock.release(self.root.path, "gate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
