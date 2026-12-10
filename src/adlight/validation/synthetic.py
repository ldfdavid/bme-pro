"""合成数据：让整条管线在没有真实数据集时也能跑通。

纪律（对应汇报 5.2 节与《数据字典》§5）
--------------------------------------
合成数据只作**管线与下限验证**，不得用于精度数字。所有论文里的精度结论
必须来自真实数据；合成数据的作用是"证明代码会跑、约束会生效"。

真值约定
--------
- 真值 CBTmin 由生成器给定（``true_cbtmin``）
- 远端温度峰刻意放在 ``CBTmin − Δ1``、晨降放在 ``CBTmin + Δ2``，
  即**假定 Δ1/Δ2 已标定**。真实数据里这一步的标定误差另议（ADR-0006）。
- 行为锚点则故意保留固定换算的偏倚，用来演示「行为锚偏、温度锚准」
- 合成数据与估计器共享 lag 参数（``config.anchor.lag_*``）：生成器按同一
  组 lag 放峰、估计器按同一组 lag 找峰，因此合成数据上的精度只验证
  **管线是否按设计跑通**，不独立验证 lag 标定本身——属管线验证而非
  独立验证（docs/30-validation「合成数据」一节已披露）。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from ..config import DEFAULT_CONFIG, AppConfig
from ..sensing.anchors import SleepNight
from ..sensing.thermal import Series


@dataclass
class Subject:
    pid: str
    nights: list[SleepNight]
    bed_clock: float
    true_cbtmin_clock: float
    distal: Series = field(default_factory=list)
    proximal: Series = field(default_factory=list)
    steps: Series = field(default_factory=list)

    @property
    def mean_duration(self) -> float:
        return sum(n.duration for n in self.nights) / len(self.nights)


def make_subject(
    *,
    pid: str = "SYN-001",
    nights: int = 7,
    seed: int = 42,
    bed_clock: float = 22.5,
    duration: float = 7.5,
    true_cbtmin_clock: float = 4.8,
    sleep_efficiency: float = 0.88,
    fragmentation: float = 0.35,
    with_thermal: bool = True,
    cfg: AppConfig = DEFAULT_CONFIG,
) -> Subject:
    """生成一个受试者的多夜记录。

    为什么默认 nights=7：与「≥7 夜才切本人 SD」的设计口径一致，
    演示正好落在最小有效样本上——合成数据的默认值应当贴着真实设计的
    下限走，而不是随便取一个「看着够」的数。
    """
    rng = random.Random(seed)
    ns: list[SleepNight] = []
    for _ in range(nights):
        bed = bed_clock + rng.gauss(0, 0.35)
        wake = bed + duration + rng.gauss(0, 0.30)
        ns.append(
            SleepNight(
                bed=bed % 24.0,
                wake=wake,
                sleep_efficiency=sleep_efficiency + rng.gauss(0, 0.02),
                waso_min=40 + 80 * fragmentation + rng.gauss(0, 8),
                awakenings=6 + 12 * fragmentation + rng.gauss(0, 2),
            )
        )
    # 为什么 bed/wake 都加高斯抖动：真实受试者的作息在钟点附近抖动，
    # 固定钟点会生成「完美规律」的假人，把相位估计问题变得过易，
    # 合成数据就失去了考察价值。

    subj = Subject(
        pid=pid,
        nights=ns,
        bed_clock=bed_clock,
        true_cbtmin_clock=true_cbtmin_clock,
    )
    if with_thermal:
        subj.distal, subj.proximal = _thermal_series(
            bed_clock=bed_clock,
            cbtmin_clock=true_cbtmin_clock,
            cfg=cfg,
            rng=rng,
        )
    subj.steps = _steps(bed_clock=bed_clock, duration=duration, rng=rng)
    return subj


def _thermal_series(
    *,
    bed_clock: float,
    cbtmin_clock: float,
    cfg: AppConfig,
    rng: random.Random,
    step: float = 1 / 6,
) -> tuple[Series, Series]:
    """以「自就寝起的小时」为横轴生成两路皮温。

    远端用「夜间平台 + 晨降」的非对称波形（真实皮温不是正弦），
    并在 CBTmin − Δ1 处加一个局部峰，使分支 A 的先验成立。
    """
    cbt = (cbtmin_clock - bed_clock) % 24.0  # CBTmin 在自就寝坐标系里的位置
    t_peak = cbt - cfg.anchor.lag_peak
    t_fall = cbt + cfg.anchor.lag_fall

    distal: Series = []
    proximal: Series = []
    t = -6.0
    while t <= 26.0:
        # 平台：睡前上升、晨间骤降
        rise = 1.0 / (1.0 + math.exp(-(t + 1.0) / 0.55))
        fall = 1.0 / (1.0 + math.exp((t - t_fall) / 0.45))
        plateau = 29.6 + 5.2 * rise * fall
        bump = 0.32 * math.exp(-((t - t_peak) ** 2) / (2 * 0.7**2))
        ambient = 0.45 * math.cos(2 * math.pi * t / 24.0 + 1.1)

        td = plateau + bump + ambient + rng.gauss(0, 0.05)
        tp = (
            34.6
            + 0.38 * math.cos(2 * math.pi * (t - (cbt + 12.0)) / 24.0)
            + ambient
            + rng.gauss(0, 0.025)
        )
        distal.append((t, td))
        proximal.append((t, tp))
        t += step
    return distal, proximal
    # 为什么远端用「平台 + 局部峰」而不是正弦：真实皮温是「夜间平台 +
    # 晨降」的非对称波形（ADR-0006 备注），合成数据必须复现这个形态，
    # 否则方向检验（均值差）在合成数据上暴露不了谐波/相关方法的缺陷；
    # 为什么在 CBTmin − Δ1 处刻意加高斯凸起：分支 A 的先验就是
    # 「DPG 夜间峰领先 CBTmin Δ1」，合成数据假设 Δ1 已标定（模块
    # docstring 真值约定），刻意满足先验才能测出「标定成立时的上限」；
    # 为什么近端余弦峰放在 cbt+12 的对侧：近端随核心同相，核心谷
    # （CBTmin）对应近端谷，峰自然在对侧 12 h（Gradisar 的生理事实）；
    # 为什么两路都加同一个 ambient 项：两路同处一室，环境漂移同幅同相、
    # 差分抵消——合成数据必须保留这个共模项，否则测不出差分设计的价值。


def _steps(*, bed_clock: float, duration: float, rng: random.Random) -> Series:
    """逐小时步数：日间高、夜间低，含个别尖峰（用于缺失/伪迹演示）。"""
    out: Series = []
    wake = bed_clock + duration
    for h in range(24 * 12):
        clock = h / 12.0
        awake = not (bed_clock <= clock < wake % 24.0)
        base = 120.0 if awake else 4.0
        val = max(0.0, base + rng.gauss(0, 30))
        if rng.random() < 0.02:
            val *= 4  # 偶发尖峰
        out.append((clock, val))
    return out
    # 为什么步数要用「高基线 + 高斯噪声 + 偶发尖峰」：活动起始点检测的
    # 规则是「持续窗口均值过阈值」，偶发尖峰就是专门用来测这条规则
    # 会不会误报的——合成数据的伪影必须对准算法的弱点放。
