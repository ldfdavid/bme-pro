"""遗留工程占位：正弦两叶 PRC + S0–S9 状态机（历史对照，不服务当前任何脚本）。

当前决策状态机是 :mod:`adlight.decision.state_machine`（S0–S7，临床安全语义），
处方反解用 :mod:`adlight.decision.prc_model`（双高斯 PRC，以 CBTmin 为原点）。
本模块保留仅为历史对照，接口不再演进（2026-12-10 如实化）。

状态集合（报告 3.4 节）
----------------------
本模块实际只实现 **S1 / S2 / S3 / S6 / S7 / S8**：

    S1 监测（无有效相位）
    S2 基线建立中
    S3 闭环运行 / 维持
    S6 安全模式（连续无有效数据）
    S7 临床联锁（停光并转人工随访，2026-12-10 与 state_machine.py /
       planner.py 统一语义；旧语义「只提示不停光」作废）
    S8 眼科保护（暂停给光）

S0 自检、S4 夜间守护、S5 用药暂停、S9 季节重标定仅有描述，无代码路径。
守护态优先级：S6 > S8 > S7 > S3；高优先级退出后回落次高。

方向约定
--------
本实现采用两叶 PRC 的常用约定：**Tmin 之后的光（生物早晨）产生相位提前，
Tmin 之前较远的光（傍晚）产生相位延迟**，即

    shift(Δt) = gain · sin(2π·Δt/24),   Δt = 给光起点 − Tmin

报告 2.3 节对方向的表述较简略，代码以本约定为准；PRC 与次日方案的文档入口
见 docs/index.md，细节见 docs/20-layers/decision/README.md。真实 PRC 应为
实测双叶曲线（当前用 prc_model.py），此处为工程占位模型。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..config import DEFAULT_CONFIG
from ..sensing.quality import QualityReport

TWO_PI = 2.0 * np.pi

#: 单日最大相位调整量（分钟）
MAX_DAILY_SHIFT_MIN = 30
#: 处方照度上限（lx），受 ICNIRP 曝辐限值约束的工程取值
MAX_LUX = 10_000
#: 单次照射时长上限（分钟）
MAX_DURATION_MIN = 120
# 本模块是遗留工程占位（见 README「两条实现线」），不读取 config.safety.*：
# 连续无有效数据天数由 decision/state_machine.py 的 next_state 使用
# （config.safety.no_data_stop_days），夜间照度上限由 execution/light.py 的
# night_gate 使用（config.safety.night_illuminance_cap）。
# 2026-12-10 删除本模块的 MAX_MISSING_DAYS / NIGHT_LUX_CAP 同名常量，
# 避免与参数真相源重复；这里不再声明任何「唯一来源」的接线。


@dataclass(frozen=True)
class LightPrescription:
    """一条可执行的光疗处方。"""

    start_hour: float
    duration_min: int
    lux: int
    cct_k: int
    direction: str  # "advance" | "delay" | "maintain"
    expected_shift_min: int
    note: str = ""


@dataclass(frozen=True)
class Decision:
    """状态机一次决策的完整输出。"""

    state: str
    allowed: bool
    prescription: LightPrescription | None
    quality_grade: str
    phase_error_min: float
    reason: str
    warnings: tuple[str, ...] = field(default_factory=tuple)


def expected_shift_minutes(
    start_hour: float,
    cbt_min_hour: float,
    gain_min: float = 90.0,
) -> float:
    """按两叶 PRC 估计给定给光时点的相移（分钟，正=提前）。"""
    dt = (start_hour - cbt_min_hour + 12.0) % 24.0 - 12.0
    return float(gain_min * np.sin(TWO_PI * dt / 24.0))


def light_window(
    direction: str,
    cbt_min_hour: float,
    advance_offset_h: float = 3.0,
    delay_offset_h: float = -9.0,
) -> float:
    """按方向给出给光窗口起点（小时）。

    提前：Tmin 之后 3 h（生物早晨）；延迟：Tmin 之前 9 h（傍晚）。
    """
    if direction == "advance":
        return (cbt_min_hour + advance_offset_h) % 24.0
    if direction == "delay":
        return (cbt_min_hour + delay_offset_h) % 24.0
    return (cbt_min_hour + 3.0) % 24.0


def apply_safety_limits(prescription: LightPrescription | None) -> tuple[LightPrescription | None, list[str]]:
    """把处方压到安全限幅内，并返回触发的限幅说明。"""
    if prescription is None:
        return None, []
    notes: list[str] = []
    lux = prescription.lux
    dur = prescription.duration_min
    if lux > MAX_LUX:
        lux = MAX_LUX
        notes.append(f"照度超过 {MAX_LUX} lx，已限幅")
    if dur > MAX_DURATION_MIN:
        dur = MAX_DURATION_MIN
        notes.append(f"时长超过 {MAX_DURATION_MIN} min，已限幅")
    if notes:
        prescription = LightPrescription(
            start_hour=prescription.start_hour,
            duration_min=dur,
            lux=lux,
            cct_k=prescription.cct_k,
            direction=prescription.direction,
            expected_shift_min=prescription.expected_shift_min,
            note="；".join(notes),
        )
    return prescription, notes


class PRCStateMachine:
    """闭环给光决策状态机。

    Parameters
    ----------
    cbt_min_hour : 体温最低点估计（小时），默认 04:30
    target_phase_hour : 目标相位（通常取个体基线相位）；None 表示首日不判定
    tolerance_h : 相位偏差容忍带（小时），默认 0.5 h
    required_days : 触发方向切换所需的连续天数，默认 3 天
    """

    def __init__(
        self,
        cbt_min_hour: float = 4.5,
        target_phase_hour: float | None = None,
        tolerance_h: float = 0.5,
        required_days: int = 3,
        history_len: int = 14,
    ) -> None:
        self.cbt_min_hour = float(cbt_min_hour)
        self.target_phase_hour = target_phase_hour
        self.tolerance_h = float(tolerance_h)
        self.required_days = int(required_days)
        self._history: deque[Decision] = deque(maxlen=history_len)
        self._late_streak = 0
        self._early_streak = 0
        self._missing_streak = 0
        self._last: Decision | None = None

    # ------------------------------------------------------------------ 主入口
    def step(
        self,
        phase_hour: float | None,
        phase_sd_hour: float,
        quality: QualityReport,
        hr_alert: bool = False,
        eye_protection: bool = False,
        day: int | None = None,
    ) -> Decision:
        """处理一天的数据，返回当天的处方与状态。"""
        # 1) 数据质量不可用：无条件进入安全模式（fail-safe 优先于功能）
        if quality.grade == "D" or not quality.updatable:
            self._missing_streak += 1
            return self._record(
                Decision(
                    state="S6",
                    allowed=False,
                    prescription=None,
                    quality_grade=quality.grade,
                    phase_error_min=float("nan"),
                    reason="数据质量 D 级：缺失率超过 50%，停止给光并转人工随访",
                    warnings=("SAFE MODE",),
                )
            )

        if phase_hour is None or not np.isfinite(phase_hour):
            self._missing_streak += 1
            if self._missing_streak >= DEFAULT_CONFIG.safety.no_data_stop_days:
                return self._record(
                    Decision(
                        state="S6",
                        allowed=False,
                        prescription=None,
                        quality_grade=quality.grade,
                        phase_error_min=float("nan"),
                        reason=f"连续 {self._missing_streak} 天无有效相位，停止给光",
                        warnings=("SAFE MODE",),
                    )
                )
            return self._record(
                Decision(
                    state="S1",
                    allowed=False,
                    prescription=None,
                    quality_grade=quality.grade,
                    phase_error_min=float("nan"),
                    reason="当日无有效相位估计，仅监测",
                )
            )

        self._missing_streak = 0

        # 2) 尚无基线：只监测
        if self.target_phase_hour is None:
            return self._record(
                Decision(
                    state="S2",
                    allowed=False,
                    prescription=None,
                    quality_grade=quality.grade,
                    phase_error_min=float("nan"),
                    reason="基线建立中（需要 7–14 天），暂不给光",
                )
            )

        # 3) 相位偏差与抗抖动计数
        err_h = (phase_hour - self.target_phase_hour + 12.0) % 24.0 - 12.0
        err_min = err_h * 60.0

        if err_h > self.tolerance_h:
            self._late_streak += 1
            self._early_streak = 0
        elif err_h < -self.tolerance_h:
            self._early_streak += 1
            self._late_streak = 0
        else:
            self._late_streak = 0
            self._early_streak = 0

        warnings: list[str] = []
        state = "S3"

        if eye_protection:
            state = "S8"
            warnings.append("眼科保护：暂停给光，转人工评估")
        if hr_alert:
            # S7 临床联锁：停光并转人工随访（2026-12-10 统一 prc.py /
            # state_machine.py / planner.py 三处语义；旧「只提示不停光」作废）
            warnings.append("心血管提示触发临床联锁：停光并转人工随访")
            if state == "S3":
                state = "S7"

        if state in {"S7", "S8"}:
            return self._record(
                Decision(
                    state=state,
                    allowed=False,
                    prescription=None,
                    quality_grade=quality.grade,
                    phase_error_min=err_min,
                    reason=(
                        "临床联锁：停光并转人工随访"
                        if state == "S7"
                        else "眼科保护条件触发，暂停给光"
                    ),
                    warnings=tuple(warnings),
                )
            )

        # 4) 决定方向：连续 required_days 天才切换，单日波动只提示
        direction = "maintain"
        if self._late_streak >= self.required_days:
            direction = "advance"
        elif self._early_streak >= self.required_days:
            direction = "delay"

        if direction == "maintain":
            reason = (
                f"相位偏差 {err_min:+.0f} min，在 ±{self.tolerance_h*60:.0f} min 容忍带内"
                if abs(err_h) <= self.tolerance_h
                else f"偏差 {err_min:+.0f} min 但未连续 {self.required_days} 天，维持原处方（抗抖动）"
            )
            return self._record(
                Decision(
                    state=state,
                    allowed=True,
                    prescription=None,
                    quality_grade=quality.grade,
                    phase_error_min=err_min,
                    reason=reason,
                    warnings=tuple(warnings),
                )
            )

        # 5) 生成处方并施加安全限幅
        shift_min = int(np.clip(round(abs(err_min)), 0, MAX_DAILY_SHIFT_MIN))
        start = light_window(direction, self.cbt_min_hour)
        lux = 8000 if direction == "advance" else 3000
        duration = 60 if direction == "advance" else 45
        pres = LightPrescription(
            start_hour=round(start, 2),
            duration_min=duration,
            lux=lux,
            cct_k=5000 if direction == "advance" else 3000,
            direction=direction,
            expected_shift_min=shift_min,
        )
        pres, clamp_notes = apply_safety_limits(pres)
        warnings.extend(clamp_notes)

        return self._record(
            Decision(
                state=state,
                allowed=True,
                prescription=pres,
                quality_grade=quality.grade,
                phase_error_min=err_min,
                reason=(
                    f"连续 {self._late_streak if direction == 'advance' else self._early_streak} 天"
                    f"{'偏晚' if direction == 'advance' else '偏早'}，"
                    f"{'晨光前移' if direction == 'advance' else '傍晚光后移'} {shift_min} min"
                ),
                warnings=tuple(warnings),
            )
        )

    # ------------------------------------------------------------------ 记录
    def _record(self, decision: Decision) -> Decision:
        self._last = decision
        self._history.append(decision)
        return decision

    @property
    def history(self) -> list[Decision]:
        return list(self._history)

    @property
    def last(self) -> Decision | None:
        return self._last
