#!/usr/bin/env python3
"""⑱ A/B 框架面契约断言集（M4-G3 评审必改补钉）—— 蓝图 ⑱ 判据的可执行钉子。

用法：
    python tests/test_ab_agent.py          # 全部
    python tests/test_ab_agent.py -v
    python tests/test_ab_agent.py -k Pin

分组：
  T-Criteria  evaluate_ab 判据边界（阈值被人改动必须翻红）：Δpp 恰 +15、
              token 比恰 0.70、判据比对取**未取整原值**（round 后的展示值在
              阈值边界假红/假绿——1/6 处 round(4) 曾翻成 0.1667>1/6，
              14.996pp 曾被 round(2) 抬成 15.0）双边界钉死；空任务表不编数、
              未知 dim 显式 ValueError、faithfulness 不降
  T-PinGate   pin 门 fail-closed（run() 内联门的两个方向）：非 pinned 态
              judge_pinned_pass 红 ∧ trial_run=true ∧ passed 红（其余判据全
              绿也不放行）；pinned 态 trial_run=false——pin 账走 mock 单点
              （真实 _judge_pin 依赖仓库 git 历史形态，属 freeze-check/
              task-continuation 直跑职责，本套件只钉门本身）
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

from evals import ab_agent  # noqa: E402
from evals import task_continuation as tc  # noqa: E402


def _rows(n: int, k: int, tokens: int = 1, key: str = "success") -> list[dict]:
    """n 行、前 k 行命中（success/faithful 账行；token 面另传）。"""
    return [{key: i < k, "tokens": tokens} for i in range(n)]


class TestCriteriaBoundaries(unittest.TestCase):
    """判据边界钉子：阈值漂移/取整回潮任一发生必红。"""

    def test_delta_pp_exactly_at_threshold_passes(self):
        # 冷 4/10=0.40，记忆 11/20=0.55 → Δpp 恰 +15.0（≥ 含边界，判过）。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(10, 4),
                                       mem_rows=_rows(20, 11))
        self.assertTrue(account["success_pp_delta_pass"])
        self.assertEqual(account["success_delta_pp"], 15.0)

    def test_delta_pp_just_below_threshold_fails_unrounded(self):
        # 冷 801/2000=0.4005，记忆 1101/2000=0.5505 → 原值 Δ=14.99…pp（<15 判
        # 红），round(2) 后的展示值 15.0 曾把这条抬成假绿——判据必须比原值。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(2000, 801),
                                       mem_rows=_rows(2000, 1101))
        self.assertFalse(account["success_pp_delta_pass"])
        self.assertEqual(account["success_delta_pp"], 15.0)   # 展示值仍取整
        self.assertFalse(account["passed"])

    def test_token_ratio_exactly_at_threshold_passes(self):
        # 记忆/冷 = 700/1000 恰 0.70（≤ 含边界，判过）。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(10, 0, tokens=1000),
                                       mem_rows=_rows(10, 0, tokens=700))
        self.assertTrue(account["token_ratio_pass"])
        self.assertEqual(account["token_ratio"], 0.7)

    def test_token_ratio_just_above_threshold_fails_unrounded(self):
        # 175010/250000 = 0.70004（>0.70 判红）；round(4)=0.7 曾把这条放成
        # 假绿——判据必须比原值。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(10, 0, tokens=250000),
                                       mem_rows=_rows(10, 0, tokens=175010))
        self.assertFalse(account["token_ratio_pass"])
        self.assertEqual(account["token_ratio"], 0.7)         # 展示值仍取整
        self.assertFalse(account["passed"])

    def test_xafs_sixth_boundary_judged_unrounded(self):
        # ㊺ 判据 1/6 边界（docstring 记载的假红原案）：1000/6000 恰 1/6，原值
        # ≤1/6 判过；round(4)=0.1667>1/6 曾把这条翻成假红。
        account = ab_agent.evaluate_ab("xafs",
                                       cold_rows=_rows(10, 10, tokens=6000),
                                       mem_rows=_rows(10, 10, tokens=1000))
        self.assertTrue(account["token_ratio_pass"])
        self.assertEqual(account["token_ratio"], 0.1667)      # 展示值仍取整

    def test_empty_task_table_does_not_fabricate(self):
        # 空表不编数：rate=None → 判据全不过（passed=False）。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=[], mem_rows=[])
        self.assertIsNone(account["cold_success_rate"])
        self.assertFalse(account["passed"])

    def test_unknown_dim_rejected(self):
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("no-such-dim", cold_rows=[], mem_rows=[])

    def test_poignancy_faithfulness_not_worse(self):
        # ㊻ faithfulness 不降：持平过、降档红。
        eq = ab_agent.evaluate_ab("poignancy", cold_rows=_rows(10, 8, key="faithful"),
                                  mem_rows=_rows(10, 8, key="faithful"))
        self.assertTrue(eq["faithfulness_not_worse_pass"])
        worse = ab_agent.evaluate_ab("poignancy", cold_rows=_rows(10, 8, key="faithful"),
                                     mem_rows=_rows(10, 7, key="faithful"))
        self.assertFalse(worse["faithfulness_not_worse_pass"])
        self.assertFalse(worse["passed"])


class TestPinGate(unittest.TestCase):
    """pin 门 fail-closed（run() 内联门的两个方向；pin 账 mock 单点）。"""

    def _run_with_pin(self, state: str) -> dict:
        fake_pin = {"judge_sha256": "0" * 64, "state": state, "why": "test",
                    "checks": {}}
        base = Path(tempfile.mkdtemp(prefix="eco-ab-agent-test-"))
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        with mock.patch.object(tc, "_judge_pin", return_value=fake_pin):
            return ab_agent.run(root=base / "sandbox", out_dir=base / "receipts",
                                limit=1)

    def test_non_pinned_state_is_red_and_trial(self):
        # 红态（drifted）：其余判据即便全绿，pin 门也红——passed=False ∧
        # trial_run=true（试跑口径，达成宣称只认 pinned）。
        record = self._run_with_pin("drifted")
        c = record["criteria"]
        self.assertFalse(c["judge_pinned_pass"])
        self.assertFalse(c["passed"])
        self.assertTrue(record["trial_run"])
        self.assertEqual(record["judge"]["state"], "drifted")

    def test_pinned_state_is_formal(self):
        # 绿态（pinned）：trial_run=false，pin 门不拦（A/B 判据自身另判）。
        record = self._run_with_pin("pinned")
        c = record["criteria"]
        self.assertTrue(c["judge_pinned_pass"])
        self.assertFalse(record["trial_run"])
        self.assertEqual(record["judge"]["state"], "pinned")


if __name__ == "__main__":
    import os
    for key in ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND",
                "MEMORY_ECOLOGY_TOKENIZER", "MEMORY_ECOLOGY_MODELS"):
        os.environ.pop(key, None)
    os.environ["DSH_HOME"] = tempfile.mkdtemp(prefix="eco-ab-agent-tests-")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw/管道下可能没有 reconfigure
            pass
    unittest.main(verbosity=2)
