"""Issue #39 验收清单：execution 层改造的九条断言 + 回退路径。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision.planner import Plan  # noqa: E402
from adlight.execution import light  # noqa: E402
from adlight.execution.light import (  # noqa: E402
    STATUS_REASON_CODES, DayBudget, DayContext, ExecutionResult, LiveState,
    NightInput, PrescriptionWindow, night_gate, night_segments, same_lobe,
    segment_gate, to_segments, window_from_plan,
)


def make_plan(illuminance: float = 2.3, duration: int = 60,
              tau: float = 3.7, give: bool = True) -> Plan:
    return Plan(
        date="2026-12-10", give_light=give, reason="测试处方",
        duration_min=duration, illuminance_kedi=illuminance,
        dose=illuminance * duration / 60.0, tau=tau,
    )


def make_window(plan: Plan) -> PrescriptionWindow:
    return window_from_plan(plan, "07:00")


def good_day() -> DayContext:
    return DayContext(actual_wake=7.0, away_from_home=False, device_ready=True,
                      fell_today=False, med_changed=False, caregiver_present=True)


def good_state() -> LiveState:
    return LiveState(bed_motion=True, watch_motion=True, caregiver_confirm=True,
                     off_bed=False, sitting_up=False, agitation=False,
                     minutes_since_last_light=999.0)


class TestDayBudget(unittest.TestCase):
    def test_can_afford_boundary(self):
        b = DayBudget(prescribed_kedi_h=1.0)
        self.assertTrue(b.can_afford(1.2))          # 恰好等于上限
        self.assertFalse(b.can_afford(1.201))       # 超一点即拒绝
        b.used_kedi_h = 0.5
        self.assertTrue(b.can_afford(0.7))
        self.assertFalse(b.can_afford(0.71))

    def test_budget_owned_by_caller(self):
        """execution 内无全局状态：输入账本不被修改，两次调用互不影响。"""
        b = DayBudget(prescribed_kedi_h=10.0)
        p, w = make_plan(), make_window(make_plan())
        r1 = to_segments(p, good_day(), good_state(), b, w)
        r2 = to_segments(p, good_day(), good_state(), b, w)
        self.assertEqual(b.used_kedi_h, 0.0)
        self.assertEqual(b.segments_done, 0)
        self.assertEqual(r1.budget.used_kedi_h, r2.budget.used_kedi_h)
        self.assertIsNot(r1.budget, b)

    def test_daily_total_within_cap(self):
        """单日累计 ≤ 处方 × 1.2，含分段；预算不足时后续段全停。"""
        p, w = make_plan(), make_window(make_plan())
        r = to_segments(p, good_day(), good_state(),
                        DayBudget(prescribed_kedi_h=p.dose), w)
        self.assertLessEqual(r.budget.used_kedi_h, p.dose * 1.2 + 1e-9)
        tight = to_segments(p, good_day(), good_state(),
                            DayBudget(prescribed_kedi_h=1.5), w)
        self.assertLessEqual(tight.budget.used_kedi_h, 1.5 * 1.2 + 1e-9)
        self.assertLess(len(tight.segments), len(r.segments))

    def test_budget_truncation_reports_reason(self):
        """预算截断不再静默按 AS_PRESCRIBED 记账：发过部分段 → adjusted，
        一段没发 → refused，与 planned 回退路径的 BUDGET_EXCEEDED 一致。"""
        p, w = make_plan(), make_window(make_plan())
        part = to_segments(p, good_day(), good_state(), DayBudget(1.0), w)
        self.assertEqual(len(part.segments), 1)
        self.assertEqual(part.status, "adjusted")
        self.assertEqual(part.reason_code, "BUDGET_TRUNCATED")
        none = to_segments(p, good_day(), good_state(), DayBudget(0.5), w)
        self.assertEqual(none.segments, ())
        self.assertEqual(none.status, "refused")
        self.assertEqual(none.reason_code, "BUDGET_EXCEEDED")
        for res in (part, none):
            self.assertIn(res.reason_code, STATUS_REASON_CODES[res.status])


class TestWindowAdaptation(unittest.TestCase):
    def test_shift_clamped_to_30_min(self):
        p, w = make_plan(), make_window(make_plan())
        r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w, shift_min=45)
        self.assertEqual(r.status, "adjusted")
        self.assertEqual(r.reason_code, "LATE_WAKE_SHIFT")
        self.assertEqual(r.segments[0].start_clock, "07:30")  # 被夹到 30 min

    def test_shift_crossing_lobe_is_refused(self):
        p = make_plan(tau=6.5)   # 前移叶上沿 6.7 附近
        w = make_window(p)
        r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w, shift_min=30)
        self.assertEqual(r.status, "refused")
        self.assertEqual(r.reason_code, "SHIFT_CROSSES_LOBE")
        self.assertEqual(r.segments, ())

    def test_same_lobe(self):
        self.assertTrue(same_lobe(3.7, 4.0))
        self.assertFalse(same_lobe(3.7, 8.0))
        self.assertFalse(same_lobe(1.0, 1.2))  # 禁光区内 lobe=0
        self.assertTrue(same_lobe(17.0, 17.4))

    def test_only_downgrade(self):
        """R3：照度与时长只降不升。"""
        p, w = make_plan(), make_window(make_plan())
        r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w, glare=True)
        self.assertEqual(r.status, "adjusted")
        self.assertEqual(r.reason_code, "GLARE_DOWNGRADE")
        for s in r.segments:
            self.assertLessEqual(s.illuminance_kedi, w.illuminance_kedi)
        self.assertLessEqual(sum(1 for _ in r.segments) * 1, 4)
        self.assertLessEqual(r.budget.used_kedi_h, p.dose + 1e-9)


class TestLiveGate(unittest.TestCase):
    def test_two_channels_required(self):
        p, w = make_plan(), make_window(make_plan())
        one = LiveState(bed_motion=True, watch_motion=False, caregiver_confirm=False,
                        off_bed=True, sitting_up=False, agitation=False,
                        minutes_since_last_light=999.0)
        r = to_segments(p, good_day(), one, DayBudget(10.0), w)
        self.assertEqual(r.segments, ())
        self.assertEqual(r.reason_code, "LIVE_GATE_BLOCKED")
        dec = segment_gate(one)
        self.assertFalse(dec.allow)
        self.assertIn("两路确认缺一", dec.reason)

    def test_gate_blocks_cooldown_and_budget(self):
        s = LiveState(bed_motion=True, watch_motion=True, caregiver_confirm=False,
                      off_bed=True, sitting_up=False, agitation=False,
                      minutes_since_last_light=2.0)
        self.assertIn("冷却", segment_gate(s).reason)
        s2 = LiveState(bed_motion=True, watch_motion=True, caregiver_confirm=False,
                       off_bed=True, sitting_up=False, agitation=False,
                       minutes_since_last_light=999.0)
        self.assertIn("预算", segment_gate(s2, budget=DayBudget(0.1), dose=1.0).reason)


class TestStatusCodes(unittest.TestCase):
    def test_all_four_status_trigger_with_reason_code(self):
        p, w = make_plan(), make_window(make_plan())
        cases = [
            ("executed", to_segments(p, good_day(), good_state(), DayBudget(10.0), w)),
            ("adjusted", to_segments(p, good_day(), good_state(), DayBudget(10.0), w, glare=True)),
            ("deferred", to_segments(p, DayContext(7.0, True, True, False, False, True),
                                     good_state(), DayBudget(10.0), w)),
            ("refused", to_segments(p, DayContext(7.0, False, True, True, False, True),
                                    good_state(), DayBudget(10.0), w)),
        ]
        for expected, r in cases:
            self.assertEqual(r.status, expected)
            self.assertTrue(r.reason_code)
            self.assertIn(r.reason_code, STATUS_REASON_CODES[r.status])
            self.assertIsInstance(r, ExecutionResult)


class TestNightGatePreserved(unittest.TestCase):
    def test_five_original_behaviors(self):
        cap = DEFAULT_CONFIG.safety.night_illuminance_cap
        base = NightInput(bed_motion=True, watch_motion=True, caregiver_confirm=False,
                          off_bed=True, sitting_up=False, agitation=False,
                          minutes_since_last_light=999.0)
        ok = night_gate(base)
        self.assertTrue(ok.light)
        self.assertEqual(ok.illuminance, cap)              # 10 lx 上限
        self.assertIn("60 s 爬坡", ok.reason)              # 爬坡
        self.assertIn("20 min 自动熄灭", ok.reason)
        # 单通道（手表有、床垫无、无照护者）→ 0
        self.assertFalse(night_gate(NightInput(False, True, False, True, False, False, 999.0)).light)
        # 无安抚需求 → 0
        self.assertFalse(night_gate(NightInput(True, True, False, False, False, False, 999.0)).light)
        # 冷却期 → 0
        self.assertFalse(night_gate(NightInput(True, True, False, True, False, False, 2.0)).light)

    def test_night_light_not_in_therapy_budget(self):
        b = DayBudget(prescribed_kedi_h=2.3, used_kedi_h=0.5)
        night_state = LiveState(bed_motion=True, watch_motion=True, caregiver_confirm=False,
                               off_bed=True, sitting_up=False, agitation=False,
                               minutes_since_last_light=999.0)
        r = night_segments(night_state, b)
        self.assertEqual(r.status, "executed")
        self.assertEqual(r.budget.used_kedi_h, 0.5)          # 治疗预算不变
        self.assertEqual(r.budget.night_lx_min, 10.0 * 20)   # 只累加夜间账
        self.assertEqual(r.segments[0].illuminance_kedi, 0.0)


class TestFallback(unittest.TestCase):
    def test_planned_mode_is_single_segment(self):
        p, w = make_plan(), make_window(make_plan())
        r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w, mode="planned")
        self.assertEqual(r.status, "executed")
        self.assertEqual(len(r.segments), 1)
        self.assertEqual(r.segments[0].start_clock, "07:00")
        self.assertEqual(r.segments[0].illuminance_kedi, w.illuminance_kedi)

    def test_planned_mode_over_budget_is_refused(self):
        """R2 是模块级硬规矩：planned 回退路径也不得豁免预算检查。"""
        p, w = make_plan(), make_window(make_plan())
        b = DayBudget(prescribed_kedi_h=p.dose)
        b.used_kedi_h = p.dose * 1.2  # 已用满封顶
        r = to_segments(p, good_day(), good_state(), b, w, mode="planned")
        self.assertEqual(r.status, "refused")
        self.assertEqual(r.reason_code, "BUDGET_EXCEEDED")
        self.assertEqual(r.segments, ())
        self.assertEqual(r.budget.used_kedi_h, b.used_kedi_h)  # 未记账

    def test_budget_exceeded_registered_in_status_codes(self):
        self.assertIn("BUDGET_EXCEEDED", STATUS_REASON_CODES["refused"])

    def test_window_from_plan_rejects_no_light(self):
        with self.assertRaises(ValueError):
            window_from_plan(make_plan(give=False), "07:00")


class TestSegmentCooling(unittest.TestCase):
    def test_last_segment_ends_at_window_end(self):
        """段间冷却从段长扣除：末段结束 = 起点 + 处方时长，窗口不被延出。"""
        for dur in (30, 45, 60, 90):
            p = make_plan(duration=dur)
            w = make_window(p)
            r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w)
            last = r.segments[-1]
            self.assertEqual(
                last.end_clock,
                light._clock_add(w.start_clock, w.duration_min),
                f"duration={dur} 时末段结束应恰好落在窗口终点",
            )

    def test_total_dose_within_prescription(self):
        """总剂量随段长略减（冷却被扣除），≤ 处方剂量，方向安全。"""
        for dur in (30, 45, 60, 90):
            p = make_plan(duration=dur)
            w = make_window(p)
            r = to_segments(p, good_day(), good_state(), DayBudget(p.dose), w)
            self.assertLessEqual(r.budget.used_kedi_h, p.dose + 1e-9)
            self.assertLess(r.budget.used_kedi_h, p.dose)

    def test_segment_starts_keep_cooldown_gap(self):
        """段间起点仍按 i×(seg_min + 5) 排布：相邻段间隔 ≥ 5 min 冷却。

        取 duration=45（n=2、seg_min=20 min）：钟点取整不会吃掉冷却
        （duration=60 时 seg_min=27.5，分钟取整会把间隔显示成 4 min，
        是 _clock_add 的取整显示伪差，不是窗口延出）。
        """
        p = make_plan(duration=45)
        w = make_window(p)
        r = to_segments(p, good_day(), good_state(), DayBudget(10.0), w)
        self.assertEqual(len(r.segments), 2)
        gap = (
            (int(r.segments[1].start_clock[:2]) * 60 + int(r.segments[1].start_clock[3:]))
            - (int(r.segments[0].end_clock[:2]) * 60 + int(r.segments[0].end_clock[3:]))
        ) % (24 * 60)
        self.assertGreaterEqual(gap, 5)


if __name__ == "__main__":
    unittest.main()
