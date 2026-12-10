# 终稿技术章节整合稿 v1（2026-12-10）

> 面向 M4「10 页终稿」。本文件整合 A6（3.3–3.6）、B5（5.x）、C4/5.1、D6（§1–§2）的
> 技术章节；文献全文见 `docs/10-literature/deliverable/final-10pages-2026-12-10-v1.md`。
> 所有数字都指得到 `outputs/README.md` 的生成命令，代码行号按本分支当前文件。

## 3.3 两道门与数据质量（A6）

`decision/gates.py` 有两道门：有效性门（`validity_gate`，三出口 ACCEPT / DELETE / FLAG）
只按物理判据删数据并带封闭原因码；常态性门（`normality_gate`）只标记、不删除，
判据是偏离 ≥ 2 SD、多通道一致、持续 ≥ 10 min 且复现或有照护者记录。
ADR-0007 规定了「门输出 → 常态流 / 事件流 / 删除流」的映射与权重。

**如实写现状**：两道门在 `src/` 与 `scripts/` 里仍只有定义、没有调用点；
`plan_real.py` 的 `missing_rate` 已从硬编码 `0.0` 改为按观测日历跨度实算
（`_missing_rate`），但这不等于「已实现数据质量门控」。报告不得据 ADR-0007
声称门控已生效。

## 3.4 三维失调分型（A6）

分型优先级：安全 > 碎片化 > 方向 > 幅度。输入全部来自真实数据：
方向用 `offset / 逐夜离散度(SD)`，不用 σ/√n（后者随夜数塌缩，158 夜时 ratio 会到 4.9）；
碎片化看睡眠效率、WASO、觉醒次数超本人 90 分位；小睡看主睡段外 < 2 h 的块；
低振幅看日尺度相对振幅 RA = (M10−L5)/(M10+L5)。

p90 阈值用严格大于：单个基线值时 p90 会退化成该值本身，`>=` 会把「等于本人基线」
误判为碎片化（`tests/test_phenotyping.py` 有边界测试）。振幅不可用时传 `None`，
依据写「振幅不可用，未参与」，不再两边置 1.0 后写「三维均在阈内」。
目标基线来自病史给出的干预前倾向（early / typical / late），不拿当次 CBTmin 反推。

## 3.5 PRC 与给光点反解（A6）

`prc_model.py` 是以 CBTmin 为原点的双高斯 + 剂量饱和模型，`planner.py` 只依赖它；
`prc.py` 的正弦两叶与 S0–S9 是合成仿真占位，不进处方（两套状态机的分工见
`docs/20-layers/decision/README.md` A7 节）。

参数：`d50 = 1.0 kEDI·h`、`max_shift_per_day = 0.5 h`、
`max_executable_dose = 1.5 kEDI·h`，逐项来源见 `docs/param-provenance.md`。
演示处方 0.38 kEDI·h、30 min、约 0.8 kEDI，预测相移 −0.25 h；
`ui/sample_plan.json` 的 reason 内实际目标与 `target_shift` 已自检一致。

A4 敏感性（`docs/30-validation/sensitivity.md`、`figures/fig6`）：27 组中 18 组
偏差 > 20%，全部落在幅值 0.5 / 0.7 档；峰位 ±0.5 h 单独作用 0.8%–11.8%，
σ 1→4 h 单独作用 ≤ 0.1%。最坏组合 −0.2217 h（少 55.9%）。
（2026-12-10 修复重跑：峰位按 Khalsa 2003 原文改为 4.05 / 19.38 h 后更新。）
改 `advance_scale` 必须成簇复核 `d50`、`max_executable_dose`、`maintenance_cap`。

## 3.6 执行层：在处方窗口内打折扣（A6 / Issue #39）

`execution/light.py` 保留 `to_command()` 与 `night_gate()`，新增 L2 当日适配与
L3 分段实时门控。三条硬规矩：方向唯一（平移不跨叶，见 `same_lobe`）、
预算封顶（单日 ≤ 处方 × 1.2，夜间光只累加 `night_lx_min`）、只降不升。
`DayBudget` 由调用方持有，execution 只读输入、返回新副本。
四种 status（executed / adjusted / deferred / refused）都带原因码，
UI 文案见 `ui/index.html` 的「今日为什么没给光」表。
`mode="planned"` 回退到单段原样执行。验收清单 9 条见
`docs/20-layers/execution/README.md`，全部有单测（`tests/test_execution.py`）。

