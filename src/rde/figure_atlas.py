"""Data-bound scientific figures and independent artifact readback."""

from collections import Counter
from math import isclose, isfinite
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from .io import digest, inventory, read, valid_id, write

_PT_IN = 72
_MM_IN = 25.4
_TABLE = {"line", "scatter", "errorbar", "bar", "distribution"}
_FIELD = {"heatmap", "contour", "vector", "streamline"}
SVG = "{http://www.w3.org/2000/svg}"
SOURCES = {
    "scientific_colour": "https://doi.org/10.1038/s41467-020-19160-7",
    "vector_export": "https://matplotlib.org/stable/users/explain/artists/artist_intro.html",
    "pdf_vector_region": "https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html",
    "example_publisher_requirements": "https://journals.plos.org/plosone/s/figures",
}


def _number(value, low, high, label):
    if type(value) not in (int, float) or not low <= value <= high or not isfinite(value):
        raise ValueError(f"{label}: expected a finite number from {low} to {high}")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 1500:
        raise ValueError(f"{label}: expected a nonempty text value up to 1500 characters")
    return value.strip()


def _keys(value, allowed, label):
    if not isinstance(value, dict) or set(value) - allowed:
        raise ValueError(f"{label}: unsupported fields")


def _limits(limits, label):
    if limits is None:
        return None
    if not isinstance(limits, list) or len(limits) != 2:
        raise ValueError(f"{label}: supply two ordered finite limits")
    low, high = (_number(entry, -1e100, 1e100, label) for entry in limits)
    if low >= high:
        raise ValueError(f"{label}: limits must be strictly increasing")
    return low, high


def _label(options):
    quantity = _text(options.get("quantity"), "axis quantity")
    unit = _text(options.get("unit"), "axis unit; use 1 for dimensionless quantities")
    return quantity if unit == "1" else f"{quantity} [{unit}]"


def _axis(axis, model, plotting, *, name):
    _keys(model, {"quantity", "unit", "scale", "limits", "ticks", "digits", "scientific"}, f"{name} axis")
    scale = model.get("scale", "linear")
    if scale not in {"linear", "log"}:
        raise ValueError(f"{name}: scale must be linear or log")
    label = _label(model)
    limits = _limits(model.get("limits"), label)
    ticks = model.get("ticks")
    if ticks is not None:
        if not isinstance(ticks, list) or not 1 <= len(ticks) <= 30:
            raise ValueError(f"{label}: provide 1 to 30 explicit ticks")
        ticks = [_number(entry, -1e100, 1e100, label) for entry in ticks]
        if any(a >= b for a, b in zip(ticks, ticks[1:])):
            raise ValueError(f"{label}: ticks must be strictly increasing")
    if scale == "log" and ((limits and limits[0] <= 0) or (ticks and ticks[0] <= 0)):
        raise ValueError(f"{label}: log ticks and limits must be positive")
    if limits and ticks and (ticks[0] < limits[0] or ticks[-1] > limits[1]):
        raise ValueError(f"{label}: a tick is outside the explicit limits")
    digits = model.get("digits")
    if digits is not None and (type(digits) is not int or not 1 <= digits <= 12):
        raise ValueError(f"{label}: expected one to twelve significant digits")
    scientific = model.get("scientific", False)
    if type(scientific) is not bool:
        raise ValueError(f"{label}: scientific must be a boolean")
    getattr(plotting, f"set_{name}scale")(scale)
    axis.set_label_text(label)
    if ticks is not None:
        axis.set_ticks(ticks)
    if limits is not None:
        getattr(plotting, f"set_{name}lim")(limits)
    if digits is not None or scientific:
        from matplotlib.ticker import FuncFormatter, NullFormatter
        precision = digits or 4
        formatter = f".{precision - 1}e" if scientific else f".{precision}g"
        axis.set_major_formatter(FuncFormatter(lambda value, _: format(value, formatter)))
        axis.set_minor_formatter(NullFormatter())


