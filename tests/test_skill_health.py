#!/usr/bin/env python3
"""skill_health 技能效用滑动窗口与健康账（M9-G1-1）机制契约测试。

钉面（验收口径，逐项对着机制层）：
  1. 效用分计算：三因子（采纳率/重放 token/失效率之补）在缺省权重
     0.5/0.3/0.2 下的确定值对账（utility 纯函数 + 窗口行两处）；权重可配
     （覆盖生效、改口径后重算 diff 非空）；负/未知权重 fail-closed。
  2. stale 判定：utility < baseline 连续 2 窗才标 stale（单窗 below 不标、
     第 2 窗标、回升清零、严格小于——并列不算退步）；基线=技能历史中位
     （skill-median），冷启动走全局中位（global-median）/全局先验
     （global-prior）两级回退。
  3. 幂等：同增量重放 ingest 零新行；同增量同窗重算 diff 为空
     （recompute.changed==[]，computed_at 不刷新）。
  4. 边界：空账本（零行零 diff）/单事件（效用可算、单窗不判 stale）/
     乱序增量（乱序与有序聚合逐字段一致）；窗口边界 (since, until] 归位、
     窗口序列校验 fail-closed。
  5. 只读阀：readonly Root 的 recompute 先答零写面（skills/instinct 同款）。

运行：python tests/test_skill_health.py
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

from memory_ecology import paths, root as rootmod    # noqa: E402
from memory_ecology import skill_health              # noqa: E402

# 三窗序列（oldest→newest，显式传入——口径确定性；until 锚点推导另测）
W1 = ("2026-11-01T00:00:00", "2026-11-08T00:00:00")
W2 = ("2026-11-08T00:00:00", "2026-11-15T00:00:00")
W3 = ("2026-11-15T00:00:00", "2026-11-22T00:00:00")
WINDOWS = [W1, W2, W3]
T_W1, T_W2, T_W3 = "2026-11-03T12:00:00", "2026-11-10T12:00:00", \
    "2026-11-17T12:00:00"
X, Y = "skill-aaaaaaaaaaaa", "skill-bbbbbbbbbbbb"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-skillhealth-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        self.conn = self.root.connect()
        self.assertTrue(skill_health.ensure(self.conn))

    def tearDown(self):
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _ingest(self, events: list[dict]) -> dict:
        r = skill_health.ingest(self.conn, events)
        self.conn.commit()
        return r

    def _ev(self, sid: str, kind: str, ts: str, tokens: int = 0) -> dict:
        return {"skill_id": sid, "kind": kind, "ts": ts, "tokens": tokens}

    @staticmethod
    def _rows(rep: dict) -> list:
        return [(r["skill_id"], r["since"], r["until"], r["utility"],
                 r["baseline"], r["below"], r["stale"], r["consecutive"])
                for r in rep["rows"]]


class TestUtility(Base):
    """效用分纯函数（三因子 × 缺省/可配权重）。"""

    def test_three_factors_default_weights(self):
        """缺省权重 0.5/0.3/0.2 的确定值：采纳率 0.25、重放因子 2/3、
        失效率 0.25 → utility = 0.125+0.2+0.15 = 0.475。"""
        u = skill_health.utility({"hit": 9, "adopt": 3, "replay": 1,
                                  "invalidate": 3, "tokens": 500})
        self.assertAlmostEqual(u["adopt_rate"], 0.25, places=6)
        self.assertAlmostEqual(u["replay_score"], 2 / 3, places=6)
        self.assertAlmostEqual(u["invalid_rate"], 0.25, places=6)
        self.assertAlmostEqual(u["invalid_score"], 0.75, places=6)
        self.assertAlmostEqual(u["utility"], 0.475, places=6)

    def test_zero_account_equals_global_prior(self):
        """零账窗：采纳率 0、重放因子 1、失效补 1 → utility=0.5=GLOBAL_PRIOR
        （「没账」与「先验」同点是归一化设计约束，docstring「效用分」）。"""
        u = skill_health.utility({})
        self.assertEqual(u["adopt_rate"], 0.0)
        self.assertEqual(u["replay_score"], 1.0)
        self.assertEqual(u["invalid_score"], 1.0)
        self.assertAlmostEqual(u["utility"], skill_health.GLOBAL_PRIOR,
                               places=6)

    def test_weights_configurable(self):
        """权重可配：全押采纳率因子 → utility=adopt_rate（其余因子零权）。"""
        u = skill_health.utility({"hit": 4, "adopt": 4, "tokens": 999},
                                 weights={"adopt": 1.0, "replay": 0.0,
                                          "invalidate": 0.0})
        self.assertAlmostEqual(u["utility"], 0.5, places=6)

    def test_bad_weights_fail_closed(self):
        """负值/未知键 fail-closed（ValueError）——静默钳负会翻转因子方向。"""
        with self.assertRaises(ValueError):
            skill_health.utility({"hit": 1}, weights={"adopt": -1.0})
        with self.assertRaises(ValueError):
            skill_health.utility({}, weights={"nope": 0.1})
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS,
                                     weights={"adopt": -1.0})
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["reason"], "bad-weights")


class TestStale(Base):
    """stale 判定与基线（历史中位 / 全局中位 / 全局先验）。"""

    def test_two_consecutive_below_marks_stale(self):
        """主形：w1 高于先验 → w2 跌破历史中位（below，未 stale）→ w3 仍
        低于中位 → 连续 2 窗标 stale（验收口径「stale 判定」）。"""
        self._ingest([self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                      self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                      self._ev(X, "hit", T_W2), self._ev(X, "hit", T_W2),
                      self._ev(X, "invalidate", T_W2),
                      self._ev(X, "invalidate", T_W2),
                      self._ev(X, "hit", T_W3), self._ev(X, "hit", T_W3),
                      self._ev(X, "invalidate", T_W3),
                      self._ev(X, "invalidate", T_W3)])
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertTrue(rep["ok"], rep)
        rows = {r["until"]: r for r in rep["rows"]}
        self.assertAlmostEqual(rows[W1[1]]["utility"], 0.75, places=6)
        self.assertEqual(rows[W1[1]]["baseline"], skill_health.GLOBAL_PRIOR)
        self.assertEqual((rows[W1[1]]["below"], rows[W1[1]]["stale"]), (0, 0))
        # w2：hit=2/invalidate=2 → utility=0.3+0.2×0.5=0.4 < 历史中位 0.75
        self.assertAlmostEqual(rows[W2[1]]["utility"], 0.4, places=6)
        self.assertAlmostEqual(rows[W2[1]]["baseline"], 0.75, places=6)
        self.assertEqual((rows[W2[1]]["below"], rows[W2[1]]["stale"],
                          rows[W2[1]]["consecutive"]), (1, 0, 1))
        # w3：baseline=median(0.75, 0.4)=0.575 → 连续第 2 窗 → stale
        self.assertAlmostEqual(rows[W3[1]]["baseline"], 0.575, places=6)
        self.assertEqual((rows[W3[1]]["below"], rows[W3[1]]["stale"],
                          rows[W3[1]]["consecutive"]), (1, 1, 2))
        self.assertEqual(skill_health.health(self.conn)["stale_now"], [X])

    def test_recovery_resets_streak(self):
        """below→回升：连续计数清零（streak 断链不跨窗累积）。"""
        self._ingest([self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                      self._ev(X, "hit", T_W2), self._ev(X, "hit", T_W2),
                      self._ev(X, "invalidate", T_W2),
                      self._ev(X, "invalidate", T_W2),
                      self._ev(X, "hit", T_W3), self._ev(X, "adopt", T_W3)])
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        rows = {r["until"]: r for r in rep["rows"]}
        self.assertEqual(rows[W2[1]]["below"], 1)
        self.assertEqual((rows[W3[1]]["below"], rows[W3[1]]["stale"],
                          rows[W3[1]]["consecutive"]), (0, 0, 0))

    def test_equal_utility_is_not_below(self):
        """严格小于：utility == baseline 不算退步（宁缺勿滥——并列不标）。"""
        self._ingest([self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                      self._ev(X, "hit", T_W2), self._ev(X, "adopt", T_W2)])
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        rows = {r["until"]: r for r in rep["rows"]}
        self.assertAlmostEqual(rows[W2[1]]["utility"],
                               rows[W1[1]]["utility"], places=6)
        self.assertEqual((rows[W2[1]]["below"], rows[W2[1]]["stale"]), (0, 0))

    def test_baseline_fallback_chain(self):
        """基线回退链：技能历史中位 → 全局中位（他技能历史）→ 全局先验。"""
        self._ingest([self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1)])
        # Y 只出现在 w2（自身无历史）→ 基线 = 全局中位 = X 的 w1 效用
        self._ingest([self._ev(Y, "hit", T_W2), self._ev(Y, "adopt", T_W2)])
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        rows = {(r["skill_id"], r["until"]): r for r in rep["rows"]}
        self.assertIn("global-prior", rows[(X, W1[1])]["evidence"])
        self.assertIn("global-median", rows[(Y, W2[1])]["evidence"])
        self.assertAlmostEqual(rows[(Y, W2[1])]["baseline"],
                               rows[(X, W1[1])]["utility"], places=6)


class TestIdempotent(Base):
    """幂等（验收口径：同增量重算 diff 为空）。"""

    def _seed(self):
        self._ingest([self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                      self._ev(X, "hit", T_W2), self._ev(X, "invalidate", T_W2),
                      self._ev(X, "replay", T_W3, tokens=400)])

    def test_same_increments_recompute_diff_empty(self):
        """同增量同窗重算：changed==[]（零写入，computed_at 不刷新）——
        「重算 diff 为空」的落点。"""
        self._seed()
        r1 = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertTrue(r1["ok"])
        self.assertEqual(len(r1["changed"]), len(r1["rows"]))
        r2 = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertEqual(self._rows(r2), self._rows(r1))
        self.assertEqual(r2["changed"], [])
        self.assertEqual(r2["unchanged"], len(r2["rows"]))
        stored = self.conn.execute(
            "SELECT hid, computed_at FROM skill_health").fetchall()
        r3 = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertEqual(r3["changed"], [])
        self.assertEqual(stored, self.conn.execute(
            "SELECT hid, computed_at FROM skill_health").fetchall())

    def test_ingest_fingerprint_matches_stored_domain(self):
        """评审必改⑤（2026-11-28）：eid 指纹吃**落账域**（skill_id 截 80/
        evidence 截 400 先于指纹）——原指纹吃全量、落账截断，域≠存储：
        第 401 字符起不同的重放各得一行（域外双计）且 eid 无法从落账行复算
        （「可复算证据账」自证削弱）。修后域外差异同 eid 幂等、eid 可由落账
        行逐字段复算；skill_id cap 80 与消费侧 dream._emit subject_id[:80]
        截断纪律对齐。"""
        a = {"skill_id": X, "kind": "hit", "ts": T_W1,
             "evidence": "e" * 400 + "-tail-A"}
        self.assertEqual(self._ingest([a])["emitted"], 1)
        self.assertEqual(self._ingest(
            [{**a, "evidence": "e" * 400 + "-tail-B"}])["emitted"], 0,
            "域外差异同 eid：幂等，不再域外双计")
        stored = skill_health.events(self.conn, X)[0]
        self.assertEqual(stored["evidence"], "e" * 400)
        self.assertEqual(paths.fingerprint("skill-event", X, "hit", T_W1, 0,
                                           stored["evidence"]), stored["eid"],
                         "eid 可从落账行复算")
        self.assertEqual(self._ingest(
            [{"skill_id": "s" * 100, "kind": "adopt", "ts": T_W1}]
        )["emitted"], 1)
        self.assertIn("s" * 80,
                      {e["skill_id"] for e in skill_health.events(self.conn)},
                      "skill_id 截 80 落账（cap 对齐消费侧截断）")

    def test_weights_change_rewrites_rows(self):
        """改权重=改口径：行值与 evidence 随权重复写（diff 非空→再算归空）。"""
        self._seed()
        skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        r2 = skill_health.recompute(self.root, self.conn, windows=WINDOWS,
                                    weights={"adopt": 1.0, "replay": 0.0,
                                             "invalidate": 0.0})
        self.assertEqual(len(r2["changed"]), len(r2["rows"]))
        self.assertTrue(all("w=adopt:1/replay:0/invalidate:0" in r["evidence"]
                            for r in r2["rows"]))
        r3 = skill_health.recompute(self.root, self.conn, windows=WINDOWS,
                                    weights={"adopt": 1.0, "replay": 0.0,
                                             "invalidate": 0.0})
        self.assertEqual(r3["changed"], [])

    def test_ingest_replay_zero_new_rows(self):
        """增量幂等：eid=内容指纹主键，同增量重放零新行。"""
        batch = [self._ev(X, "hit", T_W1), self._ev(X, "replay", T_W1, 100)]
        r1 = skill_health.ingest(self.conn, batch)
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["emitted"], 2)
        self.assertEqual(skill_health.ingest(self.conn, batch)["emitted"], 0)
        self.assertEqual(len(skill_health.events(self.conn)), 2)


class TestEdges(Base):
    """边界：空账本 / 单事件 / 乱序增量 / 窗口边界与校验 / 只读阀。"""

    def test_empty_ledger(self):
        """空账本：零行零 diff，重算幂等，health 空账口径。"""
        for _ in range(2):
            rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
            self.assertTrue(rep["ok"], rep)
            self.assertEqual((rep["rows"], rep["changed"], rep["skills"]),
                             ([], [], 0))
        h = skill_health.health(self.conn)
        self.assertEqual((h["rows"], h["stale_now"]), ([], []))

    def test_single_event(self):
        """单事件：效用可算、基线=全局先验；单窗 below 不判 stale
        （验收口径「单事件」边界——stale 要连续 2 窗）。"""
        self._ingest([self._ev(X, "adopt", T_W3)])
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertEqual(len(rep["rows"]), 1)
        row = rep["rows"][0]
        self.assertAlmostEqual(row["utility"], 1.0, places=6)
        self.assertEqual(row["baseline"], skill_health.GLOBAL_PRIOR)
        self.assertEqual((row["below"], row["stale"]), (0, 0))
        # 单失效事件：utility=0.3 < 0.5 → below 第 1 窗，但不标 stale
        self.conn.execute("DELETE FROM skill_event")
        self.conn.execute("DELETE FROM skill_health")
        self.conn.commit()
        self._ingest([self._ev(Y, "invalidate", T_W3)])
        row = skill_health.recompute(self.root, self.conn,
                                     windows=WINDOWS)["rows"][0]
        self.assertAlmostEqual(row["utility"], 0.3, places=6)
        self.assertEqual((row["below"], row["stale"],
                          row["consecutive"]), (1, 0, 1))

    def test_out_of_order_increments(self):
        """乱序增量：聚合按 ts 归窗、与到达顺序无关——乱序与有序种子在
        独立根上逐字段一致（验收口径「乱序增量」边界）。"""
        batch = [self._ev(X, "hit", T_W1), self._ev(X, "adopt", T_W1),
                 self._ev(X, "hit", T_W3), self._ev(X, "replay", T_W3, 250),
                 self._ev(X, "invalidate", T_W2), self._ev(X, "hit", T_W2)]
        self._ingest(list(reversed(batch)))
        rep_shuffled = skill_health.recompute(self.root, self.conn,
                                              windows=WINDOWS)
        other = rootmod.init_root(self.tmp / "root2")
        conn2 = other.connect()
        try:
            self.assertTrue(skill_health.ensure(conn2))
            self.assertEqual(skill_health.ingest(conn2, batch)["emitted"], 6)
            conn2.commit()
            rep_sorted = skill_health.recompute(other, conn2, windows=WINDOWS)
        finally:
            conn2.close()
        self.assertEqual(self._rows(rep_shuffled), self._rows(rep_sorted))

    def test_window_boundary_and_validation(self):
        """半开窗 (since, until]：窗界点（=until）归本窗、最早 since 点缺席；
        显式窗序列校验 fail-closed；until 锚点推导与显式传参同窗。"""
        self._ingest([self._ev(X, "hit", W1[1]),      # 窗界点（=W1 until）→ 归 W1
                      self._ev(X, "adopt", W1[0])])   # 最早 since → 全窗缺席
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        self.assertEqual([r["until"] for r in rep["rows"]], [W1[1]])
        # 不可解析/倒序窗口 fail-closed
        for bad in ([("2026-11-08T00:00:00", "2026-11-01T00:00:00")],
                    [("2026-11-xx", W1[1])]):
            rep = skill_health.recompute(self.root, self.conn, windows=bad)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["reason"], "bad-windows")
        # 形状非法（非二元组）fail-closed + n_windows ≤ 0 fail-closed
        # （评审第二轮②：原元组解包 IndexError 裸穿 / 零窗静默 ok:True——
        # 与窗口面「像无账实为口径错误」不对称）
        rep = skill_health.recompute(self.root, self.conn,
                                     windows=[("2026-11-01",)])
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["reason"], "bad-windows")
        for bad_n in (0, -2):
            rep = skill_health.recompute(self.root, self.conn, until=W3[1],
                                         n_windows=bad_n)
            self.assertFalse(rep["ok"])
            self.assertEqual(rep["reason"], "bad-n-windows")
        # 评审第三轮①②③残留豁口收口：dict 形态窗口元素（KeyError 不在索引
        # 捕获面）/三元组多余元素静默忽略 / window_days nan·inf 过 ≤0 检查后
        # timedelta 炸 / n_windows 非整值被 int() 无声截断——全收 fail-closed
        for kw in ({"windows": [{"a": 1}]},
                   {"windows": [(W1[0], W1[1], "EXTRA")]},
                   {"until": W3[1], "window_days": float("nan")},
                   {"until": W3[1], "window_days": float("inf")},
                   {"until": W3[1], "n_windows": 2.7}):
            rep = skill_health.recompute(self.root, self.conn, **kw)
            self.assertFalse(rep["ok"], kw)
            self.assertEqual(rep["reason"],
                             "bad-windows" if "windows" in kw
                             else ("bad-window-days" if "window_days" in kw
                                   else "bad-n-windows"), kw)
        # until 锚点推导：7 天×3 窗回铺 = 显式 WINDOWS 同窗（行落点一致）
        self.conn.execute("DELETE FROM skill_event")
        self.conn.commit()
        self._ingest([self._ev(X, "hit", T_W2)])
        r_exp = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        r_der = skill_health.recompute(self.root, self.conn, until=W3[1],
                                       window_days=7, n_windows=3)
        self.assertEqual([(r["since"], r["until"]) for r in r_der["rows"]],
                         [(r["since"], r["until"]) for r in r_exp["rows"]])
        rep = skill_health.recompute(self.root, self.conn, until="bad-ts")
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["reason"], "until-unparseable")

    def test_window_bounds_normalized_and_range_capped(self):
        """评审必改②③（2026-11-28）：显式窗界经 _norm_ts 归一后比较/落账——
        空格分隔窗界与归一事件 ts 裸串跨域直比会错桶（' '(0x20)<'T'(0x54)
        把半开窗两端同时反转：同刻窗界点被错进本窗）、同刻混隔窗界原可静默
        成零长窗；窗口参数量程设界——window_days=1e9 过 isfinite/>0 后
        timedelta 仍炸 / n_windows 无界先建千万级窗列表 / until 过早派生减法
        下溢，全收 fail-closed；派生窗界保亚秒（原无条件截秒丢窗界点序）。"""
        self._ingest([self._ev(X, "hit", W2[0]),      # 窗界点=since → 不归本窗
                      self._ev(X, "hit", T_W2)])      # 窗内点
        rep = skill_health.recompute(
            self.root, self.conn,
            windows=[("2026-11-08 00:00:00", "2026-11-15 00:00:00")])
        self.assertEqual(self._rows(rep),
                         [(X, "2026-11-08T00:00:00", "2026-11-15T00:00:00",
                           0.5, 0.5, 0, 0, 0)],
                         "窗界串落归一域、窗界点（=since）不归本窗")
        # 同刻混隔窗界（' ' vs 'T'）＝零长窗：归一后 s>=e fail-closed
        rep = skill_health.recompute(
            self.root, self.conn,
            windows=[("2026-11-15 00:00:00", "2026-11-15T00:00:00")])
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["reason"], "bad-windows")
        # ③ 量程设界三豁口（原 OverflowError 裸穿 / 无界窗列表先建后全表扫）
        for kw, reason in (({"until": W3[1], "window_days": 1e9},
                            "bad-window-days"),
                           ({"until": W3[1], "n_windows": 10 ** 7},
                            "bad-n-windows"),
                           ({"until": "0001-01-05T00:00:00", "window_days": 7,
                             "n_windows": 3}, "bad-until")):
            rep = skill_health.recompute(self.root, self.conn, **kw)
            self.assertFalse(rep["ok"], kw)
            self.assertEqual(rep["reason"], reason, kw)
        # ③ 派生窗界保亚秒：窗界点（=until 含亚秒）归窗（原截秒排除在窗外）
        self._ingest([self._ev(Y, "hit", "2026-11-22T00:00:00.000001")])
        r_us = skill_health.recompute(self.root, self.conn,
                                      until="2026-11-22T00:00:00.000001",
                                      window_days=7, n_windows=1)
        self.assertEqual(self._rows(r_us),
                         [(Y, "2026-11-15T00:00:00.000001",
                           "2026-11-22T00:00:00.000001", 0.5, 0.5, 0, 0, 0)])

    def test_readonly_root_refused(self):
        """只读阀：readonly Root 的 recompute 先答、零写面
        （skills.distill 自证阀同款探针）。"""
        ro = rootmod.Root(self.root.path).open(create=False)
        ro.readonly = True
        ro.reason = "probe"
        payload = {"ok": False, "readonly": True, "reason": "probe"}
        ro.readonly_payload = lambda: payload
        self.assertEqual(skill_health.recompute(ro), payload)
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM skill_health").fetchone()[0], 0)

    def test_ingest_ts_validated_and_normalized(self):
        """评审必改②：不可解析 ts 拒进 rejected:bad-ts（原仅查非空，
        'next tuesday' 静默入账且永不进窗）；空格分隔归一 'T'、带时区偏移
        折算本地裸串——归窗字符串比较的单源口径；归一化喂 eid（同一时刻
        混格式重放同 eid 幂等）。"""
        r = self._ingest([self._ev(X, "hit", "next tuesday"),
                          self._ev(X, "hit", "2026-11-10 12:00:00")])
        self.assertEqual(r["rejected"], [{"reason": "bad-ts", "skill_id": X,
                                          "kind": "hit",
                                          "ts": "next tuesday"}])
        self.assertEqual(r["emitted"], 1)
        self.assertEqual({e["ts"] for e in skill_health.events(self.conn)},
                         {"2026-11-10T12:00:00"})
        # 同一时刻混格式重放：归一化后同 eid → 零新行
        r2 = self._ingest([self._ev(X, "hit", "2026-11-10T12:00:00")])
        self.assertEqual(r2["emitted"], 0)
        # aware 串：折算本地时区（本机时区无关断言——期望值同源折算）后
        # 落账为裸串（无 tz 尾、'T' 分隔）
        r3 = self._ingest([self._ev(X, "hit", "2026-11-12T04:00:00+00:00")])
        self.assertEqual(r3["rejected"], [])
        from datetime import datetime
        expect = datetime.fromisoformat(
            "2026-11-12T04:00:00+00:00").astimezone().replace(
            tzinfo=None).isoformat(timespec="seconds")
        all_ts = {e["ts"] for e in skill_health.events(self.conn)}
        self.assertEqual(all_ts, {"2026-11-10T12:00:00", expect})
        self.assertTrue(all("+" not in t and " " not in t for t in all_ts))

    def test_tokens_overflow_clamped(self):
        """评审必改③：tokens=2**63 不再炸整批（原 INSERT OverflowError
        未捕获、连同批合法事件一起丢）——钳到 sqlite INTEGER 上界逐条落账，
        重放因子按钳值趋 0（如实记账，不炸聚合班）。"""
        r = self._ingest([self._ev(Y, "replay", T_W1, tokens=2 ** 63),
                          self._ev(Y, "hit", T_W1)])
        self.assertTrue(r["ok"])
        self.assertEqual((r["emitted"], r["rejected"]), (2, []))
        (tok,) = [e["tokens"] for e in skill_health.events(self.conn, Y)
                  if e["kind"] == "replay"]
        self.assertEqual(tok, 2 ** 63 - 1)
        rep = skill_health.recompute(self.root, self.conn, windows=WINDOWS)
        row = [x for x in rep["rows"] if x["skill_id"] == Y][0]
        self.assertLess(row["utility"], 0.25)   # replay_score≈0 + invalid 补 0.2

    def test_projection_converges_across_day_anchors(self):
        """评审必改④：跨日锚平移不无界增长——派生窗 hid 锚定窗位（与日锚
        无关）跨日 REPLACE，旧锚残行（窗位本轮空账）过期回收；同锚重放
        diff 仍为空（幂等契约不破）。"""
        self._ingest([self._ev(X, "hit", T_W2)])
        r1 = skill_health.recompute(self.root, self.conn,
                                    until="2026-11-22T00:00:00",
                                    window_days=7, n_windows=3)
        self.assertTrue(r1["ok"], r1)
        self.assertEqual(r1["changed"], [r["hid"] for r in r1["rows"]])
        # 日锚平移 5 天：事件从窗位 w1 滑到 w2——w1 旧锚残行回收、w2 新写，
        # 表内恰 1 行（原 hid=(skill,since,until) 会留 2 行矛盾序列）
        r2 = skill_health.recompute(self.root, self.conn,
                                    until="2026-11-27T00:00:00",
                                    window_days=7, n_windows=3)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM skill_health").fetchone()[0], 1)
        self.assertEqual(r2["rows"][0]["since"], "2026-11-06T00:00:00")
        r3 = skill_health.recompute(self.root, self.conn,
                                    until="2026-11-27T00:00:00",
                                    window_days=7, n_windows=3)
        self.assertEqual(r3["changed"], [])
        self.assertEqual(r3["recycled"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
