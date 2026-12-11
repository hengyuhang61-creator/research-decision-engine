"""Check a case folder with an independent least-squares algorithm and source readback."""
import csv
from copy import deepcopy
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import lstsq
from docx import Document
from rde.academic_evidence import inspect_evidence, inspect_impact
from rde.io import read

from case import LEVELS, TASK, sample
from living import analyze, revise_sections


def check(root):
    bundle = read(root/"draft.json")
    data = (root/"observations.csv").read_text(encoding="utf8")
    limit = bundle["study"]["max_angle"]
    assert data == sample(limit)
    r = read(root/"metrics.json")
    assert r == bundle["study"]["metrics"]
    assert analyze(data, 6.5, .05)["tests"] == r["tests"]
    rows = list(csv.DictReader(data.splitlines()))
    errors = []
    for key in ("80", "120", "180"):
        x, y = np.array([[float(row["x"]), float(row["y"])] for row in rows if row["series"] == key]).T
        design = np.column_stack((np.ones(len(x)), x))
        mask = x <= 6.5
        coef, _, rank, _ = lstsq(design[mask], y[mask], lapack_driver="gelsd")
        assert rank == 2
        observed = design[~mask] @ coef - y[~mask]
        expected = np.array([p["error"] for p in r["tests"] if p["series"] == key])
        errors.extend(abs(observed - expected))
    assert max(errors) < 1e-12
    assert (r["n"], r["failures"]) == {10.5: (6,0), 17.5: (27,15), 19.5: (33,21)}[limit]
    assert r["maximum"] == r["table_ix_maximum"] and r["failures"] == r["table_ix_failures"]
    ledger = read(root/"ledger.json")
    inspect_evidence(TASK, ledger, root)
    assert all(item["status"] == "current" for item in inspect_impact(ledger, root)["receipts"].values())
    doc = Document(root/"Manuscript.docx")
    assert len(doc.inline_shapes) == 2 and len(doc.tables) == 1 and doc._element.xpath(".//m:oMath")
    assert f"{r['maximum']:.4f}" in doc.paragraphs[2].text
    if (root/"changes.json").exists():
        assert read(root/"impact-before.json")["claims"]["limit"]["status"] == "stale"
        assert "author-scope" in read(root/"changes.json")["retained"]
    print(json.dumps(dict(n=r["n"], failures=r["failures"], max_svd_difference=float(max(errors)))))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        check(Path(arg))
    for bad in ("1,2\n1,3", "1,nan", "1,inf"):
        try:
            analyze("series,x,y\na,0,0\na,2,3\na,4,5\na,7,8\na,"+bad.replace("\n","\na,"), 5, .05)
        except ValueError:
            continue
        raise AssertionError(bad)
    original = read(Path(sys.argv[1])/"draft.json")
    conflict = deepcopy(original)
    conflict["sections"][2]["blocks"][0]["text"] = "An unsupported claim."
    try:
        revise_sections(conflict, original, original)
    except ValueError as e:
        assert "managed section" in str(e)
    else:
        raise AssertionError("Overwrote a managed paragraph")
