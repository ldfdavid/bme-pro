"""感知层：双点皮温与 DPG（远端 − 近端）。

测点（默认设定，见 ADR-0006）
------------------------------
远端 T_dist：指腹或手背
近端 T_prox：胸骨上端

为什么是这两点
--------------
近端随核心温度同相，远端反相（Gradisar & Lack 2004：手指温度相位领先核心温度
约 3 h，r = −0.22）。因此

    DPG = T_dist − T_prox

**把反相分量相加**，振幅约为近端单点的 6–10 倍；同时两路同处一室，
同幅同相的环境漂移（室温、气流）在差分里抵消。

两个必须注意的边界
------------------
1. 差分只抵消「两路同幅同相」的环境漂移，**不抵消被褥覆盖差异**。
   这就是第二点必须取躯干近端、不能取第二个肢端的原因。
2. 远端低于约 25 °C 时血管收缩饱和，动态范围塌缩 → 该段降权。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..config import DEFAULT_CONFIG, AppConfig
from .anchors import AnchorEstimate

Series = list[tuple[float, float]]


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def interp(series: Series, t: float) -> float:
    """线性插值；超出范围取端点值。"""
    if not series:
        raise ValueError("empty series")
    s = sorted(series)
    if t <= s[0][0]:
        return s[0][1]
    if t >= s[-1][0]:
        return s[-1][1]
    lo, hi = 0, len(s) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if s[mid][0] <= t:
            lo = mid
        else:
            hi = mid
    t0, v0 = s[lo]
    t1, v1 = s[hi]
    if t1 == t0:
        return v0
    return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    # 为什么超界取端点值而不是外推：设备只在佩戴窗口内有观测，
    # 外推会凭空造温度；端点截断与「观测范围即事实范围」一致。


def resample(series: Series, step: float) -> Series:
    """按固定步长重采样（供两路对齐用）。"""
    if not series:
        return []
    t0, t1 = series[0][0], series[-1][0]
    n = int((t1 - t0) / step)
    return [(t0 + i * step, interp(series, t0 + i * step)) for i in range(n + 1)]
    # 为什么线性插值而不用样条：皮温在 10 min 尺度变化平滑，线性足够；
    # 样条会过冲，把插值伪影带进 DPG 差分，等于凭空制造「峰」。


def dpg(distal: Series, proximal: Series, step: float = 1 / 6) -> Series:
    """对齐两路后做差。返回 (小时, DPG)。"""
    d = resample(sorted(distal), step)
    p = resample(sorted(proximal), step)
    t0 = max(d[0][0], p[0][0])
    t1 = min(d[-1][0], p[-1][0])
    out: Series = []
    t = t0
    while t <= t1:
        out.append((t, interp(d, t) - interp(p, t)))
        t += step
    return out
    # 为什么先重采样到同一网格再差分：两路记录时刻不同步，
    # 不先对齐的话，差分的是「不同时刻」的温度差，物理上无意义。


def trusted_dpg(distal: Series, dpg_series: Series, sat: float) -> Series:
    """返回远端温度 ≥ ``sat`` 的 DPG 样本。

    远端低于 ``sat``（默认 25 °C）时血管收缩饱和，远端项近似常数，
    DPG 的动态范围塌缩；该段样本降权为 0，即从方向/振幅检验与
    锚点定位中排除（模块 docstring 边界 2 的实现）。
    """
    return [(t, v) for t, v in dpg_series if interp(distal, t) >= sat]


# --------------------------------------------------------------------------- #
# 谱与自检
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Harmonic:
    mean: float
    amplitude: float
    acrophase: float
    """24 h 分量的峰值时刻（小时，mod 24）。"""


def harmonic_fit(series: Series, period: float = 24.0) -> Harmonic:
    """最小二乘拟合单谐波 ``y = m + a·cos(wt) + b·sin(wt)``。"""
    n = len(series)
    if n < 3:
        raise ValueError("need >= 3 points")
    w = 2 * math.pi / period
    s1 = sum(math.cos(w * t) for t, _ in series)
    s2 = sum(math.sin(w * t) for t, _ in series)
    c1 = sum(math.cos(w * t) ** 2 for t, _ in series)
    c2 = sum(math.cos(w * t) * math.sin(w * t) for t, _ in series)
    s3 = sum(math.sin(w * t) ** 2 for t, _ in series)
    y0 = sum(y for _, y in series) / n
    y1 = sum(y * math.cos(w * t) for t, y in series)
    y2 = sum(y * math.sin(w * t) for t, y in series)

    # 解 3x3 法方程（m, a, b）
    import itertools

    m_a = [
        [n, s1, s2],
        [s1, c1, c2],
        [s2, c2, s3],
    ]
    rhs = [sum(y for _, y in series), y1, y2]
    m, a, b = _solve3(m_a, rhs)
    amp = math.hypot(a, b)
    acro = (math.atan2(b, a) / w) % period
    return Harmonic(mean=m, amplitude=amp, acrophase=acro)
    # 为什么手写 3×3 法方程而不是引入 numpy：
    # 核心算法只依赖标准库（AGENTS.md 约定），感知层不为此加依赖。


def _solve3(A: list[list[float]], b: list[float]) -> tuple[float, float, float]:
    """3×3 高斯消元（避免引入 numpy）。"""
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-12:
            raise ValueError("singular system")
        M[col], M[piv] = M[piv], M[col]
        p = M[col][col]
        M[col] = [v / p for v in M[col]]
        for r in range(3):
            if r != col:
                f = M[r][col]
                M[r] = [vr - f * vc for vr, vc in zip(M[r], M[col])]
    return M[0][3], M[1][3], M[2][3]
    # 为什么选列主元：法方程在样本集中于夜间时段时接近奇异，
    # 无主元消元会把舍入误差放大到答案里；换行是零成本的防护。


@dataclass
class ThermalDiagnostics:
    """温度通道的自检结果。任何一个为 False 都意味着**不该出方向处方**。"""

    direction_ok: bool
    amplitude_ok: bool
    night_minus_day: float
    amplitude_c: float
    r12: float
    phase_gap_h: float
    notes: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return self.direction_ok and self.amplitude_ok


def lag_correlation(a: Series, b: Series, lag: float, step: float = 1 / 6) -> float:
    """a(t) 与 b(t+lag) 的相关系数，用于检验「反相」。

    用相关而不用谐波相位差，是因为真实皮温不是正弦波（夜间平台 + 晨降），
    谐波相位会被波形不对称带偏。12 h 平移后高度正相关，才是"反相"的稳健证据。
    """
    ra = resample(sorted(a), step)
    rb = resample(sorted(b), step)
    t0 = max(ra[0][0], rb[0][0] - lag)
    t1 = min(ra[-1][0], rb[-1][0] - lag)
    if t1 <= t0:
        raise ValueError("no overlap")
    xs: list[float] = []
    ys: list[float] = []
    t = t0
    while t <= t1:
        xs.append(interp(ra, t))
        ys.append(interp(rb, t + lag))
        t += step
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs) ** 0.5
    syy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sxx * syy == 0:
        return 0.0
    return sxy / (sxx * syy)
    # 为什么这个相关只作参考量、不进判定：反相的非正弦证据不够稳健
    # （波形不对称会带偏相关系数），判定交给 diagnose 的均值差；
    # 这里保留 12 h 平移相关，是让 notes 里有一个可对照的经典量。


def diagnose(
    distal: Series,
    proximal: Series,
    dpg_series: Series,
    *,
    sleep: tuple[float, float] = (0.0, 8.0),
    wake: float = 8.0,
    trusted: Series | None = None,
    cfg: AppConfig = DEFAULT_CONFIG,
) -> ThermalDiagnostics:
    """两把尺子：方向（通道对不对）与增益（效应器好不好）。

    方向检验用「夜间均值 − 日间均值」而不是谐波相位差或 12 h 相关：
    真实皮温是"夜间平台 + 晨降"的非对称波形，谐波相位与相关系数都会被
    波形形状带偏，而"夜间远端相对近端更暖"这个生理事实不受波形影响。
    DPG 在夜间为高、日间为低；若接反或近端贴错位置，这一项会立刻翻号。

    ``trusted`` 允许调用方传入已算好的可信样本（``trusted_dpg``），
    避免 ``thermal_estimate`` 里同一段序列被过滤两次。
    """
    hd = harmonic_fit(distal)
    hp = harmonic_fit(proximal)
    gap = abs(((hd.acrophase - hp.acrophase) + 12) % 24 - 12)
    r12 = lag_correlation(distal, proximal, 12.0)

    sat = cfg.anchor.distal_saturation
    if trusted is None:
        trusted = trusted_dpg(distal, dpg_series, sat)
    frac = len(trusted) / len(dpg_series) if dpg_series else 0.0

    night_vals = [v for t, v in trusted if sleep[0] <= t <= sleep[1]]
    day_vals = [v for t, v in trusted if wake <= t <= wake + 4.0]
    night_mean = sum(night_vals) / len(night_vals) if night_vals else 0.0
    day_mean = sum(day_vals) / len(day_vals) if day_vals else 0.0
    diff = night_mean - day_mean
    direction_ok = diff >= cfg.anchor.thermal_direction_gate
    # 为什么方向检验用「夜间均值 − 日间均值」而不是谐波相位差或 12 h 相关：
    # 真实皮温是「夜间平台 + 晨降」的非对称波形，谐波相位与相关系数都被
    # 波形形状带偏；「夜间远端相对近端更暖」这个生理事实不受波形影响。
    # 前两版实现（谐波相位差、12 h 平移相关）都因此翻车，见 ADR-0006 备注。
    # 为什么日间窗取醒来后 4 h：避开傍晚远端再次升温的时段，只比「平台期
    # vs 白昼」这一对最干净的对照。
    # 为什么门槛从 cfg.anchor.thermal_direction_gate 读：阈值唯一来源在
    # config（参数真相源纪律，2026-12-10 由硬编码 0.4 收编）。

    vals = [v for _, v in trusted]
    amp = (max(vals) - min(vals)) if vals else 0.0
    amp_ok = amp >= cfg.anchor.amplitude_gate
    # 为什么增益检验用峰谷差而不是标准差：要测的是「效应器还能不能拉开
    # 温差」，峰谷差直接对应；σ 会被非佩戴段或平台抖动拉高，答非所问。

    notes: list[str] = []
    notes.append(f"远端 ≥ {sat:g} °C 的可信样本占比 {frac:.0%}")
    notes.append(f"夜间-日间 DPG 差 {diff:+.2f} °C（门槛 +{cfg.anchor.thermal_direction_gate:g}）")
    notes.append(f"参考量：12 h 平移相关 r = {r12:.2f}，谐波相位差 {gap:.2f} h")
    if not direction_ok:
        notes.append("DPG 夜间未高于日间：通道可能接反，或近端未贴在躯干")
    if not amp_ok:
        notes.append(
            f"DPG 峰谷差 {amp:.2f} °C < 门槛 {cfg.anchor.amplitude_gate} °C：效应器增益不足"
        )
    if not dpg_series:
        notes.append("DPG 序列为空：两路无重叠或输入为空")
    elif frac == 0.0:
        notes.append(
            f"远端全程低于 {sat:g} °C：血管收缩饱和，动态范围塌缩，温度族不可用"
        )
        direction_ok = False
        amp_ok = False
    return ThermalDiagnostics(
        direction_ok=direction_ok,
        amplitude_ok=amp_ok,
        night_minus_day=diff,
        amplitude_c=amp,
        r12=r12,
        phase_gap_h=gap,
        notes=notes,
    )


# --------------------------------------------------------------------------- #
# 两个分支锚点
# --------------------------------------------------------------------------- #
def find_dpg_peak(dpg_series: Series, start: float, end: float) -> float:
    """夜间 DPG 峰：平滑后在窗内取极大值。"""
    win = [(t, v) for t, v in dpg_series if start <= t <= end]
    if not win:
        raise ValueError("window empty")
    smoothed = _moving_average(win, k=6)
    return max(smoothed, key=lambda p: p[1])[0]
    # 为什么先平滑再取极大：夜间 DPG 的分钟级噪声会制造假峰；
    # k=6 的居中滑动平均只压短时抖动，峰位本身是小时尺度，不受影响。


def find_morning_fall(
    dpg_series: Series,
    start: float,
    drop: float | None = None,
    step: float = 1 / 6,
    *,
    cfg: AppConfig = DEFAULT_CONFIG,
) -> float:
    """晨降沿起点：连续三个窗口下降且累计 > drop 的时刻。

    标志夜间散热窗结束、CBT 已过最低点开始回升。

    ``drop`` 为 None 时取 ``cfg.anchor.morning_fall_drop``（阈值唯一来源
    在 config，2026-12-10 由硬编码 0.5 收编）；显式传值优先，
    旧调用 ``find_morning_fall(series, start, 0.5)`` 行为不变。
    """
    if drop is None:
        drop = cfg.anchor.morning_fall_drop
    win = sorted([(t, v) for t, v in dpg_series if t >= start])
    if len(win) < 4:
        raise ValueError("not enough points")
    for i in range(3, len(win)):
        a, b = win[i - 3][1], win[i][1]
        if a - b > drop:
            if all(win[j][1] >= win[j + 1][1] for j in range(i - 3, i)):
                return win[i - 3][0]
    return win[-1][0]
    # 为什么要求「连续三窗单调下降且累计超过 drop」而不是单点下降：
    # 晨降是持续趋势，单点下降大概率是噪声；双条件把偶发抖动与真实
    # 散热窗结束分开——这就是防误判在温度通道上的具体形式。


def _moving_average(series: Series, k: int) -> Series:
    out: Series = []
    for i in range(len(series)):
        lo = max(0, i - k // 2)
        hi = min(len(series), i + k // 2 + 1)
        vals = [v for _, v in series[lo:hi]]
        out.append((series[i][0], sum(vals) / len(vals)))
    return out


def thermal_estimate(
    distal: Series,
    proximal: Series,
    *,
    sleep_start: float,
    sleep_end: float,
    wake: float,
    bed_clock: float = 0.0,
    cfg: AppConfig = DEFAULT_CONFIG,
) -> list[AnchorEstimate]:
    """返回温度族的两个分支（若自检不通过则返回空列表）。

    输入序列的横轴为「自就寝起的小时」；输出 ``cbtmin`` 统一换成**钟点**
    （``+ bed_clock`` 再 mod 24），以便与行为族在同一坐标系里融合。
    """
    dpg_series = dpg(distal, proximal)
    trusted = trusted_dpg(distal, dpg_series, cfg.anchor.distal_saturation)
    diag = diagnose(
        distal,
        proximal,
        dpg_series,
        sleep=(sleep_start, sleep_end),
        wake=wake,
        trusted=trusted,
        cfg=cfg,
    )
    if not diag.usable:
        return []
    # 为什么自检不过就返回空列表而不是强行给锚点：自检不过说明通道
    # 本身有问题，给锚点等于让决策层用一个坏输入；返回空让 fuse 走
    # 行为族兜底并显式标注「可靠性未证明」（ADR-0005 决定 2）——
    # 失效可见、且不静默，这正是 ADR-0006 引入自检的动机。

    try:
        t_peak = find_dpg_peak(trusted, sleep_start - 1.0, sleep_start + 6.0)
        t_fall = find_morning_fall(trusted, max(t_peak, wake - 2.0))
    except ValueError:
        # 可信样本在目标窗内不足：降权后该段无可定位的峰/降沿，不出处方
        return []

    a = cfg.anchor
    to_clock = lambda t: (t + bed_clock) % 24.0  # noqa: E731
    return [
        AnchorEstimate(
            cbtmin=to_clock(t_peak + a.lag_peak),
            sigma=a.lag_peak_sd,
            family="thermal",
            method=f"DPG 峰 {t_peak:.2f} h + Δ1 {a.lag_peak:.2f} h",
            notes=tuple(diag.notes) + (f"DPG 峰谷差 {diag.amplitude_c:.2f} °C",),
        ),
        AnchorEstimate(
            cbtmin=to_clock(t_fall - a.lag_fall),
            sigma=a.lag_fall_sd,
            family="thermal",
            method=f"DPG 晨降 {t_fall:.2f} h - Δ2 {a.lag_fall:.2f} h",
            notes=("晨降沿标志夜间散热窗结束",),
        ),
    ]
    # 为什么两个分支的 σ 直接用先验 lag_peak_sd / lag_fall_sd：
    # Δ1/Δ2 本身未标定（SET，待 DLMO 子集标定），其不确定度就是先验，
    # 在单夜数据上算逐夜 SD 没有意义——这是条件界而非点估计的口径。
