# Scientific writing

Start with a research request and the evidence the reader should be able to trace. RDE suggests research purposes, methods, and presentation priorities. A request emphasizing prediction calls for a meaningful baseline and a split that matches what will be unseen. A request emphasizing mechanism calls for discriminating observations. A request involving both can compose the two.

| Interface | Purpose |
| --- | --- |
| `rde writing strategies` | Source-linked options, provisional defaults, and full-text case locators |
| `rde writing brief REQUEST --evidence evidence.json` | Inspect strategy selection, available tools, retrieved examples, and host model messages |
| `rde writing draft REQUEST --evidence evidence.json` | Generate free Markdown with the configured loopback model and retain exact request and response |
| `rde writing review-draft DRAFT.md evidence.json` | Check explicit evidence-pointer coverage |
| MCP `prepare_scientific_writing` | Use the same brief in a host model without requiring a local inference server |
| `rde writing generate` | Materialize author-frozen claims using the existing evidence-bound writing policy |

`brief` and `draft` accept repeated `--strategy` options in the requested order and `--discipline`. Automatic selection recognizes a scoped English and Chinese cue list. Fluid-dynamics cues select corresponding cases when the author did not supply a discipline. Case retrieval is over the reviewed case catalog packaged with RDE. Use Paper Atlas or a source search when the question calls for additional cases. `--without-cases` disables retrieval for comparison runs.

### Evidence and publication

Supply an array of evidence entries. For example, a computed result may carry its quantitative value, unit, definition, uncertainty status, and locator in the execution output.

```json
[
  {
    "id": "experiment",
    "kind": "executed analysis",
    "locator": "analysis/metrics.json, mean-error",
    "content": "Use the stored estimate, units, comparator, sampling support and any applicable uncertainty."
  }
]
```

Factual claims may carry `[evidence:experiment]`. These pointers help an editor return to the source. The advisory checks pointer IDs. Use `rde academic plan --evidence` with an academic evidence ledger to verify declared result bindings, and `rde academic impact` after a source changes. Check scientific interpretation against the actual record. Publish a reviewed document through the [Manuscript Specification and Publication Engine](publication.md).

### Sources and scope

The strategy catalog distinguishes purpose, method, and presentation. REF uses originality, significance, and rigour in its assessment context. PLOS One applies its own publication criteria. DORA emphasizes the merits of specific research outputs. EQUATOR organizes guidelines by health-study design. Manchester Phrasebank describes communicative moves. The catalog preserves these scopes and uses the academic and journal atlases for applicable requirements.

The case catalog stores original-source locators, acquisition version and checksum, the observed practice, a transferable action, and its applicability limit. Raw publications remain with their respective sources or in licensed local acquisition records. The existing Writing Atlas estimates descriptive values separately by cohort and format. For example, in the v2 JATS fluid-dynamics Results training cell, the work-level mean sentence length had p10 18.39, median 23.20, and p90 29.60 words across 355 works. About 81% of 89 held-out works fell within those descriptive bounds. A PDF Results cohort of 48 training works had a median extracted section length of 1,902 words. PDF extraction and corpus inclusion shape the estimate. The free draft imposes no paragraph, word, or sentence targets, and retrieves up to two applicable cases by default. [Writing Atlas reference summary](../examples/expression/writing-reference-v2-summary.json)

### Local draft with an archived example

The [airfoil example](../examples/scientific-writing-airfoil/README.md) uses the same analysis, figure, and writing interfaces used in the local acceptance run. The goal is prediction across archive conditions. Its design and manuscript make the grouping, comparators, and transfer scope visible.
