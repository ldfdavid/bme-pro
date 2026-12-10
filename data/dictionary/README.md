# 数据字典（Data Dictionary）

本目录（字段字典）入库；原始数据不入库；仓库只含读取器、字典与按 outputs
纪律入库的伪名派生汇总。字段定义见 [`fields.md`](fields.md)。

## 状态

**设备字段已核实**（2026-11-30）：单位与语义取自 RESILIENT 官方字典
（`Resilient_metadata/Sleepmat_Watch_dictionary.csv`、`Demographics_dictionary.csv`，
Zenodo 10.5281/zenodo.16755408）；取值范围与 `summary_stats` 口径由
`scripts/probe_data_dictionary.py` 对 73 名参与者全量核对。与官方定义不符的实发数据
（`Snoring` 二值化、`SDNN_1` 零值、心率伪迹）单列在 `fields.md`「数据侧观察」。

**Demographics 逐项已补全**（2026-12-01）：231 列全部逐项列出（含 ACE-III 基线与
6 个月随访），类型/取值范围/缺失来自 73 人实测；`ace10a` 恒为 0.1、`ace3d_6months`
文本行、日期格式不一致、5 个冗余子量表列等实发数据异常同样单列在「数据侧观察」。

## 数据来源与样本筛选

数据来自公开的 RESILIENT 数据集（Céspedes Gómez 2025，Scientific Data 12:1675；
DOI 10.5281/zenodo.16755408）。样本是数据集作者招募的 **Pilot High-risk 试点高风险队列**，
**不是本项目筛选的**。

### 纳入标准

- 年龄 ≥ 65 岁；
- 至少确诊两种会增加痴呆风险的长期疾病（含但不限于糖尿病、精神健康障碍、关节炎、
  慢性肾病、心脏病/心衰、高血压、肝病、卒中）；
- 带或不带研究伙伴（study partner）均可。

### 排除标准

- 精神状态不稳定：严重抑郁、严重精神病、激越、焦虑；
- 严重感觉障碍；
- 基线时正在接受临终关怀治疗（预期寿命 < 6 个月，或已进入生命最后一年）；
- 缺乏知情同意能力。

### 关键事实

- 最终资格由主要研究者（PI）逐例审查确定，非满足纳入排除即自动入组；
- 73 人为最终入组并贡献完整监测数据的试点队列人数；认知状态以 ACE-III 刻画，
  **无临床痴呆诊断**（「高风险但尚未痴呆」，与本项目 AD 早期干预的目标人群一致）；
- 伦理批准：London-Surrey Borders REC + HRA，IRAS 321104；研究预注册 ISRCTN79056971。

### 为什么用这个数据集

选用 RESILIENT 的原因与代价已记于
[`docs/15-products/selection.md`](../../docs/15-products/selection.md)（派生量 vs 原始数据的取舍）
与 [`docs/30-validation/README.md`](../../docs/30-validation/README.md)（验证条件），此处不重复；
本字典只负责「字段长什么样、从哪来」。

## 覆盖范围

| 文件 | 来源 | 说明 |
|---|---|---|
| `summary_stats_per_participant.csv` | 汇总表（data 根目录） | 每参与者每条记录的统计 |
| `Sleepmat_Watch_Data/<pid>/ScanWatch_HR.csv` | ScanWatch 腕表 | 心率，10 min 采样 |
| `Sleepmat_Watch_Data/<pid>/ScanWatch_Steps.csv` | ScanWatch 腕表 | 步数，1 h 采样 |
| `Sleepmat_Watch_Data/<pid>/Sleep_state.csv` | Sleepmat 床垫 | 睡眠分期，1 min epoch |
| `Sleepmat_Watch_Data/<pid>/Sleep_physio.csv` | Sleepmat 床垫 | 逐分钟生理量 |
| `Demographics.xlsx` | 官方 `Demographics.csv` | 人口学 + PHQ-9/GAD-7/GDS-15/ACE-III（含 6 个月随访），73×231，逐项见 `fields.md` |

## 维护规则

1. 单位与语义以官方字典为准；与实发数据不符时，在 `fields.md`「数据侧观察」记录出入，不静默改单位。
2. 改字段口径必须同时更新本文件与 `fields.md`，并跑 `scripts/probe_data_dictionary.py` 复核范围。
3. 时间戳字段统一注明「UTC，读取器负责转本地时区」。
