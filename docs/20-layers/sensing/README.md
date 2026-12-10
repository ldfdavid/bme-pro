# 感知层

> 对应中期汇报 2.3、3.2 节与表 2。代码：`adlight.sensing`

## 只做一件事

把设备派生量变成**带不确定度的相位锚点**，不作临床判断。层的出口只有两个：

```python
AnchorEstimate(cbtmin, sigma, family, method)   # 单个锚点
PhaseEstimate(cbtmin, sigma, family, branches)  # 融合结果
```

## 两族锚点

| 族 | 锚点 | 来源 | 偏倚 | 能否自证 |
|---|---|---|---|---|
| 行为族 | 睡眠中点 | 睡眠垫分期 | 与表型同向，0–4 h | 不能 |
| 行为族 | 活动起始点 | ScanWatch 步数 | 同上（同源） | 不能 |
| 温度族 | DPG 夜间峰 | 远端+近端皮温 | Δ1，跨夜稳定 | 能（增益 + 方向） |
| 温度族 | DPG 晨降沿 | 同上 | Δ2 | 同上 |

**跨族校验才是可靠性证据，同族校验只能发现实现 bug。** 这句话是本层的设计前提，
也是中期汇报 3.2 节的原文结论。

## 关键实现

```python
from adlight.sensing import anchors, thermal

beh = anchors.behavioral_estimate(nights)                  # 行为族
thy = thermal.thermal_estimate(distal, proximal, ...)      # 温度族（0–2 个分支）
est = anchors.fuse([beh, *thy])                            # 加权圆周中位数
```

### 双点皮温为什么是两点

`DPG = T_distal − T_proximal`。近端随核心同相、远端反相，差分**把反相分量相加**，
振幅约为近端单点的 6–10 倍；两路同处一室，同幅同相的环境漂移在差分里抵消。

不抵消的是**被褥覆盖差异**——所以第二点必须取躯干近端（胸骨上端），不能取第二个肢端。

### 两个自检（只有两点才能做）

```python
diag = thermal.diagnose(distal, proximal, dpg_series, sleep=(0, 8.5), wake=8.5)
diag.direction_ok   # 夜间 DPG 均值 − 日间 ≥ 0.4 °C；接反/贴错会立刻翻号
diag.amplitude_ok   # 峰谷差 ≥ 0.8 °C；AD 体温调节受损时增益塌缩
```

`direction_ok` 用**均值差**而不是谐波相位差或 12 h 相关：真实皮温是"夜间平台 + 晨降"
的非对称波形，谐波相位会被波形形状带偏，而"夜间远端相对近端更暖"这个生理事实不受波形影响。
（这一条改过两次实现，见 ADR-0006。）

远端温度低于 `distal_saturation`（25 °C）时血管收缩饱和、动态范围塌缩，该段 DPG 样本
在方向/振幅检验与锚点定位中降权为 0（见 `thermal.trusted_dpg`），并在诊断备注里报告可信样本占比。

### 融合规则

- 同族多分支：权重 1/σ²，但**有效 σ 取较大者**（同源，不按独立处理）
- 跨族：加权圆周中位数；差值 > `consistency_gap`（1.5 h）判不一致 → 只用主族，σ 放大 2 倍
- 单族估计会在 `notes` 里显式写"无跨族校验，可靠性未证明"

### 仿真注入条件（C1 / C2）

`simulate.inject_random_blocks`（C1 随机连续块：1–6 h 随机块补到目标缺失率）与
`simulate.inject_missing_nights`（C2 整夜缺失：按比例整夜抽掉 22:00–07:00 钟表窗）
实现 `docs/30-validation/README.md` 的 C1 / C2 定义。四档（10/20/35/50%）× 两条件的
相位误差与错误给光率扫描见 `scripts/sweep_missingness_c1c2.py`，产物在
`outputs/sweep_c1c2.csv`（逐次实验）与 `outputs/sweep_c1c2_agg.csv`（分档均值）。

扫描口径与结果（2026-12-09，回应评审）：

- `injection_rate` 是**标称注入率**（C1 按样本缺失率、C2 按被抽夜晚比例，两者不可比）；
  实际样本缺失率记在 `total_missing_rate`，系统性高出约 8 个百分点
  （生成器自带佩戴缺失 8% + 一段 6 h 脱落）。报告引用「多少缺失」必须用后者。
- 门控 EKF 的 λ 是**逐日标量**：纯缺失条件下它只表示「当天有限观测整体更不可信」，
  等价于放大 R，8 档 `mae_gated` 全部略高于 `mae_ungated`。改成逐 epoch 的 0/1 λ
  与无门控**逐位相同**——缺失点 z 为 NaN，EKF 在更新前就跳过，0 权重不起作用。
  所以这两个条件不能用来证明「门控提高精度」。
- 另设**偏倚臂**（`simulate.inject_phase_bias` 把行为信号整体平移 2 h、真值不动）：
  误差越过 1.5 h 判据后 `el_gated` 低于 `el_ungated`，代价是处方覆盖率下降——
  P2（门控降低错误给光率）的结论只在这个臂里成立，纯缺失臂两列都是 0。

## 不做什么，以及为什么

**不做样本级剔除。** 各数据集原始加速度与脉搏波采样率、滤波不同，派生量更易横向比较；
代价是脱戴、秒级跳变与削顶在派生量中不可见，清洗只能落在"跨天同时点中位数与四分位距"
这一统计层。这直接决定了决策层两道门的形式——清洗不在这一层做。

## 已知缺口

- 数据集无体温列 → 温度链路本期只能用合成/试点数据验证
- Δ1、Δ2 是**待标定参数**，先验来自文献、个体标定优先
