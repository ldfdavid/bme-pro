"""分型特征计算（纯函数，无 I/O、无随机、无合成数据）。

只做"给定已聚合的输入，算什么"这件事；取数与分组留在调用方
（``scripts/plan_real.py``），这样这些函数可以直接用真实数据的聚合结果测试。
"""

from __future__ import annotations

from collections.abc import Sequence

HOURS_PER_DAY = 24


def _window_means(bins: Sequence[float], width: int) -> list[float]:
    """环形窗口均值（24 h 周期，窗口可跨午夜）。"""
    n = len(bins)
    return [
        sum(bins[(i + k) % n] for k in range(width)) / width
        for i in range(n)
    ]


def m10_l5(hourly: Sequence[float]) -> tuple[float, float] | None:
    """最活跃连续 10 h 均值与最不活跃连续 5 h 均值。"""
    if len(hourly) != HOURS_PER_DAY:
        return None
    return max(_window_means(hourly, 10)), min(_window_means(hourly, 5))


def relative_amplitude(
    hourly: Sequence[float],
    *,
    min_active_bins: int = 8,
) -> float | None:
    """相对振幅 RA = (M10 − L5) / (M10 + L5)，取值 [0, 1]。

    覆盖不足（活跃小时数少于一整天的一半）时返回 ``None``：
    佩戴时长不足的日夜节律不可比，硬算会得到虚高的 RA。
    """
    if len(hourly) != HOURS_PER_DAY:
        return None
    if sum(1 for v in hourly if v > 0) < min_active_bins:
        return None
    m10, l5 = m10_l5(hourly)  # type: ignore[misc]
    denom = m10 + l5
    if denom <= 0:
        return None
    return (m10 - l5) / denom


def nap_minutes(blocks: Sequence[tuple[float, float]], *, max_nap_hours: float = 2.0) -> float:
    """把时长短于 ``max_nap_hours`` 的睡眠块累计为小睡分钟数。"""
    return sum(dur * 60.0 for _, dur in blocks if 0 < dur < max_nap_hours)
