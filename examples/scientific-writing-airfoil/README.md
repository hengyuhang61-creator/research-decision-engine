# Scientific Writing on a real airfoil-noise manuscript

The task was to write journal-style Methods, Results, Discussion, and a figure caption for predicting scaled sound pressure level at withheld wind-tunnel conditions. The [archived task](request.md) gives the original user-message instructions. The [first draft](before.md) is the complete ordinary Qwen3-8B response from the 2026-11-30 holdout. The [edited manuscript](after.md) was written in Codex on 2026-12-01 by reading the installed standalone Skill and its argument and editing references. No RDE command or MCP call was used to write this edit.

## What changed

| In the first draft | What the revision does | Source |
| --- | --- | --- |
| “significantly outperformed” | Reports the actual baseline and matched errors on the same 250 rows. Significance was untested. | [Executed metrics](metrics.json) |
| Calls the result “robust across diverse conditions” | Gives the 15/18 count and names conditions 5, 6, and 17, where the ordering reverses. | [Condition errors](condition-errors.csv) |
| Attributes limits to “collinearity and interdependence” | Explains that the analysis added four predictors together. A matched model omitting only displacement thickness is a proposed test. | [Frozen analysis code](analyze.py) and [Shmueli, §2.2.2 and §2.6.2](https://arxiv.org/pdf/1101.0891v1) |
| Lists six “features” and repeats the split in Results | Identifies the target separately from the five predictors and places the partition and scaling details in Methods. | [UCI feature descriptions](https://archive.ics.uci.edu/dataset/291/airfoil+self+noise) |
| Describes both pooled and local errors in the caption | Identifies the plotted marks, units, index, and scope. The main text carries the comparison. | [Figure](figure.svg) · [Figure Spec](figure.json) · [Plotted data](figure-series.json) |

Shmueli's model-evaluation discussion gives a concrete reason to report partition performance separately from interpretation of individual predictors. NASA TP 1218 identifies the anechoic wind-tunnel source. The earlier [frozen experimental design](request.md) governs the actual split. The three condition indices are newly reported from the existing computed table. No new fitting choice enters the edit.

The original results and figure use the Airfoil Self-Noise dataset by Thomas F. Brooks, D. Stuart Pope, and Michael A. Marcolini, licensed CC BY 4.0 by UCI. NASA TP 1218 documents the original experiments. The table and figure in this example are derived from those records. [UCI dataset and license](https://doi.org/10.24432/C5VW2C) · [NASA report](https://ntrs.nasa.gov/citations/19890016302)

![Editable SVG comparing within-condition MAE for each model](figure.svg)

The comparison is descriptive and uses one fixed split. It leaves physical mechanisms and transfer across facilities or flights unresolved. The before/after records a single substantive edit, with different model and task stages. Comparative model quality and editing-time savings remain unmeasured.

For an example of how RDE follows a change from input to manuscript, see the [archived flow-manuscript revision](revision-case.md).

## Reproduce the data and figure

Save the [original UCI CSV](https://archive.ics.uci.edu/static/public/291/data.csv) in this directory as `airfoil_self_noise.dat`. The frozen input SHA-256 is `0beffa51c5b1493960d046c7d512a67d06a7884df6db599408087ee2fc2fc18a`. Use the RDE wheel with the `science` and `atlas` extras (NumPy and Matplotlib). Work in this directory and use fresh output paths.

```text
rde academic run-analysis analyze.py analysis-run --input airfoil_self_noise.dat
rde expression figure figure.json figure-series.json figure-run
rde writing brief "Write Methods, Results and Discussion for held-condition prediction of airfoil self-noise. Include a scientific figure caption."
```

The analysis run writes `metrics.json`, `condition-errors.csv`, `figure-data.json`, and a receipt. To regenerate the figure inputs after an analysis, map the `condition` array to `x` and the error series to `y` under the three series IDs in `figure.json`. The included `figure-series.json` contains that mapping for the frozen data. See the [writing guide](../../docs/scientific-writing.md) for optional tools.
