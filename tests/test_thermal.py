"""双点皮温与相位锚点融合的单元测试。"""

from __future__ import annotations

import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.sensing import anchors, thermal  # noqa: E402
from adlight.validation import synthetic  # noqa: E402


class TestCircularMedian(unittest.TestCase):
    def test_across_midnight(self):
        self.assertAlmostEqual(anchors.circular_median([23.5, 0.5]), 0.0, places=6)

    def test_plain(self):
        self.assertAlmostEqual(anchors.circular_median([2.0, 3.0, 4.0]), 3.0, places=6)


class TestThermal(unittest.TestCase):
    def setUp(self):
        self.s = synthetic.make_subject(
            nights=5,
            bed_clock=22.0,
            duration=8.5,
            true_cbtmin_clock=3.5,
            with_thermal=True,
        )
        self.d = thermal.dpg(self.s.distal, self.s.proximal)

    def test_dgp_amplitude_gate(self):
        diag = thermal.diagnose(
            self.s.distal, self.s.proximal, self.d, sleep=(0.0, 8.5), wake=8.5
        )
        self.assertTrue(diag.usable)
        self.assertGreater(diag.night_minus_day, 0.4)
        self.assertGreater(diag.amplitude_c, 0.8)

    def test_swapped_channels_fail_direction(self):
        diag = thermal.diagnose(
            self.s.proximal, self.s.distal, thermal.dpg(self.s.proximal, self.s.distal),
            sleep=(0.0, 8.5), wake=8.5,
        )
        self.assertFalse(diag.direction_ok)

    def test_estimates_recover_true_cbtmin(self):
        est = thermal.thermal_estimate(
            self.s.distal,
            self.s.proximal,
            sleep_start=0.0,
            sleep_end=8.5,
            wake=8.5,
            bed_clock=22.0,
        )
        self.assertEqual(len(est), 2)
        for e in est:
            err = min(abs(e.cbtmin - 3.5), 24 - abs(e.cbtmin - 3.5))
            self.assertLess(err, 1.5, f"{e.method} 偏差过大：{e.cbtmin}")

    def test_two_branches_are_consistent(self):
        est = thermal.thermal_estimate(
            self.s.distal, self.s.proximal, sleep_start=0.0, sleep_end=8.5, wake=8.5, bed_clock=22.0
        )
        gap = abs(((est[0].cbtmin - est[1].cbtmin) + 12) % 24 - 12)
        self.assertLessEqual(gap, 1.5)

    # --- 远端饱和段降权（Issue #7 相关实现，回应评审） ---
    def _distal_below(self, ceiling: float = 24.5):
        """整体平移远端温度，使其最大值不超过 ``ceiling``（< 25 °C 饱和线）。"""
        top = max(v for _, v in self.s.distal)
        return [(t, v - (top - ceiling)) for t, v in self.s.distal]

    def test_trusted_dpg_excludes_saturated_samples(self):
        distal = self._distal_below()
        d = thermal.dpg(distal, self.s.proximal)
        self.assertEqual(thermal.trusted_dpg(distal, d, 25.0), [])

    def test_all_distal_below_saturation_marks_unusable(self):
        """远端全程 < 25 °C → 温度族不可用，而不是静默给一个偏的相位。"""
        distal = self._distal_below()
        d = thermal.dpg(distal, self.s.proximal)
        diag = thermal.diagnose(distal, self.s.proximal, d, sleep=(0.0, 8.5), wake=8.5)
        self.assertFalse(diag.usable)
        self.assertTrue(any("远端全程低于 25 °C" in n for n in diag.notes))
        est = thermal.thermal_estimate(
            distal, self.s.proximal, sleep_start=0.0, sleep_end=8.5, wake=8.5
        )
        self.assertEqual(est, [])

    def test_partial_saturation_drops_only_saturated_samples(self):
        low = [(t, 23.0 if 0.0 <= t <= 4.0 else v) for t, v in self.s.distal]
        d = thermal.dpg(low, self.s.proximal)
        trusted = thermal.trusted_dpg(low, d, 25.0)
        self.assertTrue(0 < len(trusted) < len(d))
        self.assertTrue(all(thermal.interp(low, t) >= 25.0 for t, _ in trusted))

    def test_saturation_note_uses_config_value(self):
        cfg = replace(DEFAULT_CONFIG, anchor=replace(DEFAULT_CONFIG.anchor, distal_saturation=28.0))
        diag = thermal.diagnose(
            self.s.distal, self.s.proximal, self.d, sleep=(0.0, 8.5), wake=8.5, cfg=cfg
        )
        self.assertTrue(any("远端 ≥ 28 °C" in n for n in diag.notes))

    def test_direction_gate_reads_config(self):
        """方向门槛读 cfg.anchor.thermal_direction_gate：自定义 cfg 覆盖后生效。"""
        cfg = replace(
            DEFAULT_CONFIG,
            anchor=replace(DEFAULT_CONFIG.anchor, thermal_direction_gate=5.0),
        )
        diag = thermal.diagnose(
            self.s.distal, self.s.proximal, self.d, sleep=(0.0, 8.5), wake=8.5, cfg=cfg
        )
        # 合成主体的夜间-日间差 ≈ 4.2 °C < 5.0 → 门槛抬高后方向检验应翻转
        self.assertFalse(diag.direction_ok)
        self.assertTrue(any("门槛 +5" in n for n in diag.notes))


