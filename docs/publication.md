# Journal Atlas and manuscript publishing

Use a single evidence-bound manuscript with multiple target profiles. The study payload retains result IDs, measurements or receipt hashes. Sections, typed blocks and citations describe the manuscript content. The profile sets the draft layout, section labels, citation style and selected author-guide rules.

## Use

For an editable Markdown-only bundle, specify `--format markdown`. Without Pandoc, the built-in exporter preserves prose, source equations, tables, figures and a manifest. Citeproc and the journal layout require the external formatter.

Install Pandoc 3.1 or newer and set `RDE_PANDOC` when the executable is outside `PATH`. PDF also uses Typst. Put it on `PATH` or set `RDE_TYPST`. With the RDE `atlas` or `knowledge` extra, PDF verification reopens the pages and records their size and text count.

```python
from pathlib import Path

from rde.io import read
from rde.publication import journal_profile, list_journals, publish_manuscript, verify_publication

source = Path('manuscript.json')
receipt = publish_manuscript(read(source), 'draft', asset_root=source.parent,
                             profile='ieee-tac-paper', formats=['latex', 'docx', 'pdf'])
assert verify_publication('draft') == receipt
```

- [Manuscript JSON Schema](../spec/manuscript.schema.json) defines the contract. Use `schema_version: 1`, `study.id`, a title, an abstract and primary sections. Supported blocks are paragraphs with optional explicit CSL citation IDs, editable LaTeX display math, data-bound figures and row/column tables. Supplements have the same section structure.
- Use column-sized raster or self-contained SVG figures. A figure path is relative to `asset_root`. Figure assets are copied by content hash. Typst creates a vector PDF derivative for LaTeX and a 300 dpi compatibility PNG for Word when SVG needs conversion. The SVG remains in the bundle.
- Formats are `markdown`, `quarto`, `latex`, `docx`, `html`, `typst` and `pdf`. Editable Markdown and Quarto source include references and the CSL file when provided. HTML uses MathML, and DOCX uses Office Math. Generic Typst can use multiple columns and number equations. Generic LaTeX with tables exports a single column for breakable tables.
- Use `native_latex=True` with `formats=["latex"]` for `ieee-tac-paper` (IEEEtran) or `physical-review-e-article` (REVTeX). Compile the resulting source beside its assets using a local TeX distribution, for example `tectonic paper.tex`. The bundled wrappers were compiled through both actual classes. LaTeX uses the native single-column option when the manuscript has a breakable table. The `pdf` format continues to use the independently configurable Typst backend.
- Pass a trusted local `latex_template` written for Pandoc, `reference_docx` containing a Word style reference, or `csl` for a verified citation style. Supply any native TeX class and its companion files through the normal local TeX installation. Publisher template links in the registry point to the upstream distribution.
- The bundle separates `manuscript.json`, `profile.json` and `publication-manifest.json`. The manifest enumerates output files, tools, warnings and measurements. Compare `study_sha256` to hold computations fixed. Compare `manuscript_sha256` to hold scientific prose and figures references fixed. The inventory binds the figure bytes archived for each run.

## Scope of outlet profiles

`list_journals()` exposes the resolved registry. It contains four reusable RDE layouts and fifteen outlet records across engineering, physical sciences, numerical methods, multidisciplinary research and software. Records cite their specific author guide and upstream template. `official_requirements` lists implemented checks. `observed_practice` links measured venue observations where the sample exists. `unmapped` gives the remaining outlet-specific review items. [Venue measurement method and source sample](venue-practice.md)

Selected rules cover abstract length and paragraph form, title word count, required primary sections and declaration presence. Scientific adequacy, editorial eligibility and final production compliance require independent review. Third-party templates may have separate redistribution terms. The PLOS One practice record carries three actual PDF figure widths from two independent articles with its original measurement source.

## Implementation references

- Pandoc's default Typst and LaTeX writer templates support native document output. Inspected version 3.14 template sources, confirmed Pandoc JSON AST shapes locally and used its citeproc, DOCX, HTML, Typst and LaTeX writers. The upstream longtable limitation explains the compact LaTeX fallback. [Pandoc templates](https://github.com/jgm/pandoc/tree/3.14/data/templates) · [Pandoc issue #1023](https://github.com/jgm/pandoc/issues/1023)
- Citation Style Language provides the ready-to-run references styles for IEEE, APS, ASME, Nature and PLOS. Installed styles carry original metadata, attribution and license. [CSL notice](../src/rde/publication_data/CSL-NOTICE.md)
- JOSS connects a structured software article to Inara's editorial pipeline. Examined its public repository and tool layout and used its author guide to implement bounded section and disclosure presence checks. The JOSS production pipeline remains an external workflow. [Inara repository and source](https://github.com/openjournals/inara/tree/88ee5d656f147d801448ce77ad8375619d383df6) · [JOSS paper format](https://joss.readthedocs.io/en/latest/paper.html)
