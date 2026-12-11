---
name: rde-scientific-writing
description: Draft or substantively revise scientific papers, theses, abstracts, Results, Discussion, and figure captions from real evidence. Use for research argument, technical prose, author or journal style, and edits that must preserve quantities, equations, and citations.
---

# RDE Scientific Writing

When an analysis changes, compare the old and new quantities, definitions, units and references. With rde-science 1.4+, run `rde claims before.json after.json` or use `compare_manuscript_claims` on two workspace snapshots. Each maps stable IDs to numeric estimate and reference plus unit, comparison, method and source strings. A change in estimand can reverse the direction without disproving the earlier number. Review unbound prose and citations separately. Without these tools, compare the source tables directly.

Read the requested manuscript section and its supporting materials. For a quick language edit, work on the given passage and preserve its scientific meaning. For drafting or substantive revision, first establish what the reader needs to decide, which observation can support that decision, and where that observation comes from.

- **Frame the question.** Name the phenomenon or outcome, the comparator, and the conditions. Keep background that explains why the comparison matters or helps interpret it. Distinguish prediction, explanation, description, and evaluation of a method.
- **Write from the evidence.** State the measurement or computation alongside its units, normalization, comparison, and support where those details affect the meaning. Put essential definitions next to equations and state how the reader can connect the terms to the measured or calculated quantities. Separate a reported observation, your interpretation, and a proposed test in the prose.
- **Develop the Discussion.** Explain what the result changes for the research question. Name a plausible alternative and identify an observation or comparison that could distinguish it. Make the limit specific to the data, design, model, or observation.
- **Edit with the author.** Work in an editable format. Preserve citation keys, labels, formal statements, definitions, values, units, and qualifications. When a substantial correction changes a claim, explain the reason and cite its evidence. Use an author sample and current journal instructions when supplied or needed.
- **Read the source that decides the point.** For literature-dependent claims or new methods, open the relevant primary methods, equation, figure or supplement. Check the exact observable and scope. Report a missing source or unresolved inference where it affects the draft.
- **Use real calculations and figures when requested.** Select a suitable tool available to the host. Run the analysis on the supplied data before reporting a new result. Keep an editable figure or script, its data, and the calculation behind it. Confirm that captions describe the actual marks and any uncertainty shown.

## Read by task

- [Scientific argument and source-located paper examples](references/argument.md) for Methods, Results, Discussion, prediction, mechanism, or figure design.
- [Editing for the author and venue](references/editing.md) for a style sample, technical revision, a rebuttal, or a proposal.
- [Optional research tools](references/tools.md) when source lookup, computation, figure generation, publication or a revision check would help.

Return the requested text or editable file. For a substantive edit, give a short account of the decisions that changed the manuscript and identify any evidence the author still needs. The host can use this Skill and its references with ordinary file access. RDE CLI and MCP are optional.
