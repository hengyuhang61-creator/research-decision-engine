# Source-located paper analysis

The depth analyzer reads the exact file identified by an Atlas record. It records methodological steps, literal equations and mathematical objects, numeric settings with units, figure captions with related passages, and claims about comparison or scope. Domains cover CFD verification, finite element analysis, statistics, numerical methods and hydrology. Each domain has its own observation fields and a reuse rule that requires evidence for several fields together.

## Run a paper

```python
from rde.paper_depth import analyze_paper, evaluate_depth

paper = analyze_paper("atlas2", "ntrs:ntrs:20080014300")
checked = analyze_paper(
    "atlas2",
    "ntrs:ntrs:20080014300",
    review="examples/atlas/depth-source-review.json",
)
review = evaluate_depth("atlas2", "examples/atlas/depth-source-review.json")
holdout = evaluate_depth("atlas2", "examples/atlas/depth-holdout-review.json")
```

An automatic profile follows the Atlas discipline when supported. Set `profile` explicitly to apply a different domain vocabulary. Public access is the default, and private Atlas records require the explicit `include_private` option. Profiled PDFs have page and text-line locators. JATS records use structured node paths and can retain native formula objects. When numeric candidates differ across the inspected source, `ambiguous_settings` identifies the slot. The separate candidate values keep each setting bound to its own scope. The analyzer considers up to 60 PDF pages and 18 candidates per slot.

## Review levels

| Level | Admission |
| --- | --- |
| `machine_candidate` | A domain pattern locates qualifying text or a structured source object. |
| `source_checked` | The exact source hash and citation URL agree with a frozen manual review, and the cited excerpt occurs on the reviewed page or at the reviewed node. A reviewed scalar must match the candidate value. |
| `source_checked_reuse_rule` | Every evidence field required by the rule has a matching source-checked candidate. Transfer to a different study still needs a study-specific check. |
| `subject_matter_validation` | The current analyzer reports this as `not_performed`. |

An absent eligible field, an unsupported discipline, or unavailable profiled full text produces an explicit abstention. Figures carry candidate purpose and links to text that cites the label. A profile can support interpretation of a figure's role while numeric chart content still requires the data or a separate graphic readback. PDF reading order depends on font and page structure. Equation text can be partial. Read the normalized locators and actual PDF for mathematical proof, complete parameter tables or OCR-only sources.

## Evaluation

The [purposive source review](../examples/atlas/depth-source-review.json) contains 12 PDF papers across five domains. It recovered 39 checked observations and verified 11 explicit abstentions. The source checks include a CFD reference Mach number and distinct workshop-submission count, a finite element weak-form equation, the number of breakpoints in a synthetic data demonstration, and hydrological efficiency metrics. The review fixture was frozen before executing the extractor. The domain vocabulary was informed by examples during development. The separate [off-fixture review](../examples/atlas/depth-holdout-review.json) used six unseen papers after fixing the initial extractor. It includes an HESS article and a JATS paper. The initial rules recovered three of seven positive checks and verified all six abstentions. Improvements for phrasing variants and name wrapping recovered the four misses in a regression on the same sample.

Each review output counts recovered source observations, missed slots, grounding mismatches, spurious candidates and verified abstentions. It publishes source-only metadata and locators for the checks. A separate 59-paper coverage run found candidates in 51 papers, with 154 figure captions linked to another textual reference and eight numeric or categorical setting candidates. Its required evidence combinations remained incomplete for standalone reuse rules. Estimating precision or recall over all documents and claims requires a larger, independently annotated probability sample.

## New engineering sources

The [sampling plan](../examples/atlas/depth-engineering-sampling.json) adds civil engineering PDFs in hydrology, metrology and materials. HESS accepts Crossref VoR CC BY 3.0 or 4.0 and a PDF on the official Copernicus journal host. NIST report DOIs must redirect to an official PDF under the NIST publications path. NIST report-level redistribution permission remains unverified and the archive retains that status. The public corpus manifest carries only identifiers, hashes, metadata and rights. [Crossref](https://api.crossref.org/journals/1607-7938) · [HESS licence policy](https://www.hydrology-and-earth-system-sciences.net/policies/licence_and_copyright.html) · [NIST reports](https://www.nist.gov/nist-research-library/nist-technical-series-publications)

```python
from rde.paper_corpus import acquire_corpus, profile_corpus

acquire_corpus(
    "civil-engineering",
    sampling="examples/atlas/depth-engineering-sampling.json",
    providers=["hess", "nist"],
    known_corpora=["previous-corpus"],
    workers=4,
)
profile_corpus("civil-engineering", workers=2)
```

The existing parser uses pypdf text extraction, which applies the PDF transformation matrices and line-spacing checks. That implementation informed the separation of exact source bytes from normalized passages. Selected PyMuPDF issues also showed that vector and table geometry need verification independent of text extraction. [pypdf source](https://github.com/py-pdf/pypdf/blob/51a284c93a1bbeecf97589d49540b3c970d199ca/pypdf/_text_extraction/__init__.py) · [PyMuPDF table geometry issue](https://github.com/pymupdf/PyMuPDF/issues/5311)
