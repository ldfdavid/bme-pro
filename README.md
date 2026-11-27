# adlight

面向阿尔茨海默病（AD）患者昼夜节律干预的**光疗决策工具箱**：从可穿戴设备派生量出发，经过数据质量分级、相位估计、PRC 状态机，最终给出给光处方，并配套一套仿真与评估流程。

## 目录结构

| 路径 | 对应层次 | 作用 |
|---|---|---|
| `src/adlight/io.py` | 感知/数据层 | 设备派生量（活动、体温、心率等）的读入与时间对齐 |
| `src/adlight/quality.py` | 数据层 | 数据质量分级与观测权重 λ |
| `src/adlight/phase/` | 决策层 | `cosinor` 基线拟合与门控 EKF 相位估计 |
| `src/adlight/decision/` | 决策/执行层 | PRC 状态机与光处方生成 |
| `src/adlight/metrics.py` | 评估 | 相位误差、覆盖率、错误给光率、IS/IV/RA |
| `src/adlight/simulate.py` | 仿真 | 带真相位的合成数据生成与缺失注入 |
| `scripts/` | 入口 | 端到端仿真与缺失率扫描 |
| `tests/` | 测试 | cosinor / EKF / 质量分级的单元测试 |
| `figures/`、`outputs/` | 产物 | 脚本生成的图与汇总表 |

## 运行

```bash
pip install numpy pandas matplotlib

python scripts/run_simulation.py      # 14 天正常/AD 仿真，全链路跑通
python scripts/sweep_missingness.py   # 缺失率扫描
```

产物：

- `figures/fig1_24h_profiles.png` — 24 h 平均曲线（活动、体温、心率）
- `figures/fig2_phase_tracking.png` — EKF 相位跟踪与 90% 置信区间
- `figures/fig3_activity_heatmap.png` — 14 天活动热图与睡眠栅格
- `figures/fig4_error_vs_missingness.png` — 误差随缺失率变化
- `outputs/simulation_summary.csv` — 各受试者相位、振幅与 IS/IV/RA
- `outputs/sweep_missingness.csv` — 缺失率扫描结果

## 测试

```bash
python -m pytest tests -q
```
