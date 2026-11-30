# Recompute a paper result from NIST Michelso

This example recomputes independently certified statistics for Michelson’s historical speed-of-light-in-air measurements. It produces a receipt, measurements and an editable SVG. The benchmark tests arithmetic and file-order dependence. It does not estimate the modern vacuum constant or report an iid confidence interval.

From the example directory in a checkout of this development branch, install the project with its science dependencies and download the original NIST data. Use a fresh output name if you repeat the example.

    uv pip install -e "../..[science]"
    curl --fail --location --output Michelso.dat https://www.itl.nist.gov/div898/strd/univ/data/Michelso.dat
    rde academic plan --request "Write a research article on the accuracy and serial dependence of the NIST Michelso reanalysis" --materials . --id michelso --task-out task.json
    rde academic run-analysis analyze.py run --input Michelso.dat
    python build_paper.py run manuscript
    rde publication verify manuscript

The [academic evidence guide](../../docs/academic/README.md) explains how to link the task, dataset, analysis and figures. Each measurement names the statistic, unit and JSON key. The generated artifacts include the two inputs actually used by the computation, the diagnostic SVG and the exact difference from the certified values.

| Quantity | NIST certification |
| --- | ---: |
| Observations | 100 |
| Mean, millions of m/s | 299.852400000000 |
| Sample SD, millions of m/s | 0.0790105478190518 |
| Lag-one autocorrelation | 0.535199668621283 |

The independent reference is the [NIST dataset and certified header](https://www.itl.nist.gov/div898/strd/univ/data/Michelso.dat). The archived study is described by E. N. Dorsey, *The Velocity of Light*, Transactions of the American Philosophical Society 34(1), Table 22 (1944).

For the revision check, work in a disposable copy. After building an academic ledger, change a single numeric observation in the copied data while preserving the NIST certificates. Run `rde academic impact manuscript-evidence.json` to locate dependent artifacts. Rerun to a fresh directory and recheck the ledger before replacing manuscript claims.
