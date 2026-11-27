"""Fit the specific models of NIST Statistical Reference Datasets."""

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import least_squares


MODEL = {
    "Misra1a": lambda p, x: -p[0] * np.expm1(-p[1] * x),
    "BoxBOD": lambda p, x: -p[0] * np.expm1(-p[1] * x),
    "Lanczos1": lambda p, x: sum(amplitude * np.exp(-rate * x) for amplitude, rate in p.reshape(-1, 2)),
    "Gauss1": lambda p, x: p[0] * np.exp(-p[1] * x) + p[2] * np.exp(-((x - p[3]) / p[4]) ** 2)
    + p[5] * np.exp(-((x - p[6]) / p[7]) ** 2),
    "DanWood": lambda p, x: p[0] * x ** p[1],
    "Eckerle4": lambda p, x: (p[0] / p[1]) * np.exp(-0.5 * ((x - p[2]) / p[1]) ** 2),
    "Hahn1": lambda p, x: np.polynomial.polynomial.polyval(x, p[:4])
    / np.polynomial.polynomial.polyval(x, np.r_[1, p[4:]]),
    "Thurber": lambda p, x: np.polynomial.polynomial.polyval(x, p[:4])
    / np.polynomial.polynomial.polyval(x, np.r_[1, p[4:]]),
    "Nelson": lambda p, x: p[0] - p[1] * x[0] * np.exp(-p[2] * x[1]),
    "Roszman1": lambda p, x: p[0] - p[1] * x - np.arctan(p[2] / (x - p[3])) / np.pi,
    "Rat43": lambda p, x: p[0] * np.exp(-np.logaddexp(0, p[1] - p[2] * x) / p[3]),
    "Chwirut1": lambda p, x: np.exp(-p[0] * x) / (p[1] + p[2] * x),
    "Bennett5": lambda p, x: p[0] * (p[1] + x) ** (-1 / p[2]),
    "MGH09": lambda p, x: p[0] * (x*x + p[1]*x) / (x*x + p[2]*x + p[3]),
    "MGH10": lambda p, x: p[0] * np.exp(p[1] / (x + p[2])),
    "MGH17": lambda p, x: p[0] + p[1] * np.exp(-x * p[3]) + p[2] * np.exp(-x * p[4]),
    "Kirby2": lambda p, x: np.polynomial.polynomial.polyval(x, p[:3])
    / np.polynomial.polynomial.polyval(x, np.r_[1, p[3:]]),
    "ENSO": lambda p, x: p[0] + p[1] * np.cos((2 * np.pi / 12) * x) + p[2] * np.sin((2 * np.pi / 12) * x)
    + p[4] * np.cos((2 * np.pi / p[3]) * x) + p[5] * np.sin((2 * np.pi / p[3]) * x)
    + p[7] * np.cos((2 * np.pi / p[6]) * x) + p[8] * np.sin((2 * np.pi / p[6]) * x),
}

STRATEGIES = {
    "trf-unit": {"method": "trf", "x_scale": 1},
    "trf-jac": {"method": "trf", "x_scale": "jac"},
    "lm-unit": {"method": "lm", "x_scale": 1},
    "lm-jac": {"method": "lm", "x_scale": "jac"},
    "dogbox-unit": {"method": "dogbox", "x_scale": 1},
}


class EvaluationLimit(Exception):
    """The common residual-evaluation budget has been exhausted."""


def load(path):
    source = Path(path).read_text(encoding="ascii")
    name = re.search(r"Dataset Name:\s*(\w+)", source)[1]
    bounds = re.findall(r"^\s*b\d+\s*=\s*([\d.Ee+\-]+)\s+([\d.Ee+\-]+)\s+([\d.Ee+\-]+)", source, re.M)
    initial = np.array(bounds, dtype=float).T
    certified_sse = float(re.search(r"Residual Sum of Squares:\s*(\S+)", source)[1])
    values = np.array([line.split() for line in source.rsplit("\nData:", 1)[1].splitlines()[1:]
                       if line.strip()], dtype=float)
    if name not in MODEL or initial.shape[0] != 3 or values.shape[1] not in (2, 3):
        raise ValueError(f"Unsupported or malformed NIST model {name}")
    x = values[:, 1:].squeeze().T
    y = np.log(values[:, 0]) if name == "Nelson" else values[:, 0]
    if not all(np.all(np.isfinite(value)) for value in (x, y, initial, certified_sse)):
        raise ValueError(f"Nonfinite NIST source data in {name}")
    return name, initial, x, y, certified_sse


