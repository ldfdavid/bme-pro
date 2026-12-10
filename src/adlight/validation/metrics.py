"""评估指标：相位误差、置信区间覆盖率、错误给光率与非参数节律指标。

指标定义与报告表 4 对齐：

============ ====================================================
指标          定义
============ ====================================================
相位估计误差   估计相位与参考相位的圆周绝对差（分钟）
区间覆盖率     参考相位落入 90% 置信区间的比例
错误给光率     在「期望给光」的决策日里，相位误差超阈值（固定 90 min）仍发出处方的比例；
                无期望给光日时为 NaN（指标无定义）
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
    # 为什么误差必须取圆周差：23.9 与 0.1 的钟表差是 23.8 h，
    # 但相位上只差 0.2 h；不折叠的话，跨午夜的误差会被放大两个数量级，
    # 整个评估结果都没有意义。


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
    # 为什么以区间中点为中心判半径而不是直接比大小：区间可能跨 0 点
    # （lo=23.8, hi=0.4），直接比大小会漏掉所有落在 0 附近的值；
    # 「中心 + 半径」的写法与圆周差统一，跨零点不再特殊。


def phase_errors_minutes(est, truth, period: float = 24.0) -> np.ndarray:
    """带符号相位误差（分钟），正值表示估计相位偏晚。"""
    return wrap_hours(np.asarray(est, float) - np.asarray(truth, float), period) * 60.0


def error_light_rate(errors_hours, expected=None, threshold_hours: float = 1.5, *, prescribed=None) -> float:
    """错误给光率：在「期望给光」的决策日里，误差超阈值仍发出处方的比例。

    Parameters
    ----------
    errors_hours : 每次决策时的相位误差（小时）
    expected     : 布尔数组，True 表示该决策日**期望给光**（expected 为真）；
                   None 表示全部决策日都期望给光
    threshold_hours : 误差阈值，**固定 90 min**（1.5 h，报告表 4 口径）
    prescribed   : 旧参数名，等价 ``expected``；仅用于兼容
                   scripts/sweep_*.py 的旧调用，新代码请传 ``expected``

    分母是「期望给光的决策日」数，不是全部决策日数：不期望给光的决策日
    （如 D 级日）没有「错误给光」可言，计入分母只会稀释错误率。
    期望给光日为 0 时返回 NaN——指标无定义，不是 0（0 会伪装成「完美」）。
    """
    err = np.abs(np.asarray(errors_hours, dtype=float))
    if expected is None:
        expected = prescribed
    if expected is None:
        expected = np.ones_like(err, dtype=bool)
    else:
        expected = np.asarray(expected, dtype=bool)
    ok = np.isfinite(err) & expected
    if not ok.any():
        return float("nan")
    missed = (err > threshold_hours) & expected & np.isfinite(err)
    return float(missed.sum() / ok.sum())
    # 为什么默认阈值是固定 90 min 而不是「1.2×SD」：代码与报告表 4 的
    # 实际判定口径就是固定 90 min（1.5 h）——误差超过 90 min 给光，
    # 处方大概率落在 PRC 错误相位上，属于「有害给光」；早期文档曾出现
    # 「1.2 倍离散度」的旧口径，与本函数实现不一致，以本函数（固定
    # 90 min）为准。
    # 为什么用 abs(err)：前移与后移同样危险，方向不豁免。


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
    # 为什么少于两天直接报错：IS 需要日间平均剖面，单天数据只能算一天
    # 的平均波形，IS/IV 的方差分解没有意义；给一个数只会误导读者。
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
    # 为什么 M10/L5 要把 24 h 剖面拼接成 48 h 再滑动：拼接后「跨 0 点」
    # 的连续时段（如 23 点–8 点）也能取到完整窗口；不拼接的话，
    # 凌晨最活跃/最安静的人会被算成两段碎片。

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
    # 为什么只取每天最长的连续睡眠段：白天小睡会给出第二个「中点」，
    # 混进平均会把主睡眠相位拉偏；<30 min 的段多半是假阳性分期或小睡，
    # 同样不计。

    if not mids:
        return float("nan")
    ang = TWO_PI * np.asarray(mids) / 24.0
    return float((np.arctan2(np.mean(np.sin(ang)), np.mean(np.cos(ang))) * 24.0 / TWO_PI) % 24.0)
    # 为什么最后用圆周平均而不是普通平均：主睡眠跨午夜时中点可能落在
    # 23:50 与 00:10 两侧，普通平均会给出 12:00 这种荒谬结果；
    # 圆周平均把每个中点当成单位圆上的方向再合成。
