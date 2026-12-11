# Living Manuscript

[Compare two rates, revise a Word paper or connect an executed notebook](ADMISSIONS.md). This second study requires RDE 1.4. The original lift example below retains its own pinned requirements.

[Open the interactive study](https://hengyuhang61-creator.github.io/research-decision-engine/studio/) · [Three-page paper](https://hengyuhang61-creator.github.io/research-decision-engine/studio/study.pdf) · [Editable Word](https://hengyuhang61-creator.github.io/research-decision-engine/studio/study.docx) · [Notebook](replay.ipynb)

**Can you still use a low-angle lift slope when the next tunnel measurements arrive?** Choose the first draft, edit the author paragraph, then add 21 observations. Check the first miss, compare the measured and fitted curves and export a new report. The browser uses local JavaScript, no external scripts, uploads or model calls. To work offline, open `site/studio/index.html` from the repository with its sibling files.

## Bring your own measurements

Use **Use my data** with a plain UTF-8 CSV. The header is `series,x,y`. Use one to six short series names, up to 10,000 rows, decimal points, no quoted fields and unique x per series. Specify units in the axis labels. Each series needs at least three points at or below the fit cutoff and one above it. All observations have equal weight. The decision uses the largest absolute error in the observed test set. Choose a tolerance suited to the measurement. Near a numerical tie, inspect the unrounded output and precision of the data.

Save a project as JSON and reopen it through the same file selector. Saving includes the data, range, tolerance and your text. Check your own paragraph after a revision. The browser can export the current SVG, prediction CSV and a short DOCX with two embedded plots, Office Math and a native table. Word downloads are snapshots. Changes to the files do not trigger background execution.

## Reproduce the full case

From this directory in a fresh Python 3.12 environment, run the commands below or install the same dependencies and run [replay.ipynb](replay.ipynb) in Jupyter.

```sh
python -m pip install -r requirements.txt
python case.py runs/short short
python case.py runs/extended extended --previous runs/short
python case.py runs/full full --previous runs/extended
python check.py runs/short runs/extended runs/full
```

Use new output directories. To test a real author edit, open `runs/short/Manuscript.docx` in Word or WPS. Edit the paragraph under **What the slope leaves open** or **Data and authorship** in place. Keep the **Author text** style. Save a separate `edited.docx`, then run

```sh
python case.py runs/revised extended --previous runs/short --edited-word edited.docx
```

Only those two plain-text paragraphs are imported. The original stays intact. Changing ordinary managed paragraph text, cell text or paragraph count triggers review. Figures, equations, comments, formatting, tracked changes and arbitrary Word structures are outside the import contract. Keep the source document. Review the revised paper before use.

RDE 1.3.0 checks the previous ledger and traces the changed CSV through the fit, figures, manuscript and claim. The case recomputes the fits even when calibration data stay fixed. `changes.json` records previous and current passages, rows added or removed and the first counterexample. `refitted` indicates a change in coefficients or fit count. The scientific rule is explicit in [living.py](living.py). A human still determines whether that rule is appropriate.

The publication engine validates the manuscript and produces Markdown, Quarto, LaTeX and DOCX through Pandoc. The styled derivative is `Manuscript.docx`. Data, editable SVG, source and hash receipts travel with the study. `check.py` independently fits the lines by SciPy SVD and checks every held-out error, the ledger and Word objects. The downloadable PDF is a WPS rendering. TeX and Quarto are source exports.

## Integrate just the comparison

Copy [living.py](living.py) alongside a notebook or import it from this checkout. It uses only the Python standard library. These example modules are outside the 1.3.0 wheel.

```python
from pathlib import Path
from living import analyze, revision

def run(file):
    return analyze(Path(file).read_text(encoding="utf8"), cutoff=6.5, tolerance=.05)

before = run("runs/short/observations.csv")
after = run("runs/extended/observations.csv")
delta = revision(before, after)
assert delta["all_within"] == "withdrawn"
assert len(delta["added"]) == 21
print(delta["first_breach"])
```

For a different model, use `revise_sections(draft, baseline, replacement)` on RDE manuscript dictionaries with stable section IDs. Author-owned sections start with `author-`. The function preserves draft order, additional author sections and ancillary metadata. It protects managed content and raises on conflicts. Reconcile changes to references and declarations separately. [case.py](case.py) illustrates the bridge to `rde.academic_evidence` and `rde.publication`. The full manuscript narrative is specific to this frozen archive.

## Evidence and scope

The [Turbulence Modeling Resource force file](https://tmbwg.github.io/turbmodels/NACA0012_validation/CLCD_Ladson_expdata.dat) supplies 53 observations. The original experimental source is Charles L. Ladson, [NASA TM 4074](https://ntrs.nasa.gov/citations/19880019495), 1988, Tables IX, XI, XIII and discussion of Figs. 17–23. The file reproduces US government measurement data from NASA Langley. Only the numerical data are included. The TMR labels 80, 120 and 180 correspond to Reynolds numbers 5.95, 6.00 and 5.95 million. The table heading for 80 includes a W. The published TMR file is kept byte-for-byte. Its 0.8873 at 8.30° differs from the printed 0.8872. Substitution leaves the default maximum and failure count unchanged.

| Maximum included angle | Test points | Misses above 0.05 | Worst absolute error |
| --- | ---: | ---: | ---: |
| 10.5° | 6 | 0 | 0.02132 |
| 17.5° | 27 | 15 | 0.24081 |
| 19.5° | 33 | 21 | 1.02380 |

The calibration set has 20 observations at angles up to 6.5°. At 17.5° the first misses occur at 13.08°, 13.26° and 13.31°. All are on the rising branch. Extrapolation error therefore appears before the later lift drop. The discrete points cannot establish the precise onset, cause, stall angle or safety limit. The cutoffs and tolerance are exploratory, chosen after seeing the archive. The three series share a facility. They cannot establish transfer to an independent tunnel.

## What changed the writing

[Atlas counts and source locators](../../site/studio/atlas.json) come from 400 hash-checked training articles. For each of four existing subject labels, take the first 100 English PMC JATS research articles sorted by SHA-256. The source index contains 10,521 works, including 9,993 from the PMC acquisition channel. The holdout was excluded. The [script](atlas.py) uses RDE's section parser, explicit figure cross-references and lexical cues. Run `python atlas.py works.jsonl fulltext` with the matching local Writing Atlas index and hash-addressed source tree. That corpus is not bundled. The JSON provides public paper links and locators for comparison candidates.

| Subject label | Results detected | Figure cited | First paragraph cites figure | Comparison cue in first figure paragraph or next |
| --- | ---: | ---: | ---: | ---: |
| Fluid dynamics | 60 | 58 | 42 | 22 |
| Materials | 44 | 43 | 35 | 17 |
| Earth and environment | 66 | 60 | 36 | 27 |
| Computing | 64 | 60 | 32 | 17 |

The last two columns use the figure-citing subset. The traversal order is that of the RDE parser, including nested sections. A classifier error matters here. [Heart rate turbulence](https://doi.org/10.1371/journal.pone.0101307) entered the fluid label. Counts describe this extraction only. They do not establish quality or a journal rule.

Two source checks shaped this paper. The [Francis turbine study](https://doi.org/10.1016/j.heliyon.2019.e02441), Results, first detected figure paragraph, connects blade numbers to a plotted load. Here the reader can find the worst residual by grit and angle. The [rainfall study](https://doi.org/10.1371/journal.pone.0299998), Results, second detected paragraph, establishes the no-rain comparison before discussing the change. Here the calibration line and its range precede the error interpretation. The local slope in Ladson motivates the question. Sensitivity to the cutoff and an unresolved mechanism belong in the discussion. No source text was redistributed.
