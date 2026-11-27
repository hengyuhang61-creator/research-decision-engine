# Full-paper comparison

Four tasks compare three measured configurations each. The native studies and the publication decisions have separate receipts. Each family also repeats the second configuration in a compact manuscript, keeping its scientific inputs and measured output identical.

| Study | Scientific decision | Primary evidence | Scope |
|---|---|---|---|
| Re = 100 cavity | 17, 33 and 65 nodes per side at fixed CFL 11.5 | SU2 field and centerline, independent exact-center read-back | Ghia numerical benchmark. The planned 129-node arm timed out at 480 seconds. The 17-node fallback was solved separately. |
| Cantilever width | 16, 20 or 24 mm, identical mesh cardinality and end load | build123d STEP, scikit-fem VTU and SymPy solution | Three simulated width choices with a load and clamp fixed. Mesh-shape changes can contribute to differences. |
| Lorenz time integration | Euler, Heun or RK4 at a fixed 480 nominal RHS stage count | Native Simulink model and MATLAB figure, independent SciPy endpoint check | One dimensionless initial-value problem through time 1.6. |
| Chwirut1 nonlinear calibration | TRF unit scale, LM Jacobian scale or Dogbox unit scale | First NIST starting point, original 214 observations, fitted parameters and independent SSE recomputation | One certified-fit benchmark, no out-of-sample forecast. |

## Reproduce the scientific inputs

Use Python 3.11 or later with the RDE `engineering`, `science` and `knowledge` extras. Set `RDE_SU2_CFD` to the SU2 8.6.0 OpenMP executable. Use MATLAB R2025b and Simulink 25.2 for the control example. If needed set `RDE_MATLAB` to the native executable. The data arm retrieves the original NIST file by HTTPS and verifies its pinned SHA-256.

Run from a repository checkout in a PowerShell 7 host with Python and RDE on PATH. Choose a new evidence directory under a normal writable location. The CFD experiment may spend eight minutes on the fine arm before the fallback.

~~~powershell
python examples/stage3-papers/run_science.py cfd $evidence
python examples/stage3-papers/run_science.py cad $evidence
& ./examples/stage3-papers/run_control.ps1 -Evidence $evidence
python examples/stage3-papers/run_science.py data $evidence
~~~

Use the RDE workflow reports, branch metrics, program versions and archived native files in the evidence directory for whole-study verification. When finished, `rde verify` checks each complete study manifest and `rde verify-workflow` also checks the CAD/FEA/SymPy handoffs.

## Compile and recheck each manuscript

Install Typst 0.15 or later and put it on PATH, or set `RDE_TYPST` to its executable path. Then run:

~~~powershell
python examples/stage3-papers/build_papers.py $evidence
python examples/stage3-papers/pack_evidence.py $evidence ./rde-stage3-papers.zip
~~~

Each manuscript directory contains the editable Typst document and equations, its typed content, CSV with full-precision results, an editable SVG, a regeneration script, PDF and checksums. To change presentation while holding the science constant, use `render_paper(manuscript, new_output)`. Edit the Typst source directly for manual typesetting. Editing the content, result files or chosen layout changes the regenerated artifact manifest.

~~~python
from pathlib import Path
from rde.io import read
from rde.paper_output import render_paper, verify_paper

manuscript = read(Path("papers/control-2/document.json"))
manuscript["layout"]["digits"] = 5
receipt = render_paper(manuscript, Path("my-control-paper"))
verify_paper(Path("my-control-paper"))
~~~

The compact profile uses two columns, 9.6-point body text, four significant digits in tables and a 75 × 53 mm figure. The standard profile uses one column, 10.75-point body text, six significant digits and a 126 × 60 mm figure. The profiles also change the figure stroke, grid and selected prose while preserving the science hash and source CSV. Their measured response is conditional on the four cases. The layout choices are experimental.

The release supplement includes generated manuscripts and native output files on an explicit allowlist. Get the original NIST observations from its official file and recreate full study logs and checksums using the commands above. The archived STEP, VTU, SLX, FIG, MAT and SU2 files remain editable in the relevant software. Each manuscript also works independently as a Typst and Matplotlib bundle. Typst equations are editable in the manuscript. The independent CAD reference is additionally available as a LaTeX fragment.
