"""把一次方案导出给 UI。

产出两个文件：

    ui/sample_plan.json   标准 JSON（供后续接 API 或用别的工具读）
    ui/sample_plan.js     window.__PLAN__ = {...}（供 file:// 直接双击打开）

直接 fetch 本地 JSON 在 file:// 协议下会被浏览器拦截，所以额外写一份 JS。

用法::

    python scripts/export_ui.py --nights 7 --offset 1.2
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
    ap.add_argument("--scenario", default="delayed")
    ap.add_argument("--tendency", choices=("auto", "early", "typical", "late"), default="auto")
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
