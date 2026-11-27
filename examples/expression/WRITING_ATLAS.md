# Writing Atlas reference and cue benchmark

`rde.writing_calibration.calibrate_writing_corpora` measures existing public
Paper Atlas fulltext and fits chapter-level reference distributions. The output
contains paper identity, content SHA-256, provider, format, source URL, named
venue, type, and per-section coverage. The original local texts and
private-source records stay outside the release artifacts.

```sh
python examples/expression/calibrate_full_atlas.py ./writing-reference /path/to/corpus /path/to/engineering-corpus
```

The Python lookup uses one facet at a time and can retrieve a named section,
metric and cohort.

```python
from rde.writing_calibration import lookup_writing_reference

methods = lookup_writing_reference(
    "./writing-reference", "methods", venue="PLOS ONE",
    source_format="jats", metric="mean_sentence_words",
)
```

## What the reference measures

JATS observations distinguish lexical counts, sentence and paragraph
distributions, grammatical and stance cues, discourse-move and argument cues,
and typed bibliography, figure, table and equation cross-references. Section
roles are inherited from the Paper Atlas parser. A paper contributes one
statistical value per metric and role. Exact DOI and identical-content
duplicates are excluded. Different file versions with no persistent work
identifier can still require reconciliation.

The holdout assignment operates on work identity. Each qualifying record
retains its train and holdout support, p10, p25, p50, p75 and p90, plus the
observed share of held-out values contained in the train p10–p90 band. The
default floor is 25 training works and 10 held-out works for each reported
metric. Sparse cells return an abstention with observed cohort counts. The
results characterize held corpora and their provider-specific composition.

PDF text and section heuristics use separate reference cohorts. PDF word counts
depend on recovered section headings, and the PDF
path suppresses sentence and paragraph distributions and argument scoring.
Sources with unreliable reading order may move text between sections. The
pypdf extraction logs retain warnings about malformed PDF objects or partially
decoded text.

Structured citation co-location counts claim-cue paragraphs that also contain
one or more JATS reference types. It cannot determine whether a citation
entails the statement, whether an experiment supports a claim under the
paper's actual conditions, or whether conclusions follow across sections.
[JATS cross-reference element](https://jats.nlm.nih.gov/publishing/tag-library/1.4/element/xref.html) · [Argumentation annotation scheme](https://doi.org/10.3115/977035.977051)

## Observed corpus coverage

The completed replay contains 10,521 unique works, with 10,086 English JATS
works and 435 text-PDF works. The stable split yields 8,460 training and 2,061
held-out works. It provides 54,769 structured section-role observations and
1,240 PDF section-role observations.

The sample floor leaves 15,621 descriptive section-metric cells. JATS coverage
includes qualifying strata for 17 disciplines, 27 named venues and eight article
types. PMC OA contributes 9,993 works, so the broad corpus still has a strong
provider concentration. The PDF cohorts have useful venue-level lexical
coverage and limited evidence on individual engineering disciplines.

The overall JATS Methods reference measures 22.0638 words per sentence at the
training median. The training p10–p90 band contains 79.07% of 1,333 held-out works.
The PLOS ONE Methods cohort has 427 training and 101 held-out works, with 80.20%
of the held-out values falling within the training p10–p90 band. The exact
queries and input hashes are recorded in the
[observed summary](writing-reference-v2-summary.json).

## Source-anchored cue score

The annotation exercise chose 60 sentence positions from six public papers,
including environmental modeling, computing, economics, fluid dynamics and
control studies. A single assistant annotated the frozen sentences against
eight defined labels before computing the cue predictions. Release files retain
the sources, text fingerprints, independent labels, and misclassifications.
There was no second rater. The positional sample does not establish the
distribution of rhetorical roles within the complete papers.

The fixed lexical detector achieved micro precision 0.538, recall 0.179 and
F1 0.269 against this exercise, with 14 true positives, 12 false positives and
64 false negatives. Gap and limitation cues missed every reference instance.
These measurements support retaining cue counts as surface diagnostics.
Use declared roles and evidence pointers for structural conformance. Semantic
quality and entailment need separate evidence review.

The source download identities and exact anchors are listed in
[writing-annotations.json](writing-annotations.json). The complete score is in
[writing-benchmark.json](writing-benchmark.json). Replay with the same bytes
at each source ID.

```sh
python examples/expression/score_writing_cues.py ./score.json design=./groundwater-design.xml mekong=./groundwater-mekong.xml computing=./sci-computing.xml finance=./finance.xml wind=./wind.xml vehicle=./vehicle.xml
```
