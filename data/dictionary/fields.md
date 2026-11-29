# 字段表

> 约定：`类型` 用 Python/CSV 视角（datetime / int / float / str / categorical）。
> 标注 `❓待填` 的列需 B 核实；示例值来自本仓库真实数据抽样。

## summary_stats_per_participant.csv

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `participant` | str | 无 | `02d20bbd` | ❓待填 | 参与者 ID，与目录名一致 |
| `file` | str | 无 | `ScanWatch_HR.csv` | ❓待填 | 该行统计对应的源文件 |
| `num_days` | int | 天 | ❓待填 | ❓待填 | 覆盖天数 |
| `avg_records_per_day` | float | 条/天 | ❓待填 | ❓待填 | 日均记录数 |
| `earliest_date` | datetime | 无 | ❓待填 | ❓待填 | 最早记录日期 |
| `latest_date` | datetime | 无 | ❓待填 | ❓待填 | 最晚记录日期 |
| `total_records` | int | 条 | ❓待填 | ❓待填 | 总记录数 |

## ScanWatch_HR.csv

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `HR Timestamp` | datetime | 无 | `2025-02-16 22:08:24+00:00` | ❓待填 | UTC；10 min 采样，文件多为倒序 |
| `Heart Rate` | float | ❓待填（次/分？） | `72.0` | ❓待填 | 心率 |

## ScanWatch_Steps.csv

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Steps Timestamp` | datetime | 无 | `2025-01-24 09:00:00+00:00` | ❓待填 | UTC；1 h 采样，文件多为倒序 |
| `Steps` | float | 步 | `56.0` | ❓待填 | 步数 |

## Sleep_state.csv

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Start time` | datetime | 无 | `2025-02-19 07:29:00+00:00` | ❓待填 | UTC；1 min epoch |
| `End time` | datetime | 无 | `2025-02-19 07:30:00+00:00` | ❓待填 | 该 epoch 结束时刻 |
| `Sleep state` | categorical | 无 | `wakeup` / `REM` / `light` / `deep` | ❓待填 | 读取器映射为 `0/1/2/3`（见 `readers.SLEEP_STATE_MAP`） |

## Sleep_physio.csv

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Heart Rate` | float | ❓待填（次/分？） | `60.0` | ❓待填 | 心率 |
| `Timestamp` | datetime | 无 | `2025-01-29 07:11:00+00:00` | ❓待填 | UTC；逐分钟 |
| `Respiration Rate` | float | ❓待填（次/分？） | `15.0` | ❓待填 | 呼吸率 |
| `Snoring` | float | ❓待填 | `0.0` | ❓待填 | 鼾声指标 |
| `SDNN_1` | float | ❓待填（ms？） | `53.0` | ❓待填 | 心率变异性 SDNN |

## 待 B 核实清单

- [ ] 所有 `单位` 与 `语义` 列
- [ ] `Snoring` 的取值区间与量纲（抽样见 `0.0`）
- [ ] `SDNN_1` 的物理意义与单位（抽样见 `0.0` 与 `228.0` 并存，可能有 0 值异常/缺失）
- [ ] `Sleep state` 四类的睡眠医学定义（wakeup / REM / light / deep）
- [ ] `summary_stats_per_participant.csv` 各统计字段的口径
