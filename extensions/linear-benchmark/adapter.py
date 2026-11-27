"""Evaluate conditioning and numerical accuracy on the official NIST Longley data."""
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy import linalg


def read_longley(source):
    text = Path(source).read_text(encoding="ascii")
    if not re.search(r"Dataset Name:\s+Longley\b", text):
        raise ValueError("Expected the NIST Longley dataset")
    reference = {int(i): float(value) for i, value in
                 re.findall(r"^\s+B(\d)\s+([-\d.Ee+]+)", text, re.M)}
    if set(reference) != set(range(7)):
        raise ValueError("Missing certified coefficients")
    certified_sse = float(re.search(r"^Residual\s+9\s+([-\d.Ee+]+)", text, re.M)[1])
    data = np.loadtxt(text.rsplit("Data:", 1)[1].splitlines()[1:])
    certified = np.array([reference[i] for i in range(7)])
    if data.shape != (16, 7) or not np.isfinite(data).all() or not np.isfinite(certified).all():
        raise ValueError("Invalid Longley data dimensions or values")
    return data, certified, certified_sse


def solve(source, *, solver, arithmetic, scaling, tolerance):
    rows, certified, certified_sse = read_longley(source)
    x, y = rows[:, 1:], rows[:, 0]
    baseline = np.column_stack((np.ones(len(x)), x))
    mean = x.mean(axis=0) if scaling else np.zeros(x.shape[1])
    scale = x.std(axis=0) if scaling else np.ones(x.shape[1])
    design = np.column_stack((np.ones(len(x)), (x - mean) / scale)).astype(arithmetic)
    rhs = y.astype(arithmetic)
    if solver == "normal":
        native = linalg.solve(design.T @ design, design.T @ rhs, assume_a="pos")
        rank = int(np.linalg.matrix_rank(design))
    else:
        native, _, rank, _ = linalg.lstsq(design, rhs, lapack_driver={"qr": "gelsy", "svd": "gelsd"}[solver])
    slopes = native[1:].astype(float) / scale
    fitted = np.r_[float(native[0]) - mean @ slopes, slopes]
    predicted = baseline @ fitted
    residuals = y - predicted
    relative = np.abs((fitted - certified) / certified)
    sse = float(residuals @ residuals)
    sse_relative = abs(sse / certified_sse - 1)
    certified_match = rank == baseline.shape[1] and max(float(relative.max()), sse_relative) <= tolerance
    return fitted, certified, relative, predicted, residuals, y, str(native.dtype), {
        "certified_match": int(certified_match),
        "design_condition": float(np.linalg.cond(design.astype(float))),
        "rank": int(rank),
        "max_coefficient_relative_error": float(relative.max()),
        "sse": sse,
        "sse_relative_error": sse_relative,
        "certified_sse": certified_sse,
    }


def main(request_path):
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    settings = request["decisions"]
    fitted, certified, relative, predicted, residuals, y, dtype, metrics = solve(request["inputs"]["data"], **settings)
    with Path("coefficients.csv").open("w", encoding="utf-8", newline="") as stream:
        table = csv.writer(stream)
        table.writerow(("term", "computed", "certified", "relative_error"))
        table.writerows((f"b{i}", *values) for i, values in enumerate(zip(fitted, certified, relative, strict=True)))
    with Path("residuals.csv").open("w", encoding="utf-8", newline="") as stream:
        table = csv.writer(stream)
        table.writerow(("observation", "observed", "predicted", "residual"))
        table.writerows((i, *values) for i, values in enumerate(zip(y, predicted, residuals, strict=True), 1))
    Path("numerics.json").write_text(json.dumps(settings | {"readback_dtype": dtype}, indent=2), encoding="utf-8")
    result = {
        "metrics": metrics,
        "scientific_status": "certified_fit_matched" if metrics["certified_match"] else "certified_fit_missed",
        "findings": [f"Reached rank {metrics['rank']} in {dtype}; maximum relative coefficient difference "
                     f"{metrics['max_coefficient_relative_error']:.3g}."],
        "limitations": ["Numerical verification on one observed benchmark with certified regression statistics.",
                        "Coefficients and SSE use original predictor units. Inference and out-of-sample generalization were not evaluated."],
        "software": [{"name": "SciPy", "version": scipy.__version__}, {"name": "NumPy", "version": np.__version__}],
        "evidence": {key: ["coefficients.csv", "residuals.csv", "numerics.json"] for key in metrics},
    }
    Path("result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
