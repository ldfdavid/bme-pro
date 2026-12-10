"""合成数据生成：正常老年人 vs AD 患者的 14 天节律记录。

生成器不是要复现真实生理，而是为算法提供三件可控的东西：

1. 已知的「真相位」——用于计算相位误差（真实数据只能用代理真值）；
2. 可控的缺失率与伪影——用于 P1（缺失 vs 误差）与 P2（门控 vs 错误给光）实验；
3. 两组可比的波形——AD 组振幅更低、日间碎片化更重、相位更晚。

字段映射到 RESILIENT 的 L1/L2 层：activity ↔ ScanWatch Steps，
hr ↔ ScanWatch HeartRate，sleep ↔ Sleep States，cbt 为仿真专有通道。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SAMPLES_PER_DAY = 1440

#: 两组的关键差异参数
PROFILES = {
    "normal": dict(
        phase0=15.0,
        drift_per_day=0.00,
        jitter=0.10,
        amp_act=1.00,
        amp_cbt=0.30,
        amp_hr=4.0,
        phase_cbt=18.0,
        phase_hr=15.0,
        lux_day=300.0,
        miss_rate=0.02,
        p_wake_night=0.004,
        p_sleep_day=0.0006,
        p_sleep_night=0.9,
        naps=0,
    ),
    "AD": dict(
        phase0=16.5,
        drift_per_day=0.03,
        jitter=0.30,
        amp_act=0.55,
        amp_cbt=0.15,
        amp_hr=2.0,
        phase_cbt=19.5,
        phase_hr=16.5,
        lux_day=120.0,
        miss_rate=0.08,
        p_wake_night=0.010,
        p_sleep_day=0.002,
        p_sleep_night=0.4,
        naps=7,
    ),
}
# 为什么两组参数的差异取这些方向：AD 组相位更晚、振幅更低、日间碎片化
# 更重（多段小睡、更多夜间觉醒）——方向取自文献（Volicer 2001：AD
# 夜间活动↑、日间活动↓、稳定性↓），具体数值是 SET，只服务于 P1/P2
# 实验的可控性，不构成任何生理结论。


def _cosine(t_hours: np.ndarray, period: float, phase: float) -> np.ndarray:
    return np.cos(2.0 * np.pi * (t_hours - phase) / period)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate_subject(
    kind: str = "normal",
    days: int = 14,
    seed: int = 1,
    samples_per_day: int = SAMPLES_PER_DAY,
) -> pd.DataFrame:
    """生成单个受试者的逐分钟记录。

    返回的 DataFrame 含真相位列 ``phase_true``（小时），供评估使用。
    """
    if kind not in PROFILES:
        raise ValueError(f"kind 必须是 {list(PROFILES)} 之一")
    p = PROFILES[kind]
    rng = np.random.default_rng(seed)

    n = days * samples_per_day
    t_min = np.arange(n)
    tod = (t_min % samples_per_day) / (samples_per_day / 24.0)
    day = t_min // samples_per_day

    phase_day = p["phase0"] + p["drift_per_day"] * np.arange(days) + rng.normal(0, p["jitter"], days)
    phase_true = phase_day[day]

    # 睡眠/觉醒马尔可夫链：睡眠窗随相位移动
    shift = phase_true - 15.0
    tod_shift = (tod - shift) % 24.0
    night = (tod_shift < 7.0) | (tod_shift >= 22.0)
    p_wake = np.where(night, p["p_wake_night"], 1.0 - p["p_sleep_day"])
    p_sleep = np.where(night, p["p_sleep_night"], p["p_sleep_day"])
    # 为什么睡眠窗要随相位平移：不这样做的话，「相位晚 1.5 h」的受试者
    # 睡眠窗还钉在原钟点，生成的数据相位与睡眠窗脱节，P1 实验测的
    # 就不是相位误差了。

    sleep = np.zeros(n, dtype=int)
    state = 1 if night[0] else 0
    for i in range(n):
        if state == 1:
            if rng.random() < p_wake[i]:
                state = 0
        else:
            if rng.random() < p_sleep[i]:
                state = 1
        sleep[i] = state
    # 为什么用马尔可夫链而不是逐分钟独立采样：独立采样会产生每分钟
    # 随机翻转的碎片睡眠，毫无持续性；马尔可夫保持睡眠/觉醒的持续结构，
    # 碎片化程度由转移概率控制——这是「AD 组更碎」能被可控表达的前提。

    for _ in range(p["naps"]):
        start = int(rng.integers(9 * 60, 17 * 60))
        dur = int(rng.integers(20, 45))
        sleep[start : start + dur] = 1
    # 为什么小睡只注入 AD 组（naps=7）：日间小睡是「日间碎片化」的
    # 表现之一（SET），同时给 metrics.sleep_midpoint 的「只取最长主段」
    # 规则一个必须面对的干扰项。

    day_drive = _sigmoid(4.0 * _cosine(tod, 24.0, phase_true))
    activity = p["amp_act"] * day_drive * (1 - 0.85 * sleep)
    activity = activity + 0.25 * (1 - sleep) * night.astype(float) + rng.normal(0, 0.04, n)
    activity = np.clip(activity, 0, 1.5)
    # 为什么活动用 sigmoid(4·cos) 而不是直接 cos：余弦有负值和长线性段，
    # 直接当强度会失真；sigmoid 把 24 h 余弦压成 0–1 的「活动驱动」，
    # 周期不变、形态更接近真实活动记录（日间平台 + 夜间低值）。

    cbt = 36.8 + p["amp_cbt"] * _cosine(tod, 24.0, p["phase_cbt"]) + 0.06 * activity - 0.02 * sleep
    cbt = cbt + rng.normal(0, 0.02, n)
    # 为什么体温里加活动项：活动产热、睡眠散热，体温与活动正相关；
    # 没有这一项，各通道就是完全独立的噪声，测不出「活动通道估计相位」
    # 与「体温真值」之间的生理耦合。

    prox = 35.8 + 0.6 * (cbt - 36.8) / 0.3 + rng.normal(0, 0.05, n)
    distal = 34.5 - 0.7 * (cbt - 36.8) / 0.3 + 0.3 * sleep + rng.normal(0, 0.10, n)
    # 为什么近端随核心同相、远端反相：这是 ADR-0006 引用的生理事实
    # （Gradisar & Lack 2004），合成数据必须复现它，否则温度族的方向
    # 自检在合成数据上也失去意义；
    # 为什么远端额外加 0.3·sleep：夜间血管舒张使远端更暖，这就是
    # 「夜间平台」的来源，也保证方向检验的夜间均值差为正。

    hr = 68 + p["amp_hr"] * _cosine(tod, 24.0, p["phase_hr"]) + 8.0 * activity - 4.0 * sleep
    hr = hr + rng.normal(0, 1.5, n)

    daylight = _sigmoid(4.0 * _cosine(tod, 24.0, 12.0))
    lux = np.clip(3.0 + p["lux_day"] * daylight + rng.normal(0, 5.0, n), 0.5, None)

    wear = rng.random(n) > p["miss_rate"]
    if kind == "AD":
        start = int(rng.integers(3 * 1440, 8 * 1440))
        wear[start : start + 360] = False
    # 为什么 AD 组额外注入一段 6 h 整段脱戴：真实数据里 AD 组缺失率更高
    # 且多为整段；仿真里只有散点缺失会高估算法表现，整段脱戴是
    # 「最坏情况」的必要组成部分。

    df = pd.DataFrame(
        {
            "subject": "N001" if kind == "normal" else "A001",
            "kind": kind,
            "day": day,
            "tod": tod,
            "minute": t_min % samples_per_day,
            "phase_true": phase_true,
            "sleep": sleep,
            "activity": activity,
            "cbt": cbt,
            "prox": prox,
            "distal": distal,
            "dpg": distal - prox,
            "hr": hr,
            "lux": lux,
            "edi": 0.4 * lux,
            "wear": wear,
        }
    )
    for col in ("activity", "cbt", "prox", "distal", "dpg", "hr", "lux", "edi"):
        df.loc[~df["wear"], col] = np.nan
    return df


def inject_missingness(
    df: pd.DataFrame,
    rate: float,
    seed: int = 0,
    artifacts: bool = True,
    block_hours: tuple[float, float] = (12.0, 48.0),
    value_cols: tuple[str, ...] = ("activity", "hr", "cbt", "lux"),
) -> pd.DataFrame:
    """按比例注入**成段**缺失，并可选叠加传感器卡死与尖峰伪影（C2 条件）。

    真实非佩戴期是连续数小时到数天的整段缺失，而不是逐点随机丢失；
    逐点随机丢在分钟级重采样到小时级后几乎不留痕迹，因此这里按
    ``block_hours`` 长度的整段屏蔽，再叠加少量散点缺失。

    Parameters
    ----------
    rate : 目标缺失率（0–1），按记录总时长折算
    artifacts : True 时注入 2 段 6 h 传感器卡死与 3 段 2 h 尖峰
    """
    out = df.copy()
    rng = np.random.default_rng(seed)
    n = len(out)

    spd = int(out["minute"].max()) + 1 if "minute" in out else SAMPLES_PER_DAY
    samples_per_hour = spd / 24.0

    target = rate * n
    mask = np.zeros(n, dtype=bool)
    guard = 0
    while mask.sum() < target and guard < 1000:
        guard += 1
        length = int(rng.uniform(*block_hours) * samples_per_hour)
        length = max(1, min(length, n))
        start = int(rng.integers(0, n - length + 1))
        mask[start : start + length] = True

    if rate > 0:
        mask |= rng.random(n) < rate * 0.2

    for col in value_cols:
        out.loc[mask, col] = np.nan
    out.loc[mask, "wear"] = False

    if artifacts:
        # 传感器卡死：2 段各 6 h，整段被固件写成同一个值（非佩戴/充电的典型表现）
        for start in rng.integers(0, max(n - 360, 1), size=2):
            span = slice(int(start), int(start) + 360)
            for col in value_cols:
                vals = out[col].to_numpy(dtype=float, copy=True)
                seg = vals[span]
                fill = float(np.nanmedian(seg)) if np.isfinite(seg).any() else 0.0
                vals[span] = fill
                out[col] = vals
        # 尖峰伪影：3 段各 2 h，幅度 ×4（接触不良/运动伪影）
        for start in rng.integers(0, max(n - 120, 1), size=3):
            span = slice(int(start), int(start) + 120)
            for col in value_cols:
                vals = out[col].to_numpy(dtype=float, copy=True)
                vals[span] = vals[span] * (4.0 if col != "cbt" else 1.02)
                out[col] = vals
    # 为什么卡死段填充值是段内中位数而不是 0：卡死值应当与该时段真实
    # 水平相当，否则一个突兀的常数会同时污染振幅指标；恒值本身已足够
    # 让零方差检测把它标记出来，不需要靠「离奇」来提示。
    # 为什么尖峰幅度按通道物理量级给（一般 ×4、体温 ×1.02）：体温是
    # 慢变量，4 倍跳变在物理上不可能；伪影要像伪影，而不是像 bug。

    return out


def inject_random_blocks(
    df: pd.DataFrame,
    rate: float,
    seed: int = 0,
    block_hours: tuple[float, float] = (1.0, 6.0),
    value_cols: tuple[str, ...] = ("activity", "hr", "cbt", "lux"),
) -> pd.DataFrame:
    """按比例注入**随机位置、随机长度的连续块**缺失（C1 条件「随机连续块」）。

    对应 `docs/30-validation/README.md` 的 C1 定义。块起点与块长（``block_hours``
    范围）都随机，循环补块直到累计屏蔽样本数达到 ``rate``（按记录总样本数折算）。
    不叠加散点缺失与伪影——伪影只在 C2 条件（`inject_missingness`）出现。

    Parameters
    ----------
    rate : 目标缺失率（0–1），按记录总样本数折算
    block_hours : 每块时长范围（小时），默认 1–6 h
    """
    out = df.copy()
    rng = np.random.default_rng(seed)
    n = len(out)
    spd = int(out["minute"].max()) + 1 if "minute" in out else SAMPLES_PER_DAY
    samples_per_hour = spd / 24.0

    target = rate * n
    mask = np.zeros(n, dtype=bool)
    guard = 0
    while mask.sum() < target and guard < 1000:
        guard += 1
        length = int(rng.uniform(*block_hours) * samples_per_hour)
        length = max(1, min(length, n))
        start = int(rng.integers(0, n - length + 1))
        mask[start : start + length] = True

    for col in value_cols:
        out.loc[mask, col] = np.nan
    out.loc[mask, "wear"] = False
    return out


def inject_missing_nights(
    df: pd.DataFrame,
    rate: float,
    seed: int = 0,
    night: tuple[float, float] = (22.0, 7.0),
    value_cols: tuple[str, ...] = ("activity", "hr", "cbt", "lux"),
) -> pd.DataFrame:
    """按比例**整夜抽掉**夜间数据（C2 条件「整夜缺失」）。

    对应 `docs/30-validation/README.md` 的 C2 定义。``rate`` 是**被抽掉的夜晚比例**
    （不是样本缺失率）：共 N 天数据时抽掉 ``round(rate * N)`` 个夜晚，每个夜晚 =
    当天 ``night[0]`` 点起、次日 ``night[1]`` 点止的钟表窗（默认 22:00–07:00，9 h）。
    最后一个整天只有前半段可抽，因此可选的完整夜晚为 N−1 个（14 天 → 13 夜）。

    钟表窗固定、不随受试者相位移动：真实设备不知道个体相位，「整夜缺失」按
    佩戴/充电的钟表时段定义，与睡眠窗的相位差正是 C2 条件要考验的部分。

    Parameters
    ----------
    rate : 被整夜抽掉的夜晚比例（0–1）
    night : 夜晚钟表窗 (起点, 次日终点)，单位小时
    """
    out = df.copy()
    rng = np.random.default_rng(seed)
    days = np.sort(np.unique(out["day"]))
    k = int(round(rate * len(days)))
    k = min(max(k, 0), max(len(days) - 1, 1))
    chosen = rng.choice(days[:-1], size=k, replace=False) if k > 0 else np.array([], dtype=int)

    lo, hi = night
    mask = pd.Series(False, index=out.index)
    for d in chosen:
        mask |= (out["day"] == d) & (out["tod"] >= lo)
        mask |= (out["day"] == d + 1) & (out["tod"] < hi)
    mask = mask.to_numpy(dtype=bool)

    for col in value_cols:
        out.loc[mask, col] = np.nan
    out.loc[mask, "wear"] = False
    return out


def inject_phase_bias(
    df: pd.DataFrame,
    hours: float,
    value_cols: tuple[str, ...] = ("activity", "hr"),
) -> pd.DataFrame:
    """把行为信号整体平移 ``hours`` 小时，制造「已知偏倚」工况。

    与 ``inject_*`` 系列不同，本函数不制造缺失，而是让估计器的输入节律
    相对真值 ``phase_true`` 平移：真值列不动，活动/心率列按分钟样本循环
    搬移（正数 = 行为节律比真值晚）。用途是检验错误给光率——纯缺失条件下
    相位 MAE 只有 0.5 h 左右，永远越不过 1.5 h 的判据，该列没有区分度。

    为什么两路一起平移：``quality.assess`` 用活动与心率的通道一致性评估质量，
    只动一路会把一致性拉到 0，等于额外改变了质量门控，语义不纯。

    平移到整分钟样本，跨 14 天窗口的首尾循环折叠影响可忽略（首 2 h 落在
    初始化窗之前，且被 ``hourly_activity`` 的逐日聚合吸收）。
    """
    n = int(round(hours * SAMPLES_PER_DAY / 24.0))
    out = df.copy()
    if n == 0:
        return out
    for col in value_cols:
        if col in out.columns:
            out[col] = np.roll(out[col].to_numpy(), n)
    return out


def condition(df: pd.DataFrame, name: str, rate: float = 0.3, seed: int = 0) -> pd.DataFrame:
    """按报告 5.3 节的三档条件返回数据。

    C0 完整段（仅保留原始佩戴缺失）、C1 真实缺失段、C2 人工注入缺失 + 伪影。

    .. deprecated::
        死代码：全仓（scripts/、src/、tests/）已无调用者，三档条件的现行
        实现是 ``inject_random_blocks``（C1）与 ``inject_missing_nights``（C2），
        见 scripts/sweep_coverage.py。2026-12-10 审查确认后标注废弃，
        下一轮清理删除；新代码请勿调用。
    """
    if name == "C0":
        out = df.copy()
        out.loc[~out["wear"], [c for c in ("activity", "hr", "cbt", "lux") if c in out]] = np.nan
        return out
    if name == "C1":
        return df.copy()
    if name == "C2":
        return inject_missingness(df, rate=rate, seed=seed, artifacts=True)
    raise ValueError("condition 必须是 C0/C1/C2")
    # 为什么 C2 条件固定带伪影：P2 命题要测的是「门控能不能防住伪影」，
    # 只注入缺失、不注入伪影的对照测不出门控的价值——伪影是门控存在的
    # 理由本身（报告 5.3 节三档条件的定义）。


def hourly_activity(df: pd.DataFrame, value: str = "activity") -> pd.DataFrame:
    """重采样到小时级（RESILIENT ScanWatch Steps 的时间分辨率）。

    若数据含 ``hr`` 通道，一并聚合，便于下游做通道一致性检查。
    """
    out = df.copy()
    out["hour_index"] = out["minute"] // 60 + out["day"] * 24
    spec = {value: "mean", "phase_true": "mean", "day": "first"}
    if "hr" in out.columns:
        spec["hr"] = "mean"
    g = out.groupby("hour_index", as_index=False).agg(spec)
    g["hour_of_day"] = g["hour_index"] % 24
    return g
    # 为什么分钟→小时聚合用 mean 而不是 sum：分钟级 activity 是强度量
    # （0–1.5），sum 会把量纲变成「强度×分钟」，与 RESILIENT 小时级
    # 步数通道的量级不可比；mean 保持强度语义，两套数据才能共用
    # 同一条质量与相位管线。
