"""gates：降级契约与基线重置判据的单元测试。

降级阈值契约（2026-12-10 审查修订，与 planner.bias_robust_width=1.2 对齐）：

    σ_tau ≥ 3.0      → safe（factor 0.0，冻结处方）
    1.2 ≤ σ_tau < 3.0 → reduced（factor 0.5，维持档：上限压到 0.25 h）
    σ_tau < 1.2       → normal（factor 1.0，纠正档可达）

σ_tau = sqrt(b̂² + (σ_rand/√n)²)；missing_rate 只进 note 文案、不触发。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision.gates import Baseline, degrade  # noqa: E402

STABLE_BIAS = 1.0  # confidence.bias_upper_by_phenotype["stable"]
SIGMA_RAND = 1.45  # anchor.sigma_behavioral 量级


class TestDegrade(unittest.TestCase):
    def test_sigma_at_least_3_is_safe(self):
        d = degrade(missing_rate=0.0, tau_sigma=3.0, bias_upper=3.0,
                    sigma_random=0.0, nights=1)
        self.assertEqual(d.level, "safe")
        self.assertEqual(d.factor, 0.0)

    def test_sigma_between_1_2_and_3_is_reduced(self):
        # 1.2 ≤ σ < 3.0 → reduced，factor 0.5，文案为维持档
        d = degrade(missing_rate=0.0, tau_sigma=1.5, bias_upper=1.5,
                    sigma_random=0.0, nights=1)
        self.assertEqual(d.level, "reduced")
        self.assertEqual(d.factor, 0.5)
        self.assertIn("维持档：上限压到 0.25 h", d.note)

    def test_sigma_below_1_2_is_normal(self):
        d = degrade(missing_rate=0.0, tau_sigma=1.0, bias_upper=1.0,
                    sigma_random=0.0, nights=1)
        self.assertEqual(d.level, "normal")
        self.assertEqual(d.factor, 1.0)

    def test_boundary_at_1_2_is_reduced(self):
        # 1.2 含在 reduced 档（契约：1.2 ≤ σ < 3.0）
        d = degrade(missing_rate=0.0, tau_sigma=1.2, bias_upper=1.2,
                    sigma_random=0.0, nights=1)
        self.assertEqual(d.level, "reduced")
        self.assertEqual(d.factor, 0.5)

    def test_missing_rate_0_9_does_not_trigger_safe(self):
        # 缺失率只进 note 文案，不参与触发（ADR-0004）
        d = degrade(missing_rate=0.9, tau_sigma=1.0, bias_upper=1.0,
                    sigma_random=0.0, nights=1)
        self.assertEqual(d.level, "normal")
        self.assertNotEqual(d.level, "safe")
        self.assertIn("缺失率 90%", d.note)

    def test_stable_many_nights_reaches_normal(self):
        # stable b̂=1.0，σ_rand/√n → 0 ⇒ σ_tau → 1.0 < 1.2 → normal；
        # 修复前该档对所有分型不可达
        d = degrade(missing_rate=0.0, tau_sigma=1.0, bias_upper=STABLE_BIAS,
                    sigma_random=SIGMA_RAND, nights=1_000_000)
        self.assertEqual(d.level, "normal")
        self.assertEqual(d.factor, 1.0)


class TestShouldReset(unittest.TestCase):
    def test_two_conditions_both_required(self):
        b = Baseline()
        for day, value in enumerate([5.0, 5.1, 5.2, 5.3, 5.4]):
            b.add(day, value)
        # 变点显著 + 偏离 ≥ 2 SD → 重置
        self.assertTrue(b.should_reset(7.0, 3.0, 0.5))
        # 变点不显著（即使偏离大）→ 不重置
        self.assertFalse(b.should_reset(7.0, 2.9, 0.5))
        # 偏离不足 2 SD（即使变点显著）→ 不重置
        self.assertFalse(b.should_reset(5.5, 3.0, 0.5))

    def test_deviation_boundary_is_inclusive(self):
        b = Baseline()
        for day, value in enumerate([5.0, 5.1, 5.2, 5.3, 5.4]):
            b.add(day, value)
        # 恰好 2 SD 即触发（|6.2 − 5.2| = 1.0 = 2 × 0.5）
        self.assertTrue(b.should_reset(6.2, 3.0, 0.5))


if __name__ == "__main__":
    unittest.main()
