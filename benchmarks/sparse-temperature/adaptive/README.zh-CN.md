# 上午的读数能改善下午的取样决策吗？

[English](README.md) · [在线查看结果与下载逐日数据](https://hengyuhang61-creator.github.io/research-decision-engine/zh/sparse-temperature/#adaptive) · [时间标签勘误](TIME_LABEL_ERRATUM.md#中文说明)

本研究在 2022 年四个站拟合取样策略，在 2023 年六个新站的 **2,005 个完整日**回放。把 15:00–16:00 观测窗提前到 14:00–15:00，各站等权的平均日温差少算量从 **1.0022°C 降到 0.9188°C**。根据上午读数拟合的策略每天都选择同一个时段，与固定提前和只看季节的方案完全一致。本次没有观察到实时输入带来的额外收益。三种季节与趋势组合因校准样本少而回退到季节规则。

## 每天六个时段

用 NOAA USCRN 的 `T_HR_AVG`，即整小时平均气温。NOAA 的当地标准时时标是观测窗的结束时刻。这里用开始时刻表示区间。均匀方案保留 03、07、11、15、19、23 点开始的六个小时。12 点完成 11 点至 12 点的观测后，可用 07 点和 11 点区间的温差，在 13–17 点开始的五个候选时段中选一个。其余五个观测窗固定。全天各时段仅用于事后评分和计算理论上界。

## 看整体，也看站点

固定提前相对均匀方案少漏约 **0.0834°C**。按站内七日块成对重抽，区间为 **0.0600–0.1070°C**，只描述这些站点和年份的时间抽样敏感性。Goodridge 的第 90 百分位少算量从 2.5°C 升至 2.6°C。Bodega 有 295 个完整日，低于预定的 300 日。六站均未达到同时比均匀和季节方案少算 0.10°C 的门槛。

若事后知道完整曲线并在同五个候选时段中挑选，平均少算量可降至 **0.6945°C**。约 **0.224°C** 的差距给出了检验更强及时信号的空间。暖半年校准数据仅有 4 天满足上午明显降温，28 天为平缓变化。增加更早年份或使用另一种实时信号是可以进一步检验的方向。此回放的参照是 24 个小时均温构成的日温差，不等于瞬时极值、结霜或实地能耗。 [逐站结果](README.md#confirmation-results) · [运行数据](results.json)

## 复算与迁移

在仓库根目录运行以下命令。Python 需为 3.11 或更新版本。首次运行从 NOAA 获取约 21 MB 原始文件，并核对哈希。

```sh
python benchmarks/sparse-temperature/adaptive/replay_adaptive.py --cache uscrn-cache --out adaptive-results
python benchmarks/sparse-temperature/adaptive/verify_adaptive.py --cache uscrn-cache --results adaptive-results
```

第二个脚本从定宽列独立解析、拟合并重算 **10,025 条误差**。可以用同一方法评估野外观测、设备采样或试验触发器，明确每个输入何时可得，让固定对照使用相同预算和备选动作，再到留出数据检验实时信号的增益。 [冻结协议](protocol.json) · [输入哈希](input-sha256.json) · [逐日误差，单位为 0.1°C](daily.csv) · [RDE 科研 Skill](../../../skills/research-decision-engine/SKILL.md)

Gough 等已研究不同等间隔及相位对日极值的影响。Giordano 等关注能量约束下的传感器自适应采样。这里新增的是针对本数据和固定预算的午前决策对照及可达上界。学术首创性仍待更广泛的文献核查。 [Gough 等](https://doi.org/10.1002/joc.6528) · [Giordano 等](https://doi.org/10.1145/3628353.3628545)
