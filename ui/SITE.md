# 站点结构说明 · 子站接入契约

BME1101 中期 · 《面向阿尔茨海默病居家患者的准闭环自适应光疗系统》
本站为**树形结构**：总网页只放全局与入口，各支正文在各自页面里单独做。

---

## 1. 树长什么样

```
00 总览   /                        首屏论点 + 三个数字 + 演示入口 + 七张入口卡
├ 01 背景   /modules/background/   接口预留
├ 02 问题   /modules/problem/      接口预留
├ 03 方案   /modules/architecture/ 已成页：设计依据 / 四层 / PRC 反解 / 待补四块
├ 04 创新   /modules/innovation/   接口预留
├ 05 验证   /modules/validation/   接口预留
├ 06 计划   /modules/plan/         已成页：完成情况 / 十二月排期 / 风险
└ A  附录   /modules/appendix/     接口预留，不进阅读路径

旁路：控制面板 /demo/               独立子站，不属于七支，不进阅读路径
         ├ 今日 /demo/today/        操作界面：今日建议 / 今日数据 / 输入与光照 / 曲线 / 导出
         └ 全部数据 /demo/data/     70 名参与者 × 6 指标，性别 × 指标切换，按年龄组降序（真实数据不入库，本地导出后查看）
```

阅读顺序＝树的深度优先：总览 → 01 → 02 → … → 06；附录只用来查证。
03 方案这一支是**合并页**：它既是“介绍”（为什么是时点），也是“正文”（四层、PRC、待补判据）。

> 上面是概念路径。**实际链接一律写到 `index.html`**（如 `modules/architecture/index.html`）：直接双击打开时，以 `/` 结尾的地址会被浏览器当成目录，弹出白底的文件列表。

---

## 2. 这一版有什么

| 文件 | 作用 |
|---|---|
| `index.html` | **总网页**：首屏（主张 + 24 h 相位盘）、三个数字、控制面板入口、七张入口卡（03 为加宽卡）、内嵌的**照护者操作台** |
| `modules/architecture/index.html` | **系统方案**：3.1 设计依据 / 3.2 四层与两条数据流 / 3.3 PRC 与反解 / 3.4 待补四块 |
| `modules/plan/index.html` | **计划**：已完成/未完成、四周甘特、关键节点、四条风险 |
| `demo/index.html` | 跳转页：进入控制面板直接到「今日」，带手动入口兜底 |
| `demo/today/index.html` | **今日**：操作界面本体（建议／指标／输入与光照／曲线／导出） |
| `demo/today/data.js` | 数据源：`TODAY_DATA`（空）与 `TODAY_SAMPLE`（示例），真实数据只改这里 |
| `demo/today/today.js` | 近 15 日曲线、悬停提示、事件日志（`TODAY.logEvent`） |
| `demo/today/plan.js` | **plan 快照**：结论 / 分型 / 锚点 / PRC / 偏倚 / 约束 / 预算 / 六指标，`scripts/export_ui.py --target demo` 的产物契约（同目录 `plan.json` 为同源 JSON） |
| `demo/today/card.js` | 今日卡片 + 六指标 + 「为什么」渲染（全部读 `plan.js`） |
| `demo/today/io.js` | 输入与光照控制：开关、强度轴、光色轴、校验与操作记录 |
| `demo/data/index.html` | **全部数据**：性别 × 指标切换的表格子站 |
| `demo/data/dataset.js` | 数据集：仓库内为空占位（真实数据不入库；本地从 xlsx 导出后覆盖，导出脚本未入库） |
| `demo/data/dataview.js` | 表格渲染：动态列，总表/单指标两种视图 |
| `demo/today/export.js` | 导出：记录 JSON、图表 PNG + JSON |
| `sample_plan.json` / `sample_plan.js` | 总站样本 payload（`window.__PLAN__`），`scripts/export_ui.py` 生成 |
| `app.js` | 照护者操作台渲染：今日卡片 / PRC / 锚点 / 偏倚 / 预算 / 约束 |
| `interaction.js` | 照护者操作台交互：状态／用药／手动指令录入、时间域校验、导出 |
| `styles.css` | 照护者操作台样式：只写 `.caregiver-console` 作用域，与 site.css 外壳共存 |
| `slot.html` | 接口占位页：显示“要装什么、谁负责、怎么接” |
| `assets/site.config.js` | **唯一事实源**：树、状态、负责人、每支的问题与大纲、页内锚点、`demo` 对象 |
| `assets/site.js` | 左栏生成（含 `data-root` 相对前缀、控制面板旁路入口）、抽屉、进度条、入场、锚点高亮、占位页填充 |
| `assets/site.css` | 全站样式；子页与总页共用，断点 1290 / 1180 / 1080 / 900 / 760 / 640 / 560 |
| `assets/fig-dial.svg` | 24 h 相位盘 |
| `assets/fig-prc.svg` | 相位反应曲线 |
| `scripts/make_figures.py` | 报告插图生成脚本：`figures/fig-prc.svg`、`figures/fig-dial.svg`，并同步复制到 `docs/00-report/assets/` |
| （无） | 旧文档引用过的 `tools/make_plan_js.py`、`tools/check_site.py`、`draw_tree.py` 均未入库，不再列出；plan 快照由 `scripts/export_ui.py` 生成 |

