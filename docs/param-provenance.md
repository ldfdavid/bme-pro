# 参数来源审计（`src/adlight/config.py`）

> 目的：把"每个数字哪来的"一次说清，让答辩时任何一个参数都能在三秒内被指到出处，
> 也让"标了 LIT 其实是换算值"这类问题暴露出来。
>
> 审计对象：`config.py` 当前全部 **45 个参数**（`TargetParams` 为此前新增，其余为既有）。
> 方法：逐个参数查「定义 → 使用点（`src/` 全量 grep）→ 依据（`config.py` 注释 / ADR / 文献矩阵）」。
> 本文只陈述事实与风险，不改数值；改值一律走 PR 并注明 旧值 / 新值 / 来源。

## 一、来源分级

| 标记 | 含义 | 答辩时怎么用 |
|---|---|---|
| **LIT** | 数值直接来自文献，矩阵里有条目，可指到具体效应量 | 可直接引用 |
| **LIT(换算)** | 文献给了 A，本项目按坐标系变换得到 B | 必须同时报换算关系，不能只报 B |
| **LIT(方向)** | 文献支持方向/机制，数值是本研究取的 | 只能用来支持"为什么这么设"，不能用来支持"这个数是多少" |
| **SET** | 无外部标定，纯设定值 | 必须做 0.5x / 1x / 2x 敏感性分析 |
| **SET(可推导)** | 由本项目其他参数推出来的设定值 | 报推导链即可，不必单独做敏感性 |
| **CONS** | 安全/伦理约束，只做硬过滤 | 不参与优化，不能被敏感性结果推翻 |
| **未使用** | 已定义但主线上没有任何读取点 | 要么接线，要么删掉 |

## 二、PRC 参数（`PRCParams`）

| 参数 | 值 | 来源 | 依据 / 推导 | 使用点 |
|---|---|---|---|---|
| `advance_peak` | 3.7 | **LIT(换算)** | Khalsa 2003 前移峰 5.0 h（相对睡眠中点），按 `tau_star = tau − 1.3` 换到 CBTmin 坐标系：5.0 − 1.3 = 3.7（ADR-0002） | `prc_model.phase_shift` |
| `delay_peak` | 16.2 | **LIT(换算)** | 同上，17.5 − 1.3 = 16.2 | `prc_model.phase_shift` |
| `sigma` | 2.0 | **SET** | 双高斯宽度，未标定 | `prc_model` 曲线与反解 |
| `window_sigma` | 1.0 | **SET** | CBTmin 邻域乘性窗宽度，与 `w(τ)` 形式配套 | `prc_model` |
| `measured_advance` | 2.32 | **LIT** | `khalsa2003`：6.7 h、~10 klx 单脉冲的最大前移 2.32 h | `PRCParams.amplitude()` |
| `measured_delay` | 2.70 | **LIT** | 同上，最大后移 2.70 h | 同上 |
| `advance_scale` | 0.65 | **SET** | 把 Khalsa 实测峰值压到本项目剂量量级；**为何是 0.65 而非其他值，无推导** | 同上 |
| `delay_scale` | 0.44 | **SET** | 同上；与 0.65 不对称，**不对称的理由未记录** | 同上 |
| `ad_discount` | 0.6 | **LIT(方向) + SET(数值)** | `lamorgia2016`/`herljevic2005` 支持"AD 视系统折减"的方向；0.5–0.7 区间与取中值 0.6 是本项目判断 | 同上 |
| `d50` | 3.0 | **LIT(形式) + SET(取值)** | `zeitzer2000` 给出剂量饱和函数形式与半饱和 ~100 lx；3 kEDI·h 是本项目换算取值 | `prc_model.K()` |

## 三、锚点参数（`AnchorParams`）

