"""真实数据分层指标（plan.md B4）。

运行::

    uv run python scripts/stratify_real.py --data ../BME-pro/data

`data/` 不入库（见 `.gitignore`），需要把公开数据集的
``Sleepmat_Watch_Data/<pid>/`` 放在 ``--data`` 指向的目录下；不给参数时
依次试环境变量 ``ADLIGHT_DATA`` 与仓库内 ``data/``。

做什么
------
对每个受试者：

1. 从 ``Sleep_state.csv`` 提主睡段（≥2 h）与日间小睡，算睡眠效率、WASO、觉醒次数、
   睡眠中点；
2. 从 ``ScanWatch_Steps.csv`` 重采样成逐小时步数，算 M10/L5/RA（前 60% 为基线、
   后 40% 为当前）；
3. 用 ``decision.phenotyping.phenotype`` 三分型，方向按**队列中位数**做参照
   （真实数据无 CBTmin 真值，只能给「相对队列」的方向）;
4. 把逐夜「行为族 CBTmin 代理」相对本人多夜中位数的离散度作为误差，
   喂给 ``validation.indicators.stratify`` 分层报。

必须写进报告的三个限制
----------------------
- 参照是**本人中位数**，不是真值：表里的「误差」是夜-夜离散，不是精度；
- 真实数据没有皮温、没有处方链路，所以覆盖率 / 错误给光率 / 窗口命中率在表里
  是 NaN，不能拿合成数据的数字替代；
- 受试者数少、每层 n 很小，分层只作描述，不做显著性结论（见
  ``docs/30-validation/README.md`` 的「分析单位」一节）。

输出：``outputs/real_stratify.csv``（逐人）、``outputs/real_stratify_summary.csv``
（总体 + 分层）。逐夜有效性门（``decision.gates.validity_gate``）的原因码计数
经 ``realdata.night_stats`` 的 ``diagnostics`` 出参收集，作为 ``gate_*`` 新列
追加在两张 CSV 里（逐人表每人一行的计数；汇总表只在「总体」行给全队列合计，
分层行留空——原因码按夜计数，不按分型分层报）。DELETE 夜已被剔除，不进任何
锚点统计；FLAG 夜进入但带标记。

失败时不创建 ``outputs/`` 目录：只有成功产出后才 mkdir；无受试者时给出明确
提示并 exit 1。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adlight.sensing import readers  # noqa: E402
from adlight.sensing.anchors import circular_median, _wrap_pm  # noqa: E402
from adlight.validation import indicators, realdata  # noqa: E402

OUT = ROOT / "outputs"

# 逐夜有效性门原因码 → CSV 新列名（diagnostics 出参的键，':' 换 '_'）
GATE_KEYS = {
    "accept": "gate_accept",
    "flag": "gate_flag",
    "delete": "gate_delete",
    "reason:not_worn": "gate_not_worn",
    "reason:fault": "gate_fault",
    "reason:impossible": "gate_impossible",
}


def _gate_columns(diagnostics: dict) -> dict[str, int]:
    """把夜级原因码计数摊平成 CSV 新列（缺键记 0，保证每行列齐全）。"""
    return {col: int(diagnostics.get(key, 0)) for key, col in GATE_KEYS.items()}


def _data_root(cli_value: str | None) -> Path:
    if cli_value:
        return Path(cli_value)
    env = os.environ.get("ADLIGHT_DATA")
    if env:
        return Path(env)
    return ROOT / "data"


def _hourly_steps(participant) -> np.ndarray:
    """把扫描表重采样成连续的小时步数序列（NaN 表示缺测）。"""
    st = participant.steps()
    if st.empty:
        return np.empty(0)
    s = st.set_index("Steps Timestamp")["Steps"]
    idx = pd.date_range(s.index.min().floor("h"), s.index.max().ceil("h"), freq="h")
    return s.reindex(idx).to_numpy(dtype=float)


def _error_series_minutes(nights: list[realdata.NightStats]) -> list[float]:
    """逐夜 CBTmin 代理相对本人多夜中位数的圆周绝对差（min）。"""
    if len(nights) < 3:
        return []
    ref = circular_median([n.cbtmin_proxy for n in nights])
    return [abs(_wrap_pm(n.cbtmin_proxy - ref, 24.0)) * 60.0 for n in nights]


def main() -> None:
    ap = argparse.ArgumentParser(description="真实数据分层指标（B4）")
    ap.add_argument("--data", help="RESILIENT 数据根目录（含 Sleepmat_Watch_Data/）")
    ap.add_argument("--limit", type=int, help="只跑前 N 个受试者（调试用）")
    args = ap.parse_args()

    root = _data_root(args.data)
    data_dir = root / "Sleepmat_Watch_Data" if (root / "Sleepmat_Watch_Data").exists() else root
    if not data_dir.exists():
        raise SystemExit(
            f"找不到数据目录 {data_dir}。数据不入库，请用 --data 指向本地副本"
            "（例如 ../BME-pro/data）或设 ADLIGHT_DATA。"
        )

    participants = readers.discover(data_dir)
    if args.limit:
        participants = participants[: args.limit]
    if not participants:
        raise SystemExit(
            f"未在 {data_dir} 下发现任何受试者目录（预期每个子目录都含 "
            "Sleep_state.csv，即 Sleepmat_Watch_Data/<pid>/ 结构）。如果 "
            "--data 指向的是只含文档/表格的数据根（例如 data/ 本身），请改指"
            "包含 Sleepmat_Watch_Data/ 的目录，或检查 ADLIGHT_DATA 环境变量。"
            "未创建输出目录，退出码 1。"
        )
    print(f"数据目录 {data_dir}，发现 {len(participants)} 位受试者")

    rows = []
    for p in participants:
        try:
            state = p.sleep_state()
            steps = _hourly_steps(p)
        except Exception as exc:  # 数据损坏 / 缺文件：跳过并计数
            print(f"  {p.pid}: 读取失败（{exc}）")
            continue
        # 逐夜有效性门的原因码计数：night_stats 的 diagnostics 出参，
        # 原样透传给 subject_summary（其 diagnostics 键），最后进 SubjectResult
        diag: dict[str, int] = {}
        nights = realdata.night_stats(state, diagnostics=diag)
        if not nights:
            print(f"  {p.pid}: 无 ≥2 h 主睡段，跳过")
            continue
        naps = realdata.nap_minutes_per_day(state, nights)
        ra_base, ra_cur = realdata.split_ra(steps)
        mid, spread = realdata.sleep_midpoint(realdata.build_nights_list(nights))
        subj = realdata.subject_summary(p.pid, nights, naps, ra_base, ra_cur,
                                        diagnostics=diag)
        subj["n_days"] = int(round(len(steps) / 24)) if len(steps) else 0
        subj["_nights"] = nights
        subj["_naps"] = naps
        subj["_ra_base"] = ra_base
        subj["_ra_cur"] = ra_cur
        rows.append(subj)

    if not rows:
        raise SystemExit(
            "没有可用受试者（全部读取失败或无 ≥2 h 主睡段），未创建输出目录，"
            "退出码 1。"
        )

    cohort_cbtmin = circular_median([realdata.base_cbtmin(r["_nights"]) for r in rows])
    print(f"队列 CBTmin 代理中位数 = {cohort_cbtmin:.2f} h（UTC）\n")

    subjects = []
    out_rows = []
    for r in rows:
        cls = realdata.classify(
            r["pid"],
            r["_nights"],
            r["_naps"],
            r["_ra_base"],
            r["_ra_cur"],
            cohort_cbtmin,
        )
        errs = _error_series_minutes(r["_nights"])
        diag = r.pop("diagnostics", {})
        # 最小接线：subject_summary 的 diagnostics 出参透传进 SubjectResult，
        # indicators 的聚合函数不读取该字段（行为不变），仅由本脚本负责计数入表
        subjects.append(
            indicators.SubjectResult(
                pid=r["pid"],
                phenotype=cls["phenotype"],
                errors_min=errs,
                diagnostics=diag,
            )
        )
        row = {k: v for k, v in r.items() if not k.startswith("_")}
        row.update(cls)
        row.update(_gate_columns(diag))
        row["err_median_min"] = round(float(np.median(errs)), 1) if errs else float("nan")
        out_rows.append(row)

    per_subject = pd.DataFrame(out_rows).sort_values(["phenotype", "pid"])
    OUT.mkdir(exist_ok=True)
    per_subject.to_csv(OUT / "real_stratify.csv", index=False)

    summary = indicators.summarize(subjects)
    cohort_gates = {
        col: sum(int(s.diagnostics.get(key, 0)) for s in subjects)
        for key, col in GATE_KEYS.items()
    }
    flat = []
    flat.append({"层": "总体", **summary["总体"], **cohort_gates})
    for key, vals in summary["分层"].items():
        flat.append({"层": key, **vals})
    summary_df = pd.DataFrame(flat)
    summary_df.to_csv(OUT / "real_stratify_summary.csv", index=False)

    print("分层指标（真实数据；覆盖率/错误给光率/窗口命中率无数据源，记 NaN）")
    print(summary_df.to_string(index=False))
    print(f"\n已输出: {OUT / 'real_stratify.csv'}（{len(per_subject)} 人）, "
          f"{OUT / 'real_stratify_summary.csv'}")


if __name__ == "__main__":
    main()