class TestMorningFall(unittest.TestCase):
    """晨降沿 drop 门槛：config 来源与显式传值向后兼容。"""

    @staticmethod
    def _falling_series():
        # 每小时降 0.1 °C：任意连续三窗累计降幅恰为 0.3，且单调下降
        return [(float(t), 3.0 - 0.1 * t) for t in range(7)]

    def test_default_drop_from_config(self):
        # 默认 morning_fall_drop = 0.5 > 0.3 → 找不到降沿，返回窗尾
        self.assertAlmostEqual(
            thermal.find_morning_fall(self._falling_series(), 0.0), 6.0, places=6
        )

    def test_custom_config_drop(self):
        cfg = replace(DEFAULT_CONFIG, anchor=replace(DEFAULT_CONFIG.anchor, morning_fall_drop=0.2))
        # 0.3 > 0.2 → 在首个三窗（起点 0.0）判为降沿
        self.assertAlmostEqual(
            thermal.find_morning_fall(self._falling_series(), 0.0, cfg=cfg), 0.0, places=6
        )

    def test_explicit_drop_overrides_config(self):
        cfg = replace(DEFAULT_CONFIG, anchor=replace(DEFAULT_CONFIG.anchor, morning_fall_drop=0.2))
        # 显式 drop=0.4 > 0.3 → 找不到降沿；cfg 的 0.2 不生效（显式优先）
        self.assertAlmostEqual(
            thermal.find_morning_fall(self._falling_series(), 0.0, drop=0.4, cfg=cfg),
            6.0,
            places=6,
        )


class TestFusion(unittest.TestCase):
    def _est(self, cbtmin, sigma, family, method="m"):
        return anchors.AnchorEstimate(cbtmin=cbtmin, sigma=sigma, family=family, method=method)

    def test_consistent_fusion_shrinks_sigma(self):
        fused = anchors.fuse([self._est(3.0, 1.45, "behavioral"), self._est(3.2, 0.6, "thermal")])
        self.assertTrue(fused.consistent)
        self.assertLess(fused.sigma, 0.6)

    def test_inconsistent_falls_back_to_best_family(self):
        fused = anchors.fuse([self._est(2.0, 1.45, "behavioral"), self._est(5.0, 0.6, "thermal")])
        self.assertFalse(fused.consistent)
        self.assertGreater(fused.sigma, 0.6)

    def test_inconsistent_family_label_is_main_family(self):
        """不一致时 family 标签必须是主族（σ 最小者），与列表插入顺序无关。"""
        beh = self._est(2.0, 1.45, "behavioral")
        thy = self._est(5.0, 0.6, "thermal")
        fused = anchors.fuse([beh, thy])  # behavioral 在前、thermal 更可信
        self.assertFalse(fused.consistent)
        self.assertEqual(fused.family, "thermal")
        self.assertAlmostEqual(fused.cbtmin % 24, 5.0, places=6)

    def test_single_family_flags_unproven(self):
        fused = anchors.fuse([self._est(3.0, 1.45, "behavioral")])
        self.assertTrue(any("无跨族校验" in n for n in fused.notes))


class TestBehavioral(unittest.TestCase):
    def test_fixed_conversion_uses_duration(self):
        a = anchors.behavioral_estimate([anchors.SleepNight(bed=22.0, wake=30.0)])
        b = anchors.behavioral_estimate([anchors.SleepNight(bed=22.0, wake=26.0)])
        # 睡眠更短 → 换算出的 CBTmin 更早（这正是偏倚与表型同向的来源）
        self.assertLess(b.cbtmin % 24, a.cbtmin % 24)


if __name__ == "__main__":
    unittest.main()
