"""Plot the Ghia center-point comparison from completed native RDE branches."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import NullLocator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branches", type=Path, nargs="+", help="branch dirs with result.json and centerlines.csv")
    parser.add_argument("--output", required=True, type=Path, help="plot path ending in .png, .svg or .pdf")
    args = parser.parse_args()
    by_mesh = []
    for branch in args.branches:
        result = json.loads((branch / "result.json").read_text(encoding="utf-8"))
        if result["scientific_status"] != "BOUNDED_NUMERICAL_COMPARISON":
            parser.error(f"{branch} did not pass the velocity residual gate")
        with (branch / "centerlines.csv").open(encoding="utf-8", newline="") as stream:
            centerlines = list(csv.DictReader(stream))
        by_mesh.append((result["metrics"], centerlines))
    by_mesh.sort(key=lambda entry: entry[0]["mesh_nodes"])

    fig, axes = plt.subplots(1, 3, figsize=(11.8, 4.1), layout="constrained")
    for metrics, profile in by_mesh:
        columns = {key: [float(row[key]) for row in profile] for key in profile[0]}
        nodes = metrics["mesh_nodes"]
        label = f"{nodes} × {nodes} nodes"
        line, = axes[0].plot(columns["u_over_U"], columns["vertical_y_over_L"], label=label)
        axes[1].plot(columns["horizontal_x_over_L"], columns["v_over_U"], color=line.get_color())
        axes[2].scatter(metrics["cells"], metrics["ghia_center_abs_l2"], color=line.get_color(), s=29)

    axes[0].scatter([-0.20581], [0.5], marker="x", color="black", zorder=4, label="Ghia et al. center")
    axes[1].scatter([0.5], [0.05454], marker="x", color="black", zorder=4)
    axes[0].set(xlabel="u / U", ylabel="y / L", title="Vertical centerline · x / L = 0.5")
    axes[1].set(xlabel="x / L", ylabel="v / U", title="Horizontal centerline · y / L = 0.5")
    cell_counts = sorted({metrics["cells"] for metrics, profile in by_mesh})
    axes[2].set(xscale="log", yscale="log", xlabel="Quadrilateral cells", ylabel="Center velocity Euclidean error",
                title="Agreement at the cavity center")
    axes[2].set_xticks(cell_counts, [f"{count:,}" for count in cell_counts])
    axes[2].xaxis.set_minor_locator(NullLocator())
    axes[0].legend(frameon=False, fontsize=8, loc="lower right")
    for axis in axes:
        axis.grid(alpha=0.25)
    fig.suptitle("SU2 · Re = 100 lid-driven cavity", weight="bold")
    fig.savefig(args.output, dpi=190)


if __name__ == "__main__":
    main()
