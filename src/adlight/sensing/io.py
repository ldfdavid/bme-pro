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
    # 为什么 utc=True 再剥掉时区：RESILIENT 原始时间戳是 UTC（见 readers.py），
    # 统一成无时区的 UTC 时间戳作为规范列；本地时区换算由调用方显式传 tz
    # 完成，不在读入时悄悄做——时区错了相位整体平移，且很难事后发现。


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
    # 为什么列名错要立刻 raise 并列出「现有列」：这是最常踩的使用错误，
    # 早报比下游的 KeyError 可诊断得多。
    # 为什么数值列允许 NaN、时间列坏值必须丢：缺失率是质量分级的输入，
    # 数值缺失要保留给下游显式计算；而排序与对齐都依赖时间轴，坏时间戳
    # 会让整行错位，只能丢。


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
    # 为什么 merge_asof 最近邻 + 30 min 容差：活动与心率的采样率不同
    # （1 h vs ~10 min），时间戳不会恰好对齐；容差外的点不配对——
    # 宁可缺，也不把间隔过远的两个观测乱配成一对。


def to_grid(df: pd.DataFrame, freq: str = "1h", columns=("activity", "hr")) -> pd.DataFrame:
    """把不规则时间序列重采样到等间隔网格（默认 1 h），缺失保持 NaN。

    与 ``resample().mean()`` 的区别：本函数不填补、不做插值，缺失即 NaN，
    以便下游显式计算缺失率；``gap`` 列标记「该网格内源数据为零行」的空窗。
    """
    s = df.set_index("timestamp").sort_index()
    out = s[list(columns)].resample(freq).mean()
    out["gap"] = s.index.to_series().resample(freq).count() == 0
    return out.reset_index()
    # 为什么 gap 用 s.index 重采样计数而不是 s["timestamp"]：
    # set_index 之后 timestamp 已变成索引、不再是列（直接取列会
    # KeyError: 'timestamp'）；对索引本身 resample().count() 统计每窗的
    # 源数据行数，行数为 0 的窗即「源数据空窗」——mean() 对空窗给 NaN，
    # 两者互相印证，但只有行计数能区分「空窗」与「有行但值为 NaN」。
    # 为什么不填、不插值：缺失率是质量分级（λ）的直接输入，
    # 插值会凭空消灭缺失，下游 λ 就会给错误权重；缺失必须保持为 NaN，
    # 让缺失率与注入条件一一对应。


def detect_gaps(df: pd.DataFrame, expected: str = "1h", factor: float = 1.5) -> pd.DataFrame:
    """标记长于 ``factor × expected`` 的时间间隔，用于解释缺失来源。"""
    ts = pd.to_datetime(df["timestamp"]).sort_values()
    delta = ts.diff().dt.total_seconds() / 3600.0
    threshold = float(pd.Timedelta(expected).total_seconds() / 3600.0) * factor
    gaps = pd.DataFrame({"start": ts.shift(1), "end": ts, "hours": delta})
    return gaps[gaps["hours"] > threshold].reset_index(drop=True)
    # 为什么阈值取 1.5 倍期望间隔而不是恰好 1 倍：设备的写入间隔本身
    # 有抖动，恰好 1 倍间隔的间隙可能是正常抖动；1.5 倍只标记
    # 「明显长于预期」的间隙，减少把正常抖动误报成缺失段。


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
    # 为什么缺失率之外还要报最长连续缺失：同样是 30% 缺失率，
    # 连续 12 h 缺失代表整段脱戴、散点缺失只影响单点，两者风险完全不同；
    # 最长连续缺失是「脱戴风险」最直接的代理量。