def _array(value, dims, name):
    import numpy as np

    if not isinstance(value, list):
        raise ValueError(f"{name}: supply a list of real numbers")
    try:
        array = np.asarray(value)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name}: expected numeric rectangular data") from exc
    if (array.ndim != dims or not 1 <= array.size <= 300_000
            or array.dtype.kind not in "iuf" or not np.isfinite(array).all()
            or np.abs(array.astype(float)).max() > 1e100):
        raise ValueError(f"{name}: expected a nonempty finite {dims}-dimensional numerical array")
    return array.astype(float)


def _series(ax, kind, item, values, defaults, axes):
    import numpy as np

    _keys(item, {"data", "label", "color", "marker", "line_style", "bins"}, "figure series")
    expected = {"x"} if kind == "distribution" else {"x", "y"}
    if kind == "errorbar":
        expected |= {"yerr"}
    if not isinstance(values, dict) or set(values) != expected:
        raise ValueError(f"{kind} data must contain {', '.join(sorted(expected))}")
    label = _text(item.get("label"), "series label")
    color = item.get("color", defaults["color"])
    x = _array(values["x"], 1, "x")
    y = _array(values["y"], 1, "y") if "y" in values else None
    if y is not None and x.shape != y.shape:
        raise ValueError("Series x and y lengths differ")
    if axes["x"].get("scale") == "log" and (x <= 0).any():
        raise ValueError("Nonpositive x observation on a logarithmic axis")
    if y is not None and axes["y"].get("scale") == "log" and (y <= 0).any():
        raise ValueError("Nonpositive y observation on a logarithmic axis")
    width = defaults["line_pt"]
    marker = item.get("marker", "o")
    if marker not in {"o", "s", "^", "v", "+", "x", "D", "."}:
        raise ValueError("Unsupported marker shape")
    gid = valid_id(item["data"])
    if kind == "line":
        render, = ax.plot(x, y, color=color, label=label,
                          marker=marker, markersize=defaults["marker_pt"], linewidth=width,
                          linestyle=item.get("line_style", "-"))
        np.testing.assert_array_equal(render.get_xdata(), x)
        np.testing.assert_array_equal(render.get_ydata(), y)
    elif kind == "scatter":
        render = ax.scatter(x, y, color=color, label=label, marker=marker, s=defaults["marker_pt"] ** 2)
        np.testing.assert_array_equal(render.get_offsets(), np.column_stack((x, y)))
    elif kind == "errorbar":
        raw = values["yerr"]
        if not isinstance(raw, list):
            raise ValueError("Uncertainty data must be an array")
        err = _array(raw, 2 if raw and isinstance(raw[0], list) else 1, "yerr")
        if err.shape not in (y.shape, (2, len(y))) or (err < 0).any():
            raise ValueError("Expected finite nonnegative symmetric y error or two asymmetric arrays")
        lower = err if err.ndim == 1 else err[0]
        if axes["y"].get("scale") == "log" and ((y - lower) <= 0).any():
            raise ValueError("An uncertainty bound crosses zero on a logarithmic axis")
        collection = ax.errorbar(x, y, yerr=err, color=color, label=label, fmt=marker,
                                 markersize=defaults["marker_pt"], linewidth=width, capsize=2.0)
        render, _, intervals = collection.lines
        np.testing.assert_array_equal(render.get_xdata(), x)
        np.testing.assert_array_equal(render.get_ydata(), y)
        upper = err if err.ndim == 1 else err[1]
        observed = np.asarray(intervals[0].get_segments())
        np.testing.assert_allclose(observed[:, 0, 1], y - lower)
        np.testing.assert_allclose(observed[:, 1, 1], y + upper)
        intervals[0].set_gid(f"uncertainty-{gid}")
    elif kind == "bar":
        rectangles = ax.bar(x, y, color=color, label=label)
        np.testing.assert_array_equal([bar.get_height() for bar in rectangles], y)
        render = rectangles[0]
    else:
        bins = item.get("bins", 10)
        if type(bins) is not int or not 2 <= bins <= 100:
            raise ValueError("Distribution bins must be an integer between 2 and 100")
        counts, edges, rectangles = ax.hist(x, bins=bins, color=color, label=label)
        if counts.sum() != len(x):
            raise ValueError("Histogram loses samples")
        np.testing.assert_allclose([bar.get_height() for bar in rectangles], counts)
        render = rectangles[0]
    return render, {"data": gid, "label": label, "observations": len(x),
                    "binds": sorted(expected), "artist": type(render).__name__,
                    "color": color, "marker": marker if kind in {"line", "scatter", "errorbar"} else None,
                    "line_pt": float(render.get_linewidth()) if hasattr(render, "get_linewidth")
                    and kind in {"line", "errorbar"} else None}


