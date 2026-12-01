"""生成 PRC 曲线 SVG（不依赖 matplotlib）。

仓库里既有脚本用 matplotlib，但核心环境不一定装得下；这个脚本只写 SVG 文本，
任何 Python 3 都能跑。

用法::

    python scripts/plot_prc.py --out docs/20-layers/decision/prc-curve.svg
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.decision import prc_model as prc  # noqa: E402

W, H = 980, 420
PAD_L, PAD_R, PAD_T, PAD_B = 64, 24, 36, 56


def build(cfg=None) -> str:
    pts = prc.sample_curve(10, dead_zone=(6.7, 12.7), safety_zone=1.7)
    shifts = [p.shift for p in pts]
    lo, hi = min(shifts) * 1.15, max(shifts) * 1.15
    span = hi - lo

    def x(tau: float) -> float:
        return PAD_L + (tau / 24.0) * (W - PAD_L - PAD_R)

    def y(v: float) -> float:
        return PAD_T + (hi - v) / span * (H - PAD_T - PAD_B)

    parts: list[str] = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="system-ui, sans-serif">')
    parts.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')

    # 区带：CBTmin 邻域 + 无治疗窗
    def zone(t0: float, t1: float, fill: str, label: str) -> None:
        parts.append(f'<rect x="{x(t0):.1f}" y="{PAD_T}" width="{x(t1) - x(t0):.1f}" height="{H - PAD_T - PAD_B}" fill="{fill}"/>')
        parts.append(f'<text x="{(x(t0) + x(t1)) / 2:.1f}" y="{PAD_T + 16}" text-anchor="middle" font-size="12" fill="#6b7280">{label}</text>')

    zone(0.0, 1.7, "#eef2ff", "CBTmin 邻域禁光")
    zone(22.3, 24.0, "#eef2ff", "")
    zone(6.7, 12.7, "#f3f4f6", "无治疗窗")
    # 为什么 CBTmin 邻域要拆成 0–1.7 与 22.3–24 两段矩形：安全区在
    # 圆周上跨 0 点，SVG 矩形只能按钟表坐标画，必须切成两段；
    # 为什么无治疗窗是 6.7–12.7：τ∈[8,14] 按 ADR-0002 的 1.3 h 平移
    # 换算到 CBTmin 坐标系的结果，不是随手取的区间。

    # 坐标轴
    parts.append(f'<line x1="{PAD_L}" y1="{y(0):.1f}" x2="{W - PAD_R}" y2="{y(0):.1f}" stroke="#9ca3af" stroke-width="1"/>')
    for tau in range(0, 25, 3):
        parts.append(f'<line x1="{x(tau):.1f}" y1="{H - PAD_B}" x2="{x(tau):.1f}" y2="{H - PAD_B + 5}" stroke="#9ca3af"/>')
        parts.append(f'<text x="{x(tau):.1f}" y="{H - PAD_B + 20}" text-anchor="middle" font-size="12" fill="#374151">{tau}h</text>')
    parts.append(f'<text x="{W / 2}" y="{H - 14}" text-anchor="middle" font-size="13" fill="#111827">τ（距 CBTmin 的小时数）</text>')

    # 曲线
    path = " ".join(f"{'M' if i == 0 else 'L'}{x(p.tau):.1f},{y(p.shift):.1f}" for i, p in enumerate(pts))
    parts.append(f'<path d="{path}" fill="none" stroke="#1d4ed8" stroke-width="2.5"/>')

    # 峰标注
    ap_ = cfg.advance_peak if cfg else 3.7
    dp_ = cfg.delay_peak if cfg else 16.2
    for tau, label, color in ((ap_, "前移峰", "#1d4ed8"), (dp_, "后移峰", "#b45309")):
        v = prc.shape(tau)
        parts.append(f'<circle cx="{x(tau):.1f}" cy="{y(v):.1f}" r="4" fill="{color}"/>')
        parts.append(f'<text x="{x(tau):.1f}" y="{y(v) - 10:.1f}" text-anchor="middle" font-size="12" fill="{color}">{label} τ={tau:.1f}</text>')

    parts.append(f'<text x="{PAD_L}" y="22" font-size="13" fill="#111827">PRC：正为延迟、负为前移（K=1，AD 折减 0.6）</text>')
    parts.append("</svg>")
    return "\n".join(parts)
    # 为什么保留 cfg=None 时的回退峰位 3.7 / 16.2：build() 被测试或
    # 其他脚本直接调用时不经 config 装配；回退常量与 config 的默认峰位
    # 完全一致，保证图不因调用方式不同而变。


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "20-layers" / "decision" / "prc-curve.svg")
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build(), encoding="utf-8")
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
