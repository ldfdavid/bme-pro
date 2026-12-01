"""兼容层：模块已迁至 :mod:`adlight.validation.metrics`。"""

from .validation.metrics import *  # noqa: F401,F403

# 为什么用 ``import *`` 转发：见 adlight/io.py——兼容层零维护成本，
# 真实模块的符号变化自动可见（ADR-0001）。
