# Writing, Figure and Mathematical Objects

From this checkout, install the open toolchain with `python -m pip install ".[science,atlas]"`. See the [wheel instructions](../../docs/codex.md) for an installation without a source checkout.
Pandoc adds editable Word and standalone Office Math. Typst adds formula PDF.
RDE discovers each command on PATH or through `RDE_PANDOC` and `RDE_TYPST`.

## Run a complete expression witness

```sh
python examples/expression/run_heat_study.py ./heat-study
```

The example solves steady harmonic conduction with SciPy on 9, 17 and 33 node grids.
It compares the field with a manufactured solution and records maximum errors
of approximately 0.00432250, 0.00110884 and 0.000277961. The two finest grids
give observed order 1.99610. The example reports numerical consistency for
these boundary conditions.

It exports a four-panel SVG, PDF and PNG with log-scale convergence, a scalar
map, contours and physical gradient directions. It derives the manufactured
field's zero Laplacian in SymPy and builds the same expression as editable
MathML, TeX, Typst and Office Math. The concise prose satisfies section-level
word and move targets while retaining the declared evidence links and numeric
literals. The resulting files include the typed specifications and SHA-256 receipts.

## Writing Atlas

The [full-corpus reference and cue benchmark](WRITING_ATLAS.md) extends the original 40-work example.

- `analyze_writing(sections, discipline=..., article_type=..., venue=...)`
  accepts role-keyed paragraphs. Each section reports distributions for sentence
  and paragraph lengths, cue rates with denominators, tagged move locations and
  discourse transitions. The glossary is optional.
- `analyze_writing_document(path, metadata)` measures an article and returns
  structured JATS references, section locators and source hashes when available.
- `writing_reference(reports, discipline=..., article_type=..., venue=...)`
  deduplicates papers, separates text PDF from structured JATS and abstains
  when a cell falls below the specified sample floor.
- `control_writing(blocks, policy)` chooses authored variants from evidence-bound
  section blocks, measures the resulting prose and checks explicit limits.
  Each block declares an ID, rhetorical move, claim IDs, evidence IDs and prose
  variants including `full`. The measured output and an invariant fingerprint
  document the scope of the control. Subject-matter review is needed for
  equivalent factual and scientific meaning across prose variants.

The local corpus sample includes 40 English JATS works across five provider
discipline strata. Sample sizes are reported by section and metric. Methods
sentence-length quartiles qualified in structural mechanics (8) and computer
science (5). The other three Methods cohorts and all individual venue cohorts
fell below the floor of five. The [summary](writing-reference-summary.json)
contains public provenance, selected distributions, and cohort sizes. Rerun
the full reference against an existing stage-3 corpus.

```sh
python examples/expression/calibrate_writing.py /path/to/corpus ./writing-reference.json
```

Rhetorical cues are patterned after the distinct functions in Manchester's
Academic Phrasebank. Hyland's separation of stance from engagement motivates
separate first-person, hedging and emphasis measures. SciCite represents the
citation span and the function label separately. RDE reports citation markers and
declared evidence IDs independently. The inspected SciCite reader did not run to
classify the forty-paper sample. [Academic Phrasebank](https://www.phrasebank.manchester.ac.uk/introducing-work/) · [Hyland](https://doi.org/10.1177/1461445605050365) · [SciCite reader](https://github.com/allenai/scicite/blob/b33a8cd0df5743c9d483b1d0fdce8ec62bc8f135/scicite/dataset_readers/citation_data_reader_scicite.py)

## Figure Atlas

`render_figure(spec, data, output)` accepts named observations, axis quantities
and units, line and marker settings, canvas dimensions, tick and formatting
options, and a caption with a declared data source. The panel kinds are
`line`, `scatter`, `errorbar`, `bar`, `distribution`, `heatmap`, `contour`,
`vector` and `streamline`. The source kind is `observed`, `computed` or
`schematic`. Scalar fields require a colorbar quantity and unit. Field arrays
are y-by-x and are bound to their x and y coordinates. Error bars accept symmetric
values or a lower and upper array. A logarithmic axis rejects nonpositive
observations and error bounds that cross zero.

`verify_figure(output)` checks the artifact digests and reopens physical canvas
sizes, SVG labels, panel identities and series IDs. It also records artist
settings, field bounds, contour levels, raster resolution and SVG style
structure. Numeric binding is checked on source and live artists. Contour and
streamline geometry derived by the backend does not expose recoverable raw data.

`inspect_pdf_region(path, page=..., bounds_pt=[x0,y0,x1,y1])` uses optional
PyMuPDF to profile a user-located PDF figure region. It measures contained
drawing operations, text spans and image placements through separate paths.
The [source measurements](figure-reference.json) report 624 vector paths and 66
text spans for one attention-visualization region and two raster-only regions.
Crops and third-party figures are excluded from the repository. A placement
can have measurable dimensions while its raster contents lack text or vector
evidence. [Matplotlib SVG backend](https://github.com/matplotlib/matplotlib/blob/v3.10.7/lib/matplotlib/backends/backend_svg.py) · [Scientific colour maps](https://doi.org/10.1038/s41467-020-19160-7) · [PyMuPDF drawing tests](https://github.com/pymupdf/PyMuPDF/blob/a4a46087494ff45254419861945facaf4f4f4826/tests/test_drawings.py)

## Mathematical objects

`compile_equation(spec)` accepts a typed expression tree. Variables declare
a quantity, exponents of the seven SI base units and optional real assumptions.
The engine checks sums, products, powers, quotients, elementary functions and
derivatives with their declared units. Set `identity` to request symbolic
simplification and supply `samples` for independent numerical point checks.
Source-domain predicates are recorded and checked at those points.

`render_equation(spec, output)` emits editable expression formats using SymPy,
with optional Pandoc DOCX/OMML and Typst PDF. `verify_equation(output)` reopens
the XML hierarchy, checks the editable Office equation against its exported
OMML, and verifies all hashes. The harmonic example was run with SymPy 1.14.0,
Pandoc 3.14 and Typst 0.15.1. The numerical sample covers one point and the
symbolic reduction does not establish the appropriate physical model, global
domains, or theorem-level formal validity. [SI Brochure](https://www.bipm.org/en/publications/si-brochure) · [SymPy MathML printer](https://github.com/sympy/sympy/blob/sympy-1.14.0/sympy/printing/mathml.py) · [Pandoc DOCX writer](https://github.com/jgm/pandoc/blob/3.14/src/Text/Pandoc/Writers/Docx/OpenXML.hs)
