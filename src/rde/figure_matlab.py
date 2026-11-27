"""Prepare and verify a portable, installed-MATLAB Figure Spec handoff."""

import argparse
import json
import re
import shutil
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from .figure_atlas import _label, _plot, inspect_figure
from .io import digest, inventory, read, write


_SCRIPT = Path(__file__).with_name("rde_render_figure.m")
_COLORS = ("#0072B2", "#D55E00", "#009E73", "#A64681", "#E69F00", "#4A4A4A")
_LENGTH = re.compile(r"^([0-9.]+)(mm|cm|in|pt)$")


def _request(spec, data):
    result = {"width_mm": spec["width_mm"], "height_mm": spec["height_mm"],
              "font": spec.get("font", "DejaVu Sans"), "font_pt": spec.get("font_pt", 8),
              "line_pt": spec.get("line_pt", 1), "marker_pt": spec.get("marker_pt", 3.5),
              "columns": spec.get("columns", min(2, len(spec["panels"]))), "panels": []}
    for index, panel in enumerate(spec["panels"], 1):
        kind = panel["kind"]
        if kind not in {"line", "scatter"}:
            raise ValueError("MATLAB handoff supports line and scatter panels")
        series = []
        for item, default in zip(panel["series"], _COLORS):
            color = item.get("color", default)
            line = item.get("line_style", "-")
            if not re.fullmatch(r"#[a-fA-F0-9]{6}", color) or line not in {"-", "--", ":", "-."}:
                raise ValueError("MATLAB handoff supports RGB hex colors and standard line styles")
            marker = item.get("marker", "o")
            values = data[item["data"]]
            series.append({"id": item["data"], "label": item["label"], "color": color,
                           "line_style": line, "marker": "d" if marker == "D" else marker,
                           "x": values["x"], "y": values["y"]})
        title = panel.get("title", "")
        if len(spec["panels"]) > 1:
            title = f"({chr(96 + index)})" + (f"  {title}" if title else "")
        axes = {}
        for direction in ("x", "y"):
            axis = panel[direction]
            axes[direction] = {"label": _label(axis), "scale": axis.get("scale", "linear"),
                               "limits": axis.get("limits", []), "ticks": axis.get("ticks", []),
                               "digits": axis.get("digits", 0), "scientific": axis.get("scientific", False)}
        result["panels"].append({"id": panel["id"], "kind": kind, "title": title, "axes": axes,
                                 "series": series, "grid": panel.get("grid", False),
                                 "legend": panel.get("legend", len(series) > 1)})
    return result


def prepare_matlab_figure(spec, data, output):
    """Validate the shared Figure Spec and stage only reproducible inputs."""
    _plot(spec, data)
    request = _request(spec, data)
    target = Path(output).resolve()
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".rde-matlab-figure-") as folder:
        stage = Path(folder) / "handoff"
        stage.mkdir()
        write(stage / "figure.json", {"schema_version": 1, "spec": spec, "data": data})
        write(stage / "matlab-request.json", request)
        shutil.copyfile(_SCRIPT, stage / _SCRIPT.name)
        stage.rename(target)
    return target


def _list(value):
    return value if isinstance(value, list) else [value]


def _max_delta(actual, expected):
    actual = _list(actual)
    expected = _list(expected)
    if len(actual) != len(expected):
        raise ValueError("Reopened MATLAB data length differs from Figure Spec")
    return max((abs(left - right) for left, right in zip(actual, expected, strict=True)), default=0)


