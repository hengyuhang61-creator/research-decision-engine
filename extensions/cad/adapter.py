"""Build, dimension and export an editable native CAD beam."""

import hashlib
from importlib.metadata import version
import json
from math import isclose, isfinite
from pathlib import Path
import shutil
import sys

from build123d import export_step

from model import beam


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def drawing(length, width, height):
    scale = min(500 / length, 68 / max(width, height))
    dx, dy, dz = (round(value * scale, 3) for value in (length, width, height))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 258" role="img" aria-labelledby="title">
<title id="title">Orthographic views of the STEP cantilever, with dimensions in millimetres</title>
<rect width="650" height="258" fill="#fff"/>
<g fill="#eaf3fa" stroke="#162a3e" stroke-width="1.4">
<rect x="72" y="52" width="{dx}" height="{dz}"/>
<rect x="72" y="159" width="{dx}" height="{dy}"/>
</g>
<g font-family="sans-serif" font-size="13" fill="#162a3e">
<text x="24" y="25" font-size="17" font-weight="bold">Cantilever geometry (mm)</text>
<text x="72" y="47">Front · x–z</text>
<text x="72" y="154">Plan · x–y</text>
<text x="{72 + dx + 8}" y="{57 + dz / 2}">H {height:g}</text>
<text x="{72 + dx + 8}" y="{164 + dy / 2}">W {width:g}</text>
<text x="{72 + dx / 2}" y="250" text-anchor="middle">L {length:g}</text>
</g>
<path d="M72 236H{72 + dx} M72 232V240 M{72 + dx} 232V240" stroke="#162a3e" fill="none"/>
</svg>
"""


def main(request_path):
    decisions = json.loads(Path(request_path).read_text(encoding="utf-8"))["decisions"]
    length, width, height = (float(decisions[key]) for key in ("length_mm", "width_mm", "height_mm"))
    if not all(isfinite(value) and value > 0 for value in (length, width, height)):
        raise ValueError("CAD dimensions must be positive and finite")
    solid = beam(length, width, height)
    measured = solid.bounding_box().size
    count, faces = len(solid.solids()), len(solid.faces())
    volume_error = abs(solid.volume / (length * width * height) - 1)
    if (not solid.is_valid or count != 1 or faces != 6 or volume_error > 1e-9
            or not all(isclose(a, b, rel_tol=1e-9) for a, b in zip(measured, (length, width, height)))):
        raise ValueError("CAD solid failed its dimensional or topological gate")
    step = Path("model.step")
    if not export_step(solid, step):
        raise RuntimeError("STEP export failed")
    step_sha256 = hashlib.sha256(step.read_bytes()).hexdigest()
    write_json("geometry.json", {
        "schema_version": 1,
        "family": "solid-axis-aligned-rectangular-cantilever",
        "units": "mm",
        "dimensions_mm": {"length": measured.X, "width": measured.Y, "height": measured.Z},
        "step_sha256": step_sha256,
    })
    shutil.copyfile(Path(__file__).with_name("model.py"), "model.py")
    Path("drawing.svg").write_text(drawing(measured.X, measured.Y, measured.Z), encoding="utf-8")
    write_json("result.json", {
        "metrics": {
            "solid_count": count, "face_count": faces, "length_mm": measured.X, "width_mm": measured.Y,
            "height_mm": measured.Z, "volume_mm3": solid.volume, "volume_rel_error": volume_error,
        },
        "scientific_status": "CAD_GEOMETRY_CHECKS_PASSED",
        "findings": ["The OpenCASCADE solid passed its topology, measured-size and volume checks."],
        "limitations": ["The supported geometry is a single axis-aligned rectangular solid."],
        "software": [{"name": "build123d", "version": version("build123d")},
                     {"name": "OpenCASCADE Python binding", "version": version("cadquery-ocp-novtk")}],
        "evidence": {"solid_count": ["model.step"], "volume_mm3": ["geometry.json", "drawing.svg"]},
    })


if __name__ == "__main__":
    main(sys.argv[1])
