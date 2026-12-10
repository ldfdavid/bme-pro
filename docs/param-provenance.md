# 参数来源审计（`src/adlight/config.py`）

> 目的：把"每个数字哪来的"一次说清，让答辩时任何一个参数都能在三秒内被指到出处，
> 也让"标了 LIT 其实是换算值"这类问题暴露出来。
>
> 审计对象：`config.py` 当前全部 **42 个参数**，按 `AppConfig` 六个 dataclass 分组重数：
> `prc` 10 / `anchor` 10 / `planner` 13 / `target` 4 / `safety` 3 / `confidence` 2。
> 这是 #36 合入后的状态（删除 4 个无读取点参数、新增 `TargetParams` 4 项），
> 不对应任何中间提交；重数命令见第十一节。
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
| `d50` | **1.0**（2026-12-03 由 3.0 下调） | **LIT(形式) + SET(取值)** | `zeitzer2000` 只给剂量饱和函数形式（其 ~100 lx 是褪黑素抑制阈值，不能搬）；1.0 按短处方 2.5 klx × 30 min 校准，见九·D | `prc_model.K()` |

## 三、锚点参数（`AnchorParams`）

| 参数 | 值 | 来源 | 依据 / 推导 | 使用点 |
|---|---|---|---|---|
| `sigma_behavioral` | 1.45 | **LIT** | `mayer2025`：体动预测相位 MAE ≈1.4 h；DLMO–入睡间隔 SD 1.52 h | `anchors`、`error_budget`、`cli` |
| `sigma_thermal` | 0.6 | **SET** | 温度锚单夜随机误差，待试点实测 | `thermal`、`cli` |
| `lag_peak` | 1.5 | **SET** | DPG 夜间峰 → CBTmin 的先验滞后（即 Δ1），取先验区间 0–3 h 的中点。**人群标定只消系统偏移，个体标定本期不可行**（Issue #8 已澄清；见 ADR-0006 第 3 条） | `thermal` |
| `lag_peak_sd` | 1.0 | **SET** | 同上，先验 SD | `thermal` |
| `lag_fall` | 1.0 | **SET** | DPG 晨降沿 → CBTmin 的先验滞后 | `thermal` |
| `lag_fall_sd` | 0.75 | **SET** | 同上 | `thermal` |
| `consistency_gap` | 1.5 | **SET** | 两分支差超过此值判不一致 | `thermal` |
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
| `max_executable_dose` | **1.5**（2026-12-03 由 15.0 下调） | **SET，可推导** | 令满剂量刚好覆盖单日上限：`K(1.5)=1.5/2.5=0.60`，`0.60×0.9048=0.543 h ≥ 0.5 h`（余量 8.6%）。旧值 15 远超反解上界 1.24 kEDI·h | `planner`（2 处）、`ui` |
| `lam` | 0.01 | **SET** | 剂量罚项，1/(kEDI·h)；注释记"取 0.1 会主导排序"（见 `bias-vs-noise.md`） | `planner` 代价函数 |
| `mu` | 0.2 | **SET** | 睡眠间隔罚项，1/h | `planner` 代价函数 |
| `ambiguity_margin` | 0.05 | **SET** | 与"不给光"的代价差小于此值则弃权 | `planner` |
| `bias_robust_width` | 1.0 | **SET** | 可行偏倚区间宽度上限，超过只做维持（ADR-0003） | `planner` |

> 注：`max_executable_dose` 随 A1 新增，**已于 2026-12-03 由 15.0 下调为 1.5**
> （推导见本节表格与九·D）。它与 `d50` 必须成对看：d50=1.0 时单日上限只需
> 1.24 kEDI·h，声明 15 远超该上界。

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
| `safety.no_data_stop_days` | 3 | **SET** | 连续无有效夜数达此值转安全模式 | `state_machine` |
| `safety.icnirp_note` | 文本 | **LIT** | ICNIRP 2013 非相干可见与红外限值（文本引用，非数值） | `execution.light` |
| `safety.night_illuminance_cap` | 10 | **LIT** | `brown2022`：睡前 3 h ≤10 lx（melanopic EDI） | `execution.light` |
| `confidence.bias_upper_by_phenotype` | 6 项字典 | **SET（表述待核）** | 注释称来自"5 万人日级误差分析"，但**仓库内没有该分析的脚本或产物**，无法复核 | `bias_upper()`、`cli` |
| `confidence.sigma_floor` | 0.3 | **SET** | σ 数值下限，防除零/过度自信 | `planner._confidence` |

