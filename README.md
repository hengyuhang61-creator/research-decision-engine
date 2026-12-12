# Research Decision Engine

Check which numerical claims changed after a rerun, revise the results and export an editable manuscript.

[Four illustrated research notes](https://hengyuhang61-creator.github.io/research-decision-engine/studio/notes/lift/) · [中文实录](https://hengyuhang61-creator.github.io/research-decision-engine/zh/studio/notes/lift/) · [Run a self-contained Jupyter example](examples/living-manuscript/rerun.ipynb)

**[Compare two rates in your browser](https://hengyuhang61-creator.github.io/research-decision-engine/studio/rates/)** · [中文研究台](https://hengyuhang61-creator.github.io/research-decision-engine/zh/studio/rates/) · [Download the Word study](https://hengyuhang61-creator.github.io/research-decision-engine/studio/rates/analysis.docx) · [Python and Jupyter example](https://github.com/hengyuhang61-creator/research-decision-engine/blob/main/examples/living-manuscript/ADMISSIONS.md)

The same 4,526 Berkeley applications give a female minus male admission gap of −14.165 percentage points in aggregate and +4.264 under a common department mix. Remove department A and the standardized gap shrinks to +0.087. Try your own counts or track changes to estimates from any analysis.

```sh
python -m pip install rde-science
rde claims before.json after.json
```

[Snapshot format and a runnable example](https://github.com/hengyuhang61-creator/research-decision-engine/blob/main/docs/claims.md) · [MCP setup](https://github.com/hengyuhang61-creator/research-decision-engine/blob/main/docs/codex.md) · [PyPI](https://pypi.org/project/rde-science/)

**What happens to your paper when the next measurements disagree?**

[**Open Living Manuscript**](https://hengyuhang61-creator.github.io/research-decision-engine/studio/) · [中文体验](https://hengyuhang61-creator.github.io/research-decision-engine/zh/studio/) · [Read the study](https://hengyuhang61-creator.github.io/research-decision-engine/studio/study.pdf) · [Download editable Word](https://hengyuhang61-creator.github.io/research-decision-engine/studio/study.docx)

Six wind-tunnel measurements agree with a linear NACA 0012 lift model to within 0.05. Add 21 more and 15 miss that tolerance. Change the range or paste your own grouped CSV. The browser fits the lines locally, rewrites the result and exports a Word report with a native table, equation and two plots. No account or server needed.

[![Absolute lift errors increase beyond the chosen tolerance in all three series](site/studio/errors.svg)](https://hengyuhang61-creator.github.io/research-decision-engine/studio/)

[Run both drafts in Jupyter or reuse the Python functions](examples/living-manuscript/). The full case uses RDE 1.3.0 for evidence checks and publication. It carries two author paragraphs forward from an edited Word draft. The live browser report is a separate, shorter export.

RDE gives AI agents scientific writing and reproducible research skills. Use it to read a paper's methods, revise a manuscript from evidence, run a scientific analysis, or produce a figure you can edit. The writing Skill works with ordinary file access. Python and MCP add source lookup, calculations and publication tools.

[中文科研案例](https://hengyuhang61-creator.github.io/research-decision-engine/zh/) · [Install the writing Skill](#start-with-the-writing-skill) · [Research cases and data](https://hengyuhang61-creator.github.io/research-decision-engine/#audits) · [How to cite](docs/cite.md) · [Installation help](https://github.com/hengyuhang61-creator/research-decision-engine/issues/new?template=research-case.yml)

[Update a Jupyter export after rerunning cells](examples/living-manuscript/ADMISSIONS.md#update-a-jupyter-export) · [Check a paper-specific MCP server against frozen results](examples/living-manuscript/bridge/)

## A real before and after

> **First draft:** “The full ridge model significantly outperformed both the training-mean baseline and the frequency-only ridge model …”

> **Edited Results:** “On the same 250 test rows, the five-predictor model reduced mean absolute error (MAE) to 3.58 dB, compared with 4.81 dB for frequency-only ridge and 5.20 dB for the training mean.”

The edit gives the reader the actual comparison and its sample. The Discussion explains what a single archive split and four jointly added predictors allow the author to conclude. Read the [archived first draft, evidence, edited manuscript and editable figure](examples/scientific-writing-airfoil/README.md).

## Start with the writing Skill

Copy the [`rde-scientific-writing` folder](skills/rde-scientific-writing) into your project's `.agents/skills/` and start a new Codex chat in the project. The standalone Skill archive contains the same folder. Python, a paper database and an MCP server are optional. [Install and update](docs/scientific-writing.md#install-in-codex)

From your research project, the Agent Skills CLI can also install just that folder for Codex:

```sh
npx skills add hengyuhang61-creator/research-decision-engine --skill rde-scientific-writing --agent codex -y
```

> Use `$rde-scientific-writing` to revise my Results and Discussion from the attached draft and analysis. Keep the reported values and citations, clarify what the comparison supports, and give me an editable revision.

| What you need | Where to start |
| --- | --- |
| Draft or revise a paper, strengthen the argument, or match author and journal style | [Scientific Writing Skill](skills/rde-scientific-writing/SKILL.md) |
| Learn from published methods, figures and reporting practice | [Source-located paper examples](skills/rde-scientific-writing/references/argument.md) and [Paper Atlas](docs/atlas2.md) |
| Run an analysis, produce an editable figure, or follow changes through a manuscript | [Full CLI and Windows Codex plugin](docs/codex.md), [publication tools](docs/publication.md) and [research examples](#workflows-and-studies) |
| Find standards for a research task or journal | [Academic Standards](docs/academic/README.md) and [Journal Atlas](docs/venue-practice.md) |
| Compare CFD profiles or investigate forecasting leakage | [Research audits](#standalone-audits-and-regression-assets) |
| Find a suitable scientific tool or Skill for a new task | [Research tool discovery](skills/research-decision-engine/references/tool-discovery.md) |

The [v1.4.0 stable release](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v1.4.0) includes both Agent Skills, the Python CLI, and the MCP server. The standalone research audits run from the source checkout. The before/after example documents one real revision. [Full installation](docs/codex.md)

## Plan an academic task

The academic task protocol is model independent. A short request resolves to one of thirteen task types, scoped standards, a conditional research path and the evidence required at each stage. Hosts can contribute newly discovered MCP and Agent Skills metadata and execute their reviewed tools through native interfaces.

```sh
rde academic plan examples/academic/course-task.json
rde academic plan examples/academic/longley-task.json
rde academic atlas --type systematic_review
```

See the [academic protocol and capability inventory](docs/academic/README.md), [worked examples](examples/academic) and [public decision panel](https://hengyuhang61-creator.github.io/research-decision-engine/#academic). Use `plan_academic_task` over MCP and `resolve_academic_task` in the Python SDK. The [evidence writing guide](docs/evidence-writing.md) documents optional inline claim placement.

For a manuscript grounded in supplied sources, use `rde writing brief` or MCP `prepare_scientific_writing` for relevant research strategies and source-located paper practices. The host can write the editable draft using its own model and tools. [Scientific writing workflow](docs/scientific-writing.md) · [Airfoil prediction example](examples/scientific-writing-airfoil)

The [Michelso example](examples/academic-michelso) shows plain-language planning, execution receipts and comparison against independent NIST values from a source checkout.

## Research standards and publication

RDE 1.1 adds generated evidence-bound manuscripts, scoped scientific review and revision, cohort-scale writing measurements, source-located paper analysis, and a second native Figure Spec backend. See the [evidence writing workflow](docs/evidence-writing.md), [paper depth workflow](docs/paper-depth.md), [measured venue practice](docs/venue-practice.md) and [MATLAB Figure Spec handoff](docs/figure-matlab.md).

- Explore [research standards](docs/research-standards.md), [the four-layer Paper Atlas](docs/atlas2.md), and the [public control panel](https://hengyuhang61-creator.github.io/research-decision-engine/#standards).
- Run the [NIST Longley benchmark](examples/v1-longley) to compare numerical decisions and reproduce an evidence-gated fallback. Render the same study with distinct prose and publication profiles. The [publication guide](docs/publication.md) describes the Manuscript Specification and editable output formats.
- Use the [Writing, Figure and Mathematics examples](examples/expression) to measure author-selected section variants, render data-bound scientific figures, and produce editable equations and scientific evidence. The open heat-conduction verification uses SciPy and SymPy.

## Full research tools

Use the [CLI and Windows Codex installation guide](docs/codex.md) and choose the extras needed for your work. The research examples below run from the source checkout.

The open CFD case requires [SU2 8.6.0 OpenMP](https://github.com/su2code/SU2/releases/tag/v8.6.0). Put `SU2_CFD` on PATH or set `RDE_SU2_CFD` to the executable. Use the source checkout for the decision examples.

```sh
git clone https://github.com/hengyuhang61-creator/research-decision-engine.git
cd research-decision-engine
mkdir runs
rde plan examples/cavity-task.json --out runs/cavity-spec.json
rde run runs/cavity-spec.json runs/cavity
rde compare runs/cavity
rde verify runs/cavity
rde replay runs/cavity runs/cavity-replay
```

The optional Lorenz case uses licensed MATLAB and Simulink. Expose `matlab` on PATH or set `RDE_MATLAB`. The [Lorenz study](docs/cases/Lorenz-1963-study.md) includes a PowerShell 7 host runner for Windows environments where the nested MATLAB launcher needs a separate native invocation.

## Workflows and studies

The [research site](https://hengyuhang61-creator.github.io/research-decision-engine/) links the scientific results, runnable examples, and interactive view of measured decision levels.

| Scientific task | Working entry point | Observed result |
| --- | --- | --- |
| Test a regression for numerical reproducibility | [Longley](examples/v1-longley) | Six double-precision passes, five completed single-precision gate misses, and one singular native solve |
| Verify a numerical PDE solution and scientific figures | [Harmonic heat conduction](examples/expression) | Exact zero Laplacian and observed fine-pair convergence order of 1.996 |
| Produce a CAD model and solve elasticity | [STEP → FEA workflow](examples/stage2/cantilever.workflow.json) | Three 3D meshes, editable CAD source, STEP and VTK displacement |
| Study a continuous execution decision | [SU2 CFL study](examples/workflows/cavity-continuous.json) | Five levels and two repeats per level. 468 to 215 native iterations |
| Preserve a solver failure and recover | [SU2 workflow](examples/workflows/cavity-recovery.json) | Native pressure-based CFL failure, qualified recovery and conditional follow-up |
| Acquire a paper and run a sourced method | [Public-paper example](examples/knowledge/cavity_from_paper.py) | Source excerpts checked against page evidence, then an actual native SU2 study |

The [three-tool cantilever workflow](examples/stage2/cantilever-verified.workflow.json) derives the beam equation with SymPy, checks all four boundary conditions, and exports editable LaTeX. See the [NIST benchmark](examples/evolution/README.md) for frozen holdouts, evidence-bound decision policies, promotion and rollback.

Install the `engineering` extra for the CAD and FEA study and the `knowledge` extra for PDF text acquisition. See the [workflow guide](docs/workflows.md) for artifact routing and checkpoints. The [Decision Lab report source](docs/stage2/cfl-study.typ) uses measurements from the released studies.

## Founding studies

- **CFD mesh cost and accuracy.** SU2 solves a steady Re=100 lid-driven square cavity on three meshes. A separate pressure-based experiment records native divergence and recovery as CFL changes. [Study and figure](docs/cases/cavity-study.md)
- **Numerical dynamics.** Simulink compares Euler, Heun and RK4 on the original Lorenz initial-value problem. The study includes the editable model, numerical data and a check against the historical printed table. [Study and evidence](docs/cases/Lorenz-1963-study.md)
- **Existing evidence reuse.** Register the reviewed SolverFails example and replay the same three archived SU2 outlet states using two acceptance gates. [Study](examples/outlet-traction.json) · [Source and license](examples/extensions/outlet-traction/NOTICE.md)

## Standalone audits and regression assets

- [Six readings, one day](benchmarks/sparse-temperature/README.md) replays equal-budget temperature sampling on NOAA stations. [Try an interactive comparison](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/).
- [Does adaptive sampling earn its cost?](benchmarks/sparse-temperature/adaptive/README.md) uses six new NOAA stations to compare a morning-driven observation schedule with a fixed shift. [Results and downloads](https://hengyuhang61-creator.github.io/research-decision-engine/sparse-temperature/#adaptive) · [中文](benchmarks/sparse-temperature/adaptive/README.zh-CN.md)

RDE includes independently installable and runnable research assets. These are source-checkout tools, not automatic integrations into the RDE runtime.

- [CFD Profile Audit](tools/cfd-profile-audit/README.md) checks physical definitions and sample support before interpreting CFD errors. Run `python -m pip install ./tools/cfd-profile-audit` and `cfd-profile-audit demo`. The demo has zero clamped RMSE with support for 13 of 21 reference samples. [Pinned import provenance](tools/cfd-profile-audit/IMPORT_PROVENANCE.md)
- [SolverFails regression casebook](benchmarks/solverfails/README.md): reproduce evidence-gate failures, survey denominator errors, coordinate and sampling counterexamples, and native-state regression checks. The existing [RDE outlet-traction adapter](examples/outlet-traction.json) remains available.
- [Point-in-time feature witness](benchmarks/point-in-time/README.md): test whether future source inputs can change an earlier forecast feature despite exact timestamps.
- [Bike Sharing forecast case](examples/bike-sharing-forecast): replay a real chronological holdout that achieves zero reported error by using target-hour components. Compare it with realistic feature sets and re-edit the SVG.
- [MachAtlas](https://github.com/hengyuhang61-creator/machatlas): native CFD research and public experimental-data comparisons. Full native solver evidence belongs there; the regression casebook retains only the portable evidence and checks needed for replay.

The independent repositories remain available for historical releases, citations and standalone users. An import with matching source hashes is not a claim that integrated tests have passed.

## Extend RDE

- **SDK.** Import `Registry`, `compile_plan`, `run`, `compare`, `verify`, `replay` and `learn` from `rde`.
- **MCP.** Launch `rde-mcp` over stdio with `RDE_MCP_WORKSPACE` set to a dedicated directory. The client can submit a typed task through `prepare_task` and execute the returned study through `run_study`.
- **Publications.** Set `RDE_PANDOC` for document conversion and `RDE_TYPST` for PDF, or expose the trusted executable on PATH. Read the supported venue requirements and use `rde publication verify` to reopen the artifact bundle.
- **Methods.** Import a structured source extraction, register reviewed adapters and qualify a reusable method using a successful run and an independent replay.

The [protocol](docs/protocol.md) describes scientific decisions, environment checks, failure handling and evidence. The [schemas](spec) are machine readable. The [sources](references) and [upstream audit](docs/related-work) give the pinned inputs and licenses.

<!-- mcp-name: io.github.hengyuhang61-creator/research-decision-engine -->
