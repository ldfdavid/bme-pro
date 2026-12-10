"""数据质量分级与观测权重映射。

本模块实现报告表 2 的质量节点：把缺失率、通道一致性、零方差段占比
合成为观测权重 λ ∈ [0, 1]，并给出 A/B/C/D 质量等级。

设计要点
--------
1. λ 不是硬阈值判定的结果，而是分段线性插值的输出，使处于等级边界的
   样本（例如缺失率 28% 但两通道高度一致）不被阈值直接压到下一档。
2. D 级（缺失率 ≥ 50%）的 λ 固定为 0：此时系统停止更新相位，只做外推，
   对应状态机中的 SAFE MODE，而不是把 λ 取成一个极小值继续更新。
3. 除 D 级外，λ 的下限取 0.05，避免观测噪声协方差 R/λ 发散。

口径说明：恰好 50% 判 D 与 decision.gates.validity_gate 的 FLAG 不矛盾
----------------------------------------------------------------------
缺失率恰好 50% 时本模块判 D（λ = 0，停止更新）是**逐窗质量分级**的保守
口径：它只作用于该窗的滤波更新，相位外推仍继续（见
:mod:`adlight.sensing.phase.ekf` 的 λ=0 跳过语义）。而
``decision.gates.validity_gate`` 在缺失率 50%–90% 给 FLAG（标记但不删），
针对的是**整夜有效性**、决定该夜数据是否保留。两者作用于不同对象
（逐窗质量 vs 整夜有效性）、回答不同问题（「这窗观测够不够可信」vs
「这夜数据该不该删」），分级严格程度不同不是矛盾：同一条 50% 的记录，
「别让它拉偏相位」与「还不能整夜删除」可以同时成立。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: 等级边界：缺失率上界与对应等级（不含上界）
GRADE_BOUNDS: tuple[tuple[float, str], ...] = ((0.10, "A"), (0.30, "B"), (0.50, "C"))

#: 缺失率 → 基础权重 的分段线性节点（报告表 2 的 A–C 档取中值，D 档取 0）
RHO_KNOTS = np.array([0.00, 0.10, 0.30, 0.50, 0.60])
LAMBDA_KNOTS = np.array([1.00, 0.90, 0.60, 0.20, 0.00])

#: 非 D 级时的权重下限
LAMBDA_FLOOR = 0.05

#: 零方差段的判定长度（样本数）：连续相同取值达到该长度即计入
ZERO_VAR_MIN_RUN = 30


def missing_rate(x: np.ndarray) -> float:
    """返回序列中缺失值（NaN）的比例。"""
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return 1.0
    return float(np.mean(~np.isfinite(x)))


def zero_variance_ratio(x: np.ndarray, min_run: int = ZERO_VAR_MIN_RUN) -> float:
    """返回落在「长零方差段」内的有效样本比例。

    设备派生量（如小时级步数）在非佩戴期常被固件填成常数 0，这类
    伪信号与真实静息无法区分，必须在质量指标中显式计权。
    """
    x = np.asarray(x, dtype=float)
    finite = np.isfinite(x)
    n_valid = int(finite.sum())
    if n_valid == 0:
        return 1.0

    idx = np.flatnonzero(finite)
    values = x[idx]
    # 在有效样本序列上寻找连续相同取值的游程
    breaks = np.flatnonzero(np.diff(values) != 0) + 1
    starts = np.concatenate(([0], breaks))
    ends = np.concatenate((breaks, [len(values)]))

    in_run = 0
    for s, e in zip(starts, ends):
        if (e - s) >= min_run:
            in_run += e - s
    return float(in_run / n_valid)
    # 为什么只统计「长」恒值段：设备固件在非佩戴期常把小时级步数填成
    # 常数（典型为 0），与真实静息无法区分；连续 30 个样本（约半小时）
    # 以上才计入，避免把短暂静止误判为伪信号。
    # 为什么分母是有效样本数：缺失本身已由 missing_rate 计权，这里只衡量
    # 「有效值里的伪信号」，两个指标不重叠、不互相稀释。


def channel_agreement(
    activity: np.ndarray,
    heart_rate: np.ndarray,
    window: int = 12,
    min_overlap: int = 10,
) -> float:
    """活动与心率两通道的「静息／活动」判定一致度，取值 [0, 1]。

    做法：两路信号各自相对自身中位数二值化，再在滑动窗内取多数表决，
    最后统计两路一致的比例并线性映射到 [0, 1]（0.5 的随机一致率映射为 0）。
    该指标只描述通道间的相互印证程度，不依赖任何外部真值。
    """
    a = np.asarray(activity, dtype=float)
    h = np.asarray(heart_rate, dtype=float)
    if a.shape != h.shape:
        raise ValueError("activity 与 heart_rate 长度必须一致")
    valid = np.isfinite(a) & np.isfinite(h)
    if valid.sum() < min_overlap:
        return 0.0

    a_med = np.nanmedian(a[valid])
    h_med = np.nanmedian(h[valid])
    a_state = (a > a_med).astype(float)
    h_state = (h > h_med).astype(float)

    # 滑动窗多数表决，抑制单点抖动与伪影
    kernel = np.ones(window) / window
    a_smooth = np.convolve(np.nan_to_num(a_state), kernel, mode="same")
    h_smooth = np.convolve(np.nan_to_num(h_state), kernel, mode="same")
    agree = (a_smooth > 0.5) == (h_smooth > 0.5)
    rate = float(np.mean(agree[valid]))
    # 随机一致率 0.5 → 0；完全一致 1.0 → 1
    return float(np.clip(2.0 * (rate - 0.5), 0.0, 1.0))
    # 为什么两通道各按自身中位数二值化而不是共用阈值：步数与心率的
    # 量纲、个体基线都不同，只有相对自身基线二值化后，「活跃/静息」
    # 状态才可比。
    # 为什么 (rate − 0.5) × 2 线性映射：两路独立时随机一致率恰为 0.5，
    # 映射让「纯随机」得 0 分，不会因为通道多就虚增权重。


def grade(rho: float) -> str:
    """按缺失率返回质量等级 A/B/C/D。"""
    for bound, label in GRADE_BOUNDS:
        if rho < bound:
            return label
    return "D"


def base_weight(rho: float) -> float:
    """缺失率经分段线性插值得到的基础权重（不含通道一致性修正）。"""
    return float(np.interp(rho, RHO_KNOTS, LAMBDA_KNOTS))


def observation_weight(
    rho: float,
    agreement: float = 1.0,
    zero_var_ratio: float = 0.0,
) -> float:
    """综合三个节点输出观测权重 λ。

    λ = base(ρ) · (0.6 + 0.4·agreement) · (1 − 0.5·min(zvr/0.3, 1))

    - 通道一致性与零方差段的修正幅度都限定在 [0.6, 1.0] 与 [0.5, 1.0]，
      保证缺失率仍是主导因素；
    - D 级直接返回 0，表示停止更新。
    """
    rho = float(np.clip(rho, 0.0, 1.0))
    if grade(rho) == "D":
        return 0.0

    conf = 0.6 + 0.4 * float(np.clip(agreement, 0.0, 1.0))
    zv = 1.0 - 0.5 * min(float(zero_var_ratio) / 0.30, 1.0)
    lam = base_weight(rho) * conf * zv
    return float(np.clip(lam, LAMBDA_FLOOR, 1.0))
    # 为什么两个修正因子的下限取 0.6 / 0.5：缺失率必须保持主导地位——
    # 通道不一致或零方差段再严重，也不能把权重压到接近 0（D 级除外），
    # 否则质量分级就退化成了二值门，失去「边界样本不跳崖」的设计本意。


@dataclass(frozen=True)
class QualityReport:
    """一次质量评估的完整结果，供状态机与日志使用。"""

    grade: str
    weight: float
    missing_rate: float
    agreement: float
    zero_var_ratio: float
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def updatable(self) -> bool:
        """D 级不更新滤波器状态。"""
        return self.weight > 0.0


def assess(
    activity: np.ndarray,
    heart_rate: np.ndarray | None = None,
    min_run: int = ZERO_VAR_MIN_RUN,
) -> QualityReport:
    """对一段（通常为 7–14 天）记录做质量评估。"""
    rho = missing_rate(activity)
    zvr = zero_variance_ratio(activity, min_run=min_run)
    if heart_rate is None:
        agreement = 1.0
        notes = ("缺少心率通道，通道一致性按 1.0 处理",)
    else:
        agreement = channel_agreement(activity, heart_rate)
        notes = ()

    g = grade(rho)
    lam = observation_weight(rho, agreement, zvr)
    if g == "D":
        notes = notes + ("缺失率超过 50%，进入 SAFE MODE，不再给出处方",)
    return QualityReport(
        grade=g,
        weight=lam,
        missing_rate=rho,
        agreement=agreement,
        zero_var_ratio=zvr,
        notes=notes,
    )
    # 为什么缺心率通道时 agreement 按 1.0 处理并写进 notes：
    # 不能因为少一个通道就惩罚唯一可用通道；但必须在 notes 里明示
    # 「未做交叉印证」，避免下游把这份结果当成做过双通道校验的。
