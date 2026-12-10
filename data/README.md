# 数据

原始数据**不入库**；仓库只含读取器、字典与按 outputs 纪律入库的伪名派生汇总
（见 [`outputs/README.md`](../outputs/README.md)）。本目录只保留说明与数据字典。

## 结构

```
data/
├─ README.md                本文件
├─ Demographics.xlsx        人口学与量表（73×205，不入库）
├─ dictionary/             字段表与单位（入库）
└─ Sleepmat_Watch_Data/    原始 CSV（不入库）
   └─ <participant_id>/
      ├─ ScanWatch_HR.csv
      ├─ ScanWatch_Steps.csv
      ├─ Sleep_state.csv
      └─ Sleep_physio.csv
```

## 来源

RESILIENT 数据集：Céspedes Gómez N, Chen Y, Kouchaki S, et al.
*The RESILIENT dataset: multimodal monitoring of ageing-related comorbidities and cognitive decline.*
Scientific Data, 2025, 12(1): 1675. DOI: 10.5281/zenodo.16755408

- 73 名 ≥65 岁、至少合并两种增加痴呆风险慢性病的社区老年人
- 认知状态以 ACE-III 刻画，**无临床痴呆诊断**
- 均为设备侧派生量，不含原始加速度与脉搏波
- 字段的官方定义见数据集随附的 `Resilient_metadata/`（含 `Sleepmat_Watch_dictionary.csv`、
  `Demographics_dictionary.csv`）；本仓库 [`dictionary/fields.md`](dictionary/fields.md)
  是其摘要 + 实发数据核对

## 使用纪律

1. **不要 commit 原始数据**（`.gitignore` 已忽略 `data/**`）
2. 派生的中间结果若需要共享，放 `outputs/` 并写清生成脚本与日期
3. 任何进入论文的数字，都要能追溯到脚本 + 数据版本

## 读取

```python
from adlight.sensing import readers

for p in readers.discover("data/Sleepmat_Watch_Data"):
    nights = p.nights(tz="Europe/London")   # 家庭作息按本地时区
```

注意：原始时间戳是 **UTC**，且文件多为倒序，读取器已做排序与时区转换。
