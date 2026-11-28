"""双点皮温与相位锚点融合的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.sensing import anchors, thermal  # noqa: E402
from adlight.validation import synthetic  # noqa: E402


class TestCircularMedian(unittest.TestCase):
    def test_across_midnight(self):
        self.assertAlmostEqual(anchors.circular_median([23.5, 0.5]), 0.0, places=6)

    def test_plain(self):
        self.assertAlmostEqual(anchors.circular_median([2.0, 3.0, 4.0]), 3.0, places=6)


class TestThermal(unittest.TestCase):
    def setUp(self):
        self.s = synthetic.make_subject(
            nights=5,
            bed_clock=22.0,
            duration=8.5,
            true_cbtmin_clock=3.5,
            with_thermal=True,
        )
        self.d = thermal.dpg(self.s.distal, self.s.proximal)

    def test_dgp_amplitude_gate(self):
        diag = thermal.diagnose(
            self.s.distal, self.s.proximal, self.d, sleep=(0.0, 8.5), wake=8.5
        )
        self.assertTrue(diag.usable)
        self.assertGreater(diag.night_minus_day, 0.4)
        self.assertGreater(diag.amplitude_c, 0.8)

    def test_swapped_channels_fail_direction(self):
        diag = thermal.diagnose(
            self.s.proximal, self.s.distal, thermal.dpg(self.s.proximal, self.s.distal),
            sleep=(0.0, 8.5), wake=8.5,
        )
        self.assertFalse(diag.direction_ok)

    def test_estimates_recover_true_cbtmin(self):
        est = thermal.thermal_estimate(
            self.s.distal,
            self.s.proximal,
            sleep_start=0.0,
            sleep_end=8.5,
            wake=8.5,
            bed_clock=22.0,
        )
        self.assertEqual(len(est), 2)
        for e in est:
            err = min(abs(e.cbtmin - 3.5), 24 - abs(e.cbtmin - 3.5))
            self.assertLess(err, 1.5, f"{e.method} 偏差过大：{e.cbtmin}")

    def test_two_branches_are_consistent(self):
        est = thermal.thermal_estimate(
            self.s.distal, self.s.proximal, sleep_start=0.0, sleep_end=8.5, wake=8.5, bed_clock=22.0
        )
        gap = abs(((est[0].cbtmin - est[1].cbtmin) + 12) % 24 - 12)
        self.assertLessEqual(gap, 1.5)


class TestFusion(unittest.TestCase):
    def _est(self, cbtmin, sigma, family, method="m"):
        return anchors.AnchorEstimate(cbtmin=cbtmin, sigma=sigma, family=family, method=method)

    def test_consistent_fusion_shrinks_sigma(self):
        fused = anchors.fuse([self._est(3.0, 1.45, "behavioral"), self._est(3.2, 0.6, "thermal")])
        self.assertTrue(fused.consistent)
        self.assertLess(fused.sigma, 0.6)

    def test_inconsistent_falls_back_to_best_family(self):
        fused = anchors.fuse([self._est(2.0, 1.45, "behavioral"), self._est(5.0, 0.6, "thermal")])
        self.assertFalse(fused.consistent)
        self.assertGreater(fused.sigma, 0.6)

    def test_single_family_flags_unproven(self):
        fused = anchors.fuse([self._est(3.0, 1.45, "behavioral")])
        self.assertTrue(any("无跨族校验" in n for n in fused.notes))


class TestBehavioral(unittest.TestCase):
    def test_fixed_conversion_uses_duration(self):
        a = anchors.behavioral_estimate([anchors.SleepNight(bed=22.0, wake=30.0)])
        b = anchors.behavioral_estimate([anchors.SleepNight(bed=22.0, wake=26.0)])
        # 睡眠更短 → 换算出的 CBTmin 更早（这正是偏倚与表型同向的来源）
        self.assertLess(b.cbtmin % 24, a.cbtmin % 24)


if __name__ == "__main__":
    unittest.main()
