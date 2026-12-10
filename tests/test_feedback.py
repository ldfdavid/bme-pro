"""反馈层依从性记录：ratio 封顶是合规率语义，过曝查未封顶原始量。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.feedback.records import Adherence  # noqa: E402


class TestAdherence(unittest.TestCase):
    def test_ratio_is_compliance_rate(self):
        """满额点亮与超时点亮同为合规 1.0：ratio 不区分过曝。"""
        full = Adherence(prescribed_min=60, lit_min=60)
        over = Adherence(prescribed_min=60, lit_min=90)
        self.assertEqual(full.ratio, 1.0)
        self.assertEqual(over.ratio, 1.0)  # 封顶掩盖了过曝

    def test_overage_exposed_in_raw_fields(self):
        """过曝必须查原始量：raw_ratio 与 overage_min 不受封顶影响。"""
        over = Adherence(prescribed_min=60, lit_min=90)
        self.assertAlmostEqual(over.raw_ratio, 1.5, places=6)
        self.assertEqual(over.overage_min, 30)
        self.assertIn("过曝", over.note)
        self.assertIn("30", over.note)

    def test_no_overage_when_under_prescribed(self):
        under = Adherence(prescribed_min=60, lit_min=45)
        self.assertAlmostEqual(under.raw_ratio, 0.75, places=6)
        self.assertEqual(under.overage_min, -15)
        self.assertNotIn("过曝", under.note)

    def test_zero_prescription_division_guard(self):
        """除零保护：处方为 0 时 ratio 与 raw_ratio 返回 0，不抛异常。"""
        a = Adherence(prescribed_min=0, lit_min=30)
        self.assertEqual(a.ratio, 0.0)
        self.assertEqual(a.raw_ratio, 0.0)
        self.assertEqual(a.overage_min, 30)

    def test_note_keeps_original_disclaimer(self):
        a = Adherence(prescribed_min=60, lit_min=60)
        self.assertIn("只回答灯亮没亮", a.note)
        self.assertIn("不可反推实测剂量", a.note)


if __name__ == "__main__":
    unittest.main()