def _field(fig, ax, kind, item, values, model):
    import numpy as np

    _keys(item, {"data", "label"}, "figure field")
    if not isinstance(values, dict) or set(values) != ({"x", "y", "u", "v"} if kind in {"vector", "streamline"}
                                                     else {"x", "y", "z"}):
        raise ValueError(f"{kind}: expected x,y with two vector components u,v or scalar z")
    x = _array(values["x"], 1, "x")
    y = _array(values["y"], 1, "y")
    if len(x) < 2 or len(y) < 2 or (np.diff(x) <= 0).any() or (np.diff(y) <= 0).any():
        raise ValueError("Field coordinates must be strictly increasing with at least two cells per axis")
    if (model["x"].get("scale") == "log" and x[0] <= 0) or (model["y"].get("scale") == "log" and y[0] <= 0):
        raise ValueError("Field coordinates on logarithmic axes must be positive")
    shape = (len(y), len(x))
    label = _text(item.get("label"), "field label")
    gid = valid_id(item["data"])
    observed = {"data": gid, "label": label, "observations": len(x) * len(y), "grid_shape": list(shape),
                "binds": sorted(values)}
    colorbar = model.get("colorbar")
    if kind in {"vector", "streamline"}:
        u, v = (_array(values[coordinate], 2, coordinate) for coordinate in ("u", "v"))
        if u.shape != shape or v.shape != shape:
            raise ValueError("Vector component grids must have y-by-x shape")
        if kind == "vector":
            render = ax.quiver(x, y, u, v, angles="xy", scale_units="xy", pivot="mid")
            np.testing.assert_array_equal(render.U, u.ravel())
            np.testing.assert_array_equal(render.V, v.ravel())
        else:
            if not np.allclose(np.diff(x), np.diff(x)[0]) or not np.allclose(np.diff(y), np.diff(y)[0]):
                raise ValueError("Streamlines require uniform spacing along each axis")
            streams = ax.streamplot(x, y, u, v)
            render = streams.lines
            observed["stream_segments"] = len(render.get_segments())
        if colorbar is not None:
            raise ValueError("A colorbar requires a scalar field")
    else:
        z = _array(values["z"], 2, "z")
        if z.shape != shape:
            raise ValueError("Scalar grid must have y-by-x shape")
        if colorbar is None:
            raise ValueError("A scalar field requires a quantity and unit for the colorbar")
        _keys(colorbar, {"quantity", "unit", "limits", "palette"}, "figure colorbar")
        palette = _text(colorbar.get("palette", "viridis"), "palette")
        domain = _limits(colorbar.get("limits"), "colorbar")
        limits = dict(zip(("vmin", "vmax"), domain or (None, None), strict=True))
        if kind == "heatmap":
            render = ax.pcolormesh(x, y, z, cmap=palette, shading="nearest", **limits)
            np.testing.assert_array_equal(render.get_array(), z)
        else:
            levels = model.get("levels", 8)
            if type(levels) is not int or not 3 <= levels <= 30:
                raise ValueError("Report 3 to 30 contour levels")
            if (z.max() == z.min()):
                raise ValueError("Contours require a varying scalar field")
            render = ax.contourf(x, y, z, levels=levels, cmap=palette, **limits)
            observed["contour_levels"] = render.levels.tolist()
        bar = fig.colorbar(render, ax=ax)
        bar.set_label(_label(colorbar))
        observed["colorbar"] = {"label": bar.ax.yaxis.label.get_text(),
                                "limits": list(map(float, render.get_clim())),
                                "palette": render.get_cmap().name}
    return render, observed | {"artist": type(render).__name__}


