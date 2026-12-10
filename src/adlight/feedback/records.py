"""反馈层：事件档案、数据质量、依从性、相移代理。

对应中期汇报 3.8 节。四类数据分开记，**不要混**：

    连续时间序列（步数、心率、睡眠） → 滤波与曲线
    稀疏事件（用药、照护者记录、跌倒） → 归因与权重

若混在一起，"用药事件"会被平滑成"节律变化"——居家场景中最常见、
也最危险的一种误判（汇报 3.1 节）。

依从性口径
----------
本期的依从性只回答"灯亮没亮"，不回答"光到没到眼"：

    在灯时长比例 = 实际点亮时长 / 处方时长

因为无眼位照度实测，**不计算剂量比**，也不可反推实测剂量。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Event:
    kind: str
    """'agitation' | 'wandering' | 'fall' | 'medication' | 'caregiver_note'"""
    start_clock: str
    duration_min: int = 0
    channels: tuple[str, ...] = ()
    attributed_to: str | None = None
    """'device' | 'protocol' | 'person' | 'caregiver'"""


@dataclass
class Adherence:
    """在灯依从性记录。

    **ratio 封顶是合规率语义，过曝查原始量。** 具体地：

    - ``ratio`` 封顶 1.0：点亮超过处方时长时比率不再上升——「超时点亮」与
      「满额点亮」在合规意义上同为 100%，这是合规率，不是暴露量；
    - 过曝必须查未封顶的原始量：``raw_ratio``（lit/prescribed，可 > 1）与
      ``overage_min``（超出处方的点亮分钟数，> 0 即过曝）；
    - 无眼位照度实测，本类算不出 kEDI·h 总剂量，原始暴露量只能到「时长」
      粒度；照度级暴露需眼位照度计接入后另算。
    """

    prescribed_min: int
    lit_min: int

    @property
    def ratio(self) -> float:
        """合规率（0–1）：点亮时长 / 处方时长，封顶 1.0。

        除零保护：处方为 0 时返回 0.0。
        """
        if self.prescribed_min <= 0:
            return 0.0
        return min(1.0, self.lit_min / self.prescribed_min)

    @property
    def raw_ratio(self) -> float:
        """未封顶的原始时长比（可 > 1）；过曝量之一。

        除零保护：处方为 0 时返回 0.0。
        """
        if self.prescribed_min <= 0:
            return 0.0
        return self.lit_min / self.prescribed_min

    @property
    def overage_min(self) -> int:
        """超出处方的点亮分钟数；≤ 0 表示未过曝。"""
        return self.lit_min - self.prescribed_min

    @property
    def note(self) -> str:
        if self.overage_min > 0:
            return (
                f"点亮超过处方 {self.overage_min} min（raw_ratio={self.raw_ratio:.2f}），"
                "过曝须查原始量，不可用封顶 ratio 掩盖；"
                "只回答灯亮没亮，不回答光到没到眼；不可反推实测剂量"
            )
        return "只回答灯亮没亮，不回答光到没到眼；不可反推实测剂量"


@dataclass
class PhaseProxy:
    """相移代理：睡眠中点的日间移动量。本期仅作描述，不归因于光。"""

    points: list[tuple[str, float]] = field(default_factory=list)

    def add(self, date: str, mid_clock_h: float) -> None:
        self.points.append((date, mid_clock_h))

    def drift(self) -> float | None:
        if len(self.points) < 2:
            return None
        first = self.points[0][1]
        last = self.points[-1][1]
        d = (last - first + 12) % 24 - 12
        return d


@dataclass
class CaregiverFeedback:
    """照护者终端的双向反馈：拒绝也是数据。"""

    accepts: int = 0
    rejects: int = 0
    consecutive_rejects: int = 0

    def record(self, accepted: bool) -> None:
        if accepted:
            self.accepts += 1
            self.consecutive_rejects = 0
        else:
            self.rejects += 1
            self.consecutive_rejects += 1

    @property
    def should_downgrade(self) -> bool:
        """连续拒绝同类建议 → 降级为仅监测并转人工。"""
        return self.consecutive_rejects >= 3


def adherence_response(ratio: float) -> str:
    """依从性下降先归因再反馈；只许改时段、缩时长、拆分剂量或暂停。

    **不得提高照度或延长时长去"补"**——分母本就是处方值，
    加剂量保证不了送达，还会撞 3.9 节的辐照限值。
    """
    if ratio >= 0.8:
        return "依从性良好，维持方案"
    if ratio >= 0.5:
        return "先归因（设备/方案/人/照护）再动方案：只可改时段或缩时长"
    return "依从性偏低：暂停并转人工评估；禁止以提高照度或延长时长补偿"
