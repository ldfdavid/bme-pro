# outputs 生成记录

> 本目录与 `figures/` 都是**生成物**，不是源码。报告里引用的每个数字都要能在这里
> 找到对应的生成命令与数据集口径。
> 代码版本：`local-all-work` 分支，交付提交见本仓库 `git log -1 --oneline`；下列产物均由该次提交对应的代码生成。

## 产物清单

| 文件 | 生成命令 | 日期 |
|---|---|---|
| `simulation_summary.csv`、`figures/fig1–fig3` | `uv run python scripts/run_simulation.py` | 2026-12-06 |
| `sweep_missingness.csv`、`figures/fig4` | `uv run python scripts/sweep_missingness.py` | 2026-12-06 |
| `sweep_c1c2.csv` / `_agg.csv`、`coverage_c1c2.csv` / `_agg.csv`、`figures/fig5` | `uv run python scripts/sweep_missingness_c1c2.py` / `uv run python scripts/sweep_coverage.py` | 2026-12-09 |
| `real_stratify.csv` / `_summary.csv` | `uv run python scripts/stratify_real.py` | 2026-12-09 |
| `prc_sensitivity.csv`、`figures/fig6` | `uv run python scripts/sweep_sensitivity.py` | 2026-12-10 |
| `error_budget_7x5.csv` | `uv run python scripts/run_error_budget.py` | 2026-12-10 |
| `real_cards/*.json`（3 例） | `uv run python scripts/plan_real.py --data <数据根>/Sleepmat_Watch_Data --pids 02d20bbd 031b4af5 0b918943 --tendency typical --out outputs/real_cards` | 2026-12-10 |
| `ui/sample_plan.json` / `.js` | `uv run python scripts/export_ui.py --tendency early --scenario delayed` | 2026-12-10 |
| `docs/20-layers/decision/prc-curve.svg` | `uv run python scripts/plot_prc.py` | 2026-12-10 |

## 数据口径

- RESILIENT 导出快照：`Sleepmat_Watch_Data/` 下 73 个参与者目录，数据**不入库**；
  数据集本身无版本号，以目录清单与 `readers.discover()` 输出为准。
- `<数据根>` 是占位符，仓库不记录任何机器路径。
- `ui/sample_plan.*` 是**演示载荷**：`--scenario delayed` 是显式指定的强制分型，
  真实数据路径（`plan_real.py`）没有 `--scenario`；`--tendency early` 是干预前固有倾向。
- `real_cards/*.json` 全程用真实数据，未用合成数据；三例结果与出口说明见
  [`real_cards/README.md`](real_cards/README.md)。

## 2026-12-10 重跑改了什么

1. `plan_real.py` 的 `missing_rate` 由硬编码 `0.0` 改为按观测日历跨度实算，
   `tendency` 由当次估计自动判改为病史给出（默认 typical）。三卡结论随之变化：
   `0b918943` 由「稳定不给光」变为「微调给光 −0.25 h」。
2. `export_ui.py` 默认 `--scenario auto`（数据驱动），入库演示样例用显式参数生成，
   reason 内目标与 `target_shift` 已自检一致（−0.25 h）。
3. 新增 A4 敏感性 27 组、A5 误差预算 7×5，均由脚本直接算出，无手工填数。

## 核对方法

```bash
uv run python scripts/check_delivery.py     # 链接 / 图片 / 未核对标记 / 代码块 / 数值断言
git diff --exit-code outputs/ figures/      # 产物与代码是否一致
```

`figures/*.png` 已在 `.gitattributes` 标记为 binary，重跑不会出现逐行文本 diff。
