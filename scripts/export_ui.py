"""把一次方案导出给 UI（唯一导出器）。

产出两份目标：

    --target site（默认）
        ui/sample_plan.json   标准 JSON（供后续接 API 或用别的工具读）
        ui/sample_plan.js     window.__PLAN__ = {...}（供 file:// 直接双击打开）

    --target demo
        ui/demo/today/plan.json
        ui/demo/today/plan.js window.TODAY_PLAN = {...}（控制面板「今日」页读取）

直接 fetch 本地 JSON 在 file:// 协议下会被浏览器拦截，所以每个目标都
额外写一份 JS。

用法::

    python scripts/export_ui.py                                            # 总站样本
    python scripts/export_ui.py --target demo --tendency early --scenario delayed

参数语义与 ``adlight.cli.assemble`` 完全一致：
默认 ``--scenario auto``：分型由数据算出，不覆盖。显式给 ``--scenario``
只用于生成**演示**卡片，必须在生成文件头注释里写明参数；真实数据路径
（scripts/plan_real.py）没有这个参数，也不允许覆盖分型。
默认 ``--tendency typical``：干预前固有倾向由调用方给出，不拿当次估计反推。

demo 目标与旧版 ui/demo/today/plan.js 的兼容性
----------------------------------------------
旧版头注释声称由 tools/make_plan_js.py 生成，该工具从未入库、已不存在，
本脚本取而代之。demo 目标的结构逐字段沿用 assemble 的输出
（meta / target / anchors / phenotype / state / degradation / plan /
bias_sensitivity / budget / curve / context / config），另补三节：

    demo: true                 旧版同名字段，取值不变
    schema: "adlight.plan.ui/1" 旧版同名字段，取值不变
    metrics                    六指标：只放 payload 能推出的量，其余写 null

六指标中 assemble 不产出效率 / WASO / 小睡 / 振幅 / 缺失率，这里**不硬编
数值副本**（否则后端一改前端又漂移），由 ui/demo/today/card.js 对 null
字段按演示默认值展示并标注「演示」。睡眠中点由 meta.bed_clock +
context.sleep_end_t/2 推导，与行为锚 method 文本「睡眠中点 2.22 h」同源。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.cli import assemble  # noqa: E402


def _command_line(args: argparse.Namespace) -> str:
    """由生效参数重建可复现的生成命令，写进生成文件头注释。"""
    parts = ["uv run python scripts/export_ui.py"]
    if args.target != "site":
        parts.append(f"--target {args.target}")
    if args.nights != 7:
        parts.append(f"--nights {args.nights}")
    if args.tendency != "typical":
        parts.append(f"--tendency {args.tendency}")
    if args.scenario != "auto":
        parts.append(f"--scenario {args.scenario}")
    return " ".join(parts)


def _metrics(payload: dict) -> dict:
    """demo 目标的六指标节：只放 payload 能推出的量，其余置 null。

    为什么其余置 null 而不是填演示数：assemble 不产出效率 / WASO / 小睡 /
    振幅 / 缺失率，硬编数值会重演「前端与后端漂移」——这正是本次修复要
    消除的问题。前端 card.js 对 null 字段按演示默认值展示并打「演示」标。
    """
    meta = payload["meta"]
    ctx = payload["context"]
    bed = float(meta["bed_clock"])
    mid = (bed + float(ctx["sleep_end_t"]) / 2.0) % 24.0
    return {
        "sleepMidpointHours": round(mid, 2),
        "sleepEfficiency": None,
        "wasoMinutes": None,
        "napMinutes": None,
        "amplitudeStepsPerHour": None,
        "missingRate": None,
        "baseline": {"sleepMidpointHours": None, "sleepEfficiency": None},
        "nights": int(meta["nights"]),
        "note": (
            "仅睡眠中点由 payload 推导（bed_clock + sleep_end_t/2）；"
            "其余六指标 assemble 不产出，前端按演示默认值展示并标注「演示」"
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nights", type=int, default=7)
    ap.add_argument("--offset", type=float, default=None, help="不填则由目标基线算")
    ap.add_argument("--bias", type=float, default=None)
    ap.add_argument("--no-thermal", action="store_true")
    ap.add_argument("--scenario", default="auto",
                    help="auto=数据驱动（默认）；其余取值仅演示用强制分型")
    ap.add_argument("--tendency", choices=("auto", "early", "typical", "late"), default="typical",
                    help="干预前固有倾向；auto 为演示代理，真实路径不得使用")
    ap.add_argument("--target", choices=("site", "demo"), default="site",
                    help="site=总站样本（window.__PLAN__）；demo=控制面板今日页（window.TODAY_PLAN）")
    args = ap.parse_args()

    payload = assemble(
        nights=args.nights,
        bias=args.bias,
        use_thermal=not args.no_thermal,
        offset=args.offset,
        tendency=args.tendency,
        scenario=args.scenario,
    )

    head = (
        "// 由 scripts/export_ui.py 生成，勿手改\n"
        f"// 生成命令：{_command_line(args)}\n"
        f"// 生成日期：{payload['meta']['generated']}\n"
    )

    ui = ROOT / "ui"
    ui.mkdir(exist_ok=True)

    if args.target == "demo":
        payload["demo"] = True
        payload["schema"] = "adlight.plan.ui/1"
        payload["metrics"] = _metrics(payload)
        out_dir = ui / "demo" / "today"
        out_dir.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        (out_dir / "plan.json").write_text(text, encoding="utf-8")
        (out_dir / "plan.js").write_text(
            head + "window.TODAY_PLAN = " + text + ";\n", encoding="utf-8"
        )
        print(f"written: ui/demo/today/plan.json, ui/demo/today/plan.js ({len(text)} bytes)")
    else:
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        (ui / "sample_plan.json").write_text(text, encoding="utf-8")
        (ui / "sample_plan.js").write_text(
            head + "window.__PLAN__ = " + text + ";\n", encoding="utf-8"
        )
        print(f"written: ui/sample_plan.json ({len(text)} bytes), ui/sample_plan.js")

    # 为什么 JS 用全局变量 window.__PLAN__ / window.TODAY_PLAN 而不是 ES
    # 模块：file:// 双击打开时，浏览器的模块加载与 fetch 都被同源策略拦截，
    # 全局变量是唯一零依赖、可双击加载的方式；
    # 为什么 JSON 与 JS 共用同一个 text 字符串：JS 只是 JSON 的包装，
    # 同源生成保证两份文件永不漂移。
    print(f"params: --target {args.target} --tendency {args.tendency} --scenario {args.scenario} --nights {args.nights}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
