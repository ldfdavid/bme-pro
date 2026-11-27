"""数据读写：RESILIENT 及同类设备派生量表的规范化。

RESILIENT（Zenodo, CC BY）提供 5 张时序表，本模块只处理其中三张的公共形态：

- ``ScanWatch Steps``：小时级步数（活动通道主输入）
- ``ScanWatch HeartRate``：约 10 min 一次心率（自主神经通道）
- ``Sleep States``：事件级睡眠分期（只作代理真值，不进模型）

设计原则：**不假设列名**。真实导出文件的列名随版本变化（``timestamp`` /
``datetime`` / ``date``），因此用显式参数传入列名，读入后统一成
``timestamp`` / ``activity`` / ``hr`` / ``sleep`` 四列的规范表。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

#: 规范列名
CANONICAL_COLUMNS = ("timestamp", "activity", "hr", "sleep")


def _to_datetime(series: pd.Series) -> pd.Series:
    ts = pd.to_datetime(series, errors="coerce", utc=True)
    return ts.dt.tz_convert(None)


def load_timeseries(
    path: str,
    timestamp_col: str = "timestamp",
    value_col: str = "value",
    name: str = "activity",
) -> pd.DataFrame:
    """读取单通道 CSV，返回 ``timestamp`` + ``name`` 两列，按时间排序。"""
    df = pd.read_csv(path)
    if timestamp_col not in df.columns:
        raise KeyError(f"{path} 缺少时间列 {timestamp_col!r}，现有列：{list(df.columns)}")
    if value_col not in df.columns:
        raise KeyError(f"{path} 缺少数值列 {value_col!r}，现有列：{list(df.columns)}")

    out = pd.DataFrame({"timestamp": _to_datetime(df[timestamp_col]), name: pd.to_numeric(df[value_col], errors="coerce")})
    return out.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)


def merge_channels(
    activity: pd.DataFrame,
    heart_rate: pd.DataFrame | None = None,
    tolerance: str = "30min",
) -> pd.DataFrame:
    """把活动与心率按时间戳对齐（最近邻 + 容差），睡眠表按需合并。"""
    base = activity.rename(columns={c: c for c in activity.columns}).copy()
    if heart_rate is not None:
        base = pd.merge_asof(
            base.sort_values("timestamp"),
            heart_rate.sort_values("timestamp"),
            on="timestamp",
            direction="nearest",
            tolerance=pd.Timedelta(tolerance),
        )
    return base.reset_index(drop=True)


def to_grid(df: pd.DataFrame, freq: str = "1h", columns=("activity", "hr")) -> pd.DataFrame:
    """把不规则时间序列重采样到等间隔网格（默认 1 h），缺失保持 NaN。

    与 ``resample().mean()`` 的区别：本函数不填补、不做插值，缺失即 NaN，
    以便下游显式计算缺失率。
    """
    s = df.set_index("timestamp").sort_index()
    out = s[list(columns)].resample(freq).mean()
    out["gap"] = s["timestamp"].resample(freq).count() == 0
    return out.reset_index()


def detect_gaps(df: pd.DataFrame, expected: str = "1h", factor: float = 1.5) -> pd.DataFrame:
    """标记长于 ``factor × expected`` 的时间间隔，用于解释缺失来源。"""
    ts = pd.to_datetime(df["timestamp"]).sort_values()
    delta = ts.diff().dt.total_seconds() / 3600.0
    threshold = float(pd.Timedelta(expected).total_seconds() / 3600.0) * factor
    gaps = pd.DataFrame({"start": ts.shift(1), "end": ts, "hours": delta})
    return gaps[gaps["hours"] > threshold].reset_index(drop=True)


def summarize_missing(df: pd.DataFrame, columns=("activity", "hr")) -> dict:
    """返回各通道缺失率与最大连续缺失长度（以行计）。"""
    summary = {}
    for col in columns:
        if col not in df:
            continue
        miss = ~np.isfinite(pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float))
        # 最长连续缺失
        longest = cur = 0
        for flag in miss:
            cur = cur + 1 if flag else 0
            longest = max(longest, cur)
        summary[col] = {"missing_rate": float(miss.mean()), "longest_run": int(longest)}
    return summary
