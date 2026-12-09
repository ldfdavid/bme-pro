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

73 行（参与者）× 231 列，逐项全列如下。类型与取值范围来自 73 人实测（2026-12-01）；
官方逐项定义见 `Resilient_metadata/Demographics_dictionary.csv`（Zenodo 10.5281/zenodo.16755408，
未随本地数据包提供，语义以实测归纳、以官方定义为准）。

### 人口学（5 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `user_id` | str | 无 | 73 个唯一 UID | 无缺失 |
| `Sex` | categorical | 无 | `Female` / `Male` | 缺 1 |
| `Age group` | categorical | 无 | `[72, 75]` / `[76, 87]` / `[88, 99]`（区间标签） | 缺 3 |
| `Essential hypertension` | bool | 无 | `FALSE` / `TRUE` | 缺 18 |
| `Osteoarthritis` | bool | 无 | `FALSE` / `TRUE` | 缺 18 |

### PHQ-9（12 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `phq_date` | str | 无 | `DD/MM/YYYY`（52 个不同日期） | 无缺失 |
| `phq1–phq9（9 列）` | int | 分 | 0–3 | 缺 0–1 |
| `phq_extraq` | int | 分 | 1–4 | 缺 1 |
| `phq_total` | int | 分 | 0–25 | 无缺失 |

### GAD-7（10 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `gad_date` | str | 无 | `DD/MM/YYYY`（51 个不同日期） | 缺 1 |
| `gad1–gad7（7 列）` | int | 分 | 0–3 | 缺 0–2 |
| `gad_7_additional_question` | int | 分 | 1–3 | 缺 2 |
| `gad_total` | int | 分 | 0–20 | 无缺失 |

### GDS-15（17 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `gds_date` | str | 无 | `DD/MM/YYYY`（52 个不同日期） | 无缺失 |
| `gds1–gds15（15 列）` | int | 分 | 0–1 | 缺 0–1 |
| `gds_total` | int | 分 | 0–13 | 无缺失 |

