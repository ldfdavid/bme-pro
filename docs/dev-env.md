# 运行环境

## 最小环境（核心算法）

核心算法**只依赖标准库**，任何 Python ≥ 3.10 都能跑：

```bash
python -m adlight.cli plan --demo
python -m unittest discover -s tests -t tests
```

需要把 `src` 加进路径，或安装为可编辑包：

```bash
pip install -e .
```

Windows PowerShell 临时设路径：

```powershell
$env:PYTHONPATH="src"
```

## 可选依赖

| 依赖 | 用途 | 缺失时的影响 |
|---|---|---|
| pandas | `adlight.sensing.readers` 读 RESILIENT 原始 CSV | 真实数据读不进来，合成数据照常 |
| numpy | `adlight.simulate`、`adlight.sensing.phase`、`adlight.decision.prc`（旧正弦模型） | 这两块不能用；新链路（`prc_model`/`planner`）不受影响 |
| matplotlib | `scripts/run_simulation.py`、`scripts/sweep_missingness.py` 出图 | 两个旧脚本跑不了；`scripts/plot_prc.py` 不需要它（直接写 SVG） |

安装：

```bash
pip install -e ".[data,plot]"
```

## 常见问题

**控制台中文乱码 / UnicodeEncodeError**
Windows 默认 GBK 代码页。`adlight.cli` 已对 stdout 做 `errors="replace"`，
不会崩在打印上；想看到完整字符可先设：

```powershell
$env:PYTHONIOENCODING="utf-8"
```

**`ImportError: Start directory is not importable: 'tests'`**
`unittest` 的发现目录要求从仓库根运行：

```bash
cd bme-pro && python -m unittest discover -s tests -t tests
```

**`ModuleNotFoundError: No module named 'adlight'`**
没有把 `src` 加进 `PYTHONPATH`；见上。

## 数据

原始数据（RESILIENT 队列，72–73 人）**不入库**。放到 `data/Sleepmat_Watch_Data/<pid>/`，
结构与 `data/dictionary/` 里的字段表一致。仓库默认忽略 `data/**`（保留 README 与 dictionary）。
