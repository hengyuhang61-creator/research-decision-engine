# Lorenz (1963) table comparison and Simulink solver decisions

The historical Heun calculation matches 87 of the 99 printed components in Lorenz's Table 1. The other 12 differ by one printed unit. Across a separate six-branch Simulink experiment, RK4 at 80 steps gives an endpoint state error of 0.00382 at the same nominal work as Euler at 320 steps, which gives an error of 5.525. The comparison covers a dimensionless interval of 1.6 for a single initial state.

## Source and experimental method

We transcribed the model from equations (25)–(27) and the Heun formula from equations (9), (10), (13), and (14). Section 7 gives the parameters, `(0,1,0)` initial state, the dimensionless time increment of 0.01, and the truncation rule for state components. Table 1 prints values at steps 0, 5, ..., 160. The CSV records the integer values as printed, before dividing by ten. The scan is linked separately from the data transcription. [Paper DOI](https://doi.org/10.1175/1520-0469%281963%29020%3C0130%3ADNF%3E2.0.CO%3B2) · [Source scan, pp. 133, 135–137](https://www.astro.puc.cl/~rparra/tools/PAPERS/lorenz1962.pdf)

Each branch used identical blocks and frozen state, constants, and stop time. MATLAB R2025b (`25.2.0.2998904`) built, saved, reopened, and ran an editable Simulink 25.2 model. We checked read-back settings, timestamps, and state dimensions before computing errors. `ode113` and `ode45` solve the same equations independently of the Simulink block wiring at relative tolerance `1e-12`, absolute tolerance `1e-13`, and maximum step `0.01`. Their solutions differ by at most `7.95e-11` in state L2 across the logged times. Simulink identifies `ode1`, `ode2`, and `ode4` as Euler, Heun, and classical fourth-order Runge–Kutta. [MathWorks solver documentation](https://www.mathworks.com/help/simulink/ug/fixed-step-solvers-in-simulink.html)

We checked the three right-hand sides against John Burkardt's independent MATLAB source. His example starts at `(8,1,1)` and uses a different time span and solver, so the original paper supplies the inputs and comparison data for this run. The SciML benchmark checks achieved error against a separate high-order reference for a different Lorenz family and informed the work-precision comparison pattern. We did not run its Julia/CUDA benchmark. [Burkardt source and license](https://people.sc.fsu.edu/~jburkardt/m_src/lorenz_ode/lorenz_ode.html) · [SciML source at c53fb8a](https://github.com/SciML/SciMLBenchmarks.jl/blob/c53fb8a2d030818a8aa51c937e7f305807e6389f/benchmarks/DiffEqGPU/lorenz_workprecision.jmd)

## Results

| Branch | Steps | Step | Nominal RHS evaluations | Endpoint L2 error | Maximum logged L2 error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Euler | 80 | 0.020 | 80 | 38.5766066 | 38.5766066 |
| Euler | 160 | 0.010 | 160 | 15.2211397 | 15.2211397 |
| Euler | 320 | 0.005 | 320 | 5.52536753 | 5.52536753 |
| Heun, paper settings | 160 | 0.010 | 320 | 0.0586412273 | 0.209497290 |
| RK4 | 80 | 0.020 | 320 | 0.00382167902 | 0.0144264334 |
| RK4 | 160 | 0.010 | 640 | 0.0000900211963 | 0.000901312320 |
| RK4 | 320 | 0.005 | 1280 | 0.00000219091647 | 0.0000559259052 |

Halving the RK4 step reduces the maximum logged error by factors of 16.01 and 16.12, consistent with fourth-order behavior over this grid. Endpoint error falls faster and is specific to the chosen stop time. Euler errors are large even at 320 steps, and the sampled range provides weak evidence about asymptotic Euler order. At the same 320 nominal evaluations, the three algorithms have substantially different errors. Nominal stages count repeated evaluations of the equations, independent of MATLAB startup, model compilation, and logging costs.

The Heun branch ran with precisely the original initial state and time increment. Applying `fix(10×s)` to all 33 checkpoint vectors matches 87 of 99 published components. The remaining differences occur at 10 checkpoint times. An independent Python implementation of equations (9), (10), and (13) finds the same differing components. The remaining discrepancy source is unresolved. We did not assess atmospheric observations or the original paper's long-horizon trajectory and attractor claims.

## Replay and artifacts

From the repository root, point `RDE_MATLAB` to the installed launcher or expose `matlab` on PATH. Resolve the six-branch task using `rde plan examples/lorenz-task.json --out lorenz-matrix-plan.json`. Use `rde run examples/lorenz-table.json lorenz-paper-run` for the original table and `rde run lorenz-matrix-plan.json lorenz-matrix-run` for the work-precision comparison.

On Windows, if a MATLAB startup fails in a nested subprocess, use the PowerShell 7 native host runner. This applies the same frozen specification, hands it to MATLAB and validates native receipts with RDE.

```powershell
.\examples\run-lorenz-native.ps1 -Study examples/lorenz-table.json -Output lorenz-paper-run
.\examples\run-lorenz-native.ps1 -Study lorenz-matrix-plan.json -Output lorenz-matrix-run
rde verify lorenz-paper-run
rde compare lorenz-matrix-run
.\examples\run-lorenz-native.ps1 -Study lorenz-paper-run -Output lorenz-paper-replay -Replay
```

Each native branch emits the saved model (`rde_lorenz_benchmark.slx`), generating source (`rde_lorenz.m`), editable and rendered MATLAB figures (`lorenz.fig`, `lorenz.png`), trajectories (`trajectory.mat`, `trajectory.csv`), benchmark transcription, runtime log, environment, and structured result. The Heun branch also emits the full checked table (`paper-table-check.csv`).
