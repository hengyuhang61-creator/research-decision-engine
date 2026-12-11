# Check which manuscript claims changed after an analysis rerun

Install `python -m pip install rde-science==1.4.0` (Python 3.11+, MIT). No document converter, hosted model or corpus is needed for this check.

```python
from rde.claims import compare_claims, revise_markdown
from rde.io import write

old = {"gap": dict(estimate=-14.164543, reference=0, unit="percentage points",
                   comparison="Female minus male admission rate",
                   method="Observed composition", source="UCBAdmissions, 1973, A-F")}
new = {"gap": dict(old["gap"], estimate=4.263680, method="Pooled weights")}
print(compare_claims(old, new)["gap"])
draft = "Author introduction.\n\n" + revise_markdown({}, old)
print(revise_markdown(old, new, draft))
```

Export the same mapping from an existing Python calculation or a notebook. MATLAB can write it with `jsonencode` on a struct of named structs. Use the same ID only for the same scientific question. IDs start with a lowercase ASCII letter or digit and allow lowercase letters, digits, dots, underscores and hyphens (80 characters maximum). Labels are printable strings of at most 240 characters. Provide two finite JSON numbers in one unit. Supply the source locator or digest yourself. RDE compares the supplied metadata without opening source strings.

Save the mappings as UTF-8 JSON in a new directory, including an empty object in empty.json for the first draft. For a complete example run the Python block above followed by

```python
for name, data in [("empty", {}), ("before", old), ("after", new)]:
    write(name + ".json", data)
```

```sh
rde claims empty.json before.json --save first.md
rde claims before.json after.json --draft first.md --save revised.md
```

The JSON report on stdout lists field changes, sentences and review flags. CLI exit zero means the check ran, including when a claim needs review. Use the action and review fields to decide whether to publish. With an [MCP host](codex.md), call `compare_manuscript_claims` with `{"before":"before.json","after":"after.json"}` to read the report. It writes no files. The installed server advertises its schema through MCP tools/list.

- Added IDs append new lines. Missing IDs withdraw their lines. An incomplete snapshot can therefore withdraw valid claims. Supply a complete snapshot and review changes before accepting them.
- Changing units, comparison or reference requires manual rebinding. Encode population and group order in comparison. The tool cannot detect undisclosed changes. An equality transition gets a threshold flag. Sign changes across the reference trigger review, including when methods change.
- Only plain, single-line generated Markdown with intact trailing ID comments is managed. Edits elsewhere stay intact. Missing, duplicate or modified lines stop the revision. Keep markers out of code blocks. Use a fresh destination.
- This compares descriptive values at the supplied precision. It cannot infer significance, detect arbitrary prose, verify citations or resolve cause. The [admissions example](../examples/living-manuscript/ADMISSIONS.md) shows the source counts, a case-specific Word workflow and an optional nbconvert hook. [Publication](publication.md) separately renders a structured manuscript to editable outputs.
