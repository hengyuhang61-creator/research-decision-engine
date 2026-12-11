"""Optional nbconvert hook. Never execute a notebook from an untrusted source."""
from rde.claims import compare_claims, revise_markdown


def bind_result(notebook, resources):
    """Update one tagged Markdown cell from an executed IPython JSON display."""
    prose = [c for c in notebook.cells if c.cell_type == "markdown" and "result" in c.metadata.get("tags", [])]
    data = [out.data["application/json"] for c in notebook.cells
            if c.cell_type == "code" and "snapshot" in c.metadata.get("tags", [])
            for out in c.outputs if "application/json" in out.get("data", {})]
    if len(prose) != 1 or len(data) != 1:
        raise ValueError("Need one result cell and one JSON display from a snapshot cell")
    before, after = resources["previous"], data[0]
    prose[0].source = revise_markdown(before, after, prose[0].source)
    resources["changes"] = compare_claims(before, after)
    resources["current"] = after
    return notebook, resources
