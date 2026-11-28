"""兼容层：模块已迁至 :mod:`adlight.sensing.io`。

保留此文件是为了让既有脚本与测试的 ``from adlight import io`` 继续可用。
新代码请直接 ``from adlight.sensing import io``。
"""

from .sensing.io import *  # noqa: F401,F403
