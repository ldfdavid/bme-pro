"""误差—缺失率曲线定稿 + 90% 区间覆盖率（plan.md B3）。

运行::

    uv run python scripts/sweep_coverage.py

两件事写在同一份逐次实验表里：

1. **误差—缺失率曲线**：C1（随机连续块）与 C2（整夜缺失）在 0/10/20/35/50%
   五档、40 个注入种子上，比较门控 EKF 与无门控 EKF 的相位误差（对生成器真值）。
2. **90% 区间覆盖率**，两种口径分别报告：

   - ``cov_ekf``：**决策区间**（EKF 后验 90% 区间）覆盖当日真值的比例。
     这是系统实际用来判「敢不敢给光」（半宽 < 1 h）的区间，验收线取它：
     各档相对 0% 下降 ≤ 10 个百分点。
   - ``cov_boot``：**块自助区间**（把逐夜相位估计按连续 1–2 夜有放回重采样、
     取圆周均值的 90% 百分位区间）覆盖**参照**的比例。参照取**无注入数据上
     同一次估计**（C1 0% 档的受试者平均相位），对应真实数据「参照=同源估计」
     的口径（见 ``docs/30-validation/bias-vs-noise.md``）：同源参照消不掉偏倚，
     所以这一列只回答「缺失把估计推出区间没有」；0% 档按构造恒为 100%，
     不构成区间校准结论。

为什么两个口径都给
------------------
块自助只反映「逐夜估计的抽样波动」，不含 EKF 的过程噪声与模型误差，
区间窄（约 0.1 h）；而后验区间含过程噪声，宽约 1–1.3 h（半宽）。
两者一窄一宽，正好说明「给光判据必须用后验区间」——用自助区间判会把
0.3 h 量级的缺失漂移当成越界，判据随缺失率抖动。报告里两个数都写，
不许只说对自己有利的那个。

数据
----
合成数据（``simulate.generate_subject``，受试者 seed=2，与 B1 一致）。
合成数据只作管线与下限验证；真实人群的覆盖率要等真实皮温与 DLMO 真值，
本期不具备（见 docs/30-validation/README.md）。

输出：``outputs/coverage_c1c2.csv``、``outputs/coverage_c1c2_agg.csv``、
``figures/fig5_coverage_vs_missingness.png``。
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight import quality, simulate  # noqa: E402
from adlight.sensing.phase import cosinor, init_from_cosinor, run_gated_ekf  # noqa: E402
from adlight.validation import bootstrap, metrics  # noqa: E402

plt.rcParams["font.sans-serif"] = [
    "PingFang SC",
    "Hiragino Sans GB",
    "Microsoft YaHei",
    "SimHei",
    "Arial",
]
plt.rcParams["axes.unicode_minus"] = False

OUT = ROOT / "outputs"
FIG = ROOT / "figures"
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

RATES = [0.0, 0.10, 0.20, 0.35, 0.50]
CONDITIONS = {
    "C1": lambda df, rate, seed: simulate.inject_random_blocks(df, rate=rate, seed=seed),
    "C2": lambda df, rate, seed: simulate.inject_missing_nights(df, rate=rate, seed=seed),
}
BLOCKS = (1, 2)
SEEDS = range(40)
MIN_HOURS_PER_DAY = 12
BOOT = 2000
#: 验收线：决策区间覆盖率相对 0% 档的下降上限（百分点）
MAX_DROP_PP = 10.0


def _circ_mean(hours) -> float:
    return bootstrap.circular_mean(hours)


def _daily_weights(hourly: pd.DataFrame) -> tuple[np.ndarray, dict[int, str]]:
    """逐日质量评估：返回每小时 λ 与每日等级（与 B1 脚本同口径）。"""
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


def estimate_days(hourly: pd.DataFrame) -> pd.DataFrame | None:
    """跑一次估计，返回评估窗内逐夜结果（真值、两个估计、两个后验区间）。"""
    h_act = hourly["activity"].to_numpy(dtype=float)
    if np.isfinite(h_act).sum() < 96:
        return None
    lam, _grades = _daily_weights(hourly)
    t = hourly["hour_index"].to_numpy(dtype=float)
    z = h_act
    # 基线只来自前 7 天，之后逐日跟踪：避免用全序列拟合造成的信息泄漏
    base_mask = hourly["day"].to_numpy() < 7
    try:
        init = init_from_cosinor(t[base_mask], z[base_mask])
    except ValueError:
        return None

    gated = run_gated_ekf(t, z, lam, r_obs=0.05, q_theta=0.08, **init)
    ungated = run_gated_ekf(t, z, 1.0, r_obs=0.05, q_theta=0.08, **init)

    rows = []
    for day, sub in hourly.groupby("day"):
        if day < 7 or sub["activity"].notna().sum() < MIN_HOURS_PER_DAY:
            continue
        last = sub.index[-1]
        rows.append(
            dict(
                day=int(day),
                grade=_grades[int(day)],
                truth=_circ_mean(sub["phase_true"].to_numpy(dtype=float)),
                gated=float(gated["phase_hours"][last]),
                ungated=float(ungated["phase_hours"][last]),
                g_lo=float(gated["ci_low"][last]),
                g_hi=float(gated["ci_high"][last]),
                u_lo=float(ungated["ci_low"][last]),
                u_hi=float(ungated["ci_high"][last]),
            )
        )
    if len(rows) < 3:
        return None
    return pd.DataFrame(rows)


def _clean_reference(ad: pd.DataFrame) -> dict[str, float]:
    """无注入数据上的受试者平均相位（同源参照，供 cov_boot 用）。"""
    hourly = simulate.hourly_activity(ad)
    d = estimate_days(hourly)
    if d is None:
        raise RuntimeError("无注入数据估计失败，无法建立参照")
    return {
        "gated": _circ_mean(d["gated"].to_numpy()),
        "ungated": _circ_mean(d["ungated"].to_numpy()),
    }


def run_once(
    ad: pd.DataFrame,
    condition: str,
    rate: float,
    seed: int,
    reference: dict[str, float],
) -> dict | None:
    """跑一次（条件 × 档位 × 注入种子），返回误差、覆盖率与区间宽度。"""
    noisy = CONDITIONS[condition](ad, float(rate), seed)
    total_missing = float(noisy["activity"].isna().mean())
    hourly = simulate.hourly_activity(noisy)
    d = estimate_days(hourly)
    if d is None:
        return None

    err_g = metrics.wrap_hours(d["gated"].to_numpy() - d["truth"].to_numpy())
    err_u = metrics.wrap_hours(d["ungated"].to_numpy() - d["truth"].to_numpy())
    out = dict(
        condition=condition,
        injection_rate=float(rate),
        total_missing_rate=total_missing,
        seed=int(seed),
        n_days=int(len(d)),
        mae_gated=float(np.nanmean(np.abs(err_g))),
        mae_ungated=float(np.nanmean(np.abs(err_u))),
        cov_ekf_gated=float(
            np.mean(
                [
                    bootstrap.phase_coverage(tr, lo, hi)
                    for tr, lo, hi in zip(d["truth"], d["g_lo"], d["g_hi"])
                ]
            )
        ),
        cov_ekf_ungated=float(
            np.mean(
                [
                    bootstrap.phase_coverage(tr, lo, hi)
                    for tr, lo, hi in zip(d["truth"], d["u_lo"], d["u_hi"])
                ]
            )
        ),
        halfwidth_ekf_gated=float(
            np.mean(
                [
                    bootstrap.ci_width(lo, hi) / 2.0
                    for lo, hi in zip(d["g_lo"], d["g_hi"])
                ]
            )
        ),
        # 给光判据与 B1 一致：非 D 级且后验区间半宽 < 1 h
        prescribe_gated=float(
            np.mean(
                [
                    (grade != "D") and (bootstrap.ci_width(lo, hi) / 2.0 < 1.0)
                    for grade, lo, hi in zip(d["grade"], d["g_lo"], d["g_hi"])
                ]
            )
        ),
        prescribe_ungated=float(
            np.mean(
                [
                    (grade != "D") and (bootstrap.ci_width(lo, hi) / 2.0 < 1.0)
                    for grade, lo, hi in zip(d["grade"], d["u_lo"], d["u_hi"])
                ]
            )
        ),
    )
    for est in ("gated", "ungated"):
        for block in BLOCKS:
            center, lo, hi = bootstrap.block_bootstrap_phase(
                d[est].to_numpy(), block=block, n_boot=BOOT, seed=seed
            )
            out[f"boot_{est}_b{block}_center"] = center
            out[f"boot_{est}_b{block}_width"] = bootstrap.ci_width(lo, hi)
            out[f"cov_boot_{est}_b{block}"] = float(
                bootstrap.phase_coverage(reference[est], lo, hi)
            )
    return out


def _aggregate(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(["condition", "injection_rate"]).agg(
        total_missing_rate=("total_missing_rate", "mean"),
        n_seeds=("seed", "count"),
        n_days=("n_days", "mean"),
        mae_gated=("mae_gated", "mean"),
        mae_ungated=("mae_ungated", "mean"),
        cov_ekf_gated=("cov_ekf_gated", "mean"),
        cov_ekf_ungated=("cov_ekf_ungated", "mean"),
        halfwidth_ekf_gated=("halfwidth_ekf_gated", "mean"),
        cov_boot_gated_b1=("cov_boot_gated_b1", "mean"),
        prescribe_gated=("prescribe_gated", "mean"),
        prescribe_ungated=("prescribe_ungated", "mean"),
        cov_boot_gated_b2=("cov_boot_gated_b2", "mean"),
        width_boot_gated_b1=("boot_gated_b1_width", "mean"),
        width_boot_gated_b2=("boot_gated_b2_width", "mean"),
    )


def _drop_table(agg: pd.DataFrame) -> pd.DataFrame:
    """逐条件计算各档覆盖率相对 0% 档的下降（百分点）。"""
    rows = []
    for condition in agg.index.get_level_values(0).unique():
        sub = agg.xs(condition, level=0)
        base = sub.loc[0.0]
        for rate, row in sub.iterrows():
            if float(rate) == 0.0:
                continue
            rows.append(
                dict(
                    condition=condition,
                    injection_rate=float(rate),
                    drop_ekf_gated_pp=(base["cov_ekf_gated"] - row["cov_ekf_gated"]) * 100,
                    drop_ekf_ungated_pp=(base["cov_ekf_ungated"] - row["cov_ekf_ungated"]) * 100,
                    drop_boot_gated_b1_pp=(base["cov_boot_gated_b1"] - row["cov_boot_gated_b1"]) * 100,
                    drop_boot_gated_b2_pp=(base["cov_boot_gated_b2"] - row["cov_boot_gated_b2"]) * 100,
                )
            )
    return pd.DataFrame(rows)


def _plot(agg: pd.DataFrame) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 3.9))
    colors = {"C1": "#B03A3A", "C2": "#2E6FB7"}

    ax = axes[0]
    for condition in ("C1", "C2"):
        sub = agg.xs(condition, level=0)
        ax.plot(
            sub.index * 100, sub["mae_gated"] * 60, "o-", color=colors[condition], ms=3.5, lw=1.4,
            label=f"{condition} 门控",
        )
        ax.plot(
            sub.index * 100, sub["mae_ungated"] * 60, "s--", color=colors[condition], ms=3.2,
            lw=1.1, alpha=0.75, label=f"{condition} 无门控",
        )
    ax.axhline(60, color="#999999", ls=":", lw=1)
    ax.text(1, 63, "目标 ≤ 60 min", fontsize=7.5, color="#666666")
    ax.set_xlabel("标称注入缺失率 (%)", fontsize=8.5)
    ax.set_ylabel("相位估计 MAE (min)", fontsize=8.5)
    ax.set_title("误差—缺失率曲线（B3 定稿）", fontsize=10)
    ax.grid(alpha=0.2, lw=0.5)
    ax.legend(frameon=False, fontsize=8)

    ax = axes[1]
    for condition in ("C1", "C2"):
        sub = agg.xs(condition, level=0)
        ax.plot(
            sub.index * 100, sub["cov_ekf_gated"] * 100, "o-", color=colors[condition],
            ms=3.5, lw=1.5, label=f"{condition} 决策区间（EKF 后验）",
        )
        ax.plot(
            sub.index * 100, sub["cov_boot_gated_b2"] * 100, "s--", color=colors[condition],
            ms=3.2, lw=1.1, alpha=0.75, label=f"{condition} 块自助（块长 2 夜）",
        )
    ax.axhline(90, color="#999999", ls=":", lw=1)
    ax.text(1, 91, "名义 90%", fontsize=7.5, color="#666666")
    ax.set_ylim(0, 105)
    ax.set_xlabel("标称注入缺失率 (%)", fontsize=8.5)
    ax.set_ylabel("90% 区间覆盖率 (%)", fontsize=8.5)
    ax.set_title("覆盖率：决策区间 vs 块自助", fontsize=10)
    ax.grid(alpha=0.2, lw=0.5)
    ax.legend(frameon=False, fontsize=7.5, loc="lower left")

    fig.tight_layout()
    path = FIG / "fig5_coverage_vs_missingness.png"
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)
    return path


def main() -> None:
    ad = simulate.generate_subject("AD", days=14, seed=2)
    reference = _clean_reference(ad)
    print(f"同源参照（无注入）：门控 {reference['gated']:.3f} h，"
          f"无门控 {reference['ungated']:.3f} h")

    rows = []
    for condition in CONDITIONS:
        for rate in RATES:
            done = 0
            for seed in SEEDS:
                out = run_once(ad, condition, float(rate), seed, reference)
                if out is not None:
                    rows.append(out)
                    done += 1
            print(f"{condition} rate={rate:.2f} 完成 {done} 次")

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "coverage_c1c2.csv", index=False)

    agg = _aggregate(df)
    agg.to_csv(OUT / "coverage_c1c2_agg.csv")
    drop = _drop_table(agg)

    print("\n分档均值（MAE 单位 h，覆盖率按 90% 区间）")
    print(agg.round(3).to_string())
    print("\n相对 0% 档的覆盖率下降（百分点）")
    print(drop.round(2).to_string())

    worst = drop[["drop_ekf_gated_pp", "drop_ekf_ungated_pp"]].to_numpy()
    ok = bool(np.all(np.isfinite(worst))) and float(np.nanmax(worst)) <= MAX_DROP_PP
    print(
        f"\n验收（决策区间覆盖率下降 ≤ {MAX_DROP_PP:.0f} 个百分点）："
        f"{'通过' if ok else '未通过'}，最大下降 {float(np.nanmax(worst)):.1f} pp"
    )

    path = _plot(agg)
    print(
        f"\n已输出: {OUT / 'coverage_c1c2.csv'}（{len(df)} 行）, "
        f"{OUT / 'coverage_c1c2_agg.csv'}, {path}"
    )


if __name__ == "__main__":
    main()