| 参数 | 值 | 来源 | 依据 / 推导 | 使用点 |
|---|---|---|---|---|
| `sigma_behavioral` | 1.45 | **LIT** | `mayer2025`：体动预测相位 MAE ≈1.4 h；DLMO–入睡间隔 SD 1.52 h | `anchors`、`error_budget`、`cli` |
| `bias_behavioral` | 1.5 | **SET（未使用）** | 群体系统偏倚 SD，注释称"不可由行为族内部观测"，但**无引用，且主线无读取点** | 无 |
| `sigma_thermal` | 0.6 | **SET** | 温度锚单夜随机误差，待试点实测 | `thermal`、`cli` |
| `lag_peak` | 1.5 | **SET** | DPG 夜间峰 → CBTmin 的先验滞后，须以 DLMO 子集标定（Issue #8 正在澄清"人群标定 ≠ 个体标定"） | `thermal` |
| `lag_peak_sd` | 1.0 | **SET** | 同上，先验 SD | `thermal` |
| `lag_fall` | 1.0 | **SET** | DPG 晨降沿 → CBTmin 的先验滞后 | `thermal` |
| `lag_fall_sd` | 0.75 | **SET** | 同上 | `thermal` |
| `consistency_gap` | 1.5 | **SET** | 两分支差超过此值判不一致 | `thermal` |
| `orthogonality_tolerance` | 45 | **SET（未使用）** | 远端/近端 24 h 谐波相位差应 ≈180°，容差 45°；**主线无读取点** | 无 |
| `amplitude_gate` | 0.8 | **SET** | DPG 峰谷差门槛；Issue #7 正在讨论"绝对度数 vs 相对基线比值" | `thermal.diagnose` |
| `distal_saturation` | 25 | **CONS/SET（主线未使用）** | 远端 <25 °C 血管收缩饱和；B 的分支 `b-thermal-saturation` / PR #9 正在实现降权 | 无（分支上） |
| `branch_weight` | 0.5 | **SET** | 判不一致时主分支降权系数 | `thermal` |

## 四、给光反解参数（`PlannerParams`）

| 参数 | 值 | 来源 | 依据 / 推导 | 使用点 |
|---|---|---|---|---|
| `grid_step_min` | 15 | **SET** | 候选脉冲中点枚举步长 | `planner` |
| `durations_min` | (30,45,60,90) | **SET** | 枚举时长档 | `planner` |
| `safety_zone` | 1.7 | **SET(换算)** | 合并原稿"安全区 tau∈[1,3]"与 `w(τ)` 零点，换算到新坐标系 | `planner`、`prc_model` |
| `dead_zone` | (6.7, 12.7) | **SET(换算)** | 原稿"无治疗窗 tau∈[8,14]"减 1.3 得到；**原区间本身无文献出处** | `planner`、`prc_model` |
| `delay_to_bedtime` | 3.0 | **SET（引用存疑）** | 注释标 Brown 2022，但矩阵里 `brown2022` 只覆盖照度共识（日间/睡前/睡眠照度），**未见"距就寝 3 h"这一条**，需核原文 | `planner` |
| `sleep_padding` | 0.5 | **SET** | 脉冲与睡眠段最小间隔 | `planner` |
| `max_shift_per_day` | 0.5 | **SET** | 单日相移硬上限 | `planner`（4 处） |
| `maintenance_cap` | 0.25 | **SET** | 维持模式单日上限 | `planner` |
| `maintenance_ratio` | 0.8 | **SET（未使用）** | 偏移达分型阈值此比例即进维持模式；**主线无读取点**（实际判据用的是 `bias_robust_width`） | 无 |
| `lam` | 0.01 | **SET** | 剂量罚项，1/(kEDI·h)；注释记"取 0.1 会主导排序"（见 `bias-vs-noise.md`） | `planner` 代价函数 |
| `mu` | 0.2 | **SET** | 睡眠间隔罚项，1/h | `planner` 代价函数 |
| `ambiguity_margin` | 0.05 | **SET** | 与"不给光"的代价差小于此值则弃权 | `planner` |
| `bias_robust_width` | 1.0 | **SET** | 可行偏倚区间宽度上限，超过只做维持（ADR-0003） | `planner` |

> 注：`max_executable_dose = 15.0` 在分支 `a-max-exec-dose`（A1）上新增，尚未合入本分支；
> 来源为 SET（60 min × 15 kEDI 照度），与 `d50` 同属剂量量级设定。

## 五、目标基线（`TargetParams`）

来源已逐值写在 `config.py` 字段 docstring 与 [`20-layers/decision/README.md`](20-layers/decision/README.md)
「目标基线的来源」表。此处只列结论：

| 参数 | 值 | 来源 | 要点 |
|---|---|---|---|
| `cbtmin_clock_typical` | 3.5 | **SET（含 LIT 成分）** | 作息假设 22:30–06:30、CBTmin ≈ 起床前 3 h；LIT 仅支持"老年较青年前移 1–1.5 h" |
| `cbtmin_clock_early` | 2.75 | **SET** | 常态 − 0.75 h ≈ 0.75 个个体间 SD，设计选择 |
| `cbtmin_clock_late` | 4.25 | **SET** | 常态 + 0.75 h，对称 |
| `tendency_tolerance` | 0.5 | **SET(可推导)** | ≈1 SE：1.45/√7 ≈ 0.55 h |

## 六、安全与置信度参数

