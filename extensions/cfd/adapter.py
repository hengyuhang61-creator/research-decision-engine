"""Run the 2-D stationary lid-driven cavity on native SU2."""

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


SU2_VERSION = "8.6.0"
# Ghia, Ghia and Shin (1982), Tables I and II, Re=100 at y=x=0.5.
REFERENCE = (-0.20581, 0.05454)
# Boundary setup follows the cited SU2 lid-driven cavity tutorial. Re=100,
# the independently generated mesh, and the solver decision scan are RDE choices.
CONFIG = """SOLVER= INC_NAVIER_STOKES
KIND_INCOMP_SYSTEM= {formulation}
MATH_PROBLEM= DIRECT
RESTART_SOL= NO
INC_ENERGY_EQUATION= NO
INC_DENSITY_MODEL= CONSTANT
INC_DENSITY_INIT= 1.0
INC_VELOCITY_INIT= ( 0.0, 0.0, 0.0 )
INC_DENSITY_REF= 1.0
INC_VELOCITY_REF= 1.0
INC_NONDIM= REFERENCE_VALUES
VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= 0.01
SURFACE_MOVEMENT= MOVING_WALL
MARKER_MOVING= upper
SURFACE_MOTION_ORIGIN= 0.0 0.0 0.0
SURFACE_ROTATION_RATE= 0.0 0.0 0.0
SURFACE_TRANSLATION_RATE= 1.0 0.0 0.0
MARKER_HEATFLUX= ( lower, 0.0, left, 0.0, right, 0.0, upper, 0.0 )
MARKER_PLOTTING= ( upper, left, right, lower )
MARKER_MONITORING= ( upper, left, right, lower )
NUM_METHOD_GRAD= GREEN_GAUSS
CFL_NUMBER= {cfl}
CFL_ADAPT= NO
ITER= {iterations}
{formulation_settings}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= LU_SGS
LINEAR_SOLVER_ERROR= 1E-06
LINEAR_SOLVER_ITER= 1000
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_FIELD= RMS_VELOCITY-X
CONV_RESIDUAL_MINVAL= -9
CONV_STARTITER= 10
MESH_FILENAME= cavity.su2
MESH_FORMAT= SU2
TABULAR_FORMAT= CSV
RESTART_FILENAME= restart_flow
VOLUME_FILENAME= flow
CONV_FILENAME= history
OUTPUT_FILES= ( RESTART_ASCII, PARAVIEW )
OUTPUT_WRT_FREQ= 10000
VOLUME_OUTPUT= ( COORDINATES, SOLUTION )
SCREEN_OUTPUT= ( INNER_ITER, RMS_PRESSURE, RMS_VELOCITY-X, RMS_VELOCITY-Y )
HISTORY_OUTPUT= ( ITER, RMS_RES )
"""

FORMULATIONS = {
    "density-based": ("DENSITY_BASED", "CONV_NUM_METHOD_FLOW= FDS\nMUSCL_FLOW= YES"),
    "pressure-based": ("PRESSURE_BASED", """CONV_NUM_METHOD_FLOW= CDS
MUSCL_FLOW= NO
KIND_PB_ITER= SIMPLE
RELAXATION_FACTOR_PRESSURE= 1.0
TRANSIENT_TERM_REMOVAL_FACTOR= 0.0
POISSON_LINEAR_SOLVER= FGMRES
POISSON_LINEAR_SOLVER_PREC= ILU
POISSON_LINEAR_SOLVER_ERROR= 1E-4
POISSON_LINEAR_SOLVER_ITER= 1000"""),
}


def square_mesh(path, nodes):
    with path.open("w", encoding="ascii", newline="\n") as stream:
        stream.write(f"NDIME= 2\nNELEM= {(nodes - 1)**2}\n")
        for j in range(nodes - 1):
            for i in range(nodes - 1):
                lower = j * nodes + i
                stream.write(f"9 {lower} {lower + 1} {lower + nodes + 1} {lower + nodes}\n")
        stream.write(f"NPOIN= {nodes**2}\n")
        for j in range(nodes):
            for i in range(nodes):
                stream.write(f"{i / (nodes - 1):.17g} {j / (nodes - 1):.17g}\n")
        stream.write("NMARK= 4\n")
        edges = {
            "lower": range(nodes),
            "right": range(nodes - 1, nodes**2, nodes),
            "upper": range(nodes**2 - 1, nodes**2 - nodes - 1, -1),
            "left": range(nodes * (nodes - 1), -1, -nodes),
        }
        for label, indices in edges.items():
            stream.write(f"MARKER_TAG= {label}\nMARKER_ELEMS= {nodes - 1}\n")
            for start, end in zip(indices, indices[1:]):
                stream.write(f"3 {start} {end}\n")


def write_json(filename, value):
    Path(filename).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_table(filename):
    with Path(filename).open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream, skipinitialspace=True)
        return [{key.strip(' "'): value for key, value in row.items()} for row in rows]


