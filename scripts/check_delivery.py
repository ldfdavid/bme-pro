"""交付前机械检查：相对链接、图片、⟨?⟩、代码块、关键数值断言。

用法：uv run python scripts/check_delivery.py
退出码 0 = 全部通过；1 = 有失败项（逐条打印）。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD = [p for p in ROOT.rglob("*.md")
      if ".git" not in p.parts and ".venv" not in p.parts]
failures: list[str] = []

# 1 相对链接与图片引用
link_re = re.compile(r"!?\[[^\]]*\]\(([^)#]+)(?:#[^)]*)?\)")
for p in MD:
    text = p.read_text(encoding="utf-8")
    for target in link_re.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "data:")):
            continue
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]
        resolved = (p.parent / target).resolve()
        if not resolved.exists() and not (ROOT / target).exists():
            failures.append(f"悬空链接 {p.relative_to(ROOT)} -> {target}")

# 2 未核对标记
for p in MD:
    if "⟨?⟩" in p.read_text(encoding="utf-8"):
        failures.append(f"⟨?⟩ 残留 {p.relative_to(ROOT)}")

# 3 代码块配对
for p in MD:
    n = p.read_text(encoding="utf-8").count("```")
    if n % 2:
        failures.append(f"代码块未闭合 {p.relative_to(ROOT)}")

# 4 数据契约与数值断言
plan_path = ROOT / "ui" / "sample_plan.json"
if not plan_path.exists():
    failures.append("缺少 ui/sample_plan.json")
else:
    pl = json.loads(plan_path.read_text(encoding="utf-8"))["plan"]
    m = re.search(r"实际目标\s*([+-]?\d+\.\d+)\s*h", pl.get("reason", ""))
    if pl.get("give_light") and pl.get("target_shift") is not None:
        if not m or abs(float(m.group(1)) - pl["target_shift"]) > 1e-9:
            failures.append("样例 reason 内目标与 target_shift 不一致")
    if pl.get("dose_kedi_h") is not None and pl["dose_kedi_h"] > 1.5:
        failures.append("样例剂量超过 max_executable_dose 1.5")

for rel in ("outputs/prc_sensitivity.csv", "outputs/error_budget_7x5.csv",
            "outputs/real_cards/02d20bbd.json", "outputs/real_cards/031b4af5.json",
            "outputs/real_cards/0b918943.json", "figures/fig6_prc_sensitivity.png"):
    if not (ROOT / rel).exists():
        failures.append(f"缺少交付产物 {rel}")

# 5 参数计数
sys.path.insert(0, str(ROOT / "src"))
import dataclasses  # noqa: E402
from adlight.config import DEFAULT_CONFIG  # noqa: E402
total = sum(len(dataclasses.fields(getattr(DEFAULT_CONFIG, f.name)))
            for f in dataclasses.fields(DEFAULT_CONFIG)
            if dataclasses.is_dataclass(getattr(DEFAULT_CONFIG, f.name)))
if total != 42:
    failures.append(f"config 参数总数 {total} ≠ 42（param-provenance.md 需同步）")

if failures:
    print("FAIL")
    for f in failures:
        print(" -", f)
    raise SystemExit(1)
print(f"PASS：{len(MD)} 个 markdown、链接/图片/⟨?⟩/代码块、样例自检、参数计数 42 全通过")
