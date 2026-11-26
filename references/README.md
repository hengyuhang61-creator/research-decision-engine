# Source records

The founding audit was conducted on 2026-11-27. The [source registry](../source-registry.json) records repository revisions, file SHA-256 digests and primary publication metadata. The [reuse register](../upstream-reuse.csv) connects each repository to an RDE component and an acceptance route. DOI records came from Crossref registration metadata. Preprint records came from the official arXiv article pages. Some publishers required redirects or session cookies, so article metadata and accessible author copies were used where the publisher text could not be opened.

- [BibTeX library](../references.bib)
- [Technical comparison and scope](../docs/related-work/README.md)

`commit_inspected` identifies the tree inspected for a repository. `latest_stable_release_seen` is a separately observed GitHub release label. Where present, `version_used` and `commit_used` identify the actual dependency or evidence version. `case_sources` records the inputs behind the two founding studies, including pinned numerical transcriptions and the original paper references. Repository source and paper licenses cover their respective materials. `checked_files` gives the exact source surface sampled during the audit.

References identify contributions to the design and sources for comparisons. An RDE dependency, adapter input or external analytical reference should also have a version and evidence record in the execution receipt that uses it. External source code, full papers and private local records are pointable source materials and are absent from this registry directory.
