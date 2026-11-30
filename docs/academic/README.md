# Academic task protocol

Start with `rde academic plan TASK.json`, `rde.resolve_academic_task(task)` or the MCP `plan_academic_task` tool. The same resolver implements task typing, standards, configuration, capability selection and evidence readback. The existing RDS and workflow commands execute configured studies.

## Task and standards

Use the [academic task schema](../../spec/academic-task.schema.json). Only the ID, request and schema version are mandatory. The English and Chinese label matcher recognizes thirteen categories and abstains on ambiguous or underspecified requests. An explicit request to run Fluent on a flow question can start a provisional engineering-report plan. An AI can supply the task type, approach and scoped context explicitly. An SCI indexing request needs an article type and a venue before venue-specific decisions can be applied.

The [Academic Standards Atlas](../../spec/academic-atlas.json) records requirements, observed examples, rubrics and verified methods. Exact declared scope matches can supply formal requirements. Unscoped requirements require an explicit source choice. Reference examples and observed counts do not become defaults. Author or instructor updates can be supplied through `--atlas` or the SDK/MCP equivalent. A conflict appears in the report and remains a decision to resolve with the governing source. Compact, standard and audit control review detail qualitatively. Automatic settings remain open for evidence. Use the current issuing institution or publication venue for exact limits.

## Search and execution

Start with the plan's Search First queries. Retrieve the actual brief, rubric or author guide, then source research methods, literature and data. Read a previously verified path first when available. Find applicable installed commands, connected MCP tools and Agent Skills before surveying GitHub and official APIs. Prefer a direct tool call, followed by thin adaptation or a documented upstream contribution when the direct interface cannot fulfill the need. Install and configure optional components through the host's ordinary reviewed path.

Supply the live [capability inventory](../../spec/capability-inventory.schema.json) through `--inventory` or directly in the SDK/MCP call. Use the active MCP client's paginated `tools/list` and the Agent Skills frontmatter the host already exposes. Bind reviewed candidates to suitable stage IDs. The resolver preserves the tool's input and output schemas and honors explicit stage constraints for registered RDE adapters. Ambiguous candidates stay available for inspection. A connected tool is advertised by its host. The host decides and performs the `tools/call`. Installation and software execution stay with the host or existing RDE registry and workflow runners. [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) · [Agent Skills](https://agentskills.io/specification)

For example, a host can scope ToolUniverse to the Crossref DOI lookup, ask its official MCP server for the schema, and call the selected tool with a DOI. The verified release receipt documents the actual stdio call. DOI metadata still needs primary text for substantive claims. MATLAB and Fluent remain native, optional providers. Pandoc renders the Manuscript Specification and RDE produces QMD for Quarto. On Windows, Quarto can take process-local writable cache and temporary directories when the system defaults are inaccessible.


## Plain-language and local analysis

Use `rde academic plan --request "Write a research article from these results" --materials MATERIALS --task-out task.json` to produce a task and see candidate inputs. The bounded scan only lists recognized top-level files in the directory. It never executes materials or attributes findings from filenames.

After reviewing a local, self-contained Python script, run `rde academic run-analysis analyze.py new-run --input materials/data.csv --arg optional-setting` from the evidence root. The script receives the supplied arguments followed by a directory of copied inputs. It writes `metrics.json` in its working directory as `{"metrics":{"key":{"value":1.23,"unit":"m","statistic":"Sample mean"}}}`. Optional outputs can include native tables, figures and logs. The receipt preserves the input and code digests, analysis snapshots, exit status, standard streams and output inventory. The script runs with the caller’s permissions. The separate MCP path supplies planning and impact inspection while the host retains execution approval.

Link the input dataset receipts to a `data_analysis` receipt with validator `rde_analysis` and artifact `new-run/analysis-manifest.json`. An optional `measurement` links one computed claim to this receipt and metric. Declare the original unit and statistic and the rounded value with its decimal places. Place `{value} {unit}` once in the claim sentence. The planner checks the original artifact and emits the read-back statement. The claim still requires scientific review.

Run `rde academic impact evidence.json` after a data or script revision. Use the reported dependencies to decide which analysis to run again and which manuscript content needs review. Current hashes identify unchanged files, while interpretation, completeness and scientific approval remain human review steps.


## Evidence, recovery and completion

Use [academic evidence](../../spec/academic-evidence.schema.json). Update the ledger as sources, computations and artifacts actually arrive. Record the plan's `task_sha256`; receipts name the stage and evidence kind, and link earlier inputs by ID. Relative artifact paths stay within the supplied evidence root and are rechecked by SHA-256. Supply native software versions and parameters. A validation receipt needs the performed checks. Keep failed attempts when adding their recoveries. RDE study and publication manifests can be verified directly with the matching receipt validator.

Use `rde academic plan TASK.json --evidence EVIDENCE.json --root ARTIFACT_ROOT` to recompute stage state. The status `ready_for_review` requires all selected stages and requested delivery formats to have matching evidence. A citation, model, failed attempt or unexecuted plan cannot support a computed result. Category, artifact and hash checks support reproducibility. Scientific entailment and editorial readiness require examination of the actual materials. The [evidence-writing workflow](../evidence-writing.md) supports an optional inline layout for approved exact claims.

The public panel reads plans produced by the same resolver. Select a released example and review its provenance or load a report resolved from a new task with the CLI or MCP.
