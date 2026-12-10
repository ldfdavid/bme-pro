"""门控 EKF 的单元测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.sensing.phase import init_from_cosinor  # noqa: E402
from adlight.sensing.phase.ekf import GatedEKF, run_gated_ekf  # noqa: E402
from adlight.metrics import circular_mae  # noqa: E402


def clean_series(acrophase=15.0, amp=0.4, base=0.3, n_hours=24 * 7, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(n_hours, dtype=float)
    z = base + amp * np.cos(2 * np.pi * (t - acrophase) / 24.0)
    if noise:
        z = z + rng.normal(0, noise, n_hours)
    return t, z


class TestGatedEKF(unittest.TestCase):
    def test_tracks_clean_sinusoid(self):
        t, z = clean_series(acrophase=15.0)
        init = init_from_cosinor(t, z)
        out = run_gated_ekf(t, z, 1.0, r_obs=0.01, **init)
        self.assertLess(circular_mae(out["phase_hours"], np.full_like(t, 15.0)) * 60, 10.0)

    def test_zero_weight_freezes_update(self):
        t, z = clean_series(acrophase=15.0, n_hours=48)
        ekf = GatedEKF(theta0=3.0, amp0=0.4, base0=0.3, p0=(0.001, 1e-9, 1e-9))
        for i in range(len(t)):
            ekf.predict(1.0)
            ekf.update(z[i], 0.0, t[i])
        self.assertAlmostEqual(ekf.phase_hours, (3.0 + 48) % 24, places=6)

    def test_weight_moves_state(self):
        ekf = GatedEKF(theta0=15.0, amp0=0.4, base0=0.3, r_obs=0.01, p0=(1.0, 1e-9, 1e-9))
        # 观测值与 θ=12 h 一致，权重 1 时应把状态拉向 12
        z = 0.3 + 0.4 * np.cos(2 * np.pi * (0.0 - 12.0) / 24.0)
        before = ekf.phase_hours
        ekf.update(z, 1.0, 0.0)
        self.assertNotAlmostEqual(ekf.phase_hours, before, places=3)
        delta = (ekf.phase_hours - 12.0 + 12) % 24 - 12
        self.assertLess(abs(delta), abs((before - 12.0 + 12) % 24 - 12))

    def test_uncertainty_grows_without_data(self):
        t = np.arange(48.0)
        z = np.full_like(t, np.nan)
        out = run_gated_ekf(t, z, 1.0, **init_from_cosinor(*clean_series(n_hours=48)))
        self.assertGreater(out["phase_sd_hours"][-1], out["phase_sd_hours"][0])

    def test_phase_in_range(self):
        t, z = clean_series(acrophase=23.5, n_hours=72)
        out = run_gated_ekf(t, z, 1.0, **init_from_cosinor(t, z))
        self.assertTrue(np.all(out["phase_hours"] >= 0))
        self.assertTrue(np.all(out["phase_hours"] < 24.0))

    def test_confidence_interval_contains_estimate(self):
        ekf = GatedEKF(theta0=10.0, amp0=0.4, base0=0.3, p0=(0.5, 1e-9, 1e-9))
        lo, hi = ekf.confidence_interval(0.9)
        width = (hi - lo) % 24.0
        center = (lo + width / 2) % 24.0
        self.assertLess(abs((center - ekf.phase_hours + 12) % 24 - 12), 1e-9)
        self.assertGreater(width, 0.5)

    def test_noise_defaults_come_from_config(self):
        """q_*、r_obs、p0 的默认值解析自 DEFAULT_CONFIG.ekf（唯一来源）。"""
        ekf = GatedEKF(theta0=3.0, amp0=0.4, base0=0.3)
        p = DEFAULT_CONFIG.ekf
        self.assertEqual(ekf.q_theta, p.q_theta)
        self.assertEqual(ekf.q_amp, p.q_amp)
        self.assertEqual(ekf.q_base, p.q_base)
        self.assertEqual(ekf.r_obs, p.r_obs)
        self.assertTrue(np.allclose(np.diag(ekf.P), [p.p0_theta, p.p0_amp, p.p0_base]))

    def test_explicit_noise_params_unchanged(self):
        """显式传参行为与收编前完全一致，不被 config 默认值覆盖。"""
        ekf = GatedEKF(
            theta0=3.0,
            amp0=0.4,
            base0=0.3,
            q_theta=0.5,
            q_amp=2e-5,
            q_base=3e-5,
            r_obs=0.7,
            p0=(1.0, 2e-6, 3e-6),
        )
        self.assertEqual(ekf.q_theta, 0.5)
        self.assertEqual(ekf.q_amp, 2e-5)
        self.assertEqual(ekf.q_base, 3e-5)
        self.assertEqual(ekf.r_obs, 0.7)
        self.assertTrue(np.allclose(np.diag(ekf.P), [1.0, 2e-6, 3e-6]))
        self.assertTrue(np.allclose(np.diag(ekf.Q_unit), [0.25, 4e-10, 9e-10]))


if __name__ == "__main__":
    unittest.main()
