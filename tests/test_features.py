"""分型特征的纯函数测试（用手写数组，不生成合成受试者）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision.features import m10_l5, nap_minutes, relative_amplitude  # noqa: E402


def square(active_hours: int, value: float = 100.0) -> list[float]:
    """手写方波：前 active_hours 小时为 value，其余为 0。"""
    return [value] * active_hours + [0.0] * (24 - active_hours)


class TestM10L5(unittest.TestCase):
    def test_square_wave(self):
        m10, l5 = m10_l5(square(8))
        self.assertAlmostEqual(m10, 80.0)   # 8 h × 100 / 10 h 窗口
        self.assertAlmostEqual(l5, 0.0)

    def test_rejects_wrong_length(self):
        self.assertIsNone(m10_l5([1.0] * 23))


class TestRelativeAmplitude(unittest.TestCase):
    def test_flat_is_zero(self):
        self.assertAlmostEqual(relative_amplitude([5.0] * 24), 0.0)

    def test_square_wave_is_one(self):
        self.assertAlmostEqual(relative_amplitude(square(8)), 1.0)

    def test_partial_coverage_returns_none(self):
        # 只有 4 个活跃小时，低于 min_active_bins=8
        self.assertIsNone(relative_amplitude(square(4)))

    def test_all_zero_returns_none(self):
        self.assertIsNone(relative_amplitude([0.0] * 24))


class TestNap(unittest.TestCase):
    def test_counts_only_short_blocks(self):
        blocks = [(0.0, 1.0), (10.0, 0.5), (2.0, 3.0)]   # 1 h、0.5 h 算小睡；3 h 是主睡
        self.assertAlmostEqual(nap_minutes(blocks), 90.0)

    def test_empty(self):
        self.assertAlmostEqual(nap_minutes([]), 0.0)


if __name__ == "__main__":
    unittest.main()
