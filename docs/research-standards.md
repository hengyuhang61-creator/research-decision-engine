# Research standards

Use `rde standards` for the ontology and `rde standards statistics.arithmetic --study runs/longley/factorial` for a definition, linked source observations, and hash-verified branch readback. `rde atlas parameters` retains the original Paper Atlas dictionary and includes the new ontology. Python exposes `rde.parameter_catalog`, `rde.map_decisions` and `rde.standard_observations`. MCP exposes `research_standards` and `atlas_parameters`.

A decision profile contains the user goal, frozen inputs, native choices and optional publication settings. Direct selections in `standards` match the named native adapter. Aggregate presets expand to selected controls for that adapter. Direct typed standard selections can refine an aggregate. Conflicts with fixed decisions, explicit RDS values or experimental axes raise an error.

```sh
rde atlas map-decisions rde-longley.json mapped.json --study-out study.json
rde run study.json runs/configured
rde standards statistics.arithmetic --study runs/configured
```

Place the official `Longley.dat` beside the downloaded configuration. The verified SHA-256 is frozen in the public configuration. Libraries and executables are discovered through the RDE registry. For a study with an input type and an operation but no selected method, enable `--infer-method` at mapping time. An ambiguous candidate requires further constraints.

The catalog records four different kinds of measurement. Physical and numerical quantities reference their own units. Percentiles reference a document cohort. A configured fraction applies to the actual number of scheduled configurations. Declared scientific behavior such as evidence challenge stays experimental until independently evaluated. Reference records report their locator, context and role.

Add a trusted capability with `rde register`, document its rules and scientific qualification, then link the applicable controls. The [Longley example](../examples/v1-longley/) includes a deliberate failure, a quantitative fallback, and replay. The [publication guide](publication.md) describes editorial profiles and editable sources. Formatting from a decision profile is applied independently of numerical inputs. To render a concise variant, supply the authored role-keyed writing blocks via `--writing-sections`. Each full version must match its corresponding text block in the manuscript. Claims, evidence identifiers and literal numbers are checked before the works are rendered.
