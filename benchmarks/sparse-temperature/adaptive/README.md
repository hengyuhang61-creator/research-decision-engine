# Can morning readings improve a six-observation schedule?

[中文版](README.zh-CN.md) · [Read the results and download the data](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/#adaptive)

[Raw timestamp, slot index and decision-time clarification](TIME_LABEL_ERRATUM.md)

Moving one observation window from 15:00–16:00 to 14:00–15:00 reduced site-equal mean missed daily temperature range from **1.0022°C to 0.9188°C** across 2,005 complete dates at six NOAA stations in 2023. The rule based on live morning readings used that same shift on **every date**. The observed gain over the calendar and fixed-shift schedules was **0.0000°C**. Three season-and-trend groups used the calendar fallback because of limited development data. The predeclared practical criterion failed.

## What was available when?

We used NOAA USCRN Hourly02 `T_HR_AVG` in °C. The archive labels an observation by the **end** of its hour in local standard time. In the replay we name the interval by its start. The 2022 four-station development cohort selected phase 3, which gives hour starts 03, 07, 11, 15, 19 and 23. At **12:00 LST**, the two relevant averages from 07:00–08:00 and 11:00–12:00 are already complete. The earliest possible replacement begins at 13:00. Five intervals stay fixed. All strategies retain six hourly means.

The alternatives are global fixed timing, half-year calendar timing and half-year plus a three-level temperature-change rule. Each can shift the fourth window by −2, −1, 0, +1 or +2 hours. All fitting uses 2022 data. The untouched confirmation cohort uses six different stations in 2023. Daily loss is the range of the 24 hourly means minus the range of the six retained means. This design estimates which hours to retain within the archive. A live instrument would require its own availability, measurement and energy checks.

## Confirmation results

| Station | Complete dates | Uniform mean (°C) | Fixed, calendar and adaptive mean (°C) | Uniform → adaptive P90 (°C) | Adaptive wins / ties / losses vs uniform |
|---|---:|---:|---:|---:|---:|
| Bodega, CA | 295 | 0.8003 | 0.6451 | 1.7 → 1.3 | 111 / 160 / 24 |
| Des Moines, IA | 308 | 0.7883 | 0.7334 | 1.7 → 1.6 | 130 / 75 / 103 |
| Lafayette, LA | 349 | 1.1547 | 1.0086 | 2.0 → 1.9 | 169 / 82 / 98 |
| Goodridge, MN | 331 | 1.0637 | 1.0097 | 2.5 → 2.6 | 136 / 101 / 94 |
| Los Alamos, NM | 361 | 1.2751 | 1.2050 | 2.6 → 2.5 | 153 / 112 / 96 |
| Elkins, WV | 361 | 0.9310 | 0.9108 | 2.1 → 1.8 | 123 / 113 / 125 |

- The observed gain over uniform was about **0.0834°C**, with a paired 7-day block bootstrap interval of **0.0600–0.1070°C** conditional on the studied station-years. Most of the change was in missed highs. Bodega provided 295 complete dates against a requirement of 300, and no station gained 0.10°C against both practical baselines. Goodridge's P90 rose by 0.1°C.
- A hindsight oracle restricted to the same five actions reached **0.6945°C**. The gap of about **0.224°C** quantifies headroom if a stronger timely input can distinguish days. Reassigning the adaptive actions within each station and season leaves the result identical because all actions were the same.
- Warm-half falling and flat cases contributed only 4 and 28 development days. They motivate a future study with more earlier years or a different timely input. The present replay measures these stations, archive years, schedule and target. It does not estimate frost, instantaneous extrema, energy savings, or future-year performance.

## Replay and use the method in RDE

From the repository root, run Python 3.11 or newer. The first command downloads ten public NOAA files if needed (about 21 MB). It checks the input hashes, saves fitted actions before opening the confirmation temperatures and writes the result. Keep a separate output directory for a rerun.

```sh
python benchmarks/sparse-temperature/adaptive/replay_adaptive.py --cache uscrn-cache --out adaptive-results
python benchmarks/sparse-temperature/adaptive/verify_adaptive.py --cache uscrn-cache --results adaptive-results
```

The independent verifier reads the original fixed-width columns, independently refits the policy, and recomputes both coverage and 10,025 schedule losses. [Frozen design](protocol.json) · [Input hashes](input-sha256.json) · [Study result](results.json) · [Matched daily results in tenths of °C](daily.csv) · [NOAA field definitions](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/README.txt)

Install the current research Skill from this repository in your research project. Then ask Codex to evaluate your schedule or experiment trigger with the same budget, a matched fixed baseline, decision-time inputs and a held-out replay.

```sh
npx skills add hengyuhang61-creator/research-decision-engine --skill research-decision-engine --agent codex -y
```

## Related methods

Gough, Žaknić-Ćatović and Zajch compared uniform subsampling, phase and temperature extremes in §2.2 and Figures 3–5. Giordano et al. studied adaptive sensing under an energy objective. Our comparison adds an early measurement-dependent choice, a matched development-tuned fixed action and an oracle bound for one specific daily range objective. The study makes a scoped empirical contribution. A claim of priority would need a wider literature review. [Gough et al.](https://doi.org/10.1002/joc.6528) · [Giordano et al.](https://doi.org/10.1145/3628353.3628545)

The archive shows all five candidate outcomes every complete day. That makes direct replay possible. A field log that records only the deployed action would require an identification design, for example logging randomized choices with their probabilities, before using a partial-feedback replay evaluator. [Li et al., contextual-bandit replay](https://doi.org/10.1145/1935826.1935878)
