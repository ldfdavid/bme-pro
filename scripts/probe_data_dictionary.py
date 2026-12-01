#!/usr/bin/env python
"""数据字典探查：对 RESILIENT 全量参与者做字段分布统计。

只读 ``data/Sleepmat_Watch_Data/``、``data/summary_stats_per_participant.csv`` 与
``data/Demographics.xlsx``，不修改任何原始数据。输出用于
``data/dictionary/fields.md`` 的「示例/备注」列，并核对 ``summary_stats`` 各列口径。

用法（在仓库根目录执行）：

    uv run python scripts/probe_data_dictionary.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "Sleepmat_Watch_Data"


def num_summary(s: pd.Series) -> str:
    """一个数值列的分布摘要。"""
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return "（空）"
    zero = float((s == 0).mean())
    return (
        f"min={s.min():g} / 中位={s.median():g} / max={s.max():g} / "
        f"nunique={s.nunique()} / 零值={zero:.1%}"
    )


def probe_devices(dirs: list[Path]) -> dict[str, list[pd.Series]]:
    """把各参与者的同名字段合并到桶里，便于全量统计。"""
    buckets: dict[str, list[pd.Series]] = {}
    spec = [
        ("ScanWatch_HR.csv", ["Heart Rate"]),
        ("ScanWatch_Steps.csv", ["Steps"]),
        ("Sleep_physio.csv", ["Heart Rate", "Respiration Rate", "Snoring", "SDNN_1"]),
    ]
    for d in dirs:
        for fname, cols in spec:
            p = d / fname
            if not p.exists():
                continue
            df = pd.read_csv(p)
            for c in cols:
                if c in df.columns:
                    buckets.setdefault(f"{fname}.{c}", []).append(df[c])
    return buckets


def probe_sleep_state(dirs: list[Path]) -> pd.Series | None:
    parts: list[pd.Series] = []
    for d in dirs:
        p = d / "Sleep_state.csv"
        if p.exists():
            parts.append(pd.read_csv(p)["Sleep state"])
    return pd.concat(parts, ignore_index=True) if parts else None


def verify_summary_stats() -> None:
    path = ROOT / "data" / "summary_stats_per_participant.csv"
    if not path.exists():
        print("summary_stats_per_participant.csv 缺失，跳过口径核对")
        return
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["e"] = pd.to_datetime(df["earliest_date"], errors="coerce")
    df["l"] = pd.to_datetime(df["latest_date"], errors="coerce")
    df["span"] = (df["l"] - df["e"]).dt.days + 1
    hit = float((df["num_days"] == df["span"]).mean())
    calc = df["total_records"] / df["num_days"]
    max_dev = float((calc - df["avg_records_per_day"]).abs().max())
    print("\n## summary_stats 口径核对")
    print(f"- 行数：{len(df)}；文件类型：{', '.join(sorted(df['file'].unique()))}")
    print(f"- num_days == (latest - earliest).days + 1 的比例：{hit:.1%}")
    print(f"- avg_records_per_day vs total_records / num_days 最大绝对偏差：{max_dev:.3f}")


def read_xlsx(path: Path) -> tuple[list[str], list[list[object]]]:
    """最小 xlsx 读取器（仅标准库）：返回第一个工作表的（表头, 数据行）。

    - 共享字符串（``t="s"``）还原为文本；布尔（``t="b"``）还原为 bool；
    - 单元格样式为日期格式的数值，按 Excel 1900 日期系统还原为 ``datetime.date``；
    - 其余数值按 int/float 还原；无值的单元格为 None。

    只依赖标准库是为了不引入 openpyxl 依赖（``pyproject.toml`` 归 A 维护）。
    """
    import datetime as dt
    import zipfile
    import xml.etree.ElementTree as ET

    NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as z:
        names = z.namelist()

        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in sroot.iter(f"{NS}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))

        custom_fmt: dict[int, str] = {}
        xf_fmt: dict[int, int] = {}
        if "xl/styles.xml" in names:
            sroot = ET.fromstring(z.read("xl/styles.xml"))
            num_fmts = sroot.find(f"{NS}numFmts")
            if num_fmts is not None:
                for nf in num_fmts.iter(f"{NS}numFmt"):
                    custom_fmt[int(nf.get("numFmtId") or 0)] = nf.get("formatCode") or ""
            cell_xfs = sroot.find(f"{NS}cellXfs")
            if cell_xfs is not None:
                for idx, xf in enumerate(cell_xfs.iter(f"{NS}xf")):
                    fid = xf.get("numFmtId")
                    if fid is not None:
                        xf_fmt[idx] = int(fid)

        def is_date_style(style_idx: str | None) -> bool:
            if style_idx is None:
                return False
            fid = xf_fmt.get(int(style_idx))
            if fid is None:
                return False
            if 14 <= fid <= 22:  # 内置日期/时间格式
                return True
            code = custom_fmt.get(fid, "")
            return any(ch in code.lower() for ch in "ymdh")

        def serial_to_date(serial: float) -> dt.date:
            return dt.date(1899, 12, 30) + dt.timedelta(days=int(serial))

        sheet = [n for n in names if n.startswith("xl/worksheets/") and n.endswith(".xml")][0]
        root = ET.fromstring(z.read(sheet))
        rows: list[list[object]] = []
        for row in root.iter(f"{NS}row"):
            cells: dict[int, object] = {}
            max_col = -1
            for c in row.iter(f"{NS}c"):
                ref = c.get("r") or ""
                letters = "".join(ch for ch in ref if ch.isalpha())
                col = 0
                for ch in letters:
                    col = col * 26 + (ord(ch.upper()) - 64)
                col -= 1
                t = c.get("t")
                v = c.find(f"{NS}v")
                val: object = None
                if v is not None and v.text is not None:
                    if t == "s":
                        val = shared[int(v.text)]
                    elif t == "b":
                        val = v.text == "1"
                    elif t == "inlineStr":
                        isn = c.find(f"{NS}is")
                        val = "".join(x.text or "" for x in isn.iter(f"{NS}t")) if isn is not None else None
                    elif t == "e":
                        val = v.text
                    else:
                        s = v.text
                        try:
                            num = float(s)
                            val = serial_to_date(num) if is_date_style(c.get("s")) else (int(num) if num.is_integer() else num)
                        except ValueError:
                            val = s
                cells[col] = val
                max_col = max(max_col, col)
            rows.append([cells.get(i) for i in range(max_col + 1)])
    header = [str(h) for h in (rows[0] if rows else [])]
    return header, rows[1:]


def probe_demographics() -> None:
    """Demographics.xlsx：231 列逐项探查 + 关键异常确认（供 fields.md 复核）。"""
    path = ROOT / "data" / "Demographics.xlsx"
    if not path.exists():
        print("data/Demographics.xlsx 缺失，跳过 Demographics 探查")
        return
    header, rows = read_xlsx(path)
    n = len(rows)
    print("\n## Demographics.xlsx 探查")
    print(f"- 总列数：{len(header)}；数据行数：{n}")
    print("- 分组列数：人口学 5 / PHQ-9 12 / GAD-7 10 / GDS-15 17 / ACE 基线 96 / ACE 随访 91")

    def col(i: int) -> list[object]:
        return [r[i] if i < len(r) else None for r in rows]

    def describe(vals: list[object]) -> str:
        nonnull = [v for v in vals if v is not None]
        missing = n - len(nonnull)
        if not nonnull:
            return f"全空，缺 {missing}"
        if all(isinstance(v, bool) for v in nonnull):
            return f"bool {sorted(set(nonnull))}，缺 {missing}"
        if all(isinstance(v, str) for v in nonnull):
            uniq = sorted(set(nonnull))
            return f"str nunique={len(uniq)}，缺 {missing}，例 {uniq[:3]}"
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in nonnull):
            s = pd.Series([float(v) for v in nonnull])
            return f"num min={s.min():g} max={s.max():g} nunique={s.nunique()}，缺 {missing}"
        uniq = sorted({str(v) for v in nonnull})
        return f"mixed nunique={len(uniq)}，缺 {missing}，例 {uniq[:4]}"

    for i, h in enumerate(header):
        print(f"- {h}: {describe(col(i))}")

    by = {h: col(i) for i, h in enumerate(header)}
    print("\n## Demographics 关键异常确认")
    a10 = by["ace10a"]
    print(f"- ace10a 非空 {n - a10.count(None)} 个，唯一值 {sorted(set(v for v in a10 if v is not None))}")
    a3d = by["ace3d_6months"]
    odd = sorted({str(v) for v in a3d if v is not None and not isinstance(v, (int, float))})
    print(f"- ace3d_6months 非数值行：{odd}")
    d0 = next(v for v in by["ace_date"] if v is not None)
    d6 = next(v for v in by["ace_date_6months"] if v is not None)
    print(f"- ace_date 类型 {type(d0).__name__}（例 {d0}）；ace_date_6months 类型 {type(d6).__name__}（例 {d6}）")
    for dom in ("attention", "memory", "fluency", "language", "visuospatial"):
        a = by[f"ace_{dom}_subscale"]
        b = by[dom + "_subscale"]
        both = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
        print(f"- {dom}_subscale 与 ace_{dom}_subscale 同时非空 {len(both)}，相等 {sum(x == y for x, y in both)}")
    miss = {h: by[h].count(None) for h in ("ace24a", "ace24b", "ace24c", "ace24d", "ace24e", "ace24g", "ace24h", "ace24i", "ace24j")}
    print(f"- 基线高缺失列（缺 {', '.join(f'{k}={v}' for k, v in miss.items())}）")
    print(f"- phq_extraq 取值 {sorted(set(v for v in by['phq_extraq'] if v is not None))}；gad_7_additional_question 取值 {sorted(set(v for v in by['gad_7_additional_question'] if v is not None))}")


def main() -> int:
    if not DATA.exists():
        print(f"数据目录不存在：{DATA}", file=sys.stderr)
        return 1
    dirs = sorted(p for p in DATA.iterdir() if p.is_dir())
    print(f"# RESILIENT 数据字典探查")
    print(f"参与者目录数：{len(dirs)}")

    print("\n## 设备字段（全量合并）")
    for key, series in probe_devices(dirs).items():
        print(f"- {key}: {num_summary(pd.concat(series, ignore_index=True))}")

    states = probe_sleep_state(dirs)
    if states is not None:
        print("\n## Sleep state 全量频次")
        for k, v in states.value_counts(dropna=False).items():
            print(f"- {k}: {v}")

    verify_summary_stats()
    probe_demographics()
    return 0


if __name__ == "__main__":
    sys.exit(main())
