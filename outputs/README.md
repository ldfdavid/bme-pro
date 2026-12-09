# outputs 生成记录

> 本目录（和 `figures/`）都是**生成物**，不是源码。每次重跑后请更新下表；
> 报告里引用的每个数字都应能在这张表里找到对应的生成命令。

| 文件 | 生成命令 | 生成时 commit | 日期 |
|---|---|---|---|
| `simulation_summary.csv` | `uv run python scripts/run_simulation.py` | `10fd6d2` | 2026-12-06 |
| `figures/fig1_24h_profiles.png` | 同上 | `10fd6d2` | 2026-12-06 |
| `figures/fig2_phase_tracking.png` | 同上 | `10fd6d2` | 2026-12-06 |
| `figures/fig3_activity_heatmap.png` | 同上 | `10fd6d2` | 2026-12-06 |
| `sweep_missingness.csv` | `uv run python scripts/sweep_missingness.py` | `10fd6d2` | 2026-12-06 |
| `figures/fig4_error_vs_missingness.png` | 同上 | `10fd6d2` | 2026-12-06 |

> `sweep_c1c2*.csv` 由 `scripts/sweep_missingness_c1c2.py` 生成，随该脚本所在
> 分支（`b-missingness-c1c2`）一起评审，合入后在表里补行。

## 为什么 2026-12-06 重跑

改动前入库的产物由更早版本的管线产生，与现行代码不同步。重跑后：

- `simulation_summary.csv` 九列中**只有 IS 变化**（AD 0.008 → 0.093、
  正常 0.058 → 0.750），其余 8 列一字不差——变的是计算口径，不是数据；
- `sweep_missingness.csv` 220 行数值全部更新；
- 已查 `docs/`、`figures/`、`README.md`：无一处引用旧 IS，无需回改文档。

新值更符合预期：AD 节律碎片化 → IS 低；旧值 0.008 接近「无节律」，本身可疑。
终稿 5.x 若引用 IS，必须使用新值（0.093 / 0.750）。

## 核对方法

重跑后执行：

```bash
git diff --exit-code outputs/ figures/
```

- 无输出 → 产物与代码一致；
- 有 diff → 要么代码变了，要么环境（字体 / 依赖版本）变了，查明后再提交。

`figures/*.png` 已在 `.gitattributes` 标记为 binary（全仓库 `*.png binary` 规则），
重跑后不会出现逐行文本 diff。
