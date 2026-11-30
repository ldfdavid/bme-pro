#!/usr/bin/env python
"""数据字典探查：对 RESILIENT 全量参与者做字段分布统计。

只读 ``data/Sleepmat_Watch_Data/`` 与 ``data/summary_stats_per_participant.csv``，
不修改任何原始数据。输出用于 ``data/dictionary/fields.md`` 的「示例/备注」列，
并核对 ``summary_stats`` 各列口径。

用法（在仓库根目录执行）：

    uv run python scripts/probe_data_dictionary.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "Sleepmat_Watch_Data"


def num_summary(s: pd.Series) -> str:
    """一个数值列的分布摘要。"""
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return "（空）"
    zero = float((s == 0).mean())
    return (
        f"min={s.min():g} / 中位={s.median():g} / max={s.max():g} / "
        f"nunique={s.nunique()} / 零值={zero:.1%}"
    )


def probe_devices(dirs: list[Path]) -> dict[str, list[pd.Series]]:
    """把各参与者的同名字段合并到桶里，便于全量统计。"""
    buckets: dict[str, list[pd.Series]] = {}
    spec = [
        ("ScanWatch_HR.csv", ["Heart Rate"]),
        ("ScanWatch_Steps.csv", ["Steps"]),
        ("Sleep_physio.csv", ["Heart Rate", "Respiration Rate", "Snoring", "SDNN_1"]),
    ]
    for d in dirs:
        for fname, cols in spec:
            p = d / fname
            if not p.exists():
                continue
            df = pd.read_csv(p)
            for c in cols:
                if c in df.columns:
                    buckets.setdefault(f"{fname}.{c}", []).append(df[c])
    return buckets


def probe_sleep_state(dirs: list[Path]) -> pd.Series | None:
    parts: list[pd.Series] = []
    for d in dirs:
        p = d / "Sleep_state.csv"
        if p.exists():
            parts.append(pd.read_csv(p)["Sleep state"])
    return pd.concat(parts, ignore_index=True) if parts else None


def verify_summary_stats() -> None:
    path = ROOT / "data" / "summary_stats_per_participant.csv"
    if not path.exists():
        print("summary_stats_per_participant.csv 缺失，跳过口径核对")
        return
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["e"] = pd.to_datetime(df["earliest_date"], errors="coerce")
    df["l"] = pd.to_datetime(df["latest_date"], errors="coerce")
    df["span"] = (df["l"] - df["e"]).dt.days + 1
    hit = float((df["num_days"] == df["span"]).mean())
    calc = df["total_records"] / df["num_days"]
    max_dev = float((calc - df["avg_records_per_day"]).abs().max())
    print("\n## summary_stats 口径核对")
    print(f"- 行数：{len(df)}；文件类型：{', '.join(sorted(df['file'].unique()))}")
    print(f"- num_days == (latest - earliest).days + 1 的比例：{hit:.1%}")
    print(f"- avg_records_per_day vs total_records / num_days 最大绝对偏差：{max_dev:.3f}")


def main() -> int:
    if not DATA.exists():
        print(f"数据目录不存在：{DATA}", file=sys.stderr)
        return 1
    dirs = sorted(p for p in DATA.iterdir() if p.is_dir())
    print(f"# RESILIENT 数据字典探查")
    print(f"参与者目录数：{len(dirs)}")

    print("\n## 设备字段（全量合并）")
    for key, series in probe_devices(dirs).items():
        print(f"- {key}: {num_summary(pd.concat(series, ignore_index=True))}")

    states = probe_sleep_state(dirs)
    if states is not None:
        print("\n## Sleep state 全量频次")
        for k, v in states.value_counts(dropna=False).items():
            print(f"- {k}: {v}")

    verify_summary_stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
