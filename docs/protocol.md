# RDE protocol 1

## From research question to plan

An Agent reads the public source, chooses the research operation and types, and turns its reasoning into a small task JSON. `rde plan TASK --out STUDY` selects a sourced method from eligible capabilities. The Agent or researcher defines the scientific question and evidence requirements. RDE resolves available software and records the resulting decisions and reasons.

Capability declarations are in [capability.schema.json](../spec/capability.schema.json). Discovery checks operation, domain, method, input and output types, installed dependencies, allowlist, declared quality, declared reproducibility and cost. The policy scores are declared routing values. Required software names must match manifest entries. A capability can declare several compatible method IDs. Type labels in v1 are exact manifest strings.

## Research decision specification

[RDS](../spec/rds.schema.json) stores the question, sourced method, inputs, decision axes, constraints and objectives. Inputs can declare SHA-256 and are copied before execution. Use documented relative paths in portable studies.

- Methods can define discrete options, numeric bounds, defaults, required values and activation dependencies. Inactive explicitly supplied decisions, unmet requirements and fixed-value conflicts fail before computation.
- Agent suggestions are overridden by human decisions. Explicit experimental axes vary the resolved configuration. Use `fixed` to lock a parameter across all branches. The engine records the origin of every active value.
- `extends` inherits the parent file and its frozen decisions. A child can change the experiment design, override defaults and add inputs.
- Factorial designs enumerate combinations. OFAT varies one decision at a time around its baseline. Manual design accepts explicit branch names, capability IDs and participant labels. An external model can supply its own candidate for a manual branch.
- `repetitions` gives each configuration the same sequence of seeds. An adapter must declare how it uses random seeds. Bundled founding cases are deterministic. The engine reports descriptive marginals and two-factor contrasts only when the complete factorial is present, all rules pass and controls and adapter agree.
- `budget_percent` is the fraction of candidate configurations scheduled, rounded upward. It changes the number of actual invocations. A 50% budget for three configurations schedules two. It does not promise a CPU, token or wall-time fraction.
- Objective weights are applied to range-normalized observed loss within a comparison. The Pareto result uses declared minimize/maximize directions. Incomplete configurations and missing objective metrics limit interpretation. The method schema can label deterministic mappings, empirical calibrations and unvalidated behavior.
- Conditional activation and implication constraints use equality over declared decisions. More complex scientific conditions belong in a reviewed adapter. Native binary identity and package inputs are checked independently of the routing score.

## Local adapter interface

Register reviewed local source with `rde register PATH --trust-local-code`. Put `capability.json`, an adapter and optional `method*.json` plus data files in that directory. Registered content is snapshotted and tied to a hash receipt. Filing a candidate paper method does not install or execute source code.

The engine runs `python ADAPTER request.json` in a fresh branch directory. The adapter reads `decisions`, `seed`, `branch`, `capability`, `inputs` and `timeout_seconds` from the request. Input paths are relative to the branch. Resolved native executables are supplied as environment variables such as `RDE_SU2_CFD`. A reviewed adapter runs with the OS permissions of the invoking user. Design the adapter to reap native jobs before the branch timeout and write errors that support diagnosis.

The [result schema](../spec/result.schema.json) requires finite metrics, findings, a scientific status and limitations. Include evidence paths from metrics to native output and report native software versions. A method may declare quantitative bounds that must pass for comparisons and qualification. A nonzero exit or invalid result produces a retained branch with logs. Keep the adapter source and frozen inputs immutable during execution.

## Evidence and method reuse

The output contains the effective plan, each request, native artifacts, source locators, verified adapter bytes, native executable hashes, comparison, Markdown report and SHA-256 inventory. The lightweight RO-Crate metadata describes files and uses the RO-Crate 1.1 context. The manifest is an integrity inventory. Use a trusted release checksum to authenticate a distributed copy. A replay uses the current locally reviewed adapter only when its bytes match the source snapshot. Replays record the local environment.

`rde import-paper METHOD` ingests a structured extraction from a primary paper. It retains missing prerequisites and precise source locators. Use the Agent Skill to read equations, tables, code and input licenses. Then run the method and replay it independently. `rde learn RUN REPLAY OUT` compares declared metrics against recorded tolerances and emits scoped qualification, a skill and the reusable decision specification. Add `--register` to activate qualification in your local registry. Qualification records the exercised settings and engine-observed environment. Physical validity and broad paper reproduction require separate evidence.

The PaperFlow 0.1 export is a compatible manifest for its artifact-verification SDK. Scientific assertions remain in the RDE source report and adapters.

`rde handoff STUDY OUT` freezes the same study for tools managed by a native host. The host produces `result.json`, `adapter.log` and `host-receipt.json` for every branch. `rde collect OUT` checks the preserved decisions, executable identity and scientific output contract before finalizing. The [PowerShell Lorenz example](../examples/run-lorenz-native.ps1) demonstrates this route. Host receipts describe local execution and depend on the host operator and native logs.

## MCP

Install the wheel with the `mcp` extra. Start `rde-mcp` over stdio with `RDE_MCP_WORKSPACE` set to a dedicated existing research directory. The server takes paths relative to that directory. `prepare_task` accepts an inline RDS task, saves the resolved specification in the workspace, and returns a path accepted by `run_study`. Other tools expose discovery, method inspection, file-based planning, verify, compare and replay. Keep the workspace and locally installed adapter code under the host user's control.