## 七、审计发现

### F1 定义了却从未使用的参数（已清理，2026-12-03）

原先有 4 个参数在 `src/` 里没有任何读取点：`bias_behavioral`、`orthogonality_tolerance`、
`maintenance_ratio`、`distal_saturation`。按"仓库里所有数据只能有唯一来源"的原则处理：

| 参数 | 处理 | 理由 |
|---|---|---|
| `bias_behavioral` | **删除** | 概念上无处使用；`error_budget` 用的是调用方传入的 b，`cli` 用 `bias_upper()` |
| `orthogonality_tolerance` | **删除** | 通道正交检查从未实现，保留只是假承诺 |
| `maintenance_ratio` | **删除** | 维持判据实际由 `bias_robust_width`（按不确定度）决定，该值属"另一套没被采用的判据" |
| `distal_saturation` | **保留** | 实现落在 B 的分支 `b-thermal-saturation`（PR #9），合入即生效 |

### F2 `max_shift_per_day` 双份定义（已清理，2026-12-03）

`PlannerParams` 与 `SafetyParams` 各有一个 0.5，代码只读 `cfg.planner.max_shift_per_day`。
这正是 A1 要消灭的"双真相源"——改安全层那个不会影响行为，却会误导读者。

**处理**：删除 `SafetyParams.max_shift_per_day`，唯一来源为
`PlannerParams.max_shift_per_day`；`SafetyParams` 的类 docstring 里写明这条指向。

### F3 三个"标 LIT 实为换算"的值

`advance_peak`、`delay_peak`、`dead_zone` 都含坐标系平移（−1.3 h）。
它们本身没错，但**报告里必须同时给出换算关系**，否则读者按 Khalsa 原文去核对会对不上。

### F4 一处引用可能张冠李戴

`delay_to_bedtime = 3.0` 标 Brown 2022，而矩阵里该文献只覆盖照度共识。
**处理：引用已从 `config.py` 注释撤掉**，改标 SET + 说明取 3 h 的理由（见第九节 C 表）。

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

### F8 `d50` 偏大，已按短处方校准下调 3.0 → 1.0（本轮已处理）

旧值 3.0 隐含"标准处方 10 klx × 30 min"的假设，导致 2.5 klx × 30 min 的短处方
只给 0.27 h（半个上限）。2026-12-03 按短处方校准改为 **1.0**：
`K(1.25) = 0.556 → 相移 0.503 h ≈ 单日上限 0.5 h` ✓

**已处理**：单日上限在 D = 1.24 kEDI·h 就被 reach，故 `max_executable_dose`
同批由 15.0 下调为 **1.5**（`K(1.5)=0.60 → 0.543 h`，比上限留 8.6% 余量）。
专项计算见第九节 D。

## 八、建议的处理顺序

| 优先级 | 事项 | 谁 |
|---|---|---|
| **P0** | ~~F8 复核 `d50`~~ —— **已完成：3.0 → 1.0**；`max_executable_dose` 同步 15.0 → 1.5 | A |
| P0 | ~~F2 删掉重复的 `SafetyParams.max_shift_per_day`~~ —— **已完成** | A |
| P0 | F4 `delay_to_bedtime` 的 Brown 引用——**已完成撤除**，剩核源 | D 核文 |
| P1 | ~~F1 三个死参数~~ —— **已完成：删除 3 个、保留 `distal_saturation`（等 PR #9）** | A |
| P1 | F5 修正 `bias_upper_by_phenotype` 的表述——**已完成改写** | A |
| P1 | F7 把五条老年节律文献补进 matrix + refs.bib | D |
| P2 | F3 在报告里补换算说明（3.5 节） | A |
| P2 | F6 记录两个 scale 不对称的理由，或改成对称 | A |

## 九、纯设定参数的筛查：严格推导 / 取消文献挂靠 / 取值理由

对前文标为 **SET** 的参数逐个追问两件事（数字按 2026-12-03 删除 4 个死参数后重算）：

1. 能不能由**其他参数 + 模型公式**唯一确定（允许按有效位四舍五入）？
2. 有没有**文献直接给出这个量**？

