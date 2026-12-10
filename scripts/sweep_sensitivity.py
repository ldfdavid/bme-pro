"""A4：PRC 三参数敏感性扫描（峰位 ±0.5 h、幅值 0.5/0.7/1.0、σ 1/2/4 交叉）。

产出：
    outputs/prc_sensitivity.csv          27 组交叉结果
    figures/fig6_prc_sensitivity.png     三参数各自单独扫的曲线

口径：固定处方 τ = prc.advance_peak、剂量 1.25 kEDI·h（`config.d50` 的校准锚点），
只改 PRC 形状参数；`delta_pct` 是相对默认参数的相移变化，> 20% 记为敏感。
用法：uv run python scripts/sweep_sensitivity.py
"""

from __future__ import annotations

import csv
import sys
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# 为什么显式列出中文字体：默认 DejaVu Sans 没有汉字，图例与标题会变成方框；
# 找不到中文系统字体时仍退回 DejaVu，曲线本身不受影响。
plt.rcParams["font.sans-serif"] = ["PingFang SC", "Heiti TC", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision import prc_model as prc  # noqa: E402

BASE = DEFAULT_CONFIG.prc
DOSE = 1.25
TAU = BASE.advance_peak


def shift(p) -> float:
    return prc.phase_shift(TAU, DOSE, p)


def variant(dp: float = 0.0, amp: float = 1.0, sigma: float | None = None):
    return replace(
        BASE,
        advance_peak=BASE.advance_peak + dp,
        delay_peak=BASE.delay_peak + dp,
        advance_scale=BASE.advance_scale * amp,
        delay_scale=BASE.delay_scale * amp,
        sigma=BASE.sigma if sigma is None else sigma,
    )


def main() -> int:
    base = shift(BASE)
    rows = []
    for dp in (-0.5, 0.0, 0.5):
        for amp in (0.5, 0.7, 1.0):
            for sigma in (1.0, 2.0, 4.0):
                s = shift(variant(dp, amp, sigma))
                rows.append({
                    "peak_offset_h": dp,
                    "amp_scale": amp,
                    "sigma_h": sigma,
                    "predicted_shift_h": round(s, 4),
                    "delta_pct": round((s - base) / abs(base) * 100.0, 2),
                    "sensitive": abs((s - base) / base) > 0.20,
                })

    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    with (out / "prc_sensitivity.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6))
    specs = [
        ("峰位平移 (h)", [x / 10.0 for x in range(-10, 11)],
         lambda v: shift(variant(dp=v)), 0.0),
        ("幅值倍率", [0.3 + 0.05 * i for i in range(19)],
         lambda v: shift(variant(amp=v)), 1.0),
        ("σ (h)", [0.5 + 0.25 * i for i in range(19)],
         lambda v: shift(variant(sigma=v)), BASE.sigma),
    ]
    for ax, (title, xs, fn, ref) in zip(axes, specs):
        ax.plot(xs, [fn(x) for x in xs], color="#1d4ed8", lw=1.8)
        ax.axhline(base, color="#9ca3af", ls="--", lw=1)
        ax.axvline(ref, color="#b45309", ls=":", lw=1)
        ax.set_title(title, fontsize=11)
        ax.set_xlabel(title)
        ax.set_ylabel("预测相移 (h)")
        ax.grid(alpha=0.3)
    fig.suptitle("PRC 三参数敏感性：默认处方 τ=4.05 h、1.25 kEDI·h", fontsize=12)
    fig.tight_layout()
    figpath = ROOT / "figures" / "fig6_prc_sensitivity.png"
    figpath.parent.mkdir(exist_ok=True)
    fig.savefig(figpath, dpi=200, bbox_inches="tight")

    sensitive = [r for r in rows if r["sensitive"]]
    print(f"基准相移 {base:.4f} h；27 组中 {len(sensitive)} 组偏差 > 20%")
    print(f"written: {out / 'prc_sensitivity.csv'}, {figpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
