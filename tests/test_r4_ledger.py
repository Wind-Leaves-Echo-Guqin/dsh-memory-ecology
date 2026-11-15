#!/usr/bin/env python3
"""R4 五账一形（蓝图 §5 M2a）· 统一账表 ledger_events 的形态断言。

验收口径（M1-G1-1）：
  1. **五账查询全走单一事件表**：gate_status / action_counts / last_event 的数据源
     都是物理单表 ledger_events（旧五表名只是同列兼容视图，不再是查询入口）；
  2. **字段集统一**：五个落账助手产出的行都是同一组八列
     (ts, gate, action, target, subject_id, note, evidence, chain)；
  3. **未知动作 CHECK 拒绝**：未知 (gate, action) 组合落账即拒
     （sqlite3.IntegrityError）——直接写统一表与走兼容视图插旧表名同一约束；
  4. **兼容读方不破**：裸 SQL 读旧表名（gates reconcile / cli health / 旧测试
     种子的口径）经视图照常工作；插旧表名同样进统一表；视图在而配套触发器缺
     的降级态重开自愈（open_rw 补回 <name>_ins）。
  5. **⑩ 溯源地基**：ledger_events 是普通 rowid 表——行号级溯源可用。

运行：python tests/test_r4_ledger.py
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

from memory_ecology import ledger, paths  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-r4-"))
        self.conn = ledger.open_rw(self.tmp / "eco.db")

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestUnifiedShape(Base):
    """字段集统一：五个落账助手 → 同一组八列，映射各有其位。"""

    COLS = ("ts", "gate", "action", "target", "subject_id",
            "note", "evidence", "chain")

    def test_schema_is_single_physical_table_with_check(self):
        """ledger_events 是唯一物理账表；旧五表名降为视图；CHECK 在表定义里。"""
        objs = {r[0]: r[1] for r in self.conn.execute(
            "SELECT name, type FROM sqlite_master WHERE name IN "
            "('ledger_events','gate_log','quota_log','distill_log','review_log','event')")}
        self.assertEqual(objs.get("ledger_events"), "table")
        for legacy in ("gate_log", "quota_log", "distill_log", "review_log", "event"):
            self.assertEqual(objs.get(legacy), "view",
                             "%s 应是兼容视图，实为 %r" % (legacy, objs.get(legacy)))
        ddl = self.conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='ledger_events'").fetchone()[0]
        self.assertIn("CHECK", ddl)
        # 八列字段集（字段集统一的物证）
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(ledger_events)")]
        self.assertEqual(tuple(cols), self.COLS)

    def test_gate1_row_shape(self):
        ledger.gate_log(self.conn, "ADD", "mem-01", "整合落账")
        r = self.conn.execute("SELECT * FROM ledger_events").fetchone()
        row = dict(zip(self.COLS, tuple(r)))
        self.assertEqual(row["gate"], "gate1")
        self.assertEqual(row["action"], "ADD")
        self.assertEqual(row["target"], "mem-01")
        self.assertEqual(row["subject_id"], "mem-01")
        self.assertEqual(row["note"], "整合落账")
        self.assertEqual((row["evidence"], row["chain"]), ("", ""))

    def test_gate2_preview_lands_in_evidence(self):
        """门② 的 l1_preview 是 reconcile 对账凭据 → evidence 列（80 字符截断不变）。"""
        ledger.quota_log(self.conn, "promote", "slug-x", "p" * 100, "why=B:used")
        r = dict(zip(self.COLS, tuple(
            self.conn.execute("SELECT * FROM ledger_events").fetchone())))
        self.assertEqual(r["gate"], "gate2")
        self.assertEqual(r["subject_id"], "slug-x")
        self.assertEqual(r["evidence"], "p" * 80)     # 旧截断口径
        self.assertEqual(r["note"], "why=B:used")
        self.assertEqual(r["target"], "")

    def test_gate3_gate4_and_sys_shapes(self):
        ledger.distill_log(self.conn, "promote", "mem-03", "mode=strong")
        ledger.review_log(self.conn, "demote", "mem-04", "超期未用")
        ledger.event(self.conn, "gate.lock-blocked", "gate:1", "被并发写锁挡下")
        rows = {r[1]: dict(zip(self.COLS, tuple(r))) for r in
                self.conn.execute("SELECT * FROM ledger_events")}
        self.assertEqual((rows["gate3"]["target"], rows["gate3"]["subject_id"],
                          rows["gate3"]["note"]), ("mem-03", "mem-03", "mode=strong"))
        self.assertEqual((rows["gate4"]["subject_id"], rows["gate4"]["note"]),
                         ("mem-04", "超期未用"))
        self.assertEqual((rows["sys"]["action"], rows["sys"]["note"]),
                         ("gate.lock-blocked", "被并发写锁挡下"))

    def test_actions_cover_gate_effective_sets(self):
        """GATES[].effective ⊆ ACTIONS[gate]：枚举是唯一事实源，白名单不许越出它。"""
        for key, spec in ledger.GATES.items():
            self.assertTrue(set(spec["effective"]) <= set(ledger.ACTIONS[key]),
                            "门 %s 的 effective 越出了动作枚举" % key)


class TestUnknownActionRejected(Base):
    """未知动作 CHECK 拒绝（M2a「runner 零正则」的动作枚举约束）。"""

    def test_unknown_gate_action_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            ledger.gate_log(self.conn, "NOT_AN_ACTION", "mem-01", "")

    def test_unknown_sys_kind_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            ledger.event(self.conn, "made.up.kind", "x", "")

    def test_action_from_other_gate_rejected(self):
        """跨账拿错动作同样拒：枚举按 (gate, action) 对生效，不是全表一张大名单。"""
        with self.assertRaises(sqlite3.IntegrityError):
            ledger.quota_log(self.conn, "ADD", "slug", "", "")   # ADD 只属 gate1

    def test_rejection_leaves_no_partial_row(self):
        try:
            ledger.gate_log(self.conn, "NOT_AN_ACTION", "mem-01", "")
        except sqlite3.IntegrityError:
            pass
        n = self.conn.execute("SELECT count(*) FROM ledger_events").fetchone()[0]
        self.assertEqual(n, 0)


class TestSingleTableQueries(Base):
    """五账查询全走单一事件表。"""

    def test_gate_status_reads_unified_table(self):
        ledger.quota_log(self.conn, "extrude", "s1", "p", "超限")
        ledger.quota_log(self.conn, "idle", "", "", "心跳")
        ledger.quota_log(self.conn, "promote", "s2", "p", "why=B:used")
        self.conn.commit()
        g2 = [g for g in ledger.gate_status(self.conn, stale_days=3.0)["gates"]
              if g["gate"] == "gate2"][0]
        self.assertEqual((g2["total"], g2["effective"], g2["expected_count"]), (3, 2, 1))
        self.assertFalse(g2["dead"])
        # idle 心跳绝不算有效动作（M20 的口径，钉在新表上）
        g1 = [g for g in ledger.gate_status(self.conn)["gates"] if g["gate"] == "gate1"][0]
        self.assertEqual((g1["total"], g1["effective"], g1["kind"]), (0, 0, "dead"))

    def test_gate_status_idle_spin_on_unified_table(self):
        for _ in range(3):
            ledger.gate_log(self.conn, "idle", "idle", "心跳")
        self.conn.commit()
        g1 = [g for g in ledger.gate_status(self.conn, stale_days=3.0)["gates"]
              if g["gate"] == "gate1"][0]
        self.assertEqual((g1["total"], g1["effective"]), (3, 0))
        self.assertEqual(g1["kind"], "idle-spin")

    def test_action_counts_translates_legacy_names(self):
        ledger.review_log(self.conn, "demote", "s1", "超期")
        ledger.review_log(self.conn, "verify", "", "全库复核零降级")
        self.conn.commit()
        self.assertEqual(ledger.action_counts(self.conn, "review_log"),
                         {"demote": 1, "verify": 1})
        self.assertEqual(ledger.action_counts(self.conn, "gate4"), {"demote": 1, "verify": 1})

    def test_last_event_reads_sys_account(self):
        ledger.event(self.conn, "prune", "hit", "deleted=3")
        ledger.event(self.conn, "prune", "auto", "deleted=7")
        self.conn.commit()
        ev = ledger.last_event(self.conn, "prune")
        self.assertEqual((ev["target"], ev["detail"]), ("auto", "deleted=7"))
        self.assertIsNone(ledger.last_event(self.conn, "no.such.kind"))

    def test_rowid_provenance(self):
        """⑩ 地基：统一表是 rowid 表，行号单调——溯源可到账本行号级。"""
        for i in range(5):
            ledger.gate_log(self.conn, "ADD", "mem-%d" % i, "")
        self.conn.commit()
        rows = self.conn.execute(
            "SELECT rowid, ts, subject_id FROM ledger_events ORDER BY rowid").fetchall()
        self.assertEqual([r[0] for r in rows], [1, 2, 3, 4, 5])
        self.assertEqual([r[2] for r in rows], ["mem-%d" % i for i in range(5)])


class TestLegacyViewCompat(Base):
    """旧表名的裸 SQL 读方/种子不破（gates reconcile / cli health / 旧测试口径）。"""

    def test_raw_selects_keep_legacy_columns(self):
        ledger.gate_log(self.conn, "SUPERSEDE", "old-1", "被新事实取代")
        ledger.quota_log(self.conn, "promote", "slug-y", "预览文本", "why=A:occurrences")
        ledger.event(self.conn, "init", "/r", "root_id=abc")
        self.conn.commit()
        # gates.py 取代统计 / test_core 读回的口径
        notes = [r[0] for r in self.conn.execute(
            "SELECT note FROM gate_log WHERE action='SUPERSEDE'")]
        self.assertEqual(notes, ["被新事实取代"])
        # gates reconcile 对账口径
        rows = self.conn.execute(
            "SELECT slug, l1_preview, ts FROM quota_log WHERE action='promote'").fetchall()
        self.assertEqual(rows[0][0], "slug-y")
        self.assertEqual(rows[0][1], "预览文本")
        # test_stability / test_core 的 init 计数口径
        n = self.conn.execute("SELECT count(*) FROM event WHERE kind='init'").fetchone()[0]
        self.assertEqual(n, 1)

    def test_insert_into_legacy_name_routes_into_unified(self):
        """直插旧表名（旧测试种子的形态）经 INSTEAD OF 触发器进统一表，CHECK 同样生效。"""
        self.conn.execute(
            "INSERT INTO gate_log(ts, fingerprint, action, target, note) "
            "VALUES (?, 'fp-0', 'idle', 'idle', '心跳')", (paths.now(),))
        self.conn.execute(
            "INSERT INTO quota_log(ts, action, slug, reason) VALUES (?, 'promote', 's9', '')",
            (paths.now(),))
        self.conn.commit()
        rows = {r[0]: r[1] for r in self.conn.execute(
            "SELECT gate, action FROM ledger_events")}
        self.assertEqual(rows, {"gate1": "idle", "gate2": "promote"})
        # 视图读回：种子行经统一表可查（列名映射回旧名）
        n = self.conn.execute(
            "SELECT count(*) FROM gate_log WHERE action='idle'").fetchone()[0]
        self.assertEqual(n, 1)

    def test_unknown_action_rejected_through_legacy_name(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO review_log(ts, action, slug, reason) "
                "VALUES (?, 'NOT_AN_ACTION', 's', '')", (paths.now(),))

    def test_missing_trigger_self_heals_on_reopen(self):
        """幂等的另一半（评审必改）：视图在、配套 INSTEAD OF INSERT 触发器缺的
        降级态，重开（open_rw）必须补齐——旧表名裸 SQL 写面的承诺靠 <name>_ins
        兑现，缺触发器若被幂等跳过就每次重开报 OperationalError 且永不自愈。
        正常路径造不出该态（DDL 同事务提交、崩溃即回滚），故从外部 DROP 造出。"""
        self.conn.execute("DROP TRIGGER gate_log_ins")
        self.conn.commit()
        self.conn.close()
        conn = ledger.open_rw(self.tmp / "eco.db")     # 重开：自愈点
        try:
            trig = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='trigger' "
                "AND name='gate_log_ins'").fetchone()
            self.assertIsNotNone(trig, "重开后触发器必须被补回")
            # 视图本体没被动过（不重建视图、不动其它账的触发器——最小修复面）
            self.assertEqual(conn.execute(
                "SELECT type FROM sqlite_master WHERE name='gate_log'").fetchone()[0],
                "view")
            # 自愈后写面恢复：直插旧表名照常路由进统一表
            conn.execute(
                "INSERT INTO gate_log(ts, fingerprint, action, target, note) "
                "VALUES (?, 'fp-heal', 'idle', 'idle', '心跳')", (paths.now(),))
            conn.commit()
            self.assertEqual(conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate='gate1' "
                "AND subject_id='idle'").fetchone()[0], 1)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
