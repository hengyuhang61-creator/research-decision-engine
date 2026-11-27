"""Summarize observed mesh sensitivity from a verified cantilever FEA study."""

import argparse
import json
import math
from pathlib import Path

from rde import verify


def summarize(study):
    verify(study)
    with (study / "study.json").open(encoding="utf-8") as stream:
        manifest = json.load(stream)
    rows = sorted(manifest["branches"], key=lambda row: row["decisions"]["axial_cells"])
    if [row["decisions"]["axial_cells"] for row in rows] != [16, 32, 64]:
        raise ValueError("Expected exactly one 16, 32 and 64 axial-cell result")
    if any(row["runtime"] != "passed" or not all(row["quantitative_checks"].values()) for row in rows):
        raise ValueError("Each result must pass native execution and the numerical checks")
    frozen = [{key: value for key, value in row["decisions"].items() if key != "axial_cells"} for row in rows]
    if any(decisions != frozen[0] for decisions in frozen[1:]):
        raise ValueError("Material and load decisions changed during the mesh sweep")
    metrics = [row["result"]["metrics"] for row in rows]
    coarse, medium, fine = (row["tip_deflection_mm"] for row in metrics)
    observed_change = abs(fine - medium)
    result = {
        "mesh_cells": [int(row["hex_elements"]) for row in metrics],
        "tip_deflection_mm": [coarse, medium, fine],
        "euler_bernoulli_mm": metrics[-1]["beam_theory_mm"],
        "fine_discrepancy_percent": 100 * metrics[-1]["beam_rel_discrepancy"],
        "observed_medium_to_fine_change_mm": observed_change,
        "observed_order": None,
        "richardson_estimate_mm": None,
        "gci_style_scale_mm": None,
        "scope": "Discretization sensitivity estimate for one quantity and fixed input; no calibrated coverage or physical validation.",
    }
    if (medium - coarse) * (fine - medium) > 0 and abs(medium - coarse) > observed_change:
        ratio = (medium - coarse) / (fine - medium)
        correction = (fine - medium) / (ratio - 1)
        result.update(observed_order=math.log2(ratio), richardson_estimate_mm=fine + correction,
                      gci_style_scale_mm=1.25 * abs(correction))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Path to the FEA study directory")
    args = parser.parse_args()
    print(json.dumps(summarize(args.study), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
