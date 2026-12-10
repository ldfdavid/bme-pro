# figures · 图表统一规范（D7）

## 清单

| 文件 | 内容 | 生成命令 | 对应章节 |
|---|---|---|---|
| `fig1_24h_profiles.png` | 24 h 行为 / 温度剖面 | `uv run python scripts/run_simulation.py` | 5.1 |
| `fig2_phase_tracking.png` | cosinor / EKF 相位跟踪 | 同上 | 5.1 |
| `fig3_activity_heatmap.png` | 活动热图 | 同上 | 5.1 |
| `fig4_error_vs_missingness.png` | 误差—缺失率曲线 | `uv run python scripts/sweep_missingness.py` | 5.2 |
| `fig5_coverage_vs_missingness.png` | 90% 区间覆盖率 | `uv run python scripts/sweep_coverage.py` | 5.2 |
| `fig6_prc_sensitivity.png` | PRC 三参数敏感性（A4） | `uv run python scripts/sweep_sensitivity.py` | 3.5 |

## 统一规则

- **分辨率**：全部 `dpi=200`、`bbox_inches="tight"`；宽度按单栏 / 双栏自适应。
  （与脚本实际一致；`fig6` 的 `sweep_sensitivity.py` 现为 150，属遗留差异，重跑时统一到 200。）
- **字号**：图题 12–13、轴标 11–13、刻度 10–12；同一组图内不混两种字号。
- **单位**：坐标轴一律带单位（h、kEDI·h、°C、min、%），不写「时间」「数值」这类无单位标签。
- **中英文**：图内文字以中文为主，专有名词与符号保留英文/希腊字母（τ、σ、CBTmin、PRC、kEDI），
  不整句英文混排。matplotlib 显式指定中文字体
  `PingFang SC / Heiti TC / Arial Unicode MS`，`axes.unicode_minus=False` 保证负号正常；
  缺字体时退回 DejaVu，曲线不受影响。
- **配色**：主曲线蓝 `#1d4ed8`、对照灰 `#9ca3af`、参考线橙 `#b45309`。
  本项目是光疗相位图，不涉及股价，红涨绿跌的股市配色约定不适用。
- **二进制管理**：`.gitattributes` 已标 `*.png binary`，重跑只产生二进制 diff。

## 复现与核对

所有图都由仓库内脚本生成，无手工截图、无外部数据文件入库。
数字来源见 [`outputs/README.md`](../outputs/README.md)；
重跑后执行 `git diff --exit-code figures/`，有 diff 先查代码或依赖版本，
不要直接覆盖说明文字。