### ACE-III 基线（96 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `ace_date` | str | 无 | `DD/MM/YYYY`（52 个不同日期） | 缺 17 |
| `ace1a–ace1e（5 列）` | int | 分 | 0–1 | 缺 17–18 |
| `ace2a–ace2c（3 列）` | int | 分 | 1–1 | 缺 17 |
| `ace2d` | int | 分 | 0–1 | 缺 17 |
| `ace2e` | int | 分 | 1–1 | 缺 17 |
| `ace3a–ace3c（3 列）` | int | 分 | 0–1 | 缺 17–18 |
| `ace3d` | int | 分 | 1–3 | 缺 19 |
| `ace4` | int | 分 | 0–5 | 缺 17 |
| `ace5a–ace5c（3 列）` | int | 分 | 0–1 | 缺 17 |
| `ace6、ace7` | int | 分 | 0–7 | 缺 17 |
| `ace8a–ace9d（11 列）` | int | 分 | 0–1 | 缺 17–18 |
| `ace10a` | int | 分 | 0.1–0.1 | 缺 21 |
| `ace10b、ace10c` | int | 分 | 1–1 | 缺 17 |
| `ace10d` | int | 分 | 0–1 | 缺 18 |
| `ace11` | int | 分 | 0–2 | 缺 19 |
| `ace12` | int | 分 | 1–2 | 缺 19 |
| `ace13、ace14` | int | 分 | 0–1 | 缺 18 |
| `ace15a–ace15c（3 列）` | int | 分 | 1–1 | 缺 17 |
| `ace15d` | int | 分 | 0–1 | 缺 18 |
| `ace15e、ace15f` | int | 分 | 1–1 | 缺 17 |
| `ace15g、ace15h` | int | 分 | 0–1 | 缺 17 |
| `ace15i–ace15k（3 列）` | int | 分 | 1–1 | 缺 17–18 |
| `ace15l` | int | 分 | 0–1 | 缺 17 |
| `ace16a` | int | 分 | 1–1 | 缺 18 |
| `ace16b` | int | 分 | 0–1 | 缺 17 |
| `ace16c` | int | 分 | 1–1 | 缺 17 |
| `ace16d–ace18（3 列）` | int | 分 | 0–1 | 缺 17–18 |
| `ace19` | int | 分 | 0–2 | 缺 17 |
| `ace20` | int | 分 | 0–5 | 缺 17 |
| `ace21a–ace21d（4 列）` | int | 分 | 0–1 | 缺 17–18 |
| `ace22a–ace22d（4 列）` | int | 分 | 1–1 | 缺 17 |
| `ace23a–ace24j（17 列）` | int | 分 | 0–1 | 缺 19–48 |
| `ace_total` | int | 分 | 57–95 | 缺 17 |
| `ace_attention_subscale` | int | 分 | 10–18 | 缺 17 |
| `ace_memory_subscale` | int | 分 | 11–26 | 缺 17 |
| `ace_fluency_subscale` | int | 分 | 1–14 | 缺 17 |
| `ace_language_subscale` | int | 分 | 19–26 | 缺 17 |
| `ace_visuospatial_subscale` | int | 分 | 9–16 | 缺 17 |
| `attention_subscale` | int | 分 | 10–18（与 `ace_attention_subscale` 逐人相等，冗余列） | 缺 17 |
| `memory_subscale` | int | 分 | 11–26（与 `ace_memory_subscale` 逐人相等，冗余列） | 缺 17 |
| `fluency_subscale` | int | 分 | 1–14（与 `ace_fluency_subscale` 逐人相等，冗余列） | 缺 17 |
| `language_subscale` | int | 分 | 19–26（与 `ace_language_subscale` 逐人相等，冗余列） | 缺 17 |
| `visuospatial_subscale` | int | 分 | 9–16（与 `ace_visuospatial_subscale` 逐人相等，冗余列） | 缺 17 |

### ACE-III 6 个月随访（91 列）

| 字段 | 类型 | 单位 | 取值（73 人实测） | 缺失 |
|---|---|---|---|---|
| `ace_date_6months` | datetime | 无 | `YYYY-MM-DD`（真日期格；基线为 `DD/MM/YYYY` 文本，两处格式不一致） | 缺 25 |
| `ace1a_6months–ace2a_6months（6 列）` | int | 分 | 0–1 | 缺 25 |
| `ace2b_6months` | int | 分 | 1–1 | 缺 25 |
| `ace2c_6months` | int | 分 | 0–1 | 缺 25 |
| `ace2d_6months–ace3a_6months（3 列）` | int | 分 | 1–1 | 缺 25 |
| `ace3b_6months` | int | 分 | 0–1 | 缺 25 |
| `ace3c_6months` | int | 分 | 1–1 | 缺 25 |
| `ace3d_6months` | mixed | 分 | 数值 1–3，另有 1 行文本 `93,89,79,72,65`（数据录入异常） | 缺 25 |
| `ace4_6months` | int | 分 | 1–5 | 缺 25 |
| `ace5a_6months–ace5c_6months（3 列）` | int | 分 | 0–1 | 缺 25 |
| `ace6_6months` | int | 分 | 1–7 | 缺 25 |
| `ace7_6months` | int | 分 | 2–7 | 缺 25 |
| `ace8a_6months、ace8b_6months` | int | 分 | 1–1 | 缺 25 |
| `ace8c_6months–ace9d_6months（9 列）` | int | 分 | 0–1 | 缺 25 |
| `ace10a_6months` | int | 分 | 0.1–0.1 | 缺 27 |
| `ace10b_6months` | int | 分 | 1–1 | 缺 25 |
| `ace10c_6months、ace10d_6months` | int | 分 | 0–1 | 缺 25 |
| `ace11_6months、ace12_6months` | int | 分 | 0–2 | 缺 25–26 |
| `ace13_6months、ace14_6months` | int | 分 | 0–1 | 缺 26–27 |
| `ace15a_6months–ace15f_6months（6 列）` | int | 分 | 1–1 | 缺 25 |
| `ace15g_6months–ace15i_6months（3 列）` | int | 分 | 0–1 | 缺 25 |
| `ace15j_6months` | int | 分 | 1–1 | 缺 25 |
| `ace15k_6months、ace15l_6months` | int | 分 | 0–1 | 缺 25–26 |
| `ace16a_6months` | int | 分 | 1–1 | 缺 25 |
| `ace16b_6months` | int | 分 | 0–1 | 缺 25 |
| `ace16c_6months` | int | 分 | 1–1 | 缺 25 |
| `ace16d_6months–ace18_6months（3 列）` | int | 分 | 0–1 | 缺 25 |
| `ace19_6months` | int | 分 | 0–2 | 缺 25 |
| `ace20_6months` | int | 分 | 0–5 | 缺 25 |
| `ace21a_6months–ace21d_6months（4 列）` | int | 分 | 0–1 | 缺 25 |
| `ace22a_6months–ace22d_6months（4 列）` | int | 分 | 1–1 | 缺 27 |
| `ace23a_6months–ace24j_6months（17 列）` | int | 分 | 0–1 | 缺 25–62 |
| `ace_total_6months` | int | 分 | 60–98 | 缺 25 |
| `attention_subscale_6months` | int | 分 | 12–18 | 缺 25 |
| `memory_subscale_6months` | int | 分 | 12–26 | 缺 25 |
| `fluency_subscale_6months` | int | 分 | 4–14 | 缺 25 |
| `language_subscale_6months` | int | 分 | 15–26 | 缺 25 |
| `visuospatial_subscale_6months` | int | 分 | 8–16 | 缺 25 |

