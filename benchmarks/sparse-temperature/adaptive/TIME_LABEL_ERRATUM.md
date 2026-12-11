# NOAA Hourly02 timing clarification

The [original frozen protocol](https://github.com/hengyuhang61-creator/research-decision-engine/blob/60f993ad998c667638c92c578f2bbd04990a8bc3/benchmarks/sparse-temperature/adaptive/protocol.json) calls the values “labelled by the midpoint” and refers to hour indices such as `p+8` and `p+9`. The public data use three related representations. [NOAA hourly product format, fields 4, 5 and 10](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt)

| Hourly interval, LST | Raw LST time label | Internal slot index | Plotted midpoint |
|---|---|---|---|
| 07:00–08:00 | 0800 | 7 | 07:30 |
| 11:00–12:00 | 1200 | 11 | 11:30 |
| 13:00–14:00, earliest allowed action | 1400 | 13 | 13:30 |
| 23:00–00:00 | 0000 on the following civil date | 23 on the preceding date | 23:30 on the preceding date |

The source field `LST_TIME` marks the end of the observation interval. `T_HR_AVG` averages the whole hour. The original replay subtracts 30 minutes to find the midpoint and takes its integer hour as a slot index. For these hour-aligned timestamps, subtracting one hour to find the interval start gives the same local date and slot index, including at midnight.

The fitted phase is 3. The second input is complete at 08:00 and the third at **12:00**. The decision uses those two completed means at **12:00 LST**, with a one-hour margin before the earliest candidate **13:00**. The perfect-information oracle is a diagnostic that uses hindsight. No deployment-latency measurement is available for a physical instrument.

Rechecking all **87,600** original rows in ten hash-pinned files confirmed the identical bin assignment. All **2,005** eligible holdout dates satisfied the timing relation. The new replay reproduces the original `daily.csv`, `results.json` and `policy.json` byte for byte in the same Windows runtime. The independent verifier also refits the actions and reproduces **10,025** scores and 30 summaries. The original frozen file remains unchanged, SHA-256 `5249fec875f2ba734acdee6bdb128d00dd7b033cbfeaa7e4bf916de937d42807`.

From the repository root, using a cache and result directory produced by the [replay](README.md):

```sh
python benchmarks/sparse-temperature/adaptive/audit_timing.py --cache uscrn-cache --results adaptive-results
python benchmarks/sparse-temperature/adaptive/verify_adaptive.py --cache uscrn-cache --results adaptive-results
```

## 中文说明

冻结记录的「时段中点」指作图和归档的归位过程。NOAA 原文件以小时**结束**时刻标记；程序中的整数索引 7、11 分别指 07:00–08:00、11:00–12:00，图上显示 07:30、11:30。00:00 结束的记录归前一日 23 点时段。12:00 作决定时只使用这两个已观测完毕的整小时均温，最早的候选窗在 13:00 开始。冻结文件按原样保留。锁定原始文件后核查 87,600 行、2,005 个留出日，复算结果和选择策略均与原先版本一致。
