"""反馈层：事件、依从性、相移代理与照护者反馈。

对应中期汇报 3.8 节。连续序列与稀疏事件必须分开记。
"""

from .records import (
    Adherence,
    CaregiverFeedback,
    Event,
    PhaseProxy,
    adherence_response,
)

__all__ = ["Event", "Adherence", "PhaseProxy", "CaregiverFeedback", "adherence_response"]
