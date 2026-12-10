# outputs 生成记录

> 本目录与 `figures/` 都是**生成物**，不是源码。报告里引用的每个数字都要能在这里
> 找到对应的生成命令与数据集口径。
> 代码版本：`fix-review-2026-12-10` 修复分支（PRC 峰位 4.05 / 19.38 h、
> `bias_robust_width = 1.2`、degrade 只按 σ 触发、realdata 切夜统一 readers 口径、
> 小睡分母改为含夜记录天数、validity_gate 接 realdata 逐夜清洗、cli `--demo` 成为
> 真实开关、metrics 错误给光率分母改为期望给光日）。
> 下表按**是否在本分支内重跑**分两类：标「2026-12-10 重跑」的由该分支代码重新生成；
> 标「沿用 main」的在本分支内文件与代码口径都未变，只做复核，没有重跑。判定依据是
> `git diff --name-status origin/main..HEAD -- outputs/ figures/ ui/ docs/`。

## 产物清单

| 文件 | 生成命令 | 状态 |
|---|---|---|
| `simulation_summary.csv`、`figures/fig1–fig3` | `uv run python scripts/run_simulation.py` | 沿用 main（本分支未重跑，数值未变，2026-12-10 复核） |
| `sweep_missingness.csv` | `uv run python scripts/sweep_missingness.py` | 2026-12-10 重跑（el 列随 metrics 分母口径更新） |
| `figures/fig4` | `uv run python scripts/sweep_missingness.py` | 沿用 main（本分支内文件未改动，2026-12-10 复核） |
| `sweep_c1c2.csv` / `_agg.csv` | `uv run python scripts/sweep_missingness_c1c2.py` | 2026-12-10 重跑（el 列更新） |
| `coverage_c1c2.csv` / `_agg.csv`、`figures/fig5` | `uv run python scripts/sweep_coverage.py` | 沿用 main（本分支未重跑，数值未变，2026-12-10 复核） |
| `real_stratify.csv` / `_summary.csv` | `uv run python scripts/stratify_real.py --data data` | 2026-12-10 重跑（分层变化，见下） |
| `prc_sensitivity.csv`、`figures/fig6` | `uv run python scripts/sweep_sensitivity.py` | 2026-12-10 重跑（峰位 4.05/19.38 后） |
| `error_budget_7x5.csv` | `uv run python scripts/run_error_budget.py` | 沿用 main（本分支未重跑，数值未变，2026-12-10 复核） |
| `real_cards/*.json`（3 例） | `uv run python scripts/plan_real.py --data <数据根>/Sleepmat_Watch_Data --pids 02d20bbd 031b4af5 0b918943 --tendency typical --out outputs/real_cards` | 2026-12-10 重跑 |
| `ui/sample_plan.json` / `.js` | `uv run python scripts/export_ui.py --tendency early --scenario delayed` | 2026-12-10 重跑；按头注释命令重跑与提交版本逐字节一致（幂等） |
| `ui/demo/today/plan.json` / `.js` | `uv run python scripts/export_ui.py --target demo --tendency early --scenario delayed` | 2026-12-10 新增并生成 |
| `docs/20-layers/decision/prc-curve.svg` | `uv run python scripts/plot_prc.py` | 2026-12-10 重跑（峰位标注 4.05/19.38） |
| `figures/fig-dial.svg`、`fig-prc.svg` | `uv run python scripts/make_figures.py` | 2026-12-10 新增 |

## 数据口径

- RESILIENT 导出快照：`Sleepmat_Watch_Data/` 下 73 个参与者目录，数据**不入库**；
  数据集本身无版本号，以目录清单与 `readers.discover()` 输出为准。
- `<数据根>` 是占位符，仓库不记录任何机器路径。
- `real_stratify*.csv` 的 `gate_*` 六列（accept / flag / delete / not_worn /
  fault / impossible）是逐夜有效性门（`validity_gate`）的原因码计数：逐人表
  每人一行、汇总表只在「总体」行给全队列合计（分层行留空）。
- `gate_flag` / `gate_delete` 全队列为 0 已用本地原始数据复核：73 位受试者的
  1132263 行分期记录中 `state_value` 全部落在 0–3、无 NaN、无 `Start ≥ End`，
  10316 个主睡夜的缺失率全部 <50%，因此逐夜判 ACCEPT 属数据本身规整，不是
  接线失效；DELETE / FLAG 路径由 `tests/test_realdata.py` 的合成 fixture 覆盖。
- `ui/sample_plan.*` 是**演示载荷**：`--scenario delayed` 是显式指定的强制分型，
  真实数据路径（`plan_real.py`）没有 `--scenario`；`--tendency early` 是干预前固有倾向。
- `real_cards/*.json` 全程用真实数据，未用合成数据；三例结果与出口说明见
  [`real_cards/README.md`](real_cards/README.md)。

## 2026-12-10 修复重跑改了什么

1. PRC 峰位按 Khalsa 2003 原文改为 4.05 / 19.38 h（CBTmin 原点）：
   `prc_sensitivity.csv` 27 组数值微调（默认相移 −0.5021 → −0.5025 h，
   最坏组合 −0.2216 → −0.2217 h，σ 单独作用 ≤ 1.2% → ≤ 0.1%）。
2. degrade 只按 σ_tau 触发（`bias_robust_width = 1.2` 对齐）：`0b918943` 的
   σ_tau = 1.01 h < 1.2 h，由 reduced 档回到 normal 档，剂量 0.382 → 1.238
   kEDI·h、目标 −0.25 → −0.50 h；`031b4af5` 剂量 0.383 → 0.382 kEDI·h。
3. realdata 切夜统一 readers 口径、接逐夜有效性门清洗、方向分母统一为逐夜
   离散度 SD、小睡分母改为含夜记录天数：B4 分层 n 变化（stable 55 → 59、
   advanced 9 → 7、delayed 5 → 3），误差中位数 41.5 → 43.0 min，队列 CBTmin
   代理中位数 5.43 → 5.34 h；`gate_*` 原因码列新增。
4. metrics 错误给光率分母改为期望给光日：`sweep_missingness.csv` 与
   `sweep_c1c2*.csv` 的 el 列随之更新（`error_light_rate` 现用 `expected=`
   参数，`prescribed=` 旧名已从脚本移除）。
5. `check_delivery.py` 参数计数断言 42 → 51，并新增机械守卫（README 测试数
   声明 = 实际收集数、全仓 md 禁用旧口径字符串、real_stratify 表头契约）；
   二次修复再补 README 偏倚数字复算断言、旧峰位正则守卫，并把该脚本接入 CI。

## 核对方法

```bash
uv run python scripts/check_delivery.py     # 链接 / 图片 / 未核对标记 / 代码块 / 数值断言
git diff --exit-code outputs/ figures/      # 产物与代码是否一致
```

`figures/*.png` 已在 `.gitattributes` 标记为 binary，重跑不会出现逐行文本 diff。
