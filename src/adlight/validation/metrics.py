"""评估指标：相位误差、置信区间覆盖率、错误给光率与非参数节律指标。

指标定义与报告表 4 对齐：

============ ====================================================
指标          定义
============ ====================================================
相位估计误差   估计相位与参考相位的圆周绝对差（分钟）
区间覆盖率     参考相位落入 90% 置信区间的比例
错误给光率     相位误差超过阈值（默认 90 min）仍发出处方的比例
融合增益       多模态相对单模态的 MAE 下降幅度
============ ====================================================
"""

from __future__ import annotations

import numpy as np

TWO_PI = 2.0 * np.pi


def wrap_hours(delta, period: float = 24.0):
    """把小时差折回 (−period/2, period/2]。"""
    return (np.asarray(delta, dtype=float) + period / 2.0) % period - period / 2.0


def circular_mae(est, truth, period: float = 24.0, mask=None) -> float:
    """圆周平均绝对误差（小时）。"""
    est = np.asarray(est, dtype=float)
    truth = np.asarray(truth, dtype=float)
    ok = np.isfinite(est) & np.isfinite(truth)
    if mask is not None:
        ok &= np.asarray(mask, dtype=bool)
    if not ok.any():
        return float("nan")
    err = np.abs(wrap_hours(est[ok] - truth[ok], period))
    return float(np.mean(err))


def rmse_hours(est, truth, period: float = 24.0) -> float:
    """圆周均方根误差（小时）。"""
    est = np.asarray(est, dtype=float)
    truth = np.asarray(truth, dtype=float)
    ok = np.isfinite(est) & np.isfinite(truth)
    if not ok.any():
        return float("nan")
    err = wrap_hours(est[ok] - truth[ok], period)
    return float(np.sqrt(np.mean(err**2)))


def ci_coverage(truth, lo, hi, period: float = 24.0) -> float:
    """参考值落在 [lo, hi] 内的比例；区间可跨越 0 点。"""
    truth = np.asarray(truth, dtype=float)
    lo = np.asarray(lo, dtype=float)
    hi = np.asarray(hi, dtype=float)
    ok = np.isfinite(truth) & np.isfinite(lo) & np.isfinite(hi)
    if not ok.any():
        return float("nan")
    t, l, h = truth[ok], lo[ok], hi[ok]
    # 以区间中点为中心展开，判断圆周差值是否落在半径内
    width = (h - l) % period
    center = (l + width / 2.0) % period
    inside = np.abs(wrap_hours(t - center, period)) <= width / 2.0 + 1e-9
    return float(np.mean(inside))


def phase_errors_minutes(est, truth, period: float = 24.0) -> np.ndarray:
    """带符号相位误差（分钟），正值表示估计相位偏晚。"""
    return wrap_hours(np.asarray(est, float) - np.asarray(truth, float), period) * 60.0


def error_light_rate(errors_hours, prescribed=None, threshold_hours: float = 1.5) -> float:
    """错误给光率：误差超阈值仍发出处方的比例。

    Parameters
    ----------
    errors_hours : 每次决策时的相位误差（小时）
    prescribed   : 布尔数组，True 表示该次决策给出了处方；None 表示全部给出
    threshold_hours : 误差阈值，默认 90 min（报告表 4）
    """
    err = np.abs(np.asarray(errors_hours, dtype=float))
    if prescribed is None:
        prescribed = np.ones_like(err, dtype=bool)
    else:
        prescribed = np.asarray(prescribed, dtype=bool)
    ok = np.isfinite(err)
    if not ok.any():
        return float("nan")
    missed = (err > threshold_hours) & prescribed & ok
    return float(missed.sum() / max(ok.sum(), 1))


def relative_gain(baseline_mae: float, improved_mae: float) -> float:
    """相对改善幅度（0–1）；improved 更小则为正。"""
    if not np.isfinite(baseline_mae) or baseline_mae <= 0:
        return float("nan")
    return float(1.0 - improved_mae / baseline_mae)


def is_iv_ra(x, samples_per_day: int = 1440) -> dict:
    """非参数节律指标 IS / IV / RA（以及 M10、L5）。

    IS（interdaily stability）：日间平均波形方差占总方差的比例；
    IV（intradaily variability）：相邻样本差的均方与总方差之比；
    RA（relative amplitude）：(M10 − L5) / (M10 + L5)。
    """
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 2 * samples_per_day:
        raise ValueError("至少需要两天连续数据")
    days = n // samples_per_day
    mat = x[: days * samples_per_day].reshape(days, samples_per_day)

    xbar = float(x.mean())
    ss_tot = float(np.sum((x - xbar) ** 2))
    if ss_tot <= 0:
        return dict(IS=float("nan"), IV=float("nan"), RA=float("nan"), M10=float("nan"), L5=float("nan"))

    profile = mat.mean(axis=0)
    ss_between = float(days * np.sum((profile - xbar) ** 2))
    IS = ss_between / ss_tot

    diff = np.diff(x)
    IV = (n * float(np.sum(diff**2))) / ((n - 1) * ss_tot)

    hourly = mat.reshape(days, 24, samples_per_day // 24).mean(axis=2).mean(axis=0)
    ext = np.concatenate([hourly, hourly])
    csum = np.concatenate(([0.0], np.cumsum(ext)))
    m10 = max((csum[i + 10] - csum[i]) / 10.0 for i in range(24))
    l5 = min((csum[i + 5] - csum[i]) / 5.0 for i in range(24))
    RA = (m10 - l5) / (m10 + l5) if (m10 + l5) > 0 else float("nan")

    return dict(IS=float(IS), IV=float(IV), RA=float(RA), M10=float(m10), L5=float(l5))


def sleep_midpoint(sleep_mask, sample_index=None, samples_per_day: int = 1440) -> float:
    """由逐分钟睡眠掩码计算主睡眠段的睡眠中点（小时，圆周平均）。

    Parameters
    ----------
    sleep_mask : 0/1 数组，1 表示睡眠
    sample_index : 每个样本的绝对分钟序号；None 表示从 0 连续排列
    """
    s = np.asarray(sleep_mask, dtype=int)
    if sample_index is None:
        idx = np.arange(s.size)
    else:
        idx = np.asarray(sample_index, dtype=int)
    if s.size != idx.size:
        raise ValueError("sleep_mask 与 sample_index 长度必须一致")

    mids = []
    for day in np.unique(idx // samples_per_day):
        m = (idx // samples_per_day) == day
        day_mask = s[m]
        positions = np.flatnonzero(day_mask == 1)
        if positions.size < 30:
            continue
        runs = []
        start = prev = positions[0]
        for p in positions[1:]:
            if p == prev + 1:
                prev = p
            else:
                runs.append((start, prev))
                start = prev = p
        runs.append((start, prev))
        a, b = max(runs, key=lambda r: r[1] - r[0])
        if b - a < 30:
            continue
        mid_min = (a + b) / 2.0 + day * samples_per_day
        mids.append((mid_min % samples_per_day) / 60.0)

    if not mids:
        return float("nan")
    ang = TWO_PI * np.asarray(mids) / 24.0
    return float((np.arctan2(np.mean(np.sin(ang)), np.mean(np.cos(ang))) * 24.0 / TWO_PI) % 24.0)
