"""Rerun a finite-difference heat-conduction witness and its expression artifacts."""

from argparse import ArgumentParser
from pathlib import Path

from rde.figure_atlas import render_figure, verify_figure
from rde.io import digest, write
from rde.math_objects import render_equation, verify_equation
from rde.writing_atlas import control_writing


def heat_field(points):
    import numpy as np
    from scipy.sparse import diags, eye, kron
    from scipy.sparse.linalg import spsolve

    xy = np.linspace(0, 1, points)
    x, y = np.meshgrid(xy, xy)
    exact = np.sin(np.pi * x) * np.sinh(np.pi * y) / np.sinh(np.pi)
    numerical = exact.copy()
    n = points - 2
    one_dimensional = diags((-1., 2., -1.), (-1, 0, 1), shape=(n, n))
    identity = eye(n)
    matrix = kron(one_dimensional, identity) + kron(identity, one_dimensional)
    rhs = np.zeros((n, n))
    rhs[-1, :] = exact[-1, 1:-1]
    numerical[1:-1, 1:-1] = spsolve(matrix.tocsr(), rhs.ravel()).reshape(n, n)
    error = float(np.max(np.abs(numerical - exact)))
    residual = float(np.max(np.abs(matrix @ numerical[1:-1, 1:-1].ravel() - rhs.ravel())))
    return xy, numerical, error, residual


def equation():
    symbols = {"x": {"quantity": "Nondimensional horizontal position", "units": {}},
               "y": {"quantity": "Nondimensional vertical position", "units": {}},
               "k": {"quantity": "Nondimensional separation wavenumber", "units": {}, "positive": True}}
    expression = lambda operator, *args: {"op": operator, "args": list(args)}
    ky = expression("mul", "k", "y")
    field = expression("mul", expression("sin", expression("mul", "k", "x")),
                       expression("sub", expression("exp", ky), expression("exp", expression("neg", ky))))
    return {"id": "harmonic-temperature", "symbols": symbols,
            "lhs": expression("add", expression("derivative", field, "x", 2),
                              expression("derivative", field, "y", 2)),
            "rhs": 0, "identity": True, "samples": [{"k": 3, "x": 0.2, "y": 0.8}]}


def run(output):
    import numpy as np

    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    resolutions = [9, 17, 33]
    runs = [heat_field(points) for points in resolutions]
    errors = [run[2] for run in runs]
    xy, temperature, _, _ = runs[-1]
    vy, vx = np.gradient(temperature, xy, xy)
    observed_order = float(np.log2(errors[-2] / errors[-1]))
    results = [{"points": n, "spacing": 1.0 / (n - 1), "max_error": result[2], "max_residual": result[3]}
               for n, result in zip(resolutions, runs, strict=True)]
    write(root / "observations.json", {"results": results, "finest_pair_order": observed_order,
                                       "scope": "Manufactured harmonic solution on the unit square; numerical consistency only."})
    axis_x = {"quantity": "Horizontal position", "unit": "1"}
    axis_y = {"quantity": "Vertical position", "unit": "1"}
    source = {"id": "heat-solve", "kind": "computed", "sha256": digest(root / "observations.json")}
    colorbar = {"quantity": "Temperature ratio", "unit": "1", "limits": [0, 1]}
    figure = {
        "id": "heat-conduction", "width_mm": 178, "height_mm": 150, "line_pt": 1.2, "font_pt": 8,
        "caption": "Convergence against a manufactured solution, computed temperature, contour levels and heat-flow directions.",
        "data_source": source,
        "panels": [
            {"id": "convergence", "kind": "line", "title": "Grid convergence", "grid": True,
             "x": {"quantity": "Grid spacing", "unit": "1", "scale": "log", "digits": 3,
                   "ticks": [item["spacing"] for item in reversed(results)]},
             "y": {"quantity": "Maximum temperature-ratio error", "unit": "1", "scale": "log", "digits": 2,
                   "scientific": True, "ticks": [0.0003, 0.001, 0.004]},
             "series": [{"data": "convergence", "label": "Finite difference"}]},
            {"id": "map", "kind": "heatmap", "title": "Temperature ratio", "x": axis_x, "y": axis_y,
             "colorbar": colorbar, "series": [{"data": "temperature", "label": "Temperature ratio"}]},
            {"id": "contour", "kind": "contour", "title": "Equal temperature", "x": axis_x, "y": axis_y,
             "levels": 10, "colorbar": colorbar, "series": [{"data": "temperature", "label": "Temperature ratio"}]},
            {"id": "vector", "kind": "vector", "title": "Negative temperature gradient", "x": axis_x, "y": axis_y,
             "series": [{"data": "flow", "label": "Down-gradient direction"}]},
        ],
    }
    interior = slice(2, -1, 4)
    values = {"convergence": {"x": [item["spacing"] for item in results], "y": errors},
              "temperature": {"x": xy.tolist(), "y": xy.tolist(), "z": temperature.tolist()},
              "flow": {"x": xy[interior].tolist(), "y": xy[interior].tolist(),
                       "u": (-vx[interior, interior]).tolist(),
                       "v": (-vy[interior, interior]).tolist()}}
    figures = render_figure(figure, values, root / "figure")
    verify_figure(root / "figure")
    math = render_equation(equation(), root / "equation")
    verify_equation(root / "equation")
    observation = f"We observed a convergence order of {observed_order:.4f} on the finest grid pair."
    blocks = {"results": [{"id": "convergence", "move": "result", "claims": ["finest-pair-order"],
                           "evidence": ["heat-solve"], "variants": {
                               "concise": observation,
                               "full": observation + " Both grids used the same boundary temperatures. The comparison uses the maximum norm over the entire domain."}}],
              "discussion": [{"id": "scope", "move": "limitation", "claims": ["numerical-scope"],
                              "evidence": ["harmonic-temperature"], "variants": {
                                  "concise": "This manufactured check cannot establish physical validation.",
                                  "full": "This manufactured check cannot establish physical validation. It tests the numerical discretization on a known solution without experimental observations."}}]}
    writing = control_writing(blocks, {"variant": "concise", "sections": {
        "results": {"word_max": 16, "require_moves": ["result"]},
        "discussion": {"word_max": 12, "require_moves": ["limitation"]},
    }}, discipline="numerical-methods", article_type="verification-study")
    write(root / "writing.json", writing)
    if not (1.9 < observed_order < 2.1 and writing["met"] and
            math["verification"]["symbolic_identity"] == "zero_after_simplification"):
        raise ValueError("The comparison missed its numeric, writing or symbolic target")
    return {"observations": results, "finest_pair_order": observed_order,
            "writing_checks": writing["checks"], "figure_backend": figures["backend"],
            "equation_backends": math["backends"]}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(run(parser.parse_args().output))
