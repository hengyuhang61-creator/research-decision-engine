# Compare a frozen result with a rerun in a paper-specific MCP server

A successful call can still return a different scientific answer. [Paper2Agent issue 23](https://github.com/jmiao24/Paper2Agent/issues/23) raises the question of how to retain earlier expectations when a default changes. This is an independent RDE example using the public Paper2Agent verifier. No upstream installation, endorsement or change to the verifier is implied.

[server.py](server.py) exposes one tool. Pass a previously reviewed snapshot and the new one. It uses only `compare_claims` from RDE. Keep reference files under separate review. Never generate both sides from the new run during acceptance.

| [Frozen case](cases.json) | Expected outcome |
|---|---|
| [1973 admission study](../ADMISSIONS.md), observed versus pooled weights | Flag the reversed direction for review |
| Same result on both sides | Keep the original direction without review |
| Synthetic estimate 0.6, reference moved from 0.5 to 0.7 | Require a new comparison definition |
| Missing fields | Reject the input |

The verifier checks returned fields against an expected subset. The RDE function supplies the interpretation of changed fields. Direct assertions in a unit test are simpler for one fixed numeric answer. Use this hook when multiple paper tools should report the same kinds of change. Bind group order, population and outcome explicitly. A change in method may change the estimand. Review the source data, any statistical tests and the affected manuscript manually.

## Replay the verification

Use Python 3.12 in an isolated environment. Review the [upstream verifier](https://github.com/jmiao24/Paper2Agent/blob/8c2d059165ef8cdcb70dbea76655b9c2b55b38e6/skills/paper2agent/paper2mcp/scripts/verify_mcp_server.py) before use. It starts a local Python process with inherited environment variables. Use a clean environment without secrets. Our copy had SHA-256 `e73e2d9efa0c88162616bde51950128d3dab50df104be6344e8c87edd9622d24`. Use a fresh report path.

```sh
python -m pip install rde-science==1.4.0 fastmcp==4.2.8
python /path/to/verify_mcp_server.py --server server.py --expected expected.json --cases cases.json --cwd . --require-all-tools --report report.json
```

Tested on Windows with Python 3.12.14 and the published PyPI distribution. The unmodified verifier discovered the one expected tool and passed all four calls including the expected error. This fixture tests result comparison. It does not run paper extraction or a full Paper2Agent build. For the underlying calculations use [the source table and reanalysis](../ADMISSIONS.md). See also [Miao et al., Nature (2026)](https://doi.org/10.1038/s41586-026-11044-y).
