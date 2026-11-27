# RPA parser holdout

The parser was frozen at commit 65f05cb5f6e65c12837c23dc3315bc655e4d5e0a before this check. Ten downloaded files represent seven works. Three works have a publisher JATS/PDF pair. A separate XML DOM traversal of the original JATS supplied the label reference. This verifies recovery of supplied tags and captions in this sample. The comparison has no independent annotation of scientific content or PDF regions.

| Work | Input formats | JATS figures / tables | JATS display / inline formula elements | PDF figure / table candidates | PDF numbered-formula candidates |
| --- | --- | ---: | ---: | ---: | ---: |
| Robust groundwater experimental design | JATS, PDF | 20 / 3 | 11 / 12 | 20 / 3 | 0 |
| Mekong Delta groundwater vulnerability | JATS, PDF | 8 / 2 | 0 / 0 | 8 / 2 | 0 |
| Best practices for scientific computing | JATS, PDF | 0 / 0 | 3 / 0 | 0 / 0 | 0 |
| Entropy formula for the Ricci flow | PDF | — | — | 0 / 0 | 0 |
| Binary black hole merger observation | PDF | — | — | 4 / 0 | 0 |
| Data-driven solutions of nonlinear PDEs | PDF | — | — | 4 / 4 | 12 |
| Batch normalization | PDF | — | — | 4 / 0 | 0 |

- All ten files met the profile's full-text coverage gate. The paired PDF caption labels recovered all 28 figure and five table labels in the JATS reference, with no extra labels. The seven PDF files took a median 0.62 s and the three JATS files took a median 0.050 s on this Windows host with pypdf 7.2.0. These are single per-file measurements.
- The three JATS files agreed with independent counts of 14 display and 12 inline formula elements. Only 23 elements contained editable MathML or TeX. The paired PDF parser missed all five numbered groundwater formulas. Page 5 of that article shows numbered equations (2) and (3) on a rendered page. The PDF counts describe detector hits. A zero cannot establish equation absence.
- The paired PDFs yielded 15.2%, 22.9% and 16.1% more tokens, respectively, than the JATS body. PDF lines can include header, footer, table, and equation text. Use parser-format strata for body length, sentence length, and other language statistics.
- Manual reading of the first cue of each detected family in six documents found several false author-method attributions. The groundwater article mentions randomized particle swarm searches as future work and gives a generic example of an objective. The PDE study mentions local time-stepping in background. The LIGO credible interval and the PDE comparison against a reference are explicit reporting signals. A cue alone cannot qualify a method. Use the hash-bound passage workflow for claims that enter a method.
- Parser 1.1 corrects section-role problems found during this check. It recognizes numbered headings, preserves structured abstracts, and prefers a recognized heading over conflicting JATS metadata. Mixed results/discussion headings have their own roles. These corrections were prompted by this holdout, so section-role accuracy still needs a fresh independently annotated sample.

## Source files

- Groundwater experimental design. [JATS](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0254620&type=manuscript) · [PDF](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0254620&type=printable)
- Mekong groundwater vulnerability. [JATS](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0292991&type=manuscript) · [PDF](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0292991&type=printable)
- Scientific computing practices. [JATS](https://journals.plos.org/plosbiology/article/file?id=10.1371/journal.pbio.1001745&type=manuscript) · [PDF](https://journals.plos.org/plosbiology/article/file?id=10.1371/journal.pbio.1001745&type=printable)
- Other PDFs. [Ricci flow](https://arxiv.org/pdf/math/0211159) · [LIGO discovery](https://arxiv.org/pdf/1602.03837) · [PINN PDE](https://arxiv.org/pdf/1711.10561) · [Batch normalization](https://arxiv.org/pdf/1502.03167)

## Upstream checks

- RPA calls pypdf's plain PageObject.extract_text() and PDF page boxes. Its implementation, text-extraction tests, and license were reviewed. Open issues report misplaced word boundaries and font-related failures. The holdout did not reproduce those reported failures. [pypdf source](https://github.com/py-pdf/pypdf/blob/966627c0534de8c684bfd98d97b6bb7e862dd266/pypdf/_page.py) · [tests](https://github.com/py-pdf/pypdf/blob/966627c0534de8c684bfd98d97b6bb7e862dd266/tests/test_text_extraction.py) · [license](https://github.com/py-pdf/pypdf/blob/966627c0534de8c684bfd98d97b6bb7e862dd266/LICENSE) · [#4502](https://github.com/py-pdf/pypdf/issues/4502) · [#4480](https://github.com/py-pdf/pypdf/issues/4480)
- NCBI's JATS stylesheets were reviewed at pinned revision e4d6de77a8f4cf4bf21274067fea2ebbee0844b9 for section, figure and formula dispatch. Python ElementTree performs RPA's XML extraction. [JATS reference transform](https://github.com/ncbi/JATSPreviewStylesheets/blob/e4d6de77a8f4cf4bf21274067fea2ebbee0844b9/xslt/main/jats-html.xsl)
