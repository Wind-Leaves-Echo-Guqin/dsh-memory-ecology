#!/usr/bin/env python3
"""rel 双时态图（M2-G1-1，蓝图 §4③ / 上限表·③双时态轴 ④access 因子）契约测试。

验收口径（工作项 M2-G1-1 / 上一轮反馈原文）：
  1. **supersede/depose 等动作自动产边**：gates 的动作零改动、只落它本来就要
     落的账行，rel.ensure 一次性建进库文件的触发器在账行插入时自动产边——
     测试从动作到断言之间不出现任何手工建边调用。（注：`depose` 动作在本库
     不存在，grep 全仓零命中；取代链动作是 SUPERSEDE/RESTORE、重复印证是
     REFER——边界登记见 rel 模块 docstring。）
  2. **invalid_at 时点断言**：时点真值在 invalid_from 之前 / 当天起 / RESTORE
     之后三段给出不同答案；有效时间轴（valid_at/invalid_at）与记账时间轴
     （ts）分离可证；store.items_true_at 的条目面同判据。
  3. **rel 有账行的两类边全部可从账本重放重建**：清账源两类边 → replay → 与
     触发器增量态逐位一致（fingerprint 相等）；触发器缺席期写的账行（先动作
     后 ensure）replay 后与先 ensure 的库结构一致；账行解析不了的不猜、如实
     跳过计数；手工三类边（rel.record 落，无账行）replay 原位保留不抹。

运行：python tests/test_rel_bi_temporal.py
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

from memory_ecology import gates, ledger, paths, rel, store  # noqa: E402
from memory_ecology import root as rootmod                   # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-rel-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def entry(self, name: str, body: str) -> None:
        """写一条 detail（supersede/restore 的操作对象；fm.id=文件名同口径）。"""
        self.root.write_item(name, {"id": name, "type": "semantic",
                                    "status": "active", "fate": "retained",
                                    "scope": "global", "created": paths.today()},
                             body)

    def attach(self) -> None:
        """一次性接入（触发器随库文件持久——生产里这一步挂在常驻接线点）。"""
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            conn.commit()
        finally:
            conn.close()

    def gate_log_refer(self, ident: str, session: str) -> None:
        """落一条 REFER 账行——与门① dup 分支同一落账调用（gates.py:140-141
        ledger.gate_log(conn, "REFER", …, "重复印证 session=%s")），本测试用它
        代表该动作的账行写入（真动作路径要整套 deposit+integrate，机制等价）。"""
        conn = self.root.connect()
        try:
            ledger.gate_log(conn, "REFER", ident, "重复印证 session=%s" % session)
            conn.commit()
        finally:
            conn.close()


class TestSchemaAndEnsure(Base):
    def test_ensure_idempotent_and_triggers_registered(self):
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            self.assertTrue(rel.ensure(conn))   # 幂等：重跑不抛不改
            names = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' "
                "AND name LIKE 'rel_%'")}
            self.assertEqual(names, {"rel_gate1_supersede_ins",
                                     "rel_gate1_restore_ins",
                                     "rel_gate1_refer_ins"})
            cols = [r[1] for r in conn.execute("PRAGMA table_info(rel)")]
            self.assertEqual(cols, ["kind", "src", "dst", "ts",
                                    "valid_at", "invalid_at", "evidence"])
        finally:
            conn.close()

    def test_record_unknown_kind_rejected_before_db(self):
        """五边枚举是唯一事实源（Python 侧校验，见 rel docstring 3 的 CHECK
        世代教训）；kind 不在枚举 → ValueError，库零行。"""
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            with self.assertRaises(ValueError):
                rel.record(conn, "likes", "a", "b")
            with self.assertRaises(ValueError):
                rel.record(conn, "derived_from", "a", "")
            self.assertEqual(rel.count(conn), 0)
        finally:
            conn.close()

    def test_record_three_manual_kinds_and_idempotent(self):
        """触发器字面量之外的三类边（derived_from/merged_into/contradicts）
        走 record() 原语；同 (kind,src,dst,ts) 重入幂等。"""
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            rel.record(conn, "derived_from", "n2", "n1", evidence="演化")
            rel.record(conn, "merged_into", "old", "new", evidence="合并")
            rel.record(conn, "contradicts", "n1", "n2", evidence="矛盾")
            rel.record(conn, "derived_from", "n2", "n1", evidence="演化")
            self.assertEqual(rel.count(conn), 3)
        finally:
            conn.close()

    def test_record_rejects_ledger_backed_kinds(self):
        """有账行的两类边（superseded_by/corroborates）不许手工落（2026-11-16
        评审 correctness/robustness 双探针复现：手工落边后 replay 的 DELETE
        把它清掉且无账行可重建、静默丢失）——record 直接 ValueError
        （fail-closed），这两类边只能经动作账行产边。"""
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            with self.assertRaises(ValueError):
                rel.record(conn, "superseded_by", "a", "b")
            with self.assertRaises(ValueError):
                rel.record(conn, "corroborates", "a", "s-1")
            self.assertEqual(rel.count(conn), 0, "拒收路径不得留半条边")
        finally:
            conn.close()


class TestAutoEdges(Base):
    """验收 1：真动作 → 自动产边（动作到断言之间零手工建边调用）。"""

    def test_supersede_produces_edge_automatically(self):
        self.entry("a", "旧事实：默认端口是 8080")
        self.entry("b", "新事实：默认端口改成 9090")
        self.attach()
        r = gates.supersede(self.root, "a", "b", "端口变更", invalid_from="2026-11-01")
        self.assertTrue(r["ok"], r)
        conn = self.root.connect_ro()
        try:
            rows = conn.execute("SELECT kind, src, dst, ts, valid_at, invalid_at, "
                                "evidence FROM rel").fetchall()
            ts = conn.execute("SELECT ts FROM ledger_events "
                              "WHERE action='SUPERSEDE'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(len(rows), 1, rows)
        kind, src, dst, ets, va, ia, ev = rows[0]
        self.assertEqual((kind, src, dst), ("superseded_by", "a", "b"))
        self.assertEqual(va, "2026-11-01")          # 有效时间 = invalid_from
        self.assertEqual(ia, "")                    # 尚未失效
        self.assertEqual(ets, ts)                   # 记账时间 = 账行 ts（两轴分离）
        self.assertEqual(ev, "by=b reason=端口变更 invalid_from=2026-11-01")

    def test_supersede_default_invalid_from_is_recorded_day(self):
        """缺省 invalid_from = 记账当天（gates 既有口径），defaulted 可溯源。"""
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "")["ok"])
        conn = self.root.connect_ro()
        try:
            va, ev = conn.execute("SELECT valid_at, evidence FROM rel").fetchone()
        finally:
            conn.close()
        self.assertEqual(va, paths.today())
        self.assertTrue(ev.endswith(" (defaulted)"), ev)

    def test_restore_sets_invalid_at_on_the_edge(self):
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        self.assertTrue(gates.restore_superseded(self.root, "a")["ok"])
        conn = self.root.connect_ro()
        try:
            ia = conn.execute("SELECT invalid_at FROM rel").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(ia, paths.today())

    def test_supersede_reason_marker_stripped(self):
        """reason 里带 'invalid_from=' 标记串 → gates 边界收口剥掉（2026-11-16
        评审：解析取标记串首次出现，reason 带标记串曾取错 valid_at）。"""
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b",
                                        "记于 invalid_from=1999-01-01",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect_ro()
        try:
            va, ev = conn.execute("SELECT valid_at, evidence FROM rel").fetchone()
            fm, _ = store.parse_frontmatter(
                paths.read_text(self.root.detail / "a.md"))
        finally:
            conn.close()
        self.assertEqual(va, "2026-11-01", "valid_at 被 reason 里的标记串劫持")
        self.assertNotIn("invalid_from=1999", ev, "标记串没从 reason 里剥掉")
        self.assertEqual(fm["invalid_from"], "2026-11-01")

    def test_supersede_invalid_from_injection_rejected(self):
        """invalid_from 带 \n → 显式拒绝、零写入（2026-11-16 评审：reason 过了
        one_line 而 inv 没过——"2026-01-01\nscope: global" 落盘双 scope 行、
        后键覆盖前键，圈内条目被越权放宽成 global）。"""
        self.root.write_item("a", {"id": "a", "type": "semantic",
                                   "status": "active", "fate": "retained",
                                   "scope": "team-a", "created": paths.today()},
                             "圈内事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        r = gates.supersede(self.root, "a", "b", "正常原因",
                            invalid_from="2026-01-01\nscope: global")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "bad-invalid-from")
        fm, _ = store.parse_frontmatter(paths.read_text(self.root.detail / "a.md"))
        self.assertEqual(fm["scope"], "team-a", "scope 被注入键覆盖放宽")
        self.assertNotIn("invalid_from", fm)
        self.assertEqual(fm["fate"], "retained", "拒绝路径不得有半截写入")

    def test_refer_produces_corroborates_edge(self):
        self.entry("a", "被反复印证的事实")
        self.attach()
        self.gate_log_refer("a", "s-7")
        conn = self.root.connect_ro()
        try:
            rows = conn.execute("SELECT src, dst, valid_at, invalid_at FROM rel "
                                "WHERE kind='corroborates'").fetchall()
        finally:
            conn.close()
        self.assertEqual([tuple(r) for r in rows], [("a", "s-7", paths.today(), "")])

    def test_edges_produced_by_bare_sql_writer(self):
        """触发器随库文件持久：不 import 本模块的裸 SQL 写方（旧版代码/其它
        进程）落 SUPERSEDE 账行同样自动产边——寄生是库级机制，不是进程约定。"""
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        raw = sqlite3.connect(str(self.root.db))
        try:
            raw.execute("INSERT INTO ledger_events(ts, gate, action, target, "
                        "subject_id, note) VALUES (?, 'gate1', 'SUPERSEDE', "
                        "'a', 'a', 'by=b reason=裸SQL invalid_from=2026-11-01')",
                        (paths.now(),))
            raw.commit()
        finally:
            raw.close()
        conn = self.root.connect_ro()
        try:
            rows = conn.execute("SELECT dst, valid_at FROM rel").fetchall()
        finally:
            conn.close()
        self.assertEqual([tuple(r) for r in rows], [("b", "2026-11-01")])


class TestPointInTime(Base):
    """验收 2：invalid_at 时点断言（三段答案 + 两轴分离 + 条目面）。"""

    def test_truth_flips_across_invalid_from_and_restore(self):
        self.entry("a", "旧事实：默认端口是 8080")
        self.entry("b", "新事实：默认端口改成 9090")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect_ro()
        try:
            self.assertTrue(rel.true_at(conn, "a", "2026-10-31"))    # 失效前成立
            self.assertFalse(rel.true_at(conn, "a", "2026-11-01"))   # 当天起算失效
            self.assertFalse(rel.true_at(conn, "a", "2026-11-15"))
            self.assertTrue(rel.true_at(conn, "b", "2026-11-15"))    # 取代者成立
        finally:
            conn.close()
        self.assertTrue(gates.restore_superseded(self.root, "a")["ok"])
        conn = self.root.connect_ro()
        try:
            # 窗口内（invalid_at 之前）在有效时间轴上仍不成立；回滚日之后恢复
            self.assertFalse(rel.true_at(conn, "a", "2026-11-15"))
            self.assertTrue(rel.true_at(conn, "a", paths.today()))
        finally:
            conn.close()

    def test_transaction_time_axis_is_separate(self):
        """"端口上周就换了，今天才记"：ts（记账）≠ valid_at（有效）共存于一行。"""
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect_ro()
        try:
            ts, va = conn.execute("SELECT ts, valid_at FROM rel").fetchone()
        finally:
            conn.close()
        self.assertNotEqual(ts[:10], va)
        self.assertEqual(ts[:10], paths.today())

    def test_items_true_at_filters_item_universe(self):
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect_ro()
        try:
            items = self.root.items()
            in_window = {i["name"] for i in store.items_true_at(items, conn, "2026-11-10")}
            before = {i["name"] for i in store.items_true_at(items, conn, "2026-10-31")}
        finally:
            conn.close()
        self.assertNotIn("a", in_window)
        self.assertIn("b", in_window)
        self.assertIn("a", before)
        # fail-open：无连接 → 宇宙原样
        self.assertEqual(len(store.items_true_at(items, None, "2026-11-10")),
                         len(items))

    def test_items_true_at_id_name_dual_query(self):
        """fm.id ≠ 文件名（2026-11-16 评审 correctness #1）：supersede 落边的
        src 是**文件名**（gates.supersede 的 gate_log target=old["name"]），
        条目面单查 fm.id 时边查不到——被取代条目曾留在时点真值宇宙（同连接
        rel.true_at('a')→False 而 ('id-A')→True）。条目面 id/name 双查钉住。"""
        self.root.write_item("a", {"id": "id-A", "type": "semantic",
                                   "status": "active", "fate": "retained",
                                   "scope": "global",
                                   "created": paths.today()}, "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect_ro()
        try:
            # 事实源在边里：src=文件名，与 fm.id 无关
            src = conn.execute(
                "SELECT src FROM rel WHERE kind='superseded_by'").fetchone()[0]
            self.assertEqual(src, "a")
            in_window = {i["name"] for i in store.items_true_at(
                self.root.items(), conn, "2026-11-10")}
        finally:
            conn.close()
        self.assertNotIn("a", in_window, "fm.id≠文件名时被取代条目留在宇宙")
        self.assertIn("b", in_window)


class TestReplayRebuild(Base):
    """验收 3：rel 有账行的两类边全部可从账本重放重建；手工边原位保留。"""

    def _actions(self, root) -> None:
        """一段确定性动作序列（取代 / 回滚 / 缺省取代 / 重复印证）。"""
        self.assertTrue(gates.supersede(root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        self.assertTrue(gates.restore_superseded(root, "a")["ok"])
        self.assertTrue(gates.supersede(root, "c", "d", "")["ok"])
        conn = root.connect()
        try:
            ledger.gate_log(conn, "REFER", "b", "重复印证 session=s-7")
            conn.commit()
        finally:
            conn.close()

    def _shape(self, conn) -> list:
        return sorted(conn.execute("SELECT kind, src, dst, valid_at, invalid_at "
                                   "FROM rel").fetchall())

    def test_delete_replay_rebuilds_identically(self):
        for name, body in (("a", "事实 A"), ("b", "事实 B"),
                           ("c", "事实 C"), ("d", "事实 D")):
            self.entry(name, body)
        self.attach()
        self._actions(self.root)
        conn = self.root.connect()
        try:
            fp1 = rel.fingerprint(conn)
            self.assertTrue(fp1)
            conn.execute("DELETE FROM rel")
            out = rel.replay(conn)
            self.assertEqual(rel.fingerprint(conn), fp1)
            self.assertGreaterEqual(out["superseded_by"], 2)
            self.assertGreaterEqual(out["corroborates"], 1)
            self.assertGreaterEqual(out["restores"], 1)
            out2 = rel.replay(conn)   # 幂等：重放两遍结果一致
            self.assertEqual(rel.fingerprint(conn), fp1)
            self.assertEqual(out2["edges"], out["edges"])
        finally:
            conn.close()

    def test_catchup_without_triggers_matches_trigger_db(self):
        """先动作后 ensure 的库（触发器缺席期写的账行）replay 后，与先 ensure
        的库（触发器增量产边）结构逐位一致——触发器是快路径、replay 是对账。"""
        for name, body in (("a", "事实 A"), ("b", "事实 B"),
                           ("c", "事实 C"), ("d", "事实 D")):
            self.entry(name, body)
        self.attach()
        self._actions(self.root)
        conn = self.root.connect()
        try:
            shape_a = self._shape(conn)
        finally:
            conn.close()

        tmp2 = Path(tempfile.mkdtemp(prefix="eco-rel-b-"))
        try:
            root2 = rootmod.init_root(tmp2 / "root")
            for name, body in (("a", "事实 A"), ("b", "事实 B"),
                               ("c", "事实 C"), ("d", "事实 D")):
                root2.write_item(name, {"id": name, "type": "semantic",
                                        "status": "active", "fate": "retained",
                                        "scope": "global",
                                        "created": paths.today()}, body)
            self._actions(root2)   # 无触发器：动作只落账行，零产边
            conn = root2.connect()
            try:
                self.assertEqual(rel.count(conn), 0)   # 接入前图是空的
                out = rel.replay(conn)                 # 一次性接入 + 存量补齐
                self.assertGreater(out["edges"], 0)
                self.assertEqual(self._shape(conn), shape_a)
            finally:
                conn.close()
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)

    def test_backfilled_ts_restore_replays_like_triggers(self):
        """倒填 ts 的账行（2026-11-16 评审 robustness #2）：RESTORE 补历史账
        ——插入序在后、ts 序在前。按 ts 排会把重放序倒过来、RESTORE 重放到
        SUPERSEDE 之前 UPDATE 扑空（invalid_at 回落 ''、fingerprint 与触发器
        增量态分叉、restores=0）。处理序 = 纯 rowid（插入序 = 触发器演化序），
        倒填后重放与触发器增量态逐位一致。"""
        self.entry("a", "旧事实 A")
        self.entry("b", "新事实 B")
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更",
                                        invalid_from="2026-11-01")["ok"])
        conn = self.root.connect()
        try:
            conn.execute("INSERT INTO ledger_events(ts, gate, action, target, "
                         "subject_id, note) VALUES (?, 'gate1', 'RESTORE', "
                         "'a', 'a', '回滚（补历史账，ts 倒填）')",
                         ("2026-11-02T09:00:00",))
            conn.commit()
            fp1 = rel.fingerprint(conn)   # 触发器增量态（插入时 new.ts 已倒填）
            out = rel.replay(conn)
            self.assertEqual(rel.fingerprint(conn), fp1,
                             "倒填 ts 的 RESTORE：重放 ≠ 触发器增量态")
            self.assertEqual(out["restores"], 1, "倒填 ts 的 RESTORE 重放扑空")
            ia = conn.execute("SELECT invalid_at FROM rel").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(ia, "2026-11-02")

    def test_malformed_rows_skipped_not_guessed(self):
        self.entry("a", "事实 A")
        self.attach()
        conn = self.root.connect()
        try:
            conn.execute("INSERT INTO ledger_events(ts, gate, action, target, "
                         "subject_id, note) VALUES (?, 'gate1', 'SUPERSEDE', "
                         "'x', 'x', '不是 by= 开头的账行')", (paths.now(),))
            conn.commit()
            out = rel.replay(conn)
            self.assertEqual(out["skipped"], 1)
            self.assertEqual(rel.count(conn), 0)
        finally:
            conn.close()

    def test_replay_error_contract_symmetric(self):
        """错误契约全段对称（2026-11-16 评审 robustness）：开头 SELECT 曾吞错
        返回全零 dict、写侧 DELETE/BEGIN 却原样 raise——统一为 sqlite3.Error
        向上抛（fts_index.rebuild 同契约：静默 no-op = 假绿）。conn=None 仍
        返回全零 dict（显式无连接，见 test_read_apis_never_raise）。"""
        bare = sqlite3.connect(":memory:")   # 无 ledger_events → SELECT 失败
        try:
            with self.assertRaises(sqlite3.Error):
                rel.replay(bare)
        finally:
            bare.close()
        ro = sqlite3.connect("file:%s?mode=ro" % Path(self.root.db).as_posix(),
                             uri=True)   # 读得动、写不动 → 写侧失败上抛
        try:
            with self.assertRaises(sqlite3.Error):
                rel.replay(ro)
        finally:
            ro.close()

    def test_empty_ledger_replays_to_zero(self):
        out = rel.replay(self.root.connect())
        self.assertEqual((out["edges"], out["superseded_by"],
                          out["corroborates"], out["restores"], out["skipped"]),
                         (0, 0, 0, 0, 0))

    def test_replay_preserves_manual_edges(self):
        """手工边（derived_from 等三类，rel.record 落）无账行可重放 → replay
        原位保留，绝不 DELETE 全表清掉（2026-11-16 评审：record 1 条
        derived_from 后 replay 曾 1→0，手工边永久丢失）。"""
        for name, body in (("a", "事实 A"), ("b", "事实 B")):
            self.entry(name, body)
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "端口变更")["ok"])
        conn = self.root.connect()
        try:
            self.assertTrue(rel.record(conn, "derived_from", "b", "a",
                                       evidence="演化"))
            conn.commit()
            out = rel.replay(conn)   # 账源两类边照常重放
            self.assertGreaterEqual(out["superseded_by"], 1)
            rows = [tuple(r) for r in conn.execute(
                "SELECT kind, src, dst FROM rel WHERE kind='derived_from'")]
            self.assertEqual(rows, [("derived_from", "b", "a")],
                             "手工边被 replay 抹掉——非账源边必须原位保留")
            self.assertEqual(rel.count(conn), 2)
        finally:
            conn.close()

    def test_record_reports_lost_write(self):
        """record 的失败必须上浮（2026-11-16 评审：conn 不可用时静默 return，
        通过校验的好边无声丢失）：conn=None → False；落成 → True。"""
        self.assertEqual(rel.record(None, "derived_from", "a", "b"), False)
        conn = self.root.connect()
        try:
            self.assertTrue(rel.ensure(conn))
            self.assertTrue(rel.record(conn, "derived_from", "a", "b"))
            self.assertEqual(rel.count(conn), 1)
        finally:
            conn.close()


class TestTraceAndAccess(Base):
    def test_trace_up_down(self):
        for name, body in (("a", "事实 A"), ("b", "事实 B"), ("c", "事实 C")):
            self.entry(name, body)
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "r1")["ok"])
        self.assertTrue(gates.supersede(self.root, "b", "c", "r2")["ok"])
        conn = self.root.connect_ro()
        try:
            t = rel.trace(conn, "b")
            self.assertEqual([e["other"] for e in t["up"]], ["a"])    # 谁指向 b
            self.assertEqual([e["other"] for e in t["down"]], ["c"])  # b 指向谁
            self.assertEqual(rel.trace(conn, "a")["up"], [])
        finally:
            conn.close()

    def test_trace_limit_zero_and_negative_return_empty(self):
        """limit 收口与 graphsearch._clip 同语义（2026-11-30 评审：trace 侧
        max(1, int(limit)) 曾把 0=调用方明说要空钳成 1 条静默变形）——≤0 →
        空账、正数 = 前 limit 条。"""
        for name, body in (("a", "事实 A"), ("b", "事实 B"), ("c", "事实 C")):
            self.entry(name, body)
        self.attach()
        self.assertTrue(gates.supersede(self.root, "a", "b", "r1")["ok"])
        self.assertTrue(gates.supersede(self.root, "b", "c", "r2")["ok"])
        conn = self.root.connect_ro()
        try:
            empty = {"up": [], "down": []}
            self.assertEqual(rel.trace(conn, "b", limit=0), empty)
            self.assertEqual(rel.trace(conn, "b", limit=-3), empty)
            # 坏 limit 不裸抛（二轮评审 2026-11-30：int() 曾在 try 外，
            # 编程面 ValueError 穿透「绝不抛」措辞）——空账
            self.assertEqual(rel.trace(conn, "b", limit="x"), empty)
            self.assertEqual(rel.trace(conn, "b", limit=None), empty)
            full = rel.trace(conn, "b")                      # 缺省 200=全量
            self.assertEqual(sum(len(v) for v in full.values()), 2)
            clipped = rel.trace(conn, "b", limit=1)
            self.assertEqual(sum(len(v) for v in clipped.values()), 1)
            # 两账行同秒落账、ORDER BY ts 并列按插入序（rowid）破——先落账的
            # a→b 边在最前，limit=1 截取的正是它（前截不是后截）。
            self.assertEqual(clipped["up"] + clipped["down"], full["up"][:1])
        finally:
            conn.close()

    def test_access_counts_write_side(self):
        """④ access 因子的写入面：一条 REFER 账行 = 一次写入面 access。"""
        self.entry("a", "被反复印证的事实")
        self.entry("b", "无关事实")
        self.attach()
        self.gate_log_refer("a", "s-1")
        self.gate_log_refer("a", "s-2")
        conn = self.root.connect_ro()
        try:
            self.assertEqual(rel.access(conn), {"a": 2})
        finally:
            conn.close()


class TestFailOpen(Base):
    def test_read_apis_never_raise(self):
        conn = sqlite3.connect(":memory:")   # 无 rel 无 ledger_events 的裸库
        try:
            self.assertTrue(rel.true_at(conn, "x", "2026-11-16"))
            self.assertEqual(rel.access(conn), {})
            self.assertEqual(rel.trace(conn, "x"), {"up": [], "down": []})
            self.assertEqual(rel.count(conn), 0)
            self.assertEqual(rel.fingerprint(conn), "")
        finally:
            conn.close()
        self.assertTrue(rel.true_at(None, "x", "2026-11-16"))
        self.assertEqual(rel.access(None), {})
        self.assertEqual(rel.count(None), 0)
        self.assertEqual(rel.fingerprint(None), "")
        self.assertEqual(rel.replay(None),
                         {"edges": 0, "superseded_by": 0, "corroborates": 0,
                          "restores": 0, "skipped": 0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
