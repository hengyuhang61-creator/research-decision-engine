# Prediction across archived airfoil test conditions

This example estimates scaled sound pressure level on held-out wind-tunnel conditions. It uses the UCI Airfoil Self-Noise dataset by Brooks, Pope, and Marcolini. UCI lists CC BY 4.0. The original experiment is documented in NASA Technical Publication 1218. Cite both the dataset and the experimental report where applicable. [UCI dataset and license](https://doi.org/10.24432/C5VW2C) · [NASA report](https://ntrs.nasa.gov/citations/19890016302)

Download the [original UCI CSV](https://archive.ics.uci.edu/static/public/291/data.csv) as `airfoil_self_noise.dat`. The acceptance input SHA-256 is `0beffa51c5b1493960d046c7d512a67d06a7884df6db599408087ee2fc2fc18a`. With NumPy available, from this directory run:

```text
rde academic run-analysis analyze.py analysis --input airfoil_self_noise.dat
rde writing brief "Write Methods, Results and Discussion for held-condition prediction of airfoil self-noise. Include a scientific figure caption."
```

The analysis output includes the declared metrics, a condition-error table, figure data, and a readback manifest. For Figure Spec, construct the series data as `{id: {"x": condition, "y": values}}` from its figure-data output, using the three IDs in `figure.json`. Then use `rde expression figure figure.json data.json figure` with the `science` and `atlas` extras. To draft from this study, include the frozen design, measured quantities, figure semantics and interpretation limits in the evidence packet described in the [writing workflow](../../docs/scientific-writing.md).

The hash partition keeps each observed combination of angle, chord and velocity wholly in training or test. Report the distinction between condition-level descriptive marks and row-pooled metrics. In the frozen run, the training mean, frequency-only ridge and full ridge gave held-out MAE 5.20, 4.81, and 3.58 dB, respectively. Several predictors enter the full model together. The estimated error applies to the held-out conditions in this archive.