预览：直接双击 `index.html`。也可 `python -m http.server 8000`。

---

## 3. 接入一个子站：五步

1. 建目录 `modules/<id>/`，入口 `index.html`；`<id>` 用配置里已有的 id。
2. 复制 `modules/architecture/index.html` 当模板：它已经带好 `data-root="../../"`、左栏容器、返回链接。
3. 子页只写正文，**不要**写顶栏/侧栏/面包屑/页脚；样式与脚本用 `../../assets/…`。
4. 改 `assets/site.config.js`：该节点 `path` 改为 `modules/<id>/`，`status` 改为 `"ready"`；若正文有节，补 `sections`（页内锚点）。
5. 把 `index.html` 里对应卡片的 `href` 改成同一个 path，`tag` 从“接口预留”改成“已成页”。

接入后人工按上面五步核对；历史引用的 `tools/check_site.py` 未入库，目前靠人工检查。

---

## 4. 七条契约

1. **路径只能相对。** 子页在 `modules/<id>/`，资产写 `../../assets/…`；页面 `<html data-root="../../">`，左栏据此拼链接。
2. **导航归壳，正文归页。** 导航全部由 `site.config.js` 生成；改树只改一个文件。
3. **不引第二套样式。** 不引 reset、不引外部字体、不写全局 `body{}` / `h1{}` / `*{}`。
4. **一条分支一个固定 URL**，页内用锚点（`#prc` 之类）；不要用 `#/` 哈希路由。
5. **零外部依赖。** 不用 CDN、不调接口；断网能开。`demo/today/io.js` 会把照护者输入存在 localStorage（键 `adlight:caregiver:<pid>:<日期>`，仅本机，不上传）；隐私模式或存储被禁时静默降级为不保存，不抛异常。
6. **能回上一级。** 子页顶部有 `← 返回总览`；配置里必须有这个节点。
7. **链接写全文件名。** 一律 `…/index.html`，不要 `…/`——`file://` 下目录会被当成文件列表打开（白屏）。历史引用的 `tools/check_site.py` 未入库，这条靠人工检查。

---

## 5. 状态语义

| status | 左栏 | 卡片 | 含义 |
|---|---|---|---|
| `ready` | 无标记 | “已成页”，指向真实页面 | 该支已成页 |
| `soon` | `待建` | “接口预留”，指向 `slot.html` | 接口已留，正文未建 |

页内还可以有“待补块”（如 03 的 3.4）：整页已成、局部待补时用它，比留空白页诚实。

---

## 6. 控制面板（与七支分开）

- 位置：`/demo/`，配置里是独立的 `demo` 对象，**不属于 `tree`**，所以不进七支、也不进阅读路径。
- 入口：总页 KPI 与七支卡片之间的一条虚线横幅；左栏在“总览”之后单独一行，带 `▷`。两者都**直达** `/demo/today/`，中间不再有一层菜单。
- `/demo/` 本身只是跳转页（`location.replace("today/")` + 手动链接兜底），直接输入这个地址也不会停在空页面上。
- 结构：单模块阶段不设“方块大厅”。等出现第二个模块（分型／处方／事件）时，再把 `/demo/` 换回方块网格，并让默认模块仍可直达。
- 外壳：全屏、无左栏，顶部只有「返回总览 / 标题 / 状态」。子模块沿用同一套外壳（`.demo-bar`），不要再画导航。

### 今日（`/demo/today/`）