def _plot(spec, data):
    try:
        import matplotlib
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as exc:
        raise ValueError("Install this RDE distribution with the science extra to render figures") from exc

    _keys(spec, {"id", "width_mm", "height_mm", "dpi", "font", "font_pt", "line_pt", "marker_pt",
                 "caption", "data_source", "columns", "panels"}, "figure")
    valid_id(spec["id"])
    _text(spec.get("caption"), "figure caption")
    source = spec.get("data_source")
    _keys(source, {"id", "kind", "url", "sha256"}, "figure data source")
    valid_id(source["id"])
    if source.get("kind") not in {"observed", "computed", "schematic"}:
        raise ValueError("Data origin must be observed, computed or schematic")
    if "url" in source and (not isinstance(source["url"], str) or not source["url"].startswith("https://")):
        raise ValueError("Figure data source URL must be HTTPS")
    if "sha256" in source and not re.fullmatch(r"[a-f0-9]{64}", source["sha256"]):
        raise ValueError("Figure data source digest must be lowercase SHA-256")
    width = _number(spec.get("width_mm"), 35, 300, "figure width in mm")
    height = _number(spec.get("height_mm"), 25, 300, "figure height in mm")
    dpi = _number(spec.get("dpi", 300), 100, 600, "raster DPI")
    font = _text(spec.get("font", "DejaVu Sans"), "figure font")
    font_pt = _number(spec.get("font_pt", 8), 5, 24, "font size in pt")
    line = _number(spec.get("line_pt", 1), 0.25, 5, "line width in pt")
    marker = _number(spec.get("marker_pt", 3.5), 1, 15, "marker size in pt")
    panels = spec.get("panels")
    if not isinstance(panels, list) or not 1 <= len(panels) <= 9 or not isinstance(data, dict):
        raise ValueError("Supply one to nine panels, with data keyed by series ID")
    columns = spec.get("columns", min(2, len(panels)))
    if type(columns) is not int or not 1 <= columns <= min(3, len(panels)):
        raise ValueError("Unsupported number of figure columns")
    rows = (len(panels) + columns - 1) // columns
    colors = ("#0072B2", "#D55E00", "#009E73", "#A64681", "#E69F00", "#4A4A4A")
    fig = Figure(figsize=(width / _MM_IN, height / _MM_IN), layout="constrained")
    FigureCanvasAgg(fig)
    observations = []
    panel_ids, used = set(), set()
    for index, panel in enumerate(panels, 1):
        _keys(panel, {"id", "kind", "x", "y", "series", "title", "legend", "grid", "colorbar", "levels"}, "figure panel")
        name, kind = valid_id(panel["id"]), panel["kind"]
        if name in panel_ids or kind not in _TABLE | _FIELD:
            raise ValueError(f"{name}: duplicate panel ID or unsupported figure kind")
        panel_ids.add(name)
        ax = fig.add_subplot(rows, columns, index)
        ax.set_gid(f"panel-{name}")
        for axis_name in ("x", "y"):
            _axis(getattr(ax, f"{axis_name}axis"), panel[axis_name], ax, name=axis_name)
        series = panel.get("series")
        if not isinstance(series, list) or not 1 <= len(series) <= (1 if kind in _FIELD else len(colors)):
            raise ValueError(f"{name}: unsupported number of series")
        if (kind in _TABLE and ({"colorbar", "levels"} & panel.keys())
                or kind != "contour" and "levels" in panel):
            raise ValueError(f"{name}: options are incompatible with the figure kind")
        aligned = []
        series_ids = set()
        for item, color in zip(series, colors):
            series_id = valid_id(item["data"])
            if series_id not in data or series_id in series_ids:
                raise ValueError(f"{name}: missing or repeated data item {series_id}")
            series_ids.add(series_id)
            used.add(series_id)
            if kind in _FIELD:
                artist, observed = _field(fig, ax, kind, item, data[series_id], panel)
            else:
                defaults = {"line_pt": line, "marker_pt": marker, "color": color}
                artist, observed = _series(ax, kind, item, data[series_id], defaults, panel)
            artist.set_gid(f"series-{name}-{series_id}")
            aligned.append(observed)
        title = _text(panel["title"], "panel title") if "title" in panel else ""
        if len(panels) > 1:
            title = f"({chr(96 + index)})" + (f"  {title}" if title else "")
        if title:
            ax.set_title(title, loc="left", fontsize=font_pt + 1)
        grid = panel.get("grid", False)
        legend = panel.get("legend", len(series) > 1)
        if type(grid) is not bool or type(legend) is not bool:
            raise ValueError("Figure grid and legend must be booleans")
        if grid:
            ax.grid(color="#D4DBDE", linewidth=0.45, alpha=0.75)
        if legend:
            if kind in _FIELD:
                raise ValueError("Use the colorbar or figure caption for a field legend")
            ax.legend(loc="best", frameon=False)
        ax.spines[["right", "top"]].set_visible(False)
        observations.append((name, kind, ax, title, aligned))
    if set(data) != used:
        raise ValueError("Figure data includes unbound series")
    return matplotlib, fig, observations, {"font.family": font, "font.size": font_pt, "text.usetex": False,
                                          "svg.fonttype": "none", "svg.hashsalt": spec["id"],
                                          "pdf.fonttype": 42}, dpi


