"""四档 × 两条件的缺失注入扫描（plan.md B1）。

运行::

    python scripts/sweep_missingness_c1c2.py

对应 `docs/30-validation/README.md` 的 C1 / C2 条件定义：

- **C1 随机连续块缺失**（`simulate.inject_random_blocks`）：1–6 h 随机块补到目标缺失率；
- **C2 整夜缺失**（`simulate.inject_missing_nights`）：按比例整夜抽掉 22:00–07:00 钟表窗。

两条件各在 10/20/35/50% 四档、20 个随机种子上，比较 cosinor、无门控 EKF、
门控 EKF、固定基线四种估计器的相位误差与错误给光率（对应命题 P1 / P2）。

档位口径：C1 的档位按样本缺失率折算；C2 的档位按被整夜抽掉的夜晚比例折算，
两者实际达到的样本级缺失率都记在 ``achieved_missing`` 列，C1、C2 分别报告。

输出：outputs/sweep_c1c2.csv（逐次实验）、outputs/sweep_c1c2_agg.csv（分档均值）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight import quality, simulate  # noqa: E402
from adlight.validation import metrics  # noqa: E402
from adlight.sensing.phase import cosinor, init_from_cosinor, run_gated_ekf  # noqa: E402

OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

RATES = [0.10, 0.20, 0.35, 0.50]
CONDITIONS = {
    "C1": lambda df, rate, seed: simulate.inject_random_blocks(df, rate=rate, seed=seed),
    "C2": lambda df, rate, seed: simulate.inject_missing_nights(df, rate=rate, seed=seed),
}
SEEDS = range(20)
MIN_HOURS_PER_DAY = 12


def _circ_mean(hours: np.ndarray) -> float:
    ang = 2 * np.pi * hours / 24.0
    return float((np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) * 24.0 / (2 * np.pi)) % 24.0)


def _ci_half_width(lo: float, hi: float) -> float:
    return float(((hi - lo) % 24.0) / 2.0)


def _daily_weights(hourly: pd.DataFrame) -> tuple[np.ndarray, dict[int, str]]:
    """逐日质量评估：返回每小时 λ 与每日等级。"""
    lam = np.zeros(len(hourly))
    grades: dict[int, str] = {}
    for day, sub in hourly.groupby("day"):
        rep = quality.assess(
            sub["activity"].to_numpy(dtype=float),
            sub["hr"].to_numpy(dtype=float) if "hr" in sub else None,
        )
        grades[int(day)] = rep.grade
        lam[sub.index.to_numpy()] = rep.weight
    return lam, grades


def run_once(ad: pd.DataFrame, condition: str, rate: float, seed: int) -> dict | None:
    noisy = CONDITIONS[condition](ad, float(rate), seed)
    achieved = float(noisy["activity"].isna().mean())
    hourly = simulate.hourly_activity(noisy)

    h_act = hourly["activity"].to_numpy(dtype=float)
    if np.isfinite(h_act).sum() < 96:
        return None

    lam, grades = _daily_weights(hourly)
    t = hourly["hour_index"].to_numpy(dtype=float)
    z = h_act

    # 基线只来自前 7 天，之后逐日跟踪：避免用全序列拟合造成的「信息泄漏」
    base_mask = hourly["day"].to_numpy() < 7
    try:
        init = init_from_cosinor(t[base_mask], z[base_mask])
    except ValueError:
        return None

    gated = run_gated_ekf(t, z, lam, r_obs=0.05, q_theta=0.08, **init)
    ungated = run_gated_ekf(t, z, 1.0, r_obs=0.05, q_theta=0.08, **init)
    fixed_phase = float(init["theta0"])

    rows = []
    for day, sub in hourly.groupby("day"):
        if day < 7 or sub["activity"].notna().sum() < MIN_HOURS_PER_DAY:
            continue
        truth = _circ_mean(sub["phase_true"].to_numpy(dtype=float))
        last = sub.index[-1]
        try:
            cos_phase = cosinor(sub["hour_of_day"].to_numpy(dtype=float), sub["activity"].to_numpy(dtype=float)).acrophase
        except ValueError:
            cos_phase = np.nan
        rows.append(
            dict(
                day=int(day),
                grade=grades[int(day)],
                truth=truth,
                est_gated=gated["phase_hours"][last],
                est_ungated=ungated["phase_hours"][last],
                est_cosinor=cos_phase,
                est_fixed=fixed_phase,
                half_gated=_ci_half_width(gated["ci_low"][last], gated["ci_high"][last]),
                half_ungated=_ci_half_width(ungated["ci_low"][last], ungated["ci_high"][last]),
            )
        )

    if not rows:
        return None
    d = pd.DataFrame(rows)

    err_g = metrics.wrap_hours(d["est_gated"] - d["truth"])
    err_u = metrics.wrap_hours(d["est_ungated"] - d["truth"])
    err_c = metrics.wrap_hours(d["est_cosinor"] - d["truth"])
    err_f = metrics.wrap_hours(d["est_fixed"] - d["truth"])

    # 给光判据：A–C 级且 90% 区间半宽 < 1 h 才开处方（与 sweep_missingness.py 一致）
    ok_g = (d["half_gated"] < 1.0) & (d["grade"] != "D")
    ok_u = (d["half_ungated"] < 1.0) & (d["grade"] != "D")

    return dict(
        condition=condition,
        rate=rate,
        seed=seed,
        achieved_missing=achieved,
        mae_gated=float(np.nanmean(np.abs(err_g))),
        mae_ungated=float(np.nanmean(np.abs(err_u))),
        mae_cosinor=float(np.nanmean(np.abs(err_c))),
        mae_fixed=float(np.nanmean(np.abs(err_f))),
        error_light_gated=metrics.error_light_rate(err_g, prescribed=ok_g),
        error_light_ungated=metrics.error_light_rate(err_u, prescribed=ok_u),
        prescribe_rate_gated=float(ok_g.mean()),
        prescribe_rate_ungated=float(ok_u.mean()),
    )


def main() -> None:
    ad = simulate.generate_subject("AD", days=14, seed=2)
    rows = []
    for condition in CONDITIONS:
        for rate in RATES:
            for seed in SEEDS:
                out = run_once(ad, condition, float(rate), seed)
                if out is not None:
                    rows.append(out)
            print(f"{condition} rate={rate:.2f} done")

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "sweep_c1c2.csv", index=False)

    agg = df.groupby(["condition", "rate"]).agg(
        achieved_missing=("achieved_missing", "mean"),
        n_seeds=("seed", "count"),
        mae_gated=("mae_gated", "mean"),
        mae_ungated=("mae_ungated", "mean"),
        mae_cosinor=("mae_cosinor", "mean"),
        mae_fixed=("mae_fixed", "mean"),
        el_gated=("error_light_gated", "mean"),
        el_ungated=("error_light_ungated", "mean"),
    )
    agg.to_csv(OUT / "sweep_c1c2_agg.csv")
    print(agg.round(3).to_string())
    print(f"\n已输出: {OUT / 'sweep_c1c2.csv'}（{len(df)} 行）, {OUT / 'sweep_c1c2_agg.csv'}")


if __name__ == "__main__":
    main()
