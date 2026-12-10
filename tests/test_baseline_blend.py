"""个体基线融合（B 与 Y 的逆方差加权）：单测。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision.planner import PhaseBaseline, blend_phase, build_baseline  # noqa: E402


class TestBuildBaseline(unittest.TestCase):
    def test_needs_min_nights(self):
        self.assertIsNone(build_baseline([3.5] * 6))

    def test_sigma_is_random_part_over_sqrt_n(self):
        b = build_baseline([3.5] * 7)
        self.assertIsNotNone(b)
        self.assertAlmostEqual(b.sigma, DEFAULT_CONFIG.anchor.sigma_behavioral / 7 ** 0.5, places=6)
        self.assertEqual(b.n_nights, 7)

    def test_median_crosses_midnight(self):
        b = build_baseline([23.9, 0.1] * 4)  # 8 夜
        self.assertIsNotNone(b)
        self.assertAlmostEqual(b.cbtmin_clock % 24, 0.0, places=6)

    def test_rejects_when_sigma_too_large(self):
        # 6 夜 σ=0.592 > max_sigma 0.55；用 7 夜但把 max_sigma 调小来验证边界
        from dataclasses import replace
        cfg = replace(DEFAULT_CONFIG, baseline=replace(DEFAULT_CONFIG.baseline, max_sigma=0.1))
        self.assertIsNone(build_baseline([3.5] * 7, cfg=cfg))


class TestBlendPhase(unittest.TestCase):
    def base(self, sigma: float = 0.39, clock: float = 3.5) -> PhaseBaseline:
        return PhaseBaseline(cbtmin_clock=clock, sigma=sigma, n_nights=14)

    def test_no_baseline_uses_yesterday(self):
        r = blend_phase(None, 4.2, 1.45)
        self.assertEqual(r.mode, "yesterday_only")
        self.assertAlmostEqual(r.phase, 4.2)
        self.assertAlmostEqual(r.w_yesterday, 1.0)

    def test_equal_sigma_is_half_half(self):
        r = blend_phase(self.base(sigma=1.45), 5.5, 1.45)
        self.assertAlmostEqual(r.w_yesterday, 0.5, places=6)
        self.assertAlmostEqual(r.phase, 4.5, places=6)

    def test_baseline_dominates_when_yesterday_noisy(self):
        r = blend_phase(self.base(sigma=0.39), 5.5, 1.45)
        self.assertGreaterEqual(r.w_baseline, 0.8)
        self.assertAlmostEqual(r.w_baseline + r.w_yesterday, 1.0, places=9)
        # 昨日权重有下限，不会趋近 0
        self.assertGreaterEqual(r.w_yesterday, DEFAULT_CONFIG.baseline.yesterday_weight_floor - 1e-9)

    def test_event_hint_takes_fast_path(self):
        r = blend_phase(self.base(), 6.0, 1.45, event_hint=True)
        self.assertEqual(r.mode, "change")
        self.assertAlmostEqual(r.w_yesterday, DEFAULT_CONFIG.baseline.change_weight, places=6)

    def test_repeated_anomaly_takes_fast_path(self):
        b = self.base()
        two = blend_phase(b, 9.0, 1.45, consecutive_anomalies=1)
        three = blend_phase(b, 9.0, 1.45, consecutive_anomalies=2)
        self.assertEqual(two.mode, "blended")
        self.assertEqual(three.mode, "change")

    def test_small_delta_stays_blended(self):
        r = blend_phase(self.base(), 3.6, 1.45)
        self.assertEqual(r.mode, "blended")

    def test_wraps_across_midnight(self):
        r = blend_phase(self.base(clock=23.5), 0.5, 1.45)
        self.assertAlmostEqual(r.delta, 1.0, places=6)
        self.assertGreater(r.phase % 24, 23.0)

    def test_non_positive_sigma_falls_back_to_baseline(self):
        r = blend_phase(self.base(), 6.0, 0.0)
        self.assertEqual(r.mode, "baseline_only")
        self.assertAlmostEqual(r.phase, 3.5)


if __name__ == "__main__":
    unittest.main()
