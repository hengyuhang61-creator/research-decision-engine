"""Build the editable report's data table and figure from a verified RDE study."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from rde import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    study = verify(args.study)
    if study["runtime"] != "passed":
        raise ValueError("The report requires completed numerical branches")
    args.output.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    for branch in study["branches"]:
        if not all(branch["quantitative_checks"].values()):
            raise ValueError("A numerical acceptance gate failed")
        groups[branch["decisions"]["cfl"]].append(branch["result"]["metrics"])

    rows = []
    for cfl, repeats in sorted(groups.items()):
        rows.append({"cfl": cfl, "repetitions": len(repeats),
                     "iterations": mean(row["iterations"] for row in repeats),
                     "error": mean(row["ghia_center_abs_l2"] for row in repeats),
                     "error_spread": max(row["ghia_center_abs_l2"] for row in repeats)
                                     - min(row["ghia_center_abs_l2"] for row in repeats)})
    summary = {"study_sha256": hashlib.sha256((args.study / "study.json").read_bytes()).hexdigest(),
               "rows": rows}
    (args.output / "cfl-study-data.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    fig, ax = plt.subplots(figsize=(6.5, 2.2), layout="constrained")
    ax.plot([r["cfl"] for r in rows], [r["iterations"] for r in rows],
            marker="o", color="#176786", linewidth=2, markersize=5)
    ax.set_xticks([r["cfl"] for r in rows])
    ax.set_xlabel("Pseudo-time CFL")
    ax.set_ylabel("Native iterations")
    ax.grid(axis="y", color="#dce6eb")
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(args.output / "cfl-response.png", dpi=230, facecolor="white")


if __name__ == "__main__":
    main()
