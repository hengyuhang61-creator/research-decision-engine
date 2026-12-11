---
name: research-decision-engine
description: Plan and execute academic research from a brief, question, paper or dataset. Use for course papers, reports, theses, journal articles, literature reviews, scientific reproduction, tool selection, native studies and evidence-backed deliverables.
compatibility: Guidance uses ordinary file access. Optional RDE CLI and MCP require Python 3.11+. Native dependencies vary by task.
---

# Research Decision Engine

When an analysis changes, compare the old and new quantities, definitions, units and references. With rde-science 1.4+, run `rde claims before.json after.json` or use `compare_manuscript_claims` on two workspace snapshots. Each maps stable IDs to numeric estimate and reference plus unit, comparison, method and source strings. A change in estimand can reverse the direction without disproving the earlier number. Review unbound prose and citations separately. Without these tools, compare the source tables directly.

## Start with the scientific decision

Identify the quantity, comparison, and decision the reader needs. Inspect the materials for what was measured, what was calculated, and which links would need new evidence. Choose the work that can change the answer. A predictive result needs data held out in the way the method will be used. A mechanism claim needs an observation that could distinguish it from a competing explanation. An exploratory result needs its data scope and the next discriminating test.

When the conclusion depends on the literature, open the primary text. Find the equation or methods passage that defines the observable, then inspect the figure, caption or table that supports the claim. Look for acquisition limits, normalization, conditions and competing explanations in the discussion or supplement. Record a precise locator in the deliverable. Use one or two relevant papers to learn a specific move that helps this study. See [working from papers and data](references/research-practice.md).

For research ideation, look for precedent with the same decision or failure mode. Define a comparison that could reject your proposed improvement. The [worked design example](references/research-practice.md#turn-a-research-lead-into-a-discriminating-test) shows how to compare observation schedules under a shared budget.

For a sequential or adaptive decision, use [the adaptive replay design](references/research-practice.md#test-whether-an-adaptive-decision-earns-its-cost) to compare a live input with a matched fixed policy and test the value of its input at decision time.

Plan, calculate and draft with the tools available to the host. For institution rules and task evidence, open [academic task routing](references/academic.md). For a bounded paper case, cohort statistic, or native figure or publication operation, open [scientific artifacts](references/scientific-artifacts.md). Use whichever reference serves the task. The guidance here and those references are usable without RDE MCP.

For an unfamiliar method, missing scientific software, or repeated failure, use [research tool discovery](references/tool-discovery.md) to identify and try a suitable existing tool. For a profile comparison, a numerical acceptance claim, or a prediction from time-dependent inputs, use [research validation](references/research-validation.md) to decide what evidence the reported score supports.

## Complete the professional work

- For literature and scientific claims, find the primary paper through available search tools, `search_papers`, or the configured `search_paper_atlas`. Obtain the original with `acquire_paper_evidence` or a suitable PDF, JATS, PaperQA, or institutional reader. Read the passages, equations, figures and supplemental methods that determine the claim. Use the applicable original standard when the Atlas scope is incomplete.
- For a requested calculation, execute a suitable installed scientific tool and read back measured results. Choose the existing RDE operation where it fits or use the host's native Python, MATLAB, SymPy, SU2 or Fluent interface. Record inputs, units, versions, method, and observed failures. Follow up on surprising results with a check that can change the conclusion.
- For a data figure, save the source data and plotting script or Figure Spec beside the SVG, FIG or other editable output. Use engineering or drawing tools for schematics, and image generation where the deliverable calls for an illustration. Build equations and tables from their sources and calculations.
- For an artifact request, save the editable source and requested format. Reopen or read back the actual files. Provide links, exact reproduction entry points where relevant, and material evidence gaps. Apply only the work relevant to the user's request.
- In the manuscript, connect each main result to its comparison, units, data support and figure. Explain what the observation changes and what would distinguish a rival interpretation. Use the structure, mathematical detail and terminology the study needs.

## Execute an evidence-bound study

1. State the research question, source identifiers, expected quantitative outputs and constraints. Read the primary paper or official benchmark. Record equation, table, figure and code revision locators. Keep unavailable inputs in the method's `missing` list.
2. Run `rde doctor` and `rde discover`. Translate the request into typed operations and data inputs. Use `rde discover --operation OPERATION` to narrow candidates, then inspect the chosen method with `rde method METHOD`. Match requirements, software, evidence limits and cost to the question. Request an unavailable solver only if supported by the task and installation permissions.
3. Use the packaged example decision files, `rde plan TASK.json`, or the MCP `prepare_task` tool to submit a typed task without a shell. Choose a recorded mode, declare frozen inputs, and identify the decision axes, controls, objectives and computational allowance. Preserve explicit user decisions. Treat unmeasured model behavior as a hypothesis. Only enable a local adapter after reviewing its code and license.
4. For multiple tools, use `rde routes --input TYPE --target TYPE` to find compatible installed chains. Save an evidence-gated workflow and run `rde workflow DEFINITION.json NEW_OUTPUT_DIRECTORY`. Use the MCP route, prepare and execute workflow tools when a shell is unavailable. Run `rde run STUDY.json NEW_OUTPUT_DIRECTORY` for a single study. Inspect `study.json`, branch `result.json`, logs, source code and native outputs. For a numerical claim, check the declared quantitative gate before reporting it. Return failures and missing evidence with the result.
5. Use `rde compare RUN`, `rde verify RUN` and `rde replay RUN NEW_OUTPUT_DIRECTORY`. Comparison uses the frozen condition set and separately reports observed sensitivity, interactions and failed runs. Explain the conditions under which effects can be attributed to the varied decisions.
6. For a new public method, search with `rde literature QUESTION`, retrieve the paper with `rde acquire-paper DOI_OR_ARXIV_ID --full-text --out PAPER.json`, and use `rde extract-method PAPER.json MAPPING.json OUT` to check quoted passages and assumptions. Inspect pinned code and data separately. Register validated candidates with `rde import-paper OUT/method.json`. Register its separately reviewed adapter with `rde register EXTENSION --trust-local-code`. Execute a representative verification and an independent replay. Use `rde learn RUN REPLAY NEW_METHOD_DIRECTORY` to produce portable skill instructions and scoped execution evidence.
7. Compare any proposed strategy against the default on distinct verified inputs using `rde policy`. Preserve rejected candidates and scope each activated decision to its measured context. Use the suggested values through the RDS `agent_decisions` field so researcher overrides remain effective.
8. Deliver the study report, relevant native files and the exact replay entry point. Distinguish runtime, numerical agreement, empirical validation and paper reproduction.

For Atlas, manuscript, publication and evidence-writing commands, read [Scientific artifacts](references/scientific-artifacts.md).