def main(request_file):
    request = json.loads(Path(request_file).read_text(encoding="utf-8-sig"))
    decisions = request["decisions"]
    nodes = decisions.get("mesh_nodes", 65)
    iterations = decisions.get("max_iterations", 3500)
    cfl = decisions.get("cfl", 10.0)
    selected_formulation = decisions.get("formulation", "density-based")
    if type(nodes) is not int or nodes not in (17, 33, 65, 129):
        raise ValueError("mesh_nodes must be 17, 33, 65 or 129")
    if type(iterations) is not int or not 1 <= iterations <= 10000:
        raise ValueError("max_iterations must be an integer in [1, 10000]")
    if type(cfl) not in (int, float) or not 0.1 <= cfl <= 50:
        raise ValueError("cfl must be a number in [0.1, 50]")
    if not isinstance(selected_formulation, str) or selected_formulation not in FORMULATIONS:
        raise ValueError("formulation must be density-based or pressure-based")
    executable = (request.get("executables", {}).get("SU2_CFD") or os.environ.get("RDE_SU2_CFD")
                  or shutil.which("SU2_CFD"))
    if not executable:
        raise RuntimeError("SU2_CFD was not found on PATH. Install the official SU2 8.6.0 OpenMP build.")
    square_mesh(Path("cavity.su2"), nodes)
    formulation, settings = FORMULATIONS[selected_formulation]
    config = CONFIG.format(iterations=iterations, cfl=cfl, formulation=formulation, formulation_settings=settings)
    Path("cavity.cfg").write_text(config, encoding="ascii")
    start = time.perf_counter()
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = "1"
    timeout = min(480, max(1, request.get("timeout_seconds", 485) - 5))
    try:
        with Path("solver.log").open("wb") as log:
            execution = subprocess.run([executable, "cavity.cfg", "-t", "1"], stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT, env=env, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        write_json("diagnosis.json", {
            "status": "NATIVE_TIMEOUT", "evidence": "solver.log", "timeout_s": timeout,
            "recovery": "Use a larger study timeout, or choose a smaller mesh in a fresh branch.",
        })
        raise RuntimeError(f"SU2_CFD exceeded {timeout} seconds. See the partial solver.log.") from error
    elapsed = time.perf_counter() - start
    native_log = Path("solver.log").read_text(encoding="utf-8", errors="replace")
    version_line = next((line.strip(" |\r\n") for line in native_log.splitlines() if "Release" in line), "")
    with Path(executable).open("rb") as stream:
        solver_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    write_json("solver-execution.json", {"software": "SU2", "version_banner": version_line,
                                        "executable_sha256": solver_sha256, "threads": 1,
                                        "returncode": execution.returncode, "elapsed_s": elapsed})
    if execution.returncode:
        if "SU2 has diverged (Residual > 10^20 detected)" in native_log:
            recovery = "Retry in a fresh branch with a lower CFL and unchanged physics and mesh. Check both velocity residuals and the center-reference error."
            if selected_formulation == "pressure-based" and nodes == 17 and cfl == 50:
                recovery = "At pressure-based 17x17, CFL 5 is the reproduced recovery. Create a fresh branch with that CFL and unchanged physics and mesh."
            write_json("diagnosis.json", {
                "status": "NATIVE_RESIDUAL_DIVERGENCE", "evidence": "solver.log",
                "cfl": cfl, "mesh_nodes": nodes, "formulation": selected_formulation, "recovery": recovery,
            })
        raise RuntimeError(f"SU2_CFD exited {execution.returncode}. See solver.log for the native error.")
    if SU2_VERSION not in version_line:
        raise RuntimeError(f"This benchmark is qualified with SU2 {SU2_VERSION}. Native banner: {version_line!r}")
    process_result(nodes, elapsed, solver_sha256)


def process_result(nodes, elapsed, solver_sha256):
    history = read_table("history.csv")
    velocity_x_residual = float(history[-1]["rms[U]"])
    velocity_y_residual = float(history[-1]["rms[V]"])
    if not math.isfinite(velocity_x_residual) or not math.isfinite(velocity_y_residual):
        raise RuntimeError("Non-finite velocity residual in native history.csv")
    field = read_table("restart_flow.csv")
    centerline = sorted((float(row["y"]), float(row["Velocity_x"])) for row in field if float(row["x"]) == 0.5)
    across = sorted((float(row["x"]), float(row["Velocity_y"])) for row in field if float(row["y"]) == 0.5)
    expected_coordinates = [i / (nodes - 1) for i in range(nodes)]
    if [row[0] for row in centerline] != expected_coordinates or [row[0] for row in across] != expected_coordinates:
        raise RuntimeError("Native restart did not supply the full geometric centerlines")
    if not all(math.isfinite(v) for row in centerline + across for v in row):
        raise RuntimeError("Non-finite centerline data in native restart")
    u_center = centerline[nodes // 2][1]
    v_center = across[nodes // 2][1]
    error = math.hypot(u_center - REFERENCE[0], v_center - REFERENCE[1])
    with Path("centerlines.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["vertical_y_over_L", "u_over_U", "horizontal_x_over_L", "v_over_U"])
        writer.writerows((*vertical, *horizontal) for vertical, horizontal in zip(centerline, across))
    converged = max(velocity_x_residual, velocity_y_residual) <= -8
    write_json("result.json", {
        "metrics": {"mesh_nodes": nodes, "cells": (nodes - 1)**2, "iterations": len(history),
                    "wall_s": elapsed, "log10_rms_u": velocity_x_residual,
                    "log10_rms_v": velocity_y_residual, "u_center": u_center,
                    "v_center": v_center, "ghia_center_abs_l2": error},
        "scientific_status": "BOUNDED_NUMERICAL_COMPARISON" if converged else "ITERATIVE_CONVERGENCE_NOT_MET",
        "software": [{"name": "SU2", "version": SU2_VERSION, "sha256": solver_sha256}],
        "findings": [f"Re=100 native solution at x/L=y/L=0.5 is (u/U, v/U) = ({u_center:.7g}, {v_center:.7g}).",
                     f"Velocity residual gate log10 RMS <= -8 in both components: {'pass' if converged else 'fail'}."],
        "limitations": ["Ghia et al. is a numerical reference. Experimental validation was not attempted.",
                        "Agreement is measured at the cavity center. Lid corner singularities and full-field agreement are unevaluated."],
    })


if __name__ == "__main__":
    main(sys.argv[1])
