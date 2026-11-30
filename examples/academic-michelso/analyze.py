"""Recompute NIST's published Michelso summary statistics, preserving file order."""
import json
from pathlib import Path
from statistics import mean, stdev
import sys

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "rde-michelso"})
import matplotlib.pyplot as plt


def main(materials):
    source = materials / "Michelso.dat"
    values = [float(line) for line in source.read_text(encoding="ascii").splitlines()[60:] if line.strip()]
    average = mean(values)
    centered = [value - average for value in values]
    acf = sum(left * right for left, right in zip(centered, centered[1:])) / sum(value**2 for value in centered)
    sd = stdev(values)
    certified = (299.852400000000, 0.0790105478190518, 0.535199668621283)
    errors = [abs(actual-reference) for actual, reference in zip((average, sd, acf), certified, strict=True)]
    metrics = {
        key: {"value":value, "unit":unit, "statistic":statistic}
        for key, value, unit, statistic in [
            ("mean", average, "10^6 m/s", "Mean speed in air"),
            ("sd", sd, "10^6 m/s", "Sample standard deviation"),
            ("acf", acf, "1", "Lag-one sample autocorrelation"),
        ]
    }
    Path("metrics.json").write_text(json.dumps({"metrics":metrics, "count":len(values),
        "certified":certified, "absolute_errors":errors,
        "within_frozen_tolerances":len(values)==100 and all(
            error <= tolerance for error, tolerance in zip(errors, (1e-10, 1e-10, 1e-12), strict=True))}, indent=2),
        encoding="utf-8")
    fig, axis = plt.subplots(figsize=(6, 2.6), layout="constrained")
    axis.plot(range(1, len(values)+1), values, linewidth=.85, color="#285b78")
    axis.axhline(average, color="#9a4b33", linestyle="--", linewidth=.9)
    axis.set(xlabel="Observation index in NIST file", ylabel=r"Speed in air ($10^6$ m/s)")
    fig.savefig("figure.svg", metadata={"Date": None})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
