"""三维分型的边界测试：p90 退化值不得触发碎片化；振幅不可用必须写明。"""

from __future__ import annotations

import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision.phenotyping import DirectionInput, FeatureInput, phenotype  # noqa: E402


def features(*, waso: float = 20.0, waso_p90: float = 30.0,
             awakenings: float = 6.0, awakenings_p90: float = 8.0,
             nap: float = 10.0, nap_p90: float = 20.0) -> FeatureInput:
    """构造三维都在阈值内的基线输入，测试只改一个字段。"""
    return FeatureInput(
        sleep_efficiency=0.9,
        sleep_efficiency_baseline=0.9,
        waso_min=waso,
        waso_p90=waso_p90,
        awakenings=awakenings,
        awakenings_p90=awakenings_p90,
        nap_min=nap,
        nap_p90=nap_p90,
        amplitude=1.0,
        amplitude_baseline=1.0,
    )


class TestP90Boundary(unittest.TestCase):
    def test_equal_to_p90_is_not_fragmented(self):
        direction = DirectionInput(offset_hours=0.0, spread_hours=1.0)
        key, reasons = phenotype(direction, features(nap=20.0, nap_p90=20.0))
        self.assertEqual(key, "stable")
        self.assertNotIn("日间小睡超本人 90 分位", reasons)

    def test_above_p90_is_fragmented(self):
        direction = DirectionInput(offset_hours=0.0, spread_hours=1.0)
        key, reasons = phenotype(direction, features(nap=21.0, nap_p90=20.0))
        self.assertEqual(key, "fragmented")
        self.assertIn("日间小睡超本人 90 分位", reasons)

    def test_zero_p90_is_disabled(self):
        direction = DirectionInput(offset_hours=0.0, spread_hours=1.0)
        key, reasons = phenotype(direction, features(nap=21.0, nap_p90=0.0))
        self.assertEqual(key, "stable")
        self.assertNotIn("日间小睡超本人 90 分位", reasons)


class TestAmplitudeUnavailable(unittest.TestCase):
    """#35 第 3 条：振幅不可用不得写「三维均在阈内」。"""

    def test_none_amplitude_is_marked_unavailable(self):
        direction = DirectionInput(offset_hours=0.0, spread_hours=1.0)
        f = replace(features(), amplitude=None, amplitude_baseline=None)
        key, reasons = phenotype(direction, f)
        self.assertEqual(key, "stable")
        self.assertIn("振幅不可用，未参与；方向与睡眠连续性两维在阈内", reasons)
        self.assertNotIn("三维均在阈内", reasons)

    def test_available_amplitude_says_three_dimensions_in_range(self):
        direction = DirectionInput(offset_hours=0.0, spread_hours=1.0)
        key, reasons = phenotype(direction, features())
        self.assertEqual(key, "stable")
        self.assertIn("三维均在阈内", reasons)


if __name__ == "__main__":
    unittest.main()
