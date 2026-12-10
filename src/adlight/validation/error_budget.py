"""误差预算：把「随机误差」与「系统偏倚」分开算。

为什么单列一个模块
------------------
两者可改善的方式完全不同，混在一个"±1 h"里会得出错误结论：

    随机误差 ε   → 多夜按 1/√n 收敛，换算法/换清洗规则有帮助
    系统偏倚 b   → 多夜完全无效，只能靠外部标定或不共享该偏倚的观测

于是总误差

    e(n) = sqrt(b² + (σ/√n)²)

n → ∞ 时 e → b。曲线"先降后平"，**平台高度就是 b**。

处方点通常瞄准 PRC 峰顶，偏离峰顶的幅度损失是二次型的：

    loss(e) = 1 - exp(-e² / (2σ_peak²)),  σ_peak = 2.0 h

因此"7 夜之后还要不要加夜"完全取决于 b：b 小则值得加，b 大则纯浪费。
判据取随机项贡献 ≤ 5%，即 σ/√n ≤ b/3：

    n* = 9σ² / b²

详见 docs/30-validation/bias-vs-noise.md 与 ADR-0003。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..config import DEFAULT_CONFIG, AppConfig

PEAK_SIGMA = 2.0
"""PRC 峰宽（h），与 PRCParams.sigma 一致。"""


def tau_sigma(bias: float, sigma_night: float, nights: int) -> float:
    """总锚点不确定度（h）。"""
    n = max(nights, 1)
    return math.sqrt(bias**2 + (sigma_night**2) / n)
    # 为什么 n 要钳到 1：n=0 没有物理意义，钳到 1 避免除零，
    # 同时给出「单夜」这一最保守的取值。


def amplitude_loss(error_h: float, peak_sigma: float = PEAK_SIGMA) -> float:
    """处方点偏离峰顶造成的相移幅度损失（0–1）。"""
    return 1.0 - math.exp(-(error_h**2) / (2.0 * peak_sigma**2))


def nights_needed(bias: float, sigma_night: float, target_loss: float = 0.10) -> float | None:
    """达到给定幅度损失所需的夜数；b 过大时返回 None（任何夜数都达不到）。"""
    # loss = 1 - exp(-e²/8) <= target  ⇒  e <= sqrt(-8 ln(1-target))
    e_max = math.sqrt(-8.0 * math.log(1.0 - target_loss))
    if bias >= e_max:
        return None
    return max(1.0, (sigma_night / math.sqrt(e_max**2 - bias**2)) ** 2)
    # 为什么偏倚超限返回 None 而不是给一个负数：此时任何夜数都达不到
    # 目标精度，正确答案就是「无解」——它是「必须外部标定」的判定依据
    # （见 bias_floor_message 的措辞）。


@dataclass(frozen=True)
class BudgetRow:
    nights: int
    sigma: float
    loss: float


def budget_table(
    bias: float,
    sigma_night: float = DEFAULT_CONFIG.anchor.sigma_behavioral,
    nights: tuple[int, ...] = (1, 3, 7, 14, 30),
) -> list[BudgetRow]:
    return [
        BudgetRow(n, round(tau_sigma(bias, sigma_night, n), 3), round(amplitude_loss(tau_sigma(bias, sigma_night, n)), 4))
        for n in nights
    ]


def stopping_nights(bias: float, sigma_night: float) -> float | None:
    """随机项贡献降到 b/3 所需的夜数；b = 0 时无意义，返回 None。"""
    if bias <= 0:
        return None
    return 9.0 * sigma_night**2 / bias**2
    # 为什么判据是 σ/√n ≤ b/3：随机项降到偏倚的 1/3 时，总误差只比
    # 渐近值 b 高约 5%（sqrt(1 + 1/9) ≈ 1.054），继续加夜收益低于成本——
    # 这就是「7 夜之后还要不要加夜」问题的定量回答。


def summary(bias: float, sigma_night: float, nights: int) -> dict[str, float | int | str | None]:
    """给 UI 用的一行摘要。"""
    e = tau_sigma(bias, sigma_night, nights)
    return {
        "bias_h": round(bias, 3),
        "sigma_night_h": round(sigma_night, 3),
        "nights": nights,
        "error_h": round(e, 3),
        "amplitude_loss": round(amplitude_loss(e), 4),
        "asymptote_h": round(bias, 3),
        "nights_to_10pct": (round(x, 1) if (x := nights_needed(bias, sigma_night)) else None),
        "stopping_nights": (round(x, 1) if (x := stopping_nights(bias, sigma_night)) else None),
    }


def bias_floor_message(bias: float, cfg: AppConfig = DEFAULT_CONFIG) -> str:
    """一句话结论，可直接写进报告。"""
    if bias <= 0.3:
        return "偏倚可忽略：随机误差主导，加夜有效。"
    if bias <= 1.0:
        return f"偏倚 {bias:.1f} h：约 {stopping_nights(bias, cfg.anchor.sigma_behavioral):.0f} 夜后加夜不再划算。"
    return (
        f"偏倚 {bias:.1f} h 已超过 10% 幅度损失的容差："
        "任何夜数都达不到该精度，必须外部标定或换用不共享该偏倚的观测。"
    )
    # 为什么分界取 0.3 / 1.0 h：1.0 h 对应 10% 幅度损失的最大容许误差
    # e_max ≈ 0.92 h——偏倚超过它，加夜永远无解；0.3 h 是 config 里
    # sigma_floor 的量级，偏倚低于它即可视为被随机误差淹没、可忽略。