- 自上而下：**今日卡片（结论 + 分型 + 约束摘要）** → 六个今日指标 → **「为什么」折叠区**（锚点 → 分型 → PRC → 约束/备选 → 误差预算）；**偏倚敏感性单独成块、常驻可见**，不放进折叠区→ 输入与光照控制 → 记录导出 → 15 日曲线 → 图表导出。
- 卡片里「给光 / 不给光」由 `plan.give_light` 决定：不给光时整块变灰、写 0 lx 与原因（`plan.reason` + `state.code/note`，一律取 payload 真实字段），不弹错。
- 「为什么」默认折叠，`<details>` 一点即开；偏倚条放在这一屏（按评审意见从第一屏移下来）。
- 今日建议由 `card.js` 现算（`TODAY.advice`）：结论取 payload 的分型与 `plan.give_light`，给光时点、剂量与单日上限直接来自 `plan` 节与 `config`；没有单独的函数 `renderAdvice()`。
- 输入与光照控制（`io.js`，不加边框、不封装）：患者状态／用药量是可以直接打字进去的行，记为事件、不并入基线；光照是开关 + 强度轴（0–10 klx）+ 光色轴（2000–6500 K）。这是直接控制，不经过处方门控，夜间给光仍走三级确认。
- 数值范围校验：睡眠 0–24 h、觉醒 0–30 次，越界 → 黄框 + 确认框（「重输」清空／「确认」保留）。结构化字段没有“格式错”。
- **时间域预检**（io.js）：给光起止时刻 → 实时跑 6 条硬约束（CBTmin 邻域 / 无治疗窗 / 距就寝 / 夜间上限 / 剂量上限 / 睡眠重叠）；「睡眠重叠」用 payload `context.sleep_end_t` + `config.planner.sleep_padding` 校验。任一条不过则拦截（blocked）、光照开关禁用。阈值全部来自 plan.config（含 `planner.max_executable_dose`），不硬编码。
- 越界确认框只负责数值范围的二次确认，保存后不重算建议；建议始终来自 payload 的 plan 节。
- 两处导出（`export.js`，点了直接下载，右下角提示）：  - 输入区与图表之间：**记录 JSON**（`today-<日期>.json`，schema `adlight.caregiver-input/1`；`<日期>` 取 payload 的 `plan.date` → `meta.generated` → 本机当天），含今日指标与基线差、建议、手填两行、光照设置、以及带时间戳的操作时间线（`changes`）。
  - 图表下方：**图表导出**，每张图各出一份 `PNG`（2× 位图，SVG→Canvas）与 `chart-<序号>-<标题>-<日期>.json`（schema `bme1101.ops.chart.v1`，含 15 天数值、基线、色带）。
  - 想验证导出内容而不下载：控制台执行 `TODAY_EXPORT.buildRecord()` / `TODAY_EXPORT.buildChart()`。
- 曲线数据只认一个文件：`demo/today/data.js` 的 `TODAY_DATA`（`series` 14 天 + `today` 当天）。注意：只要 `plan.js`（demo:true）在，曲线就恒用 `TODAY_SAMPLE` 示例序列并挂合成数据横幅——`?sample=1` 参数只在未加载 plan.js 时才有意义；真实数据接入时只改 data.js 并同步移除 plan.js 的 demo 标记。
- 六指标中 payload 未提供的字段（效率 / WASO / 小睡 / 振幅 / 缺失率）按演示默认值展示并打「演示」标（card.js），见 `scripts/export_ui.py` 的 metrics 注释。
- **全部数据**已拆成独立子站 `/demo/data/`：性别 ×（总表 + 6 指标）切换，数据来自 `dataset.js`（70 人）。今日页只留一行入口。真实数据不入库，仓库内的 `dataset.js` 是空占位；本地从 xlsx 导出后覆盖即可查看（导出脚本未入库）。

### 照护者操作台（内嵌总页）

- 位置：`index.html` 末尾「操作台 / CONSOLE」一节，按 `sample_plan.js → app.js → interaction.js` 顺序加载（样式 `styles.css`，只写 `.caregiver-console` 作用域，与 site.css 外壳共存；ea87bc8 时代的入口自此恢复）。
- 内容：今日卡片 / PRC 曲线 / 相位锚点 / 偏倚敏感性 / 误差预算 / 约束，以及三组输入（患者状态、用药变化、手动给光指令）与即时时间域校验；输入只存本机浏览器，导出 JSON 供后端重算。

---

## 7. 明确不做的事

- 不做后台、登录、CMS、构建工具；
- 正文不用 iframe 嵌子站；
- 不把分支正文复制回总页——总页只放全局与入口；
- 控制面板不塞进某一支的正文，独立成 `/demo/`；
- 面板数据必须标注来源：合成/示例数据必须挂标注（今日页恒为合成数据）；payload 未提供的六指标字段打「演示」标，不冒充后端数据。

---

## 8. 部署

静态托管即可（GitHub Pages / Vercel / Netlify），站点根目录是 `ui/`，`index.html` 为入口。
全部相对路径，放在项目页子路径（`/仓库名/`）下也不会 404。


## 断网演示（C5，2026-12-10）

整站与控制面板不依赖网络：样式、脚本、SVG 与数据全部本地相对路径，
`ui/sample_plan.js` 用 `window.__PLAN__` 而非 `fetch`，`file://` 双击即可走完
「今日卡片 → 分型 → 指标 → 偏倚敏感性 → 照护者输入 → 校验 → 导出 JSON」。
验收步骤与静态核对命令见 `docs/50-ui/offline-demo.md`，3 分钟演示脚本见
`docs/50-ui/demo-script.md`。`node ui/check_logic.js` 全部通过（**人工运行**；CI 流水线无 node，不自动跑）。
