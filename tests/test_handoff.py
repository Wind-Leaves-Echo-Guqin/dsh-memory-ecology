#!/usr/bin/env python3
"""handoff 跨会话交接协议（M4-G1-1，蓝图⑱ / 上限表·⑱ Handoff 四步）契约测试。

验收口径（工作项 M4-G1-1 / 上一轮反馈原文）：
  1. **四步 e2e**：contract→prepare→ack→outcome 全生命周期，每步落一行 sys 账
     + 一条 rel 边（derived_from 演化链，端点词汇登记在 handoff 模块
     docstring）；步顺序不可跳、每步每任务至多一行（ux_ledger_handoff_step
     唯一索引在库层拒收——claim-once 的账本半边，跨连接同样成立）。
  2. **Report 只读断言**：report()/pending() 只 SELECT——只读连接
     （ledger.open_ro）上照常可跑；rw 连接上跑过之后账行数与 rel 指纹
     逐位不变（投影不写第二份状态）。
  3. **跨会话投影**：会话 A 落 contract/prepare 后连接关闭，会话 B 用全新
     连接 pending()/report() 看到待领交接并 ack 领走——投影跨连接成立。

内部回归层口径：本套件是机制层契约（冻结于本仓测试），⑱ 的任务集 A/B
（≥+15pp / token −30%）与公开层 receipts 属后继工作项；公开层 receipts 出来
之前超越宣称挂起（蓝图 r3 修订条款）。

运行：python tests/test_handoff.py
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import handoff, ledger, rel  # noqa: E402
from memory_ecology import root as rootmod       # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-handoff-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def connect(self):
        """一个「会话」一个连接（root.connect=open_rw；唯一索引随库文件在位）。"""
        return self.root.connect()

    def conn_ro(self):
        conn = self.root.connect_ro()
        self.assertIsNotNone(conn)
        return conn


class TestStepsAndLedger(Base):
    """四步各自落账行 + rel 边；顺序与唯一性 fail-closed。"""

    def test_actions_enum_subset(self):
        """枚举唯一事实源在 ledger：四步 action 名必须显式收录进 sys 枚举
        （ledger.py ACTIONS 注「新增 kind 必须显式改这份枚举」）。"""
        for s in handoff.STEPS:
            self.assertIn("handoff." + s, ledger.ACTIONS["sys"])
        self.assertEqual(handoff.STEPS, ("contract", "prepare", "ack", "outcome"))

    def test_unique_index_present(self):
        """claim-once 的账本半边在库层：部分唯一索引随 open_rw 建在。"""
        conn = self.connect()
        try:
            names = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'")}
            self.assertIn("ux_ledger_handoff_step", names)
        finally:
            conn.close()

    def test_four_steps_land_ledger_and_edges(self):
        conn = self.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            handoff.contract(conn, "task-1", "sess-A", text="契约全文", note="立契")
            handoff.prepare(conn, "task-1", "sess-A", text="快照全文", note="备交")
            handoff.ack(conn, "task-1", "sess-B", note="领走")
            handoff.outcome(conn, "task-1", "sess-B", "completed", note="收口")
            rows = conn.execute(
                "SELECT action, target, subject_id, note, evidence, chain "
                "FROM ledger_events WHERE gate='sys' AND subject_id='task-1' "
                "ORDER BY rowid").fetchall()
            self.assertEqual([r[0] for r in rows],
                             ["handoff.contract", "handoff.prepare",
                              "handoff.ack", "handoff.outcome"])
            # 每行：target=执行会话；chain=前驱节点（contract 无前驱）；
            # 契约/快照/终态原文在 evidence 列（截断上限内）。
            self.assertEqual([r[1] for r in rows], ["sess-A", "sess-A", "sess-B", "sess-B"])
            self.assertEqual([r[5] for r in rows],
                             ["", "task-1", "task-1#prepare", "task-1#ack"])
            self.assertEqual(rows[0][4], "契约全文")
            self.assertEqual(rows[3][4], "completed")
            # rel 边四条、全 derived_from、构成演化链（docstring 边链逐条对）。
            edges = conn.execute(
                "SELECT src, dst FROM rel WHERE kind='derived_from' "
                "ORDER BY rowid").fetchall()
            self.assertEqual(edges, [("task-1", "sess-A"),
                                     ("task-1#prepare", "task-1"),
                                     ("task-1#ack", "task-1#prepare"),
                                     ("task-1#outcome", "task-1#ack")])
        finally:
            conn.close()

    def test_order_enforced_no_skip(self):
        """跳步拒收：前驱未落即 ValueError（fail-closed，账行边都不落）。"""
        conn = self.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            for call in (lambda: handoff.prepare(conn, "t", "s"),
                         lambda: handoff.ack(conn, "t", "s"),
                         lambda: handoff.outcome(conn, "t", "s", "completed")):
                with self.assertRaises(ValueError):
                    call()
            self.assertEqual(handoff.report(conn)["count"], 0)
        finally:
            conn.close()

    def test_duplicate_step_rejected_once_per_task(self):
        """claim-once：同任务同步第二行被唯一索引拒（先在独立连接落契约，
        模拟另一会话已领走——跨连接的唯一性同样成立）。"""
        conn_a = self.connect()
        conn_b = self.connect()
        try:
            rel.ensure(conn_a)
            conn_a.commit()
            handoff.contract(conn_a, "task-1", "sess-A")
            conn_a.commit()
            with self.assertRaises(ValueError):
                handoff.contract(conn_b, "task-1", "sess-Z")
            conn_b.rollback()   # 被拒的 INSERT 已开事务，回滚让位（事务边界归调用方）
            handoff.prepare(conn_a, "task-1", "sess-A")
            conn_a.commit()   # 跨连接投影：B 看到的是 A 已提交的账
            handoff.ack(conn_b, "task-1", "sess-B")
            conn_b.commit()
            with self.assertRaises(ValueError):
                handoff.ack(conn_a, "task-1", "sess-C")   # 第二份 ack：库层拒收
            conn_a.rollback()
        finally:
            conn_a.close()
            conn_b.close()

    def test_outcome_enum_fail_closed(self):
        conn = self.connect()
        try:
            rel.ensure(conn)
            handoff.contract(conn, "t", "s")
            handoff.prepare(conn, "t", "s")
            handoff.ack(conn, "t", "s")
            for bad in ("weird", "", "COMPLETED"):
                with self.assertRaises(ValueError):
                    handoff.outcome(conn, "t", "s", bad)
            # 终态枚举内才落账；落了之后任务闭环。
            handoff.outcome(conn, "t", "s", "failed")
            self.assertEqual(handoff.report(conn)["tasks"][0]["status"], "closed")
        finally:
            conn.close()

    def test_empty_task_or_session_rejected(self):
        conn = self.connect()
        try:
            for args in (("", "s"), ("  ", "s"), ("t", ""), ("t", "  ")):
                with self.assertRaises(ValueError):
                    handoff.contract(conn, *args)
        finally:
            conn.close()

    def test_text_caps(self):
        """note≤500 / evidence≤2000 截断落账（与各落账助手同口径；全文归
        调用方工件，账本只留投影所需的截断原文）。"""
        conn = self.connect()
        try:
            handoff.contract(conn, "t", "s", text="x" * 9999, note="n" * 9999)
            row = conn.execute(
                "SELECT note, evidence FROM ledger_events WHERE "
                "gate='sys' AND action='handoff.contract'").fetchone()
            self.assertEqual(len(row[0]), 500)
            self.assertEqual(len(row[1]), 2000)
        finally:
            conn.close()


class TestLongIds(Base):
    """评审必改（2026-11-17）：>80 字符任务/会话 id 的读写同拼法——统一
    不截断（_tid）。截断口径的三条死路在这里逐一复现钉死：prepare 的前驱
    检查查不到 contract、report(task) 查不到自己的行、前 80 字符相同的任务
    互撞唯一索引。"""

    LONG_TASK = "handoff-task-" + "x" * 120          # 132 字符
    LONG_A = "sess-A-" + "a" * 100
    LONG_B = "sess-B-" + "b" * 100

    def test_long_id_full_protocol_and_report(self):
        conn = self.connect()
        try:
            rel.ensure(conn)
            handoff.contract(conn, self.LONG_TASK, self.LONG_A, text="契约")
            # 前驱检查按落库的同一全长 subject_id 查——写侧截断、读侧全长时
            # 这里直接 ValueError「前驱步 contract 未落」（探针复现的原死路）。
            handoff.prepare(conn, self.LONG_TASK, self.LONG_A)
            handoff.ack(conn, self.LONG_TASK, self.LONG_B)
            handoff.outcome(conn, self.LONG_TASK, self.LONG_B, "completed")
            conn.commit()
        finally:
            conn.close()
        ro = self.conn_ro()
        try:
            rep = handoff.report(ro, self.LONG_TASK)   # report(task) 查得到自己
            self.assertEqual(rep["count"], 1)
            t = rep["tasks"][0]
            self.assertEqual(t["status"], "closed")
            self.assertEqual(t["result"], "completed")
            self.assertEqual(t["from_session"], self.LONG_A)
            self.assertEqual(t["to_session"], self.LONG_B)
            self.assertEqual(len(t["chain"]), 4)       # rel 端点同全长拼法
        finally:
            ro.close()

    def test_distinct_long_tasks_sharing_prefix_do_not_collide(self):
        a = "task-" + "p" * 80 + "-alpha"
        b = "task-" + "p" * 80 + "-beta"               # 前 85 字符相同
        conn = self.connect()
        try:
            rel.ensure(conn)
            handoff.contract(conn, a, "s1")
            handoff.contract(conn, b, "s2")            # 截断口径下撞唯一索引
            conn.commit()
            self.assertEqual(handoff.report(conn, a)["count"], 1)
            self.assertEqual(handoff.report(conn, b)["count"], 1)
        finally:
            conn.close()


class TestIntegrityDiagnosis(Base):
    """评审必改（2026-11-17）：IntegrityError 按约束类型译码——UNIQUE=该步
    已落；CHECK=老库枚举世代拒收（与「协议已被领走」不可混诊）。"""

    def test_old_check_generation_rejected_not_misdiagnosed(self):
        # R4..handoff 之前的世代：sys CHECK 只认旧 kind（枚举烘死在 CREATE
        # TABLE，_migrate 不重建——handoff 模块 docstring 登记的边界）。
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("""CREATE TABLE ledger_events(
                ts TEXT NOT NULL, gate TEXT NOT NULL, action TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '', subject_id TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '',
                chain TEXT NOT NULL DEFAULT '',
                CHECK (gate='sys' AND action IN ('init', 'prune')))""")
            with self.assertRaises(ValueError) as cm:
                handoff.contract(conn, "task-1", "sess-A")
            msg = str(cm.exception)
            self.assertIn("CHECK", msg)
            # 误诊口径（「该步已落（每任务每步至多一行…）」）不许再出现
            self.assertNotIn("至多一行", msg)
        finally:
            conn.close()

    def test_unique_violation_still_reports_already_landed(self):
        conn = self.connect()
        try:
            rel.ensure(conn)
            handoff.contract(conn, "task-1", "sess-A")
            conn.commit()
            with self.assertRaises(ValueError) as cm:
                handoff.contract(conn, "task-1", "sess-Z")
            self.assertIn("已落", str(cm.exception))
            conn.rollback()
        finally:
            conn.close()


class TestReportProjection(Base):
    """Report=只读投影（验收口径 2）。"""

    def seed(self, conn):
        rel.ensure(conn)
        handoff.contract(conn, "task-1", "sess-A", text="契约", note="立契")
        handoff.prepare(conn, "task-1", "sess-A", text="快照", note="备交")
        conn.commit()

    def test_report_readonly_on_ro_connection(self):
        """只读连接上 report/pending 照常可跑——投影判据本体。"""
        conn = self.connect()
        try:
            self.seed(conn)
        finally:
            conn.close()
        ro = self.conn_ro()
        try:
            rep = handoff.report(ro)
            self.assertEqual(rep["count"], 1)
            self.assertEqual(rep["tasks"][0]["status"], "prepared")
            self.assertEqual(rep["tasks"][0]["next"], "ack")
            self.assertEqual(rep["tasks"][0]["from_session"], "sess-A")
            self.assertEqual(rep["tasks"][0]["steps"]["prepare"]["evidence"], "快照")
            self.assertEqual(len(rep["tasks"][0]["chain"]), 2)   # 两条演化边
            self.assertEqual([t["task"] for t in handoff.pending(ro)], ["task-1"])
        finally:
            ro.close()

    def test_report_writes_nothing(self):
        """rw 连接上跑 report/pending：账行数与 rel 指纹逐位不变。"""
        conn = self.connect()
        try:
            self.seed(conn)
            before = (conn.execute("SELECT count(*) FROM ledger_events").fetchone()[0],
                      rel.fingerprint(conn))
            handoff.report(conn)
            handoff.report(conn, "task-1")
            handoff.pending(conn)
            after = (conn.execute("SELECT count(*) FROM ledger_events").fetchone()[0],
                     rel.fingerprint(conn))
            self.assertEqual(before, after)
        finally:
            conn.close()

    def test_status_derivation_full_cycle(self):
        conn = self.connect()
        try:
            self.seed(conn)
            rep = handoff.report(conn)
            self.assertEqual((rep["tasks"][0]["status"], rep["tasks"][0]["next"]),
                             ("prepared", "ack"))
            handoff.ack(conn, "task-1", "sess-B")
            rep = handoff.report(conn)
            self.assertEqual((rep["tasks"][0]["status"], rep["tasks"][0]["next"]),
                             ("in-progress", "outcome"))
            self.assertEqual(rep["tasks"][0]["to_session"], "sess-B")
            self.assertEqual(handoff.pending(conn), [])   # 被领走即不在待领
            handoff.outcome(conn, "task-1", "sess-B", "abandoned")
            rep = handoff.report(conn)
            self.assertEqual((rep["tasks"][0]["status"], rep["tasks"][0]["next"],
                              rep["tasks"][0]["result"]), ("closed", "", "abandoned"))
        finally:
            conn.close()

    def test_report_per_task_filter_and_failopen(self):
        conn = self.connect()
        try:
            self.seed(conn)
            handoff.contract(conn, "task-2", "sess-C")
            self.assertEqual(handoff.report(conn, "task-2")["count"], 1)
            self.assertEqual(handoff.report(conn, "task-2")["tasks"][0]["task"],
                             "task-2")
        finally:
            conn.close()
        # fail-open：裸库（无表）/None 连接 → 空投影，绝不抛。
        bare = sqlite3.connect(":memory:")
        try:
            self.assertEqual(handoff.report(bare), {"tasks": [], "count": 0})
        finally:
            bare.close()
        self.assertEqual(handoff.report(None), {"tasks": [], "count": 0})


class TestCrossSessionProjection(Base):
    """跨会话投影（验收口径 3）：一个会话一个连接，连接关闭后投影仍在。"""

    def test_session_a_hands_off_session_b_resumes(self):
        # 会话 A：立契 + 备交，连接关闭（会话结束）。
        conn_a = self.connect()
        try:
            rel.ensure(conn_a)
            conn_a.commit()
            handoff.contract(conn_a, "task-e2e", "sess-A",
                             text="M4-G1-1 只差测试提交", note="交接 M4 收尾")
            handoff.prepare(conn_a, "task-e2e", "sess-A",
                            text="改动清单+验证命令", note="边界快照")
            conn_a.commit()
        finally:
            conn_a.close()
        # 会话 B：全新连接——pending 投影看到待领交接（零会话内状态）。
        conn_b = self.connect()
        try:
            got = handoff.pending(conn_b)
            self.assertEqual(len(got), 1)
            self.assertEqual(got[0]["task"], "task-e2e")
            self.assertEqual(got[0]["from_session"], "sess-A")
            self.assertEqual(got[0]["steps"]["prepare"]["evidence"], "改动清单+验证命令")
            handoff.ack(conn_b, "task-e2e", "sess-B", note="领走")
            conn_b.commit()
        finally:
            conn_b.close()
        # 会话 B 续做后收口；终态投影对任意新连接可见。
        conn_b2 = self.connect()
        try:
            handoff.outcome(conn_b2, "task-e2e", "sess-B", "completed", note="收口")
            conn_b2.commit()
        finally:
            conn_b2.close()
        conn_ro = self.conn_ro()
        try:
            rep = handoff.report(conn_ro, "task-e2e")["tasks"][0]
            self.assertEqual(rep["status"], "closed")
            self.assertEqual((rep["from_session"], rep["to_session"]),
                             ("sess-A", "sess-B"))
            self.assertEqual(rep["result"], "completed")
            self.assertEqual(len(rep["landed"]), 4)
            # 演化链四条边随账行在位（跨会话可溯）。
            self.assertEqual(len(rep["chain"]), 4)
        finally:
            conn_ro.close()

    def test_replay_preserves_handoff_edges(self):
        """rel.replay 只清有账行的两类边——handoff 的 derived_from 链原位
        保留（账行+边=唯一真相源，重放不抹协议痕迹）。"""
        conn = self.connect()
        try:
            rel.ensure(conn)
            handoff.contract(conn, "t", "s")
            handoff.prepare(conn, "t", "s")
            conn.commit()
            fp = rel.fingerprint(conn)
            out = rel.replay(conn)
            self.assertEqual(out["skipped"], 0)
            self.assertEqual(rel.fingerprint(conn), fp)
        finally:
            conn.close()


class TestWritePathReadFailure(Base):
    """M4-G1 二轮必改：写路径的读失败 ≠ 协议违约——_land 前驱检查的读不动
    原样上浮 sqlite3.Error（cli main 兜底译 internal/exit 4），不借只读
    fail-open 形态误诊「前驱步未落」（ValueError → exit 5 handoff-rejected：
    可重试的瞬时库故障被编排层当成交接坏了而不重试，失败状态不一致）。"""

    def test_predecessor_read_failure_raises_not_protocol_violation(self):
        # 判别力锚：ledger_events 表在但 schema 坏（列全对不上）——读路径
        # 必炸。修前：_steps 吞成 [] → prepare 报 ValueError「前驱步未落」；
        # 修后：sqlite3.Error 上浮（ValueError 不是 sqlite3.Error 子类，
        # 本断言在旧语义下必红）。
        conn = sqlite3.connect(str(self.tmp / "broken.db"))
        try:
            conn.execute("CREATE TABLE ledger_events (x)")
            with self.assertRaises(sqlite3.Error):
                handoff.prepare(conn, "task-1", "sess-A")
        finally:
            conn.close()
        # 对照：协议违约（真跳步）仍走 ValueError，两形态不混。
        conn = self.connect()
        try:
            with self.assertRaises(ValueError):
                handoff.ack(conn, "task-2", "sess-B")   # 无 contract 直 ack
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
