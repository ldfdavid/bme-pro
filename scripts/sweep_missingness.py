"""缺失率扫描实验：误差—缺失率曲线与错误给光率（对应命题 P1 / P2）。

运行::

    python scripts/sweep_missingness.py

对每个缺失率 ρ ∈ {0, 5%, …, 50%} 与多个随机种子：

1. 在 AD 仿真数据上注入缺失与伪影（C2 条件）；
2. 比较三种相位估计器——cosinor、无门控 EKF（λ≡1）、门控 EKF（λ 由质量评估给出）；
3. 以「置信区间半宽 < 1 h」作为系统敢不敢给光的判据，统计错误给光率。

输出：outputs/sweep_missingness.csv、figures/fig4_error_vs_missingness.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight import quality, simulate
from adlight.validation import metrics  # noqa: E402
from adlight.sensing.phase import cosinor, init_from_cosinor, run_gated_ekf  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "Arial"]
plt.rcParams["axes.unicode_minus"] = False

FIG = ROOT / "figures"
OUT = ROOT / "outputs"
FIG.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)

RATES = np.round(np.arange(0.0, 0.51, 0.05), 2)
SEEDS = range(20)
MIN_HOURS_PER_DAY = 12
# 为什么缺失率扫到 50% 为止、步长 5%：50% 是决策层 SAFE MODE 的
# 硬边界（ADR-0004），超过之后全部冻结处方，曲线没有新增信息；
# 5% 步长保证 10% / 20% 两个降级档边界正好落在网格点上。
# 为什么 20 个种子：缺失注入是随机的，单种子曲线会被一次「倒霉的
# 块分布」带偏；20 次取均值得到的是期望表现而不是单次运气。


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
    # 为什么逐日评估而不是整段一次：λ 的语义是「当天数据可不可信」，
    # 整段评估会把早期缺失摊到全天；逐日让 EKF 在坏天停更、好天恢复，
    # 这正是门控 EKF 相对无门控 EKF 的唯一区别，必须按天切。


def run_once(ad: pd.DataFrame, rate: float, seed: int) -> dict | None:
    noisy = simulate.inject_missingness(ad, rate=rate, seed=seed, artifacts=True)
    hourly = simulate.hourly_activity(noisy)

    h_act = hourly["activity"].to_numpy(dtype=float)
    if np.isfinite(h_act).sum() < 96:
        return None
    # 为什么有效小时 < 96 直接放弃这次实验：不足 4 天有效数据时
    # cosinor 与 EKF 都不可信，纳入统计只会稀释曲线；丢弃比硬跑更诚实。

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
    # 为什么对照里放一个「固定基线」：它代表完全不做逐日更新的下限，
    # 门控 EKF 只有同时打赢 cosinor 与固定基线，更新策略才有意义。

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

    # 给光判据：A–C 级且 90% 区间半宽 < 1 h 才开处方
    ok_g = (d["half_gated"] < 1.0) & (d["grade"] != "D")
    ok_u = (d["half_ungated"] < 1.0) & (d["grade"] != "D")
    # 为什么给光判据是「区间半宽 < 1 h 且非 D 级」：半宽衡量估计敢不敢
    # 用，D 级当天已经停更，两者缺一不可——只用误差均值会把 D 级也当
    # 有效；判据偏严是故意的：错误给光率 ≤5% 的目标只能靠收紧处方
    # 条件达到，宁可少给光也不在不确定时给光。

    return dict(
        rate=rate,
        seed=seed,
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
    for rate in RATES:
        for seed in SEEDS:
            out = run_once(ad, float(rate), seed)
            if out is not None:
                rows.append(out)
        print(f"rate={rate:.2f} done")

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "sweep_missingness.csv", index=False)

    agg = df.groupby("rate").agg(
        mae_gated=("mae_gated", "mean"),
        mae_ungated=("mae_ungated", "mean"),
        mae_cosinor=("mae_cosinor", "mean"),
        mae_fixed=("mae_fixed", "mean"),
        el_gated=("error_light_gated", "mean"),
        el_ungated=("error_light_ungated", "mean"),
    )
    # 为什么按 rate 聚合、种子取均值：输出的是「该缺失率下的期望表现」，
    # 单种子噪声会掩盖曲线形态；聚合后再画图，拐点（降级档边界）
    # 才看得见。
    print(agg.round(3).to_string())

    fig, axes = plt.subplots(1, 2, figsize=(12, 3.9))
    ax = axes[0]
    ax.plot(agg.index * 100, agg["mae_fixed"] * 60, "o-", color="#9E9E9E", ms=3.2, lw=1.2, label="固定基线（不更新）")
    ax.plot(agg.index * 100, agg["mae_cosinor"] * 60, "d-", color="#7F7F7F", ms=3.2, lw=1.2, label="cosinor（逐日）")
    ax.plot(agg.index * 100, agg["mae_ungated"] * 60, "s-", color="#2E6FB7", ms=3.5, lw=1.4, label="EKF（无门控）")
    ax.plot(agg.index * 100, agg["mae_gated"] * 60, "^-", color="#B03A3A", ms=3.5, lw=1.6, label="EKF（门控）")
    ax.axhline(60, color="#999999", ls=":", lw=1)
    ax.text(0.5, 63, "目标 ≤ 60 min", fontsize=7.5, color="#666666")
    ax.set_xlabel("注入缺失率 (%)", fontsize=8.5)
    ax.set_ylabel("相位估计 MAE (min)", fontsize=8.5)
    ax.grid(alpha=0.2, lw=0.5)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("误差—缺失率曲线（P1）", fontsize=10)

    ax = axes[1]
    ax.plot(agg.index * 100, agg["el_ungated"] * 100, "s-", color="#2E6FB7", ms=3.5, lw=1.4, label="EKF（无门控）")
    ax.plot(agg.index * 100, agg["el_gated"] * 100, "^-", color="#B03A3A", ms=3.5, lw=1.6, label="EKF（门控）")
    ax.axhline(5, color="#999999", ls=":", lw=1)
    ax.text(0.5, 6, "目标 ≤ 5%", fontsize=7.5, color="#666666")
    ax.set_xlabel("注入缺失率 (%)", fontsize=8.5)
    ax.set_ylabel("错误给光率 (%)", fontsize=8.5)
    ax.grid(alpha=0.2, lw=0.5)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("门控对错误给光的影响（P2）", fontsize=10)

    fig.tight_layout()
    fig.savefig(FIG / "fig4_error_vs_missingness.png", dpi=200, facecolor="white")
    plt.close(fig)
    print(f"\n已输出: {OUT / 'sweep_missingness.csv'}, {FIG / 'fig4_error_vs_missingness.png'}")


if __name__ == "__main__":
    main()
