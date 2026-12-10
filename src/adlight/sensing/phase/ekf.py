"""质量门控的扩展卡尔曼滤波（gated EKF）相位估计器。

状态向量 x = [θ, A, B]ᵀ，其中 θ 为 **acrophase（峰相位，钟表小时）**，
A 为振幅，B 为基线（mesor）。观测方程在时刻 t 为

    z(t) = B + A·cos(2π·(t − θ)/24) + v,   v ~ N(0, R/λ)

θ 的转移为慢漂移：

    θ(k+1) = θ(k) + ω_θ

与报告 3.3 节的累计相位角写法等价：若令 φ(t) = 2π(t − θ)/24，则
φ(k+1) = φ(k) + (2π/24)·Δt + ω_φ，两种参数化只差一个坐标变换；这里直接
以 acrophase 为状态，省去每步的角度折算，也让输出与 cosinor 的 acrophase
可直接比较。

单通道标量观测无法同时辨识 θ、A、B。因此 A、B 由 7–14 天基线先验固定
（初始方差取极小、过程噪声取极小），逐日只更新 θ；这也是报告中
「cosinor 只做基线与对照、最终相位由滤波给出」的实现方式。

观测权重 λ 来自 :mod:`adlight.quality`：R_eff = R/λ；λ = 0（D 级）时跳过更新。

噪声参数唯一来源
----------------
q_theta / q_amp / q_base / r_obs / p0 的唯一来源为 ``config.EKFParams``
（2026-12-10 收编，参数真相源纪律）：``GatedEKF`` 的对应字段默认 ``None``，
在 ``__post_init__`` 里解析到 ``DEFAULT_CONFIG.ekf``；显式传参与收编前
行为完全一致。
"""

from __future__ import annotations

from dataclasses import dataclass
from math import erf, sqrt

import numpy as np

from ...config import DEFAULT_CONFIG

TWO_PI = 2.0 * np.pi
DEFAULT_PERIOD_H = 24.0
#: 相位方差下限（hour²），避免数值上把 P 压到 0
MIN_PHASE_VAR = 1e-6


def wrap_hours(hours: np.ndarray | float, period: float = DEFAULT_PERIOD_H) -> np.ndarray:
    """把小时值折回 [0, period)。"""
    return np.mod(hours, period)