def _read_artists(figure, observations):
    figure.canvas.draw()
    readback = []
    for name, kind, ax, title, aligned in observations:
        axes = {}
        for direction in ("x", "y"):
            axis = getattr(ax, f"{direction}axis")
            limits = list(map(float, getattr(ax, f"get_{direction}lim")()))
            tick_values = axis.get_majorticklocs()
            axes[direction] = {"label": axis.label.get_text(), "scale": axis.get_scale(),
                               "limits": limits, "font_pt": axis.label.get_fontsize(),
                               "ticks": [{"value": float(val), "label": label.get_text()}
                                         for val, label in zip(tick_values, axis.get_ticklabels())
                                         if limits[0] <= val <= limits[1]],
                               "font": axis.label.get_fontfamily()}
        legend = ax.get_legend()
        readback.append({"id": name, "kind": kind, "title": title, "axes": axes,
                         "series": aligned, "legend": [item.get_text() for item in legend.get_texts()] if legend else []})
    return readback


def _svg_dimension(value):
    if not value or not re.fullmatch(r"[0-9.]+pt", value):
        raise ValueError("Report SVG canvas width and height in points")
    return float(value[:-2]) * _MM_IN / _PT_IN


def inspect_figure(path):
    """Read SVG vectors/text, PDF page sizes, or PNG dimensions from the output bytes."""
    path = Path(path)
    extension = path.suffix.lower()
    if extension == ".svg":
        with path.open("rb") as stream:
            prefix = stream.read(4096).upper()
            if b"<!ENTITY" in prefix and b"<!DOCTYPE" in prefix:
                raise ValueError("SVG entities are unsupported")
        root = ET.parse(path).getroot()
        texts = ["".join(item.itertext()).strip() for item in root.iter(f"{SVG}text")]
        nodes = Counter(item.tag.rsplit("}", 1)[-1] for item in root.iter())
        ids = [item.get("id") for item in root.iter() if item.get("id")]
        styles = Counter()
        for item in root.iter(f"{SVG}text"):
            style = item.get("style")
            if style:
                styles[style] += 1
        widths = Counter()
        for item in root.iter(f"{SVG}path"):
            match = re.search(r"stroke-width:\s*([0-9.+eE-]+)", item.get("style", ""))
            if match:
                widths[match[1]] += 1
        dimensions = [_svg_dimension(root.get(key)) for key in ("width", "height")]
        return {"format": "svg", "width_mm": dimensions[0], "height_mm": dimensions[1],
                "aspect_ratio": dimensions[0] / dimensions[1], "texts": texts, "node_counts": dict(nodes),
                "style_counts": dict(styles), "stroke_widths_pt": dict(widths),
                "series_ids": sorted(key for key in ids if key.startswith("series-")),
                "panel_ids": sorted(key for key in ids if key.startswith("panel-"))}
    if extension == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("Install this RDE distribution with the atlas extra for PDF figure readback") from exc
        pages = PdfReader(path).pages
        return {"format": "pdf", "page_count": len(pages),
                "pages": [{"width_mm": float(page.mediabox.width) * _MM_IN / _PT_IN,
                           "height_mm": float(page.mediabox.height) * _MM_IN / _PT_IN,
                           "text": " ".join(page.extract_text().split())} for page in pages]}
    if extension == ".png":
        from PIL import Image
        with Image.open(path) as image:
            png = {"format": "png", "pixel_dimensions": list(image.size),
                   "dpi": list(image.info.get("dpi", ())), "mode": image.mode}
            image.verify()
        return png
    raise ValueError("Figure readback accepts SVG, PDF or PNG")


