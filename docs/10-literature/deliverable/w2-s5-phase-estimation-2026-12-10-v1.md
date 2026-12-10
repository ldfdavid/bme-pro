# §5 相位估计：能测什么、测不了什么（D4，2026-12-10 v1）

> 十页文献第五节。口径与 `docs/30-validation/` 一致；本节 5 篇引用。

## 5.1 行为锚是代理，不是金标准

睡眠中点加 `(时长/2 − 2)` 的换算把行为作息映射到 CBTmin 钟点；
体动预测 DLMO 的 MAE 约 1.4 h[@mayer2025]，睡眠分期判读本身也只是
对行为/生理信号的规则化解释[@aasm2014]。这条链路给的是**代理相位**，
不是实验室 DLMO 或核心体温的金标准。

## 5.2 随机误差可收敛，系统偏倚不可收敛

```
e(n) = sqrt(b² + (σ/√n)²)     n → ∞ 时 e → b
```

多夜平均只压掉 σ/√n。本项目的 7×5 误差预算表
（`docs/30-validation/error-budget.md`，σ = 1.45 h、σ_peak = 2.0 h）显示：
b = 1.0 h 时到 30 夜仍有 **12.5%** 的峰顶幅度损失（渐近 11.75%）；
b ≥ 0.918 h（= √(−8·ln 0.9)）时 `nights_needed` 直接返回「无解」。
偏倚来自睡眠中点 → CBTmin 的固定换算、
睡眠垫效率标定、温度锚 Δ1/Δ2 未标定，加夜都消不掉。

## 5.3 行为锚与生理相位的偏倚不可测

要标定 b 必须有 DLMO 或核心体温这类外部时基[@cespedes2025]。
本期数据集只有设备侧派生量，没有金标准，所以 b 只能按分型给**上界**
（`config.confidence.bias_upper_by_phenotype`），不能标定成点估计。
`build_plan` 以可行偏倚区间 [−b̂, +b̂] 检查真实 τ 是否落入禁光区 / 无治疗窗 /
反向叶，落则弃权；`planner.bias_sensitivity`（b ∈ [−3, 3] h 扫描）是展示面板。
这是把不可测的偏倚变成可判断的门槛，不是把它算出来。

## 5.4 温度通道是第二族，但本期没有真实记录

远端/近端双点皮温的差分抵消环境漂移，并给出方向、增益两个自检[@saeed2017]；
行为族内部所有锚点共享同一个偏倚，只有跨族校验才构成可靠性证据。
ADR-0006 引它是为了补上第二个信号族，不是为了宣称精度已提高。

RESILIENT 数据没有温度列，温度链路只有合成数据验证。ADR-0006 给的是条件界：
「个体 lag ≤ 0.9 h、7 夜、σ_thermal = 0.6 h 时，σ_tau ≤ 0.93 h，
相对行为锚基准 1.45 h 下降 ≥ 36%」。逐条口径见
`docs/30-validation/thermal-bound.md`。报告里只能写条件句，不写「标定后精度为 X」。

## 5.5 与验证章节的口径一致性核对

| 项目 | 本稿口径 | 代码 / 验证文档 |
|---|---|---|
| 方向判据 | 逐夜离散度 SD，不用 σ/√n | `DirectionInput.spread_hours`、`docs/20-layers/decision/README.md` |
| 缺失率 | 1 − 有效夜数 / 观测日历跨度 | `scripts/plan_real.py:_missing_rate` |
| 振幅不可用 | 传 `None`，依据写「未参与」 | `FeatureInput.amplitude`、`outputs/real_cards/README.md` |
| 误差表 | σ = 1.45 h、σ_peak = 2.0 h | `outputs/error_budget_7x5.csv` |
| 分层指标 | 按分型分层，总体中位数不稀释早醒型 | `docs/30-validation/README.md` B4 |

真实数据三卡与三例出口见 `outputs/real_cards/README.md`；队列是英国多病共存老人、
无 AD 临床诊断，结论不能外推到居家 AD 患者。

## 本节引用

`mayer2025`、`aasm2014`、`cespedes2025`、`saeed2017`，加上 5.2 引用的
ADR-0003 / `docs/30-validation/bias-vs-noise.md`（内部文档，非文献条目）。
