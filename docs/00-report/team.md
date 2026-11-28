# 团队分工与分区 owner

对应中期汇报表 5。仓库按**层**划分 owner，避免同一个 PR 里两个人改同一文件。

| 成员 | 角色 | 主责区 | 代码路径 |
|---|---|---|---|
| A | 项目负责人 / 系统设计 | `docs/`, `config.py`, 状态机 | `src/adlight/config.py`、`decision/state_machine.py` |
| B | 数据处理与算法仿真 | 感知层 + 验证 | `sensing/`、`validation/`、`scripts/` |
| C | UI/UX 与前端原型 | 照护者终端 | `ui/`、`docs/50-ui/` |
| D | 文献调研与报告统筹 | 文献与文档 | `docs/10-literature/`、`docs/00-report/` |

## 提交纪律

1. 一个 PR 只动一个层（`sensing` / `decision` / `execution` / `feedback` / `ui` / `docs`）
2. 改行为必须同时改对应层文档，否则不合入
3. 参数只在 `config.py` 改，并注明来源类型（LIT / SET / CONS）
4. 新增"设定值"必须能被敏感性分析扫到

## 答辩分工（对应表 5）

- A：系统与算法总述
- B：代码、预处理、防误判
- C：照护者如何使用
- D：光疗为何有效、节律与 AD 关系
