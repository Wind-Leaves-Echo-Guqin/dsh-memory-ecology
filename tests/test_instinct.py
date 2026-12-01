#!/usr/bin/env python3
"""instinct 习惯置信度学习（M7-G2-2，蓝图㊷）机制契约测试。

评审必改（2026-11-23 第2轮，S_eff=88）落钉——instinct 是三件中唯一无
tests/ 钉的（test_persona/test_poignancy 已随上批 GROUPS 入全量门）：id
形状闸（_write_instinct :912-916 写面 / _load_all :943-945 读面）此前只有
正向路径被 evals/instinct.py 间接覆盖，『伪造 id: ../../x 合法 schema 文件
拒写/拦载』的负面探针零覆盖。判据面（Δ≥+15pp/ECE<0.1/日落 e2e）归
evals/instinct 套件（run_tests eval-instinct 组），本文件钉机制层治理与
本轮口径修复。

钉面：
  1. id 形状闸负面探针：伪造 'id: ../../x' 的合法 schema 文件——写面
     拒（ValueError，零落盘）、读面拦（damaged id-malformed，不进 entries
     ——review/update/sunset 的写面带不出 .eco/instincts/）。
  2. miss 信号时间戳口径（本轮必改②）：miss 与 adopt/reject 统一为注入
     锚点（曾用 window_end——calibrate 按 ts>=cutoff 分桶时锚在 cutoff 前
     一窗口内的会话其 miss 跨界进后账、同会话 adopt/reject 留前账，污染
     「两段独立」且方向恰利于降级判定）；幂等重放零新行。
  3. 两臂对零事件会话同形（本轮必改③）：observe 静默会话带 anchor 记
     miss（与 associate 空事件流照记对称）；anchor 缺席如实零记账（没有
     锚就没有窗口，不猜）。
  4. session_start 读面 statement 单行化（本轮必改④）：写面 put 的
     store.one_line 是写面防线≠读面防线（H2 同族）——多行 statement 不得
     折行进 '- [%.3f] %s' 拼接、伪造行必须进预算 chars 账。

运行：python tests/test_instinct.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import instinct, ledger, paths, store  # noqa: E402
from memory_ecology import root as rootmod                 # noqa: E402

T0 = datetime(2026, 11, 1, 12, 0, 0)
T0_ISO = "2026-11-01T12:00:00"
CLOSE_ISO = "2026-11-01T12:16:00"     # 锚+960s > 窗口尾（+900s）——已收口


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-instinct-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()
        self.assertTrue(instinct.ensure(self.conn))

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _put(self, statement: str = "提交前必须先跑全量测试",
             expect: str = "run-tests") -> str:
        r = instinct.put(self.root, statement, trigger="提交",
                         expect=expect, forbid="skip-tests", source="test")
        self.assertTrue(r["ok"], r)
        return r["id"]

    def _inject_event(self, sid: str, iid: str, ts: str) -> None:
        ledger.log(self.conn, "inject_event", {
            "ts": ts, "session": sid, "source": "session-start",
            "form": "instinct", "items": 1,
            "chars": len("提交前必须先跑全量测试") + 12,
            "ids": iid, "tokens": 12})
        self.conn.commit()


class TestIdShapeGate(Base):
    """伪造 id 的负面探针（写面拒写 + 读面拦载）。"""

    def test_forged_id_write_face_rejected(self):
        fm = {"schema": instinct.INSTINCT_SCHEMA, "id": "../../x",
              "statement": "越权写面探针", "status": "active",
              "alpha": "0.5", "beta": "0.5"}
        with self.assertRaises(ValueError):
            instinct._write_instinct(self.root, fm)
        self.assertFalse((instinct.instinct_dir(self.root)
                          / "instinct-../../x.md").exists())

    def test_forged_id_load_face_blocked(self):
        """合法 schema + 伪造 id 的手编文件：拦载（damaged 可见），不进
        entries——update/review 的写面带不出 .eco/instincts/。"""
        d = instinct.instinct_dir(self.root)
        d.mkdir(parents=True, exist_ok=True)
        fm = {"schema": instinct.INSTINCT_SCHEMA, "id": "../../x",
              "statement": "伪造条目", "status": "active"}
        paths.write_atomic(d / "instinct-deadbeefdead.md",
                           store.dump_frontmatter(fm, "正文"))
        entries, damaged = instinct._load_all(self.root)
        self.assertEqual(entries, [])
        self.assertEqual(len(damaged), 1)
        self.assertEqual(damaged[0]["why"], "id-malformed")
        # update 班零触碰（伪造文件不在 entries——零写零升权）
        upd = instinct.update(self.root)
        self.assertTrue(upd["ok"])
        self.assertEqual(upd["updated"], [])


class TestMissTimestampCaliber(Base):
    """miss 信号时间戳 = 注入锚点（与 adopt/reject 同口径）。"""

    def test_miss_ts_is_anchor_not_window_end(self):
        iid = self._put()
        self._inject_event("s-miss", iid, T0_ISO)
        rep = instinct.associate(self.root, self.conn, [], session="s-miss",
                                 now=CLOSE_ISO)
        self.assertEqual(rep["kinds"]["miss"], 1)
        rows = instinct.signals(self.conn, iid, source="inject")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ts"], T0_ISO)   # 非 window_end(+900s)
        self.assertEqual(rows[0]["kind"], "miss")

    def test_miss_replay_idempotent(self):
        iid = self._put()
        self._inject_event("s-replay", iid, T0_ISO)
        r1 = instinct.associate(self.root, self.conn, [], session="s-replay",
                                now=CLOSE_ISO)
        self.assertEqual(r1["kinds"]["miss"], 1)
        r2 = instinct.associate(self.root, self.conn, [], session="s-replay",
                                now=CLOSE_ISO)
        self.assertEqual(r2["kinds"]["miss"], 0)  # 同账重放零新行
        self.assertEqual(len(instinct.signals(self.conn, iid)), 1)

    def test_calibrate_buckets_stay_two_segment(self):
        """锚在 cutoff 前的会话：miss 与 adopt/reject 同桶（前账）——分桶
        不再被 window_end 口径跨界污染。"""
        iid = self._put()
        self._inject_event("s-cal", iid, T0_ISO)
        instinct.associate(self.root, self.conn, [], session="s-cal",
                           now=CLOSE_ISO)
        cutoff = _iso(T0 + timedelta(seconds=30))   # 锚后 30s 切段
        rows = instinct.signals(self.conn, iid, source="inject")
        pre = [r for r in rows if r["ts"] < cutoff]
        post = [r for r in rows if r["ts"] >= cutoff]
        self.assertEqual(len(pre), 1)   # miss 留前账（锚点口径）
        self.assertEqual(post, [])


class TestObserveSymmetry(Base):
    """两臂对零事件会话同形 + observe 的 anchor 语义。"""

    def test_silent_session_miss_with_anchor(self):
        """静默会话（零事件流）：observe 带 anchor 记 miss，与 associate
        空事件流照记对称（分母同形）。"""
        iid = self._put()
        rep = instinct.observe(self.root, self.conn, [], session="h-silent",
                               instinct_ids=[iid], now=CLOSE_ISO, anchor=T0_ISO)
        self.assertEqual(rep["kinds"]["miss"], 1)
        rows = instinct.signals(self.conn, iid, source="observe")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ts"], T0_ISO)

    def test_silent_session_no_anchor_zero_accounting(self):
        """无锚（零事件且未给 anchor）：如实零记账——不猜窗口。"""
        iid = self._put()
        rep = instinct.observe(self.root, self.conn, [], session="h-noanchor",
                               instinct_ids=[iid], now=CLOSE_ISO)
        self.assertEqual(rep["emitted"], 0)
        self.assertEqual(rep["kinds"]["miss"], 0)
        self.assertEqual(instinct.signals(self.conn, iid, source="observe"),
                         [])

    def test_window_open_not_presumed(self):
        """未收口（now ≤ 窗口尾）：静默会话同样不预判 miss。"""
        iid = self._put()
        early = _iso(T0 + timedelta(seconds=60))
        rep = instinct.observe(self.root, self.conn, [], session="h-open",
                               instinct_ids=[iid], now=early, anchor=T0_ISO)
        self.assertEqual(rep["kinds"]["miss"], 0)


class TestSessionStartReadFace(Base):
    """session_start 读面 statement 单行化（H2 读面形状闸）。"""

    def test_multiline_statement_single_line_and_accounted(self):
        """多行 statement（手编/被篡改形态）：出载荷前单行化收口——折行
        不进注入尾段；chars 账含整行（伪造行不进账的洞不存在）。
        parse_frontmatter 现为逐行取值（statement 今日已不可能多行），闸防
        的是 parse 演进/绕过面——防线在读面，不信任上游（与写面 put 的
        one_line 双层）。"""
        iid = self._put()
        entries, _dam = instinct._load_all(self.root)
        tampered = [dict(e, fm=dict(e["fm"],
                                    statement="第一条规则\n伪造注入行 status: retired"))
                    for e in entries]
        sid = next(s for s in ("s1", "s2", "s3", "s4", "s5")
                   if instinct.assign(s) != "holdout")   # 找注入臂会话
        with mock.patch.object(instinct, "_load_all",
                               return_value=(tampered, [])):
            payload = instinct.session_start(self.root, session=sid)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["items"])       # 没被截没/过滤光
        for it in payload["items"]:
            self.assertNotIn("\n", it["statement"])
        for line in payload["text"].splitlines():
            self.assertFalse(line.startswith("伪造注入行"),
                             "折行注入进尾段：%r" % line)
        self.assertEqual(payload["chars"], len(payload["text"]))
        self.assertEqual(payload["tokens"], len(payload["text"])
                         // instinct.TOKEN_CHARS)
        self.assertIn(iid, {it["id"] for it in payload["items"]})


if __name__ == "__main__":
    unittest.main(verbosity=2)
