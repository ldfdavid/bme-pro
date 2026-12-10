"""#36 第 1 条：倾向判定的边界与自指约束（补边界测试，不加滞回）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision.planner import classify_tendency, phase_offset  # noqa: E402


class TestTendencyBoundary(unittest.TestCase):
    def test_tolerance_boundary_does_not_flip_on_36_seconds(self):
        tol = DEFAULT_CONFIG.target.tendency_tolerance
        typical = DEFAULT_CONFIG.target.cbtmin_clock_typical
        # 严格大于容差才换档：恰好等于容差仍是 typical
        self.assertEqual(classify_tendency([typical + tol]), "typical")
        self.assertEqual(classify_tendency([typical + tol - 0.01]), "typical")
        self.assertEqual(classify_tendency([typical + tol + 0.01]), "late")
        self.assertEqual(classify_tendency([typical - tol]), "typical")
        self.assertEqual(classify_tendency([typical - tol - 0.01]), "early")

    def test_empty_input_is_typical(self):
        self.assertEqual(classify_tendency([]), "typical")

    def test_circular_median_across_midnight(self):
        # 23:50 与 00:10 的圆周中位数接近 0，不会被算术均值拉到 12
        self.assertEqual(classify_tendency([23.833, 0.167]), "early")

    def test_current_estimate_must_not_define_baseline(self):
        """自指检查：拿当次估计反推倾向会把偏移吃掉。

        真实路径应显式传 early/typical/late；这里只记录「同一估计、不同倾向」
        会给出不同 offset，作为禁止自指的回归断言。
        """
        est = 4.01
        offsets = {t: phase_offset(est, t) for t in ("early", "typical", "late")}
        self.assertGreater(offsets["early"], offsets["typical"])
        self.assertGreater(offsets["typical"], offsets["late"])
        self.assertAlmostEqual(offsets["late"], est - DEFAULT_CONFIG.target.cbtmin_clock_late, places=6)


if __name__ == "__main__":
    unittest.main()
