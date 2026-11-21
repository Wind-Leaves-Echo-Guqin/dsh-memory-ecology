#!/usr/bin/env python3
"""哈希链审计账（M5-G3-1，上限表·⑯）· ledger_chain 专账与 verify_chain 验收。

验收口径（M5-G3-1 上一轮反馈：链验证任一 bit 翻转必红 + rebase 注记）：
  1. **凡 ledger_events 经 ledger.log 落账必入链**：五个落账助手 + 调用方自带
     chain 值的直调（handoff._land 同形）——每账行恰一链行、64 位 hex，
     账行与链行同事务同生同死；
  2. **任一 bit 翻转必红**：账行内容单 bit 翻转 / 链值翻转 / 账行被物理删除
     （孤儿链行）三形，verify_chain 一律 ok=False 且 broken_at 指到首个坏点；
  3. **rebase 注记**：未入链段（裸 SQL 直插、审计账丢失后的重生根）如实注记
     不计红——uncovered/uncovered_from/genesis 把覆盖起点说清楚，绝不假装
     在链上；无钥链可被重算的限制恒带 rebase_note；
  4. **fail-open 不炸账写**：无 ledger_chain 的连接上账行照常落（M5-G1 审计行
     同款纪律），缺口由 verify 注记现身，绝不静默；
  5. **范围**：遥测账（inject_event/hit）不入链——治理账本体才进链。

运行：python tests/test_ledger_chain.py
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

from memory_ecology import ledger  # noqa: E402

_HEX = set("0123456789abcdef")


def _links(conn):
    """链表全部行：(event_rowid, chain)，按链序。"""
    return conn.execute(
        "SELECT event_rowid, chain FROM ledger_chain ORDER BY event_rowid"
    ).fetchall()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-ledger-chain-"))
        self.conn = ledger.open_rw(self.tmp / "eco.db")

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestChainedWrites(Base):
    """凡 ledger_events 经 log 落账必入链。"""

    def test_every_helper_row_gets_one_chain_link(self):
        ledger.gate_log(self.conn, "ADD", "mem-01", "整合落账")
        ledger.quota_log(self.conn, "promote", "slug-x", "preview", "why")
        ledger.distill_log(self.conn, "promote", "mem-03", "mode=strong")
        ledger.review_log(self.conn, "demote", "mem-04", "超期未用")
        ledger.event(self.conn, "init")
        links = _links(self.conn)
        events = self.conn.execute(
            "SELECT rowid FROM ledger_events ORDER BY rowid").fetchall()
        # 每账行恰一链行，行号对齐、链值 64 位 hex。
        self.assertEqual([rid for rid, _ in links], [r[0] for r in events])
        for _rid, chain in links:
            self.assertEqual(len(chain), 64)
            self.assertTrue(set(chain) <= _HEX, chain)

    def test_explicit_chain_value_row_is_chained_too(self):
        # handoff._land 同形：调用方自带 chain 值（事件链指针）照常入链——
        # 防篡改链读回的是**落库行**（含那个指针），与 ledger_events.chain 列
        # 的指针语义同名异义、互不干扰（模块 docstring「哈希链审计账」）。
        ledger.log(self.conn, "ledger_events", {
            "ts": "2026-11-21T00:00:00", "gate": "sys", "action": "init",
            "target": "s1", "subject_id": "t1", "note": "", "evidence": "",
            "chain": "t1"})
        rid, chain = _links(self.conn)[0]
        self.assertEqual(rid, self.conn.execute(
            "SELECT rowid FROM ledger_events").fetchone()[0])
        self.assertEqual(len(chain), 64)

    def test_rowid_enters_the_hash(self):
        # 同秒同内容两行（paths.now 秒级记忆）链值不同——rowid 参与哈希：
        # 删行后 rowid 被复用也撞得上被删行的旧链值（必红，见 TestVerifyRed）。
        ledger.event(self.conn, "prune", "a")
        ledger.event(self.conn, "prune", "a")
        _r1, c1 = _links(self.conn)[0]
        _r2, c2 = _links(self.conn)[1]
        self.assertNotEqual(c1, c2)

    def test_chain_row_follows_transaction_rollback(self):
        # 账行与链行同事务同生同死（log 不 commit，链行随调用方事务）——
        # 回滚不留孤儿链行，无「账没了链还在」的崩溃窗口。
        self.conn.execute("BEGIN")
        ledger.gate_log(self.conn, "ADD", "mem-rb", "回滚")
        self.conn.rollback()
        self.assertEqual(_links(self.conn), [])
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM ledger_events").fetchone()[0], 0)

    def test_telemetry_tables_are_not_chained(self):
        # 范围钉死：遥测账不入链（模块 docstring「范围」——量级与造证价值
        # 不成比例，inject_event 每请求一行）。
        ledger.log(self.conn, "inject_event", {
            "ts": "2026-11-21T00:00:00", "session": "s", "source": "x",
            "form": "y", "items": 1, "chars": 2, "ids": "i", "tokens": 3})
        ledger.log(self.conn, "hit", {"ts": "2026-11-21T00:00:00",
                                      "id": "i", "kind": "k", "query": "q"})
        self.assertEqual(_links(self.conn), [])


class TestVerifyRed(Base):
    """任一 bit 翻转必红（三形）。"""

    def setUp(self):
        super().setUp()
        for i in range(4):
            ledger.gate_log(self.conn, "ADD", "mem-%02d" % i, "note-%d" % i)

    def test_content_bit_flip_is_red(self):
        # '1'(0x31)→'3'(0x33)：账行内容**单 bit** 翻转即红，broken_at 指到坏点。
        rid = self.conn.execute(
            "SELECT rowid FROM ledger_events WHERE note='note-1'").fetchone()[0]
        self.conn.execute(
            "UPDATE ledger_events SET note='note-3' WHERE rowid=?", (rid,))
        out = ledger.verify_chain(self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["broken_at"], rid)
        self.assertEqual(out["covered"], 4)
        self.assertEqual(out["broken"], 1)
        self.assertIn("改动", out["reason"])

    def test_chain_value_flip_is_red(self):
        rid, chain = _links(self.conn)[2]
        flipped = ("0" if chain[0] != "0" else "1") + chain[1:]
        self.conn.execute("UPDATE ledger_chain SET chain=? WHERE event_rowid=?",
                          (flipped, rid))
        out = ledger.verify_chain(self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["broken_at"], rid)

    def test_two_independent_flips_both_counted(self):
        # 多处翻红各自现身：逐环从存值续链独立核对，坏点不遮蔽后环。
        r1 = self.conn.execute("SELECT rowid FROM ledger_events "
                               "WHERE note='note-0'").fetchone()[0]
        r3 = self.conn.execute("SELECT rowid FROM ledger_events "
                               "WHERE note='note-3'").fetchone()[0]
        self.conn.execute("UPDATE ledger_events SET note='X0' WHERE rowid=?",
                          (r1,))
        self.conn.execute("UPDATE ledger_events SET note='X3' WHERE rowid=?",
                          (r3,))
        out = ledger.verify_chain(self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["broken"], 2)
        self.assertEqual(out["broken_at"], r1)

    def test_deleted_ledger_row_is_red(self):
        # append-only 账行被物理删除 → 孤儿链行必红（方向安全）。
        rid = self.conn.execute(
            "SELECT rowid FROM ledger_events WHERE note='note-2'").fetchone()[0]
        self.conn.execute("DELETE FROM ledger_events WHERE rowid=?", (rid,))
        out = ledger.verify_chain(self.conn)
        self.assertFalse(out["ok"])
        self.assertEqual(out["orphaned"], 1)
        self.assertEqual(out["broken_at"], rid)


class TestRebaseNotes(Base):
    """rebase 注记：未入链段如实现身，绝不假装在链上。"""

    def test_raw_sql_rows_are_uncovered_not_red(self):
        # migrate-ledger 同形：裸 SQL 直插绕过钩子 → uncovered 注记不计红，
        # 段外账行照常续链（写侧 prev=链上最后一环，与重算口径同源）。
        ledger.gate_log(self.conn, "ADD", "mem-01", "入链行")
        self.conn.execute(
            "INSERT INTO ledger_events(ts, gate, action, target, subject_id, "
            "note, evidence, chain) VALUES ('2026-11-21T00:00:00','gate1',"
            "'ADD','mem-raw','mem-raw','裸插行','','')")
        ledger.gate_log(self.conn, "ADD", "mem-02", "再入链行")
        out = ledger.verify_chain(self.conn)
        self.assertTrue(out["ok"])
        self.assertEqual(out["covered"], 2)
        self.assertEqual(out["uncovered"], 1)
        raw = self.conn.execute(
            "SELECT rowid FROM ledger_events WHERE note='裸插行'").fetchone()[0]
        self.assertEqual(out["uncovered_from"], raw)
        self.assertTrue(out["rebase_note"])

    def test_chain_table_loss_rebases_with_annotation(self):
        # 审计账丢失（意外/人为 DROP）：老账行全量 uncovered，新账行从空串
        # 重生根——open_rw 的 CREATE IF NOT EXISTS 补建链表，verify 把覆盖
        # 起点（uncovered_from/genesis/head）说清楚。
        ledger.gate_log(self.conn, "ADD", "mem-01", "a")
        ledger.gate_log(self.conn, "ADD", "mem-02", "b")
        self.conn.commit()
        self.conn.execute("DROP TABLE ledger_chain")
        self.conn.commit()
        self.conn.close()
        self.conn = ledger.open_rw(self.tmp / "eco.db")
        ledger.gate_log(self.conn, "ADD", "mem-03", "c")
        out = ledger.verify_chain(self.conn)
        self.assertTrue(out["ok"])
        self.assertEqual(out["covered"], 1)
        self.assertEqual(out["uncovered"], 2)
        first = self.conn.execute(
            "SELECT min(rowid) FROM ledger_events").fetchone()[0]
        self.assertEqual(out["uncovered_from"], first)
        self.assertEqual(out["genesis"], first + 2)
        self.assertEqual(out["head"], first + 2)

    def test_unreadable_ledger_is_fail_closed(self):
        # conn 不可用/账表不可读 → ok=False：不可验证不冒充验证通过
        # （与 last_event 的 health fail-open 口径不同向，docstring 有对表）。
        self.assertFalse(ledger.verify_chain(None)["ok"])
        bare = sqlite3.connect(":memory:")
        try:
            out = ledger.verify_chain(bare)
            self.assertFalse(out["ok"])
            self.assertIn("不可读", out["reason"])
        finally:
            bare.close()


class TestFailOpen(Base):
    """fail-open：审计面缺口不炸账写。"""

    def test_write_survives_without_chain_table(self):
        # 无 ledger_chain 的连接（test_handoff 同款手工建表形态）：账行照常
        # 落、不抛、无链行；verify 如实报 0 覆盖（注记形，非红）。
        bare = sqlite3.connect(":memory:")
        try:
            bare.execute("""CREATE TABLE ledger_events(
                ts TEXT NOT NULL, gate TEXT NOT NULL, action TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '', subject_id TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '',
                chain TEXT NOT NULL DEFAULT '')""")
            ledger.log(bare, "ledger_events", {
                "ts": "2026-11-21T00:00:00", "gate": "sys", "action": "init",
                "target": "", "subject_id": "", "note": "n", "evidence": "",
                "chain": ""})
            self.assertEqual(bare.execute(
                "SELECT count(*) FROM ledger_events").fetchone()[0], 1)
            out = ledger.verify_chain(bare)
            self.assertTrue(out["ok"])
            self.assertEqual((out["covered"], out["uncovered"]), (0, 1))
        finally:
            bare.close()


class TestCliChainVerify(unittest.TestCase):
    """M5-G3 接线批：`eco chain-verify` 运维出口（OPS_FACE）——「链验证必红」
    从库内原语走到运维消费点（评审必改 2026-11-21：grep 实证此前 src/tools/
    evals 零调用方）。机制单源 ledger.verify_chain，这里钉 CLI 出口形状。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-chain-cli-"))
        self.root_path = self.tmp / "root"
        import contextlib
        import io
        self._ctx = (contextlib, io)
        from memory_ecology import cli
        self.cli = cli
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.cli.main(
                ["--root", str(self.root_path), "init"]), 0)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _verify(self):
        from memory_ecology import root as rootmod
        rc = rootmod.Root(self.root_path).open()
        return self.cli._DISPATCH["chain-verify"](rc, None)

    def test_exit4_red_on_single_bit_flip(self):
        """链验证必红的运维面：init 自带一行 sys init 账（covered=1）ok=True →
        账行单 bit 翻转 → ok=False（exit 4 由 main 的 ok 映射）。"""
        out = self._verify()
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["covered"], 1, "init 的 sys init 账行已入链")
        conn = ledger.open_rw(self.root_path / "eco.db")
        try:
            ledger.gate_log(conn, "ADD", "mem-01", "入链行")
            conn.commit()
            rid = conn.execute(
                "SELECT min(rowid) FROM ledger_events").fetchone()[0]
        finally:
            conn.close()
        out2 = self._verify()
        self.assertTrue(out2["ok"], out2)
        self.assertEqual(out2["covered"], 2, "init 行 + ADD 行 %s" % out2)
        conn2 = ledger.open_rw(self.root_path / "eco.db")
        try:
            conn2.execute("UPDATE ledger_events SET note='X' WHERE rowid=?",
                          (rid,))
            conn2.commit()
        finally:
            conn2.close()
        out3 = self._verify()
        self.assertFalse(out3["ok"], out3)
        self.assertEqual(out3["broken_at"], rid, out3)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = self.cli.main(["--root", str(self.root_path), "chain-verify"])
        self.assertEqual(rc, 4, "链验证必红 → exit 4")

    def test_db_missing_reports_no_ledger_not_fake_pass(self):
        """库缺席（从未落账的根）：如实报 db-missing-no-ledger + 0 覆盖——
        不冒充「验证通过」也不误红（verify_chain 的 conn 不可用=ok False 是
        「账在而验不了」的口径，CLI 面分流）。"""
        (self.root_path / "eco.db").unlink()
        out = self._verify()
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["reason"], "db-missing-no-ledger", out)
        self.assertEqual(out["covered"], 0, out)


if __name__ == "__main__":
    unittest.main()
