"""交付前机械检查：相对链接、图片、⟨?⟩、代码块、关键数值断言。

用法：uv run python scripts/check_delivery.py
退出码 0 = 全部通过；1 = 有失败项（逐条打印）。
"""

from __future__ import annotations

import json
import re
import sys
import unittest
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
if total != 51:
    failures.append(f"config 参数总数 {total} ≠ 51（param-provenance.md 需同步）")

# 6 README 测试数声明 = 实际收集数（机械守卫 a）
collected = unittest.TestLoader().discover(
    start_dir=str(ROOT / "tests"), top_level_dir=str(ROOT / "tests")
).countTestCases()
readme = (ROOT / "README.md").read_text(encoding="utf-8")
counts = [int(x) for x in re.findall(r"(\d+)\s*项测试", readme)]
if not counts:
    failures.append("README 缺少「N 项测试」声明")
elif any(c != collected for c in counts):
    failures.append(f"README 测试数声明 {counts} ≠ 实际收集 {collected}")

# 7 禁用字符串（机械守卫 b）：全仓 md 禁止出现这些旧口径/旧峰位叙事，
#    命中即 fail，输出文件与行。
BANNED_MD = [
    "1.296",          # 旧置信界常数，已由 √(−8·ln 0.9) 取代
    "134 项",         # 旧测试数表述
    "D/(D+3)",        # 旧剂量模型
    "D50=3",          # 旧 d50 值（现 1.0 kEDI·h）
    "相对睡眠中点",    # 旧 PRC 峰位坐标系
    # 旧峰位叙事：带单位断言旧峰位值（新值 4.05 / 19.38 h）
    "3.7 h", "3.7h", "16.2 h", "16.2h", "17.5 h", "17.5h", "5.0 h", "5.0h",
]
for p in MD:
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        for bad in BANNED_MD:
            if bad in line:
                failures.append(
                    f"禁用字符串「{bad}」{p.relative_to(ROOT)}:{lineno}"
                )

# 8 real_stratify.csv 表头契约（机械守卫 c）
strat_csv = ROOT / "outputs" / "real_stratify.csv"
if strat_csv.exists():
    header = strat_csv.read_text(encoding="utf-8").splitlines()[0]
    cols = [c.strip() for c in header.split(",")]
    if "direction_spread_h" not in cols:
        failures.append("outputs/real_stratify.csv 表头缺少 direction_spread_h")
    if "direction_se_h" in cols:
        failures.append("outputs/real_stratify.csv 表头残留旧列 direction_se_h")

if failures:
    print("FAIL")
    for f in failures:
        print(" -", f)
    raise SystemExit(1)
print(f"PASS：{len(MD)} 个 markdown、链接/图片/⟨?⟩/代码块、样例自检、"
      f"参数计数 51、测试数声明 {collected}、禁用字符串与 real_stratify 表头全通过")
