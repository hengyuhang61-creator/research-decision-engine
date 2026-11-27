# Academic task routing

Use `rde academic plan TASK.json` or MCP `plan_academic_task` with `schema_version: 1`, a short `id` and the user's `request`. Add a known `task_type`, institutional scope, supplied inputs and evidence approach only when grounded. See [task schema](https://github.com/hengyuhang61-creator/research-decision-engine/blob/v1.2.0/spec/academic-task.schema.json) and [protocol](https://github.com/hengyuhang61-creator/research-decision-engine/blob/v1.2.0/docs/academic/README.md).

- Follow the applicable course, degree, journal or reporting rules. Read the original when the Atlas lacks the exact scope. Treat examples and rubric observations as references.
- Search public methods, papers and data. Inspect the host's installed tools, MCP tools list, Skills and official interfaces, and reuse a verified search result. Read only the referenced SKILL.md files needed for the task.
- Bind suitable host tools to stages using the capability inventory. Confirm the selection against the required input, output, method, permission and data boundary. For native numerical studies use the existing RDS and workflow commands. For publications use the Manuscript Specification and a suitable backend.
- Record source locators and native logs, versions, parameters and artifacts as work is executed. Add successful recoveries alongside failed attempts. Recompute the plan with `--evidence` and review the scientific support of each claim.
- A conventional literature review follows source acquisition, theory and synthesis. A systematic review needs a method and selection record. An engineering design calls for model and verification evidence. A lab report needs the real records. Use a theory, analysis, experiment or simulation path when the question calls for it.