判定：相对差 ≤ 2% 记为"吻合"。本节分级**覆盖**前文表格中的同名列。
所有算式可直接复算，命令见文末第十一节。

### A. 可严格推导的 11 项（算式全列）

| # | 参数 | 现值 | 推导过程 | 计算值 | 相对差 |
|---|---|---|---|---|---|
| A1 | `planner.safety_zone` | 1.7 | 令窗函数 w(d)=1−exp(−d²/2σw²)=0.75，σw=1.0<br>→ d² = −2·ln(1−0.75) = 2·ln4 = 2.7726<br>→ d = √2.7726 = **1.6651**，取整 1.7 | 1.665 | 2.1% |
| A2 | `planner.maintenance_cap` | 0.25 | `max_shift_per_day / 2` = 0.5/2 | 0.250 | 0% |
| A3 | `planner.ambiguity_margin` | 0.05 | `max_shift_per_day / 10` = 0.5/10 | 0.050 | 0% |
| A4 | `planner.sleep_padding` | 0.5 | `2 × grid_step_min` = 2 × (15/60) h | 0.500 | 0% |
| A5 | `planner.durations_min` | (30,45,60,90) | 四个值 ÷ 15 = 2,3,4,6，全是整数步长 | 成立 | 0% |
| A6 | `anchor.consistency_gap` | 1.5 | 差值 SD = √(lag_peak_sd²+lag_fall_sd²) = √(1.0²+0.75²) = 1.25<br>取 1.2 倍该差值 SD（与分型同口径）→ 1.2×1.25 | 1.500 | 0% |
| A7 | `confidence.sigma_floor` | 0.3 | `sigma_thermal / √n`，n=4 夜 → 0.6/2 | 0.300 | 0% |
| A8 | `planner.bias_robust_width` | 1.0 | `bias_upper_by_phenotype["stable"]` | 1.000 | 0% |
| A9 | `planner.mu` | 0.2 | 令 `mu × 0.25 h = ambiguity_margin` → 0.05/0.25 | 0.200 | 0% |
| A10 | `prc.advance_scale` | 0.65 | K(d50)=1/(1+1)=0.5<br>Aa = 0.9·cap/K(d50) = 0.45/0.5 = 0.90 h<br>0.90/(2.32×0.6) = **0.6466** | 0.6466 | 0.5% |
| A11 | `prc.delay_scale` | 0.44 | 读法一：0.7·cap/K(d50)=0.35/0.5=0.70 h → 0.70/(2.70×0.6)=**0.4321**<br>读法二：Ad=0.8·Aa → 0.8×2.32×0.65/2.70=**0.4468** | 0.432 / 0.447 | 1.8% / 1.6% |

要点：

- **9 项相对差为 0%**：当初设值时确实按内部一致性配过，只是公式没写下来。
- A10/A11 因 `K(d50)=0.5` 是恒等式，可读成一句人话：**半饱和剂量下，前移幅度正好是单日上限的 90%，后移是 70%**——后移被刻意压低。
- A11 两种读法都对不齐小数点，代码没记录用哪种（F6）。

### B. 原拟"挂文献"的 3 项：决定都不挂

这三项此前被我列成"可升级为 LIT"，复核后**全部撤回**，理由不是数值差多少，而是**概念不对应**：

| 参数 | 曾想挂的文献 | 为什么不能挂 |
|---|---|---|
| ~~`anchor.bias_behavioral` = 1.5~~ | `mayer2025` DLMO–入睡间隔 SD 1.52 h | 1.52 是**同一族内**（行为 vs 行为）的离散度；本参数要的是"行为锚相对 CBTmin 的**跨族**系统偏倚"。数值偶然接近（1.3%），量却完全不同。**该参数已删除**（F1） |
| `planner.delay_to_bedtime` = 3.0 | `brown2022` | 该文是照度共识（日间 ≥250 lx、睡前 ≤10 lx），不含"距就寝 3 h"。原引用属张冠李戴（F4），已从注释里撤掉 |
| `planner.max_shift_per_day` = 0.5 | "再授时约 1 h/天"的临床共识 | 找不到给出该数字的一手文献；1 h/天 的说法本身是二手转述。只保留"保守取一半"的设计说明，不标 LIT |

结论：三项维持 **SET**，证据矩阵**不新增**这三条。

