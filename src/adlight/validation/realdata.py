"""真实数据（RESILIENT）上的睡眠结构、静息-活动振幅与分型特征。

为什么单独一个模块
------------------
B4 要求把 ``validation.indicators.stratify`` 在真实数据上跑一遍。真实数据只有
ScanWatch 的睡眠分期与步数，没有皮温、心率也稀疏，因此能在真实数据上算的
只有**行为族**的量：睡眠中点、睡眠效率、WASO、觉醒次数、小睡、活动振幅。
本模块把「从 Sleep_state / ScanWatch_Steps 到分型三维输入」这段换算集中在一处，
脚本与测试共用，避免再写一套解析逻辑（见 AGENTS.md「环境与运行」最后一节）。

口径与已知限制
--------------
- 时间戳原为 UTC，本模块统一按 **UTC 钟点**处理。队列在英国，夏令时期间
  当地钟点比 UTC 早 1 h；分层结果只依赖队列内相对位置，常数平移不影响，
  但报告里写绝对钟点时要注明是 UTC。
- 行为锚的换算 ``CBTmin = 睡眠中点 + (时长/2 − 2)`` 是**未标定的常数假设**
  （见 ``sensing.anchors.behavioral_estimate`` 的警告），真实数据上它只是
  「行为族 CBTmin 代理」，不是生理真值。
- 真实数据没有 DLMO / CBT 真值，所以「相对参照的误差」在本模块里定义为
  **逐夜相对本人多夜中位数的离散度**，不是精度；报告里必须按这个措辞写。
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean

import numpy as np

from ..decision.phenotyping import DirectionInput, FeatureInput, phenotype
from ..sensing.anchors import SleepNight, circular_median, sleep_midpoint

#: 主睡段最短时长（h），与 ``sensing.readers.Participant.nights`` 一致
MIN_MAIN_SLEEP_H = 2.0
#: 判定小睡的钟表窗（UTC 小时，左闭右开）
NAP_WINDOW = (7.0, 21.0)
#: 清醒段短于此值不计一次觉醒（min）
MIN_AWAKENING_MIN = 5.0
#: 行为锚换算：CBTmin = 醒来前 2 h（未标定常数，见模块 docstring）
WAKE_BEFORE_CBTMIN_H = 2.0


def _hours_between(start, end) -> float:
    return (end - start).total_seconds() / 3600.0


def _clock_hour(ts) -> float:
    return ts.hour + ts.minute / 60.0 + ts.second / 3600.0


@dataclass(frozen=True)
class NightStats:
    """一夜主睡段的派生量。"""

    bed_clock: float
    wake_clock: float
    duration_h: float
    efficiency: float
    waso_min: float
    awakenings: int

    @property
    def midpoint(self) -> float:
        return (self.bed_clock + self.duration_h / 2.0) % 24.0

    @property
    def cbtmin_proxy(self) -> float:
        """行为族 CBTmin 代理：中点 +（时长/2 − 2）。"""
        return (self.midpoint + self.duration_h / 2.0 - WAKE_BEFORE_CBTMIN_H) % 24.0


def night_stats(state_df) -> list[NightStats]:
    """从睡眠分期表（``readers.Participant.sleep_state``）提取主睡段。

    复杂度 O(n) 单遍：相邻睡眠段间隔 > 60 min 视为断开，块边界用上一段的
    结束时刻比较，因此中间夹着清醒段也不会把同一夜拆成两段。
    """
    if state_df.empty:
        return []
    df = state_df.copy().sort_values("Start time")
    asleep = df[df["state_value"].between(1, 3)]
    if asleep.empty:
        return []

    starts = asleep["Start time"].to_list()
    ends = asleep["End time"].to_list()
    block_of: list[int] = []
    block_start: list = []
    block_end: list = []
    for s, e in zip(starts, ends):
        if not block_end or (s - block_end[-1]).total_seconds() > 3600:
            block_start.append(s)
            block_end.append(e)
            block_of.append(len(block_end) - 1)
        else:
            block_end[-1] = max(block_end[-1], e)
            block_of.append(len(block_end) - 1)

    n_blocks = len(block_end)
    sleep_h = [0.0] * n_blocks
    for i, b in enumerate(block_of):
        sleep_h[b] += _hours_between(starts[i], ends[i])

    wake = df[df["Sleep state"] == "wakeup"]
    waso = [0.0] * n_blocks
    awakenings = [0] * n_blocks
    if not wake.empty:
        ws = wake["Start time"].to_list()
        we = wake["End time"].to_list()
        boundaries = block_start
        for s, e in zip(ws, we):
            b = _bisect_block(boundaries, s)
            if b < 0 or s < block_start[b] or s >= block_end[b]:
                continue
            dur_min = _hours_between(s, e) * 60.0
            waso[b] += dur_min
            if dur_min >= MIN_AWAKENING_MIN:
                awakenings[b] += 1

    out: list[NightStats] = []
    for b in range(n_blocks):
        dur = _hours_between(block_start[b], block_end[b])
        if dur < MIN_MAIN_SLEEP_H:
            continue
        out.append(
            NightStats(
                bed_clock=_clock_hour(block_start[b]),
                wake_clock=_clock_hour(block_end[b]),
                duration_h=dur,
                efficiency=sleep_h[b] / dur,
                waso_min=waso[b],
                awakenings=awakenings[b],
            )
        )
    return out


def _bisect_block(boundaries, ts) -> int:
    """二分查找 ``ts`` 落在哪个块起点之后（返回块下标；早于首块返回 -1）。"""
    lo, hi = 0, len(boundaries)
    while lo < hi:
        mid = (lo + hi) // 2
        if boundaries[mid] <= ts:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1


def nap_minutes_per_day(state_df, nights: list[NightStats]) -> float:
    """日间小睡（07–21 点之间、短于主睡段的睡眠块）的日均分钟数。

    只统计不落在主睡段窗口内的短睡块；当天没有主睡段时，短块仍按日间小睡计
    （真实设备的「未佩戴」无法与「白天睡」区分，这一条在文档里写明）。
    """
    if state_df.empty:
        return float("nan")
    df = state_df.copy()
    asleep = df[df["state_value"].between(1, 3)].sort_values("Start time")
    if asleep.empty:
        return float("nan")
    lo, hi = NAP_WINDOW
    total = 0.0
    for s, e in zip(asleep["Start time"], asleep["End time"]):
        dur_h = _hours_between(s, e)
        if dur_h >= MIN_MAIN_SLEEP_H:
            continue
        clock = _clock_hour(s)
        if not (lo <= clock < hi):
            continue
        total += dur_h * 60.0
    days = max((state_df["Start time"].dt.normalize().nunique()), 1)
    return total / days


def rest_activity(hourly_steps) -> tuple[float, float, float]:
    """M10 / L5 / RA（相对振幅）——非参数节律指标。

    ``hourly_steps`` 为按小时重采样的步数序列（NaN 表示缺测）。RA = (M10 − L5)/(M10 + L5)。
    有效小时不足 72 时返回 NaN，避免用一两天的数据算昼夜振幅。
    """
    y = np.asarray(hourly_steps, dtype=float)
    ok = np.isfinite(y)
    if ok.sum() < 72:
        return (float("nan"), float("nan"), float("nan"))
    v = y.copy()
    v[~ok] = np.nanmean(y[ok])
    m10 = max(np.convolve(v, np.ones(10) / 10.0, mode="valid"))
    l5 = min(np.convolve(v, np.ones(5) / 5.0, mode="valid"))
    # 步数在夜间恒 0 → L5 = 0 → RA 饱和到 1.0，失去区分度（与 Issue 5 的结论一致）。
    # 这时 RA 记为 NaN 并标「不可用」，绝不当成「振幅正常」（见 outputs 说明）。
    ra = (m10 - l5) / (m10 + l5) if (m10 + l5) > 0 and l5 > 0 else float("nan")
    return (float(m10), float(l5), float(ra))


def split_ra(hourly_steps, baseline_frac: float = 0.6) -> tuple[float, float]:
    """按前 60% / 后 40% 日历时间拆分，返回 (基线 RA, 当前 RA)。"""
    y = np.asarray(hourly_steps, dtype=float)
    cut = int(len(y) * baseline_frac)
    _, _, base = rest_activity(y[:cut])
    _, _, cur = rest_activity(y[cut:])
    return (base, cur)


def build_nights_list(nights: list[NightStats]) -> list[SleepNight]:
    """转成 ``sensing.anchors`` 期望的逐夜结构（用于行为锚换算）。"""
    return [
        SleepNight(
            bed=n.bed_clock,
            wake=n.bed_clock + n.duration_h,
            sleep_efficiency=n.efficiency,
            waso_min=n.waso_min,
            awakenings=float(n.awakenings),
        )
        for n in nights
    ]


def split_nights(nights: list[NightStats], frac: float = 0.6) -> tuple[list[NightStats], list[NightStats]]:
    """按日历时间把夜分成「基线（前 60%）」与「当前（后 40%）」两段。"""
    cut = max(int(len(nights) * frac), 1)
    return nights[:cut], nights[cut:]


def base_cbtmin(nights: list[NightStats], frac: float = 0.6) -> float:
    """基线段的 CBTmin 代理（多夜圆周中位数）。"""
    base, _ = split_nights(nights, frac)
    return circular_median([n.cbtmin_proxy for n in base])


def p90(values) -> float:
    vals = [float(v) for v in values if np.isfinite(v)]
    if not vals:
        return float("nan")
    return float(np.percentile(vals, 90))


def subject_summary(pid: str, nights: list[NightStats], naps: float, ra_base: float, ra_cur: float) -> dict:
    """把逐夜量与振幅汇总成一个受试者的描述量。"""
    if not nights:
        return {}
    mid, spread = sleep_midpoint(build_nights_list(nights))
    return {
        "pid": pid,
        "n_nights": len(nights),
        "n_days": None,
        "midpoint_clock": round(mid % 24, 2),
        "midpoint_sd_h": round(spread, 2),
        "efficiency": round(mean(n.efficiency for n in nights), 3),
        "waso_min": round(mean(n.waso_min for n in nights), 1),
        "awakenings": round(mean(n.awakenings for n in nights), 1),
        "nap_min_per_day": round(naps, 1) if np.isfinite(naps) else float("nan"),
        "ra_baseline": round(ra_base, 3) if np.isfinite(ra_base) else float("nan"),
        "ra_current": round(ra_cur, 3) if np.isfinite(ra_cur) else float("nan"),
        "cbtmin_proxy": round(circular_median([n.cbtmin_proxy for n in nights]), 2),
    }


def classify(
    pid: str,
    nights: list[NightStats],
    naps: float,
    ra_base: float,
    ra_cur: float,
    cohort_cbtmin: float,
) -> dict:
    """按 decision.phenotyping 的三维规则给真实受试者分型（方向相对队列中位数）。"""
    if not nights:
        return {}
    from ..sensing.anchors import _wrap_pm  # 圆周差，避免另写一套

    base, current = split_nights(nights)
    if not current:
        current = base
    # 方向用**基线窗**（干预前/长期相位），与 planner 的说明一致；用当前窗
    # 会把需要纠正的偏移吃掉一部分（见 decision/planner.py 的 note）。
    mid, spread = sleep_midpoint(build_nights_list(base))
    subj_cbtmin = circular_median([n.cbtmin_proxy for n in base])
    offset = _wrap_pm(subj_cbtmin - cohort_cbtmin, 24.0)
    # 参照是队列中位数（人群参照），不是个体目标相位：比较「个体 vs 人群」时应
    # 用本人逐夜 SD 归一，而不是均值的 SE——用 SE 会把几乎所有人都判成「显著偏离」
    # （n 越大越显著），那是统计单位错误。方向只在「相对队列」的意义上成立，
    # 不能当作临床分型（临床分型要 CBTmin 目标基线，真实数据没有）。
    se = spread
    direction = DirectionInput(offset_hours=offset, spread_hours=max(se, 1e-3))

    eff = mean(n.efficiency for n in current)
    waso = mean(n.waso_min for n in current)
    awk = mean(n.awakenings for n in current)
    feats = FeatureInput(
        sleep_efficiency=eff,
        sleep_efficiency_baseline=mean(n.efficiency for n in base),
        waso_min=waso,
        waso_p90=p90([n.waso_min for n in base]),
        awakenings=awk,
        awakenings_p90=p90([n.awakenings for n in base]),
        nap_min=naps,
        nap_p90=p90([naps]),  # 单个受试者只有日均值，p90 退化为该值
        amplitude=ra_cur if np.isfinite(ra_cur) else float("nan"),
        amplitude_baseline=ra_base if np.isfinite(ra_base) else float("nan"),
    )
    key, reasons = phenotype(direction, feats)
    return {
        "pid": pid,
        "phenotype": key,
        "direction_offset_h": round(offset, 3),
        "direction_spread_h": round(float(se), 3),
        "cbtmin_proxy": round(subj_cbtmin, 2),
        "reasons": ";".join(reasons) if reasons else "",
    }
