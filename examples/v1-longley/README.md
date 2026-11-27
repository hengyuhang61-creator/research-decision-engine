# The Longley least-squares study

**Question.** How do the linear solver, floating-point arithmetic and scaling change the agreement of an ill-conditioned least-squares fit with NIST's certified original-unit coefficients?

The input is the public NIST Longley ASCII benchmark. RDE checks its byte digest before the run. The full factorial uses SciPy GELSD, GELSY and a positive-definite solve of the normal equations. Each decision varies independently with `float32` or `float64` and the presence or absence of predictor centering and scaling.

The [byte-identical NIST data file](Longley.dat) accompanies the example so that the study can run when NIST is unavailable. NIST permits copying its public information except material marked as copyrighted. The downloaded benchmark text contains its original NIST attribution and paper reference. The linked journal article is a separate work. [NIST copyrights and disclaimers](https://www.nist.gov/copyrights-disclaimers)

All seven coefficients and the residual sum of squares are checked using relative tolerance `1e-6` after inverse scaling. The model also needs full rank. An exact rational SymPy calculation verifies the normal equations and residual orthogonality independently of floating-point LAPACK. The RDE workflow rejects the quick numerical preset and runs the reference preset under the same criterion.

```sh
pip install 'research-decision-engine[science,atlas] @ https://github.com/hengyuhang61-creator/research-decision-engine/releases/download/v1.0.0/research_decision_engine-1.0.0-py3-none-any.whl'
python examples/v1-longley/run_longley.py runs/longley
rde standards statistics.arithmetic --study runs/longley/factorial
rde verify-workflow runs/longley/recovery
python examples/v1-longley/publish_longley.py runs/longley runs/longley-publications
```

Set `RDE_PANDOC` and `RDE_TYPST` to trusted binaries for the publication command. The report, concise prose, and compact conference versions share one study. A fourth complete manuscript highlights the first run from the fallback workflow. Figures carry the calculated data and native tool readback. Numerical release evidence records the Windows LAPACK run. The exact outcome of an ill-conditioned branch can depend on the implementation and platform.

[Official NIST Longley data and certified fit](https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat) · [SciPy driver documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.linalg.lstsq.html)
