"""质量分级与观测权重 λ 的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight import quality  # noqa: E402


class TestMissingRate(unittest.TestCase):
    def test_all_present(self):
        self.assertEqual(quality.missing_rate(np.ones(10)), 0.0)

    def test_half_missing(self):
        x = np.array([1.0, np.nan] * 5)
        self.assertAlmostEqual(quality.missing_rate(x), 0.5)


class TestGrade(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(quality.grade(0.00), "A")
        self.assertEqual(quality.grade(0.09), "A")
        self.assertEqual(quality.grade(0.10), "B")
        self.assertEqual(quality.grade(0.29), "B")
        self.assertEqual(quality.grade(0.30), "C")
        self.assertEqual(quality.grade(0.49), "C")
        self.assertEqual(quality.grade(0.50), "D")
        self.assertEqual(quality.grade(0.95), "D")


class TestWeight(unittest.TestCase):
    def test_perfect_data_near_one(self):
        self.assertGreaterEqual(quality.observation_weight(0.0, 1.0, 0.0), 0.99)

    def test_dee_is_zero(self):
        self.assertEqual(quality.observation_weight(0.8), 0.0)

    def test_floor_for_non_dee(self):
        # 接近 50% 缺失但仍是 C 级：不得低于 0.05
        lam = quality.observation_weight(0.499, agreement=0.0, zero_var_ratio=1.0)
        self.assertGreaterEqual(lam, quality.LAMBDA_FLOOR)
        self.assertLess(lam, 0.2)

    def test_monotone_in_missing_rate(self):
        rates = np.linspace(0.0, 0.45, 10)
        weights = [quality.observation_weight(float(r)) for r in rates]
        for a, b in zip(weights, weights[1:]):
            self.assertGreaterEqual(a + 1e-12, b)

    def test_agreement_lowers_weight(self):
        high = quality.observation_weight(0.2, agreement=1.0)
        low = quality.observation_weight(0.2, agreement=0.0)
        self.assertGreater(high, low)


class TestZeroVariance(unittest.TestCase):
    def test_stuck_sensor_detected(self):
        x = np.concatenate([np.random.default_rng(0).normal(size=100), np.zeros(200), np.ones(100)])
        ratio = quality.zero_variance_ratio(x, min_run=30)
        self.assertAlmostEqual(ratio, 300 / 400, places=3)

    def test_no_long_run(self):
        rng = np.random.default_rng(1)
        x = rng.normal(size=200)
        self.assertLess(quality.zero_variance_ratio(x, min_run=30), 0.1)


class TestChannelAgreement(unittest.TestCase):
    def test_identical_channels_full_agreement(self):
        rng = np.random.default_rng(2)
        x = rng.normal(size=300)
        self.assertAlmostEqual(quality.channel_agreement(x, x), 1.0, places=6)

    def test_opposite_channels_no_agreement(self):
        rng = np.random.default_rng(3)
        x = rng.normal(size=300)
        self.assertLess(quality.channel_agreement(x, -x), 0.1)


class TestAssess(unittest.TestCase):
    def test_report_fields(self):
        rng = np.random.default_rng(4)
        activity = rng.normal(size=500)
        activity[:40] = np.nan
        rep = quality.assess(activity)
        self.assertEqual(rep.grade, "A")
        self.assertTrue(rep.updatable)
        self.assertAlmostEqual(rep.missing_rate, 0.08, places=6)

    def test_dee_not_updatable(self):
        activity = np.full(100, np.nan)
        rep = quality.assess(activity)
        self.assertEqual(rep.grade, "D")
        self.assertFalse(rep.updatable)


if __name__ == "__main__":
    unittest.main()
