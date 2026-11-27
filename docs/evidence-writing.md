# Evidence-driven scientific writing

RDE generates six complete English manuscript sections through a configured loopback model. Start from the [study-writing schema](../spec/study-writing.schema.json). Record each allowed claim once with its exact statement, scientific role, source locators, and provenance. Give outcomes and limitations distinct claim identities. A short topic may guide the model's reasoning around a claim. Study and source digests bind the principal evidence.

The writing policy groups evidence by section or by individual claim. The model writes original prose for each group through structured completion. RDE appends the frozen scientific statements and constructs citations from the source registry. Each body paragraph points to its recorded evidence. Model-generated digits, value placeholders, incorrect paragraph counts and out-of-range lengths are rejected. The model receives the discrepancy and can repair a rejected section within the configured budget. Incomplete outputs retain raw attempts and a WITHHELD receipt.

Set `"claim_layout": "inline"` in the writing policy to place frozen statements within the paragraph. The model places each assigned marker such as `[[claim-id]]` once in its own sentence slot. RDE substitutes the exact ledger statement, links the paragraph's citations and measures the model's supporting prose separately. Generation, verification and scoped revision use the same placement rules. Existing policies use appended statements.

The [writing standards](../spec/writing-standards.json) expand a preset into measurable section controls. The preset is experimental by design. Individual section budgets, claim-level attribution and repair allowance can be explicitly set. The [existing measure tool](../examples/expression/) reports linguistic features as proxies. Scientific entailment and good argumentation require source review. Successful generation returns READY_FOR_SCIENTIFIC_REVIEW.

## Run

Use a local model with an OpenAI-compatible HTTP endpoint and JSON-schema constrained completions. Use a literal loopback address such as `127.0.0.1`. Set the server to produce prose in the final channel. RDE never follows redirects or sends the ledger to a remote address.

```sh
rde writing standards
rde writing policy policy.json
rde writing generate ledger.json policy.json out/writing --endpoint http://127.0.0.1:48873/v1/chat/completions --model my-local-alias
rde writing verify out/writing
rde publication render out/writing/manuscript.json out/paper --profile research-report --format pdf --format docx
```

A generated bundle includes the ledger, policy, every completion and rejection, an inventory, and verified manuscript JSON when all required sections pass. Authorized local assets under `assets/` transfer to the generation bundle with hash checks. Use `RDE_WRITING_ENDPOINT` and `RDE_WRITING_MODEL` to expose generation to a host-configured MCP server. The SDK exposes `generate_manuscript` and `verify_manuscript_generation` from `rde.study_writing`.

Record an independent semantic review with [exact prose excerpts](../spec/writing-review.schema.json). Then run `rde writing revise out/writing review.json out/revision`. The tool verifies each review excerpt against the generated prose, regenerates only materially flagged sections, and checks that retained sections and the evidence ledger have not changed. The revision returns for scientific review.

Use `rde writing resume out/withheld out/resumed` after a model or section-budget failure. The command reopens the previous raw attempts, preserves accepted sections, and repairs the remaining ones. A supplied replacement configuration cannot change previously accepted controls, claim placement or citation grouping.

`rde writing align policy.json reference.json methods --venue 'PLOS ONE' --output aligned.json` takes the exact cohort's training p10–p90 sentence-length interval for a measurable section target. If that cohort has too little evidence, the command abstains. Compare the measured holdout coverage before applying a descriptive reference.

## Cross-cutting numerical decision standards

`rde evidence-policy` expands an evidence tier into requirements for measured bounds, artifact linkage, method gates, branch coverage and repeat-run agreement. Each conclusion distinguishes a measured rejection from missing evidence. Repeat-run agreement uses the original frozen plan, adapter inventory and method tolerances. The output is limited to its stated numerical claim.

```sh
rde evidence-policy standards
rde evidence-policy plan evidence.json
rde evidence-policy assess evidence.json runs/study --branch b0001-r1 --replay runs/replay
```

The case runner demonstrates why residual agreement can coexist with an unacceptable original-unit coefficient discrepancy. The same artifact supports distinct declared claims. See [evidence-policy controls](../spec/evidence-policy-controls.json) and the [experiment scripts](../examples/evidence-writing/).

The separation of citation coverage and semantic support follows the evaluation distinction examined in [Gao et al., ALCE](https://aclanthology.org/2023.emnlp-main.398/). RDE implements its own explicit anchor and integrity gates. [Pinned upstream evaluator](https://github.com/princeton-nlp/ALCE/blob/246c476a4edfc564266b7346b6e29ef4861ae937/eval.py)
