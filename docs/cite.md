# Cite Research Decision Engine and its research evidence

Use the exact software version or Git commit you actually ran. Include the relevant case, the owning data source, and which measured quantity you used.

## Software

For the stable package or registered MCP bundle, cite **Research Decision Engine contributors. Research Decision Engine, v1.3.0. Computer software (MIT).** Use the [stable release](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v1.3.0) as the version URL. Cite installation from a later source checkout by its commit SHA. GitHub’s [project citation metadata](../CITATION.cff) intentionally identifies the project without assigning a version to every source checkout.

```bibtex
@software{rde_v130,
  author  = {{Research Decision Engine contributors}},
  title   = {Research Decision Engine},
  version = {1.3.0},
  url     = {https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v1.3.0}
}
```

## Evidence snapshots

The recommended citation for a case is **Research Decision Engine contributors. [Title below]. [Pinned case URL]. Accessed [date].** Cite the data provider separately. The [research evidence release](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/evidence-20261211) archives the case files shipped with this documentation, with checksums. Package and MCP installation still use the software release above.

| Title and searchable case | Pinned sources and results | Data attribution and boundary |
| --- | --- | --- |
| [Can morning readings improve a six-observation schedule?](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/#adaptive) · [中文](https://hengyuhang61-creator.github.io/research-decision-engine/zh/sparse-temperature/#adaptive) | [Adaptive replay at 60f993a](https://github.com/hengyuhang61-creator/research-decision-engine/tree/60f993ad998c667638c92c578f2bbd04990a8bc3/benchmarks/sparse-temperature/adaptive) · [timing clarification](../benchmarks/sparse-temperature/adaptive/TIME_LABEL_ERRATUM.md) · [derived CSV](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/adaptive-daily.csv) | [NOAA NCEI USCRN Hourly02](https://www.ncei.noaa.gov/pub/data/uscrn/products/hourly02/). See input hashes for station-years. Daily ranges use hourly means. |
| [Comparing CFD velocity profiles with experimental data](https://hengyuhang61-creator.github.io/research-decision-engine/cases/cfd-profile-validation/) · [中文](https://hengyuhang61-creator.github.io/research-decision-engine/zh/cases/cfd-profile-validation/) | [CFD Profile Audit at 60f993a](https://github.com/hengyuhang61-creator/research-decision-engine/tree/60f993ad998c667638c92c578f2bbd04990a8bc3/tools/cfd-profile-audit) · [original import provenance](../tools/cfd-profile-audit/IMPORT_PROVENANCE.md) | Self-contained synthetic coverage demo. If using a public profile, cite that underlying case, e.g. the [NASA TMR flat plate archive](https://tmbwg.github.io/turbmodels/flatplate_sa.html). |
| [Forecast data leakage after a chronological split](https://hengyuhang61-creator.github.io/research-decision-engine/cases/forecast-data-leakage/) · [中文](https://hengyuhang61-creator.github.io/research-decision-engine/zh/cases/forecast-data-leakage/) | [Bike replay at 60f993a](https://github.com/hengyuhang61-creator/research-decision-engine/tree/60f993ad998c667638c92c578f2bbd04990a8bc3/examples/bike-sharing-forecast) · [independent FD001 issue-time witness](https://github.com/hengyuhang61-creator/research-decision-engine/tree/aeb58fa34441437f80cc25ec53117f7533692322/benchmarks/point-in-time/cmapss-issue-time) | [Fanaee-T, Bike Sharing, UCI](https://doi.org/10.24432/C5W894) and [NASA C-MAPSS simulated jet engine trajectories](https://data.nasa.gov/dataset/cmapss-jet-engine-simulated-data). The file owners supply the original archives. |
| [Solver verification checks beyond residual convergence](https://hengyuhang61-creator.github.io/research-decision-engine/cases/solver-verification/) · [中文](https://hengyuhang61-creator.github.io/research-decision-engine/zh/cases/solver-verification/) | [Integrated casebook at 60f993a](https://github.com/hengyuhang61-creator/research-decision-engine/tree/60f993ad998c667638c92c578f2bbd04990a8bc3/benchmarks/solverfails) | [Original SolverFails archive](https://github.com/hengyuhang61-creator/solverfails/tree/72b0ece326037fcd3ca2e8977b5dcfe20ffa5220). Keep the casebook source and third-party notices with the fixtures. |

When quoting a result, carry over its scope. A successful replay establishes the reproducibility of its specified computation. Validation requires a suitable comparison to independent experimental data. The case URLs are reading and feedback entry points; the pinned commits specify the files to cite and execute.
