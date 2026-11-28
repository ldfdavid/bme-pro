"""cosinor 拟合与圆周统计的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.sensing.phase import cosinor, wrap_hours  # noqa: E402
from adlight.sensing.phase.cosinor import bootstrap_acrophase_ci, circular_diff, circular_mean  # noqa: E402


def make_signal(acrophase=15.5, amplitude=0.8, mesor=0.4, noise=0.0, n=24 * 14, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=float)  # 小时，跨多日
    y = mesor + amplitude * np.cos(2 * np.pi * (t - acrophase) / 24.0)
    if noise:
        y = y + rng.normal(0, noise, n)
    return t, y


class TestCosinor(unittest.TestCase):
    def test_recovers_known_phase(self):
        t, y = make_signal(acrophase=15.5, amplitude=0.8, mesor=0.4)
        fit = cosinor(t, y)
        self.assertAlmostEqual(fit.acrophase, 15.5, places=3)
        self.assertAlmostEqual(fit.amplitude, 0.8, places=3)
        self.assertAlmostEqual(fit.mesor, 0.4, places=3)
        self.assertGreater(fit.r2, 0.999)

    def test_phase_wraps_past_midnight(self):
        t, y = make_signal(acrophase=2.0)
        fit = cosinor(t, y)
        self.assertAlmostEqual(fit.acrophase, 2.0, places=3)

    def test_handles_nan(self):
        t, y = make_signal(acrophase=9.0)
        y = y.copy()
        y[::7] = np.nan
        fit = cosinor(t, y)
        self.assertAlmostEqual(fit.acrophase, 9.0, places=2)

    def test_too_few_samples_raises(self):
        with self.assertRaises(ValueError):
            cosinor(np.arange(3.0), np.ones(3))


class TestCircular(unittest.TestCase):
    def test_wrap(self):
        self.assertAlmostEqual(float(wrap_hours(np.array([25.0]))[0]), 1.0)
        self.assertAlmostEqual(float(wrap_hours(np.array([-1.0]))[0]), -1.0)
        self.assertAlmostEqual(float(wrap_hours(np.array([12.0]))[0]), -12.0)

    def test_circular_diff_across_midnight(self):
        self.assertAlmostEqual(circular_diff(0.5, 23.5), 1.0)
        self.assertAlmostEqual(circular_diff(23.5, 0.5), -1.0)

    def test_circular_mean(self):
        self.assertAlmostEqual(circular_mean(np.array([23.5, 0.5])), 0.0, places=6)


class TestBootstrapCI(unittest.TestCase):
    def test_ci_covers_true_phase(self):
        t, y = make_signal(acrophase=14.0, noise=0.05, n=24 * 7)
        lo, hi = bootstrap_acrophase_ci(t, y, n_boot=150, seed=1)
        width = (hi - lo) % 24.0
        center = (lo + width / 2) % 24.0
        self.assertLess(abs(float(wrap_hours(np.array([14.0 - center]))[0])), 1.0)


if __name__ == "__main__":
    unittest.main()
