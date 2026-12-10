"""真实数据特征换算的单元测试（对应 plan.md B4）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.sensing.anchors import SleepNight  # noqa: E402
from adlight.validation import realdata  # noqa: E402


def _seg(start: str, end: str, state: str) -> dict:
    return {
        "Start time": pd.Timestamp(start),
        "End time": pd.Timestamp(end),
        "Sleep state": state,
        "state_value": {"wakeup": 0, "REM": 1, "light": 2, "deep": 3}[state],
    }


def _state_df(*rows: dict) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


class TestNightStats(unittest.TestCase):
    def test_efficiency_waso_and_awakenings(self):
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 01:00", "light"),
            _seg("2025-01-02 01:00", "2025-01-02 01:30", "wakeup"),
            _seg("2025-01-02 01:30", "2025-01-02 07:00", "deep"),
        )
        nights = realdata.night_stats(df)
        self.assertEqual(len(nights), 1)
        n = nights[0]
        self.assertAlmostEqual(n.duration_h, 8.0, places=6)
        self.assertAlmostEqual(n.efficiency, 7.5 / 8.0, places=6)
        self.assertAlmostEqual(n.waso_min, 30.0, places=6)
        self.assertEqual(n.awakenings, 1)
        self.assertAlmostEqual(n.midpoint, 3.0, places=6)

    def test_short_block_is_not_a_main_night(self):
        df = _state_df(_seg("2025-01-01 14:00", "2025-01-01 15:00", "light"))
        self.assertEqual(realdata.night_stats(df), [])

    def test_short_awakenings_not_counted(self):
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 03:00", "light"),
            _seg("2025-01-02 03:00", "2025-01-02 03:02", "wakeup"),
            _seg("2025-01-02 03:02", "2025-01-02 07:00", "light"),
        )
        n = realdata.night_stats(df)[0]
        self.assertEqual(n.awakenings, 0)
        self.assertAlmostEqual(n.waso_min, 2.0, places=6)

    def test_cbtmin_proxy_formula(self):
        df = _state_df(_seg("2025-01-01 23:00", "2025-01-02 07:00", "light"))
        n = realdata.night_stats(df)[0]
        # 中点 03:00 +（8/2 − 2）= +2 h → 05:00
        self.assertAlmostEqual(n.cbtmin_proxy, 5.0, places=6)


class TestNap(unittest.TestCase):
    def test_daytime_nap_counted(self):
        df = _state_df(
            _seg("2025-01-01 14:00", "2025-01-01 14:30", "light"),
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "light"),
        )
        # 1 个日历日（1 月 1 日）→ 30 min/天
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 30.0, places=6)

    def test_night_sleep_not_counted_as_nap(self):
        df = _state_df(_seg("2025-01-01 23:00", "2025-01-02 07:00", "light"))
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 0.0, places=6)


class TestRestActivity(unittest.TestCase):
    def test_square_wave(self):
        # 24 h 周期：8–18 点 100 步、其余 1 步
        y = np.array([100.0 if 8 <= h < 18 else 1.0 for h in range(24 * 7)])
        m10, l5, ra = realdata.rest_activity(y)
        self.assertAlmostEqual(m10, 100.0, places=6)
        self.assertAlmostEqual(l5, 1.0, places=6)
        self.assertAlmostEqual(ra, 99.0 / 101.0, places=6)

    def test_zero_l5_is_not_usable(self):
        # 夜间步数恒 0：L5 = 0，RA 饱和为 1.0，必须记 NaN 而不是「振幅正常」
        y = np.array([100.0 if 8 <= h < 18 else 0.0 for h in range(24 * 7)])
        m10, l5, ra = realdata.rest_activity(y)
        self.assertAlmostEqual(l5, 0.0, places=6)
        self.assertTrue(np.isnan(ra))

    def test_too_few_hours_is_nan(self):
        m10, l5, ra = realdata.rest_activity([1.0, 2.0, 3.0])
        self.assertTrue(np.isnan(ra))

    def test_missing_hours_filled(self):
        y = np.array([100.0 if 8 <= h < 18 else 1.0 for h in range(24 * 7)], dtype=float)
        y[0:24] = np.nan
        _, _, ra = realdata.rest_activity(y)
        self.assertTrue(np.isfinite(ra))


class TestClassify(unittest.TestCase):
    def _nights(self, n: int = 10, bed: float = 23.0, dur: float = 8.0) -> list:
        # WASO / 觉醒次数要有夜-夜差异：全是常数时「当前均值 ≥ 基线 p90」会误触发碎片化
        return [
            realdata.NightStats(
                bed_clock=bed,
                wake_clock=bed + dur,
                duration_h=dur,
                efficiency=0.9,
                waso_min=20.0 + 4.0 * (i % 5),
                awakenings=6 + i % 4,
            )
            for i in range(n)
        ]

    def test_offset_sign_controls_direction(self):
        nights = self._nights()
        base = realdata.classify("x", nights, 10.0, 0.5, 0.5, cohort_cbtmin=5.0)
        late = realdata.classify("x", nights, 10.0, 0.5, 0.5, cohort_cbtmin=2.0)
        self.assertEqual(base["phenotype"], "stable")
        self.assertEqual(late["phenotype"], "delayed")

    def test_missing_amplitude_is_not_fatal(self):
        nights = self._nights()
        out = realdata.classify("x", nights, 10.0, float("nan"), float("nan"), cohort_cbtmin=5.0)
        self.assertIn("phenotype", out)

    def test_too_few_nights_still_classifies(self):
        out = realdata.classify("x", self._nights(2), 0.0, 0.5, 0.5, cohort_cbtmin=5.0)
        self.assertIn("phenotype", out)

    def test_build_nights_list_matches_anchor_dataclass(self):
        built = realdata.build_nights_list(self._nights(1))
        self.assertIsInstance(built[0], SleepNight)
        self.assertAlmostEqual(built[0].duration, 8.0, places=6)


if __name__ == "__main__":
    unittest.main()
