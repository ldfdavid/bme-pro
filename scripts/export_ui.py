"""把一次方案导出给 UI。

产出两个文件：

    ui/sample_plan.json   标准 JSON（供后续接 API 或用别的工具读）
    ui/sample_plan.js     window.__PLAN__ = {...}（供 file:// 直接双击打开）

直接 fetch 本地 JSON 在 file:// 协议下会被浏览器拦截，所以额外写一份 JS。

用法::

    python scripts/export_ui.py --tendency early --scenario delayed

默认 ``--scenario auto``：分型由数据算出，不覆盖。显式给 ``--scenario``
只用于生成**演示**卡片，必须在 ui/sample_plan.json 的生成记录里写明参数；
真实数据路径（scripts/plan_real.py）没有这个参数，也不允许覆盖分型。
默认 ``--tendency typical``：干预前固有倾向由调用方给出，不拿当次估计反推。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.cli import assemble  # noqa: E402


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
    args = ap.parse_args()

    payload = assemble(
        nights=args.nights,
        bias=args.bias,
        use_thermal=not args.no_thermal,
        offset=args.offset,
        tendency=args.tendency,
        scenario=args.scenario,
    )
    ui = ROOT / "ui"
    ui.mkdir(exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    (ui / "sample_plan.json").write_text(text, encoding="utf-8")
    (ui / "sample_plan.js").write_text(
        "// 由 scripts/export_ui.py 生成，勿手改\nwindow.__PLAN__ = " + text + ";\n",
        encoding="utf-8",
    )
    # 为什么 JS 用全局变量 window.__PLAN__ 而不是 ES 模块：file:// 双击
    # 打开时，浏览器的模块加载与 fetch 都被同源策略拦截，全局变量是
    # 唯一零依赖、可双击加载的方式；
    # 为什么 JSON 与 JS 共用同一个 text 字符串：JS 只是 JSON 的包装，
    # 同源生成保证两份文件永不漂移。
    print(f"written: ui/sample_plan.json ({len(text)} bytes), ui/sample_plan.js")
    print(f"params: --tendency {args.tendency} --scenario {args.scenario} --nights {args.nights}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
