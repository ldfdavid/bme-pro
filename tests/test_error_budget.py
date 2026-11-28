"""误差预算的单元测试：随机误差可平均、系统偏倚不可平均。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.validation import error_budget as eb  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
