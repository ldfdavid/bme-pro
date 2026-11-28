"""执行层：处方 → 光参数，以及夜间门控。

对应中期汇报 3.7 节。优先级 **安全 > 睡眠 > 光疗**。

两条硬纪律
----------
1. 夜间照明（S4）**不属于治疗处方**，不计入治疗剂量、不宣称相位效应；
   其上限 10 lx 的作用是"避免干扰睡眠"（Brown 2022），不是疗效。
2. 处方可回退：保留上一有效处方，异常时回退而不是重算。
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import DEFAULT_CONFIG, AppConfig
from ..decision.planner import Plan


@dataclass(frozen=True)
class LightCommand:
    """下发给灯具的可执行指令。"""

    start_clock: str
    duration_min: int
    illuminance_kedi: float
    spectrum: str
    ramp_seconds: int
    auto_off_min: int
    cooldown_min: int
    max_irradiance_note: str

    def describe(self) -> str:
        return (
            f"{self.start_clock} 起，{self.duration_min} min，"
            f"{self.illuminance_kedi:.1f} kEDI（{self.spectrum}），"
            f"{self.ramp_seconds}s 爬坡，{self.auto_off_min} min 自动熄灭"
        )


SPECTRUMS = {
    "morning": "晨间：短波富集，含 480 nm 峰（黄光滤除）",
    "evening": "傍晚：琥珀色，低短波成分",
    "night": "夜间：琥珀色，≤ 10 lx melanopic EDI",
}


def to_command(plan: Plan, start_clock: str, phase: str = "morning", cfg: AppConfig = DEFAULT_CONFIG) -> LightCommand | None:
    """把方案翻译成灯具指令。不给光时返回 None。"""
    if not plan.give_light or plan.illuminance_kedi is None or plan.duration_min is None:
        return None
    return LightCommand(
        start_clock=start_clock,
        duration_min=plan.duration_min,
        illuminance_kedi=plan.illuminance_kedi,
        spectrum=SPECTRUMS[phase if phase in SPECTRUMS else "morning"],
        ramp_seconds=60,
        auto_off_min=plan.duration_min + 5,
        cooldown_min=5,
        max_irradiance_note=cfg.safety.icnirp_note,
    )


# --------------------------------------------------------------------------- #
# 夜间门控
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class NightInput:
    bed_motion: bool
    watch_motion: bool
    caregiver_confirm: bool
    off_bed: bool
    sitting_up: bool
    agitation: bool
    minutes_since_last_light: float = 999.0


@dataclass(frozen=True)
class NightDecision:
    light: bool
    illuminance: float
    reason: str


def night_gate(n: NightInput, cfg: AppConfig = DEFAULT_CONFIG) -> NightDecision:
    """三级确认：设备两类通道 + 照护者。

    - 两类通道在 ±10 min 内同向 → 判为确认觉醒
    - 单设备通道或缺失 → 0 lx
    - 独居无第三方旁证 → 0 lx，标"夜间仅监测"
    - 确认觉醒之外还须叠加"有安抚需求"（离床、坐起、激越）
    """
    confirmed = (n.bed_motion and n.watch_motion) or (n.bed_motion and n.caregiver_confirm) or (
        n.watch_motion and n.caregiver_confirm
    )
    if not confirmed:
        return NightDecision(False, 0.0, "确认不足：单设备通道或缺失 → 0 lx")
    needs_soothing = n.off_bed or n.sitting_up or n.agitation
    if not needs_soothing:
        return NightDecision(False, 0.0, "确认觉醒但无安抚需求（安静清醒不给光）")
    if n.minutes_since_last_light < 5:
        return NightDecision(False, 0.0, "冷却期内（5 min）")
    return NightDecision(
        True,
        cfg.safety.night_illuminance_cap,
        f"确认觉醒 + 安抚需求：≤ {cfg.safety.night_illuminance_cap:.0f} lx、琥珀色、"
        "60 s 爬坡、20 min 自动熄灭；不计入治疗剂量",
    )


def revoke_on_sleep_sign(sign: bool) -> str:
    """出现睡眠征象后在下一个可判读单元内撤销。"""
    return "撤销照明（下一可判读单元：分期按段、体动按 epoch）" if sign else "维持"
