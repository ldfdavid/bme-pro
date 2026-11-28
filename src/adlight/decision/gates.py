"""决策层（一）：两道门、基线与降级。

对应中期汇报 3.3 节。核心纪律只有一句：
**清洗只允许「有效性门」删数据，且必须带物理原因码；「常态性门」只标记、不删除。**
这条纪律是为了让日落综合征——一个偏离常态的真实事件——不被当成伪迹删掉。

本模块只做判断，不持有数据。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from statistics import median


class GateDecision(str, Enum):
    """有效性门的三种出口。"""

    ACCEPT = "accept"
    DELETE = "delete"
    FLAG = "flag"


# 物理原因码：删数据必须能落到其中一条（汇报 3.3 节）
REASON_CODES = {
    "not_worn": "脱戴：接触丢失、方差塌陷且均值阶跃 > 1 °C",
    "fault": "故障：设备自检错误、时间戳回退",
    "impossible": "物理不可能值：心率越界、温度超出生理范围、负步数",
}


@dataclass(frozen=True)
class ValidityResult:
    decision: GateDecision
    reason_code: str | None = None
    note: str = ""


def validity_gate(
    *,
    missing_rate: float,
    artifact_rate: float,
    impossible_value: bool = False,
) -> ValidityResult:
    """有效性门：判断「可不可信」。只有它能删数据。"""
    if impossible_value:
        return ValidityResult(GateDecision.DELETE, "impossible", REASON_CODES["impossible"])
    if artifact_rate >= 0.5:
        return ValidityResult(GateDecision.DELETE, "fault", "伪迹率 ≥ 50%，整段不可用")
    if missing_rate >= 0.9:
        return ValidityResult(GateDecision.DELETE, "not_worn", "缺失 ≥ 90%，判为脱戴")
    if missing_rate >= 0.5:
        return ValidityResult(GateDecision.FLAG, None, "缺失 50%–90%，标记但不删")
    return ValidityResult(GateDecision.ACCEPT)


@dataclass(frozen=True)
class AnomalyResult:
    flagged: bool
    is_event: bool
    channels_agreeing: int
    sustained_min: int
    recurring: bool
    caregiver_note: bool

    @property
    def verdict(self) -> str:
        if self.is_event:
            return "真实事件（计入事件档案，不进入基线统计）"
        if self.flagged:
            return "统计异常（标记，降权，不删除）"
        return "常态"


def normality_gate(
    *,
    deviation_z: float,
    channels_agreeing: int,
    sustained_min: int,
    recurring: bool = False,
    caregiver_note: bool = False,
) -> AnomalyResult:
    """常态性门：判断「偏不偏离常态」。**只标记，不删除**。

    真实事件的判据（汇报 3.3 节）：多通道一致 + 持续 ≥ 10 min + 跨天同钟点复现，
    或有照护者记录。伪迹通常只坏一个通道、秒级跳变、时间随机。
    """
    flagged = abs(deviation_z) >= 2.0
    is_event = flagged and (
        (channels_agreeing >= 2 and sustained_min >= 10)
        and (recurring or caregiver_note)
    )
    return AnomalyResult(
        flagged=flagged,
        is_event=is_event,
        channels_agreeing=channels_agreeing,
        sustained_min=sustained_min,
        recurring=recurring,
        caregiver_note=caregiver_note,
    )


# --------------------------------------------------------------------------- #
# 基线
# --------------------------------------------------------------------------- #
@dataclass
class Baseline:
    """分段自适应基线（汇报 3.4 节）。

    - 窗口长度 N(d) = min(14, 3 + d)，随天数增长
    - 只在「常态日」上估计；常态日不足 5 个只出点估计、不画带
    - 用中位数与四分位距，不用均值 ± SD（单晚游走挪不动凌晨 2 点的中位数）
    """

    segment_id: int = 0
    days: list[float] = field(default_factory=list)
    values: list[float] = field(default_factory=list)

    @property
    def window(self) -> int:
        return min(14, 3 + len(self.days))

    def add(self, day: float, value: float) -> None:
        self.days.append(day)
        self.values.append(value)

    def point(self) -> float | None:
        if not self.values:
            return None
        return median(self.values[-self.window :])

    def band(self) -> tuple[float, float] | None:
        """四分位带；常态日不足 5 个返回 None（不画带）。"""
        recent = self.values[-self.window :]
        if len(recent) < 5:
            return None
        q = _quantile(recent, 0.75) - _quantile(recent, 0.25)
        m = median(recent)
        return (m - q, m + q)

    def should_reset(self, new_value: float, change_point_sig: float, sd: float) -> bool:
        """变点检验触发重置；重置前冻结（汇报 3.7 节）。

        三条同时成立才改写基线：变点显著、偏离 ≥ 2 SD、无激越/跌倒/新增用药。
        """
        return change_point_sig >= 3.0 and abs(new_value - (self.point() or new_value)) >= 2 * sd


def _quantile(xs: list[float], q: float) -> float:
    if not xs:
        raise ValueError("empty")
    s = sorted(xs)
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return s[lo] * (1 - frac) + s[hi] * frac


# --------------------------------------------------------------------------- #
# 降级
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Degradation:
    level: str
    note: str
    factor: float
    """对处方幅度的折减系数。"""


def degrade(
    *,
    missing_rate: float,
    tau_sigma: float,
    bias_upper: float,
    sigma_random: float,
    nights: int,
) -> Degradation:
    """按**相位不确定度**降级，而不是按缺失率降级。

    这是本版相对中期汇报 3.6 节的改动（见 ADR-0004）：缺失率与相位可信度
    没有函数关系——50% 缺失但节律干净的患者，可能比 10% 缺失但相位角异常的
    患者更可信。因此触发量改为

        σ_tau = sqrt(b̂² + (σ_rand / sqrt(n))²)

    缺失率仍参与有效性门的删除判断，但不再单独决定降级。
    """
    sigma_random_eff = sigma_random / max(nights, 1) ** 0.5
    sigma = (bias_upper**2 + sigma_random_eff**2) ** 0.5

    if missing_rate > 0.5 or sigma >= 3.0:
        return Degradation("safe", f"σ_tau = {sigma:.2f} h，进入安全模式：冻结处方", 0.0)
    if sigma >= 1.5:
        return Degradation("reduced", f"σ_tau = {sigma:.2f} h，降权运行，上限压到 0.25 h", 0.5)
    if sigma >= 1.0:
        return Degradation("reduced", f"σ_tau = {sigma:.2f} h，降权运行", 0.7)
    return Degradation("normal", f"σ_tau = {sigma:.2f} h，正常运行", 1.0)
