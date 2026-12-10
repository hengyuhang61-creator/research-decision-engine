# Six hours to measure a day’s temperature range

**Result.** With a six-hour sampling budget, the best uniform phase chosen on development data missed **1.09 °C** of the full-day hourly range on average across four held-out stations. A schedule clustered around sunrise and mid-afternoon missed **1.79 °C**, about **0.70 °C more**. The same solar anchors combined with gap filling missed **1.13 °C**. Spreading observations seems worth preserving when the time of the extremes is uncertain.

[Try the interactive experiment](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/) · [中文](README.zh-CN.md) · [NOAA source files and fields](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt) · [Held-out results](results.json)

## Question and design

If an instrument or a data service can retain six of 24 hourly summaries, should they be concentrated around the times we expect the day to be coldest and warmest? The decision transfers an observation-support check from profile validation to time sampling. A physics-based schedule could work on stable diurnal cycles, and lose when extremes fall in unobserved gaps. We compare schedules on the same six-sample budget and the same full-day reference. We evaluated location and year transfer together by selecting the uniform phase on four 2024 development stations and reserving four different stations from 2025 for scoring.

NOAA USCRN Hourly02 field 10 (`T_HR_AVG`, °C) is the entire preceding hour’s average. We use the midpoint to assign hours to a local-standard-time calendar day. Only days with all 24 unique, nonmissing hourly means enter the comparison. There were 1,389 development and 1,420 held-out days after exclusions. Each station has equal weight in the headline. The reference is the 24-hour **hourly-mean** range. It differs from NOAA’s within-hour `T_MIN`/`T_MAX` and official daily extremes. Six retained hourly means represent 25% of the summaries, while the real cost of making those measurements was outside the experiment.

| Method | Mean missed range, °C | Observation times |
| --- | ---: | --- |
| Uniform | 1.090 | Every four hours. Phase 3 chosen from four phases on development days only, giving 03:30, 07:30, …, 23:30 LST. |
| Fixed clusters | 1.886 | Three consecutive hourly means centered at 06:30 and again at 15:30 LST. |
| Solar clusters | 1.792 | Three around each geometry anchor. The dawn anchor is approximate sunrise + 0.5 h, and the afternoon anchor is approximate solar noon + 3 h. |
| Solar with gap filling | 1.133 | Keep both solar anchors and fill the largest circular gaps, one hour at a time. |

The solar approximation uses station latitude, longitude, local-standard UTC offset, seasonal declination and a −0.833° sunrise altitude, with no equation-of-time correction. Both methods on those anchors share the same approximation. After taking the observed maximum minus minimum, the range can only be underestimated. The loss equals the missed high plus the missed low. The replay checks this equality on every day and reports both contributions.

| Held-out site | Days | Uniform mean / P90, °C | Solar clusters mean / P90, °C | Gap filling mean / P90, °C |
| --- | ---: | ---: | ---: | ---: |
| Boulder, CO | 362 | 1.39 / 3.1 | 3.21 / 7.1 | 1.47 / 3.1 |
| Everglades City, FL | 336 | 1.04 / 2.1 | 1.31 / 3.8 | 1.20 / 2.4 |
| Medora, ND | 364 | 0.99 / 2.2 | 1.60 / 4.7 | 0.86 / 2.0 |
| Quinault, WA | 358 | 0.94 / 2.0 | 1.04 / 2.7 | 1.00 / 2.1 |

The sunrise/afternoon clusters had worse mean and P90 at all four sites. They did better on more individual days than they did worse in three of four sites, showing why win count misses the size of the losses. On 91 cold-season days with an extreme outside the predeclared timing windows, pooled mean loss was 4.04 °C with solar clusters and 1.36 °C with uniform timing. Outside-window status uses the full reference and is available only for retrospective diagnostics. Medora’s gap-filled result was 0.13 °C below its uniform baseline. All alternatives fell short of the frozen practical decision threshold of a ≥0.25 °C improvement at three sites and no P90 degradation >0.50 °C at any site.

## Prior work and next discriminating test

The closest work is Gough, Žaknić-Ćatović and Zajch (2020), §2.2 and Figs. 3–5. They compared regularly spaced sampling intervals and shifted phases on Canadian hourly observations, and evaluated a station-specific triad. Our addition is a fixed six-summary budget comparing fixed clusters, solar-timed clusters and gap filling at held-out U.S. stations. [Original article](https://doi.org/10.1002/joc.6528) The [NOAA USCRN field definition](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt) keeps the hourly averages, within-hour maximum and minimum, and timestamp conventions explicit. The transfer here adds a same-budget test of whether clustering buys enough precision to justify the gap, with a gap-filled variant as a control. This is an observed failure mode in a bounded replay. Four stations and one test year cannot establish a universal sampling rule or isolate the cause of any late or early extreme. Days at the same station can share weather systems and no day-level independence assumption is used.

A follow-up can freeze a schedule that preserves coverage and conditionally shifts one anchor using a **previous-day or issue-time weather predictor**. Evaluate it on new stations and years, using a plain uniform schedule with the same six retained means. Jointly report P90, missed lows and highs, and any measured telemetry or logger savings. This would test whether observable context can tell when concentrating samples is worthwhile.

## Replay

From this directory with Python 3.11 or newer:

```sh
python replay.py --cache ./uscrn-cache --out ./uscrn-results
python verify.py --cache ./uscrn-cache --results ./uscrn-results
```

The replay needs network access on the first download and checks the eight [recorded SHA-256 digests](input-sha256.json). Use preserved files if an upstream historical product is revised. It writes the station table and stratifications, the day-level CSV, and eight contrasting example days. [Frozen design](protocol.json) · [Source and result manifest](results.json) · [Editable SVG and example CSV](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/) · [RDE installation](../../docs/codex.md) · [Report a replication or suggest a dataset](https://github.com/hengyuhang61-creator/research-decision-engine/issues/new?template=research-case.yml)