@dataclass
class GatedEKF:
    """三状态门控 EKF（acrophase 参数化）。

    Parameters
    ----------
    theta0 : 初始 acrophase（小时，[0, 24)）
    amp0, base0 : 基线先验给出的振幅与基线
    period_h : 节律周期（小时）
    q_theta : acrophase 漂移的过程噪声（小时/√h）；None 时取 config.EKFParams.q_theta
    q_amp, q_base : 振幅与基线的过程噪声，默认极小（视为常量）；None 时取 config 对应值
    r_obs : 观测噪声方差；None 时取 config.EKFParams.r_obs
    p0 : 初始协方差；标量或 (θ, A, B) 三元组；None 时取 config.EKFParams 的
         (p0_theta, p0_amp, p0_base)
    """

    theta0: float = 0.0
    amp0: float = 1.0
    base0: float = 0.0
    period_h: float = DEFAULT_PERIOD_H
    q_theta: float | None = None
    q_amp: float | None = None
    q_base: float | None = None
    r_obs: float | None = None
    p0: float | tuple[float, float, float] | None = None

    def __post_init__(self) -> None:
        ekf_cfg = DEFAULT_CONFIG.ekf
        if self.q_theta is None:
            self.q_theta = ekf_cfg.q_theta
        if self.q_amp is None:
            self.q_amp = ekf_cfg.q_amp
        if self.q_base is None:
            self.q_base = ekf_cfg.q_base
        if self.r_obs is None:
            self.r_obs = ekf_cfg.r_obs
        if self.p0 is None:
            self.p0 = (ekf_cfg.p0_theta, ekf_cfg.p0_amp, ekf_cfg.p0_base)
        # 为什么字段默认 None、在 __post_init__ 里解析，而不是直接把 config
        # 值写进类默认：dataclass 默认值在类定义时只求值一次，此后 config
        # 的任何改动（自定义 cfg、敏感性分析）都不会反映到新实例上；
        # None + 运行时解析保证「唯一来源」在每次构造时都成立。
        self.x = np.array([float(np.mod(self.theta0, self.period_h)), self.amp0, self.base0], dtype=float)
        diag = np.broadcast_to(np.asarray(self.p0, dtype=float), (3,)).copy()
        self.P = np.diag(diag).astype(float)
        self.Q_unit = np.diag([self.q_theta**2, self.q_amp**2, self.q_base**2]).astype(float)
        # 为什么初始方差里 θ 大、A/B 极小：单通道观测无法同时辨识
        # θ、A、B（模块 docstring 已述），A/B 由基线先验固定；
        # 把这个「不敢动 A/B」写进 P0 而不是每步重设，滤波器全程
        # 都不会把 A/B 放开，避免估计漂向协方差最大的方向。

    # ------------------------------------------------------------------ 预测
    def predict(self, dt_hours: float) -> None:
        """推进 dt 小时：acrophase 只做慢漂移，不确定度随时长增长。"""
        if dt_hours < 0:
            raise ValueError("dt_hours 必须非负")
        dt = float(dt_hours)
        self.x[0] = float(np.mod(self.x[0], self.period_h))
        self.P = self.P + self.Q_unit * max(dt, 1e-6)
        # 为什么预测只涨方差、不动均值：相位漂移建模为零均值随机游走，
        # 均值保持不变、不确定度随时间线性积累；
        # max(dt, 1e-6) 是防 dt=0 的连续采样把协方差冻住。

    # ------------------------------------------------------------------ 更新
    def update(self, z: float, lam: float, t_hours: float) -> None:
        """以 t_hours 时刻的观测 z 与观测权重 λ 更新；λ = 0 时跳过。"""
        lam = float(np.clip(lam, 0.0, 1.0))
        if lam <= 0.0:
            return
        # 为什么 λ = 0 直接跳过更新：R/λ 发散，增益不可定义；
        # D 级的语义是「停止更新、只做外推」（quality.py 的 SAFE MODE
        # 约定），跳过更新正是这个语义在滤波器里的实现。

        theta, amp, base = self.x
        ang = TWO_PI * (t_hours - theta) / self.period_h
        h = np.array([amp * TWO_PI / self.period_h * np.sin(ang), np.cos(ang), 1.0], dtype=float)
        r_eff = self.r_obs / lam

        s = float(h @ self.P @ h) + r_eff
        k = (self.P @ h) / s
        innovation = float(z) - (base + amp * np.cos(ang))

        self.x = self.x + k * innovation
        self.x[0] = float(np.mod(self.x[0], self.period_h))
        # Joseph 形式，保持协方差对称正定
        i_kh = np.eye(3) - np.outer(k, h)
        self.P = i_kh @ self.P @ i_kh.T + r_eff * np.outer(k, k)
        self.P = 0.5 * (self.P + self.P.T)
        self.P[0, 0] = max(self.P[0, 0], MIN_PHASE_VAR)
        # 为什么用 Joseph 形式并强制对称：标准形式 (I−KH)P 在长时间运行
        # 中会因舍入误差失去对称正定，方差可能变成负数；
        # 为什么给相位方差设下限：P[0,0] 被压到 0 后滤波器会「锁定」
        # 当前相位、拒绝一切后续观测，下限保证它永远可被新数据拉动。

    # ------------------------------------------------------------------ 读取
    @property
    def phase_hours(self) -> float:
        """当前 acrophase 估计（小时）。"""
        return float(np.mod(self.x[0], self.period_h))

    @property
    def phase_std_hours(self) -> float:
        """acrophase 标准差（小时）。"""
        return float(np.sqrt(max(self.P[0, 0], 0.0)))

    @property
    def amplitude(self) -> float:
        return float(abs(self.x[1]))

    @property
    def mesor(self) -> float:
        return float(self.x[2])

    def confidence_interval(self, level: float = 0.90) -> tuple[float, float]:
        """acrophase 的高斯近似置信区间（小时，可能跨界，按圆周处理）。"""
        lo_z, hi_z = 0.0, 4.0
        for _ in range(60):
            mid = 0.5 * (lo_z + hi_z)
            if erf(mid / sqrt(2.0)) < level:
                lo_z = mid
            else:
                hi_z = mid
        z_crit = 0.5 * (lo_z + hi_z)

        c = self.phase_hours
        sd = max(self.phase_std_hours, 1e-6)
        return (c - z_crit * sd) % self.period_h, (c + z_crit * sd) % self.period_h
        # 为什么 z 分位用 erf 二分而不是查表：标准库没有正态分位数表，
        # 二分 60 次已到双精度极限，避免为一行代码引入 scipy。


