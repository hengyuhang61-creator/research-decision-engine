"""Regenerate the publication figure from its local CSV and specification."""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def draw(root):
    root = Path(root)
    document = json.loads((root / "document.json").read_text(encoding="utf-8"))
    spec = document["figure"]
    with (root / "results.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    featured = document["featured"]
    mm_to_inches = 1 / 25.4
    with matplotlib.rc_context({
        "font.family": "DejaVu Sans", "font.size": spec["font_pt"],
        "axes.labelcolor": "#173245", "xtick.color": "#214958", "ytick.color": "#214958",
        "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none",
    }):
        fig, axes = plt.subplots(figsize=(spec["width_mm"] * mm_to_inches,
                                          spec["height_mm"] * mm_to_inches), layout="constrained")
        x = [float(row[spec["x"]]) for row in rows]
        maximum = len(spec["series"])
        for index, series in enumerate(spec["series"]):
            y = [float(row[series["key"]]) for row in rows]
            axes.plot(x, y, label=series["label"], color=("#125d6c" if index == 0 else "#697a87"),
                      linestyle=("-" if index == 0 else "--"), marker="o" if index == 0 else None,
                      linewidth=spec["line_pt"], markersize=3.4)
            if index == 0:
                selected = next(i for i, row in enumerate(rows) if row["label"] == featured)
                axes.scatter(x[selected], y[selected], color="#bc4b1e", s=26, zorder=3)
        axes.set(xlabel=spec["x_label"], ylabel=spec["y_label"],
                 xscale=spec["x_scale"], yscale=spec["y_scale"])
        if spec.get("named_x"):
            axes.set_xticks(x, [row["label"] for row in rows])
        if spec["grid"]:
            axes.grid(axis="y", color="#dce6eb", linewidth=0.55)
        if maximum > 1:
            axes.legend(frameon=False, loc="best", fontsize="small")
        fig.savefig(root / "figure.svg", metadata={"Date": None})
        plt.close(fig)


if __name__ == "__main__":
    draw(Path(__file__).resolve().parent)