### C. 其余 14 项的取值理由（逐条）

| 参数 | 现值 | 为什么取这个值 |
|---|---|---|
| `prc.sigma` | 2.0 | 控制两峰重叠。取 2.0 时前移峰（3.7）在 CBTmin 处衰减到 exp(−3.7²/8)=0.18 个峰高、后移峰只剩 1e−9，"凌晨禁光"因此不必额外加约束。改它要先拟合 Khalsa 原始 PRC 的半高宽 |
| `prc.window_sigma` | 1.0 | **定义性参数**：它单独决定禁光半径（A1）。取 1.0 的含义是"距 CBTmin 1 h 处保留 61% 相移能力、2 h 处保留 86%" |
| `prc.d50` | 1.0 | 按短处方 2.5 klx×30 min 校准：`K(1.25)=1.25/2.25=0.556`，×0.9048 = 0.503 h ≈ 单日上限。旧值 3.0 让同一处方只给 0.27 h（详见 D 节） |
| `prc.ad_discount` | 0.6 | 区间 0.5–0.7 的中值。文献只给方向（mRGC 丢失、老年反应下降），无人给 0.6；两端都无一手数据，居中不偏向 |
| `anchor.sigma_thermal` | 0.6 | 必须显著小于行为锚 1.45 h，否则"加温度通道提高精度"的立论不成立；取 41% 是给 DPG 差分平滑留的定性余量。待试点替换 |
| `anchor.lag_peak` | 1.5 | 先验区间 0–3 h 的中点。无个体标定时，中点是唯一不引入方向性偏见的选法 |
| `anchor.lag_peak_sd` | 1.0 | 0–3 h 均匀分布的理论 SD = 3/√12 = 0.87；取 1.0 略保守 |
| `anchor.lag_fall` | 1.0 | 先验区间 0–2 h 的中点 |
| `anchor.lag_fall_sd` | 0.75 | 均匀 0–2 h 的理论 SD = 0.58；取 0.75 为"晨降沿比峰更难定位"留余量 |
| ~~`anchor.orthogonality_tolerance`~~ | ~~45°~~ | **已删除**（F1）：通道正交检查从未实现，45°=3 h≈3σ 的推导虽成立，但没有代码就没有立足点 |
| `anchor.amplitude_gate` | 0.8 | 取"健康老年人 DPG 夜峰谷差的一半"作经验判据。无一手数据，且与 iButton 精度存在表述冲突（Issue #7） |
| `anchor.branch_weight` | 0.5 | 对称假设：两支同等可信、判不一致时各让一半。严格逆方差应为 1/1.0² : 1/0.75² = 0.36/0.64，**现值非最优**，属保守取法 |
| `planner.grid_step_min` | 15 | 与临床排班/照护者操作分辨率一致，同时是所有时长的公约数（A5） |
| `planner.lam` | 0.01 | 量纲标定：让用满上限的剂量罚项 = 30% 单日上限（15×0.01 = 0.15 = 0.3×0.5）。判据本身是设计选择 |
| `safety.no_data_stop_days` | 3 | 一夜缺失可能是脱戴、两夜可能是设备问题，三夜仍无有效数据就无法排除真实恶化；与 S0 自检流程一致，无直接文献 |
| `confidence.bias_upper_by_phenotype` | 6 项 | 梯度按相位可信度排（稳定 1.0 < 延迟/提前 1.5 < 低振幅 2.0 < 碎片化 3.0）。方向可辩护，数值无一手依据，所称"5 万人分析"不存在（F5） |

### D. `d50` 专项复核：确认偏大，已按短处方校准（F8）

`K(D) = D/(D+d50)`，相移 = K(D) × 形状（形状峰值 0.9048 h）。要求达到单日上限 0.5 h：

```
K_need = 0.5 / 0.9048 = 0.553
D_need = K_need·d50/(1−K_need) = 1.237·d50
```

| d50 | 达到 0.5 h 所需剂量 | K(15) | 结论 |
|---|---|---|---|
| 0.1 | 0.12 kEDI·h | 0.993 | 几乎立即饱和，剂量失去区分度 |
| 0.5 | 0.62 | 0.968 | 同上 |
| **1.0（现值）** | **1.24** | **0.938** | **短处方（2.5 klx×30 min）刚好走到上限** |
| 1.7 | 2.10 | 0.898 | 用满 0–15 全区间 |
| 3.0（旧值） | 3.71 | 0.833 | 剂量超过 3.71 的部分对相移无贡献 |
| 6.0 | 7.41 | 0.714 | 更钝 |

