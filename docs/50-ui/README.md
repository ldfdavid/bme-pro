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

## 尚未做

- 移动端适配只做了宽度断点，没有真机验证
- 没有接后端：数据是静态快照，刷新要重跑 `export_ui.py`
- 没有多语言
- 没有无障碍（对比度、键盘导航）审查

## 怎么改

改 `ui/app.js` 的渲染函数即可，不要改数据结构——JSON 结构是 `cli.assemble` 的契约，
改结构要连带改 `scripts/export_ui.py` 与本文档的表格。
