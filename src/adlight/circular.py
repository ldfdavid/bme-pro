"""圆周统计基础工具（单一实现源）。

为什么单列模块
--------------
anchors 与 planner 曾各有一份 ``circular_median`` 实现且算法不同
（向量均值选展开原点 vs 首样本参照展开），边界行为不一致；
2026-12-10 统一为本模块实现（审查报告 P2-13）。

实现采用「向量均值选展开原点 + 普通中位数」的两步法：向量均值对
离群夜敏感，只用来选展开原点；最终取中位数，一次 3:00 的坏夜不会
把 5:00 的典型中点拉到 12:00 附近。
"""

from __future__ import annotations

import math
from statistics import median

DEFAULT_PERIOD_H = 24.0


def wrap_pm(x: float, period: float = DEFAULT_PERIOD_H) -> float:
    """把差值折到 (-period/2, period/2]。"""
    return (x + period / 2.0) % period - period / 2.0


def wrap(x: float, period: float = DEFAULT_PERIOD_H) -> float:
    """把任意小时数折到 [0, period)。"""
    return x % period


def circular_distance(a: float, b: float, period: float = DEFAULT_PERIOD_H) -> float:
    """圆周上的最小距离（0 到 period/2）。"""
    d = abs(wrap(a - b, period))
    return min(d, period - d)


def circular_median(hours: list[float], period: float = DEFAULT_PERIOD_H) -> float:
    """圆周中位数：避免跨午夜时偏到 12:00。

    做法是把每个值映射到单位圆，取向量和的辐角，再在邻域内取中位数。
    """
    if not hours:
        raise ValueError("empty series")
    ang = [2 * math.pi * (h % period) / period for h in hours]
    mx = sum(math.cos(a) for a in ang) / len(ang)
    my = sum(math.sin(a) for a in ang) / len(ang)
    center = (math.atan2(my, mx) % (2 * math.pi)) * period / (2 * math.pi)
    # 在中心 ±period/2 的展开域内取中位数
    unwrapped = [center + wrap_pm(h - center, period) for h in hours]
    return median(unwrapped) % period
    # 为什么分两步：向量均值对离群夜敏感，只用来选「展开原点」；
    # 最终取中位数，一次 3:00 的坏夜不会把 5:00 的典型中点拉到 12:00 附近。
