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
- Use `rde atlas map-decisions CONFIG MAPPING --study-out STUDY --infer-method` to write a runnable RDS and independent output preferences. Run `rde standards` or MCP `research_standards` for sourced units, scopes, direct mappings and limits. Read back a verified run with `rde standards PARAMETER --study RUN`.
- Use `rde atlas render <manuscript.json> <new-output-directory> --config <config>` with already verified observations. Verify with `rde atlas verify-paper <directory>` or MCP `atlas_verify_paper`. Keep source artifacts and separate scientific changes from presentation changes.

## Research evidence and edited manuscripts

- Use `rde atlas2 build INDEX --corpus CORPUS` to overlay existing corpora. Use `rde atlas2 records INDEX --layer deep`, `reference` or `evidence` to inspect source locators and compare within a declared cohort. Private library and Factory bridge imports require explicit local inputs and stay local.
- Plan a study and verify its outputs before writing. Use `rde expression figure SPEC DATA OUTPUT` for a data-bound figure and `rde expression equation SPEC OUTPUT` for a typed mathematical object. Keep the manifests, native data and editable artifacts.
- Build a Manuscript Specification JSON with a frozen `study` identifier and evidence, sections, figures, equations and citations. Use `rde publication profiles`, `rde publication render MANUSCRIPT OUTPUT --profile PROFILE` and `rde publication verify OUTPUT`. MCP provides `journal_profiles`, `publish_study_manuscript` and `verify_study_publication`.
- Use `rde expression writing SECTIONS --policy POLICY` or MCP `measure_writing` for measured section targets and authored variants. Preserve numeric literals and declared evidence links. Distinguish official outlet requirements, publisher templates, and measured published practice. Qualify submission-format claims using the actual output and outlet.
- For generated drafts, build a study-writing ledger from verified measurements. Use `rde writing generate` and `writing verify`. Use `writing resume` for withheld sections. For semantic issues, record independent review excerpts and use `writing revise` before re-reviewing the changed portions. Report mechanical checks and scientific support separately.
- Check prespecified numerical claims with `rde evidence-policy assess` and explicitly declared metric bounds, branch scope and repeat-run requirements. Treat measured rejections and missing evidence distinctly.
- Use `rde writing reference` for an exact cohort and `writing align` to target a supported sentence interval. Use `rde atlas2 analyze-depth` for source-located structured observations. A machine candidate, a source-checked observation and a scientifically validated transfer have distinct approval requirements.