def init_from_cosinor(t_hours: np.ndarray, z: np.ndarray) -> dict[str, float]:
    """用 cosinor 拟合给出 EKF 的 (θ0, A0, B0) 先验。"""
    from .cosinor import cosinor

    fit = cosinor(np.asarray(t_hours, float), np.asarray(z, float))
    return {
        "theta0": float(fit.acrophase % DEFAULT_PERIOD_H),
        "amp0": float(max(fit.amplitude, 1e-6)),
        "base0": float(fit.mesor),
    }
    # 为什么 amp0 钳到 1e-6：全零/极低振幅序列的 cosinor 振幅可能为 0，
    # 而观测雅可比对 θ 的分量正比于振幅——amp=0 时相位完全不可辨识，
    # 钳一个下限保证滤波器还有可用的观测方向。


def run_gated_ekf(
    t_hours: np.ndarray,
    z: np.ndarray,
    lam: np.ndarray | float,
    theta0_hours: float = 0.0,
    **ekf_kwargs,
) -> dict[str, np.ndarray]:
    """在一段（可含缺失）序列上顺序运行门控 EKF。

    Parameters
    ----------
    t_hours : 采样时刻（小时，单调递增，可跨日）
    z       : 观测，NaN 表示缺失并跳过更新
    lam     : 观测权重，标量或与 t 等长

    返回
    ----
    dict，含 ``phase_hours``、``phase_sd_hours``、``ci_low``、``ci_high``、
    ``amplitude``、``mesor``、``weight`` 七个等长数组。
    """
    t = np.asarray(t_hours, dtype=float)
    z = np.asarray(z, dtype=float)
    if t.shape != z.shape:
        raise ValueError("t_hours 与 z 长度必须一致")
    if np.ndim(lam) == 0:
        lam_arr = np.full(t.shape, float(lam))
    else:
        lam_arr = np.broadcast_to(np.asarray(lam, dtype=float), t.shape)

    ekf_kwargs.setdefault("theta0", float(theta0_hours))
    ekf = GatedEKF(**ekf_kwargs)

    n = t.size
    out = {
        "phase_hours": np.empty(n),
        "phase_sd_hours": np.empty(n),
        "amplitude": np.empty(n),
        "mesor": np.empty(n),
        "ci_low": np.empty(n),
        "ci_high": np.empty(n),
        "weight": np.asarray(lam_arr, dtype=float).copy(),
    }

    prev_t = t[0]
    for i in range(n):
        dt = float(t[i] - prev_t)
        if dt > 0:
            ekf.predict(dt)
            prev_t = t[i]
        if np.isfinite(z[i]):
            ekf.update(z[i], float(lam_arr[i]), float(t[i]))

        out["phase_hours"][i] = ekf.phase_hours
        out["phase_sd_hours"][i] = ekf.phase_std_hours
        out["amplitude"][i] = ekf.amplitude
        out["mesor"][i] = ekf.mesor
        lo, hi = ekf.confidence_interval(0.90)
        out["ci_low"][i], out["ci_high"][i] = lo, hi

    return out
