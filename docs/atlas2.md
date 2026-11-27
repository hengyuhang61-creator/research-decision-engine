# Research Paper Atlas 2.0

Atlas 2.0 adds a layered SQLite catalog over existing corpus databases and explicit local research folders. Each catalog stores byte identifiers and source locations. Input databases open read only, original PDFs stay at their source paths, and imported Factory analysis records retain their original verification levels.

| Layer | Admission criterion | Use |
| --- | --- | --- |
| Statistical | Full-text profile passed its parser coverage checks | Format-specific measured and proxy distributions |
| Professional | Statistical admission, a subject sampling label, and a recognized or reported work type | Bibliography and method search by discipline and work type |
| Layout | Parsed PDF with available CropBox geometry | Page counts and physical page-size comparisons by source and venue |
| Deep | Profiled PDF, exact source SHA-256 and a short matching excerpt at every cited PDF page | Source-located scientific parameter observations, methods and limitations |

Inventory records can also describe bibliographic entries, reported analyses or download failures. A file hash measures byte identity. A distinct work identity uses DOI where available, then a conservative exact normalized title, then filename-independent file hash or source key. A work can have multiple editions and several provenance rows. Layer counts deduplicate by SHA-256. The statistical reference function retains one measurement per work identity within each discipline, format and work-type group. A source site's ranking and subject query affect the resulting sample. JOSS software papers, NASA repository reports and GMD articles serve distinct reference groups. The summary groups licence labels case-insensitively. Individual records retain the provider's spelling.

## Acquisition and replay

Install the `atlas` extra and use the [engineering PDF sampling plan](../examples/atlas/engineering-pdf-sampling.json).

```python
from rde.paper_corpus import acquire_corpus, profile_corpus
from rde.paper_atlas import atlas_records, atlas_reference, atlas_summary, build_atlas

prior = "previous-corpus"
engineering = "engineering-corpus"
acquire_corpus(
    engineering,
    sampling="examples/atlas/engineering-pdf-sampling.json",
    providers=["joss", "gmd"],
    known_corpora=[prior],
    per_stratum=55,
    workers=4,
)
profile_corpus(engineering, workers=2)
build_atlas("atlas2", corpora=[prior, engineering])
layout_examples = atlas_records("atlas2", layer="layout", discipline="structural-engineering")
page_distribution = atlas_reference("atlas2", "page_count", material="pdf")
public_summary = atlas_summary("atlas2")
```

For NASA reports use `providers=["ntrs"]` in a separate shard and choose one profile worker if parser memory is constrained. `known_corpora` skips already-held provider keys, DOIs and sufficiently long normalized titles. Corpus ingestion validates PDF shape and a 24 MiB per-object limit. Source failures and parser failures remain available in the corpus database. `retry_failed=True` resumes failed downloads or failed profiles on an explicit request.

Use the [annotated PDF records](../examples/atlas/deep-observations.json) with the `deep_annotations` argument once the three matching source hashes are in the selected shards. `atlas_records(..., layer="deep")` returns the interpretation, reported values, units, page locators and conditions. The build verifies each quote on its declared page. Reopen evidence for the method-claim check with `atlas_evidence` and use the existing `paper_to_method` workflow. Quote existence acknowledges source location. Scientific interpretation, transfer and independent validation require evidence appropriate to the method.

## Source and permission decisions

- The JOSS and GMD providers restrict discovery to approved ISSNs and their journal DOI families. A Crossref deposit must link a publisher-host version-of-record PDF and explicitly declare a version-of-record CC BY 3.0 or 4.0 license. Those fields and the DOI remain attached to each record. [Crossref REST API documentation and source](https://github.com/CrossRef/rest-api-doc/tree/00b1cc2c90e62d49c82f5381710590a6d9ca53ff)
- JOSS served the tested version-of-record URLs. Its Rails controller resolves the published DOI and reads the paper's PDF URL for PDF responses. That implementation informed the publisher-host gate. Selected recent issues and the empty Releases listing were checked. [Pinned JOSS controller](https://github.com/openjournals/joss/blob/50d7440b4016aea5bfaa014c8e4d9b342a8dc62e/app/controllers/papers_controller.rb) · [JOSS paper access](https://joss.theoj.org/papers/10.21105/joss.03556)
- GMD source and distribution checks used Crossref records and actual HTTP PDF transfers. Venue policy is accessible from the publisher. [Geoscientific Model Development licence and copyright](https://www.geoscientific-model-development.net/about/licence_and_copyright.html)
- NASA ingestion requires public, curated and downloadable attachments and records the catalog distribution and rights statement separately. A public link alone leaves the article licence unknown. Some NASA objects are contractor or third-party reports. [NASA STI Repository](https://ntrs.nasa.gov/) · [Public citation API example](https://ntrs.nasa.gov/api/citations/search?q=low%20speed%20airfoil)
- An arXiv or PMC record keeps its inherited source-specific rights metadata. The public summary and record query emit no raw article files or raw PDF text. The evidence API opens an explicitly selected source for local, page-bound inspection.

## Private library and Factory bridge

Pass a library root with `01_papers/download_manifest.json` and `02_metadata/verified_records.json`. The adapter checks recorded hashes and keeps separate file versions, source URLs and unavailable transfer entries. A relocated manifest file can match by its original basename under `01_papers` through an exact hash check. Additional scanned roots are explicit and skip links and hidden and cache directories. A PDF with no owning metadata remains an unclassified file.

Pass Factory bridge exports with `papers.json`, optional `analysis-*.json` successful `analysis_get` envelopes, and optional original `weekly-*.json` reports. The Factory export can stay private and in a separate directory. Historic analysis and discovery notes preserve paper IDs and evidence levels. Optional formal `citation-index.json` and `discovery-citation-index.json` arrays link outgoing citations by `citing_paper_id`. Optional `pdf-sources.json` records bind an existing source index and page locators to the exact `pdf_sha256`. Sources can have a discovered URL or a reported historical full-text analysis while their currently held material remains metadata-only. Personal OS uses these bridge records and content hashes to attach analysis and page links. Atlas consumes the same evidence model without needing Personal OS or a Factory installation on a public machine.

By default summaries and record queries show only public data. `include_private=True` is a local, explicit choice for authorized readers. Keep the SQLite catalog, private records and evidence outputs on the authorized machine. Publish the public aggregate if a dataset needs to be shared.
