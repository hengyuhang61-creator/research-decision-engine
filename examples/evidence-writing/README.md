# Controlled generation from frozen studies

The paired experiment uses released Longley and manufactured heat receipts. It alters writing depth while fixing the model and evidence within each comparison. The paired seed is shared across the three writing levels. Run order is fixed independently of the outputs. The script verifies the original receipts and does not solve either historical problem again.

```sh
python examples/evidence-writing/run_experiment.py runs/writing \
  --longley /path/to/verified/longley/native --heat /path/to/verified/heat/root \
  --endpoint http://127.0.0.1:48873/v1/chat/completions --model qwen3-8b-q4-k-m --export
python examples/evidence-writing/compare_evidence.py /path/to/verified/longley/native runs/evidence-contrast.json
```

Use a fresh output location. `--export` uses Pandoc and Typst to render the first-seed variants that pass, and preserves the checked generation bundle separately. Study and ledger digests should match for every writing level of the same case. Check the accepted scope, rejected attempts, measured section lengths and semantic review before reusing a manuscript.