def _native_artists(root, request):
    native = read(root / "native-readback.json")
    if native.get("native_fig_reopened") is not True:
        raise ValueError("Expected an independently reopened native FIG")
    panels = _list(native["panels"])
    if len(panels) != len(request["panels"]):
        raise ValueError("Native panel count differs from Figure Spec")
    largest_delta = 0
    for panel, expected in zip(panels, request["panels"], strict=True):
        if panel["id"] != expected["id"]:
            raise ValueError("Native panel identity differs from Figure Spec")
        for direction, axis in expected["axes"].items():
            actual = panel["axes"][direction]
            if actual["label"] != axis["label"] or actual["scale"] != axis["scale"]:
                raise ValueError("Native axes label, unit or scale differs from Figure Spec")
            if axis["limits"] and _max_delta(actual["limits"], axis["limits"]) > 1e-12:
                raise ValueError("Native axis limits differ from Figure Spec")
            if axis["ticks"] and _max_delta(actual["ticks"], axis["ticks"]) > 1e-12:
                raise ValueError("Native axis ticks differ from Figure Spec")
        observed_series = _list(panel["series"])
        if len(observed_series) != len(expected["series"]):
            raise ValueError("Native series count differs from Figure Spec")
        for observed, series in zip(observed_series, expected["series"], strict=True):
            if observed["id"] != series["id"] or observed["label"] != series["label"]:
                raise ValueError("Native series identity or label differs from Figure Spec")
            for coordinate in ("x", "y"):
                delta = _max_delta(observed[coordinate], series[coordinate])
                if delta > 1e-12 * max(1, *map(abs, series[coordinate])):
                    raise ValueError("Native coordinates differ from Figure Spec")
                largest_delta = max(delta, largest_delta)
    return native, largest_delta


def _formats(root, expected):
    svg = ElementTree.parse(root / "figure.svg").getroot()
    canvas = []
    for axis in ("width", "height"):
        match = _LENGTH.fullmatch(svg.attrib[axis])
        if match is None:
            raise ValueError("Native SVG did not report physical units")
        value, unit = match.groups()
        canvas.append(float(value) * {"mm": 1, "cm": 10, "in": 25.4, "pt": 25.4 / 72}[unit])
    pdf = inspect_figure(root / "figure.pdf")
    if pdf["page_count"] != 1:
        raise ValueError("Native figure PDF must have one page")
    requested = [expected["width_mm"], expected["height_mm"]]
    pdf_canvas = [pdf["pages"][0]["width_mm"], pdf["pages"][0]["height_mm"]]
    if any(not isclose(value, target, abs_tol=0.6)
           for found in (canvas, pdf_canvas) for value, target in zip(found, requested, strict=True)):
        raise ValueError("Native export canvas differs from Figure Spec by more than 0.6 mm")
    if not (root / "figure.fig").stat().st_size:
        raise ValueError("Native FIG is empty")
    return {"svg_canvas_mm": canvas, "pdf": pdf}


def _readback(root):
    figure = read(root / "figure.json")
    curves = _request(figure["spec"], figure["data"])
    if curves != read(root / "matlab-request.json"):
        raise ValueError("MATLAB handoff inputs differ from the declared Figure Spec")
    engine, max_error = _native_artists(root, curves)
    return {
        "schema_version": 1, "backend": {"name": "MATLAB", "version": engine["matlab"]},
        "data_binding": {"declared_source": figure["spec"]["data_source"],
                         "spec_and_data_sha256": digest(root / "figure.json")},
        "native_artist_readback": engine, "max_coordinate_absolute_error": max_error,
        "artifact_readback": _formats(root, curves),
        "files": inventory(root, excluded=("manifest.json",)),
        "scope": "Reopened MATLAB FIG binds original x/y data and axis readback. SVG and PDF are inspected as exports.",
    }


def collect_matlab_figure(output):
    """Bind the completed native handoff to its input and exported receipts."""
    root = Path(output).resolve(strict=True)
    if (root / "manifest.json").exists():
        raise FileExistsError(root / "manifest.json")
    receipt = _readback(root)
    write(root / "manifest.json", receipt)
    return receipt


def verify_matlab_figure(output):
    """Verify the stored source, reopen receipt and export bytes without executing a FIG."""
    root = Path(output).resolve(strict=True)
    receipt = read(root / "manifest.json")
    if _readback(root) != receipt:
        raise ValueError("Reopened MATLAB handoff differs from its recorded exports")
    return receipt


def _main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("operation", choices=("prepare", "collect", "verify"))
    cli.add_argument("output", type=Path)
    cli.add_argument("--input", type=Path)
    args = cli.parse_args()
    if args.operation == "prepare":
        if args.input is None:
            cli.error("prepare requires --input with spec and data")
        dataset = read(args.input)
        print(str(prepare_matlab_figure(dataset["spec"], dataset["data"], args.output)))
    elif args.operation == "collect":
        print(json.dumps(collect_matlab_figure(args.output), ensure_ascii=True))
    else:
        print(json.dumps(verify_matlab_figure(args.output), ensure_ascii=True))


if __name__ == "__main__":
    _main()
