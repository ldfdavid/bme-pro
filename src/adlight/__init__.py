"""adlight —— 面向 AD 患者昼夜节律的光疗决策工具箱。

模块划分对应报告的五层架构：

- :mod:`adlight.io`       感知/数据层：设备派生量的读入与对齐
- :mod:`adlight.quality`  数据层：质量分级与观测权重 λ
- :mod:`adlight.phase`    决策层：cosinor 基线与门控 EKF 相位估计
- :mod:`adlight.decision` 决策/执行层：PRC 状态机与光处方
- :mod:`adlight.metrics`  评估：相位误差、覆盖率、错误给光率、IS/IV/RA
- :mod:`adlight.simulate` 仿真：带真相位的合成数据与缺失注入
"""

__version__ = "0.1.0"
__all__ = ["__version__"]
