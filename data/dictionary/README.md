# 数据字典（Data Dictionary）

本目录入库、原始数据不入库。字段定义见 [`fields.md`](fields.md)。

## 状态

**骨架阶段**：字段名、示例值、读取器观测到的取值范围已从本仓库 `data/Sleepmat_Watch_Data/`
抽样填入；**单位、语义、来源待 B（数据处理）核实补充**，标 `❓待填` 的列是给 B 的活。

## 覆盖范围

| 文件 | 来源 | 说明 |
|---|---|---|
| `summary_stats_per_participant.csv` | 汇总表（data 根目录） | 每参与者每条记录的统计 |
| `Sleepmat_Watch_Data/<pid>/ScanWatch_HR.csv` | ScanWatch 腕表 | 心率，10 min 采样 |
| `Sleepmat_Watch_Data/<pid>/ScanWatch_Steps.csv` | ScanWatch 腕表 | 步数，1 h 采样 |
| `Sleepmat_Watch_Data/<pid>/Sleep_state.csv` | Sleepmat 床垫 | 睡眠分期，1 min epoch |
| `Sleepmat_Watch_Data/<pid>/Sleep_physio.csv` | Sleepmat 床垫 | 逐分钟生理量 |

## 填写规则（给 B）

1. `单位` 写真实物理单位；无单位写「无量纲」。
2. `语义` 一句话说清这个字段是什么、怎么来的。
3. `来源` 写 RESILIENT 数据集说明里对应的定义；查不到就写「待核实」。
4. 时间戳字段统一注明「UTC，读取器负责转本地时区」。