def _open_formats(root, spec, artists):
    svg = inspect_figure(root / "figure.svg")
    pdf = inspect_figure(root / "figure.pdf")
    png = inspect_figure(root / "figure.png")
    if pdf["page_count"] != 1:
        raise ValueError("Scientific figure PDF must contain one page")
    for key in ("width_mm", "height_mm"):
        if not all(isclose(frame[key], spec[key], abs_tol=0.01)
                   for frame in (svg, pdf["pages"][0])):
            raise ValueError(f"Figure failed physical {key} readback")
    dpi = spec.get("dpi", 300)
    expected_pixels = [spec[dimension] * dpi / _MM_IN for dimension in ("width_mm", "height_mm")]
    if any(abs(pixels - expected) > 1 for pixels, expected in
           zip(png["pixel_dimensions"], expected_pixels, strict=True)):
        raise ValueError("Raster figure dimensions differ from its physical canvas and DPI")
    for panel in artists:
        token = f"panel-{panel['id']}"
        if token not in svg["panel_ids"]:
            raise ValueError(f"Rendered SVG missing panel {token}")
        required = [axis["label"] for axis in panel["axes"].values()]
        required += panel["legend"]
        if panel["title"]:
            required.append(panel["title"])
        required.extend(series["colorbar"]["label"] for series in panel["series"] if "colorbar" in series)
        normalize = lambda value: " ".join(value.split())
        svg_text = {normalize(value) for value in svg["texts"]}
        for label in required:
            if normalize(label) not in svg_text:
                raise ValueError(f"Rendered SVG missing label {label!r}")
        expected_series = {f"series-{panel['id']}-{series['data']}" for series in panel["series"]}
        if expected_series - set(svg["series_ids"]):
            raise ValueError(f"Rendered SVG missing series for {token}")
    return {"svg": svg, "pdf": pdf, "png": png}


