---
name: research-decision-engine
description: Plan and execute academic research from a brief, question, paper or dataset. Use for course papers, reports, theses, journal articles, literature reviews, scientific reproduction, tool selection, native studies and evidence-backed deliverables.
compatibility: Python 3.11+, RDE CLI or RDE MCP. Native tools depend on the selected capability.
---

# Research Decision Engine

## Start with the task

For an academic deliverable, use `rde academic plan` or MCP `plan_academic_task` with the request and any known institution, venue, inputs or tool constraints. Read [Academic task routing](references/academic.md) for Search First, source authority, live capability inventory and evidence updates. A scientific computation can then enter the numeric study workflow below.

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