def fit(path, *, start, budget, strategy):
    if type(start) is not int or start not in (1, 2) or type(budget) is not int or not 10 <= budget <= 10000:
        raise ValueError("Use a published starting value and an integer evaluation budget of 10–10000")
    name, initial, x, y, certified_sse = load(path)
    start = initial[start - 1]
    reference = initial[2]
    evaluations, best_sse, best_fit = 0, float("inf"), start
    definition = MODEL[name]

    def residual(parameters):
        nonlocal evaluations, best_sse, best_fit
        if evaluations == budget:
            raise EvaluationLimit
        evaluations += 1
        with np.errstate(all="ignore"):
            errors = definition(parameters, x) - y
            sse = float(errors @ errors)
        if not np.isfinite(sse):
            return np.full_like(y, 1e50)
        if sse < best_sse:
            best_sse, best_fit = sse, parameters.copy()
        return errors

    def optimize(solver):
        try:
            answer = least_squares(residual, start, max_nfev=budget - evaluations, **STRATEGIES[solver])
            return f"{solver} terminated with status {answer.status}: {answer.message}"
        except EvaluationLimit:
            return f"{solver} exhausted the total residual-evaluation budget (includes numerical Jacobian calls)."

    rescue = strategy == "dogbox-rescue"
    stop = optimize("dogbox-unit" if rescue else strategy)
    centered = y - np.mean(y)
    if rescue and evaluations < budget and best_sse >= float(centered @ centered):
        stop += " The fitted SSE did not beat the mean-response predictor. Retried with " + optimize("trf-unit")
    if not np.isfinite(best_sse):
        raise ValueError("Every attempted residual vector was nonfinite")
    relative_parameters = abs(best_fit - reference) / np.maximum(1e-10, abs(reference))
    sse_delta = abs(best_sse - certified_sse)
    # Absolute floor for near-zero synthetic reference SSE. The independent
    # parameter check rejects degenerate fits with the right SSE alone.
    matches = bool(sse_delta <= max(1e-12, 1e-6 * certified_sse) and max(relative_parameters) <= 0.01)
    return {"name": name, "stop": stop, "best_fit": best_fit, "reference": reference,
            "metrics": {"residual_calls": evaluations, "certified_match": int(matches),
                        "sse": best_sse, "certified_sse": certified_sse, "sse_delta": sse_delta,
                        "max_parameter_relative_error": float(max(relative_parameters))}}


def main(request_path):
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    outcome = fit(request["inputs"]["data"], **request["decisions"])
    with Path("parameters.csv").open("w", encoding="utf-8", newline="") as stream:
        table = csv.writer(stream)
        table.writerow(["parameter", "fitted", "certified"])
        for index, (fitted, certified) in enumerate(zip(outcome["best_fit"], outcome["reference"], strict=True), 1):
            table.writerow([index, fitted, certified])
    metrics = outcome["metrics"]
    Path("optimizer.json").write_text(json.dumps({"dataset": outcome["name"], "stop": outcome["stop"],
                                                  **request["decisions"]}, indent=2) + "\n", encoding="utf-8")
    result = {"metrics": metrics,
              "scientific_status": "certified_fit_matched" if metrics["certified_match"] else "certified_fit_missed",
              "findings": [outcome["stop"]],
              "limitations": ["Tolerance-based numerical comparison on a fixed dataset and initial values.",
                              "The cap counts residual-vector calls including numerical Jacobians. It does not count wall time."],
              "software": [{"name": "SciPy", "version": scipy.__version__}],
              "evidence": {key: ["parameters.csv", "optimizer.json"] for key in metrics}}
    Path("result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