def render_figure(spec, data, output):
    """Generate an editable SVG and PDF/PNG from one versioned, typed figure record."""
    root = Path(output).resolve()
    if root.exists():
        raise FileExistsError(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    try:
        import matplotlib
    except ImportError as exc:
        raise ValueError("Install this RDE distribution with the science extra to render figures") from exc
    if not isinstance(spec, dict):
        raise ValueError("Provide a figure specification object")

    with matplotlib.rc_context({"font.family": spec.get("font", "DejaVu Sans"),
                                "font.size": spec.get("font_pt", 8), "text.usetex": False}):
        backend, fig, panels, settings, dpi = _plot(spec, data)
        with backend.rc_context(settings), TemporaryDirectory(dir=root.parent, prefix=".rde-figure-") as folder:
            stage = Path(folder) / "figure"
            stage.mkdir()
            payload = {"schema_version": 1, "spec": spec, "data": data}
            write(stage / "figure.json", payload)
            artist_readback = _read_artists(fig, panels)
            fig.savefig(stage / "figure.svg", metadata={"Date": None, "Title": spec["id"], "Description": spec["caption"]})
            fig.savefig(stage / "figure.pdf", metadata={"CreationDate": None, "Title": spec["id"], "Subject": spec["caption"]})
            fig.savefig(stage / "figure.png", dpi=dpi, metadata={"Title": spec["id"], "Description": spec["caption"]})
            artifacts = _open_formats(stage, spec, artist_readback)
            receipt = {"schema_version": 1, "backend": {"name": "Matplotlib", "version": backend.__version__},
                       "data_binding": {"declared_source": spec["data_source"],
                                        "spec_and_data_sha256": digest(stage / "figure.json")},
                       "artist_readback": artist_readback, "artifact_readback": artifacts,
                       "sources": SOURCES, "files": inventory(stage),
                       "scope": "Input arrays and live artists are cross-checked; exported files disclose size, labels and vector evidence. PDF/PNG provide no recovery of the original numeric arrays."}
            write(stage / "manifest.json", receipt)
            stage.rename(root)
    return receipt


def verify_figure(output):
    """Read all exports and verify their dataset, file identities and physical size."""
    root = Path(output).resolve(strict=True)
    receipt = read(root / "manifest.json")
    if receipt.get("schema_version") != 1 or receipt["files"] != inventory(root, excluded=("manifest.json",)):
        raise ValueError("Figure files differ from their manifest")
    payload = read(root / "figure.json")
    if _open_formats(root, payload["spec"], receipt["artist_readback"]) != receipt["artifact_readback"]:
        raise ValueError("Reopened figure differs from its recorded exports")
    return receipt


def inspect_pdf_region(path, *, page, bounds_pt):
    """Measure a user-located figure region in top-left-origin PDF point coordinates."""
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError("Install PyMuPDF separately to measure source PDF drawing regions") from exc
    if (type(page) is not int or not isinstance(bounds_pt, list) or len(bounds_pt) != 4
            or any(type(v) not in (int, float) or not isfinite(v) for v in bounds_pt)):
        raise ValueError("Provide a 1-based page and four finite PDF point coordinates")
    with pymupdf.open(path) as doc:
        if not 1 <= page <= len(doc):
            raise ValueError("Page is outside the PDF")
        source = doc[page - 1]
        selected = pymupdf.Rect(bounds_pt)
        if source.rotation or selected.is_empty or not source.rect.contains(selected):
            raise ValueError("Region must be inside an unrotated PDF page")
        page_text = source.get_text("dict", clip=selected, flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)
        spans = [span for block in page_text["blocks"] if block["type"] == 0
                 for line in block["lines"] for span in line["spans"] if span.get("text", "").strip()]
        paths = [shape for shape in source.get_drawings() if selected.contains(shape["rect"])]
        images = [{"bounds_pt": image["bbox"], "pixel_dimensions": [image["width"], image["height"]]}
                  for image in source.get_image_info()
                  if selected.contains(pymupdf.Rect(image["bbox"]))]
        widths = Counter(str(round(shape["width"], 4)) for shape in paths if shape.get("width") is not None)
        colors = Counter(str(tuple(round(value, 4) for value in shape[key])) for shape in paths
                         for key in ("color", "fill") if shape.get(key))
        return {"schema_version": 1, "source_sha256": digest(path), "page": page, "bounds_pt": bounds_pt,
                "width_mm": selected.width * _MM_IN / _PT_IN, "height_mm": selected.height * _MM_IN / _PT_IN,
                "text_spans": len(spans), "fonts": dict(Counter(span["font"] for span in spans)),
                "font_sizes_pt": dict(Counter(str(round(span["size"], 4)) for span in spans)),
                "vector_paths": len(paths), "stroke_widths_pt": dict(widths), "colors": dict(colors),
                "raster_placements": images,
                "scope": "User-selected region. Fully contained PDF vector paths and clipped text spans; no inferred data, axes, legends or font sizes for raster content."}
