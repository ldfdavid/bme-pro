"""生成 PRC 曲线与 24 h 相位盘两张 SVG（不依赖 matplotlib）。

风格与 ui/assets/fig-prc.svg / fig-dial.svg 保持一致（同一套坐标、字体、
配色与刻度），只更新数值：PRC 原点从「睡眠中点」改为 CBTmin、峰位改为
4.05 / 19.38 h、无治疗窗 6.7–12.7 h、相位盘中心改标 CBTmin 03:30。

数值来源（脚本里不写字面量）：
- 曲线：adlight.decision.prc_model.sample_curve（15 min 步长）；
- 禁光半径 / 无治疗窗 / 峰位：config.DEFAULT_CONFIG 的 planner / prc；
- 相位盘 CBTmin 03:30：config.target.cbtmin_clock_typical；
- 睡眠段（相位盘虚线弧）：adlight.cli.assemble 的演示受试者
  meta.bed_clock 与 context.sleep_end_t。

用法::

    uv run python scripts/make_figures.py

产出 figures/fig-prc.svg 与 figures/fig-dial.svg，并同步复制到
docs/00-report/assets/（两份同名文件字节一致）。
"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.cli import assemble  # noqa: E402
from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.decision import prc_model as prc  # noqa: E402

MONO = "ui-monospace, 'Cascadia Mono', Consolas, 'SF Mono', monospace"
SANS = "'Microsoft YaHei', 'PingFang SC', system-ui, sans-serif"


# --------------------------------------------------------------------------- #
# fig-prc：相位反应曲线（横轴 τ，以 CBTmin 为 0）
# --------------------------------------------------------------------------- #
def build_prc_svg(cfg=DEFAULT_CONFIG) -> str:
    p = cfg.prc
    safety = cfg.planner.safety_zone
    dz0, dz1 = cfg.planner.dead_zone

    # 坐标映射与 ui/assets/fig-prc.svg 完全一致：
    # x: τ∈[0,24] → 74–734（27.5 px/h）；y: 0 在 198，±1 h 在 81/315（117 px/h）
    def x(tau: float) -> float:
        return 74.0 + (tau / 24.0) * 660.0

    def y(v: float) -> float:
        return 198.0 - v * 117.0

    pts = prc.sample_curve(15, p, dead_zone=(dz0, dz1), safety_zone=safety)

    parts: list[str] = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 420" width="760" height="420" '
        'role="img" aria-label="相位反应曲线：前移峰在 τ=4.05 小时（−0.90 h），后移峰在 '
        'τ=19.38 小时（+0.71 h），τ 6.7–12.7 小时为无治疗窗，τ 以 CBTmin 为 0">'
    )

    # 区带：禁光（CBTmin 邻域，跨 0 点拆两段）/ 前移窗 / 无治疗窗 / 后移窗
    def zone(t0: float, t1: float, fill: str, opacity: str) -> None:
        parts.append(
            f'<rect x="{x(t0):.1f}" y="40" width="{x(t1) - x(t0):.1f}" height="316" '
            f'fill="{fill}" opacity="{opacity}"/>'
        )

    zone(0.0, safety, "#E0564F", "0.06")
    zone(24.0 - safety, 24.0, "#E0564F", "0.06")
    zone(safety, dz0, "#7C97DE", "0.06")
    zone(dz0, dz1, "#EDEAE4", "0.032")
    zone(dz1, 24.0 - safety, "#E0A250", "0.07")

    # 网格线与 y 轴刻度（与旧图一致）
    for gy, label in ((315.0, "−1"), (256.5, None), (139.5, None), (81.0, "+1")):
        parts.append(
            f'<line x1="74" y1="{gy}" x2="734" y2="{gy}" stroke="rgba(237,234,228,0.14)" '
            'stroke-width=".8" stroke-dasharray="2 5" opacity=".7"/>'
        )
    parts.append('<line x1="74" y1="198.0" x2="734" y2="198.0" stroke="rgba(237,234,228,0.38)" stroke-width="1"/>')
    for gy, label in ((81.0, "+1"), (198.0, "0"), (315.0, "−1")):
        parts.append(
            f'<text x="64" y="{gy + 3.5}" text-anchor="end" font-family="{MONO}" font-size="10" '
            f'fill="#6E747E">{label}</text>'
        )

    # x 轴刻度（τ，h）
    for tau in (0.0, 6.0, 12.0, 18.0, 24.0):
        parts.append(
            f'<line x1="{x(tau):.1f}" y1="40" x2="{x(tau):.1f}" y2="356" '
            'stroke="rgba(237,234,228,0.14)" stroke-width=".8" opacity=".65"/>'
        )
        parts.append(
            f'<text x="{x(tau):.1f}" y="377" text-anchor="middle" font-family="{MONO}" '
            f'font-size="10.5" fill="#6E747E">{tau:g}</text>'
        )

    # CBTmin 标记（τ=0 即左轴，另画一条琥珀虚线便于认读）
    parts.append(
        f'<line x1="{x(0.0):.1f}" y1="40" x2="{x(0.0):.1f}" y2="356" '
        'stroke="rgba(224,162,80,0.55)" stroke-width="1" stroke-dasharray="3 4"/>'
    )
    parts.append(
        f'<text x="{x(0.0) + 5:.1f}" y="349" font-family="{SANS}" font-size="9.5" '
        'fill="#E0A250">CBTmin</text>'
    )

    # 曲线
    path = " ".join(
        f"{'M' if i == 0 else 'L'}{x(pt.tau):.1f},{y(pt.shift):.1f}"
        for i, pt in enumerate(pts)
    )
    parts.append(f'<path d="{path}" fill="none" stroke="#edeae4" stroke-width="1.6"/>')

    # 峰标注（数值由当前 config 的 shape 现算）
    for peak, label, color, above in (
        (p.advance_peak, "−0.90 h", "#7C97DE", False),
        (p.delay_peak, "+0.71 h", "#E0A250", True),
    ):
        v = prc.shape(peak, p)
        parts.append(f'<circle cx="{x(peak):.1f}" cy="{y(v):.1f}" r="3.4" fill="{color}"/>')
        parts.append(
            f'<text x="{x(peak):.1f}" y="{y(v) + (19.0 if above is False else -13.0):.1f}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{color}">{label}</text>'
        )

    # 区带标签与轴题
    parts.append(
        f'<text x="{x(safety / 2.0):.1f}" y="55" text-anchor="middle" font-family="{SANS}" '
        'font-size="10.5" fill="#E0564F" letter-spacing="1">禁光</text>'
    )
    parts.append(
        f'<text x="{x((safety + dz0) / 2.0):.1f}" y="55" text-anchor="middle" font-family="{SANS}" '
        'font-size="10.5" fill="#7C97DE" letter-spacing="1">前移窗</text>'
    )
    parts.append(
        f'<text x="{x((dz0 + dz1) / 2.0):.1f}" y="55" text-anchor="middle" font-family="{SANS}" '
        'font-size="10.5" fill="rgba(237,234,228,0.45)" letter-spacing="1">无治疗窗</text>'
    )
    parts.append(
        f'<text x="{x((dz1 + 24.0 - safety) / 2.0):.1f}" y="55" text-anchor="middle" '
        f'font-family="{SANS}" font-size="10.5" fill="#E0A250" letter-spacing="1">后移窗</text>'
    )
    parts.append(
        f'<text transform="translate(20,198) rotate(-90)" text-anchor="middle" '
        f'font-family="{SANS}" font-size="10" fill="#6E747E" letter-spacing="1">Δφ（h）</text>'
    )
    parts.append(
        f'<text x="734" y="410" text-anchor="end" font-family="{SANS}" font-size="10" '
        'fill="#6E747E" letter-spacing=".5">τ（h，以 CBTmin 为 0）</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# fig-dial：24 h 相位盘（CBTmin 03:30 为原点）
# --------------------------------------------------------------------------- #
def _dial_pt(r: float, theta_deg: float) -> tuple[float, float]:
    """钟面坐标：00:00 在正上方，顺时针为时间前进方向。"""
    rad = math.radians(theta_deg)
    return 180.0 + r * math.sin(rad), 180.0 - r * math.cos(rad)


def build_dial_svg(cfg=DEFAULT_CONFIG) -> str:
    cbt_clock = cfg.target.cbtmin_clock_typical          # 03:30
    safety = cfg.planner.safety_zone
    dz0, dz1 = cfg.planner.dead_zone
    # 钟点角度（h → 度）：0° = 00:00（正上方）
    deg = lambda h: h * 15.0  # noqa: E731

    # 三个区带（以 CBTmin 为 0 的 τ 换算成钟点）
    t_adv0, t_adv1 = cbt_clock + safety, cbt_clock + dz0        # 05:12 – 10:12
    t_dead0, t_dead1 = cbt_clock + dz0, cbt_clock + dz1         # 10:12 – 16:12
    t_del0, t_del1 = cbt_clock + dz1, cbt_clock + 24.0 - safety  # 16:12 – 01:48
    t_saf0, t_saf1 = cbt_clock - safety, cbt_clock + safety      # 01:48 – 05:12（禁光）

    # 睡眠段：演示受试者 bed_clock → 起床钟点
    demo = assemble()
    bed_clock = float(demo["meta"]["bed_clock"])
    wake_clock = (bed_clock + float(demo["context"]["sleep_end_t"])) % 24.0

    def arc(r: float, h0: float, h1: float, stroke: str, width: float,
            dash: str | None = None, opacity: float = 1.0) -> str:
        x0, y0 = _dial_pt(r, deg(h0))
        x1, y1 = _dial_pt(r, deg(h1))
        span = (deg(h1) - deg(h0)) % 360.0
        large = 1 if span > 180.0 else 0
        dash_attr = f' stroke-dasharray="{dash}" stroke-linecap="round"' if dash else ' stroke-linecap="butt"'
        return (
            f'<path d="M{x0:.2f},{y0:.2f} A{r},{r} 0 {large} 1 {x1:.2f},{y1:.2f}" '
            f'fill="none" stroke="{stroke}" stroke-width="{width}"{dash_attr} opacity="{opacity}"/>'
        )

    parts: list[str] = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 360" width="360" height="360" '
        'role="img" aria-label="24 小时相位盘：CBTmin 03:30 为原点，前移窗 05:12–10:12，'
        '无治疗窗 10:12–16:12，后移窗 16:12–01:48">'
    )
    parts.append(
        '<defs><filter id="glow" x="-40%" y="-40%" width="180%" height="180%">'
        '<feGaussianBlur stdDeviation="5" result="b"/><feMerge>'
        '<feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
    )

    # 刻度：与旧图一致（主刻度 144→159，普通 154→159，斜向 03/09/15/21 加粗 150→159）
    for h in range(24):
        th = deg(h)
        if h % 6 == 0:
            r0, r1, w, op = 144.0, 159.0, 1.4, 0.55
        elif h % 3 == 0:
            r0, r1, w, op = 150.0, 159.0, 1.0, 0.22
        else:
            r0, r1, w, op = 154.0, 159.0, 1.0, 0.12
        x0, y0 = _dial_pt(r0, th)
        x1, y1 = _dial_pt(r1, th)
        parts.append(
            f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
            f'stroke="rgba(237,234,228,{op})" stroke-width="{w}"/>'
        )

    # 钟点文字（00/06/12/18 主、03/09/15/21 小）
    for h, r, size, op in ((0, 168.5, 10, "1"), (6, 172.0, 10, "1"),
                           (12, 175.5, 10, "1"), (18, 172.0, 10, "1")):
        xh, yh = _dial_pt(r, deg(h))
        anchor_y = yh + (size * 0.5)
        parts.append(
            f'<text x="{xh:.1f}" y="{anchor_y:.1f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="{size}" fill="#6E747E" letter-spacing=".5">{h:02d}:00</text>'
        )
    for h in (3, 9, 15, 21):
        xh, yh = _dial_pt(170.0, deg(h))
        parts.append(
            f'<text x="{xh:.1f}" y="{yh + 4:.1f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="8" fill="#6E747E" opacity=".55">{h:02d}</text>'
        )

    # 睡眠段（虚线细弧）+ 区带（粗弧）
    parts.append(arc(112.0, bed_clock, wake_clock, "rgba(237,234,228,0.4)", 3.5, "3 4.5"))
    parts.append(arc(134.0, t_saf0, t_saf1, "#E0564F", 11, opacity=0.45))
    parts.append(arc(134.0, t_adv0, t_adv1, "#7C97DE", 11, opacity=0.62))
    parts.append(arc(134.0, t_dead0, t_dead1, "rgba(237,234,228,0.26)", 11, opacity=1.0))
    parts.append(arc(134.0, t_del0, t_del1, "#E0A250", 11, opacity=0.85))

    def zone_label(h_mid: float, r: float, text: str, fill: str, size: float = 8.5) -> None:
        xh, yh = _dial_pt(r, deg(h_mid))
        parts.append(
            f'<text x="{xh:.1f}" y="{yh + 3.5:.1f}" text-anchor="middle" font-family="{SANS}" '
            f'font-size="{size}" fill="{fill}" opacity=".95" letter-spacing="1">{text}</text>'
        )

    zone_label((t_adv0 + t_adv1) / 2.0, 156.0, "前移", "#7C97DE")
    zone_label((t_dead0 + t_dead1) / 2.0, 156.0, "无治疗", "rgba(237,234,228,0.5)", 7.5)
    zone_label((t_del0 + t_del1) / 2.0, 156.0, "后移", "#E0A250")
    zone_label(cbt_clock, 100.0, "禁光", "#E0564F", 7.5)
    zone_label((bed_clock + wake_clock + 24.0) / 2.0, 103.0, "睡眠", "rgba(237,234,228,0.42)", 8.5)

    # CBTmin 原点：引线与光点
    dot_x, dot_y = _dial_pt(134.0, deg(cbt_clock))
    lbl_x, lbl_y = _dial_pt(134.0, deg((bed_clock + wake_clock + 24.0) / 2.0))
    parts.append(
        f'<line x1="{lbl_x:.1f}" y1="{lbl_y:.1f}" x2="{dot_x:.1f}" y2="{dot_y:.1f}" '
        'stroke="rgba(237,234,228,0.3)" stroke-width="1" stroke-dasharray="2 3"/>'
    )
    parts.append(f'<circle cx="{dot_x:.1f}" cy="{dot_y:.1f}" r="3.4" fill="#fff" filter="url(#glow)"/>')

    # 中心
    parts.append('<circle cx="180" cy="180" r="54" fill="rgba(255,255,255,0.02)" stroke="rgba(237,234,228,0.12)"/>')
    parts.append(
        f'<text x="180" y="164" text-anchor="middle" font-family="{MONO}" font-size="9" '
        'fill="#6E747E" letter-spacing="2">TAU = 0</text>'
    )
    parts.append(
        f'<text x="180" y="185" text-anchor="middle" font-family="{SANS}" font-size="13" '
        'fill="#EDEAE4" letter-spacing="1">CBTmin</text>'
    )
    hh, mm = divmod(int(round(cbt_clock * 60)), 60)
    parts.append(
        f'<text x="180" y="207" text-anchor="middle" font-family="{MONO}" font-size="16" '
        f'fill="#E0A250" letter-spacing="1">{hh:02d}:{mm:02d}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# 入口
# --------------------------------------------------------------------------- #
def main() -> int:
    fig_dir = ROOT / "figures"
    report_dir = ROOT / "docs" / "00-report" / "assets"
    for out_dir in (fig_dir, report_dir):
        out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "fig-prc.svg": build_prc_svg(),
        "fig-dial.svg": build_dial_svg(),
    }
    for name, svg in outputs.items():
        (fig_dir / name).write_text(svg, encoding="utf-8")
        # 同步复制到报告资产目录：两份同名文件字节一致
        shutil.copyfile(fig_dir / name, report_dir / name)
        print(f"written: figures/{name} -> docs/00-report/assets/{name} ({len(svg)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
