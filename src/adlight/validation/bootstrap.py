"""块自助法（block bootstrap）：给逐夜相位估计构造 90% 置信区间。

为什么用「块」而不是逐点重采样
------------------------------
相位估计来自 EKF 的平滑轨迹，相邻两夜的估计共享前一夜的后验，误差是自相关的。
按单个观测重采样会打散这种相关，区间被系统性做窄、覆盖率虚高。按「连续
``block`` 夜」重采样保留块内相关；``block = 2`` 时一个块至少覆盖一个完整
平滑窗，这也是 plan.md B3 指定的块长上限（1–2 夜）。

口径
----
- 输入是**逐夜相位估计**（小时，[0, 24)），不是逐分钟观测；
- 重采样后取圆周均值，得到「该受试者平均相位」的 bootstrap 分布；
- 90% 区间取该分布的第 5 / 95 百分位，围绕点估计展开，跨 0 点自动回绕；
- 覆盖率判据见 :func:`phase_coverage`，与 :mod:`adlight.validation.metrics`
  的 ``ci_coverage`` 同一口径。

注意：真实数据上「参照」与「估计」同源，覆盖率只说明对参照的覆盖，
不代表对真值的置信度（见 ``docs/30-validation/bias-vs-noise.md``）。
"""

from __future__ import annotations

import math

import numpy as np

TWO_PI = 2.0 * math.pi


def circular_mean(hours, period: float = 24.0):
    """圆周均值（小时）。忽略 NaN；全空返回 NaN。"""
    values = np.asarray(hours, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    ang = TWO_PI * values / period
    mean_sin = float(np.sin(ang).mean())
    mean_cos = float(np.cos(ang).mean())
    return float((math.atan2(mean_sin, mean_cos) * period / TWO_PI) % period)


def wrap_deviation(delta, period: float = 24.0):
    """把小时差折回 ``(−period/2, period/2]``。"""
    return (np.asarray(delta, dtype=float) + period / 2.0) % period - period / 2.0


def block_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """生成块重采样下标：把 ``[0, n)`` 按长度为 ``block`` 的块有放回抽取。

    块起点只取 0、block、2·block …（最后一块可能不足 block 个），
    拼起来截到 ``n`` 个。返回的是一维下标数组，可以带重复。
    """
    if n <= 0:
        return np.empty(0, dtype=int)
    if block < 1:
        raise ValueError("block 必须 >= 1")
    starts = np.arange(0, n, block)
    picked = rng.choice(starts, size=int(math.ceil(n / block)) + 1, replace=True)
    idx = np.concatenate([np.arange(s, min(s + block, n)) for s in picked])
    # 最后一块可能不足 block 个，多抽一块再截断，保证长度恰好是 n
    while idx.size < n:
        s = rng.choice(starts)
        idx = np.concatenate([idx, np.arange(s, min(s + block, n))])
    return idx[:n]


def block_bootstrap_phase(
    values,
    block: int = 1,
    n_boot: int = 2000,
    seed: int = 0,
    period: float = 24.0,
) -> tuple[float, float, float]:
    """对逐夜相位估计做块自助，返回 ``(center, lo, hi)``（小时）。

    区间为围绕圆周点估计的 90% 百分位区间，``lo``/``hi`` 可能跨越 0 点
    （例如 ``lo=23.6``、``hi=0.4``），用 :func:`phase_coverage` 判断覆盖。
    """
    values = np.asarray(values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return (float("nan"), float("nan"), float("nan"))
    if values.size == 1:
        v = float(values[0]) % period
        return (v, v, v)

    center = circular_mean(values, period)
    rng = np.random.default_rng(seed)
    means = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        idx = block_indices(values.size, block, rng)
        means[i] = circular_mean(values[idx], period)

    dev = wrap_deviation(means - center, period)
    lo_dev, hi_dev = np.percentile(dev, [5.0, 95.0])
    lo = (center + lo_dev) % period
    hi = (center + hi_dev) % period
    return (center, float(lo), float(hi))


def phase_coverage(reference: float, lo: float, hi: float, period: float = 24.0) -> bool:
    """参照相位是否落在 ``[lo, hi]`` 区间内；区间可跨 0 点。"""
    if not (np.isfinite(reference) and np.isfinite(lo) and np.isfinite(hi)):
        return False
    width = (hi - lo) % period
    center = (lo + width / 2.0) % period
    return bool(abs(float(wrap_deviation(reference - center, period))) <= width / 2.0 + 1e-9)


def ci_width(lo: float, hi: float, period: float = 24.0) -> float:
    """区间宽度（小时，按圆周展开），用于报告区间是否被缺失率撑大。"""
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return float("nan")
    return float((hi - lo) % period)
