# Mesh and pseudo-time decisions in a Re = 100 lid-driven cavity

## Research question

How does uniform mesh refinement change cavity-center velocity agreement and computational work in native SU2? A separate experiment tests whether reducing pseudo-time CFL recovers a diverging pressure-based solve at fixed physics and mesh.

Run the steady two-dimensional incompressible Navier–Stokes model in a unit square with density 1, dynamic viscosity 0.01 and lid speed 1. The lid moves right and the side and lower walls are stationary. These values give Re = 100. Each branch starts at rest. The mesh experiment uses the density-based flux-difference splitting formulation with MUSCL, CFL 10 and a cap of 3,500 iterations. The pressure-based experiment uses SIMPLE with central convection on the 17 × 17 mesh. Both use the official SU2 8.6.0 OpenMP build with one thread.

The comparison uses the Re = 100 rows at x/L = y/L = 0.5 from Tables I and II of Ghia, Ghia and Shin. The checked numerical values are u/U = −0.20581 and v/U = 0.05454. The paper metadata was checked through Crossref. The two values were checked against the pinned cfd-vv-suite numerical transcription. The publisher page returned HTTP 403 from the execution host. The measured discrepancy is the Euclidean distance between the two velocity components at that point. [Original paper](https://doi.org/10.1016/0021-9991(82)90058-4) · [Pinned numerical transcription](https://github.com/vvp-cfd/cfd-vv-suite/tree/d428d076fad18b486947deb341bcf51773ecc24f/tools/cfdvv/cases/verification/incompressible/lid-driven-cavity/reference/numerical)

## Mesh experiment

| Nodes per side | Cells | Iterations | Log RMS U | Log RMS V | u/U at center | v/U at center | Center discrepancy | Solver wall time |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 256 | 291 | −9.013 | −9.027 | −0.1244403 | 0.0377303 | 0.0830879 | 0.71 s |
| 33 | 1,024 | 565 | −9.007 | −9.032 | −0.1690681 | 0.0527681 | 0.0367846 | 2.79 s |
| 65 | 4,096 | 1,639 | −9.013 | −9.076 | −0.1904517 | 0.0557429 | 0.0154053 | 24.30 s |

All three branches pass the predeclared terminal residual check, log10 RMS ≤ −8 for each velocity component. Refinement from 17 to 65 reduces center discrepancy by 81.46% and raises the cell-iteration work proxy by a factor of 90.12. The finest grid increases the signed center v/U difference from −0.00177 to +0.00120 relative to 33 nodes, so the aggregate reduction largely reflects the u/U improvement. The 129-node exploratory run exited zero after 3,500 iterations with residuals −7.104 and −7.054. Its numerical status remains unresolved at that cap despite a smaller observed center discrepancy. The elapsed times are measurements from one machine and one sequential sweep.

![SU2 native centerline velocities and center discrepancy across the three qualified grids](cavity-mesh.png)

## Native failure and recovery

In the pressure-based 17-node branch, CFL 50 caused exit code 1 and `SU2 has diverged (Residual > 10^20 detected)`. The same setup at CFL 5 completed in 258 iterations with velocity residuals −9.005 and −9.034. Its center discrepancy was 0.0644593. The adapter preserves the failed branch's native history and links the exact solver signature to `diagnosis.json` with the separate retry decision. In a separate pilot at 33 nodes and CFL 5, the pressure-based solver exited zero after 3,500 iterations with residuals −0.416 and −0.406. That outcome failed the convergence gate. These observations apply to the recorded configuration and mesh sizes.

## Replay and evidence

Use the [official SU2 8.6.0 OpenMP release](https://github.com/su2code/SU2/releases/tag/v8.6.0). Set `SU2_CFD` on `PATH` or set `RDE_SU2_CFD` to the complete executable path. In the RDE repository with its package installed, run:

```console
rde run examples/cavity-study.json runs/cavity-mesh
rde compare runs/cavity-mesh
rde verify runs/cavity-mesh
rde run examples/cavity-recovery.json runs/cavity-recovery
```

Each successful branch contains native `cavity.cfg`, `cavity.su2`, `solver.log`, `history.csv`, `restart_flow.csv` and `flow.vtu`. `centerlines.csv` records both device-independent plotted profiles. `result.json` records the two residuals, center metrics and scientific status. `solver-execution.json` records the executable hash and measured time. Proposal and branch directories are preserved by the RDE run. The figure can be regenerated with `python extensions/cfd/plot.py <branch-dir> <branch-dir> <branch-dir> --output cavity-mesh.svg` when Matplotlib is installed.

The original article and reference grid define a numerical benchmark. This study evaluates a pointwise quantity of interest and an iteration gate. Full-field agreement, spatial order, grid-convergence uncertainty and experimental validation remain open. The source SU2 tutorial used a Re = 400 setup. This case carries over its moving-wall setup and pressure-solver choices, adjusts viscosity for Re = 100 and constructs its meshes independently. The configuration and data reader are written for RDE. The solver binary is a separate LGPL-2.1-or-later dependency and is fetched from its own release. [SU2 source at 8.6.0](https://github.com/su2code/SU2/tree/7048fd35f56d4bf52e586429d6746a36a10255f8) · [Pinned tutorial configuration](https://github.com/su2code/Tutorials/blob/310ae180a7789803df0bba1bf53bbe73ec2e6e1e/incompressible_flow/Inc_Lid_Driven_Cavity/incomp_pb_liddrivencavity.cfg) · [Numerical algorithm and limitations](https://github.com/su2code/SU2/pull/2812) · [Tutorial data PR](https://github.com/su2code/Tutorials/pull/86)
