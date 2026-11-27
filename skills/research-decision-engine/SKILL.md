---
name: research-decision-engine
description: Plan and run scientific studies from a natural-language question, public method, local dataset or decision comparison. Use when a researcher asks to reproduce a paper, select research tools, compare strategies, run native software, or deliver a replayable evidence package.
compatibility: Python 3.11+, RDE CLI or RDE MCP. Native tools depend on the selected capability.
---

# Research Decision Engine

1. State the research question, source identifiers, expected quantitative outputs and constraints. Read the primary paper or official benchmark. Record equation, table, figure and code revision locators. Keep unavailable inputs in the method's `missing` list.
2. Run `rde doctor` and `rde discover`. Translate the request into typed operations and data inputs. Use `rde discover --operation OPERATION` to narrow candidates, then inspect the chosen method with `rde method METHOD`. Match requirements, software, evidence limits and cost to the question. Request an unavailable solver only if supported by the task and installation permissions.
3. Use the packaged example decision files, `rde plan TASK.json`, or the MCP `prepare_task` tool to submit a typed task without a shell. Choose a recorded mode, declare frozen inputs, and identify the decision axes, controls, objectives and computational allowance. Preserve explicit user decisions. Treat unmeasured model behavior as a hypothesis. Only enable a local adapter after reviewing its code and license.
4. For multiple tools, use `rde routes --input TYPE --target TYPE` to find compatible installed chains. Save an evidence-gated workflow and run `rde workflow DEFINITION.json NEW_OUTPUT_DIRECTORY`. Use the MCP route, prepare and execute workflow tools when a shell is unavailable. Run `rde run STUDY.json NEW_OUTPUT_DIRECTORY` for a single study. Inspect `study.json`, branch `result.json`, logs, source code and native outputs. For a numerical claim, check the declared quantitative gate before reporting it. Return failures and missing evidence with the result.
5. Use `rde compare RUN`, `rde verify RUN` and `rde replay RUN NEW_OUTPUT_DIRECTORY`. Comparison uses the frozen condition set and separately reports observed sensitivity, interactions and failed runs. Explain the conditions under which effects can be attributed to the varied decisions.
6. For a new public method, search with `rde literature QUESTION`, retrieve the paper with `rde acquire-paper DOI_OR_ARXIV_ID --full-text --out PAPER.json`, and use `rde extract-method PAPER.json MAPPING.json OUT` to check quoted passages and assumptions. Inspect pinned code and data separately. Register validated candidates with `rde import-paper OUT/method.json`. Register its separately reviewed adapter with `rde register EXTENSION --trust-local-code`. Execute a representative verification and an independent replay. Use `rde learn RUN REPLAY NEW_METHOD_DIRECTORY` to produce portable skill instructions and scoped execution evidence.
7. Compare any proposed strategy against the default on distinct verified inputs using `rde policy`. Preserve rejected candidates and scope each activated decision to its measured context. Use the suggested values through the RDS `agent_decisions` field so researcher overrides remain effective.
8. Deliver the study report, relevant native files and the exact replay entry point. Distinguish runtime, numerical agreement, empirical validation and paper reproduction.


## Research Paper Atlas

Install the `atlas` extra for public full-text acquisition and the `science` extra for native plotting. For PDF manuscripts install Typst and set `RDE_TYPST` or put `typst` on PATH.

- Use `rde atlas acquire <corpus-directory>` and increase `--per-stratum` in the same directory to extend the sample. Keep raw full text, local evidence and the SQLite index outside source control. Use `rde atlas profiles`, `status` and `export` to count distinct documents and preserve unavailable fields.
- Use `rde atlas paper-evidence <corpus> <key> <fresh-json>` or MCP `atlas_paper_evidence` to recover verified source passages. Use the existing `extract-method` and independent native study/replay qualification before assigning executable capability.
- `rde atlas parameters` and MCP `atlas_parameters` distinguish observed distributions, heuristic proxies, native decisions, manuscript controls and experimental agent intents. Reference counts and analyst review do not qualify a policy.
- Use `rde atlas map-decisions <config> <output> --infer-method` to obtain a standard RDS task and output controls. Save the result's `task` as a separate RDS JSON. Existing `plan`, `workflow`, `run` and `collect` own numerical execution.
- Use `rde atlas render <manuscript.json> <new-output-directory> --config <config>` with already verified observations. Verify with `rde atlas verify-paper <directory>` or MCP `atlas_verify_paper`. Keep source artifacts and separate scientific changes from presentation changes.
