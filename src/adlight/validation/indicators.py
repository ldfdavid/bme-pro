"""评价指标（对应中期汇报表 4）。

设计要点
--------
1. 统计以**受试者均值**为分析单位：逐日估计自相关，有效样本量约为人数而非天数。
2. 全部指标同时给出**总体值**与**按分型分层值**。
   这一条是本版新增（ADR-0003）：行为锚的偏倚与表型同向，
   总体中位数会把「早醒型的失败」稀释掉，分层之后才看得见。
3. 阈值只用每人前 60% 日历时间定、后 40% 评估，避免自出题。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from typing import Iterable


@dataclass
class SubjectResult:
    """单个受试者的逐日结果。"""

    pid: str
    phenotype: str
    errors_min: list[float] = field(default_factory=list)
    covered: list[bool] = field(default_factory=list)
    wrong_prescriptions: list[bool] = field(default_factory=list)
    anchor_offsets_min: list[float] = field(default_factory=list)
    window_hits: list[bool] = field(default_factory=list)
    degraded_expected: list[bool] = field(default_factory=list)
    degraded_actual: list[bool] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)
    # 逐夜有效性门的原因码计数（realdata.night_stats 的 diagnostics 出参，
    # 经 realdata.subject_summary 的 diagnostics 键透传进来，见
    # scripts/stratify_real.py 的接线注释）。合成数据路径不产生该信息，
    # 保持空 dict；本 dataclass 的聚合函数不读取该字段，行为不变。


def median_phase_error(subjects: Iterable[SubjectResult]) -> float:
    """相对参照的相位偏差中位数（min，先按受试者取中位数再取组中位数）。"""
    per = [median(s.errors_min) for s in subjects if s.errors_min]
    return median(per) if per else float("nan")
    # 为什么先每人中位数、再组中位数（两级聚合）：逐日估计自相关，
    # 把天数当独立样本会虚增有效样本量（docs/30-validation「分析单位」
    # 一节）；两级中位数让每个人都只贡献一票。


def coverage_rate(subjects: Iterable[SubjectResult]) -> float:
    """参照相位落入估计 90% bootstrap 区间的比例。

    .. note::
       参照与估计**同源**时，覆盖率只说明"对参照的覆盖"，
       不代表对真值的置信度——共同的偏倚在相减时被消掉了。
    """
    vals = [c for s in subjects for c in s.covered]
    return sum(vals) / len(vals) if vals else float("nan")
    # 为什么覆盖率按次汇总而不是按人：覆盖是频率量，池化所有区间
    # 判决即得频率估计；与 median_phase_error 的两级处理不矛盾——
    # 一个是分布中心、一个是频率。


def wrong_prescription_rate(subjects: Iterable[SubjectResult]) -> float:
    vals = [x for s in subjects for x in s.wrong_prescriptions]
    return sum(vals) / len(vals) if vals else float("nan")
    # 为什么按次汇总：处方是事件不是连续量，分母是「处方次数」，
    # 每次处方是一次独立决策事件，单位与误差中位数（min）不同。


def anchor_offset_error(subjects: Iterable[SubjectResult]) -> float:
    per = [median(s.anchor_offsets_min) for s in subjects if s.anchor_offsets_min]
    return median(per) if per else float("nan")


def window_hit_rate(subjects: Iterable[SubjectResult]) -> float:
    vals = [x for s in subjects for x in s.window_hits]
    return sum(vals) / len(vals) if vals else float("nan")


def miss_degrade_rate(subjects: Iterable[SubjectResult]) -> float:
    """应降级而未降级（分母：应降级样本）。"""
    num = sum(1 for s in subjects for e, a in zip(s.degraded_expected, s.degraded_actual) if e and not a)
    den = sum(1 for s in subjects for e in s.degraded_expected if e)
    return num / den if den else float("nan")


def false_degrade_rate(subjects: Iterable[SubjectResult]) -> float:
    num = sum(1 for s in subjects for e, a in zip(s.degraded_expected, s.degraded_actual) if (not e) and a)
    den = sum(1 for s in subjects for e in s.degraded_expected if not e)
    return num / den if den else float("nan")
    # 为什么漏降级与误降级必须分开报、不允许合成一个数：代价不对称——
    # 漏降级是安全风险（本应冻结还在给光），误降级只是保守；
    # 验收目标也不同（≤20% / ≤10%，docs/30-validation 表），
    # 合并会把安全信号稀释掉。


def stratify(subjects: Iterable[SubjectResult]) -> dict[str, dict[str, float]]:
    """按分型分层报同样的指标（本版新增）。"""
    by: dict[str, list[SubjectResult]] = {}
    for s in subjects:
        by.setdefault(s.phenotype, []).append(s)
    return {
        p: {
            "误差中位数(min)": round(median_phase_error(gs), 2),
            "覆盖率": round(coverage_rate(gs), 3),
            "错误给光率": round(wrong_prescription_rate(gs), 3),
            "窗口命中率": round(window_hit_rate(gs), 3),
            "n": float(len(gs)),
        }
        for p, gs in sorted(by.items())
    }
    # 为什么每层必须带 n：分层后每组样本变小（ADR-0003 明确列出的代价），
    # 不带 n 的小组指标会被误读成可靠结论——n=3 的 100% 覆盖率
    # 与 n=30 的 100% 完全不是一回事。


def summarize(subjects: list[SubjectResult]) -> dict[str, object]:
    return {
        "总体": {
            "n": float(len(subjects)),
            "误差中位数(min)": round(median_phase_error(subjects), 2),
            "覆盖率": round(coverage_rate(subjects), 3),
            "错误给光率": round(wrong_prescription_rate(subjects), 3),
            "锚点偏移误差(min)": round(anchor_offset_error(subjects), 2),
            "窗口命中率": round(window_hit_rate(subjects), 3),
            "漏降级率": round(miss_degrade_rate(subjects), 3),
            "误降级率": round(false_degrade_rate(subjects), 3),
        },
        "分层": stratify(subjects),
    }
