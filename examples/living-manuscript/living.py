"""Small, importable analysis and revision operations for grouped x,y experiments."""
from collections import defaultdict
import csv
import io
import math
import statistics


def analyze(data, cutoff, tolerance):
    """Fit y=a+b*x per series. Each row above cutoff is a separate test."""
    if not math.isfinite(cutoff) or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Use a finite cutoff and positive tolerance")
    groups = defaultdict(dict)
    reader = csv.reader(io.StringIO(data.lstrip("\ufeff")), strict=True)
    if next(reader, None) != ["series", "x", "y"]:
        raise ValueError("Expected series,x,y")
    for index, row in enumerate(reader, 2):
        if len(row) != 3 or not row[0].strip():
            raise ValueError(f"Malformed row {index}")
        name, x, y = row[0].strip(), float(row[1]), float(row[2])
        if not math.isfinite(x) or not math.isfinite(y) or x in groups[name]:
            raise ValueError(f"Duplicate x or nonfinite input on row {index}")
        groups[name][x] = y
    if not groups:
        raise ValueError("Empty experiment")
    fits, tests = {}, []
    for name, values in groups.items():
        train = sorted(x for x in values if x <= cutoff)
        if len(train) < 3 or len(train) == len(values):
            raise ValueError(f"{name} needs three calibration points and one test point")
        b, a = statistics.linear_regression(train, [values[x] for x in train])
        fits[name] = dict(intercept=a, slope=b, n=len(train))
        for x, y in sorted(values.items()):
            if x <= cutoff:
                continue
            pred = a + b*x
            error = pred-y
            if not math.isfinite(error):
                raise ValueError("Nonfinite prediction error")
            tests.append(dict(series=name, x=x, y=y, prediction=pred, error=error,
                              within=abs(error) <= tolerance))
    tests.sort(key=lambda row: row["x"])
    misses = [p for p in tests if not p["within"]]
    worst = max(tests, key=lambda p: abs(p["error"]))
    return dict(cutoff=cutoff, tolerance=tolerance, fits=fits, tests=tests, n=len(tests),
                worst=worst, maximum=abs(worst["error"]), failures=len(misses),
                first=misses[0] if misses else None, passed=not misses)


def revision(previous, current):
    """Describe the evidence change independently of the document renderer."""
    a, b = previous, current
    decision = ("retained" if a["passed"] == b["passed"] else
                "withdrawn" if a["passed"] else "now supported")
    def rows(r):
        return {(p["series"], p["x"], p["y"]) for p in r["tests"]}
    return dict(all_within=decision, refitted=a["fits"] != b["fits"],
                added=sorted(rows(b)-rows(a)), removed=sorted(rows(a)-rows(b)),
                maximum=[a["maximum"], b["maximum"]], tolerance=[a["tolerance"], b["tolerance"]],
                first_breach=b["first"], worst=b["worst"])


def revise_sections(draft, baseline, replacement):
    """Merge by section ID. Refuse simultaneous edits to a managed block."""
    from copy import deepcopy
    new = deepcopy(draft)
    for key in ("title", "abstract", "study"):
        if draft[key] != baseline[key] and draft[key] != replacement[key]:
            raise ValueError(f"Review author edits to {key}")
        new[key] = replacement[key]
    original = {s["id"]: s for s in baseline["sections"]}
    incoming = {s["id"]: s for s in replacement["sections"]}
    if original.keys() != incoming.keys():
        raise ValueError("Review changes in managed sections")
    seen = set()
    for i, section in enumerate(new["sections"]):
        key = section["id"]
        if key in seen:
            raise ValueError("Duplicate section")
        seen.add(key)
        if key not in original or key.startswith("author-"):
            continue
        if section != original[key] and section != incoming[key]:
            raise ValueError(f"Review author edits to managed section {key}")
        new["sections"][i] = deepcopy(incoming[key])
    if original.keys() - seen:
        raise ValueError("Missing section")
    return new
