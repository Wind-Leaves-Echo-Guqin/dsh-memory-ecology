#!/usr/bin/env python3
"""M3-G3-3 · 三因子 salience decay 的参数守卫钉子集（2026-11-17 评审）。

评审残留项：half_life_for 有 v>0 守卫，DECAY_SIGMA/DECAY_PI 经 _f 只做
float coerce 直通——σ 负得够大时 access_factor 可 <1 甚至 ≤0，salience
负值/归零，门④ 排序语义静默翻转且无账面提示。本文件钉：
  1. DECAY_SIGMA/DECAY_PI 负值 → 回缺省（正性守卫，_f）；
  2. σ/π=0 是合法的「该因子关掉」，放行不回缺省；
  3. 守卫下 salience 恒 ≥ time_factor（三因子皆不缩小时间项）——门④ 排序
     语义不再可能被配置静默翻转；
  4. half_life_for 的 v>0 守卫（既有行为，顺带钉防回归）。

断言口径注记：全部走显式 age 的纯函数（decay.salience/_f），不吃
salience_of 的 days_between 现调 datetime.now()——同参两次调用差 ~1e-13
的时钟噪声（review_order docstring 记的在案问题）会把相等断言拆红。

运行：python tests/test_decay.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import decay  # noqa: E402

AGE = 45.0                       # 显式 age（天）：纯函数口径，时钟噪声出场
HL = decay.HALF_LIFE_DEFAULTS["semantic"]


def _sal(access: int, poignancy, sigma: float, pi: float) -> float:
    return decay.salience(AGE, access, poignancy, HL, sigma=sigma, pi=pi)


class GuardTest(unittest.TestCase):
    """配置守卫：负 σ/π fail-closed 回缺省，零值放行。"""

    def test_negative_sigma_falls_back_to_default(self):
        cfg = {"DECAY_SIGMA": "-5.0"}
        # 负 σ 不再直通：守卫回缺省（旧实现 access=200 封顶处
        # 1-5·log1p(200)≈-16.1，salience 变号，门④ 排序静默翻转）
        self.assertEqual(decay._f(cfg, "DECAY_SIGMA", decay.SIGMA), decay.SIGMA)
        self.assertEqual(
            _sal(200, 0.0, decay._f(cfg, "DECAY_SIGMA", decay.SIGMA), decay.PI),
            _sal(200, 0.0, decay.SIGMA, decay.PI))

    def test_negative_pi_falls_back_to_default(self):
        cfg = {"DECAY_PI": "-2.0"}
        # π=-2 + poignancy=1 → poignancy_factor=-1（负 salience）——守卫回缺省
        self.assertEqual(decay._f(cfg, "DECAY_PI", decay.PI), decay.PI)
        self.assertEqual(
            _sal(0, 1.0, decay.SIGMA, decay._f(cfg, "DECAY_PI", decay.PI)),
            _sal(0, 1.0, decay.SIGMA, decay.PI))

    def test_zero_sigma_and_pi_are_legal_off(self):
        # σ/π=0 =「该因子关掉」，是合法配置值——放行，不回缺省
        self.assertEqual(decay._f({"DECAY_SIGMA": "0"}, "DECAY_SIGMA",
                                  decay.SIGMA), 0.0)
        self.assertEqual(decay._f({"DECAY_PI": "0"}, "DECAY_PI", decay.PI), 0.0)
        # 关掉后 access/poignancy 因子恰为 1，salience 退化为纯时间项
        self.assertEqual(_sal(200, 1.0, 0.0, 0.0),
                         decay.time_factor(AGE, HL))
        self.assertEqual(_sal(0, 0.0, 0.0, 0.0),
                         decay.time_factor(AGE, HL))

    def test_bad_values_still_fall_back(self):
        # 既有 coerce 纪律不因守卫回归：非数值串回缺省
        self.assertEqual(decay._f({"DECAY_SIGMA": "abc"}, "DECAY_SIGMA",
                                  decay.SIGMA), decay.SIGMA)
        self.assertEqual(decay._f({"DECAY_PI": None}, "DECAY_PI",
                                  decay.PI), decay.PI)

    def test_salience_never_below_time_factor(self):
        # 守卫的语义面：合法配置域内三因子皆不缩小时间项——门④「最不显著先走」
        # 的单调性不被配置翻转
        for sigma in (0.0, 0.10, 0.25):
            for pi in (0.0, 1.0, 2.0):
                s = _sal(200, 1.0, sigma, pi)
                t = decay.time_factor(AGE, HL)
                self.assertGreaterEqual(s, t,
                                        "σ=%s π=%s：salience < time_factor"
                                        % (sigma, pi))

    def test_half_life_guard_unchanged(self):
        # half_life_for 既有 v>0 守卫（评审引 :64）——顺带钉防回归
        cfg = {"DECAY_HALF_LIFE_SEMANTIC": "0"}
        self.assertEqual(decay.half_life_for("semantic", cfg),
                         decay.HALF_LIFE_DEFAULTS["semantic"])
        cfg = {"DECAY_HALF_LIFE_SEMANTIC": "-30"}
        self.assertEqual(decay.half_life_for("semantic", cfg),
                         decay.HALF_LIFE_DEFAULTS["semantic"])


if __name__ == "__main__":
    unittest.main()
