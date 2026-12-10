"""决策层（四）：权重与状态机。

对应中期汇报 3.6 节。权重是**可信度**而不是重要性：

    w = v · q · a · c

    q  覆盖度
    a  1 − 伪迹率
    c  跨通道一致性
    v  情境效度（镇静药后活动 0.3、β 阻滞剂后心率 0.4、房颤 0.2，均为设定值）

纪律：v 只降权、不参与截断；q·a·c < 0.3 的通道不参与相位估计，
且至少保留一个通道，否则降级到固定锚点。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import DEFAULT_CONFIG, AppConfig
from .gates import SAFE_SIGMA_H


# 情境效度（SET，尚无文献标定）
CONTEXT_VALIDITY = {
    "sedative": 0.3,
    "beta_blocker": 0.4,
    "atrial_fibrillation": 0.2,
}

MIN_USABLE_WEIGHT = 0.3


@dataclass(frozen=True)
class Channel:
    name: str
    coverage: float
    artifact_rate: float
    consistency: float
    context: tuple[str, ...] = ()

    def weight(self) -> float:
        v = 1.0
        for ctx in self.context:
            v *= CONTEXT_VALIDITY.get(ctx, 1.0)
        return v * self.coverage * (1 - self.artifact_rate) * self.consistency

    def eligible(self) -> bool:
        """q·a·c < 0.3 的通道不参与相位估计（v 不参与这个判断）。"""
        return self.coverage * (1 - self.artifact_rate) * self.consistency >= MIN_USABLE_WEIGHT


def channel_weights(channels: list[Channel]) -> dict[str, float]:
    """返回可用通道的归一化权重。"""
    usable = [c for c in channels if c.eligible()]
    if not usable:
        return {}
    raw = {c.name: c.weight() for c in usable}
    total = sum(raw.values())
    if total <= 0:
        return {}
    return {k: v / total for k, v in raw.items()}


# --------------------------------------------------------------------------- #
# 状态机
# --------------------------------------------------------------------------- #
STATES = {
    "S0": "自检",
    "S1": "监测",
    "S2": "基线",
    "S3": "闭环",
    "S4": "夜间守护",
    "S5": "用药暂停",
    "S6": "安全模式",
    "S7": "临床联锁",
}


@dataclass(frozen=True)
class StateInput:
    nights_available: int
    missing_rate: float
    tau_sigma: float
    night_time: bool = False
    medication_pause: bool = False
    clinical_interlock: bool = False
    no_valid_night_days: int = 0


def next_state(s: StateInput, cfg: AppConfig = DEFAULT_CONFIG) -> tuple[str, str]:
    """事件态优先于主链；主链按可用夜数推进。"""
    if s.clinical_interlock:
        return "S7", "临床联锁：停光并转人工随访"
    if s.medication_pause:
        return "S5", "新增镇静药/剂量变更：暂停处方"
    if s.no_valid_night_days >= cfg.safety.no_data_stop_days:
        return "S6", "连续 3 天无有效数据：停光并转人工随访"
    if s.tau_sigma >= SAFE_SIGMA_H:
        return "S6", "安全模式：冻结处方、保留监测"
    # 缺失率不单独触发 S6（与 ADR-0004 一致）：数据层面的处理由
    # 有效性门（validity_gate）负责；缺失率只在调用方文案中作记录。
    if s.night_time:
        return "S4", "夜间守护：仅监测与安抚照明"
    if s.nights_available < 1:
        return "S0", "自检：无有效夜"
    if s.nights_available < 3:
        return "S1", "监测：窗口不足，只能输出观察中"
    if s.nights_available < 7:
        return "S2", "基线：建立中，方向判定需 ≥ 7 夜"
    return "S3", "闭环：可出次日方案"
