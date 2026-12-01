"""兼容层：模块已迁至 :mod:`adlight.sensing.io`。

保留此文件是为了让既有脚本与测试的 ``from adlight import io`` 继续可用。
新代码请直接 ``from adlight.sensing import io``。
"""

from .sensing.io import *  # noqa: F401,F403

# 为什么用 ``import *`` 转发：兼容模块与真实模块的符号集合永远一致，
# 新增符号自动透传，不需要手工维护导出列表（ADR-0001 的兼容层约定）。
