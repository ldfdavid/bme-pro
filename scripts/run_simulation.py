"""生成 14 天正常 / AD 仿真数据，跑通「质量分级 → 相位估计 → 决策」全链路。

运行::

    python scripts/run_simulation.py

输出
----
figures/fig1_24h_profiles.png    24 h 平均曲线（活动、体温、心率）
figures/fig2_phase_tracking.png  EKF 相位跟踪与 90% 置信区间
figures/fig3_activity_heatmap.png 14 天活动热图与睡眠栅格
outputs/simulation_summary.csv   各受试者的相位、振幅与 IS/IV/RA
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
# 为什么必须在 import pyplot 之前设 Agg：脚本在无显示环境（服务器/CI）
# 跑，默认后端会去找显示器并崩溃；Agg 是纯离屏渲染，输出不受影响。

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight import quality, simulate
from adlight.validation import metrics  # noqa: E402
from adlight.sensing.phase import cosinor, init_from_cosinor, run_gated_ekf  # noqa: E402

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "Arial"]
plt.rcParams["axes.unicode_minus"] = False
COLORS = {"normal": "#2E6FB7", "AD": "#B03A3A"}
LABELS = {"normal": "正常对照", "AD": "AD 患者"}

FIG = ROOT / "figures"
OUT = ROOT / "outputs"
FIG.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)


def fig_profiles(df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 3.8), sharex=True)
    specs = [("activity", "活动 (a.u.)", (0, 1.3)), ("cbt", "核心体温 (℃)", (36.4, 37.2)), ("hr", "心率 (bpm)", (55, 95))]
    for ax, (col, ylab, ylim) in zip(axes, specs):
        for kind, sub in df.groupby("kind"):
            g = sub.groupby(sub["tod"].astype(int))[col]
            m, s = g.mean(), g.std()
            ax.plot(m.index + 0.5, m.values, color=COLORS[kind], lw=1.5, label=LABELS[kind])
            ax.fill_between(m.index + 0.5, m - s, m + s, color=COLORS[kind], alpha=0.14, lw=0)
        ax.axvspan(0, 6, color="#E8E8E8", alpha=0.7, lw=0)
        ax.axvspan(22, 24, color="#E8E8E8", alpha=0.7, lw=0)
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        ax.set_xlabel("钟表时间 (h)", fontsize=8.5)
        ax.set_ylabel(ylab, fontsize=8.5)
        ax.set_ylim(*ylim)
        ax.tick_params(labelsize=7.5)
        ax.grid(alpha=0.2, lw=0.5)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.suptitle("14 天仿真：正常对照与 AD 患者的 24 h 平均曲线（均值 ± SD）", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(FIG / "fig1_24h_profiles.png", dpi=200, facecolor="white")
    plt.close(fig)


def fig_tracking(ad_hourly: pd.DataFrame, est: dict) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    t = ad_hourly["hour_index"].to_numpy(dtype=float)
    truth = ad_hourly["phase_true"].to_numpy(dtype=float)

    ax.plot(t, truth, color="#444444", lw=1.4, label="真相位")
    ax.plot(t, est["phase_hours"], color="#B03A3A", lw=1.6, label="门控 EKF 估计")

    lo, hi = est["ci_low"], est["ci_high"]
    width = (hi - lo) % 24.0
    center = (lo + width / 2.0) % 24.0
    ax.fill_between(t, center - width / 2.0, center + width / 2.0, color="#B03A3A", alpha=0.16, lw=0, label="90% 置信区间")
    # 为什么置信区间要换算成「中心 ± 半宽」再画：区间可能跨 0 点，
    # 直接把 lo..hi 交给 fill_between 会画出一条横跨全图的错误条带；
    # 中心 + 半宽与 ci_coverage 的判半径写法是同一套圆周逻辑。

    ax.set_xlabel("记录时长 (h)", fontsize=8.5)
    ax.set_ylabel("活动节律相位 (h, 钟表时间)", fontsize=8.5)
    ax.set_xlim(0, t[-1])
    ax.set_xticks(np.arange(0, 15 * 24 + 1, 48))
    ax.grid(alpha=0.2, lw=0.5)
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left")
    ax.set_title("AD 患者：门控 EKF 的相位跟踪（每 3 h 一次观测）", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "fig2_phase_tracking.png", dpi=200, facecolor="white")
    plt.close(fig)


def fig_heatmap(df: pd.DataFrame) -> None:
    days = int(df["day"].max()) + 1
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.2), sharex=True, sharey=True)
    for i, kind in enumerate(["normal", "AD"]):
        sub = df[df["kind"] == kind].copy()
        sub["hour"] = sub["tod"].astype(int)
        pv = sub.pivot_table(index="day", columns="hour", values="activity", aggfunc="mean")
        im = axes[0, i].imshow(pv.values, aspect="auto", cmap="viridis", extent=[0, 24, days, 0], vmin=0, vmax=1.2)
        axes[0, i].set_title(LABELS[kind], fontsize=10)
        axes[0, i].set_ylabel("天数", fontsize=8.5)

        ps = sub.pivot_table(index="day", columns="minute", values="sleep", aggfunc="first")
        axes[1, i].imshow(ps.values, aspect="auto", cmap="gray_r", extent=[0, 24, days, 0], vmin=0, vmax=1)
        axes[1, i].set_xlabel("钟表时间 (h)", fontsize=8.5)

        for a in (axes[0, i], axes[1, i]):
            a.set_xticks([0, 6, 12, 18, 24])
            a.set_yticks([0, 7, 14])
            a.tick_params(labelsize=7.5)

    fig.subplots_adjust(left=0.07, right=0.90, top=0.92, bottom=0.08, hspace=0.22, wspace=0.18)
    cax = fig.add_axes([0.915, 0.55, 0.012, 0.28])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("活动 (a.u.)", fontsize=8)
    cb.ax.tick_params(labelsize=7)
    fig.suptitle("14 天双绘图：活动热图（上）与睡眠栅格（下，黑=睡眠）", fontsize=11)
    fig.savefig(FIG / "fig3_activity_heatmap.png", dpi=200, facecolor="white")
    plt.close(fig)


def main() -> None:
    normal = simulate.generate_subject("normal", days=14, seed=1)
    ad = simulate.generate_subject("AD", days=14, seed=2)
    df = pd.concat([normal, ad], ignore_index=True)

    ad_hourly = simulate.hourly_activity(ad)
    report = quality.assess(
        ad_hourly["activity"].to_numpy(dtype=float),
        ad_hourly["hr"].to_numpy(dtype=float) if "hr" in ad_hourly else None,
    )

    init = init_from_cosinor(
        ad_hourly["hour_index"].to_numpy(dtype=float),
        ad_hourly["activity"].to_numpy(dtype=float),
    )
    # 为什么初值用 cosinor：它是无超参的线性拟合，作为 EKF 的 (θ0, A0, B0)
    # 先验最「干净」——初值不带滤波器的任何假设，之后的跟踪效果
    # 才能全部归因于门控 EKF 本身。
    est = run_gated_ekf(
        ad_hourly["hour_index"].to_numpy(dtype=float),
        ad_hourly["activity"].to_numpy(dtype=float),
        report.weight,
        r_obs=0.05,
        q_theta=0.01,
        **init,
    )
    # 为什么 r_obs / q_theta 写死在这里而不是从 config 取：这两个是
    # 演示脚本的演示取值，只保证图能跑出来，不构成任何标定结论；
    # 标定参数一律走 config（AGENTS.md 第 4 条）。

    rows = []
    for kind, sub in df.groupby("kind"):
        hourly = simulate.hourly_activity(sub)
        fit = cosinor(hourly["hour_index"].to_numpy(dtype=float) % 24.0, hourly["activity"].to_numpy(dtype=float))
        ind = metrics.is_iv_ra(sub["activity"].to_numpy(dtype=float))
        minutes = sub["day"].to_numpy() * simulate.SAMPLES_PER_DAY + sub["minute"].to_numpy()
        sm = metrics.sleep_midpoint(sub["sleep"].to_numpy(), minutes)
        rows.append(
            dict(
                kind=kind,
                cosinor_acrophase_h=round(fit.acrophase, 2),
                cosinor_amplitude=round(fit.amplitude, 3),
                cosinor_r2=round(fit.r2, 3),
                sleep_midpoint_h=round(sm, 2),
                **{k: round(v, 3) for k, v in ind.items()},
            )
        )
    # 为什么 IS/IV/RA 用分钟级原始序列、而相位相关量用小时级：
    # IS/IV 的相邻差与日剖面定义在原始采样上（actigraphy 惯例，
    # is_iv_ra 的 samples_per_day=1440），重采样会改变这两个量；
    # 相位估计则在小时级网格上跑（RESILIENT 步数通道的分辨率）。
    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "simulation_summary.csv", index=False)

    mae = metrics.circular_mae(est["phase_hours"], ad_hourly["phase_true"].to_numpy(dtype=float))
    print(summary.to_string(index=False))
    print(f"\n质量等级: {report.grade}  观测权重 λ = {report.weight:.2f}  缺失率 = {report.missing_rate:.3f}")
    print(f"AD 组 EKF 相位 MAE = {mae * 60:.1f} min")

    fig_profiles(df)
    fig_tracking(ad_hourly, est)
    fig_heatmap(df)
    print(f"\n已输出: {FIG} 与 {OUT}")


if __name__ == "__main__":
    main()
