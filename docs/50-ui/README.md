# 照护者终端（UI 设计说明）

> 原型在 [`ui/`](../../ui/)。零依赖、零构建，`ui/index.html` 双击即可打开。

## 这个界面要给谁看

**照护者**，不是医生、不是工程师。所以：

- 第一屏只回答一个问题：**今天几点开灯、开多久**
- 第二屏才解释为什么（PRC、锚点、约束）
- 任何"系统不确定"的地方必须显式画出来，而不是藏在细节里

## 面板与数据来源

| 面板 | 字段 | 代码 |
|---|---|---|
| 今日卡片 | `plan.give_light` / `plan.clock` / `plan.dose_kedi_h` | `decision/planner.build_plan` |
| 分型与策略 | `phenotype.label` / `strategy` / `reasons` | `decision/phenotyping` |
| PRC 图 | `curve[]`、`anchors.fused.cbtmin_clock` | `decision/prc_model.sample_curve` |
| 相位锚点 | `anchors.behavioral` / `thermal[]` / `fused` | `sensing/anchors.fuse` |
| 偏倚敏感性 | `bias_sensitivity[]` | `decision/planner.bias_sensitivity` |
| 误差预算 | `budget.table[]` / `budget.message` | `validation/error_budget` |
| 约束 | `plan.constraints[]` / `alternatives[]` | `decision/planner` |

数据由 `scripts/export_ui.py` 生成（同时写 `.json` 与 `.js`，后者是为了 `file://` 下能直接读）。

## 三个设计决定

**1. "不给光"是一张正常卡片，不是错误提示。**
`give_light = false` 时卡片左侧变灰、显示 0 lx 与原因，其余面板照常渲染。
系统拒绝给光是一个**有效结论**，UI 不应该把它画成故障。

**2. 偏倚敏感性必须露出来。**
这是这套系统最容易被误解的地方：单看"置信度 0.97"会以为很准，但把 b 扫一遍就会发现
推荐时点会漂。所以把它做成一条 11 格的横条，而不是塞进 tooltip。

**3. PRC 图用钟点作横轴，不用 τ。**
照护者不关心"距 CBTmin 3.7 小时"，只关心"07:15 开灯"。τ 留在 tooltip / 文档里。
CBTmin 用一条竖线标出，禁光区和无治疗窗用底色标出，这样"为什么不能在那个点给光"一眼可见。

## 照护者操作台（交互）

除展示之外，界面还支持**反向输入**：照护者录入患者状态、用药变化，或直接下达给光指令。
实现在 `ui/interaction.js`，入口是 `index.html` 里的「照护者操作台」一节。

### 三组输入

| 组 | 字段 | 影响 |
|---|---|---|
| ① 患者状态 | 睡眠时长、夜间觉醒次数、日间嗜睡、傍晚激越、离床/跌倒 | 只做记录与摘要，导出后供后端重算 |
| ② 用药变化 | 新增镇静药、β 阻滞剂、抗精神病药、房颤、备注 | **直接切换状态机**：镇静药/抗精神病药 → S5，房颤 → S7，β 阻滞剂 → 心率通道降权 |
| ③ 手动给光 | 起止时刻、照度、光谱 | 覆盖系统建议，触发即时约束校验 |

### 校验规则（只做时间域硬约束）

| 约束 | 来源 | 判定 |
|---|---|---|
| 与睡眠段重叠 | `config.planner.sleep_padding` | 禁止 |
| CBTmin 邻域 | `config.planner.safety_zone`（±1.7 h） | 禁止 |
| 无治疗窗 | `config.planner.dead_zone`（6.7–12.7 h） | 禁止 |
| 后移段距就寝 | `config.planner.delay_to_bedtime`（3 h） | 禁止 |
| 单次剂量上限 | `config.planner.max_executable_dose`（1.5 kEDI·h） | 禁止 |
| 夜间光谱照度 | `config.safety.night_illuminance_cap`（10 kEDI） | 禁止 |

**阈值一律从 `sample_plan.json` 的 `config` 读取**，不在 JS 里写死——否则 `config.py` 一改，前端就漂移。
`max_executable_dose` 已随 A1 移进 `config.PlannerParams`，前端直接读 `PL.max_executable_dose`；
旧 payload 缺该键时回退 1.5，保证不重新导出 `sample_plan.json` 也能跑。

### 刻意不做的事

**不在前端重算 PRC 相移。** 校验只回答"这个时点在时间域上允不允许"，不预测"能移多少小时"。
相移预测是 `decision/prc_model.py` 的职责，前端复刻一份必然漂移。

代价是：照护者手动指定的时点，界面只能说"约束通过"，不能说"预计前移 0.4 h"。
要得到后者，把导出的 JSON 交给后端重跑。

### 导出的数据契约

```json
{
  "schema": "adlight.caregiver-input/1",
  "subject": { "pid": "SYN-001", "date": "2026-11-30" },
  "patient_state": { "sleep_hours": 7.5, "awakenings": 6, "daytime_sleepiness": 4,
                     "agitation": "none", "night_event": false },
  "medication": { "sedative_new": false, "beta_blocker": false,
                  "antipsychotic_change": false, "atrial_fibrillation": false, "note": "" },
  "manual_command": { "start_clock": "07:00", "end_clock": "07:30", "duration_min": 30,
                      "illuminance_kedi": 2.3, "dose_kedi_h": 1.15, "spectrum": "morning" },
  "precheck": { "state": "S3", "blocked": false, "issues": [] },
  "base_plan": { "give_light": true, "clock": { "...": "..." }, "dose_kedi_h": 1.15 }
}
```

`manual_command` 为 `null` 表示未启用覆盖。`precheck.blocked = true` 时**不应执行**。

### 本地保存

输入按 `adlight:caregiver:<pid>:<date>` 存在浏览器 localStorage，不上传。
换患者或换日期会读不到旧输入，这是有意的——避免把昨天的用药状态带到今天。

### 验证

```bash
node ui/check_logic.js
```

用最小假 DOM 跑 8 个场景（正常时段、CBTmin 邻域、无治疗窗、睡眠段内、剂量超限、
镇静药 S5、房颤 S7、未启用覆盖），验证每条硬约束确实被触发。全部通过才提交。

## 尚未做

- 移动端适配只做了宽度断点，没有真机验证
- 没有接后端：数据是静态快照，刷新要重跑 `export_ui.py`
- 没有多语言
- 没有无障碍（对比度、键盘导航）审查
- **交互输入还不能驱动后端重算**：`cli.py` 尚无 `--input` 参数，导出的 JSON 目前需人工转交

## 怎么改

改 `ui/app.js` 的渲染函数即可，不要改数据结构——JSON 结构是 `cli.assemble` 的契约，
改结构要连带改 `scripts/export_ui.py` 与本文档的表格。
