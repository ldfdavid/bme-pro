"""兼容层：模块已迁至 :mod:`adlight.sensing.phase`。

除了包级转发，这里还把子模块注册进 ``sys.modules``，
使 ``from adlight.phase.ekf import ...`` 这类旧写法继续可用。
新代码请直接 ``from adlight.sensing.phase import ...``。

注意：``adlight.sensing.phase.cosinor`` 这个名字在包级被**函数**占用
（``from .cosinor import cosinor``），所以这里必须用 importlib 取回**模块**，
不能直接引用包属性。
"""

import importlib
import sys

from ..sensing.phase import *  # noqa: F401,F403

cosinor = importlib.import_module("adlight.sensing.phase.cosinor")
ekf = importlib.import_module("adlight.sensing.phase.ekf")

sys.modules[__name__ + ".cosinor"] = cosinor
sys.modules[__name__ + ".ekf"] = ekf

# 为什么要把子模块塞回 sys.modules：仅靠 ``from ..sensing.phase import *``
# 只透传了函数与类，``from adlight.phase.ekf import ...`` 这类旧写法需要
# 一个真实的模块对象；包属性被函数占用（见上方 docstring），所以必须走
# importlib 而不是直接引用属性。
