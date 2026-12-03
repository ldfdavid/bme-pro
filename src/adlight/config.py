"""全局参数表 —— 唯一真相源（single source of truth）。

设计纪律（对应中期汇报 3.5 节末段）：**所有参数都必须带来源标注**，
因为它们是敏感性分析的对象，也是审稿人最先质疑的地方。

来源三类
--------
LIT  文献标定值，可引用，有明确出处
SET  本项目设定值，无外部标定，必须按 0.5x / 1x / 2x 做敏感性分析
CONS 安全/伦理约束，不参与优化，只做硬过滤

逐个参数的来源、推导与使用点见 ``docs/param-provenance.md``（审计表）；
改任何值都要在 PR 里写清 参数名 / 旧值 / 新值 / 来源。

时间坐标约定
------------
本期把 PRC 的自变量改为 ``tau_star``：**相对 CBTmin 的小时数**。

    tau_star = t - CBTmin        （小时，取 (-12, +12]）

这与中期汇报 3.5 节原稿的 ``tau``（相对睡眠中点）只差一个原点平移：

    tau_star = tau - 1.3

峰位因此重标为 +3.7 / +16.2（原 5.0 / 17.5）。曲线形态、幅值、宽度、
剂量参数全部不变。这样做的原因是 PRC 的物理原点本就是 CBTmin，
把原点建在可测量的生理量上，而不是建在行为量加一个常数换算上
（见 docs/90-adr/0002-tau-origin.md）。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class PRCParams:
    """相位反应曲线参数（double-Gaussian + 剂量饱和）。"""

    # --- 形态：文献峰位换到 CBTmin 坐标系（LIT, Khalsa 2003）---
    advance_peak: float = 3.7
    """前移峰位置，h after CBTmin。原稿相对睡眠中点为 5.0。"""
    delay_peak: float = 16.2
    """后移峰位置，h after CBTmin。原稿相对睡眠中点为 17.5。"""
    sigma: float = 2.0
    """两个高斯峰的宽度（SET）。"""
    window_sigma: float = 1.0
    """CBTmin 邻域乘性窗宽度（SET）。w = 1 - exp(-tau^2 / (2*sigma^2))。"""

    # --- 幅值：Khalsa 实测峰值乘以折减系数（LIT）---
    measured_advance: float = 2.32
    """Khalsa 实测最大前移，h。"""
    measured_delay: float = 2.70
    """Khalsa 实测最大后移，h。"""
    advance_scale: float = 0.65
    delay_scale: float = 0.44
    """把实测峰值压到本项目剂量量级（SET）。"""

    # --- AD 折减（LIT, La Morgia 2016 / Herljevic 2005）---
    ad_discount: float = 0.6
    """晶状体密度增加 + 视网膜 mRGC 减少的复合折减。区间 0.5–0.7。"""

    # --- 剂量饱和（LIT, Zeitzer 2000 形式；SET 取值）---
    d50: float = 1.0
    """半饱和剂量，kEDI·h（SET，**按短处方校准**，2026-12-03 由 3.0 下调）。

    校准锚点：一次短处方 2.5 klx × 30 min = 1.25 kEDI·h，要求它刚好走到单日上限。
        K(1.25) = 1.25/(1.25+1) = 0.556
        相移    = 0.556 × 形状峰值 0.9048 = 0.503 h ≈ max_shift_per_day 0.5 h  ✓

    为什么下调：旧值 3.0 隐含"标准处方 10 klx × 30 min = 5 kEDI·h"的假设，
    而执行层典型处方是 30 min、2.5 klx 量级；在 d50=3.0 下同一处方只给 0.27 h，
    永远够不到上限。按短处方校准后，K 在 0–1.25 kEDI·h 内从 0 升到 0.56。

    来源：SET。Zeitzer 2000 的 ~100 lx 是褪黑素抑制半饱和，不能换算成相移的 d50；
    敏感性分析按 0.5/1/2 扫。
    """

    def amplitude(self, discount: float | None = None) -> tuple[float, float]:
        """返回 (前移幅值, 后移幅值)，单位 h。"""
        d = self.ad_discount if discount is None else discount
        return (
            self.measured_advance * self.advance_scale * d,
            self.measured_delay * self.delay_scale * d,
        )


@dataclass(frozen=True)
class AnchorParams:
    """相位锚点参数：行为族 + 温度族。"""

    # --- 误差量级（LIT）---
    sigma_behavioral: float = 1.45
    """行为锚单夜随机误差，h。取 Mayer 2025 体动预测 MAE 1.4 与
    DLMO-入睡 SD 1.52 的量级。"""
    bias_behavioral: float = 1.5
    """行为锚与 CBTmin 的系统偏倚群体 SD，h。**该量不可由行为族内部观测**。"""

    sigma_thermal: float = 0.6
    """温度锚单夜随机误差，h（SET，待试点实测）。"""

    # --- 温度族：两个分支的先验滞后（SET，须以 DLMO 子集标定）---
    lag_peak: float = 1.5
    """DPG 夜间峰 → CBTmin 的滞后，h。先验区间 0–3 h。"""
    lag_peak_sd: float = 1.0

    lag_fall: float = 1.0
    """DPG 晨降沿 → CBTmin 的滞后，h。先验区间 0–2 h。"""
    lag_fall_sd: float = 0.75

    # --- 门限 ---
    consistency_gap: float = 1.5
    """两分支差超过此值判不一致，h（SET）。"""
    orthogonality_tolerance: float = 45.0
    """远端与近端 24 h 谐波相位差应接近 180°，容差 度（SET）。"""
    amplitude_gate: float = 0.8
    """DPG 峰谷差低于此值判效应器增益不足，°C（SET）。"""
    distal_saturation: float = 25.0
    """远端温度低于此值时血管收缩饱和，动态范围塌缩，°C（CONS/SET）。"""

    # --- 分支权重（SET）---
    branch_weight: float = 0.5
    """判不一致时主分支的降权系数。"""


@dataclass(frozen=True)
class PlannerParams:
    """给光点反解参数（对应汇报 3.5 节末段）。"""

    grid_step_min: int = 15
    """候选脉冲中点的枚举步长。"""
    durations_min: tuple[int, ...] = (30, 45, 60, 90)

    # --- 硬约束（CONS）---
    safety_zone: float = 1.7
    """|tau_star| 小于此值不出处方，h。合并原稿的安全区 tau∈[1,3] 与 w 零点。"""
    dead_zone: tuple[float, float] = (6.7, 12.7)
    """无治疗窗，h after CBTmin。原稿 tau∈[8,14] 换算而来。"""
    delay_to_bedtime: float = 3.0
    """后移段候选的脉冲结束时刻距就寝至少 3 h（Brown 2022）。"""
    sleep_padding: float = 0.5
    """候选脉冲与睡眠段的最小间隔，h。"""
    max_shift_per_day: float = 0.5
    """单日相移硬上限，h。"""
    maintenance_cap: float = 0.25
    """维持模式下的单日上限，h。"""
    maintenance_ratio: float = 0.8
    """偏移达分型阈值的此比例即进维持模式。"""
    max_executable_dose: float = 1.5
    """单次脉冲可执行剂量上限，kEDI·h（SET，**由 d50 与单日上限反推**）。

    推导：让「满剂量」刚好略高于单日上限所需
        K(1.5) = 1.5 / (1.5 + 1.0) = 0.60
        最大可给相移 = 0.60 × 形状峰值 0.9048 = 0.543 h ≥ max_shift_per_day 0.5 h
    即上限设成"够用即止"，而不是声明一个规划器永远用不到的数（旧值 15.0
    在 d50=1.0 下 92% 的区间用不上）。
    """

    # --- 代价函数权重（SET，须做敏感性分析）---
    lam: float = 0.01
    """剂量罚项，1/(kEDI·h)。注意：取 0.1 时会主导排序，见
    docs/30-validation/bias-vs-noise.md 的量纲讨论。"""
    mu: float = 0.2
    """睡眠间隔罚项，1/h。"""
    ambiguity_margin: float = 0.05
    """非零最优与 D=0 的代价差小于此值则输出「今日不给光」。"""

    # --- 偏倚稳健性（SET；本版新增，见 ADR-0003）---
    bias_robust_width: float = 1.0
    """可行偏倚区间宽度上限，h。超过则只做维持、不出纠正处方。"""


@dataclass(frozen=True)
class SafetyParams:
    """安全约束与限幅（对应 3.9 节）。"""

    max_shift_per_day: float = 0.5
    no_data_stop_days: int = 3
    icnirp_note: str = "最大辐照度与累积剂量参照 ICNIRP 2013 非相干可见与红外限值"
    night_illuminance_cap: float = 10.0
    """夜间照明上限，melanopic EDI（Brown 2022）。"""


@dataclass(frozen=True)
class ConfidenceParams:
    """置信度与降级参数。"""

    bias_upper_by_phenotype: dict[str, float] = field(
        default_factory=lambda: {
            "stable": 1.0,
            "delayed": 1.5,
            "advanced": 1.5,
            "fragmented": 3.0,
            "mixed": 3.0,
            "low_amplitude": 2.0,
        }
    )
    """各分型的偏倚上界 b̂，h（SET，来自 5 万人日级误差分析的保守取法）。"""
    sigma_floor: float = 0.3
    """σ 的数值下限，h。"""


@dataclass(frozen=True)
class TargetParams:
    """目标基线：老年常态节律下「应该落在几点」的 CBTmin 参照。

    用途
    ----
    决策层需要「目标相位」才能算出相位差：``offset = 估计 CBTmin − 目标基线``，
    再由 ``planner.target_shift`` 取反得到目标相移（正 = 延迟，负 = 前移）。

    基线怎么定
    ----------
    老年健康人群相对青年 CBTmin 前移约 1–1.5 h，在典型作息 22:30–06:30 下
    CBTmin 落在 03:00–04:00。先按 03:30 作常态，再按患者**固有倾向**平移
    0.75 h：自然偏早 → 02:45，自然偏晚 → 04:15。

    「固有倾向」指干预前的作息/家属描述/既往史里的大致判断，**不是**当前相位
    相对基线的偏差——后者正是要算的 offset。

    来源与限制
    ----------
    逐个值的来源见各字段 docstring，汇总表在
    ``docs/20-layers/decision/README.md``「目标基线的来源」一节。三条纪律：

    1. **哪部分是 LIT、哪部分是 SET 必须分开写**。「老年相对青年前移 1–1.5 h」
       有文献支持；「常态落在 03:30」是本研究对典型作息的假设，不是文献直接值。
    2. 绝对钟点随作息与实验方案漂移（Duffy 1998 的受控方案给出的是另一个钟点），
       所以基线锚在明确的作息假设上，可随假设整体平移。
    3. 三档与容忍带全部进敏感性分析（基线 ±0.75 h、容忍带 0.25/0.5/1.0 h），
       报告里只能写「参照假设」，不能写成「老年人的正常值」。
    """

    cbtmin_clock_typical: float = 3.5
    """常态目标 CBTmin，钟点 h（03:30）。

    SET（含 LIT 成分）。推导：假设老年典型作息 22:30 就寝 / 06:30 起床，
    CBTmin 落在起床前约 3 h → 03:30。
    LIT 成分：老年相对青年 CBTmin/DLMO 前移约 1–1.5 h（Cain 2010、Kim 2014；
    Czeisler 1992、Campbell & Dawson 1992 更早报告同一方向）。
    未采用 LIT 直接值的原因：文献绝对钟点随受控作息而异（Duffy 1998），
    与居家场景不可直接比，故锚在作息假设上。
    """
    cbtmin_clock_early: float = 2.75
    """自然偏早型目标 CBTmin，钟点 h（02:45）。

    SET。= 常态 03:30 − 0.75 h。0.75 h 取老年个体间 CBTmin SD 量级（≈1.0 h，
    与本项目 ``anchor.lag_peak_sd`` 同类假设）的 3/4 个 SD，作为「偏早一档」；
    没有文献规定「偏早型」该偏多少，这是设计选择。
    """
    cbtmin_clock_late: float = 4.25
    """自然偏晚型目标 CBTmin，钟点 h（04:15）。

    SET。= 常态 03:30 + 0.75 h，与偏早档对称；理由同 ``cbtmin_clock_early``。
    """
    tendency_tolerance: float = 0.5
    """判偏早/偏晚的门槛：与常态基线相差超过此值才改档，h（SET，可由内部参数推出）。

    取约 1 个估计标准误：行为锚单夜 σ = 1.45 h（``anchor.sigma_behavioral``），
    7 夜后 ≈ 1.45/√7 ≈ 0.55 h。低于门槛的分歧判为常态，避免把测量噪声
    当成生理倾向。
    """


@dataclass(frozen=True)
class AppConfig:
    prc: PRCParams = field(default_factory=PRCParams)
    anchor: AnchorParams = field(default_factory=AnchorParams)
    planner: PlannerParams = field(default_factory=PlannerParams)
    target: TargetParams = field(default_factory=TargetParams)
    safety: SafetyParams = field(default_factory=SafetyParams)
    confidence: ConfidenceParams = field(default_factory=ConfidenceParams)

    def to_dict(self) -> dict[str, Any]:
        """给 UI 与 JSON 输出用的可序列化视图。"""
        return asdict(self)


DEFAULT_CONFIG = AppConfig()


def bias_upper(phenotype: str, cfg: AppConfig = DEFAULT_CONFIG) -> float:
    """取该分型的偏倚上界；未知分型按最保守值处理。"""
    table = cfg.confidence.bias_upper_by_phenotype
    return table.get(phenotype, max(table.values()))


TARGET_TENDENCIES = ("early", "typical", "late")
"""固有节律倾向的取值：自然偏早 / 常态 / 自然偏晚。"""


def target_cbtmin_clock(tendency: str = "typical", cfg: AppConfig = DEFAULT_CONFIG) -> float:
    """按固有倾向取目标基线 CBTmin 钟点（h, mod 24）。

    未知取值一律按常态处理：宁可给群体参照，也不擅自判成偏早或偏晚。
    """
    t = cfg.target
    return {
        "early": t.cbtmin_clock_early,
        "late": t.cbtmin_clock_late,
    }.get(tendency, t.cbtmin_clock_typical)
