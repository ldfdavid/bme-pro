"""决策层（二）：三维失调分型。

对应中期汇报 3.4 节与表 3。

三个维度：相位方向 / 睡眠连续性 / 日间与振幅
策略优先级：**安全 > 碎片化 > 方向 > 幅度**

- 碎片化时相位估计不可靠 → 不追相位差，改用固定时间锚点重建规律
- 低振幅型首要是增强授时信号（晨光、日间活动、规律进食），而非移动相位
"""

from __future__ import annotations

from dataclasses import dataclass

PHENOTYPES = {
    "stable": "稳定型",
    "delayed": "延迟型",
    "advanced": "提前型",
    "fragmented": "碎片化型",
    "mixed": "合并碎片化型",
    "low_amplitude": "低振幅型",
}


@dataclass(frozen=True)
class DirectionInput:
    offset_hours: float
    se_hours: float

    @property
    def ratio(self) -> float:
        return abs(self.offset_hours) / self.se_hours if self.se_hours > 0 else 0.0

    def label(self) -> str:
        if self.ratio > 1.2:
            return "delayed" if self.offset_hours > 0 else "advanced"
        if self.ratio >= 0.4:
            return "micro"
        return "stable"


@dataclass(frozen=True)
class FeatureInput:
    sleep_efficiency: float
    sleep_efficiency_baseline: float
    waso_min: float
    waso_p90: float
    awakenings: float
    awakenings_p90: float
    nap_min: float
    nap_p90: float
    amplitude: float
    amplitude_baseline: float


def phenotype(direction: DirectionInput, f: FeatureInput) -> tuple[str, list[str]]:
    """返回 (分型键, 依据列表)。"""
    reasons: list[str] = []

    fragmented = False
    if f.sleep_efficiency <= f.sleep_efficiency_baseline - f.sleep_efficiency_baseline * 0.12:
        fragmented = True
        reasons.append("睡眠效率较本人基线降 ≥ 1 SD 量级")
    if f.waso_min >= f.waso_p90:
        fragmented = True
        reasons.append("入睡后觉醒超本人 90 分位")
    if f.awakenings >= f.awakenings_p90:
        fragmented = True
        reasons.append("觉醒次数超本人 90 分位")
    if f.nap_p90 > 0 and f.nap_min >= f.nap_p90:
        fragmented = True
        reasons.append("日间小睡超本人 90 分位")

    low_amp = f.amplitude <= f.amplitude_baseline - f.amplitude_baseline * 0.12
    if low_amp:
        reasons.append("昼夜活动振幅较本人基线降 ≥ 1 SD 量级")

    d = direction.label()

    # 策略优先级：碎片化优先；方向同时成立记合并型
    if fragmented:
        if d in ("delayed", "advanced"):
            reasons.append("方向维同时成立，记合并碎片化型")
            return "mixed", reasons
        return "fragmented", reasons
    if d in ("delayed", "advanced"):
        return d, reasons + [f"偏移 {direction.ratio:.1f} SE，超 1.2 SE 判方向"]
    if low_amp and abs(direction.ratio) < 0.4:
        return "low_amplitude", reasons
    return "stable", reasons + ["三维均在阈内"]


def strategy(p: str) -> str:
    """给照护者终端用的策略一句话。"""
    return {
        "stable": "维持现状：按基线时点给晨光，记录依从性",
        "delayed": "前移：晨间前移窗给光，单日 ≤ 0.5 h",
        "advanced": "后移：傍晚后移窗给光，距就寝 ≥ 3 h",
        "fragmented": "先重建规律：固定起床时刻与晨光锚点，不追相位差",
        "mixed": "先重建规律：固定起床时刻与晨光锚点，不追相位差",
        "low_amplitude": "先增强授时信号：晨光 + 日间活动 + 规律进食，不移动相位",
    }[p]
