# Contributing

Report a reproducible issue with the exact version, method, decision specification, observed outcome and scientific limits. Use public or synthetic files and remove credentials, private research data and machine-specific records before attaching evidence.

For a new domain, propose a small extension containing a capability manifest, adapter, a sourced method and a reproducible example with one expected failure. Pin source revisions and document redistribution rights. Keep constraints and success criteria specific to the method. Use the schemas in [spec](spec) and the invocation contract in [protocol](docs/protocol.md).

Start with a concrete user task and review the existing tools, examples and license. Put transferable guidance in a Skill. Use a program for operations that need repeatable computation, parsing, or verification. Use scientific study when a claim needs new evidence. Give each independently useful change a short installation path, a representative real use case, and an honest account of where it works. Ship that entry once the evidence supports it, then use feedback to guide changes or retirement.

Install development dependencies with `uv sync --all-extras`. Run `uv run --with pytest python -m pytest -q`. Native execution requires a solver from the upstream distribution and the study-specific prerequisites.
