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
  T-RowContract 臂行结构契约（2026-11-30 评审 correctness 必改）：判据消费键
              （success/tokens/faithful）缺失/None 结构违例 fail-loud——不许
              被 rate() 剔出分母稀释抬分、不许在 sum() 裸 KeyError；全 None
              放行落判据面（不编数）；tokens 必填无豁免。类型/数值域同门
              （2026-12-01 评审必改）：账键严格 bool、tokens 严格 int≥0
              （bool 亦拒）——success=5 吞成 1.0 / tokens=-5 负比假绿的
              类型旁门收掉
  T-PinGate   pin 门 fail-closed（run() 内联门的两个方向）：非 pinned 态
              judge_pinned_pass 红 ∧ trial_run=true ∧ passed 红（其余判据全
              绿也不放行）；pinned 态 trial_run=false——pin 账走 mock 单点
              （真实 _judge_pin 依赖仓库 git 历史形态，属 freeze-check/
              task-continuation 直跑职责，本套件只钉门本身）。limit 切片
              同钉 corpus_min_pass 轴（2026-12-01 评审必改，同 tc 口径：
              切片回执不与正式达成无异）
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

    def test_delta_pp_true_exactly_15pp_passes_counts(self):
        # 2026-12-01 评审复现案：60 任务 25/60 vs 34/60，真值 Δpp 恰=15.00
        # （Decimal 验证，≥ 含边界应判过）——round(4) 后相减被 IEEE 减法噪声
        # （0.5667-0.4167→0.1499…）压成假红；判据走计数精确整比较后必须过。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(60, 25, tokens=1000),
                                       mem_rows=_rows(60, 34, tokens=400))
        self.assertTrue(account["success_pp_delta_pass"])
        self.assertEqual(account["success_delta_pp"], 15.0)
        self.assertTrue(account["passed"])

    def test_delta_pp_just_below_threshold_fails_unrounded(self):
        # 冷 10000/25000=0.4000，记忆 13749/25000=0.54996 → 真值 Δ=14.996pp
        # （<15 判红），round(2) 后的展示值 15.0 曾把这条抬成假绿——判据必须
        # 比未取整原值（计数精确整比较，无取整/减法噪声）。旧钉 801/2000 vs
        # 1101/2000 的真值恰=15pp（≥ 含边界应判过），绿仅靠减法噪声——
        # 2026-12-01 评审必改重写数例：round-then-subtract 回潮时这条必翻绿。
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=_rows(25000, 10000),
                                       mem_rows=_rows(25000, 13749))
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


class TestRowContract(unittest.TestCase):
    """臂行结构契约钉子（2026-11-30 评审 correctness 必改，与 sea/trace 面
    同日「结构化拒收」口径对齐）：判据消费键缺失/None 不许被 rate() 剔出
    分母稀释抬分、也不许在 sum() 裸 KeyError——结构违例 fail-loud。"""

    def test_mixed_none_success_rejected(self):
        # 部分行 success=None（失败写成 None）：旧 rate() 会剔出分母把分母
        # 从 4 变 3 稀释抬分——结构违例必须响，不许咽。
        rows = _rows(3, 3) + [{"success": None, "tokens": 1}]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=rows, mem_rows=_rows(3, 3))

    def test_missing_tokens_key_rejected_not_bare_keyerror(self):
        # 臂行缺 tokens 键：旧路径在 sum(r["tokens"]) 裸 KeyError——现在
        # 在判据入口结构化拒收（ValueError 带臂名与行下标）。
        rows = _rows(3, 3)
        del rows[1]["tokens"]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=_rows(3, 3), mem_rows=rows)

    def test_tokens_none_even_all_rows_rejected(self):
        # tokens 是行契约必填（run_ab docstring）：任一行 None 即违例，
        # 不给「全 None」豁免（sum() 面的 TypeError 同样是裸崩）。
        rows = [{"success": True, "tokens": None} for _ in range(3)]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=rows, mem_rows=rows)

    def test_all_none_success_not_fabricated(self):
        # 全 None 放行（非违例）→ rate=None → 判据不过（空表不编数同款：
        # 没的可测就不编数，fail-closed 落在判据面）。
        rows = [{"success": None, "tokens": 1} for _ in range(3)]
        account = ab_agent.evaluate_ab("task-continuation",
                                       cold_rows=rows, mem_rows=_rows(3, 3))
        self.assertIsNone(account["cold_success_rate"])
        self.assertFalse(account["passed"])

    def test_faithful_key_same_gate(self):
        # ㊻ faithful 消费键同门：None 混行稀释 faithfulness 账同样拒收。
        rows = _rows(3, 3, key="faithful") + [{"faithful": None, "tokens": 1}]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("poignancy",
                                 cold_rows=_rows(3, 3, key="faithful"),
                                 mem_rows=rows)

    def test_non_bool_success_rejected(self):
        # 类型旁门（2026-12-01 评审必改）：success=5 被真值测试吞成
        # mem_success_rate=1.0——账键严格 bool，非 bool 探针同门拒收。
        rows = [{"success": 5, "tokens": 1}]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=rows, mem_rows=_rows(3, 3))

    def test_negative_tokens_rejected(self):
        # 类型旁门（2026-12-01 评审必改）：tokens=-5 曾把 token 比算成负值
        # 还判 pass——tokens 严格 int 且 ≥0，数值域越界同门拒收。
        rows = [{"success": True, "tokens": -5}]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=_rows(3, 3), mem_rows=rows)

    def test_bool_tokens_rejected(self):
        # isinstance(True, int) 的隐式宽放同样拒：布尔顶 token 账会伪造
        # token 面（真值测试恒真 → 比=冷臂同值 → 假绿）。
        rows = [{"success": True, "tokens": True}]
        with self.assertRaises(ValueError):
            ab_agent.evaluate_ab("task-continuation",
                                 cold_rows=_rows(3, 3), mem_rows=rows)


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
        # limit=1 切片同时钉 N≥50 轴（2026-12-01 评审必改，同 tc 口径）：
        # corpus_min_pass 红 ∧ passed 红——切片回执不与正式达成无异。
        record = self._run_with_pin("pinned")
        c = record["criteria"]
        self.assertTrue(c["judge_pinned_pass"])
        self.assertFalse(c["corpus_min_pass"])
        self.assertFalse(c["passed"])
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
