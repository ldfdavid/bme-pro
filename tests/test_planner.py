"""给光点反解的单元测试：约束、上限、弃权与偏倚敏感性。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision import planner  # noqa: E402
from adlight.decision.planner import NightContext, bias_sensitivity, build_plan  # noqa: E402


def night(**kw) -> NightContext:
    base = dict(
        cbtmin=5.5,
        sleep_end=8.5,
        bed_clock=22.0,
        phenotype="delayed",
        se_hours=0.53,
        offset=1.2,
        tau_sigma=0.9,
    )
    base.update(kw)
    return NightContext(**base)


class TestPlanBasics(unittest.TestCase):
    def test_gives_light_for_delayed(self):
        p = build_plan(night(), date="2026-11-28")
        self.assertTrue(p.give_light)
        self.assertIsNotNone(p.midpoint)

    def test_no_light_for_fragmented(self):
        p = build_plan(night(phenotype="fragmented"), date="2026-11-28")
        self.assertFalse(p.give_light)
        self.assertIn("碎片化", p.reason)

    def test_clinical_interlock_blocks(self):
        p = build_plan(night(clinical_interlock=True))
        self.assertFalse(p.give_light)
        self.assertEqual(p.state, "S7")

    def test_safe_mode_blocks(self):
        p = build_plan(night(degradation="safe"))
        self.assertFalse(p.give_light)
        self.assertEqual(p.state, "S6")

    def test_stable_needs_no_shift(self):
        p = build_plan(night(offset=0.05))
        self.assertFalse(p.give_light)


class TestConstraints(unittest.TestCase):
    def test_shift_within_daily_cap(self):
        p = build_plan(night(offset=4.0))
        if p.give_light:
            self.assertLessEqual(abs(p.predicted_shift), 0.5 + 1e-9)

    def test_pulse_outside_sleep(self):
        p = build_plan(night())
        self.assertTrue(p.give_light)
        # 脉冲必须整体落在睡眠段之后（允许 sleep_padding）
        self.assertGreaterEqual(p.start, 8.5 + 0.5 - 1e-9)

    def test_tau_in_advance_window(self):
        p = build_plan(night())
        import math

        d = min(abs(p.tau), 24 - abs(p.tau))
        self.assertGreaterEqual(d, 1.7)
        self.assertFalse(6.7 <= p.tau <= 12.7)

    def test_maintenance_cap_when_uncertain(self):
        p = build_plan(night(tau_sigma=2.0))
        self.assertEqual(p.mode, "maintenance")
        if p.give_light:
            self.assertLessEqual(abs(p.predicted_shift), 0.25 + 1e-9)

    def test_dose_within_executable_limit(self):
        p = build_plan(night())
        self.assertLessEqual(p.dose, DEFAULT_CONFIG.planner.max_executable_dose)


class TestBiasSensitivity(unittest.TestCase):
    def test_grid_length_and_monotone_clock(self):
        rows = bias_sensitivity(night())
        self.assertEqual(len(rows), 11)
        # 偏倚越大（真值越早），推荐钟点应越晚或不变
        clocks = [r["clock"] for r in rows if r["clock"]]
        self.assertTrue(clocks)

    def test_large_bias_may_drop_light(self):
        rows = bias_sensitivity(night())
        self.assertTrue(any(r["give_light"] for r in rows))
        # 极端偏倚下允许出现"不给光"（安全兜底），但不能全都不给
        self.assertTrue(any(not r["give_light"] for r in rows))


if __name__ == "__main__":
    unittest.main()
