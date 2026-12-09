"""余弦拟合（cosinor）及其不确定度。

本仓库只在两处使用 cosinor：

1. 特征提取与个体基线建模（多日平均波形、振幅、峰相位）；
2. 作为对照基线，与带质量门控的非线性滤波比较（报告 5.3 节）。

cosinor 假定节律是单一（或双）谐波的 24 h 正弦，要求记录基本连续，
对缺失段与低振幅节律敏感，且只给一个静态相位、不给逐日不确定度。
因此它不作为最终相位估计器。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TWO_PI = 2.0 * np.pi


def wrap_hours(delta: np.ndarray | float, period: float = 24.0) -> np.ndarray:
    """把小时差折回 (−period/2, period/2]。"""
    return (np.asarray(delta, dtype=float) + period / 2.0) % period - period / 2.0


def circular_mean(hours: np.ndarray, period: float = 24.0) -> float:
    """小时值的圆周平均（处理跨零点相位）。

    注意浮点吸附：当两个相位对称分布在 0 两侧（如 23.5 与 0.5）时，
    平均方向应为 0，但 atan2 可能返回 -1e-16，取模后变成 period−ε。
    这里把落在 period 附近的值吸附到 0，否则跨零点平均会返回 24.0 而非 0.0。
    """
    ang = TWO_PI * np.asarray(hours, dtype=float) / period
    val = float((np.arctan2(np.mean(np.sin(ang)), np.mean(np.cos(ang))) * period / TWO_PI) % period)
    return 0.0 if period - val < 1e-9 else val


def circular_diff(a: float, b: float, period: float = 24.0) -> float:
    """a − b 的最小圆周差，落在 (−period/2, period/2]。"""
    return float(wrap_hours(np.asarray(a - b), period))


@dataclass(frozen=True)
class CosinorResult:
    """单次 cosinor 拟合结果。秒相位单位为小时。"""

    mesor: float
    amplitude: float
    acrophase: float  # 峰相位，小时，[0, period)
    r2: float
    beta: np.ndarray
    fitted: np.ndarray

    def __getitem__(self, key: str) -> float:  # 兼容字典式访问
        return getattr(self, key)


def cosinor(
    t_hours: np.ndarray,
    y: np.ndarray,
    period: float = 24.0,
    harmonics: int = 1,
) -> CosinorResult:
    """最小二乘 cosinor 拟合。

    模型：y = M + Σ_k [A_k cos(kωt) + B_k sin(kωt)]，ω = 2π/period。
    主谐波峰相位 acrophase = atan2(B_1, A_1) / ω，落在 [0, period)。

    参数
    ----
    t_hours : 时间轴（小时，可跨多日，取模前的时间）
    y       : 观测值，允许含 NaN
    harmonics : 谐波数，1 或 2
    """
    t = np.asarray(t_hours, dtype=float)
    y = np.asarray(y, dtype=float)
    if t.shape != y.shape:
        raise ValueError("t_hours 与 y 长度必须一致")
    mask = np.isfinite(t) & np.isfinite(y)
    if mask.sum() < 2 * harmonics + 2:
        raise ValueError("有效样本过少，无法拟合 cosinor")
    # 为什么最小样本量是 2·harmonics + 2：模型参数共 2k+1 个
    # （mesor + k 对 sin/cos 系数），再留 1 个自由度；
    # lstsq 对欠定系统会返回无穷多解之一，必须显式拒绝而不是给一个
    # 看似正常的数。

    t, y = t[mask], y[mask]
    w = TWO_PI / period
    cols = [np.ones_like(t)]
    for k in range(1, harmonics + 1):
        cols.append(np.cos(k * w * t))
        cols.append(np.sin(k * w * t))
    X = np.column_stack(cols)

    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    mesor = float(beta[0])
    a1, b1 = float(beta[1]), float(beta[2])
    amplitude = float(np.hypot(a1, b1))
    acrophase = float((np.arctan2(b1, a1) / w) % period)

    fitted = X @ beta
    ss_res = float(np.sum((y - fitted) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

    return CosinorResult(
        mesor=mesor,
        amplitude=amplitude,
        acrophase=acrophase,
        r2=r2,
        beta=beta,
        fitted=fitted,
    )


def bootstrap_acrophase_ci(
    t_hours: np.ndarray,
    y: np.ndarray,
    period: float = 24.0,
    n_boot: int = 200,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float]:
    """残差自助法给出 acrophase 的 (1−alpha) 置信区间。

    对残差重采样、重建序列后重复拟合；相位在圆周上取分位数，
    以避免 23:50 与 00:10 被错误地当作相距 23.7 h。
    """
    t = np.asarray(t_hours, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(t) & np.isfinite(y)
    fit = cosinor(t[mask], y[mask], period=period)
    resid = y[mask] - fit.fitted

    rng = np.random.default_rng(seed)
    samples = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        yb = fit.fitted + rng.choice(resid, size=resid.size, replace=True)
        samples[i] = cosinor(t[mask], yb, period=period).acrophase
    # 为什么用残差自助而不是案例自助：时间轴（设计矩阵）保持不变，
    # 只扰动观测噪声，符合「拟合正确、噪声同分布」的假设；
    # 案例自助会连时间结构一起扰动，把某时刻的坏值复制多次，扭曲相位。

    # 以峰相位为参照把自助样本展开到同一分支，再取分位
    centered = fit.acrophase + wrap_hours(samples - fit.acrophase, period)
    lo, hi = np.percentile(centered, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo % period), float(hi % period)
    # 为什么分位前先展开到同一分支：CI 端点可能跨 0 点，直接 percentile
    # 会把 23.9 与 0.1 当成相距 23.8 h；以拟合峰为原点展开后，
    # 分位才有几何意义（与 circular_mean 的浮点吸附是同一动机）。
