"""感知层：相位锚点与跨族融合。

对应中期汇报 3.2 节，并按 ADR-0002 把原点从「睡眠中点 + 常数换算」
改为「可测量的 CBTmin 估计」。

两族锚点
--------
行为族（behavioral）
    - 睡眠中点：可估、比单晚稳健，但会被行为带偏
    - 活动起始点：同源于同一块腕表，用于**一致性检查**

温度族（thermal，见 ``thermal.py``）
    - DPG 夜间峰、DPG 晨降沿

关键纪律（汇报 3.2 节原话）：行为族内部的两个锚点同源，
"该检查只能发现两套算法互相矛盾，不能证明相位正确"。
跨族比较才构成**可靠性**证据。因此本模块只做估计与融合，
不把"两锚点一致"当作"相位正确"的证据。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median

from ..config import DEFAULT_CONFIG, AnchorParams, AppConfig


# --------------------------------------------------------------------------- #
# 时间工具
# --------------------------------------------------------------------------- #
def to_minutes(hours: float) -> float:
    """小时 → 自 00:00 起的分钟（保留 24 h 周期）。"""
    return (hours % 24.0) * 60.0


def circular_median(hours: list[float], period: float = 24.0) -> float:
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
    unwrapped = [center + _wrap_pm(h - center, period) for h in hours]
    return median(unwrapped) % period
    # 为什么分两步：向量均值对离群夜敏感，只用来选「展开原点」；
    # 最终取中位数，一次 3:00 的坏夜不会把 5:00 的典型中点拉到 12:00 附近。


def _wrap_pm(x: float, period: float) -> float:
    """把差值折到 (-period/2, period/2]。"""
    x = (x + period / 2) % period - period / 2
    return x


# --------------------------------------------------------------------------- #
# 单夜锚点
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class SleepNight:
    """一夜的睡眠结构（设备侧派生量）。时间以「自当日 00:00 起的小时」表示。"""

    bed: float
    wake: float
    sleep_efficiency: float = 0.9
    waso_min: float = 30.0
    awakenings: float = 8.0

    @property
    def duration(self) -> float:
        return self.wake - self.bed

    @property
    def midpoint(self) -> float:
        return self.bed + self.duration / 2.0


def sleep_midpoint(nights: list[SleepNight]) -> tuple[float, float]:
    """多夜圆周中位数与逐夜 SD（h）。"""
    mids = [n.midpoint for n in nights]
    center = circular_median(mids)
    spread = math.sqrt(sum(_wrap_pm(m - center, 24.0) ** 2 for m in mids) / max(len(mids) - 1, 1))
    return center, spread
    # 为什么这里的 SD 用普通样本 SD（n−1）而不是稳健量：
    # 它只是进 notes 的描述量，不进决策；相位不确定度的口径由
    # config.anchor.sigma_behavioral（LIT）单独给出，两处不互相替代。


def activity_onset(
    steps: list[tuple[float, float]],
    *,
    after: float,
    threshold: float = 20.0,
    sustain_hours: float = 1.0,
) -> float | None:
    """活动起始点：``after`` 之后首个「连续 sustain_hours 平均步数 ≥ threshold」的时刻。

    ``steps`` 为 (小时, 步数) 序列。这一步**不是**用来证明相位正确，
    只用来与睡眠中点交叉校验（同源校验）。
    """
    if not steps:
        return None
    st = sorted(steps)
    for i in range(len(st)):
        t0 = st[i][0]
        if t0 < after:
            continue
        window = [v for t, v in st if t0 <= t < t0 + sustain_hours]
        if window and sum(window) / len(window) >= threshold:
            return t0
    return None
    # 为什么用 1 h 窗口均值而不是瞬时阈值：小时级步数有偶发尖峰，
    # 瞬时判断会把「半夜起夜一次」误报为活动起始；窗口均值要求行为持续。
    # 为什么返回窗起点：语义是「起始」而非「峰值」，且与睡眠中点同在一个
    # 行为族里做同源一致性检查（见模块 docstring 的关键纪律）。


# --------------------------------------------------------------------------- #
# 锚点估计与融合
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class AnchorEstimate:
    """一个锚点给出的 CBTmin 估计。"""

    cbtmin: float
    sigma: float
    family: str
    """'behavioral' | 'thermal'"""
    method: str
    weight_factor: float = 1.0
    notes: tuple[str, ...] = ()


@dataclass
class PhaseEstimate:
    """融合后的相位估计，供决策层使用。"""

    cbtmin: float
    sigma: float
    family: str
    branches: list[AnchorEstimate] = field(default_factory=list)
    consistent: bool = True
    notes: list[str] = field(default_factory=list)
    diagnostics: dict[str, float | str | bool | None] = field(default_factory=dict)

    @property
    def summary(self) -> str:
        return f"CBTmin ≈ {self.cbtmin % 24:.2f} h, σ = {self.sigma:.2f} h ({self.family})"


def behavioral_estimate(nights: list[SleepNight], cfg: AppConfig = DEFAULT_CONFIG) -> AnchorEstimate:
    """行为族锚点：睡眠中点 + 固定换算。

    .. warning::
       这里的 ``CBTmin = 中点 +（时长/2 − 2）`` 是**未标定的常数假设**。
       它假设 CBTmin 恰好落在醒来前 2 h；早醒/碎片化患者的睡眠时长被截短，
       换算出的 CBTmin 会系统性提前，且误差方向与表型同向。
       这是本版保留它作为**兜底**而非主锚点的原因（见 ADR-0002、ADR-0005）。
    """
    mid, spread = sleep_midpoint(nights)
    mean_dur = sum(n.duration for n in nights) / len(nights)
    offset = mean_dur / 2.0 - 2.0
    return AnchorEstimate(
        cbtmin=(mid + offset) % 24.0,
        sigma=cfg.anchor.sigma_behavioral,
        family="behavioral",
        method=f"睡眠中点 {mid % 24:.2f} h + (时长/2 − 2) = {offset:+.2f} h",
        notes=(
            f"逐夜中点 SD = {spread:.2f} h",
            "固定换算未标定，误差与表型相关",
        ),
    )
    # 为什么先取多夜平均时长再换算，而不是逐夜换算再合并：
    # 换算对睡眠时长敏感（早醒夜的截短时长直接放大换算偏倚，ADR-0005
    # 的测试固定了「睡眠越短 → 换算 CBTmin 越早」这个方向）；
    # 先平均把单夜时长噪声压掉，只做一次换算，与 σ 的跨夜语义一致。


def weighted_median(values: list[tuple[float, float]], period: float = 24.0) -> float:
    """加权圆周中位数。``values`` 为 (时刻, 权重)。"""
    if not values:
        raise ValueError("empty")
    center = circular_median([v for v, _ in values], period)
    expanded = sorted((center + _wrap_pm(v - center, period), w) for v, w in values)
    total = sum(w for _, w in expanded)
    acc = 0.0
    for v, w in expanded:
        acc += w
        if acc >= total / 2.0:
            return v % period
    return expanded[-1][0] % period
    # 为什么用加权中位数而不是加权向量均值：与 circular_median 同理，
    # 向量均值对权重平方敏感——1/σ² 权重下一个小 σ 分支会完全主导结果；
    # 中位数只要求「累计权重过半」，坏锚点按权重稀释后拉不动结果。


def fuse(estimates: list[AnchorEstimate], cfg: AppConfig = DEFAULT_CONFIG) -> PhaseEstimate:
    """跨族融合。

    - 同族多分支先合并（权重按 1/σ²），**不按独立处理**：同一族内的分支同源，
      有效不确定度取较大者而非 1/sqrt(k)
    - 跨族再用加权中位数合并
    - 两族差超过 ``consistency_gap`` 判不一致：只用主族并降权
    """
    if not estimates:
        raise ValueError("no anchor estimate")

    families: dict[str, list[AnchorEstimate]] = {}
    for e in estimates:
        families.setdefault(e.family, []).append(e)

    family_est: list[AnchorEstimate] = []
    for fam, items in families.items():
        if len(items) == 1:
            family_est.append(items[0])
            continue
        ws = [1.0 / max(i.sigma, 1e-6) ** 2 for i in items]
        val = weighted_median([(i.cbtmin, w) for i, w in zip(items, ws)])
        sigma = max(i.sigma for i in items)  # 同族不按独立处理
        family_est.append(
            AnchorEstimate(
                cbtmin=val,
                sigma=sigma,
                family=fam,
                method=f"{fam} 族 {len(items)} 个分支，σ 取较大者",
                notes=tuple(n for i in items for n in i.notes),
            )
        )
    # 为什么同族合并时 σ 取较大者而不是按 1/sqrt(k) 收缩：
    # 同族分支同源（同一设备、共享同一偏倚），按独立处理会虚假缩小
    # 不确定度——这是感知层 README 的明文规则，也是 ADR-0003「偏倚
    # 不可由同族观测消除」在 σ 上的体现。

    if len(family_est) == 1:
        only = family_est[0]
        return PhaseEstimate(
            cbtmin=only.cbtmin,
            sigma=only.sigma,
            family=only.family,
            branches=estimates,
            consistent=True,
            notes=list(only.notes) + ["单族估计：无跨族校验，可靠性未证明"],
        )
        # 为什么单族时 consistent 恒为 True：没有可比对象就不存在「不一致」，
        # 可靠性未证明靠 notes 显式标注（ADR-0005 决定 4），不靠状态位撒谎。

    gap = max(
        abs(_wrap_pm(a.cbtmin - b.cbtmin, 24.0))
        for i, a in enumerate(family_est)
        for b in family_est[i + 1 :]
    )
    consistent = gap <= cfg.anchor.consistency_gap

    if consistent:
        ws = [1.0 / max(e.sigma, 1e-6) ** 2 for e in family_est]
        val = weighted_median([(e.cbtmin, w) for e, w in zip(family_est, ws)])
        sigma = (1.0 / sum(ws)) ** 0.5
        notes = [f"跨族一致性通过（差值 {gap:.2f} h ≤ {cfg.anchor.consistency_gap} h）"]
        # 为什么跨族一致时 σ 可以按 1/sqrt(Σw) 收缩：两族信号来源与偏倚
        # 都不同（行为 vs 温度），此时近似独立，加权合并是成立的。
    else:
        main = min(family_est, key=lambda e: e.sigma)
        val = main.cbtmin
        sigma = main.sigma / cfg.anchor.branch_weight
        notes = [
            f"跨族不一致（差值 {gap:.2f} h > {cfg.anchor.consistency_gap} h）："
            f"只用 {main.family} 族，σ 放大 {1 / cfg.anchor.branch_weight:.1f}×"
        ]
        # 为什么冲突时退回主族而不是加权折中：两族差超过 gap 意味着至少
        # 一族有错，折中会把错误平均进结果；退回 σ 更小的族并把 σ 放大
        # 2 倍（1/branch_weight），把「冲突本身」算作不确定性的一部分，
        # 方向保守（感知层 README 融合规则第 3 条）。

    return PhaseEstimate(
        cbtmin=val % 24.0,
        sigma=sigma,
        family="fused" if consistent else family_est[0].family,
        branches=estimates,
        consistent=consistent,
        notes=notes,
        diagnostics={"family_gap_h": round(gap, 3)},
    )
