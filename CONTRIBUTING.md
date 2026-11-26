# Contributing

Report a reproducible issue with the exact version, method, decision specification, observed outcome and scientific limits. Use public or synthetic files and remove credentials, private research data and machine-specific records before attaching evidence.

For a new domain, propose a small extension containing a capability manifest, adapter, a sourced method and a reproducible example with one expected failure. Pin source revisions and document redistribution rights. Keep constraints and success criteria specific to the method. Use the schemas in [spec](spec) and the invocation contract in [protocol](docs/protocol.md).

Install development dependencies with `uv sync --all-extras`. Run `uv run python -m unittest discover -s tests`. Native execution requires a solver from the upstream distribution and the study-specific prerequisites.
