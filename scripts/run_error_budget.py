"""A5：误差预算 7×5 表复现脚本。

公式（唯一来源 `src/adlight/validation/error_budget.py`）：
    e(n) = sqrt(b² + (σ/√n)²),  σ = config.anchor.sigma_behavioral = 1.45 h
    loss(e) = 1 − exp(−e² / (2·σ_peak²)),  σ_peak = 2.0 h
产出 outputs/error_budget_7x5.csv（7 个偏倚 × 5 个夜数）。
用法：uv run python scripts/run_error_budget.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.config import DEFAULT_CONFIG  # noqa: E402
from adlight.validation import error_budget  # noqa: E402

BIAS = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 3.9)
NIGHTS = (1, 3, 7, 14, 30)
SIGMA = DEFAULT_CONFIG.anchor.sigma_behavioral


def main() -> int:
    rows = []
    for b in BIAS:
        row = {"bias_h": b}
        for n in NIGHTS:
            e = error_budget.tau_sigma(b, SIGMA, n)
            row[f"n{n}_loss_pct"] = round(100.0 * error_budget.amplitude_loss(e), 1)
            row[f"n{n}_error_h"] = round(e, 3)
        rows.append(row)
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    path = out / "error_budget_7x5.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"σ_night = {SIGMA} h（来自 config.anchor.sigma_behavioral）")
    print("b \\ n   " + "  ".join(f"{n:>6}夜" for n in NIGHTS))
    for r in rows:
        print(f"{r['bias_h']:>4.1f} h  " + "  ".join(f"{r[f'n{n}_loss_pct']:>7.1f}%" for n in NIGHTS))
    print(f"written: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
