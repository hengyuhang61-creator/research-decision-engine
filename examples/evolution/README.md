# Learning a bounded scientific decision from run evidence

The example selects a SciPy nonlinear least-squares strategy for NIST Statistical Reference Datasets. Every fit starts from the specified NIST initial values with the same cap of 200 calls to the residual function. The count includes finite-difference Jacobian calls. A fit passes when its residual sum of squares differs from the certified value by at most `max(1e-12, 1e-6 × certified SSE)` and every coefficient has a relative error at most 1%. Certified values are used only for scoring. [NIST StRD releases](https://www.itl.nist.gov/div898/strd/nls/nls_main.shtml) · [SciPy 1.18.1 least-squares implementation](https://github.com/scipy/scipy/blob/e4e854eaa8f18d807cd3496028e257e36caa93cc/scipy/optimize/_lsq/least_squares.py)

The dataset hashes and separation are in [design.json](design.json). Five datasets with two starting points each are used for development. Seven further datasets with different fitted model functions supply 14 held-out starting points. Development compares certified match count first and measured cost second. A revision can advance if it preserves each baseline success, consumes no more total calls, and recovers a failure or reduces calls on the held-out set. Multiple starts from one dataset share observations and should not be treated as independent draws.

| Arm | Execution |
| --- | --- |
| A | Direct SciPy call with its default trust-region reflective method and unit scale |
| B | Published RDE `0.1.0rc2` wheel, with the same NIST adapter registered and default strategy |
| C | Current RDE, default strategy and learning disabled |
| D | Current RDE, strategy sealed from development before held-out execution |

This experiment tests a deterministic strategy recommendation under a fixed numerical budget. It measures no LLM decisions, inference cost, or cross-domain transfer. The rc2 adapter is supplied to isolate the choice of strategy from baseline tool availability.

## Measured results

With four strategies in the first development round, the default stayed ahead at 9/10 certified starts and 518 calls. Adding SciPy's unit-scaled dogbox method led to 10/10 and 393 calls in a second development round. Dogbox recovered the Lanczos1 first start in 64 calls, where the default exhausted the 200-call cap. The initial development result remains in the comparison history. [Measured summary](round1-observations.json)

| Held-out arm | Certified starts | Residual calls |
| --- | ---: | ---: |
| A, plain tool | 11/14 | 1,639 |
| B, RDE rc2 | 11/14 | 1,639 |
| C, current RDE without learning | 11/14 | 1,639 |
| D, current RDE with developed choice | 11/14 | 1,508 |

Dogbox saved 131 calls (8.0%) and recovered Nelson start 1. It also failed the agreed certification for Rat43 start 1, which the default had passed. This loss blocked promotion. The default remained active. The two Hahn1 starts failed under all four arms. These results support proceeding with a testable candidate and rejecting it when transfer trades off task success. They do not establish a net improvement in the success rate. [Per-task observations and evidence identifiers](round1-observations.json)

## Reproduce

Install the repository using `uv sync --locked --extra science`. Install the public `0.1.0rc2` wheel into a second environment with the same SciPy and NumPy versions. Pass that environment's interpreter to `--rc2-python`. The version used here is SciPy 1.18.1 with NumPy 2.5.5. [rc2 wheel](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v0.1.0rc2)

```text
uv run --locked --extra science python examples/evolution/benchmark.py development runs/nist-development
uv run --locked --extra science python examples/evolution/benchmark.py heldout runs/nist-heldout --candidate runs/nist-development/candidate.json --rc2-python /absolute/path/to/rc2/python
```

The script downloads and verifies the declared public inputs. A prepopulated `--data-cache` directory can provide the same `.dat` files offline. Each RDE arm retains original inputs, commands, numerical output, logs and checksums. The summary includes paired task metrics and descriptive wall times. The evaluation gate uses residual calls, not wall times. SQLite history records qualifying promotions and rollback, and the study result also preserves rejected candidates.

## CLI and SDK

Use `rde policy status METHOD` to inspect the current revision. The `propose` and `evaluate` subcommands save evidence documents to new paths. Evaluation takes a JSON array of pairs of baseline and candidate study directories. Use `rde policy promote CANDIDATE EVALUATION` for the first qualifying revision and pass `--expected-active` to replace a known revision. Rollback requires the exact active revision. No active policy is used until the agent explicitly inserts its suggested decisions into the study.

1. Run development studies measuring actual pass/fail and measured resource costs for the same set of declared strategy choices. Use `rde.evolution.propose_policy` with these verified study directories and metric names.
2. Freeze the candidate. Execute independent input pairs under baseline and selected strategies, then use `evaluate_policy` on the resulting directory pairs. The SDK verifies raw results, request settings, approved adapter identity, software version, and input disjointness.
3. Use `promote_policy` to reverify the training and held-out records and compare the expected active revision before committing a qualifying strategy. Pass a prior exact revision to `rollback_policy` to return to its parent or to the original default.
4. Use `policy_hint(registry, method, context)` when opting into learned decisions. It returns the matching revision and approved choices. Supply these in RDS `agent_decisions` before compilation so human overrides, fixed choices, eligibility checks, and method constraints still apply.

The immutable candidate and evaluation reports identify the underlying studies by SHA-256. Local path fields are lookup handles and are omitted from the SQLite revision history. A policy activates data only, and the registered adapter remains subject to its ordinary code-trust boundary.

## Upstream design references

- ScienceClaw separates control changes from executable nodes and gates promotion on validation and replay. We adopted the separation and explicit evaluation gate for one constrained decision choice. [Strategy split](https://github.com/beita6969/ScienceClaw/blob/6a9907dc27b67b2e743395a4cc90a670704bf310/packages/scienceclaw/scienceclaw/evolution/split.py) · [Candidate gate](https://github.com/beita6969/ScienceClaw/blob/6a9907dc27b67b2e743395a4cc90a670704bf310/packages/scienceclaw/scienceclaw/evolution/evolver.py)
- EvoSkill treats tolerance-based scoring as a separate evaluation component, while GEPA scores candidate programs on validation data. The example uses declared tolerances and independently identified held-out inputs. No upstream evolution framework was installed or benchmarked for this example. [EvoSkill evaluator](https://github.com/sentient-agi/EvoSkill/blob/36f6f04952293d7054145550c2b9f0b0411bff1c/src/evaluation/reward.py) · [GEPA evaluation policy](https://github.com/gepa-ai/gepa/blob/ce5b0d6e3d6af6c6dbec6de2c54536bbb961d309/src/gepa/strategies/eval_policy.py)
