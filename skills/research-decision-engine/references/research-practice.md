# Working from papers and data

## Read the evidence that owns the claim

Search for the original experiment, method, dataset or standard using study identifiers and terms for the actual observable. Open its relevant section and inspect the associated figure, caption, table and any needed supplement. For an empirical claim, note the case, measured quantity, coordinate system, normalization, processing and uncertainty. For a theoretical expression, note the assumptions, dimensions, domain and what an experiment could observe. Resolve a disagreement by checking which source measured or computed the claimed quantity.

Read one or two applicable examples when the paper's reasoning or presentation is the hard part. Write down the move you are borrowing, the exact locus, and the assumption that controls transfer.

- **Friedlander et al.** identify velocity-profile stations on a wall-pressure overview and then compare local profiles and stress observables. See grid-study Fig. 7 and results Figs. 15–21. For a spatially varying interaction, use a shared coordinate to connect the overview with representative profiles. State which station and which observable support each sentence. [NASA accepted manuscript](https://ntrs.nasa.gov/citations/20240014430)
- **Reising et al.** state the PIV optical access limit and define Reynolds and Favre averages before comparing measured and computed profiles. Figure 18 aligns mean axial velocities at the probe survey stations. Before interpreting a discrepancy, audit measurement support and averaging conventions. A finite-height velocity sample supports a local observation. A wall-shear claim needs its own observable. [NASA manuscript, methods, averaging definitions and Fig. 18](https://ntrs.nasa.gov/citations/20240014435)
- **Clauset, Shalizi and Newman** state a fitted model's lower support threshold and show how similar-looking tails can represent different processes. See §3.1 Eq. (3.1) and §4 Fig. 4.1. Use a plausible rival explanation and a comparison that could distinguish it. If the measurements cannot resolve the alternatives, say which new observation would. [Paper](https://arxiv.org/abs/0706.1062v2)
- **Sandve et al.** connect results to scripts, inputs, intermediate computations and the data behind each plot. Rules 1, 5 and 7–9 are especially useful for reproducible figures. Save the plotting data and code next to the editable figure and use the same result identifiers in the manuscript and run record. [Publisher full text](https://doi.org/10.1371/journal.pcbi.1003285)

## Make the comparison and its consequences visible

Choose analysis and software around the quantity. Use methods and tools the host can actually run. Inspect input columns, units and provenance. Match sample conditions and support before comparing groups. Check whether interpolation, aggregation, reference scales or sampling would affect the result. When an alternative reduction could change the ordering, show the sensitivity or state its consequence. Distinguish measurement uncertainty, sensitivity to analysis choices and numerical reproducibility.

Organize results around defensible scientific claims. Introduce the comparison and its purpose, report the relevant numbers and where they come from, then interpret the pattern and its boundary. Show the comparison on common axes and include support or uncertainty where it affects interpretation. Use original scientific language and let the quantity dictate the table, equation or figure. Close the discussion with a concrete measurement, control, or analysis that could decide an open question.

Save the editable source as well as any requested export. For a data figure, retain source data, the figure script and vector or native output. For math, use TeX, MathML, Office Math or another editable representation appropriate to the manuscript. For quantitative claims, retain the units, comparator, method and locator in the executed result. Reopen the final files and verify any cross-references and reported values.

## Turn a research lead into a discriminating test

Search for the same decision under another observable or in another field. Identify what made the comparison work there, then compare the closest study to the new data, decision and budget. Name a plausible rival explanation and an outcome that would change the decision. Use a strong, simple baseline and compare on the same frozen evaluation population. Where observation placement matters, keep the measurement count fixed while changing coverage. Report where a proposed method helps and where it loses. A mean and a tail metric can matter even when the proposed method wins more individual comparisons.

The [USCRN sampling replay](https://github.com/hengyuhang61-creator/research-decision-engine/tree/main/benchmarks/sparse-temperature) tests a six-observation budget with a uniform baseline and two solar-timed designs. It compares fixed timing, geometry-informed timing, and gap filling, then decomposes missed range into high and low errors. Use it as a worked design example. An idea can justify a focused experiment before any claim of novelty or generality.
