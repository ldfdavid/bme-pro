"""双高斯 PRC 模型与剂量反解的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision import prc_model as prc  # noqa: E402


class TestShape(unittest.TestCase):
    def test_peaks(self):
        # 峰位修订导致（2026-12-10）：前移峰 3.7 → 4.05、后移峰 16.2 →
        # 19.38（Khalsa 2003 原文值，自 config 读取）；峰值幅度断言不变
        self.assertTrue(prc.shape(prc.DEFAULT_CONFIG.prc.advance_peak) < -0.8)
        self.assertTrue(prc.shape(prc.DEFAULT_CONFIG.prc.delay_peak) > 0.5)

    def test_zero_near_cbtmin(self):
        # CBTmin 邻域乘性窗把相移压到接近 0
        self.assertLess(abs(prc.shape(0.2)), 0.02)
        self.assertLess(abs(prc.shape(23.8)), 0.02)

    def test_periodic(self):
        # 峰位修订导致：测试点随新峰位取 4.05（周期性质本身不依赖峰位）
        self.assertAlmostEqual(prc.shape(4.05), prc.shape(28.05), places=9)

    def test_dead_zone_is_flat(self):
        # 无治疗窗内相移应当很小（不是严格为 0，但远小于峰）
        self.assertLess(abs(prc.shape(11.0)), 0.05)

    def test_sensitivity_sign(self):
        # 峰位修订导致：斜率符号判据不变——2.5 在新峰 4.05 的左肩、5.5 在右肩
        # 前移峰左肩（更早）斜率应为负：把给光点提前 → 前移量更大
        self.assertLess(prc.sensitivity(2.5), 0.0)
        # 前移峰右肩（更晚）斜率应为正：往后挪 → 前移量变小
        self.assertGreater(prc.sensitivity(5.5), 0.0)


class TestDose(unittest.TestCase):
    def test_saturation_bound(self):
        self.assertEqual(prc.saturation(0.0, 3.0), 0.0)
        self.assertAlmostEqual(prc.saturation(3.0, 3.0), 0.5)

    def test_inverse_roundtrip(self):
        # 峰位修订导致：反解测试点从前移峰旧值 3.7 移到新值 4.05
        tau = 4.05
        for target in (-0.1, -0.3, -0.45):
            dose = prc.inverse_dose(tau, target)
            self.assertIsNotNone(dose)
            self.assertAlmostEqual(prc.phase_shift(tau, dose), target, places=6)

    def test_inverse_wrong_direction_is_none(self):
        # 峰位修订导致：前移峰新值 4.05 处要求延迟：物理上不可达
        self.assertIsNone(prc.inverse_dose(4.05, 0.3))

    def test_inverse_beyond_saturation_is_none(self):
        # 目标超过 K=1 时的极限相移 → 物理不可达，返回 None
        # （剂量超单次上限由 planner 按上限截断，不是在这里剔除）
        # 峰位修订导致：测试点随新峰位取 4.05
        self.assertIsNone(prc.inverse_dose(4.05, -5.0))


class TestCurve(unittest.TestCase):
    def test_sample_count_and_flags(self):
        pts = prc.sample_curve(15)
        self.assertEqual(len(pts), 96)
        self.assertTrue(any(p.in_dead_zone for p in pts))
        self.assertTrue(any(p.near_cbtmin for p in pts))

    def test_zero_crossing_inside_dead_zone(self):
        _, _, zero = prc.peak_times()
        self.assertIsNotNone(zero)
        # 峰位修订导致：新零点 ≈ 11.8，仍在二分区间 [8, 14] 内
        self.assertTrue(8.0 <= zero <= 14.0)


if __name__ == "__main__":
    unittest.main()
