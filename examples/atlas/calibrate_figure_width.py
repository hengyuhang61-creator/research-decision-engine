"""Map measured paper figure placements to native publication widths."""

import argparse
from pathlib import Path
from statistics import median, quantiles
from xml.etree import ElementTree

from rde.io import digest, read, write
from rde.paper_decision import configure_manuscript, map_decisions
from rde.paper_output import render_paper


def run(manuscript, sample, output, typst):
    measurements = read(sample)
    widths = [r["width_mm"] for r in measurements["placements"]]
    levels = {"low": quantiles(widths, n=4, method="inclusive")[0], "middle": median(widths)}
    results = []
    for name, value in levels.items():
        target = round(value, 2)
        config = {"schema_version": 1, "id": f"figure-width-{name}", "mode": "fixed",
                  "question": "How precisely does the renderer realize a source-measured figure width?",
                  "goal": "Reopen the same frozen data at two plot widths.",
                  "controls": {"columns": 1, "width_mm": target}}
        paper = configure_manuscript(manuscript, map_decisions(config))
        dest = output / name
        receipt = render_paper(paper, dest, typst=typst)
        asset = ElementTree.parse(dest / "figure.svg").getroot()
        actual = float(asset.get("width").removesuffix("pt")) * 25.4 / 72
        if abs(target - actual) > .001:
            raise ValueError("Native SVG width did not realize the document control")
        results.append({"id": name, "target_mm": target, "svg_mm": actual,
                        "width_error_mm": actual - target, "science_sha256": receipt["science_sha256"],
                        "csv_sha256": digest(dest / "results.csv"), "pdf_sha256": digest(dest / "paper.pdf")})
    if len({row["science_sha256"] for row in results}) != 1 or len({row["csv_sha256"] for row in results}) != 1:
        raise ValueError("Changing a publication control changed the underlying measurements")
    write(output / "calibration.json", {
        "method": "p25 and p50 across measured placements, linear interpolation with inclusive endpoints",
        "source": measurements, "results": results,
        "scope": "Four placements in three papers, with two placements from one paper. This is a paired response experiment.",
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manuscript", type=Path)
    parser.add_argument("sample", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--typst", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    run(read(args.manuscript), args.sample, args.output, args.typst)
