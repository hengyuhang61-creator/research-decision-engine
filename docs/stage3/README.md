# Research Paper Atlas version 0.4.0

RDE integrates full-text acquisition, versioned research-paper profiles, held-out descriptive references and the existing native execution protocol. Two studies test the connection between a control, an actual research or production operation, and a measured output.

## Corpus

The sampling runs retained 10,351 unique usable files, including one locally indexed article. 10,229 passed full-text profiling across 17 topic-query strata. The release manifest names each work and its source digest. The public archive contains the manifest, aggregates, candidate review signals and sampling receipts.

| Measure | Count |
| --- | ---: |
| Structured JATS profiles | 10,092 |
| PDF text profiles | 137 |
| Reference papers | 8,245 |
| Identifier-hash holdout | 1,984 |
| Structured figure elements | 42,781 |
| Structured table elements | 17,893 |
| Structured display and inline formula elements | 60,534 and 197,026 |
| Formula elements with editable markup | 239,922 |
| Profiles with method cue detections | 7,566 |

The mix is strongly PMC OA oriented. The subject queries and article metadata give substantially different coverage across disciplines, publication periods and styles. A parser holdout and separate upstream benchmark probe meaningful errors. Text-layer PDF extraction missed five known numbered equations in the paired audit. Method cue matches can describe background or future work. They require a passage and case-specific review for use with an executable method. [Parser holdout](../atlas-parser-validation.md) · [Upstream and reporting audit](../related-work/paper-atlas.md)

## Research and publication interventions

- Native experiments covered four families and 12 successful configurations. The complete experiments include 12 Typst/PDF manuscripts and four alternatives with frozen scientific data. The SU2 129-node plan timed out at the adapter's 480-second limit. The three available mesh results use 17, 33 and 65 nodes. [Original figures and paper experiment replay](../../examples/stage3-papers)
- A separately measured set of four published figure placements gave width settings of 82.60 and 105.75 mm. Two new PDFs used the same measured Lorenz data. Read-back of the calculations, SVGs and PDF canvas bounds verified that the requested widths appeared in both complete manuscripts to within 0.02 mm. [Physical width read-back](figure-width-response.json) · [Reproduction recipe](../../examples/atlas/calibrate_figure_width.py)
- MATLAB R2025b reproduced the three Lorenz plot coordinates and selected point in an editable FIG using the same comparison CSV as Matplotlib. MATLAB read back line width, font size, axis labels and scale. The final supplemental bundle carries FIG, PDF and SVG. [Matlab reproduction script](../../examples/atlas/render_lorenz_matlab.m)
- A complete Word version of the cantilever paper rendered from the same measured comparison. Word reopened the file and found two native math objects, one figure and one table. The formulas are also available in MathML and LaTeX. [Word math read-back](word-readback.json) · [Reproduction recipe](../../examples/atlas/cantilever_word.py)
- A 24-call paired behavioral experiment covered two existing Qwen3 checkpoints. Both approved incomplete cases even when reporting that a required measurement was missing. The experiment leaves review intent experimental and does not change any default policy. [Frozen cases, raw replies, and scoring](../../examples/agent/atlas-behavior)

## Install and inspect

[Install and replay the Atlas](../paper-atlas.md) · [Open the measured reference explorer](https://hengyuhang61-creator.github.io/research-decision-engine/#atlas) · [Download the release assets and checksums](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v0.4.0)