## 数据侧观察（官方定义与实发数据的出入）

- **`Snoring` 不能当连续秒数用**：官方定义为「总打鼾时长（秒）」，但 73 人全量只出现 `0.0` 和 `100.0`
  两个值（零值 93.7%）。说明发版数据把它二值化/封顶成了 0/100，不能直接换算成时长。
  下游只应作「有/无鼾声」指示；若要用时长，先向数据方确认。
- **`SDNN_1` 的 0 值**：6.3% 为零，无法区分「真实 0」与「未检测/缺失」。按感知层纪律不做样本级剔除，
  缺失处理留给决策层（见 `docs/20-layers/sensing/README.md`）。
- **`ScanWatch_HR.Heart Rate` 的 9 bpm**：生理上不可能，属伪迹；下游需做生理范围过滤，
  或交给清洗层处理。

- **`ace10a` / `ace10a_6months` 全列恒为 0.1**：与 ACE-III 其余 0/1 计分项不一致，疑似录入错误；
  下游若按 0/1 使用需先与数据方确认。
- **`ace3d_6months` 有一行文本 `93,89,79,72,65`**：其余 72 行是数值 1–3，该行疑为录入错误。
- **Demographics 日期格式不一致**：基线 `ace_date` 是 `DD/MM/YYYY` 文本，随访 `ace_date_6months`
  是真日期格（`YYYY-MM-DD`）；读取时需分别解析，不能走同一套日期逻辑。
- **5 个裸名子量表列是冗余列**：`attention_subscale` 等 5 列与 `ace_*_subscale` 逐人相等
  （56 人同时非空全部相等），下游只用 `ace_` 前缀列即可。
- **基线 `ace24a`–`ace24e` 缺 48、`ace24g`–`ace24j` 缺 31–37**：明显高于基线其余项目
  （缺 17–19），用这些项目做统计时先核对样本量。

## 生成与复核

```bash
uv run python scripts/probe_data_dictionary.py   # 全量 73 人字段分布 + summary_stats 口径核对 + Demographics 231 列逐项探查
```
