#!/usr/bin/env python3
"""WAL 意图账测试（蓝图 §4⑰ / 上限表⑰，M5-G3-2）——先日志后执行 + 幂等键 168h。

验收口径（ask 原文，挂上限表 ⑰）：
  · **崩溃注入重放零丢失**——真进程 os._exit(67) 注入两段崩溃窗口：
      窗口 A（意图已落账、效果未做）→ replay 补执行，效果恰一次出现；
      窗口 B（效果已做、done 未落）→ replay 幂等重执行收敛成同一终态
      （at-least-once + 幂等执行器 = exactly-once 效果）；
    两窗重放后终态都必须与「不崩溃直跑」golden 一致，torn=0、重放重入零重执行。
  · **幂等键重复投递去重**——窗口内同键同载荷 → duplicate:True 原样返还
    首次回执、执行器只跑一次；三向 fail-closed（在途 key-pending / 异货
    key-mismatch / 异常 ts 零丢失放行）逐条钉住；168h 过期后键失效重执行。

运行：
    python tests/test_wal.py          # 全部（崩溃注入为真子进程，~10s）
    python tests/test_wal.py -v
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "src"
sys.path.insert(0, str(SRC))

import contextlib
import io
from types import SimpleNamespace

from memory_ecology import cli, paths, root as rootmod, wal  # noqa: E402

# 崩溃注入 worker（**必须模块级**：Windows spawn / -c 起进程，局部闭包不可达）。
# argv: src, root, mode, k, total —— 逐条 deliver(key=i)，效果 = 幂等落 marker
# 文件（存在即 no-op：重放重执行收敛，不重复计数）：
#   logged-at    第 k 条：意图已落账（fsync 后）→ effect 里 os._exit——效果
#                未做、账在盘（窗口 A：先日志后执行的「先」半边）；
#   executed-at  第 k 条：效果已做 → os._exit——done 未落（窗口 B：at-least-
#                once + 幂等的判定窗口）。
# os._exit(67)：跳过 atexit 屏障，注入的是"崩溃"不是"正常收尾"；退出码当
# 断言（进程死在窗口里，不是自己退的）。
WAL_CRASH_WORKER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import wal
root, mode, k, total = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
eff = os.path.join(root, "effects")
os.makedirs(eff, exist_ok=True)

def effect(payload):
    if mode == "logged-at" and payload["i"] == k:
        os._exit(67)   # 窗口 A：意图已 fsync，效果未做
    marker = payload["marker"]
    p = os.path.join(eff, marker + ".eff")
    if not os.path.exists(p):   # 幂等执行器：重放重执行收敛为 no-op
        with open(p, "w", encoding="utf-8") as f:
            f.write("done:%s:%s\n" % (marker, payload["body"]))
    if mode == "executed-at" and payload["i"] == k:
        os._exit(67)   # 窗口 B：效果已做，done 未落
    return {"marker": marker, "chars": len(payload["body"])}

for i in range(total):
    wal.deliver(root, "append-note",
                {"i": i, "marker": "m%03d" % i, "body": "内容 %d %s" % (i, "x" * 20)},
                effect, key="k%03d" % i)
os._exit(0)
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-wal-"))
        self.root = self.tmp / "root"
        self.root.mkdir()
        os.environ.pop("MEMORY_ECOLOGY_ROOT", None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- helpers ----
    def crash(self, mode: str, k: int, total: int) -> None:
        r = subprocess.run(
            [sys.executable, "-c", WAL_CRASH_WORKER, str(SRC), str(self.root),
             mode, str(k), str(total)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=180,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(SRC)})
        self.assertEqual(r.returncode, 67,
                         "worker 应死在窗口里（os._exit 67），实得 %s / %s"
                         % (r.returncode, (r.stderr or "")[-300:]))

    def effects(self) -> dict:
        """效果面 golden：marker 文件名 → 内容（幂等落盘的终态）。"""
        out = {}
        d = self.root / "effects"
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.suffix == ".eff":
                    out[f.stem] = f.read_text(encoding="utf-8")
        return out

    def effect_fn(self, calls: list):
        """测试进程侧的幂等执行器（与 worker 同效果语义，带调用计数）。"""
        def fn(payload):
            calls.append(payload["marker"])
            p = self.root / "effects" / (payload["marker"] + ".eff")
            if not p.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("done:%s:%s\n" % (payload["marker"],
                                               payload["body"]),
                             encoding="utf-8")
            return {"marker": payload["marker"], "chars": len(payload["body"])}
        return fn

    def golden_effect(self, marker: str, i: int) -> str:
        return "done:%s:内容 %d %s\n" % (marker, i, "x" * 20)

    def craft_done(self, key: str, action: str, payload: dict, ts: str,
                   receipt=None) -> None:
        """手工落一条带 key 的 done 行（凭据形与 deliver 落的逐字段同构，
        只有 ts 由测试指定——窗口过期的唯一自由度）。"""
        rec = {"t": "d", "ref": "wal-craft-%s" % key, "ts": ts,
               "action": action, "psha": wal._psha(wal._canonical(payload)),
               "receipt": receipt if receipt is not None else {"echo": payload}}
        if key:
            rec["key"] = key
        wal._append_record(wal.log_path(self.root), rec)


class TestWalCrashReplayZeroLoss(Base):
    """崩溃注入 → 重启对账 → 零丢失（上限表⑰ 判定窗口，真子进程注入）。"""

    GOLDEN_IDS = ("m000", "m001", "m002", "m003", "m004")

    def _assert_converged(self, k: int, rep: dict) -> None:
        """两窗共同的收敛态 golden：效果 0..k 恰一次、账面无在途、无撕裂。"""
        self.assertEqual(rep["errors"], [], rep)
        self.assertEqual(rep["torn"], 0, rep)
        self.assertEqual(rep["replayed"], 1,
                         "恰一条在途意图被补执行（0..k-1 已终结不重跑）: %s" % rep)
        self.assertEqual(rep["failed"], 0, rep)
        eff = self.effects()
        self.assertEqual(sorted(eff), sorted(self.GOLDEN_IDS[:k + 1]),
                         "零丢失：0..k 全部在场、k 之后从未入账 %s" % sorted(eff))
        for i, marker in enumerate(self.GOLDEN_IDS[:k + 1]):
            self.assertEqual(eff[marker], self.golden_effect(marker, i),
                             "终态与不崩溃直跑 golden 逐字节一致（%s）" % marker)
        st = wal.status(self.root)
        self.assertEqual(st["pending"], 0, st)
        self.assertEqual(st["torn"], 0, st)
        self.assertEqual(st["lines"], 2 * (k + 1),
                         "k+1 组意图+done，无多余账行 %s" % st)

    def test_crash_window_a_intent_logged_effect_missing(self):
        """窗口 A（意图已落账、效果未做）→ replay 补执行 → 效果恰一次。"""
        k, total = 4, 8
        self.crash("logged-at", k, total)
        # 崩溃现场断言（注入前提成立）：意图 0..k-1 效果在、k 的效果未做
        self.assertEqual(sorted(self.effects()),
                         sorted(self.GOLDEN_IDS[:k]), "窗口 A 崩溃现场")
        st = wal.status(self.root)
        self.assertEqual(st["pending"], 1, st)
        rep = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self._assert_converged(k, rep)
        # 重放重入幂等：第二遍零重执行
        rep2 = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self.assertEqual(rep2["replayed"], 0, rep2)
        # 崩溃恢复出的凭据可去重：同键重投 → duplicate 原样返还回执
        calls: list = []
        r = wal.deliver(self.root, "append-note",
                        {"i": k, "marker": "m%03d" % k,
                         "body": "内容 %d %s" % (k, "x" * 20)},
                        self.effect_fn(calls), key="k%03d" % k)
        self.assertTrue(r["ok"] and r.get("duplicate"), r)
        self.assertEqual(calls, [], "去重不得再执行")
        self.assertEqual(sorted(self.effects()),
                         sorted(self.GOLDEN_IDS[:k + 1]),
                         "去重后终态不变（不重执行）")

    def test_crash_window_b_effect_done_marker_missing(self):
        """窗口 B（效果已做、done 未落）→ replay 幂等重执行 → 同一终态。"""
        k, total = 4, 8
        self.crash("executed-at", k, total)
        # 崩溃现场断言：效果 k 已做（进程死在 effect 尾部）而账面在途
        self.assertEqual(sorted(self.effects()),
                         sorted(self.GOLDEN_IDS[:k + 1]), "窗口 B 崩溃现场")
        self.assertEqual(wal.status(self.root)["pending"], 1)
        rep = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self._assert_converged(k, rep)
        rep2 = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self.assertEqual(rep2["replayed"], 0, rep2)


class TestWalDeliver(Base):
    """deliver：先日志后执行的顺序硬契约 + 幂等键去重三向。"""

    def test_log_precedes_execute_intent_fsynced_before_effect(self):
        """先日志后执行：executor 开跑时意图行必须已在盘上（含本笔 id）。"""
        seen = {}
        payload = {"v": 1, "note": "顺序钉子"}

        def fn(p):
            seen["wal"] = paths.read_text(wal.log_path(self.root))
            return {"echo": p}

        r = wal.deliver(self.root, "probe", payload, fn)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["receipt"], {"echo": payload})
        self.assertIn(r["id"], seen["wal"],
                      "执行器开跑时意图行不在盘上——「先日志」破了")
        self.assertIn('"action": "probe"', seen["wal"])
        first_line = seen["wal"].splitlines()[0]
        rec = json.loads(first_line)
        self.assertEqual(rec["t"], "i")
        self.assertEqual(rec["payload"], payload)
        # done 终结行随后落账：账面恰 2 行、重入零在途
        st = wal.status(self.root)
        self.assertEqual((st["lines"], st["pending"], st["torn"]),
                         (2, 0, 0), st)

    def test_duplicate_key_dedup_returns_original_receipt(self):
        """同键同载荷窗口内重投：duplicate:True + 原回执，执行器只跑一次。"""
        calls: list = []

        def fn(p):
            calls.append(p)
            return {"n": len(calls)}

        p1 = {"item": "唯一载荷"}
        r1 = wal.deliver(self.root, "deposit-line", p1, fn, key="idem-1")
        r2 = wal.deliver(self.root, "deposit-line", p1, fn, key="idem-1")
        self.assertTrue(r1["ok"] and not r1.get("duplicate"), r1)
        self.assertTrue(r2["ok"] and r2["duplicate"], r2)
        self.assertEqual(r2["receipt"], r1["receipt"], "原样返还首次回执")
        self.assertEqual(r2["id"], r1["id"], "去重返还首次投递的意图 id")
        self.assertTrue(r2["first_ts"], "凭据带首次落账时刻")
        self.assertEqual(calls, [p1], "执行器只跑一次")
        st = wal.status(self.root)
        self.assertEqual(st["lines"], 2, "去重不落新意图（1 意图 + 1 done）")

    def test_duplicate_key_action_or_payload_mismatch_fail_closed(self):
        """同键异货（action 或载荷不一致）→ key-mismatch，不执行不落账。"""
        calls: list = []
        fn = self.effect_fn(calls)
        payload = {"i": 0, "marker": "m000", "body": "b"}
        self.assertTrue(wal.deliver(
            self.root, "append-note", payload, fn, key="K")["ok"])
        before = wal.status(self.root)["lines"]
        other_payload = dict(payload, body="不同的货")
        for action, pl in (("append-note", other_payload),
                           ("other-action", payload)):
            r = wal.deliver(self.root, action, pl, fn, key="K")
            self.assertEqual(r["error"], "key-mismatch", r)
        self.assertEqual(calls, ["m000"], "异货不得执行")
        self.assertEqual(wal.status(self.root)["lines"], before,
                         "拒绝路径零落账")

    def test_key_pending_fail_closed_then_replay_resolves(self):
        """同键在途意图未终结 → key-pending 拒绝；replay 收敛后同键转去重。"""
        calls: list = []
        fn = self.effect_fn(calls)
        payload = {"i": 7, "marker": "m007", "body": "b7"}
        # 手工落一条在途意图（模拟 deliver 落账后进程即死的现场）
        rec = {"t": "i", "id": "wal-inflight-1", "ts": paths.now(),
               "action": "append-note",
               "psha": wal._psha(wal._canonical(payload)),
               "payload": payload, "key": "K"}
        wal._append_record(wal.log_path(self.root), rec)
        r = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertEqual(r["error"], "key-pending", r)
        self.assertEqual(calls, [], "在途键拒绝执行（防重放双重执行）")
        rep = wal.replay(self.root, {"append-note": fn})
        self.assertEqual(rep["replayed"], 1, rep)
        r2 = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertTrue(r2["ok"] and r2["duplicate"], r2)
        self.assertEqual(calls, ["m007"], "只有 replay 执行过一次")

    def test_expired_key_168h_reexecutes(self):
        """168h 过期：键失效，重投照常执行（新凭据覆盖，最新 wins）。"""
        calls: list = []
        fn = self.effect_fn(calls)
        payload = {"i": 0, "marker": "m000", "body": "b"}
        old_ts = (datetime.now() - timedelta(hours=169)).isoformat(
            timespec="seconds")
        self.craft_done("K", "append-note", payload, old_ts)
        r = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertTrue(r["ok"] and not r.get("duplicate"), r)
        self.assertEqual(calls, ["m000"], "过期键照常执行")
        # 新 done 行成最新凭据：再投 → 窗口内去重
        r2 = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertTrue(r2["duplicate"], r2)
        self.assertEqual(calls, ["m000"])

    def test_craft_key_receipt_roundtrip_and_constant(self):
        """168h 常量钉死（蓝图字面）+ 凭据回执形往返。"""
        self.assertEqual(wal.IDEMPOTENCY_WINDOW_HOURS, 168)
        payload = {"x": "窗口边界钉子"}
        old_ts = (datetime.now() - timedelta(hours=167)).isoformat(
            timespec="seconds")
        self.craft_done("K", "probe", payload, old_ts, receipt={"v": 42})
        calls: list = []
        r = wal.deliver(self.root, "probe", payload,
                        lambda p: calls.append(p) or {"v": 1}, key="K")
        self.assertTrue(r["duplicate"], r)
        self.assertEqual(r["receipt"], {"v": 42}, "窗口内原样返还存证回执")

    def test_invalid_ts_key_reexecutes_zero_loss_direction(self):
        """done 凭据 ts 垃圾 → 视为无凭据放行（宁滥勿缺，幂等执行器兜底）。"""
        calls: list = []
        fn = self.effect_fn(calls)
        payload = {"i": 0, "marker": "m000", "body": "b"}
        self.craft_done("K", "append-note", payload, "not-a-timestamp")
        r = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertTrue(r["ok"] and not r.get("duplicate"), r)
        self.assertEqual(calls, ["m000"])

    def test_future_ts_key_treated_invalid_reexecutes(self):
        """done 凭据 ts 在未来（负 days）→ invalid 放行重执行（评审必改
        2026-11-21）：负 days 恒过 168h 判据，不放去重凭据——宁滥勿缺，
        重执行由幂等执行器兜底。"""
        calls: list = []
        fn = self.effect_fn(calls)
        payload = {"i": 0, "marker": "m000", "body": "b"}
        future_ts = (datetime.now() + timedelta(hours=2)).isoformat(
            timespec="seconds")
        self.craft_done("K", "append-note", payload, future_ts)
        r = wal.deliver(self.root, "append-note", payload, fn, key="K")
        self.assertTrue(r["ok"] and not r.get("duplicate"), r)
        self.assertEqual(calls, ["m000"], "可疑凭据不放去重（照常执行）")

    def test_executor_failure_terminal_fail_marker(self):
        """executor 异常：fail 终结行落账、ok:False 回执；replay 不再重试。"""
        def boom(p):
            raise RuntimeError("确定性失败")

        r = wal.deliver(self.root, "job", {"v": 1}, boom)
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["error"], "executor-failed")
        self.assertIn("RuntimeError", r["detail"], r)
        st = wal.status(self.root)
        self.assertEqual((st["lines"], st["pending"]), (2, 0),
                         "意图+fail 终结行，不在途")
        rep = wal.replay(self.root, {"job": self.effect_fn([])})
        self.assertEqual((rep["replayed"], rep["failed"], rep["unknown"]),
                         (0, 0, 0), "fail 终结的意图不重试")
        # 换新键重投可正常执行（失败不污染后续投递）
        r2 = wal.deliver(self.root, "job", {"v": 2},
                         lambda p: {"ok": True})
        self.assertTrue(r2["ok"], r2)

    def test_wal_log_unavailable_fail_closed_executor_never_runs(self):
        """fsync/append 失败：不执行、ok:False——「没记上账就不许动效果」。"""
        calls: list = []
        fn = self.effect_fn(calls)
        with mock.patch.object(wal.paths, "append_line",
                               side_effect=OSError("disk full")):
            r = wal.deliver(self.root, "append-note",
                            {"i": 0, "marker": "m000", "body": "b"}, fn,
                            key="K")
        self.assertEqual(r["error"], "wal-log-unavailable", r)
        self.assertEqual(calls, [], "执行器未跑（fail-closed）")
        with mock.patch("os.fsync", side_effect=OSError("fsync lost")):
            r2 = wal.deliver(self.root, "append-note",
                             {"i": 1, "marker": "m001", "body": "b"}, fn)
        self.assertEqual(r2["error"], "wal-log-unavailable", r2)
        self.assertEqual(calls, [], "fsync 债同样拦在效果之前")
        # retry-with-key 指引字段（评审必改 2026-11-21）：契约不靠调用方自觉
        for rr in (r, r2):
            self.assertIn("retry_hint", rr, rr)
            self.assertIn("key", rr["retry_hint"])

    def test_payload_not_json_zero_side_effect(self):
        """载荷序列化不了：fail-closed 零副作用（意图都写不出就什么都不做）。"""
        r = wal.deliver(self.root, "job", {"bad": {1, 2}}, lambda p: p)
        self.assertEqual(r["error"], "payload-not-json", r)
        self.assertFalse(wal.log_path(self.root).exists(), "零落账")
        self.assertEqual(wal.status(self.root)["lines"], 0)

    def test_receipt_unserializable_done_marker_still_lands(self):
        """回执序列化不了：效果已发生，done 终结行必须落（lossy 存证）。"""
        r = wal.deliver(self.root, "job", {"v": 1}, lambda p: {"weird": {1}})
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["receipt"].get("_receipt_repr"), r)
        st = wal.status(self.root)
        self.assertEqual((st["lines"], st["pending"]), (2, 0),
                         "终结行在（窗口 B 收敛凭据不因回执形状丢失）")

    def test_bad_action_refused(self):
        self.assertEqual(wal.deliver(self.root, "  ", lambda p: p,
                                     lambda p: p)["error"], "bad-action")


class TestWalReplay(Base):
    """replay：按账序补执行、未知动作留账、撕裂行容忍、重入幂等。"""

    def _craft_pending(self, i: int, action="append-note", key=None) -> dict:
        payload = {"i": i, "marker": "m%03d" % i, "body": "b%d" % i}
        rec = {"t": "i", "id": "wal-craft-%03d" % i, "ts": paths.now(),
               "action": action,
               "psha": wal._psha(wal._canonical(payload)),
               "payload": payload}
        if key:
            rec["key"] = key
        wal._append_record(wal.log_path(self.root), rec)
        return payload

    def test_replay_in_log_order_zero_loss(self):
        """三条在途意图按账序补执行（顺序 = 账序），重入零重执行。"""
        payloads = [self._craft_pending(i) for i in range(3)]
        seen: list = []
        rep = wal.replay(self.root, {"append-note": self.effect_fn(seen)})
        self.assertEqual(rep["errors"], [], rep)
        self.assertEqual(rep["replayed"], 3, rep)
        self.assertEqual(seen, [p["marker"] for p in payloads], "账序")
        self.assertEqual(sorted(self.effects()),
                         ["m000", "m001", "m002"], "零丢失")
        rep2 = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self.assertEqual(rep2["replayed"], 0, "重放重入幂等")

    def test_unknown_action_left_pending_not_deleted(self):
        """未注册动作的意图留账不删、计数上报——升级后下一轮收敛。"""
        self._craft_pending(0, action="future-action")
        seen: list = []
        rep = wal.replay(self.root, {"append-note": self.effect_fn(seen)})
        self.assertEqual(rep["unknown"], 1, rep)
        self.assertEqual(rep["replayed"], 0, rep)
        self.assertEqual(wal.status(self.root)["pending"], 1, "留账不删")
        # 执行器注册后收敛
        rep2 = wal.replay(self.root, {"future-action": self.effect_fn(seen)})
        self.assertEqual(rep2["replayed"], 1, rep2)

    def test_replay_executor_failure_fail_marked(self):
        """补执行失败：落 fail 终结行、errors 上报，不无限重试。"""
        self._craft_pending(0)
        def boom(p):
            raise ValueError("replay 期失败")
        rep = wal.replay(self.root, {"append-note": boom})
        self.assertEqual(rep["failed"], 1, rep)
        self.assertEqual(len(rep["errors"]), 1, rep)
        self.assertIn("ValueError", rep["errors"][0]["error"], rep)
        self.assertEqual(wal.status(self.root)["pending"], 0, "已终结")
        rep2 = wal.replay(self.root, {"append-note": boom})
        self.assertEqual(rep2["replayed"], 0, "fail 终结不再重试")

    def test_replay_unserializable_receipt_lossy_downgrade(self):
        """补执行的回执序列化不了：复用 deliver 的 lossy-repr 降级——done
        终结行落账、replay 收回执不外抛 TypeError（「本面绝不外抛」），本轮
        后续在途意图继续收敛；重放重入零重执行。"""
        self._craft_pending(0)
        self._craft_pending(1)      # lossy 意图后面的在途必须照常收敛
        seen: list = []

        def lossy_fn(p):
            seen.append(p["marker"])
            return {"weird": {1}}   # set 不可 JSON 化

        rep = wal.replay(self.root, {"append-note": lossy_fn})
        self.assertEqual(rep["errors"], [], rep)
        self.assertEqual(rep["replayed"], 2, rep)
        self.assertEqual(seen, ["m000", "m001"], "lossy 意图的效果已发生")
        st = wal.status(self.root)
        self.assertEqual((st["pending"], st["torn"]), (0, 0), st)
        done = [json.loads(ln) for ln in
                paths.read_text(wal.log_path(self.root)).splitlines()
                if ln.strip()]
        self.assertEqual(len([r for r in done if r.get("t") == "d"]), 2)
        lossy_rows = [r for r in done if r.get("receipt_lossy")]
        self.assertEqual(len(lossy_rows), 2, done)
        for r in lossy_rows:
            self.assertIn("_receipt_repr", r["receipt"], r)
        rep2 = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self.assertEqual(rep2["replayed"], 0, "重放重入幂等")

    def test_torn_tail_ignored_zero_loss(self):
        """撕裂/垃圾行计 torn 跳过：在途意图照常收敛，零丢失。"""
        self._craft_pending(0)
        p = wal.log_path(self.root)
        # append_line 不自带换行（写入方自带，store 同款口径）——逐行带 \n
        for junk in ('{"t": "i", "id": "torn-1"\n', "not json at all\n",
                     '{"t": "x", "whatever": 1}\n', "\n"):
            paths.append_line(p, junk)
        st = wal.status(self.root)
        self.assertEqual(st["torn"], 3, st)
        rep = wal.replay(self.root, {"append-note": self.effect_fn([])})
        self.assertEqual(rep["errors"], [], rep)
        self.assertEqual(rep["replayed"], 1, rep)
        self.assertEqual(rep["torn"], 3, "撕裂行不消失（观测面如实）")
        self.assertEqual(sorted(self.effects()), ["m000"], "零丢失")


class TestWalPrune(Base):
    """prune：保留在途意图 + 窗口内凭据，其余裁掉；重写原子、幂等。"""

    def test_prune_keeps_pending_and_fresh_keys_drops_rest(self):
        """保留集：在途意图（全部）+ 窗口内带 key done；裁掉：无 key done、
        过期 key done、fail 行。裁完语义不变（去重/重放两面都对）。"""
        fresh_payload = {"i": 0, "marker": "m000", "body": "b0"}
        old_payload = {"i": 1, "marker": "m001", "body": "b1"}
        old_ts = (datetime.now() - timedelta(hours=169)).isoformat(
            timespec="seconds")
        # 在途 ×2（带 key / 不带）
        rec_i = {"t": "i", "id": "p1", "ts": paths.now(),
                 "action": "append-note",
                 "psha": wal._psha(wal._canonical(fresh_payload)),
                 "payload": fresh_payload, "key": "P1"}
        wal._append_record(wal.log_path(self.root), rec_i)
        wal._append_record(wal.log_path(self.root), dict(rec_i, id="p2",
                                                         key=None,
                                                         payload=old_payload))
        # 凭据 ×2：窗口内 / 过期；无 key done ×1；fail ×1
        self.craft_done("K-fresh", "append-note", fresh_payload, paths.now())
        self.craft_done("K-old", "append-note", old_payload, old_ts)
        self.craft_done("", "append-note", fresh_payload, paths.now())
        wal._append_record(wal.log_path(self.root),
                           {"t": "f", "ref": "p0", "ts": paths.now(),
                            "error": "RuntimeError: old"})
        before = wal.status(self.root)
        self.assertEqual(before["lines"], 6, before)
        rep = wal.prune(self.root)
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["kept"], 3, rep)   # 在途 2 + 窗口内凭据 1
        self.assertLess(rep["bytes_after"], rep["bytes_before"], rep)
        # 语义两面：在途仍可重放、窗口内凭据仍去重、过期键照常执行
        seen: list = []
        rp = wal.replay(self.root, {"append-note": self.effect_fn(seen)})
        self.assertEqual(rp["replayed"], 2, rp)
        r = wal.deliver(self.root, "append-note", fresh_payload,
                        self.effect_fn([]), key="K-fresh")
        self.assertTrue(r["duplicate"], r)
        calls: list = []
        r2 = wal.deliver(self.root, "append-note", old_payload,
                         self.effect_fn(calls), key="K-old")
        self.assertTrue(r2["ok"] and not r2.get("duplicate"), r2)
        self.assertEqual(calls, ["m001"])
        # 再压一遍：重放新增的 P1 done（带 key、窗口内）进保留集；p2 的
        # 无 key done 与 K-old 旧行被裁（K-old 重投落了新凭据，仍窗口内）
        rep2 = wal.prune(self.root)
        self.assertEqual(rep2["kept"], 3, rep2)   # K-fresh / P1 / K-old 凭据
        self.assertEqual(rep2["dropped"], 4, rep2)  # 7 行 - 3 凭据 - 0 撕裂

    def test_prune_window_b_double_done_accounting_exact(self):
        """窗口 B 双执行形态（意图 + 两条同 key done）的 prune 计账恰确
        （评审必改 2026-11-21 复核钉：dropped=lines-len(keep)-torn 对该形态
        及 780 例小形状穷举枚举零偏差——本测把命名形态钉进契约）。"""
        payload = {"i": 0, "marker": "m000", "body": "b"}
        rec = {"t": "i", "id": "wb", "ts": paths.now(), "action": "append-note",
               "psha": wal._psha(wal._canonical(payload)), "payload": payload,
               "key": "K"}
        p = wal.log_path(self.root)
        done = {"t": "d", "ref": "wb", "ts": paths.now(),
                "action": "append-note", "psha": rec["psha"],
                "receipt": {"ok": 1}, "key": "K"}
        wal._append_record(p, rec)
        wal._append_record(p, dict(done))
        wal._append_record(p, dict(done))
        rep = wal.prune(self.root)
        self.assertEqual((rep["kept"], rep["dropped"], rep["torn"]), (1, 2, 0),
                         rep)
        st = wal.status(self.root)
        self.assertEqual((st["lines"], st["pending"]), (1, 0), st)

    def test_prune_empty_log_noop(self):
        rep = wal.prune(self.root)
        self.assertTrue(rep["ok"] and rep["kept"] == 0, rep)
        self.assertFalse(wal.log_path(self.root).exists(), "零落账")


class TestWalStatus(Base):
    def test_status_counts_and_zero_write(self):
        payload = {"i": 0, "marker": "m000", "body": "b"}
        self.assertTrue(wal.deliver(self.root, "append-note", payload,
                                    lambda p: {"ok": 1})["ok"])
        rec = {"t": "i", "id": "p1", "ts": paths.now(), "action": "x",
               "psha": "0" * 64, "payload": {}}
        wal._append_record(wal.log_path(self.root), rec)
        st = wal.status(self.root)
        self.assertEqual(st["window_hours"], 168, st)
        self.assertEqual(st["lines"], 3, st)
        self.assertEqual(st["pending"], 1, st)
        self.assertEqual(st["pending_ids"], ["p1"], st)
        self.assertEqual(st["torn"], 0, st)
        self.assertGreater(st["bytes"], 0, st)


class TestWalCliWiring(Base):
    """M5-G3 接线批的 CLI 出口（ops 治理面，不占工具面计数口径）：deposit
    --key（幂等键进 deposit 契约）、wal-replay（意图账对账）、prune 接
    wal.prune。机制单源 wal.py，这里钉 CLI 出口形状。"""

    def setUp(self):
        super().setUp()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["--root", str(self.root), "init"]),
                             0)
        self.croot = rootmod.Root(self.root).open()

    def _deposit(self, text, key=None, session="s1"):
        return cli._DISPATCH["deposit"](self.croot, SimpleNamespace(
            text=text, session=session, kind="semantic", scope="global",
            key=key))

    def test_deposit_key_journals_dedups_and_mismatches_closed(self):
        """--key 走 wal 先日志后执行：意图+done 落账、窗口内同键同载荷去重
        返还首次回执（本笔 appended=False）、同键异货 key-mismatch fail-closed；
        无 --key 直写路径逐字节旧行为（无 wal 字段——sa golden 安全）。"""
        r1 = self._deposit("幂等键投递一", key="k1")
        self.assertTrue(r1["ok"] and r1["appended"], r1)
        self.assertEqual(r1["wal"]["key"], "k1")
        f = self.root / "memories" / "pending" / r1["file"]
        self.assertEqual(
            len([ln for ln in (paths.read_text(f) or "").splitlines()
                 if ln.strip()]), 1, "候选行恰一行")
        r2 = self._deposit("幂等键投递一", key="k1")
        self.assertTrue(r2["ok"] and r2["wal"]["duplicate"], r2)
        self.assertFalse(r2["appended"], "去重本笔不写")
        self.assertTrue(r2["first_ts"], r2)
        r3 = self._deposit("同键不同货", key="k1")
        self.assertEqual(r3["error"], "key-mismatch", r3)
        st = wal.status(self.root)
        self.assertEqual(st["lines"], 2, "1 组意图+done——去重/异货拒绝路径"
                         "均零落账 %s" % st)
        r4 = self._deposit("直写档无键")
        self.assertTrue(r4["ok"], r4)
        self.assertNotIn("wal", r4, "keyless 直写档零 wal 字段（逐字节旧行为）")

    def test_wal_replay_command_converges_journal_intent(self):
        """eco wal-replay：在途 deposit 意图按账序补执行（幂等执行器行已在
        场即 no-op），errors 空 → ok True。"""
        rel = "memories/pending/cand-replay-pin.md"
        line = "- [semantic] 补执行收敛行\n"
        payload = {"file": rel, "line": line}
        rec = {"t": "i", "id": "wal-cli-1", "ts": paths.now(),
               "action": "deposit", "psha": wal._psha(wal._canonical(payload)),
               "payload": payload}
        wal._append_record(wal.log_path(self.root), rec)
        out = cli._DISPATCH["wal-replay"](self.croot, SimpleNamespace())
        self.assertEqual(out["replayed"], 1, out)
        self.assertEqual(out["errors"], [], out)
        f = self.root / rel
        self.assertTrue(f.is_file(), out)
        self.assertIn("补执行收敛行", paths.read_text(f))
        out2 = cli._DISPATCH["wal-replay"](self.croot, SimpleNamespace())
        self.assertEqual(out2["replayed"], 0, "重放重入幂等 %s" % out2)

    def test_journal_target_escapes_fail_closed(self):
        """手植意图载荷越界 → replay 执行器 fail-closed（fail 终结行 + errors
        在场，根外零落盘）——意图行是盘上 JSON，与 manifest 越界同 trust 边界
        （评审① 盘符段教训同源，接线批自钉）。"""
        import shutil as _sh
        outside = self.tmp / "outside.md"
        for rel, tag in (("../evil.md", "相对越界"),
                         ("C:/evil.md", "盘符段"),
                         ("memories/detail/x.md", "pending 之外"),
                         ("memories/pending/../../evil.md", "pending 内 ..")):
            rec = {"t": "i", "id": "esc-%s" % abs(hash(tag)), "ts": paths.now(),
                   "action": "deposit",
                   "psha": wal._psha(wal._canonical({"file": rel, "line": "x\n"})),
                   "payload": {"file": rel, "line": "x\n"}}
            wal._append_record(wal.log_path(self.root), rec)
        out = cli._DISPATCH["wal-replay"](self.croot, SimpleNamespace())
        self.assertEqual(out["replayed"], 0, out)
        self.assertEqual(len(out["errors"]), 4, out)
        self.assertFalse(outside.exists(), "根外零落盘")
        st = wal.status(self.root)
        self.assertEqual(st["pending"], 0, "越界意图已 fail 终结")
        for ln in (paths.read_text(wal.log_path(self.root)) or "").splitlines():
            if ln.strip():
                r = json.loads(ln)
                if r.get("t") == "f":
                    self.assertIn("journal", r.get("error", ""))

    def test_prune_command_wal_fields(self):
        """eco prune 接 wal.prune 第三原语：回执带 wal_kept/dropped/torn；
        账行与凭据保留语义不变（在途+窗口内凭据留下）。"""
        self._deposit("先投一笔", key="pk")
        out = cli._DISPATCH["prune"](self.croot, SimpleNamespace())
        self.assertTrue(out["ok"], out)
        self.assertIn("wal_kept", out)
        self.assertIn("wal_dropped", out)
        self.assertIn("wal_torn", out)
        st = wal.status(self.root)
        self.assertEqual(st["pending"], 0, "无在途（已终结）")
        self.assertEqual(st["keys_active"], 1, "窗口内凭据保留")


if __name__ == "__main__":
    unittest.main(verbosity=2)