**旧值的问题**：`max_executable_dose` 声明 15 kEDI·h，但单日上限在 3.71 kEDI·h 就被 reach，
**可执行范围的 75% 是死区**；而实际处方只有 1.25 kEDI·h 时，旧 d50 只给出 0.27 h，
**永远够不到上限**——剂量反应曲线整体右移。

两种校准锚点：

| 锚点 | 剂量 | d50=3 时 | d50=1 时 |
|---|---|---|---|
| 标准处方 10 klx × 30 min | 5 kEDI·h | K=0.625 → 0.57 h（截断） | K=0.833 → 0.75 h（截断） |
| 短处方 2.5 klx × 30 min | 1.25 kEDI·h | K=0.294 → **0.27 h**（半个上限） | K=0.556 → **0.503 h ✓** |
| 演示处方（`ui/sample_plan.json`） | 0.38 kEDI·h | K=0.112 → 0.10 h | K=0.275 → **0.25 h**（与样例 `predicted_shift` 一致） |

表中 `K(D) = D/(D+d50)`，相移 = `K × 形状峰值 0.9048`；演示处方剂量取当前
`ui/sample_plan.json` 的 0.38 kEDI·h，d50=1 时算出 0.25 h，与样例输出对得上。

**决定（2026-12-03）**：执行层典型处方是 30 min、2.5 klx 量级，故按短处方校准，
`d50: 3.0 → 1.0`，来源 SET。改后 `K(1.25)=0.556`，预测前移 0.503 h，与单日上限一致。

**配套改动**：单日上限在 D = 1.24 就被 reach，因此同批把
`max_executable_dose` 由 15.0 下调为 **1.5**（`K(1.5)=0.60 → 0.543 h`）。
规划器本来也不会输出超过 1.24 的剂量（`inverse_dose` 决定），所以这是把
声明值与实际能力对齐，行为不变。

Zeitzer 2000 的 ~100 lx 是**褪黑素抑制**半饱和，折算 6.5 h 暴露 ≈ 0.65 kEDI·h，
**不能**用来给相移的 d50 背书。

A4 的敏感性分析必须把 d50 纳入扫描（0.5 / 1 / 2）。

### E. 筛查结论

- **当前 42 个参数的分级**：5 项可直接引文献数值、4 项属文献换算/方向、**11 项**可由现有参数严格推出（与 §A 表逐项对应）、22 项纯设定，合计 `5+4+11+22 = 42`。**没有一项能在文献里直接查到"这个数"**——这也是审计最该被记住的结论。
- 3 项"曾想挂文献"的已按 B 节全部撤回，不再假装有出处。
- 11 项可推导里 9 项误差 0%，说明原设计内部自洽，问题在**没把公式写进代码**——本次已补进 `config.py` 字段 docstring。
- 两个从属关系被揭示：
  - `safety_zone ← window_sigma`
  - `maintenance_cap / ambiguity_margin / mu ← max_shift_per_day`
  改 `max_shift_per_day` 会连带改变另外三个参数的语义，敏感性分析必须成簇扫。
- **d50 已按短处方校准**：3.0 → 1.0（D 节、F8），同一处方现在能走到单日上限；
  `max_executable_dose` 同步由 15.0 收到 1.5，声明值与实际能力一致。

## 十、审计边界（没做的事）

- 未逐篇核对文献原文页码（`brown2022`、`khalsa2003` 等只按矩阵条目比对）
- 未审计 `docs/**` 里复写的数值（`index.md` 约定"文档引用而不复写"，实际是否遵守另行核查）
- 未审计 `ui/` 与 `sample_plan.json` 里的派生值

## 十一、复现方法

```powershell
# 每个参数的使用点（0 = 定义了没人用）
Get-ChildItem src/adlight -Recurse -Filter *.py |
  Where-Object { $_.Name -ne 'config.py' } |
  Select-String -Pattern '\bmax_shift_per_day\b'

# 全量测试（改动后必须全绿）
uv run python -m unittest discover -s tests -t tests
```
