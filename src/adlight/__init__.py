"""adlight —— 面向 AD 患者昼夜节律的准闭环光疗决策工具箱。

包结构按中期汇报的四层架构分区（3.1 节）：

===== ==========================================================
层     模块
===== ==========================================================
感知   :mod:`adlight.sensing`  io / quality / phase / anchors / thermal / readers
决策   :mod:`adlight.decision` prc（状态机） / prc_model（双高斯 PRC） /
                               planner（给光点反解） / gates / phenotyping / state_machine
执行   :mod:`adlight.execution` light（光参数与夜间三级确认）
反馈   :mod:`adlight.feedback`  records（事件、依从性、相移代理）
===== ==========================================================

另有 :mod:`adlight.validation`（指标与误差预算）、:mod:`adlight.simulate`（仿真）、
:mod:`adlight.cli`（命令行）。

历史模块 ``adlight.io`` / ``adlight.quality`` / ``adlight.metrics`` / ``adlight.phase``
保留为兼容层，内部转发到新位置。
"""

__version__ = "0.2.0"

__all__ = ["__version__"]
