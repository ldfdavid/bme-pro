"""state_machine：S0–S7 全转移路径覆盖与 S7 临床联锁语义。

状态机优先级（state_machine.next_state）：S7 临床联锁 > S5 用药暂停 >
S6 安全模式（无数据 / 高不确定度）> S4 夜间守护 > 主链 S0→S1→S2→S3。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.decision.state_machine import StateInput, next_state  # noqa: E402


def state(**kw) -> StateInput:
    base = dict(nights_available=7, missing_rate=0.0, tau_sigma=0.5)
    base.update(kw)
    return StateInput(**base)


class TestNextState(unittest.TestCase):
    def test_s7_clinical_interlock_wins_over_everything(self):
        # 事件态优先级：临床联锁优先于用药暂停/夜间守护
        s = state(clinical_interlock=True, medication_pause=True, night_time=True)
        st, note = next_state(s)
        self.assertEqual(st, "S7")
        self.assertIn("停光并转人工随访", note)

    def test_s5_medication_pause(self):
        st, _ = next_state(state(medication_pause=True))
        self.assertEqual(st, "S5")

    def test_s6_no_valid_night_days(self):
        # 连续无有效夜数达到 config.safety.no_data_stop_days（3）
        st, note = next_state(state(no_valid_night_days=3))
        self.assertEqual(st, "S6")
        self.assertIn("停光并转人工随访", note)

    def test_missing_rate_does_not_trigger_s6_alone(self):
        # 与 ADR-0004 一致：缺失率不单独触发安全模式；数据层由有效性门处理
        st, _ = next_state(state(missing_rate=0.6))
        self.assertEqual(st, "S3")

    def test_s6_tau_sigma_at_least_3(self):
        st, _ = next_state(state(tau_sigma=3.0))
        self.assertEqual(st, "S6")

    def test_s4_night_time(self):
        st, _ = next_state(state(night_time=True))
        self.assertEqual(st, "S4")

    def test_main_chain_s0_s1_s2_s3(self):
        # 主链按可用夜数推进：0 夜 S0、2 夜 S1、5 夜 S2、7 夜 S3
        for nights, want in [(0, "S0"), (2, "S1"), (5, "S2"), (7, "S3")]:
            st, _ = next_state(state(nights_available=nights))
            self.assertEqual(st, want, f"{nights} 夜应落在 {want}")

    def test_s6_wins_over_main_chain(self):
        # 守护态优先级：S6 高于主链 S3（触发量是 σ_tau，不是缺失率）
        st, _ = next_state(state(nights_available=7, tau_sigma=3.0))
        self.assertEqual(st, "S6")


if __name__ == "__main__":
    unittest.main()
