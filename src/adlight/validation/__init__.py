"""验证层：评价指标与误差预算。

对应中期汇报第五章。

- :mod:`adlight.validation.metrics`     指标原语（相位误差、覆盖率、错误给光率、IS/IV/RA）
- :mod:`adlight.validation.indicators`  表 4 判定指标与**按分型分层**报告
- :mod:`adlight.validation.error_budget` 随机误差 vs 系统偏倚的误差预算
- :mod:`adlight.validation.synthetic`   合成数据（仅作管线与下限验证）
"""

from . import error_budget, indicators, metrics, synthetic  # noqa: F401

__all__ = ["error_budget", "indicators", "metrics", "synthetic"]

# 为什么包级把这四个模块全部导入：它们只依赖 numpy 或纯标准库，
# 没有可选依赖；sensing 层则因为 io/readers 依赖 pandas（可选依赖，
# 见 readers 模块 docstring）而刻意不在包级导入，两者口径一致。
