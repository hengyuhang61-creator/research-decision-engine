# Installed MATLAB scientific figure backend

The same Figure Spec can produce editable MATLAB FIG files and vector PDF/SVG exports for line and scatter panels. The native handoff reads back source arrays, plotted axis labels and units, scales, supplied limits and ticks after reopening its own FIG. Existing Matplotlib rendering remains available for the full Figure Spec.

## Reproduce the Pontius comparison

Install the RDE `science` and `atlas` extras. Obtain the public 40-observation load-cell calibration file from NIST. The recipe pins the official file's SHA-256. [Pontius data](https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Pontius.dat)

```powershell
python examples/atlas/pontius_figure.py Pontius.dat ./pontius-proof
& ./examples/atlas/run_matlab_figure.ps1 -FigureSpec ./pontius-proof/figure-input.json -Output ./pontius-proof/matlab
python -m rde.figure_matlab verify ./pontius-proof/matlab
```

The PowerShell runner uses the installed MATLAB on PATH, or `RDE_MATLAB` if set. SDK callers can run `prepare_matlab_figure(spec, data, output)`, execute `rde_render_figure` through their native MATLAB host from the handoff directory, then call `collect_matlab_figure(output)` and `verify_matlab_figure(output)`. Collection checks source-to-native readback and both physical export canvases. Portable verification reads the recorded native observation, FIG identity and exports without executing the stored FIG.

The two-panel test compares in-sample linear and quadratic fits against the actual load-cell responses. The calibration panel expresses response relative to its observed span. The residual panel uses that span as its parts-per-million denominator and a logarithmic axis. Linear SSE was `1.7914813808271062e-4` in squared raw response units. Quadratic SSE was `1.5576176879696137e-6`, agreeing with NIST's certified `1.55761768796992e-6`. The result is bounded to these observations and model equations.

Both renderers bound the same Figure Spec and arrays. The native backend was run with MATLAB R2025b. The FIG maintained all five series, axis units, explicit limits and ticks. MATLAB's SVG canvas is quantized by its graphics renderer. Verification permits 0.6 mm of physical canvas rounding. [MATLAB figure persistence](https://www.mathworks.com/help/matlab/ref/savefig.html) · [MATLAB vector output](https://www.mathworks.com/help/matlab/ref/print.html)
