"""Build a public Pontius calibration Figure Spec and Matplotlib baseline."""

import argparse
from pathlib import Path

import numpy as np

from rde.figure_atlas import render_figure
from rde.io import digest, write


URL = "https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Pontius.dat"
SHA256 = "de60baa5dc66fd804f9316f895bc5aa2b8f791c09d1ecc1ec39f8b199b8c15c7"
CERTIFIED_SSE = 0.155761768796992e-5


def study(path):
    if digest(path) != SHA256:
        raise ValueError("Pontius bytes do not match the verified NIST file")
    raw = np.loadtxt(path, skiprows=60)
    if raw.shape != (40, 2):
        raise ValueError("Expected the 40 measured NIST load-cell observations")
    y, applied = raw.T
    order = np.argsort(applied, kind="stable")
    y, x = y[order], applied[order] / applied.max()
    span = np.ptp(y)
    scale_response = lambda values: (values - y.min()) * (100 / span)
    data = {"obs": {"x": x.tolist(), "y": scale_response(y).tolist()}}
    results = {}
    for degree, name in ((1, "linear"), (2, "quadratic")):
        design = np.vander(x, N=degree + 1, increasing=True)
        coefficients = np.linalg.lstsq(design, y, rcond=None)[0]
        prediction = design @ coefficients
        residual = y - prediction
        results[name] = {"sse_raw_response": float(residual @ residual),
                         "observations": len(y), "polynomial_degree": degree}
        data[name] = {"x": x.tolist(), "y": scale_response(prediction).tolist()}
        data[name + "-residual"] = {"x": x.tolist(), "y": (np.abs(residual) * (1e6 / span)).tolist()}
    if not np.isclose(results["quadratic"]["sse_raw_response"], CERTIFIED_SSE, rtol=1e-10):
        raise ValueError("Quadratic SSE readback differs from NIST's certified value")
    axis = {"quantity": "Normalized applied load", "unit": "1", "limits": [0, 1],
            "ticks": [0, 0.25, 0.5, 0.75, 1]}
    spec = {
        "id": "pontius-calibration", "width_mm": 180, "height_mm": 77,
        "font": "Arial", "font_pt": 8, "line_pt": 1, "marker_pt": 3,
        "columns": 2, "data_source": {"id": "nist-pontius", "kind": "computed",
                                     "url": URL, "sha256": SHA256},
        "caption": "Forty measured Pontius load-cell responses and in-sample linear and quadratic fits. "
                   "Load is divided by its observed maximum. Response is expressed as a percentage of its observed span above the minimum. "
                   "Residuals are absolute parts per million of the observed response span.",
        "panels": [
            {"id": "calibration", "kind": "line", "title": "Calibration",
             "x": axis, "y": {"quantity": "Response", "unit": "%", "limits": [-2, 102],
                              "ticks": [0, 25, 50, 75, 100]},
             "series": [{"data": "obs", "label": "Measured", "marker": "."},
                        {"data": "linear", "label": "Linear fit", "marker": ".", "line_style": "--"},
                        {"data": "quadratic", "label": "Quadratic fit", "marker": ".", "line_style": ":"}]},
            {"id": "residuals", "kind": "scatter", "title": "Absolute fitted residuals",
             "x": axis, "y": {"quantity": "Absolute residual", "unit": "ppm",
                              "scale": "log", "limits": [1, 3000], "ticks": [1, 10, 100, 1000]},
             "legend": True, "grid": True,
             "series": [{"data": "linear-residual", "label": "Linear", "marker": "s"},
                        {"data": "quadratic-residual", "label": "Quadratic", "marker": "o"}]},
        ],
    }
    return spec, data, {"certified_quadratic_sse": CERTIFIED_SSE, "fits": results,
                        "scope": "In-sample calibration comparison over the public data. Extrapolation and future calibration accuracy require separate evidence."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    spec, data, outcomes = study(args.input)
    write(args.output / "figure-input.json", {"spec": spec, "data": data})
    write(args.output / "study.json", outcomes)
    render_figure(spec, data, args.output / "matplotlib")


if __name__ == "__main__":
    main()