| 参数 | 值 | 来源 | 依据 / 推导 | 使用点 |
|---|---|---|---|---|
| `safety.max_shift_per_day` | 0.5 | **SET（重复且未使用）** | 与 `planner.max_shift_per_day` 同值同义，**代码只读 planner 那份**，这份是死参数 | 无 |
| `safety.no_data_stop_days` | 3 | **SET** | 连续无有效夜数达此值转安全模式 | `state_machine` |
| `safety.icnirp_note` | 文本 | **LIT** | ICNIRP 2013 非相干可见与红外限值（文本引用，非数值） | `execution.light` |
| `safety.night_illuminance_cap` | 10 | **LIT** | `brown2022`：睡前 3 h ≤10 lx（melanopic EDI） | `execution.light` |
| `confidence.bias_upper_by_phenotype` | 6 项字典 | **SET（表述待核）** | 注释称来自"5 万人日级误差分析"，但**仓库内没有该分析的脚本或产物**，无法复核 | `bias_upper()`、`cli` |
| `confidence.sigma_floor` | 0.3 | **SET** | σ 数值下限，防除零/过度自信 | `planner._confidence` |

## 七、审计发现

### F1 四个参数定义了但从未使用

`bias_behavioral`、`orthogonality_tolerance`、`distal_saturation`、`maintenance_ratio`。

其中：
- `distal_saturation` **有用**，只是实现落在 B 的分支 `b-thermal-saturation`（PR #9），合入后即生效——保留。
- 另外三个建议：要么接线（例如 `maintenance_ratio` 本可替代硬编码判据），要么在注释里写明"预留、当前未接线"，避免读者以为它生效。

### F2 `max_shift_per_day` 双份定义，一份是死的

`PlannerParams` 与 `SafetyParams` 各有一个 0.5，代码只读 `cfg.planner.max_shift_per_day`。
这正是 A1 要消灭的那类"双真相源"——改安全层那个不会影响行为，却会误导读者。
**建议**：删 `SafetyParams.max_shift_per_day`，或在安全层改用 `cfg.planner` 的值。

### F3 三个"标 LIT 实为换算"的值

`advance_peak`、`delay_peak`、`dead_zone` 都含坐标系平移（−1.3 h）。
它们本身没错，但**报告里必须同时给出换算关系**，否则读者按 Khalsa 原文去核对会对不上。

### F4 一处引用可能张冠李戴

`delay_to_bedtime = 3.0` 标 Brown 2022，而矩阵里该文献只覆盖照度共识。
若原文没有"后移段距就寝 ≥3 h"，这个引用要撤掉或换源——否则答辩被问就露。

### F5 一处"引用式表述"无法复核

`bias_upper_by_phenotype` 注释写"来自 5 万人日级误差分析的保守取法"，但仓库无对应脚本/产物。
建议改成"SET，依据为保守取法（待补分析）"，或把那份分析补进 `outputs/`。

### F6 两个 `*_scale` 的不对称没有理由记录

`advance_scale = 0.65` vs `delay_scale = 0.44`。两者都是 SET，但为何不对称，注释里没有说明。
这是终稿 3.5 节最容易被追问的点之一。

### F7 老年相位文献尚未进矩阵

目标基线引用的 Cain 2010、Kim 2014、Czeisler 1992、Campbell & Dawson 1992、Duffy 1998
均未进 `docs/10-literature/matrix.md`，`refs.bib` 也还没建。
在此之前，这些值只能停在"SET（含 LIT 成分）"。

## 八、建议的处理顺序

| 优先级 | 事项 | 谁 |
|---|---|---|
| P0 | F2 删掉重复的 `SafetyParams.max_shift_per_day` | A |
| P0 | F4 核 Brown 2022 原文，撤或换 `delay_to_bedtime` 的引用 | D 核文 / A 改注释 |
| P1 | F1 三个死参数：接线或注明"预留未接线" | A |
| P1 | F5 修正 `bias_upper_by_phenotype` 的表述 | A |
| P1 | F7 把五条老年节律文献补进 matrix + refs.bib | D |
| P2 | F3 在报告里补换算说明（3.5 节） | A |
| P2 | F6 记录两个 scale 不对称的理由，或改成对称 | A |

## 九、审计边界（没做的事）

- 未逐篇核对文献原文页码（`brown2022`、`khalsa2003` 等只按矩阵条目比对）
- 未审计 `docs/**` 里复写的数值（`index.md` 约定"文档引用而不复写"，实际是否遵守另行核查）
- 未审计 `ui/` 与 `sample_plan.json` 里的派生值

## 十、复现方法

```powershell
# 每个参数的使用点（0 = 定义了没人用）
Get-ChildItem src/adlight -Recurse -Filter *.py |
  Where-Object { $_.Name -ne 'config.py' } |
  Select-String -Pattern '\bmax_shift_per_day\b'

# 全量测试（改动后必须全绿）
uv run python -m unittest discover -s tests -t tests
```
