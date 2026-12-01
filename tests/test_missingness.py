"""C1（随机连续块）与 C2（整夜缺失）缺失注入的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight import simulate  # noqa: E402


class TestInjectRandomBlocks(unittest.TestCase):
    def setUp(self):
        self.df = simulate.generate_subject("AD", days=14, seed=2)
        self.base = self.df["activity"].isna().mean()

    def test_missing_fraction_reaches_rate(self):
        out = simulate.inject_random_blocks(self.df, rate=0.20, seed=1)
        frac = out["activity"].isna().mean()
        # 叠加在原佩戴缺失之上，至少达到目标档位；最后一块最多超 6 h（≈0.018）
        self.assertGreaterEqual(frac, 0.20)
        self.assertLess(frac, self.base + 0.20 + 0.03)

    def test_mask_is_contiguous_blocks(self):
        out = simulate.inject_random_blocks(self.df, rate=0.35, seed=3)
        mask = out["activity"].isna().to_numpy()
        # 注入块（1–6 h）与块内原有的散点缺失洞合并后，在 out 里仍是 ≥1 h 的连续段；
        # 逐点随机丢失则几乎不会有任何 ≥1 h 的连续段。
        runs, run = [], 0
        for v in mask:
            if v:
                run += 1
            else:
                if run:
                    runs.append(run)
                run = 0
        if run:
            runs.append(run)
        long_runs = [r for r in runs if r >= 60]
        self.assertGreaterEqual(len(long_runs), 10)
        self.assertLess(len(long_runs), 120)
        self.assertGreaterEqual(sum(long_runs), int(0.35 * len(mask) * 0.9))

    def test_deterministic_and_does_not_mutate(self):
        before = self.df["activity"].isna().copy()
        a = simulate.inject_random_blocks(self.df, rate=0.30, seed=7)
        b = simulate.inject_random_blocks(self.df, rate=0.30, seed=7)
        self.assertTrue(a["activity"].isna().equals(b["activity"].isna()))
        self.assertTrue(self.df["activity"].isna().equals(before))

    def test_wear_flag_follows_mask(self):
        out = simulate.inject_random_blocks(self.df, rate=0.25, seed=5)
        added = out["activity"].isna() & self.df["activity"].notna()
        self.assertTrue((out.loc[added, "wear"] == False).all())  # noqa: E712


class TestInjectMissingNights(unittest.TestCase):
    def setUp(self):
        self.df = simulate.generate_subject("AD", days=14, seed=2)

    def test_added_missing_only_in_night_window(self):
        out = simulate.inject_missing_nights(self.df, rate=0.20, seed=1)
        added = out["activity"].isna() & self.df["activity"].notna()
        tod = self.df["tod"]
        self.assertTrue(((tod >= 22.0) | (tod < 7.0))[added].all())
        self.assertFalse(((tod >= 7.0) & (tod < 22.0))[added].any())

    def test_night_count_matches_rate(self):
        # rate 0.20 × 14 天 → round(2.8) = 3 个夜晚
        out = simulate.inject_missing_nights(self.df, rate=0.20, seed=1)
        added = out["activity"].isna() & self.df["activity"].notna()
        starts = self.df["day"][added & (self.df["tod"] >= 22.0)]
        self.assertEqual(starts.nunique(), 3)

    def test_deterministic_and_does_not_mutate(self):
        before = self.df["activity"].isna().copy()
        a = simulate.inject_missing_nights(self.df, rate=0.35, seed=9)
        b = simulate.inject_missing_nights(self.df, rate=0.35, seed=9)
        self.assertTrue(a["activity"].isna().equals(b["activity"].isna()))
        self.assertTrue(self.df["activity"].isna().equals(before))

    def test_zero_rate_masks_nothing_new(self):
        out = simulate.inject_missing_nights(self.df, rate=0.0, seed=0)
        self.assertTrue(out["activity"].isna().equals(self.df["activity"].isna()))

    def test_all_nights_cap(self):
        # 50% → 7 夜；即使 rate=1.0 也最多 13 个完整夜
        out = simulate.inject_missing_nights(self.df, rate=1.0, seed=0)
        added = out["activity"].isna() & self.df["activity"].notna()
        starts = self.df["day"][added & (self.df["tod"] >= 22.0)]
        self.assertEqual(starts.nunique(), 13)


if __name__ == "__main__":
    unittest.main()
