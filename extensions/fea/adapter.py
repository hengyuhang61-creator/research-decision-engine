"""Reimport a qualified STEP box and run a 3D cantilever elasticity solve."""

import csv
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys

from build123d import import_step
import numpy as np
from skfem import Basis, ElementHex1, ElementVector, FacetBasis, LinearForm, MeshHex, asm, condense, solve
from skfem.models.elasticity import lame_parameters, linear_elasticity


def geometry_from_step(step_path, spec_path):
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if (spec.get("schema_version") != 1 or spec.get("units") != "mm"
            or spec.get("family") != "solid-axis-aligned-rectangular-cantilever"):
        raise ValueError("Geometry spec must identify the supported millimetre cantilever")
    with step_path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    if checksum != spec.get("step_sha256"):
        raise ValueError("STEP SHA-256 does not match geometry.json")
    solid = import_step(step_path)
    bounds = solid.bounding_box()
    ratios = np.array(tuple(bounds.size))
    expected = np.array([spec["dimensions_mm"][key] for key in ("length", "width", "height")], dtype=float)
    if (not solid.is_valid or len(solid.solids()) != 1 or len(solid.faces()) != 6
            or not np.isfinite(expected).all() or np.any(expected <= 0)
            or not np.allclose(tuple(bounds.min), [0, 0, 0], atol=1e-6, rtol=0)
            or not np.allclose(ratios, expected, atol=1e-6, rtol=1e-9)
            or not math.isclose(solid.volume, math.prod(ratios), rel_tol=1e-8)):
        raise ValueError("STEP solid failed the expected box topology, volume, origin or dimension checks")
    return ratios / 1000, checksum


def benchmark(dimensions, axial_cells, material, load_n):
    length, width, height = dimensions
    transverse_cells = axial_cells // 8
    grid = MeshHex.init_tensor(
        np.linspace(0, length, axial_cells + 1),
        np.linspace(0, width, transverse_cells + 1),
        np.linspace(0, height, transverse_cells + 1),
    ).with_boundaries({"clamp": lambda x: np.isclose(x[0], 0),
                       "tip": lambda x: np.isclose(x[0], length)})
    element = ElementVector(ElementHex1())
    basis = Basis(grid, element, intorder=3)
    tip = FacetBasis(grid, element, facets=grid.boundaries["tip"], intorder=3)
    traction_pa = -load_n / (width * height)

    @LinearForm
    def end_traction(test, _):
        return traction_pa * test[2]

    young_pa, poisson = material
    stiffness = asm(linear_elasticity(*lame_parameters(young_pa, poisson)), basis)
    loads = asm(end_traction, tip)
    fixed = basis.get_dofs("clamp").all()
    displacement = solve(*condense(stiffness, loads, D=fixed))
    residual = stiffness @ displacement - loads
    free = basis.complement_dofs(fixed)
    boundary_nodes = np.isclose(grid.p[0], 0)
    reaction = residual[basis.nodal_dofs][:, boundary_nodes]
    clamp_moment_y = np.cross(grid.p[:, boundary_nodes].T, reaction.T).sum(axis=0)[1]

    inertia = width * height**3 / 12
    reference_mm = 1000 * load_n * length**3 / (3 * young_pa * inertia)
    shear_g = young_pa / (2 * (1 + poisson))
    shear_mm = 1000 * load_n * length / ((5 / 6) * shear_g * width * height)
    tip_displacement_mm = 1000 * float(loads @ displacement) / load_n
    tip_center = np.array([[length], [width / 2], [height / 2]])
    center_vector = basis.probes(tip_center) @ displacement
    center_displacement_mm = -1000 * float(center_vector[2])
    metrics = {
        "hex_elements": grid.nelements, "degrees_of_freedom": basis.N,
        "tip_deflection_mm": tip_displacement_mm, "tip_center_z_mm": center_displacement_mm,
        "beam_theory_mm": reference_mm, "beam_with_shear_mm": reference_mm + shear_mm,
        "beam_rel_discrepancy": abs(tip_displacement_mm / reference_mm - 1),
        "vertical_force_rel_imbalance": abs(float(reaction[2].sum()) / load_n - 1),
        "clamp_moment_rel_imbalance": abs(clamp_moment_y / (load_n * length) + 1),
        "free_l2_rel_residual": float(np.linalg.norm(residual[free]) / np.linalg.norm(loads)),
    }
    displacement_mm = (1000 * displacement[basis.nodal_dofs]).T
    grid.save("displacement.vtu", point_data={"displacement_mm": displacement_mm})
    with Path("node-displacements.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["x_mm", "y_mm", "z_mm", "ux_mm", "uy_mm", "uz_mm"])
        for point, value in zip((1000 * grid.p).T, displacement_mm):
            writer.writerow([*point, *value])
    return {key: float(value) for key, value in metrics.items()}


def main(request_path):
    request = json.loads(Path(request_path).read_text(encoding="utf-8"))
    step = Path(request["inputs"]["geometry_step"])
    spec = Path(request["inputs"]["geometry_spec"])
    dimensions, checksum = geometry_from_step(step, spec)
    decisions = request["decisions"]
    axial_cells = decisions["axial_cells"]
    if type(axial_cells) is not int or axial_cells not in (16, 32, 64):
        raise ValueError("axial_cells must be 16, 32 or 64")
    load_n = float(decisions["force_n"])
    young_pa, poisson = float(decisions["young_gpa"]) * 1e9, float(decisions["poisson"])
    if (not all(math.isfinite(v) for v in (load_n, young_pa, poisson))
            or load_n <= 0 or young_pa <= 0 or not 0 <= poisson < 0.5):
        raise ValueError("Invalid load or elastic constants")
    metrics = benchmark(dimensions, axial_cells, (young_pa, poisson), load_n)
    balance = max(metrics[key] for key in ("vertical_force_rel_imbalance", "clamp_moment_rel_imbalance",
                                          "free_l2_rel_residual")) <= 1e-7
    Path("fe-inputs.json").write_text(json.dumps({
        "step_sha256": checksum, "dimensions_m": dimensions.tolist(), "force_n": load_n,
        "young_pa": young_pa, "poisson": poisson, "mesh_cells": [axial_cells, axial_cells // 8, axial_cells // 8],
        "formula": "Euler-Bernoulli tip bending: F*L^3/(3*E*I), I=b*h^3/12",
    }, indent=2) + "\n", encoding="utf-8")
    Path("result.json").write_text(json.dumps({
        "metrics": metrics,
        "scientific_status": "BOUNDED_BEAM_COMPARISON" if balance else "REACTION_OR_RESIDUAL_GATE_FAILED",
        "findings": ["STEP hash and independent OpenCASCADE reimport passed.",
                     "A uniform transverse end traction was solved on the three-dimensional solid.",
                     f"Force, moment and linear residual gate: {'pass' if balance else 'fail'}."],
        "limitations": ["Small-deformation isotropic elasticity with a perfectly clamped end.",
                        "The Euler–Bernoulli reference omits shear deformation and three-dimensional end effects.",
                        "This mesh generator supports the checked rectangular prism only."],
        "software": [{"name": "scikit-fem", "version": version("scikit-fem")},
                     {"name": "SciPy", "version": version("scipy")},
                     {"name": "build123d", "version": version("build123d")}],
        "validation": {"physical": "NO_LAB_VALIDATION",
                       "numerical": "EQUILIBRIUM_PASS" if balance else "EQUILIBRIUM_FAIL"},
        "evidence": {"tip_deflection_mm": ["displacement.vtu", "node-displacements.csv"],
                     "beam_theory_mm": ["fe-inputs.json"]},
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
