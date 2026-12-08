#!/usr/bin/env python3
"""collector.eco_logs 对账锚契约（M8-G3 组修必改 2026-11-26）。

背景：审计链视图（gui-v3 AuditChain.tsx）的「行数对账不平必红」在
rows[:limit] 截尾下发下恒假（shown 恒 ≤ 全量 count）——collector 补发
earliest（逐账 SQL min(ts) 直查，独立于 select 全列）+ window（展示窗
limit/截尾前 total）两枚锚，视图在窗口装得下全量时验「窗口内最早链环
ts == SQL min(ts)」，丢行必红。本文件钉锚字段的下发契约本身：字段在场/
取值同 SQL 直查（含空账→空串）、window.total 是截尾前全量、缺表 fail-open
（counts 0 / earliest 空串，不炸 overview）；另有 db-up/读失败必红通道
（评审必改 2026-11-26，对齐 D 仓 metrics.py eco_ledger_up=0）：
db_up=False（打不开/被锁）或 read_err 非空（损坏/被锁超时）时读失败不得与
「账本为空」同形——消费方 AuditChain.tsx 画红。

隔离：全部跑在 tempfile 沙盒根上（collector.set_root），绝不触生产根。
运行：python tests/test_gui_logs_anchor.py
"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GUI = REPO / "integrations" / "gui"
sys.path.insert(0, str(GUI))

import collector  # noqa: E402

_TABLES = (
    "create table gate_log (ts text, action text, target text, note text)",
    "create table quota_log (ts text, action text, slug text, l1_preview text, reason text)",
    "create table distill_log (ts text, action text, target text, note text)",
    "create table review_log (ts text, action text, slug text, reason text)",
)


class TestEcoLogsAnchor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="eco-guianchor-")
        self.root = Path(self._tmp.name)
        collector.set_root(str(self.root))
        con = sqlite3.connect(self.root / "eco.db")
        for ddl in _TABLES:
            con.execute(ddl)
        con.executemany("insert into gate_log values (?,?,?,?)", [
            ("2026-11-25T10:00:00", "ADD", "a", ""),
            ("2026-11-23T10:00:00", "EXTRUDE", "b", ""),
        ])
        con.execute("insert into quota_log values (?,?,?,?,?)",
                    ("2026-11-24T10:00:00", "promote", "s", "", ""))
        con.commit()
        con.close()

    def tearDown(self):
        collector.set_root(None)
        self._tmp.cleanup()

    def test_anchor_fields_present_and_match_sql(self):
        """earliest 逐账等于同库 SQL min(ts) 直查（空账→空串）；window=全量；
        db 通畅时 db_up=True / read_err 空（健康库不触发必红通道）。"""
        out = collector.eco_logs(limit=300)
        self.assertEqual(out["counts"], {"gate_log": 2, "quota_log": 1,
                                         "distill_log": 0, "review_log": 0})
        self.assertIs(out["db_up"], True)
        self.assertEqual(out["read_err"], "")
        con = sqlite3.connect(self.root / "eco.db")
        try:
            for t in out["counts"]:
                exp = con.execute(f"select min(ts) from {t}").fetchone()[0] or ""
                self.assertEqual(out["earliest"][t], exp, t)
        finally:
            con.close()
        self.assertEqual(out["window"], {"limit": 300, "total": 3})

    def test_window_total_is_pre_truncation(self):
        """window.total 数的是截尾前全量（视图判「窗口装得下全量」的依据），
        rows 才是截到 limit 的展示窗。"""
        out = collector.eco_logs(limit=2)
        self.assertEqual(len(out["rows"]), 2)
        self.assertEqual(out["window"], {"limit": 2, "total": 3})

    def test_missing_tables_fail_open(self):
        """四账未建（O7 建库前/坏库降级的常态）：counts 0、earliest 空串、
        window 归零——不炸 overview，锚字段缺席让视图自跳过。
        库本身可读（db_up=True、read_err 空）：缺表是「还没建账」不是读失败，
        不进必红通道；会话内也没见过账（影子空）——vanished 不开火（删整表
        判据不得把「还没建账」误伤成红）。"""
        (self.root / "eco.db").unlink()
        con = sqlite3.connect(self.root / "eco.db")
        con.execute("create table other (x text)")  # 非四账的库形态
        con.commit()
        con.close()
        out = collector.eco_logs(limit=50)
        self.assertEqual(set(out["counts"].values()), {0})
        self.assertEqual(set(out["earliest"].values()), {""})
        self.assertEqual(out["window"], {"limit": 50, "total": 0})
        self.assertIs(out["db_up"], True)
        self.assertEqual(out["read_err"], "")
        self.assertNotIn("vanished", out, out)

    def test_vanished_table_flagged_after_seen(self):
        """删整表盲区（M8-G3 第3轮评审必改 2026-12-02）：DROP 一张账表与
        「O7 还没建账」单次响应同形（counts 0/earliest 空/read_err 空），缺表
        fail-open 拦不住——会话内曾 count>0 而今归零 = vanished 留账。
        高水位不回落：归零后每轮持续在账（一次轮询吞不掉红）。"""
        first = collector.eco_logs(limit=50)
        self.assertNotIn("vanished", first, first)   # 首轮只见账：无判据可开火
        con = sqlite3.connect(self.root / "eco.db")
        con.execute("drop table gate_log")
        con.commit()
        con.close()
        second = collector.eco_logs(limit=50)
        self.assertEqual(second["vanished"], ["gate_log"], second)
        self.assertIs(second["db_up"], True)     # 库本身通着：红因是表没了
        self.assertEqual(second["read_err"], "")   # 缺表仍 fail-open 不算读失败
        third = collector.eco_logs(limit=50)
        self.assertEqual(third["vanished"], ["gate_log"], third)   # 不被吞

    def test_anchor_reads_share_one_snapshot(self):
        """瞬窗假红钉（M8-G3 第3轮评审必改 2026-12-02）：count→select 全列→
        min(ts) 三段读非原子时，写入方在段间首次入账 → earliest 见新、rows
        见旧（视图「∅ ≠ ts」假红）。修复=三段共享同一读快照（begin…rollback）；
        锁纪律本身是快照语义的实现机制——写者被挡在快照外（未提交即随连接
        收回）。本测用只读连接代理在 min(ts) 直查前让写者首行入账，确定性
        复现旧竞态原形；不变量：earliest 非空 ⟹ 该 ts 的行在 rows 里
        （total≤limit，视图据此逐账对锚）。"""
        real_ro_db = collector._ro_db
        db_path = self.root / "eco.db"

        class _RaceOnce:
            """只读连接代理：首次 min(ts) 直查前让写者首行入账——修复后写者
            commit 被读快照的锁挡到超时（异常就地吞掉：写不进去=快照把
            两段读锁成一体，正是要验的语义）。"""

            def __init__(self, con, db: Path):
                self._con = con
                self._db = db
                self._fired = False

            def execute(self, sql, *args):
                if not self._fired and sql.lstrip().startswith("select min(ts)"):
                    self._fired = True
                    try:
                        w = sqlite3.connect(self._db, timeout=0.5)
                        try:
                            w.execute("insert into gate_log values (?,?,?,?)",
                                      ("2026-11-20T10:00:00", "ADD", "late", ""))
                            w.commit()
                        finally:
                            w.close()
                    except sqlite3.Error:
                        pass   # 写者被快照挡在门外（修复后的预期形态）
                return self._con.execute(sql, *args)

            def close(self):
                return self._con.close()

        collector._ro_db = lambda p: _RaceOnce(real_ro_db(p), p)
        try:
            out = collector.eco_logs(limit=300)
        finally:
            collector._ro_db = real_ro_db
        self.assertEqual(out["read_err"], "", out)   # 写者竞争不得落成读失败
        present = {r["ts"] for r in out["rows"]}
        for t, ts in out["earliest"].items():
            if ts:
                self.assertIn(ts, present, (t, ts, sorted(present)))

    def test_db_missing_is_db_down_red(self):
        """db-down 必红：eco.db 不存在（打不开）→ db_up=False——对账视图不得
        把「读不到」渲染成「还没有账本行」的正常空态。"""
        (self.root / "eco.db").unlink()
        out = collector.eco_logs(limit=50)
        self.assertIs(out["db_up"], False)
        self.assertEqual(out["rows"], [])
        self.assertEqual(out["counts"], {})

    def test_corrupt_db_is_read_fail_red(self):
        """损坏必红：非 SQLite 文件 → 建连后读失败（DatabaseError）→ read_err
        如实回显，db_up 与 read_err 至少一处红——不许 fail-open 成空账。"""
        (self.root / "eco.db").write_bytes(b"definitely not a sqlite database" * 4)
        out = collector.eco_logs(limit=50)
        self.assertTrue(out["db_up"] is False or out["read_err"] != "",
                        "损坏库既未报 db_up=False 也无 read_err——读失败长得像空账")


if __name__ == "__main__":
    unittest.main(verbosity=1)
