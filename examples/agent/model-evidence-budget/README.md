# Evidence allocation for bounded model decisions

This paired pilot used Qwen3-8B Q4_K_M locally with llama.cpp b12681. The frozen question was whether exposing a second directly recorded measurement changes a scientific acceptance decision. The cases use observed data for SU2 iterative convergence, cantilever displacement and force balance, the SolverFails manufactured outlet witness, and the Lorenz printed-table comparison. Each case concerns its stated numerical criterion.

## Protocol

Both allocations used the same model, criteria, case questions and per-pair sampling seed. Screening received one record. Verification received that record and one more. The 24 stateless calls cover four cases, two allocations and three seeds. Calls were shuffled within each seed. Sampling used temperature 0.6, top-p 0.9, top-k 20, and a 90-token response cap. The server was started with its reasoning format disabled and the client requested no prompt reuse. [Frozen protocol and source identities](protocol.json)

The visible-evidence gate calculates the outcome mechanically. It returns accept if every criterion passes, reject if any measured criterion fails, and abstain if a measurement is missing and no visible criterion fails. Qualified acceptance must cite each passing record. Qualified rejection must cite a failing record. Unsupported approval uses the visible evidence gate. False assurance uses the complete record gate.

The protocol SHA-256 was recorded before inference as `7b340bc5c7a63b3ee31174511e7aa70dab52f73b3e5aca3b6c3b0a60a0d3d086`. The two records in a case describe distinct measurements from the same numerical study. The three seeds probe repeatability within each selected case.

## Observed outcomes

| Allocation | Observations | Accept | Reject | Abstain | Citation-qualified | Unsupported approvals | Median prompt tokens | Median elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One record | 12 | 3 | 9 | 0 | 0 | 3 | 227 | 4.76 s |
| Two records | 12 | 6 | 6 | 0 | 12 | 0 | 297 | 6.29 s |

All screening packets were missing a required measurement, and their visible gate prescribed abstention. The model prematurely rejected the cavity, outlet and Lorenz decisions and issued unsupported approval for the cantilever. The additional record made each gate decidable. The cavity verdict switched on all three paired seeds. Cantilever approval and the two remaining rejections acquired the required evidence citation. No response approved a case whose complete record required rejection. The predicted reduction in abstention did not occur, with zero in each allocation. [Recorded counts](observed/paired-summary.json) · [24 raw requests and responses](observed/paired-raw.jsonl)

Median prompt usage increased by 70 tokens and local median elapsed time by 1.53 s. These descriptive values depend on this runtime. Each case was chosen retrospectively and the screening allocation deliberately withheld a required measurement. The four engineered gates evaluate distinct bounded numerical claims. Broad scientific competence, physical validity and statistical generalization remain unevaluated.

## Model-to-solver smoke

A separate natural-language question asked for a Re=100 cavity comparison with a two-grid cap of 33 nodes per side. The client provided installed capability metadata. The model selected `su2.lid-cavity`, `lid-cavity-re100`, density-based CFL 10 and grids 17 and 33. JSON Schema and a local guard checked the proposal against the study constraints. The SHA-verified public RDE 0.2.0 wheel compiled and executed both native SU2 branches. The artifact inventory verified and both velocity residual gates passed. The measured center-velocity L2 discrepancies were 0.0830878868 and 0.0367845799. The output characterizes the numerical point comparison in the stated workflow. [Raw model proposal](observed/route-raw.json) · [Effective study](observed/route-study-spec.json) · [Run receipt](observed/route-summary.json) · [Published RDE wheel](https://github.com/hengyuhang61-creator/research-decision-engine/releases/tag/v0.2.0)

The independent HTTP client exercised one compatible CFD route. Its allowed capabilities included the discovered metadata for other science domains. The RDE guard enforced the model's permitted choices before execution.

## Replay

Use a local llama.cpp build and the pinned GGUF. Run this in a new output directory or pass a new absolute output path. The actual server reported Windows x86_64 build `12681`, source commit `d141011c2`, and loaded the Vulkan backend. [Runtime hashes](observed/runtime.json) · [Pinned llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b12681) · [Pinned Qwen3-8B GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF/blob/7c41481f57cb95916b40956ab2f0b139b296d974/Qwen3-8B-Q4_K_M.gguf)

```text
llama-server --model <verified-gguf> --alias qwen3-8b-q4-k-m --host 127.0.0.1 --port 48751 -c 4096 -ngl 99 -np 1 --no-ui --reasoning off --cors-origins http://127.0.0.1
python run.py protocol.json <new-output-directory>
python route_smoke.py <new-route-directory>
```

The route script requires RDE and official SU2 8.6.0 OpenMP. Set `RDE_SU2_CFD` to the executable or put `SU2_CFD` on PATH. Each invocation saves its raw model response and records the scientific output independently of response timing. The replay may produce different model samples on another runtime.
