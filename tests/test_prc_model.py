"""双高斯 PRC 模型与剂量反解的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision import prc_model as prc  # noqa: E402


class TestShape(unittest.TestCase):
    def test_peaks(self):
        self.assertTrue(prc.shape(prc.DEFAULT_CONFIG.prc.advance_peak) < -0.8)
        self.assertTrue(prc.shape(prc.DEFAULT_CONFIG.prc.delay_peak) > 0.5)

    def test_zero_near_cbtmin(self):
        # CBTmin 邻域乘性窗把相移压到接近 0
        self.assertLess(abs(prc.shape(0.2)), 0.02)
        self.assertLess(abs(prc.shape(23.8)), 0.02)

    def test_periodic(self):
        self.assertAlmostEqual(prc.shape(3.7), prc.shape(27.7), places=9)

    def test_dead_zone_is_flat(self):
        # 无治疗窗内相移应当很小（不是严格为 0，但远小于峰）
        self.assertLess(abs(prc.shape(11.0)), 0.05)

    def test_sensitivity_sign(self):
        # 前移峰左肩（更早）斜率应为负：把给光点提前 → 前移量更大
        self.assertLess(prc.sensitivity(2.5), 0.0)
        # 前移峰右肩（更晚）斜率应为正：往后挪 → 前移量变小
        self.assertGreater(prc.sensitivity(5.5), 0.0)


class TestDose(unittest.TestCase):
    def test_saturation_bound(self):
        self.assertEqual(prc.saturation(0.0, 3.0), 0.0)
        self.assertAlmostEqual(prc.saturation(3.0, 3.0), 0.5)

    def test_inverse_roundtrip(self):
        tau = 3.7
        for target in (-0.1, -0.3, -0.45):
            dose = prc.inverse_dose(tau, target)
            self.assertIsNotNone(dose)
            self.assertAlmostEqual(prc.phase_shift(tau, dose), target, places=6)

    def test_inverse_wrong_direction_is_none(self):
        # 前移峰处要求延迟：物理上不可达
        self.assertIsNone(prc.inverse_dose(3.7, 0.3))

    def test_inverse_beyond_saturation_is_none(self):
        # 目标超过 K=1 时的极限相移 → 物理不可达，返回 None
        # （剂量超单次上限由 planner 按上限截断，不是在这里剔除）
        self.assertIsNone(prc.inverse_dose(3.7, -5.0))


class TestCurve(unittest.TestCase):
    def test_sample_count_and_flags(self):
        pts = prc.sample_curve(15)
        self.assertEqual(len(pts), 96)
        self.assertTrue(any(p.in_dead_zone for p in pts))
        self.assertTrue(any(p.near_cbtmin for p in pts))

    def test_zero_crossing_inside_dead_zone(self):
        _, _, zero = prc.peak_times()
        self.assertIsNotNone(zero)
        self.assertTrue(8.0 <= zero <= 14.0)


if __name__ == "__main__":
    unittest.main()
