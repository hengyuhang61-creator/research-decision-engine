# Evidence-gated workflows

Use `rde routes --input step --target displacement-field` to discover eligible local capability chains when the corresponding extensions are installed. The route planner uses declared artifact types and registry policy scores. A route offers method choices. The study file records which method and scientific decisions are approved for that step.

Run a workflow through `rde workflow DEFINITION.json NEW_DIRECTORY`. Its [schema](../spec/workflow.schema.json) defines independent and dependent steps, typed artifact bindings, quality bounds and alternate studies.

| Field | Effect |
| --- | --- |
| `after` | Wait for successful dependencies |
| `bindings` | Copy an upstream artifact with its verified SHA-256 into the consumer study inputs |
| `accept` | Apply additional bounds to every branch before exposing outputs to dependants |
| `attempts`, `fallbacks` | Retry the declared study and then try method or parameter alternatives |
| `when` | Execute only if the upstream metric meets its supplied bounds |

The existing RDS compiler, native adapters and study verifier run each step. A typed recipe without a method uses live registry discovery after upstream inputs have been bound. Each attempt has its own directory. Successful or rejected numerical results retain their study inventories and logs. A failure of every alternative blocks dependent steps. Independent steps can run in parallel with `--jobs`. Method candidates and retries remain explicit so agents can inspect why the workflow changes direction.

Use `rde workflow DEFINITION.json DIRECTORY --resume` to continue a checkpoint after verifying finalized work and unchanged recipes. Use `rde verify-workflow DIRECTORY` to check completed attempts. If an interruption occurred before a step was checkpointed, its earlier output stays in place and a new attempt number is used. A completed failed step is a retained result.

For continuous numeric decisions, use a stratified RDS design. The sample count and seed determine a Latin hypercube of stratum midpoints. The realized values, method bounds and sampling rule are retained with the study. See the [continuous CFL study](../examples/workflows/cavity-continuous.json) and [editable report](stage2/cfl-study.typ).

The [SU2 recovery example](../examples/workflows/cavity-recovery.json) preserves a real failed pressure-based solve, qualifies the predeclared recovery and branches to a method check. It reuses the published numerical fixture as a workflow regression.
