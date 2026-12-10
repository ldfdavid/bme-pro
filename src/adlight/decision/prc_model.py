"""相位反应曲线（PRC）—— 正问题与反问题。

坐标定义
--------
``tau`` = 距离 CBTmin 的小时数，取 ``[0, 24)``，正方向为时间前进。

    tau ≈ 0      CBTmin 邻域，禁给光
    tau ≈ 4.05   前移峰（晨间）
    tau ≈ 19.38  后移峰（傍晚）
    tau ∈ (6.7, 12.7)  无治疗窗

与中期汇报 3.5 节的差别：原点从「睡眠中点」换成可测量的生理量 CBTmin，
峰位改为 Khalsa 2003 原文值——前移峰 +4.05 h、后移峰 +19.38 h（= CBTmin
前 4.62 h）。原稿相对睡眠中点的 5.0 / 17.5 及其加常数换算出的 3.7 / 16.2
与原文不符（差 0.35 / 3.18 h），2026-12-10 已废止（见 ``config.PRCParams``
与 ADR-0002）。曲线函数形式、幅值与剂量参数不变，行为从 config 读峰位。

模型
----
    Δφ(tau, D) = K(D) · [ Ad·g(tau; 后移峰) − Aa·g(tau; 前移峰) ] · w(tau)

    K(D) = D / (D + D50)                      剂量饱和（Zeitzer 2000 形式）
    g    = exp(−(tau − peak)² / (2σ²))        高斯峰
    w    = 1 − exp(−d² / (2σw²))              CBTmin 邻域乘性窗，d 为到 0 的圆周距离

Δφ > 0 为延迟，Δφ < 0 为前移。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import DEFAULT_CONFIG, AppConfig, PRCParams

HOURS_PER_DAY = 24.0


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def wrap(tau: float, period: float = HOURS_PER_DAY) -> float:
    """把任意小时数折到 ``[0, period)``。"""
    return tau % period


def circular_distance(a: float, b: float, period: float = HOURS_PER_DAY) -> float:
    """圆周上的最小距离（0 到 period/2）。"""
    d = abs(wrap(a - b, period))
    return min(d, period - d)


def hms(hours: float) -> str:
    """浮点小时 → ``HH:MM``（四舍五入到分钟）。"""
    total = int(round(hours * 60)) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


# --------------------------------------------------------------------------- #
# 剂量饱和
# --------------------------------------------------------------------------- #
def saturation(dose: float, D50: float) -> float:
    """K(D) = D / (D + D50)；负数或零剂量返回 0。"""
    if dose <= 0:
        return 0.0
    return dose / (dose + D50)


def dose_for_saturation(k: float, D50: float) -> float | None:
    """K(D) 的反函数：给定饱和比求剂量。K ≥ 1 不可达，返回 None。"""
    if k <= 0:
        return 0.0
    if k >= 1:
        return None
    return k * D50 / (1.0 - k)


# --------------------------------------------------------------------------- #
# 曲线本体
# --------------------------------------------------------------------------- #
def window(tau: float, p: PRCParams = DEFAULT_CONFIG.prc) -> float:
    """CBTmin 邻域乘性窗 w(tau)，取值 [0, 1)。

    注意这里用的是**到 0 的圆周距离**，因此 tau=23 与 tau=1 同样被压制，
    跨午夜不需要额外处理。
    """
    d = circular_distance(tau, 0.0)
    return 1.0 - math.exp(-(d * d) / (2.0 * p.window_sigma**2))


def shape(tau: float, p: PRCParams = DEFAULT_CONFIG.prc, discount: float | None = None) -> float:
    """K = 1 时的相移（h）。正为延迟，负为前移。

    把乘法窗并入形状，后面的反解就退化成一次线性除法。
    """
    tau = wrap(tau)
    aa, ad = p.amplitude(discount)
    advance = aa * math.exp(-((tau - p.advance_peak) ** 2) / (2.0 * p.sigma**2))
    delay = ad * math.exp(-((tau - p.delay_peak) ** 2) / (2.0 * p.sigma**2))
    return (delay - advance) * window(tau, p)


def phase_shift(
    tau: float,
    dose: float,
    p: PRCParams = DEFAULT_CONFIG.prc,
    discount: float | None = None,
) -> float:
    """正问题：给定时点与剂量，求相移（h）。"""
    return saturation(dose, p.d50) * shape(tau, p, discount)


def max_shift(tau: float, p: PRCParams = DEFAULT_CONFIG.prc, discount: float | None = None) -> float:
    """该时点在剂量 → ∞ 时的极限相移（带符号）。"""
    return shape(tau, p, discount)


def inverse_dose(
    tau: float,
    target: float,
    p: PRCParams = DEFAULT_CONFIG.prc,
    discount: float | None = None,
) -> float | None:
    """反问题：要在此刻得到 ``target`` 相移，需要多少剂量（kEDI·h）。

    返回 None 表示该时点在物理上不可达（方向不符，或所需剂量超过饱和上限），
    planner 据此不采用该候选。剂量超出单次可执行上限时不在这里处理，而是由
    planner 按上限截断（不剔除候选、也不截断预测相移），见 `docs/40-safety`
    决策层约束表与 planner 模块 docstring（对应汇报 3.5 节末段）。
    """
    s = max_shift(tau, p, discount)
    if s == 0.0:
        return None
    if (s > 0) != (target > 0):
        return None  # 方向相反，加剂量只会更糟
    k = abs(target) / abs(s)
    return dose_for_saturation(k, p.d50)


def sensitivity(
    tau: float,
    p: PRCParams = DEFAULT_CONFIG.prc,
    discount: float | None = None,
    eps: float = 0.01,
) -> float:
    """d(shape)/d(tau)，单位 h 相移 per h 锚点误差。

    用于误差预算：σ_Δφ ≈ |sensitivity| · σ_tau。
    前移峰两侧约 0.1–0.25 h/h（AD 折减 0.6 时），峰顶本身接近 0。
    """
    return (shape(tau + eps, p, discount) - shape(tau - eps, p, discount)) / (2 * eps)


@dataclass(frozen=True)
class CurvePoint:
    tau: float
    shift: float
    in_dead_zone: bool
    near_cbtmin: bool


def sample_curve(
    step_min: int = 15,
    p: PRCParams = DEFAULT_CONFIG.prc,
    discount: float | None = None,
    dead_zone: tuple[float, float] | None = None,
    safety_zone: float | None = None,
) -> list[CurvePoint]:
    """按步长采样，供 UI 直接绘制（避免前端重复实现模型）。

    ``dead_zone`` / ``safety_zone`` 默认取 ``DEFAULT_CONFIG.planner`` 的值，
    **不在函数签名里复写数值**——否则同一阈值会有第二个来源。
    """
    if dead_zone is None:
        dead_zone = DEFAULT_CONFIG.planner.dead_zone
    if safety_zone is None:
        safety_zone = DEFAULT_CONFIG.planner.safety_zone
    step = step_min / 60.0
    n = int(round(HOURS_PER_DAY / step))
    out: list[CurvePoint] = []
    for i in range(n):
        tau = i * step
        out.append(
            CurvePoint(
                tau=tau,
                shift=shape(tau, p, discount),
                in_dead_zone=dead_zone[0] <= tau <= dead_zone[1],
                near_cbtmin=circular_distance(tau, 0.0) < safety_zone,
            )
        )
    return out


def peak_times(p: PRCParams = DEFAULT_CONFIG.prc) -> tuple[float, float, float | None]:
    """返回 (前移峰时点, 后移峰时点, 零点)。

    零点用二分法在 ``[8, 14]`` 内求一次符号变化，供文档与自检使用。
    """
    lo, hi = 8.0, 14.0
    f_lo = shape(lo, p)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        f_mid = shape(mid, p)
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    zero = 0.5 * (lo + hi)
    return p.advance_peak, p.delay_peak, zero
