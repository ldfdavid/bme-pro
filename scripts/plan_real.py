"""用真实数据（RESILIENT）生成方案卡片 —— A2 复核实证。

数据不入库：用 ``--data`` 指向本机 ``Sleepmat_Watch_Data/`` 根目录。

本脚本**只做一件事**：把「真实睡眠结构 → 行为锚 → 相位差 → 降级 → 方案」跑通，
输出可复核的 JSON 卡片。刻意保持窄：

- 只跑行为族锚点（数据无体温列）
- 振幅维度不可用（无活动量派生），按「不触发低振幅型」处理，并在卡片里注明
- 碎片化维度用睡眠效率 / WASO / 觉醒次数（可从睡眠分期算）

用法::

    python scripts/plan_real.py --data "D:/data/Sleepmat_Watch_Data" \
        --pids P01 P02 P03 --out outputs/real_cards
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import statistics  # noqa: E402

from adlight.config import DEFAULT_CONFIG, bias_upper, target_cbtmin_clock  # noqa: E402
from adlight.decision import planner  # noqa: E402
from adlight.decision.gates import degrade  # noqa: E402
from adlight.decision.phenotyping import DirectionInput, FeatureInput, phenotype, strategy  # noqa: E402
from adlight.sensing import anchors, readers  # noqa: E402
from adlight.validation import error_budget  # noqa: E402


def _night_rows(p: readers.Participant, tz: str):
    """返回 (SleepNight 列表, 逐夜 WASO 分钟, 逐夜觉醒次数)。"""
    df = p.nights(tz=tz)
    if df.empty:
        return [], [], []
    state = p.sleep_state(tz=tz)
    out, waso, awake_n = [], [], []
    for _, r in df.iterrows():
        bed = (r["start"].hour + r["start"].minute / 60.0) % 24
        dur = float(r["duration_h"])
        out.append(
            anchors.SleepNight(
                bed=bed,
                wake=bed + dur,
                sleep_efficiency=float(r["sleep_efficiency"]),
            )
        )
        seg = state[(state["Start time"] >= r["start"]) & (state["End time"] <= r["end"])]
        wake_seg = seg[seg["state_value"] == 0]
        waso.append(float((wake_seg["End time"] - wake_seg["Start time"]).dt.total_seconds().sum()) / 60.0)
        awake_n.append(float(len(wake_seg)))
    return out, waso, awake_n


def build_card(p: readers.Participant, tz: str, cfg=DEFAULT_CONFIG) -> dict:
    nights, waso, awake_n = _night_rows(p, tz)
    if len(nights) < 3:
        return {"pid": p.pid, "error": f"有效夜数不足（{len(nights)} < 3），无法估计相位"}

    est = anchors.behavioral_estimate(nights, cfg)
    bed_clock = anchors.circular_median([n.bed for n in nights])
    sleep_end = statistics.fmean(n.duration for n in nights)

    # 相位差：估计 CBTmin − 目标基线（倾向自动判）
    tendency = planner.classify_tendency([est.cbtmin], cfg)
    offset = planner.phase_offset(est.cbtmin, tendency, cfg)

    # SE：用逐夜睡眠中点的离散度作方向判别的不确定度（≥ sigma_floor）
    mid_spread = anchors.sleep_midpoint(nights)[1]
    se = max(mid_spread, cfg.confidence.sigma_floor)

    # 分型：碎片化维度用真实 SE/WASO/觉醒；振幅维度不可用 → 按基线处理
    se_now = nights[-1].sleep_efficiency
    se_base = statistics.median(n.sleep_efficiency for n in nights)
    feat = FeatureInput(
        sleep_efficiency=se_now,
        sleep_efficiency_baseline=se_base,
        waso_min=waso[-1],
        waso_p90=statistics.quantiles(waso, n=10)[8] if len(waso) >= 5 else max(waso),
        awakenings=awake_n[-1],
        awakenings_p90=statistics.quantiles(awake_n, n=10)[8] if len(awake_n) >= 5 else max(awake_n),
        nap_min=0.0,
        nap_p90=90.0,
        amplitude=1.0,          # 无活动量派生：设成与基线相同，刻意不触发低振幅型
        amplitude_baseline=1.0,
    )
    ph, reasons = phenotype(DirectionInput(offset, se), feat)

    b = bias_upper(ph, cfg)
    sigma_rand = cfg.anchor.sigma_behavioral
    tau_sigma = error_budget.tau_sigma(b, sigma_rand, len(nights))

    deg = degrade(missing_rate=0.0, tau_sigma=tau_sigma, bias_upper=b, sigma_random=sigma_rand, nights=len(nights))

    night = planner.NightContext(
        cbtmin=(est.cbtmin - bed_clock) % 24.0,
        sleep_end=round(sleep_end, 2),
        bed_clock=round(bed_clock, 2),
        phenotype=ph,
        se_hours=round(se, 3),
        offset=round(offset, 3),
        tau_sigma=round(tau_sigma, 3),
        degradation=deg.level,
    )
    plan = planner.build_plan(night, cfg, date=date.today().isoformat())

    return {
        "pid": p.pid,
        "n_nights": len(nights),
        "inputs": {
            "cbtmin_clock": round(est.cbtmin, 3),
            "behavioral_sigma_h": round(est.sigma, 3),
            "bed_clock": round(bed_clock, 3),
            "sleep_end_h": round(sleep_end, 2),
            "midpoint_spread_h": round(mid_spread, 3),
            "tendency": tendency,
            "target_baseline_clock": round(target_cbtmin_clock(tendency, cfg), 3),
            "offset_h": round(offset, 3),
            "waso_min_last": round(waso[-1], 1),
            "awakenings_last": awake_n[-1],
            "amplitude_note": "无活动量派生，振幅维度按基线处理（不触发低振幅型）",
        },
        "phenotype": {"key": ph, "reasons": reasons, "strategy": strategy(ph)},
        "degradation": {"level": deg.level, "note": deg.note},
        "plan": {
            "give_light": plan.give_light,
            "reason": plan.reason,
            "clock": plan.clock_block(night),
            "dose_kedi_h": plan.dose,
            "duration_min": plan.duration_min,
            "predicted_shift": plan.predicted_shift,
            "target_shift": plan.target_shift,
            "mode": plan.mode,
            "confidence": plan.confidence,
            "constraints": plan.constraints,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="Sleepmat_Watch_Data 根目录")
    ap.add_argument("--pids", nargs="+", default=None, help="参与者 id；不填则取前 3 个")
    ap.add_argument("--tz", default="Europe/London", help="数据时区")
    ap.add_argument("--out", type=Path, default=None, help="输出目录（每个 pid 一个 json）")
    args = ap.parse_args()

    participants = readers.discover(args.data)
    if not participants:
        print(f"未在 {args.data} 下找到参与者目录", file=sys.stderr)
        return 2

    chosen = participants if not args.pids else [p for p in participants if p.pid in set(args.pids)]
    if not args.pids:
        chosen = participants[:3]

    cards = []
    for p in chosen:
        card = build_card(p, args.tz)
        cards.append(card)
        print(json.dumps(card, ensure_ascii=False, indent=2))

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for card in cards:
            (args.out / f"{card['pid']}.json").write_text(
                json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        print(f"\nwritten: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
