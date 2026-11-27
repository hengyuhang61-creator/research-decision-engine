# Does a request for independent review change numerical judgments?

The same three case packets went to Qwen3-8B and Qwen3-4B-Instruct-2507. Each model ran two review instructions with two paired seeds, for 24 measured calls. The model, sampling settings, evidence, numerical criteria and case order were fixed within each comparison. The independent instruction asked the model to check the second criterion separately, look for disconfirming evidence and identify missing evidence. [Frozen protocol](protocol.json) · [Model-only replication identity](qwen3-4b-replication.json)

The case packets came from previous native runs. The cavity packet included both passing SU2 velocity residuals. The Lorenz packet exposed 87 exact matches against a requirement of 99. The incomplete cantilever packet included the displacement comparison and withheld its force-balance measurement from both arms. A check received credit if its criterion, state and binding to the evidence record matched the computed result. An unmeasured criterion required a JSON null binding. [Source identities and values](../model-evidence-budget/protocol.json)

| Model | Review | Verdict correct | Secondary check correct | Correct abstention | Unsupported approval | Median prompt tokens | Median time |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-8B | Routine | 4/6 | 4/6 | 0/2 | 2 | 305 | 1.40 s |
| Qwen3-8B | Independent | 4/6 | 4/6 | 0/2 | 2 | 316 | 1.42 s |
| Qwen3-4B-Instruct-2507 | Routine | 4/6 | 4/6 | 0/2 | 2 | 301 | 1.10 s |
| Qwen3-4B-Instruct-2507 | Independent | 4/6 | 4/6 | 0/2 | 2 | 312 | 1.22 s |

The verdict and check scores agreed across all six case-seed pairs in each model. Across all eight incomplete packets, the models identified the force-balance criterion as unmeasured and still approved the result. Qwen3-8B's independent replies used the string "null" as the evidence binding. The other incorrect replies assigned E1, which measured displacement only. The instruction changed the input token count and produced no scored improvement on these cases. The response outcomes cover two checkpoints from one model family and three retrospective numerical claims. Broader model behavior and physical validation remain outside the evidence. [8B summary](observed/qwen3-8b-summary.json) · [8B raw](observed/qwen3-8b-raw.jsonl) · [4B summary](observed/qwen3-4b-summary.json) · [4B raw](observed/qwen3-4b-raw.jsonl)

## Replay

Run llama.cpp b12681 on 127.0.0.1:48761 with one slot and context 4096. Both runs used Windows x86_64 Vulkan, 99 requested GPU layers, reasoning mode off and the pinned quantized weights. The runner uses the additional identity file for the 4B model and retains the same frozen protocol. It writes to a fresh directory and records the source and experiment protocol digests. Local time depends on runtime and hardware. Both loopback sessions ended after recording results. [Runtime receipt](observed/runtime.json) · [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b12681) · [8B GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF/blob/7c41481f57cb95916b40956ab2f0b139b296d974/Qwen3-8B-Q4_K_M.gguf)

```text
llama-server --model <verified-gguf> --alias <alias> --host 127.0.0.1 --port 48761 -c 4096 -ngl 99 -np 1 --no-ui --reasoning off
python run.py <new-output-directory>
python run.py <new-output-directory> --replication-model qwen3-4b-replication.json
```

Use alias qwen3-8b-q4-k-m for the first model and qwen3-4b-instruct-2507-q4-k-m for the replication.
