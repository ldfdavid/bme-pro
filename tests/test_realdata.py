"""真实数据特征换算的单元测试（对应 plan.md B4）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from adlight.sensing.anchors import SleepNight  # noqa: E402
from adlight.validation import realdata  # noqa: E402
from stratify_real import _gate_columns  # noqa: E402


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
        # 注意：切夜口径已统一为 readers.nights 的「起始差 > 3600 s」，
        # 旧测试的行粒度（23:00–01:00 一行 2 h）在起始差口径下会被切成两夜；
        # 这里把睡眠行压到 10 min，让起始差 40 min ≤ 60 min 保持同一夜，
        # 断言数值与旧版一致（7.5/8、WASO 30、觉醒 1、中点 3.0）。
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-01 23:10", "light"),
            _seg("2025-01-01 23:10", "2025-01-01 23:40", "wakeup"),
            _seg("2025-01-01 23:40", "2025-01-02 07:00", "deep"),
        )
        nights = realdata.night_stats(df)
        self.assertEqual(len(nights), 1)
        n = nights[0]
        self.assertAlmostEqual(n.duration_h, 8.0, places=6)
        self.assertAlmostEqual(n.efficiency, 7.5 / 8.0, places=6)
        self.assertAlmostEqual(n.waso_min, 30.0, places=6)
        self.assertEqual(n.awakenings, 1)
        self.assertAlmostEqual(n.midpoint, 3.0, places=6)

    def test_split_rule_matches_readers_start_gap(self):
        """切夜统一为 readers 口径：起始差 > 3600 s 才切块。

        旧口径比较「本段起点 − 上段终点」，在起始差 [60,61) min 处与
        readers 结果不同；统一后同一分期表在两个入口切出同一套夜。
        """
        # 起始差 60 min（23:00 → 00:00）→ 不切，合并成一夜
        merged = _state_df(
            _seg("2025-01-01 23:00", "2025-01-01 23:10", "light"),
            _seg("2025-01-01 23:10", "2025-01-02 00:00", "wakeup"),
            _seg("2025-01-02 00:00", "2025-01-02 07:00", "deep"),
        )
        nights = realdata.night_stats(merged)
        self.assertEqual(len(nights), 1)
        self.assertAlmostEqual(nights[0].bed_clock, 23.0, places=6)
        self.assertAlmostEqual(nights[0].duration_h, 8.0, places=6)

        # 起始差 61 min（23:00 → 00:01）→ 切块；23:00 的 10 min 块 < 2 h 被丢弃，
        # 唯一入表的夜从 00:01 起（旧口径会并成 23:00 起的一夜）
        split = _state_df(
            _seg("2025-01-01 23:00", "2025-01-01 23:10", "light"),
            _seg("2025-01-01 23:10", "2025-01-02 00:01", "wakeup"),
            _seg("2025-01-02 00:01", "2025-01-02 06:00", "deep"),
        )
        nights2 = realdata.night_stats(split)
        self.assertEqual(len(nights2), 1)
        self.assertAlmostEqual(nights2[0].bed_clock, 1 / 60, places=3)

    def test_short_block_is_not_a_main_night(self):
        df = _state_df(_seg("2025-01-01 14:00", "2025-01-01 15:00", "light"))
        self.assertEqual(realdata.night_stats(df), [])

    def test_short_awakenings_not_counted(self):
        # 与旧版同断言；行粒度调整使起始差 12 min ≤ 60 min 保持同一夜
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-01 23:10", "light"),
            _seg("2025-01-01 23:10", "2025-01-01 23:12", "wakeup"),
            _seg("2025-01-01 23:12", "2025-01-02 07:00", "light"),
        )
        n = realdata.night_stats(df)[0]
        self.assertEqual(n.awakenings, 0)
        self.assertAlmostEqual(n.waso_min, 2.0, places=6)

    def test_cbtmin_proxy_formula(self):
        df = _state_df(_seg("2025-01-01 23:00", "2025-01-02 07:00", "light"))
        n = realdata.night_stats(df)[0]
        # 中点 03:00 +（8/2 − 2）= +2 h → 05:00
        self.assertAlmostEqual(n.cbtmin_proxy, 5.0, places=6)


class TestValidityGateWiring(unittest.TestCase):
    """逐夜有效性门（decision.gates.validity_gate）接线：DELETE 不入锚点、FLAG 带标记。"""

    def test_normal_night_accepted(self):
        df = _state_df(_seg("2025-01-01 23:00", "2025-01-02 07:00", "light"))
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(len(nights), 1)
        self.assertFalse(nights[0].flagged)
        self.assertAlmostEqual(nights[0].missing_rate, 0.0, places=6)
        self.assertEqual(diag.get("accept"), 1)
        self.assertNotIn("reason:impossible", diag)

    def test_missing_night_flagged_not_deleted(self):
        # 睡眠行各 10 min、行间 50 min 空洞（无任何分期行）：窗口覆盖 50/210，
        # 缺失 ≈ 76%（50%–90%）→ FLAG：进入锚点统计但带标记
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-01 23:10", "light"),
            _seg("2025-01-01 23:50", "2025-01-02 00:00", "light"),
            _seg("2025-01-02 00:40", "2025-01-02 00:50", "deep"),
            _seg("2025-01-02 01:30", "2025-01-02 01:40", "deep"),
            _seg("2025-01-02 02:20", "2025-01-02 02:30", "light"),
        )
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(len(nights), 1)
        self.assertTrue(nights[0].flagged)
        self.assertGreaterEqual(nights[0].missing_rate, 0.5)
        self.assertLess(nights[0].missing_rate, 0.9)
        self.assertIn("标记但不删", nights[0].gate_note)
        self.assertEqual(diag.get("flag"), 1)

    def test_impossible_value_deletes_night(self):
        # state_value 为 NaN（不在 0–3）→ 物理不可能 → DELETE，不入锚点统计
        bad = _seg("2025-01-02 00:00", "2025-01-02 01:00", "REM")
        bad["state_value"] = float("nan")
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            bad,
        )
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(nights, [])
        self.assertEqual(diag.get("delete"), 1)
        self.assertEqual(diag.get("reason:impossible"), 1)

    def test_reason_codes_accumulate(self):
        bad = _seg("2025-01-03 01:00", "2025-01-03 01:30", "REM")
        bad["state_value"] = float("nan")
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            _seg("2025-01-03 00:00", "2025-01-03 03:00", "deep"),
            bad,
        )
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(len(nights), 1)  # NaN 块被 DELETE
        self.assertEqual(diag.get("accept"), 1)
        self.assertEqual(diag.get("delete"), 1)
        self.assertEqual(diag.get("reason:impossible"), 1)

    def test_state_value_out_of_range_deletes_night(self):
        # state_value 不在 0–3（这里取 7）→ 物理不可能 → DELETE。
        # 旧代码只查 isna() 与 Start ≥ End，越界值会漏过有效性门。
        bad = _seg("2025-01-02 00:00", "2025-01-02 01:00", "REM")
        bad["state_value"] = 7
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            bad,
        )
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(nights, [])
        self.assertEqual(diag.get("delete"), 1)
        self.assertEqual(diag.get("reason:impossible"), 1)

    def test_impossible_delete_reaches_gate_columns(self):
        # 端到端：越界夜的原因码能摊平成 CSV 的 gate_* 列（本分支真实数据
        # 全为 0，删除路径此前只有 night_stats 单测覆盖，没有入表验证）。
        bad = _seg("2025-01-02 00:00", "2025-01-02 01:00", "REM")
        bad["state_value"] = -1
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            bad,
        )
        diag: dict[str, int] = {}
        realdata.night_stats(df, diagnostics=diag)
        cols = _gate_columns(diag)
        self.assertEqual(cols["gate_delete"], 1)
        self.assertEqual(cols["gate_impossible"], 1)
        self.assertEqual(cols["gate_accept"], 0)

    def test_string_state_value_deletes_night(self):
        # object dtype 的字符串列：旧 ~between(0,3) 会抛 TypeError；统一
        # to_numeric(errors="coerce") 后变 NaN，判 physical impossible。
        bad = _seg("2025-01-02 00:00", "2025-01-02 01:00", "REM")
        bad["state_value"] = "unknown"
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            bad,
        )
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(nights, [])
        self.assertEqual(diag.get("reason:impossible"), 1)

    def test_nullable_na_state_value_deletes_night(self):
        # pandas nullable Int64 的 pd.NA：~between(...).any() 按 skipna 跳过，
        # 必须靠 to_numeric + isna() 显式判，否则漏掉这一夜。
        df = _state_df(
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "deep"),
            _seg("2025-01-02 00:00", "2025-01-02 01:00", "REM"),
        )
        df["state_value"] = pd.array([3, pd.NA], dtype="Int64")
        diag: dict[str, int] = {}
        nights = realdata.night_stats(df, diagnostics=diag)
        self.assertEqual(nights, [])
        self.assertEqual(diag.get("reason:impossible"), 1)


class TestNap(unittest.TestCase):
    def test_daytime_nap_counted(self):
        df = _state_df(
            _seg("2025-01-01 14:00", "2025-01-01 14:30", "light"),
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "light"),
        )
        # 含夜记录的天数 = 1（1 月 1 日）→ 30 min/天
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 30.0, places=6)

    def test_night_sleep_not_counted_as_nap(self):
        df = _state_df(_seg("2025-01-01 23:00", "2025-01-02 07:00", "light"))
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 0.0, places=6)

    def test_cross_midnight_night_counts_once(self):
        """小睡分母 = 含夜记录的天数：跨午夜的一夜只算 1 天。

        同一夜分成两行（23:00–00:00、00:00–07:00）时，旧口径按逐行
        normalize 计 2 个日历日，30 min 小睡 → 15 min/天，低估一半；
        新口径按主睡块起始日期去重 → 1 天 → 30 min/天。
        """
        df = _state_df(
            _seg("2025-01-01 14:00", "2025-01-01 14:30", "light"),
            _seg("2025-01-01 23:00", "2025-01-02 00:00", "light"),
            _seg("2025-01-02 00:00", "2025-01-02 07:00", "deep"),
        )
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 30.0, places=6)

    def test_denominator_is_distinct_night_dates(self):
        # 两夜（1 月 1 日与 1 月 2 日起）→ 分母 2；夜间睡眠块不计入分子
        df = _state_df(
            _seg("2025-01-01 14:00", "2025-01-01 14:30", "light"),
            _seg("2025-01-01 23:00", "2025-01-02 07:00", "light"),
            _seg("2025-01-02 23:00", "2025-01-03 07:00", "deep"),
        )
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 15.0, places=6)

    def test_no_nights_falls_back_to_calendar_days(self):
        # 无 ≥2 h 主睡段：退回日历日数（≥1），避免除零
        df = _state_df(
            _seg("2025-01-01 14:00", "2025-01-01 14:30", "light"),
            _seg("2025-01-02 15:00", "2025-01-02 15:30", "light"),
        )
        self.assertAlmostEqual(realdata.nap_minutes_per_day(df, []), 30.0, places=6)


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
