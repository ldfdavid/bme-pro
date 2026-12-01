"""公开数据集读取器（RESILIENT / Sleepmat + ScanWatch）。

真实 schema（来自本项目 data/Sleepmat_Watch_Data/<pid>/）：

    ScanWatch_HR.csv      HR Timestamp, Heart Rate            10 min，倒序
    ScanWatch_Steps.csv   Steps Timestamp, Steps              1 h，倒序
    Sleep_state.csv       Start time, End time, Sleep state  1 min epoch
    Sleep_physio.csv      Heart Rate, Timestamp, Respiration Rate, Snoring, SDNN_1

注意两点
--------
1. 原始时间戳是 **UTC**，家庭作息要按本地时区解释，否则相位会整体平移。
2. 原始文件多为倒序，读入后必须按时间正序排。

本模块依赖 pandas，为可选依赖；核心算法不依赖它。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SLEEP_STATE_MAP = {"wakeup": 0, "REM": 1, "light": 2, "deep": 3}


@dataclass
class Participant:
    pid: str
    root: Path

    def hr(self, tz: str | None = None):
        import pandas as pd

        df = pd.read_csv(self.root / "ScanWatch_HR.csv")
        df["HR Timestamp"] = pd.to_datetime(df["HR Timestamp"], utc=True)
        if tz:
            df["HR Timestamp"] = df["HR Timestamp"].dt.tz_convert(tz)
        return df.sort_values("HR Timestamp").reset_index(drop=True)

    def steps(self, tz: str | None = None):
        import pandas as pd

        df = pd.read_csv(self.root / "ScanWatch_Steps.csv")
        df["Steps Timestamp"] = pd.to_datetime(df["Steps Timestamp"], utc=True)
        if tz:
            df["Steps Timestamp"] = df["Steps Timestamp"].dt.tz_convert(tz)
        return df.sort_values("Steps Timestamp").reset_index(drop=True)

    def sleep_state(self, tz: str | None = None):
        import pandas as pd

        df = pd.read_csv(self.root / "Sleep_state.csv")
        for col in ("Start time", "End time"):
            df[col] = pd.to_datetime(df[col], utc=True)
            if tz:
                df[col] = df[col].dt.tz_convert(tz)
        df["state_value"] = df["Sleep state"].map(SLEEP_STATE_MAP)
        return df.sort_values("Start time").reset_index(drop=True)

    def physio(self, tz: str | None = None):
        import pandas as pd

        df = pd.read_csv(self.root / "Sleep_physio.csv")
        df["Timestamp"] = pd.to_datetime(df["Timestamp"], utc=True)
        if tz:
            df["Timestamp"] = df["Timestamp"].dt.tz_convert(tz)
        return df.sort_values("Timestamp").reset_index(drop=True)

    def nights(self, tz: str | None = None):
        """把 epoch 级睡眠分期聚合成逐夜睡眠结构。

        主段定义：单次在床（wakeup 段之前）时长 ≥ 2 h。小睡是否并入夜间段
        由 ``min_main_hours`` 与后续规则决定——这条规则必须先写死，
        否则「睡眠中点」本身不可比（汇报 5.1 节）。
        """
        import pandas as pd

        df = self.sleep_state(tz=tz)
        if df.empty:
            return pd.DataFrame()

        asleep = df[df["state_value"].between(1, 3)]
        # 相邻睡眠段间隔 > 60 min 视为断开
        gaps = asleep["Start time"].diff().dt.total_seconds().fillna(1e9) > 3600
        asleep = asleep.assign(block=gaps.cumsum())
        # 为什么断开容差取 60 min：睡眠垫把短觉醒也标为 wakeup，
        # 60 min 容差避免把「夜间起夜」拆成两次睡眠；
        # fillna(1e9) 让第一条记录必然开新段，不依赖 diff 的 NaN 语义。

        recs = []
        for block, g in asleep.groupby("block"):
            start = g["Start time"].min()
            end = g["End time"].max()
            dur = (end - start).total_seconds() / 3600.0
            if dur < 2.0:
                continue
            eff = (g["End time"] - g["Start time"]).dt.total_seconds().sum() / (
                (end - start).total_seconds()
            )
            # 为什么只保留 ≥ 2 h 的段：小睡/打盹的「中点」与主睡眠中点
            # 不是同一个节律对象；这条规则必须写死，否则不同人算出的
            # 睡眠中点不可比（汇报 5.1 节的明确要求）。
            recs.append(
                {
                    "start": start,
                    "end": end,
                    "duration_h": dur,
                    "midpoint_clock_h": (start.hour + start.minute / 60 + dur / 2) % 24,
                    "sleep_efficiency": eff,
                }
            )
        return pd.DataFrame(recs)
        # 为什么中点用钟点（mod 24）而不是绝对时刻：相位锚点统一在
        # 「钟点」坐标系里比较与融合，绝对时刻会让跨天比较失去意义。


def discover(data_root: str | Path) -> list[Participant]:
    """扫描 ``Sleepmat_Watch_Data/<pid>/`` 结构。"""
    root = Path(data_root)
    out: list[Participant] = []
    for d in sorted(root.glob("*")):
        if d.is_dir() and (d / "Sleep_state.csv").exists():
            out.append(Participant(pid=d.name, root=d))
    return out
    # 为什么用 Sleep_state.csv 的存在性来判目录：它是每个参与者必有的
    # 主文件；其余文件缺失时可以逐参与者降级，但主文件缺失说明
    # 这个目录根本不是数据目录。
