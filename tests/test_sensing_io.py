"""sensing.io 的 to_grid 单元测试（KeyError: 'timestamp' 修复回归）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.sensing.io import to_grid  # noqa: E402


class TestToGrid(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(
                    ["2026-01-01 00:30", "2026-01-01 02:30", "2026-01-01 03:30", "2026-01-01 05:30"]
                ),
                "activity": [1.0, 2.0, 3.0, 4.0],
                "hr": [60.0, 61.0, 62.0, 63.0],
            }
        )

    def test_returns_canonical_columns(self):
        out = to_grid(self.df)
        self.assertEqual(list(out.columns), ["timestamp", "activity", "hr", "gap"])
        self.assertEqual(len(out), 6)  # 00:00–06:00 六个 1 h 网格

    def test_empty_source_bins_stay_nan(self):
        out = to_grid(self.df)
        self.assertTrue(pd.isna(out.iloc[1]["activity"]))  # 01:00 网格无源数据
        self.assertTrue(pd.isna(out.iloc[4]["activity"]))  # 04:00 网格无源数据
        self.assertEqual(out.iloc[2]["activity"], 2.0)  # 02:30 落在 02:00 网格
        self.assertEqual(out.iloc[0]["activity"], 1.0)  # 00:30 落在 00:00 网格

    def test_gap_marks_only_bins_without_source_rows(self):
        out = to_grid(self.df)
        self.assertEqual(out["gap"].tolist(), [False, True, False, False, True, False])

    def test_nan_value_is_not_a_gap(self):
        df = self.df.copy()
        df.loc[0, "activity"] = float("nan")
        out = to_grid(df)
        self.assertFalse(bool(out.iloc[0]["gap"]))  # 00:30 有源数据行 → 不是空窗
        self.assertTrue(pd.isna(out.iloc[0]["activity"]))  # 值缺失保持 NaN

    def test_freq_respects_binning(self):
        out = to_grid(self.df, freq="2h")
        self.assertEqual(len(out), 3)  # 00:00 / 02:00 / 04:00 三个 2 h 网格
        self.assertEqual(out.iloc[1]["activity"], 2.5)  # 02:30 与 03:30 同窗取均值
        self.assertTrue(all(not g for g in out["gap"]))


if __name__ == "__main__":
    unittest.main()