## 5.1 仿真与图（B5）

`figures/fig1–fig3` 由 `scripts/run_simulation.py` 生成：24 h 剖面、相位跟踪、活动热图。
`fig4` 是误差—缺失率曲线，由 `scripts/sweep_missingness.py` 生成：C1 式成段缺失注入、
缺失率 0–50%、步长 5%、20 种子取均值（`outputs/sweep_missingness.csv`）。
`fig5` 是 90% 区间覆盖率，由 C1（随机块）与 C2（整夜缺失）在 10/20/35/50%
四档跑出（`outputs/sweep_c1c2*.csv`、`coverage_c1c2*.csv`）。B3 定稿结论：
覆盖率下降 ≤ 10 个百分点，但这是合成数据结论，不构成真实人群验证证据。

## 5.2 误差预算（B5 / A5）

7×5 表见 `docs/30-validation/error-budget.md`，由 `scripts/run_error_budget.py` 直接算出
（2026-12-10 修复重跑数值未变，已验证）。
σ = 1.45 h（`config.anchor.sigma_behavioral`）、σ_peak = 2.0 h。
b = 1.0 h 时 1 夜损失 32.1%、30 夜仍 12.5%（渐近 11.75%）；
b ≥ 0.918 h 时 `nights_needed` 无解。
结论：偏倚决定平台高度，多夜只压随机项；报告不给「需要 N 夜」的点估计。

## 5.3 真实数据三卡与分层（B4 / B5）

三例 RESILIENT 受试者（数据不入库）：`02d20bbd` mixed → 安全冻结（σ_tau = 3.01 h），
`031b4af5` delayed → 给光（实际目标 −0.25 h，0.382 kEDI·h），
`0b918943` stable → 给光（实际目标 −0.50 h，1.238 kEDI·h）。
三例都没触发 `ambiguity_margin` 的主动弃权分支，A2 按「降级 / 安全冻结」验收。
（2026-12-10 修复重跑：`bias_robust_width = 1.2` 与 degrade 只按 σ 触发后，
`0b918943` 的 σ_tau = 1.01 h < 1.2 h，由 reduced 档回到 normal 档，剂量从
0.382 kEDI·h（−0.25 h）变为 1.238 kEDI·h（−0.50 h）；`031b4af5` 剂量随峰位
修正微调为 0.382 kEDI·h。）
分层指标见 `outputs/real_stratify*.csv` 与 `docs/30-validation/README.md` B4 节。
队列为英国多病共存老人、无 AD 临床诊断，不能外推到居家 AD 患者。

## 5.4 设备与温度族条件界（B6 / C4）

推荐方案 P1：Fibion Helix + 1× iButton DS1922L，n = 5 成本 9905 元；
备选 P2：Axivity AX6 + 2× iButton，14070 元。淘汰理由与时间同步方法见
`docs/15-products/selection.md` 第六节。

温度族无真实记录，只给条件界：lag ≤ 0.9 h、7 夜、σ_thermal = 0.6 h 时
σ_tau ≤ 0.93 h（相对行为锚基准下降 ≥ 36%），峰顶损失约 10%。
不写「已验证」、不写精度提升的绝对值；逐条见 `docs/30-validation/thermal-bound.md`。

## 5.5 已知缺口（不粉饰）

1. 两道门未接线（ADR-0007 仍是提案）。
2. 无 DLMO 金标准，系统偏倚 b 不可标定。
3. 无真实皮温记录，温度族只有合成验证。
4. 原始信号链、眼位剂量计、ICNIRP 逐波长计算未接入。
5. 三例真实卡片只覆盖 mixed / delayed / stable 三种分型。

## 与文献定稿的衔接

§1–§2（背景与证据强度）见 `final-10pages-2026-12-10-v1.md`；
§3–§5 的文献论证分别对应本稿 3.3–3.6 与 5.1–5.4。
终稿排版时按 `docs/10-literature/README.md` 的页数预算压 §2，不动 §5。
