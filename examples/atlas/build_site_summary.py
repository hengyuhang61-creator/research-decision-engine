"""Build the small public reference explorer data from complete released statistics."""

import argparse
import json
from pathlib import Path

from rde.io import read
from rde.paper_decision import parameter_registry

METRICS = (
    "word_count", "mean_sentence_words", "mean_paragraph_words", "figure_count", "table_count",
    "formula_density", "display_formula_count", "inline_formula_count", "references_count",
    "figure_caption_candidates", "table_caption_candidates", "explicit_numbered_formula_candidates",
    "hedge_rate", "first_person_rate",
)

TITLES = {
    "cfd": ("SU2 cavity mesh refinement", "ghia_center_abs_l2", "center discrepancy"),
    "cad": ("CAD to finite element analysis", "tip_deflection_mm", "tip deflection (mm)"),
    "control": ("Simulink integrators at equal work", "endpoint_error_l2", "terminal state error (L2)"),
    "data": ("SciPy on NIST Chwirut1", "residual_calls", "residual evaluations"),
}


def browser_summary(calibration, papers):
    groups = {}
    for key, group in calibration["groups"].items():
        segments = key.split("/")
        if len(segments) != 4 or segments[0] != "discipline" or segments[2] != "format":
            continue
        domain, source_format = segments[1], segments[3]
        output = groups.setdefault(domain, {}).setdefault(source_format, {})
        for name in METRICS:
            metric = group["metrics"].get(name, {})
            for stream, kind in (("observed", "Direct observation"), ("proxy", "Detector proxy")):
                dist = metric.get("distribution" if stream == "observed" else "proxy_distribution")
                if dist:
                    if name in output:
                        continue
                    output[name] = {
                        "n": dist["n"], "heldout": (metric.get("holdout", {}).get(stream) or {}).get("n", 0),
                        "unknown": metric["unknown_n"], "kind": kind, "unit": metric["unit"],
                        "quantiles": dist["quantiles"], "ci95": dist["quantile_ci95"],
                        "examples": dist["examples"],
                    }
    studies = []
    package = "https://github.com/hengyuhang61-creator/research-decision-engine/tree/main/examples/stage3-papers"
    for family in papers["families"]:
        heading, metric, unit = TITLES[family["family"]]
        values = [f'{row["observation"]["metrics"][metric]:.5g}' for row in family["runs"] if "observation" in row and not row["id"].endswith("compact")]
        studies.append({"title": heading, "summary": " → ".join(values) + " " + unit + ".",
                        "url": package, "figure": "assets/" + family["family"] + "-response.svg"})
    return {
        "coverage": calibration["coverage"], "disciplines": calibration["inventory"]["disciplines"],
        "sources": calibration["inventory"]["sources"], "parameters": parameter_registry()["parameters"],
        "groups": dict(sorted(groups.items())), "studies": studies,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("calibration", type=Path)
    cli.add_argument("papers", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    result = browser_summary(read(args.calibration), read(args.papers))
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
