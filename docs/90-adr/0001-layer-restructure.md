# ADR-0001 按四层重构包结构，保留兼容层

- 状态：已采纳
- 日期：2026-11-28
- 影响层：全部

## 背景

原包是扁平的 `adlight/{io,quality,phase,metrics,decision,simulate}.py`。文档里已经按
"感知 / 决策 / 执行 / 反馈"四层描述系统，代码却按实现类型分文件，两者对不上，
新同学要花时间才能把报告章节和代码对上。

## 决定

按层重建目录，并把旧路径保留为兼容层：

```
adlight/
├─ sensing/   io, quality, phase/, anchors, thermal, readers
├─ decision/  prc, prc_model, planner, gates, phenotyping, state_machine
├─ execution/ light
├─ feedback/  records
└─ validation/ metrics, indicators, error_budget, synthetic
```

`adlight.io` / `adlight.quality` / `adlight.metrics` / `adlight.phase` 保留为转发模块，
`adlight.phase` 额外把子模块注册进 `sys.modules`，使 `from adlight.phase.ekf import ...` 继续可用。

## 理由

- 报告怎么写，代码就怎么分；评审时能逐节对照
- 层的边界可以靠 import 方向检查：`sensing → decision → execution → feedback` 单向
- 兼容层让既有脚本、既有测试零改动（除两处 import 路径），重构风险可控

## 代价

- 多了一层转发，IDE 里跳转会多一跳
- 两个 PRC 实现并存（`prc.py` 正弦占位 + `prc_model.py` 双高斯），需要文档说清用途

## 验证

`python -m unittest discover -s tests -t tests` 全绿（71 项），旧 import 路径逐条验证。
