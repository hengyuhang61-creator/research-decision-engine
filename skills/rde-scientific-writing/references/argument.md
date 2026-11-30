# Scientific argument

## Open with the decision

Write the question so the reader can tell what evidence would change the answer. When the goal is prediction, specify what will be unseen and whether the inputs are available when a prediction is made. Match the holdout unit and baseline to that use. For explanation, state which competing mechanisms predict different observations. For description, establish the observation and the sampled domain. For a new method, identify the failure mode of the current method and the comparison that tests the proposed change.

## Let the analysis determine the structure

- **Introduction.** Move from a concrete scientific problem to the unresolved comparison. Identify the consequence of resolving it and write a contribution the reported evidence can support.
- **Methods.** Make the unit of analysis, data provenance, exclusions, estimator, and comparator reconstructable. Define symbols at first use, specify assumptions where they enter, and use math where it makes a choice precise. Give implementation detail where it affects reproducibility.
- **Results.** Give each paragraph a question or finding. Lead with the scientifically relevant comparison and provide enough numbers for the reader to judge its size. Use a table for exact values and a figure for a pattern, spatial relation, or sensitivity. Name exceptions that could change the interpretation. Distinguish uncertainty intervals, dispersion, variability over conditions, and sensitivity to an analysis decision.
- **Discussion.** Explain what changed in understanding or practice and why. If a model gains accuracy when several inputs change together, use a matched comparison to identify the contribution of a single input. If a mechanism appears plausible, describe an independent observable or control that would discriminate it. Remove literature, background and summaries that carry no inference forward.
- **Figures and captions.** Keep the compared quantities on compatible axes and mark the conditions, reference scales, and support. Define what each mark and interval means. Cite the exact figure from the relevant sentence and keep the plotted data with its editable source.

## Learn a specific move from a paper

| When to open the source | What to inspect and transfer |
| --- | --- |
| Prediction and explanation are getting mixed | Galit Shmueli, *To Explain or to Predict?*, Figure 1 and the data partitioning and evaluation discussions. Decide whether the task links constructs to observations or predicts unseen observables, then choose the validation accordingly. [Full text](https://arxiv.org/pdf/1101.0891v1) |
| Two mechanisms fit a similar pattern | Clauset, Shalizi and Newman, §3.1 Eq. (3.1) and §4 Fig. 4.1. Define where the model applies before comparing it with alternatives. Use their reasoning about support, leaving the fitting method to the needs of your task. [Full text](https://arxiv.org/abs/0706.1062v2) |
| A local flow comparison depends on measurement coverage | Reising et al., methods, averaging definitions, and Fig. 18. Align measurement stations and match the quantity and support before interpreting discrepancies. A velocity profile above an optical blind zone supports inference only over its observed heights. [NASA paper](https://ntrs.nasa.gov/citations/20240014435) |
| A manuscript figure needs an auditable origin | Sandve et al., Rules 7–9. Link each plotted comparison to its data and intermediate analysis. Record the exact analysis that supports the value stated in prose. [Full text](https://doi.org/10.1371/journal.pcbi.1003285) |

For a new claim, prefer the paper that actually reports the experiment or derivation. These examples teach moves a writer can transfer. Use the original authors, paper and precise location when citing any empirical result.
