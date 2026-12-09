"""块自助法与圆周统计的单元测试（对应 plan.md B3）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.validation import bootstrap  # noqa: E402


class TestCircularMean(unittest.TestCase):
    def test_wraps_across_midnight(self):
        # 23.8 与 0.2 的圆周均值应落在 0 点附近，而不是 12 点
        mean = bootstrap.circular_mean([23.8, 0.2])
        self.assertLess(min(mean, 24 - mean), 1e-6)

    def test_ignores_nan(self):
        self.assertAlmostEqual(bootstrap.circular_mean([3.0, np.nan, 3.0]), 3.0, places=6)

    def test_empty_is_nan(self):
        self.assertTrue(np.isnan(bootstrap.circular_mean([])))


class TestBlockIndices(unittest.TestCase):
    def test_length_and_bounds(self):
        rng = np.random.default_rng(1)
        for n, block in [(7, 1), (7, 2), (10, 3), (1, 2)]:
            idx = bootstrap.block_indices(n, block, rng)
            self.assertEqual(len(idx), n)
            self.assertTrue(np.all(idx >= 0) and np.all(idx < n))

    def test_starts_are_block_aligned(self):
        rng = np.random.default_rng(2)
        idx = bootstrap.block_indices(10, 2, rng)
        # 重采样后的序列由完整块拼成：相邻元素要么连续，要么是一个新块的起点
        for prev, cur in zip(idx[:-1], idx[1:]):
            self.assertTrue(cur == prev + 1 or cur % 2 == 0)

    def test_rejects_bad_block(self):
        with self.assertRaises(ValueError):
            bootstrap.block_indices(5, 0, np.random.default_rng(0))


class TestBootstrapPhase(unittest.TestCase):
    def test_constant_values_give_degenerate_interval(self):
        center, lo, hi = bootstrap.block_bootstrap_phase([3.0] * 6, n_boot=50, seed=0)
        self.assertAlmostEqual(center, 3.0, places=6)
        self.assertAlmostEqual(bootstrap.ci_width(lo, hi), 0.0, places=6)

    def test_interval_contains_center_and_covers_most_values(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        center, lo, hi = bootstrap.block_bootstrap_phase(values, block=1, n_boot=500, seed=0)
        self.assertTrue(bootstrap.phase_coverage(center, lo, hi))
        self.assertTrue(1.0 <= bootstrap.ci_width(lo, hi) <= 5.0)

    def test_interval_may_wrap_midnight(self):
        values = [23.2, 23.6, 0.0, 0.4, 0.8, 23.9, 0.2]
        center, lo, hi = bootstrap.block_bootstrap_phase(values, block=2, n_boot=500, seed=3)
        self.assertLess(min(center, 24 - center), 1.5)
        # lo 在 24 点前、hi 在 0 点后（或反之），宽度按圆周展开后为小数
        self.assertLess(bootstrap.ci_width(lo, hi), 6.0)

class TestPhaseCoverage(unittest.TestCase):
    def test_plain_interval(self):
        self.assertTrue(bootstrap.phase_coverage(3.0, 2.0, 4.0))
        self.assertFalse(bootstrap.phase_coverage(5.0, 2.0, 4.0))

    def test_wrapping_interval(self):
        # [23.5, 0.5] 跨 0 点
        self.assertTrue(bootstrap.phase_coverage(23.9, 23.5, 0.5))
        self.assertTrue(bootstrap.phase_coverage(0.2, 23.5, 0.5))
        self.assertFalse(bootstrap.phase_coverage(12.0, 23.5, 0.5))

    def test_nan_is_not_covered(self):
        self.assertFalse(bootstrap.phase_coverage(float("nan"), 1.0, 2.0))


if __name__ == "__main__":
    unittest.main()
