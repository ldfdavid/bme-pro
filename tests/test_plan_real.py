"""#36 第 2 条：真实路径缺失率必须来自记录，不能恒为 0。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pandas as pd  # noqa: E402

from plan_real import _missing_rate  # noqa: E402


def nights(days: list[int]) -> pd.DataFrame:
    return pd.DataFrame({"start": pd.to_datetime([f"2026-01-{d:02d} 23:00" for d in days])})


class TestMissingRate(unittest.TestCase):
    def test_no_gap_is_zero(self):
        self.assertEqual(_missing_rate(nights([1, 2, 3])), 0.0)

    def test_gap_counts_as_missing(self):
        # 1、2、5 号共 3 夜，跨度 5 天 → 缺 2 天
        self.assertAlmostEqual(_missing_rate(nights([1, 2, 5])), 0.4)

    def test_over_50_percent_triggers_freeze_branch(self):
        # 1、10 号共 2 夜，跨度 10 天 → 缺 8 天 = 80%
        self.assertGreater(_missing_rate(nights([1, 10])), 0.5)

    def test_single_night_is_zero(self):
        self.assertEqual(_missing_rate(nights([1])), 0.0)


if __name__ == "__main__":
    unittest.main()
