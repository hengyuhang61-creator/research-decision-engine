---
name: research-decision-engine
description: Plan and run scientific studies from a natural-language question, public method, local dataset or decision comparison. Use when a researcher asks to reproduce a paper, select research tools, compare strategies, run native software, or deliver a replayable evidence package.
compatibility: Python 3.11+, RDE CLI or RDE MCP. Native tools depend on the selected capability.
---

# Research Decision Engine

1. State the research question, source identifiers, expected quantitative outputs and constraints. Read the primary paper or official benchmark. Record equation, table, figure and code revision locators. Keep unavailable inputs in the method's `missing` list.
2. Run `rde doctor` and `rde discover`. Translate the request into typed operations and data inputs. Use `rde discover --operation OPERATION` to narrow candidates, then inspect the chosen method with `rde method METHOD`. Match requirements, software, evidence limits and cost to the question. Request an unavailable solver only if supported by the task and installation permissions.
3. Use the packaged example decision files, `rde plan TASK.json`, or the MCP `prepare_task` tool to submit a typed task without a shell. Choose a recorded mode, declare frozen inputs, and identify the decision axes, controls, objectives and computational allowance. Preserve explicit user decisions. Treat unmeasured model behavior as a hypothesis. Only enable a local adapter after reviewing its code and license.
4. Run `rde run STUDY.json NEW_OUTPUT_DIRECTORY`. Inspect `study.json`, branch `result.json`, logs, source code and native outputs. For a numerical claim, check the declared quantitative gate before reporting it. Return failures and missing evidence with the result.
5. Use `rde compare RUN`, `rde verify RUN` and `rde replay RUN NEW_OUTPUT_DIRECTORY`. Comparison uses the frozen condition set and separately reports observed sensitivity, interactions and failed runs. Explain the conditions under which effects can be attributed to the varied decisions.
6. For a new public method, read the article and pinned code or data, create a method declaration and use `rde import-paper METHOD.json`. Register its separately reviewed adapter with `rde register EXTENSION --trust-local-code`. Execute a representative verification and an independent replay. Use `rde learn RUN REPLAY NEW_METHOD_DIRECTORY` to produce portable skill instructions and scoped execution evidence.
7. Deliver the study report, relevant native files and the exact replay entry point. Distinguish runtime, numerical agreement, empirical validation and paper reproduction.
