"""误差预算的单元测试：随机误差可平均、系统偏倚不可平均。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.validation import error_budget as eb  # noqa: E402
from adlight.validation import metrics  # noqa: E402


class TestSigma(unittest.TestCase):
    def test_random_term_shrinks_with_nights(self):
        self.assertGreater(eb.tau_sigma(0.0, 1.0, 1), eb.tau_sigma(0.0, 1.0, 4))

    def test_bias_is_a_floor(self):
        floor = 2.0
        for n in (1, 7, 30, 365):
            self.assertGreaterEqual(eb.tau_sigma(floor, 1.45, n), floor)

    def test_asymptote_equals_bias(self):
        self.assertAlmostEqual(eb.tau_sigma(1.5, 1.45, 10_000), 1.5, places=3)


class TestLoss(unittest.TestCase):
    def test_monotone(self):
        self.assertLess(eb.amplitude_loss(0.5), eb.amplitude_loss(1.5))

    def test_zero_error_zero_loss(self):
        self.assertAlmostEqual(eb.amplitude_loss(0.0), 0.0)

    def test_known_value(self):
        # e = 2 h、峰宽 σ = 2 h → 1 − exp(−0.5) ≈ 39.3%
        self.assertAlmostEqual(eb.amplitude_loss(2.0), 1 - 2.718281828 ** -0.5, places=6)


class TestNightsNeeded(unittest.TestCase):
    def test_small_bias_needs_few_nights(self):
        n = eb.nights_needed(0.0, 1.45, 0.10)
        self.assertIsNotNone(n)
        self.assertLess(n, 10)

    def test_large_bias_impossible(self):
        self.assertIsNone(eb.nights_needed(2.0, 1.45, 0.10))

    def test_stopping_nights_formula(self):
        self.assertAlmostEqual(eb.stopping_nights(1.5, 1.5), 9.0)


class TestMessage(unittest.TestCase):
    def test_message_mentions_calibration_when_bias_large(self):
        self.assertIn("标定", eb.bias_floor_message(3.0))

    def test_boundary_at_e_max(self):
        """0.92 ≥ e_max(0.9181) 走「任何夜数达不到」；0.91 走加夜分支。"""
        e_max = eb.E_MAX_10PCT
        self.assertAlmostEqual(e_max, np.sqrt(-8.0 * np.log(0.9)), places=6)
        impossible = eb.bias_floor_message(0.92)
        self.assertIn("任何夜数都达不到", impossible)
        self.assertIn("标定", impossible)
        feasible = eb.bias_floor_message(0.91)
        self.assertIn("夜后加夜不再划算", feasible)
        # 0.3 分界保留：0.3 及以下判「可忽略」
        self.assertIn("可忽略", eb.bias_floor_message(0.3))

    def test_small_bias_branch_ignorable(self):
        self.assertIn("可忽略", eb.bias_floor_message(0.1))


class TestPeakSigmaFollowsConfig(unittest.TestCase):
    def test_peak_sigma_reads_config(self):
        """PEAK_SIGMA 单一真相源：等于 config.prc.sigma，不复制字面量。"""
        self.assertEqual(eb.PEAK_SIGMA, DEFAULT_CONFIG.prc.sigma)

    def test_default_amplitude_loss_uses_peak_sigma(self):
        # 默认参数走 PEAK_SIGMA：e = σ_peak → 1 − exp(−0.5)
        self.assertAlmostEqual(
            eb.amplitude_loss(eb.PEAK_SIGMA), 1 - np.exp(-0.5), places=6
        )


class TestErrorLightRate(unittest.TestCase):
    """错误给光率分母修正：分母 = 期望给光（expected）的决策日。"""

    def test_denominator_is_expected_days(self):
        err = np.array([2.0, 0.5, 2.0, 0.5])  # 第 1、3 天超 90 min 阈值
        expected = np.array([True, True, True, False])
        # 期望给光日 3 天，其中 2 天超阈值 → 2/3
        self.assertAlmostEqual(metrics.error_light_rate(err, expected=expected), 2 / 3, places=6)
        # 旧分母（全部 4 天）会得到 2/4：验证分母确实收窄到 expected
        self.assertNotAlmostEqual(metrics.error_light_rate(err, expected=expected), 0.5, places=6)

    def test_no_expected_days_is_nan(self):
        err = np.array([2.0, 0.5])
        expected = np.array([False, False])
        out = metrics.error_light_rate(err, expected=expected)
        self.assertTrue(np.isnan(out))  # 无期望给光日，指标无定义

    def test_legacy_keyword_still_accepted(self):
        err = np.array([2.0, 0.5])
        ok = np.array([True, True])
        self.assertAlmostEqual(metrics.error_light_rate(err, prescribed=ok), 0.5, places=6)


if __name__ == "__main__":
    unittest.main()
