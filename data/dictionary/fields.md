# 字段表

> 约定：`类型` 用 Python/CSV 视角（datetime / int / float / str / categorical）。
> 单位与语义取自 RESILIENT 官方字典（`Resilient_metadata/Sleepmat_Watch_dictionary.csv`，
> Zenodo 10.5281/zenodo.16755408）；取值范围来自 `scripts/probe_data_dictionary.py`
> 对 **73 名参与者**的全量统计（2026-11-30）。`❓待填` 已清空，剩余不确定项在「数据侧观察」里单列。

## summary_stats_per_participant.csv

共 292 行 = 73 人 × 4 个文件类型。

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `participant` | str | 无 | `02d20bbd` | 参与者 UID | 与目录名一致 |
| `file` | str | 无 | `ScanWatch_HR.csv` | 该行统计对应的源文件 | 4 类：HR / Steps / Sleep_state / Sleep_physio |
| `num_days` | int | 天 | `133` | **有记录的 UTC 日期数** | 不是「日历跨度+1」；仅 46.6% 等于跨度+1 |
| `avg_records_per_day` | float | 条/天 | `123.35` | `total_records / num_days` | 实算最大偏差 0.005（仅舍入） |
| `earliest_date` | str | 无 | `2024/10/8` | 最早记录日期 | `YYYY/M/D`，由时间戳推出 |
| `latest_date` | str | 无 | `2025/2/23` | 最晚记录日期 | `YYYY/M/D` |
| `total_records` | int | 条 | `16405` | 该文件总行数 | 与 CSV 实际行数一致 |

## ScanWatch_HR.csv（腕表心率）

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `HR Timestamp` | datetime | 无 | `2025-02-16 22:08:24+00:00` | 心率记录时刻 | UTC；10 min 采样；文件多为倒序 |
| `Heart Rate` | float | 次/分（bpm） | `72.0` | 心率 | 全量 9–219；**9 bpm 为伪迹**，下游需按生理范围过滤 |

## ScanWatch_Steps.csv（腕表步数）

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Steps Timestamp` | datetime | 无 | `2025-01-24 09:00:00+00:00` | 步数记录时刻 | UTC；1 h 采样；文件多为倒序 |
| `Steps` | float | 步 | `56.0` | 每小时步数 | 全量 0–8529；零值 62.1%（多数小时无步数，属正常） |

## Sleep_state.csv（睡眠垫分期）

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Start time` | datetime | 无 | `2025-02-19 07:29:00+00:00` | 该睡眠阶段开始时刻 | UTC；1 min epoch |
| `End time` | datetime | 无 | `2025-02-19 07:30:00+00:00` | 该睡眠阶段结束时刻 | UTC |
| `Sleep state` | categorical | 无 | `wakeup` / `REM` / `light` / `deep` | 睡眠阶段 | 读取器映射为 `0/1/2/3`（`readers.SLEEP_STATE_MAP`）；全量频次 wakeup 473656 / light 408810 / deep 165885 / REM 83912 |

## Sleep_physio.csv（睡眠垫生理量）

| 字段 | 类型 | 单位 | 示例 | 语义 | 备注 |
|---|---|---|---|---|---|
| `Heart Rate` | float | 次/分（bpm） | `60.0` | 睡眠期心率 | 全量 37–121 |
| `Timestamp` | datetime | 无 | `2025-01-29 07:11:00+00:00` | 记录时刻 | UTC；逐分钟 |
| `Respiration Rate` | float | 次/分 | `15.0` | 呼吸率 | 全量 8–31 |
| `Snoring` | float | 秒 | `0.0` | 总打鼾时长 | 官方单位=秒；但全量只有 `0`/`100` 两个值（93.7% 为 0），见下方说明 |
| `SDNN_1` | float | 毫秒（ms） | `53.0` | 1 分钟 NN 间期标准差（HRV） | 全量 0–255；零值 6.3%，疑似缺失/未检测 |

## Demographics.xlsx（人口学与量表）

73 行（参与者）× 205 列。官方逐项定义见 `Resilient_metadata/Demographics_dictionary.csv`，
本表只列分组，不逐项复写。

| 分组 | 列 | 单位 | 语义 | 备注 |
|---|---|---|---|---|
| 人口学 | `user_id`、`Sex`、`Age group`、`Essential hypertension`、`Osteoarthritis` | 无 / 布尔 | UID、性别、年龄段、两种共病 | `Sex` = Female/Male；共病 = TRUE/FALSE |
| PHQ-9 | `phq1`–`phq9`、`phq_extraq`、`phq_total`、`phq_date` | 分 | 抑郁（9 项 + 困难题 + 总分） | 每项 0–3；日期 `DD/MM/YYYY` |
| GAD-7 | `gad1`–`gad7`、`gad_7_additional_question`、`gad_total`、`gad_date` | 分 | 焦虑（7 项 + 困难题 + 总分） | 每项 0–3 |
| GDS-15 | `gds1`–`gds15`、`gds15_total`、`gds_date` | 分 | 老年抑郁（15 项 + 总分） | 每项 Yes:0 / No:1 |
| ACE-III | `ace*`、`ace_total`、`ace_*_subscale`、`ace_date` | 分 | 认知（注意/记忆/流畅/语言/视空间 + 总分） | **基线 + 6 个月随访**；无临床痴呆诊断 |

## 数据侧观察（官方定义与实发数据的出入）

- **`Snoring` 不能当连续秒数用**：官方定义为「总打鼾时长（秒）」，但 73 人全量只出现 `0.0` 和 `100.0`
  两个值（零值 93.7%）。说明发版数据把它二值化/封顶成了 0/100，不能直接换算成时长。
  下游只应作「有/无鼾声」指示；若要用时长，先向数据方确认。
- **`SDNN_1` 的 0 值**：6.3% 为零，无法区分「真实 0」与「未检测/缺失」。按感知层纪律不做样本级剔除，
  缺失处理留给决策层（见 `docs/20-layers/sensing/README.md`）。
- **`ScanWatch_HR.Heart Rate` 的 9 bpm**：生理上不可能，属伪迹；下游需做生理范围过滤，
  或交给清洗层处理。

## 生成与复核

```bash
uv run python scripts/probe_data_dictionary.py   # 全量 73 人字段分布 + summary_stats 口径核对
```
