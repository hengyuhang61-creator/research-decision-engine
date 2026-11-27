"""Run Stage 3's four controlled studies through the RDE execution protocol."""

import argparse
from pathlib import Path
from urllib.request import Request, urlopen

from rde.engine import run, verify
from rde.io import digest, read, write
from rde.registry import Registry
from rde.specification import compile_plan
from rde.workflow import run_workflow, verify_workflow

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FAMILIES = ("cfd", "cad", "control", "data")


def spec(root, identifier, method, question, fixed, axes=None, **options):
    path = root / f"{identifier}.json"
    value = {"schema_version": 1, "id": identifier, "method": method,
             "question": question, "mode": "human" if axes else "fixed",
             "fixed": fixed, "timeout_seconds": 300} | options
    if axes:
        value["design"] = {"kind": "factorial", "axes": axes}
    if path.exists():
        if read(path) != value:
            raise ValueError(f"Changed frozen specification at {path}")
    else:
        write(path, value)
    return path


def checked_run(path, output, registry):
    return run(compile_plan(path, registry), output, registry)


def row(root, folder, branch, label, **extra):
    if branch["runtime"] != "passed":
        raise RuntimeError(f"Unmeasured branch {branch['id']} in {folder}. Inspect its adapter log.")
    return {"label": label, "decisions": branch["decisions"],
            "checks": branch["quantitative_checks"], "metrics": branch["result"]["metrics"],
            "software": branch["result"]["software"],
            "study": folder.relative_to(root).as_posix(), "study_sha256": digest(folder / "study.json"),
            "branch": branch["id"], **extra}


def cfd(root, registry, _):
    folder = root / "refinement"
    path = spec(root, "stage3-cavity-refinement", "lid-cavity-re100",
                "How does density-based cavity refinement change center velocity and numerical work at CFL 11.5?",
                {"formulation": "density-based", "cfl": 11.5, "max_iterations": 10000},
                {"mesh_nodes": [33, 65, 129]}, timeout_seconds=600)
    study = verify(folder) if folder.exists() else checked_run(path, folder, registry)
    branches = [(folder, b) for b in study["branches"]]
    rejected = [{key: b.get(key) for key in ("id", "runtime", "decisions", "quantitative_checks")}
                for _, b in branches if b["runtime"] != "passed" or not all(b["quantitative_checks"].values())]
    if rejected:
        # Preserve the original native failure and spend a separate coarse-grid run.
        reduced = root / "coarse-recovery"
        recovery = spec(root, "stage3-cavity-recovery", "lid-cavity-re100",
                        "Can a 17-node check support the comparison while preserving a failed fine-grid record?",
                        {"formulation": "density-based", "cfl": 11.5, "max_iterations": 10000, "mesh_nodes": 17},
                        timeout_seconds=600)
        recovered = verify(reduced) if reduced.exists() else checked_run(recovery, reduced, registry)
        rejected_ids = {b["id"] for b in rejected}
        for negative in rejected:
            diagnosis = folder / "branches" / negative["id"] / "diagnosis.json"
            if diagnosis.is_file():
                details = read(diagnosis)
                negative["diagnosis"] = {key: details[key] for key in ("status", "timeout_s") if key in details}
            negative["study_sha256"] = digest(folder / "study.json")
        write(root / "excluded-arms.json", rejected)
        branches = [(reduced, recovered["branches"][0]),
                    *((directory, b) for directory, b in branches if b["id"] not in rejected_ids)]
    if not all(b["runtime"] == "passed" and all(b["quantitative_checks"].values()) for _, b in branches):
        raise RuntimeError(f"A refinement branch missed the numerical gate. Inspect {folder / 'study.json'}.")
    return [row(root, directory, b, f"{b['decisions']['mesh_nodes']} nodes") for directory, b in branches]

def cad(root, registry, _):
    observations = []
    for width in (16, 20, 24):
        print(f"CAD width {width} mm", flush=True)
        definitions = root / f"width-{width}-inputs"
        definitions.mkdir(exist_ok=True)
        cad_path = spec(definitions, "geometry", "parametric-cantilever-step",
                        "Construct a versioned prismatic geometry for the structural design.",
                        {"length_mm": 200, "width_mm": width, "height_mm": 20})
        fea_path = spec(definitions, "elasticity", "cantilever-tip-deflection",
                        "Evaluate this CAD variant in three-dimensional linear elasticity.",
                        {"force_n": 100, "young_gpa": 70, "poisson": 0.28, "axial_cells": 64})
        analytical_path = spec(definitions, "beam-reference", "symbolic-cantilever-check",
                               "Independently derive the beam-theory comparison for this design.", {})
        graph = read(REPO / "examples/stage2/cantilever-verified.workflow.json")
        graph["id"] = f"stage3-cantilever-width-{width}"
        for step, input_path in zip(graph["steps"], (cad_path, fea_path, analytical_path), strict=True):
            step["study"] = input_path.name
        for binding in graph["steps"][2]["bindings"].values():
            binding["artifact"] = binding["artifact"].replace("b0003-r1", "b0001-r1")
        graph["steps"][2].pop("accept")
        graph_path = definitions / "workflow.json"
        write(graph_path, graph)
        folder = root / f"width-{width}"
        result = verify_workflow(folder) if folder.exists() else run_workflow(graph_path, folder, registry)
        if result["status"] != "passed":
            raise RuntimeError(f"Failed CAD-to-SymPy chain: {folder / 'workflow-report.json'}")
        checked = verify_workflow(folder)
        fea_step = folder / checked["steps"]["fea"]["attempts"][0]["path"]
        cad_step = folder / checked["steps"]["cad"]["attempts"][0]["path"]
        reference_step = folder / checked["steps"]["symbolic-check"]["attempts"][0]["path"]
        value = row(root, fea_step, verify(fea_step)["branches"][0], f"{width} mm",
                    geometry=cad_step.relative_to(root).as_posix(),
                    analytical=reference_step.relative_to(root).as_posix(),
                    workflow=folder.relative_to(root).as_posix())
        value["metrics"]["width_mm"] = width
        value["metrics"]["volume_cm3"] = verify(cad_step)["branches"][0]["result"]["metrics"]["volume_mm3"] / 1000
        value["metrics"]["symbolic_reference_mm"] = verify(reference_step)["branches"][0]["result"]["metrics"]["tip_reference_mm"]
        observations.append(value)
    return observations


def control(root, _, args):
    observations = []
    for solver, steps, label in (("ode1", 480, "Euler"), ("ode2", 240, "Heun"), ("ode4", 120, "RK4")):
        identifier = f"stage3-lorenz-{solver}"
        if args.prepare_control:
            spec(root, identifier, "lorenz-fixed-step",
                 "Compare fixed-step integrators at a nominal budget of 480 right-hand-side stage evaluations.",
                 {"solver": solver, "steps": steps}, timeout_seconds=220)
        else:
            folder = root / f"{solver}-direct"
            observations.append(row(root, folder, verify(folder)["branches"][0], label))
    return observations


def data(root, registry, _):
    design = read(REPO / "examples/evolution/design-round2.json")
    name = "Chwirut1"
    url = design["nist_url_template"].format(dataset=name)
    checksum = design["heldout"][name]
    target = root / f"{name}.dat"
    with urlopen(Request(url, headers={"User-Agent": "RDE research benchmark"}), timeout=40) as response:
        target.write_bytes(response.read(1_000_000))
    if digest(target) != checksum:
        raise ValueError(f"NIST source differs from the pinned hash: {target}")
    path = spec(root, "stage3-nist-chwirut1", "nist-strd-fit",
                "How does the SciPy optimizer change the best observed Chwirut1 fit under 120 residual calls?",
                {"start": 1, "budget": 120}, {"strategy": ["trf-unit", "lm-jac", "dogbox-unit"]},
                inputs={"data": {"path": target.name, "sha256": checksum, "type": "nist-strd-nonlinear-data"}},
                sources=[{"id": "chwirut1", "url": url, "locator": "Data and certified values", "kind": "data", "sha256": checksum}])
    folder = root / "fits"
    study = checked_run(path, folder, registry)
    return [row(root, folder, b, b["decisions"]["strategy"], source=target.name)
            for b in study["branches"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("family", choices=FAMILIES)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--resume", action="store_true", help="Reuse finalized CAD or CFD studies while retaining failed branches.")
    parser.add_argument("--prepare-control", action="store_true")
    args = parser.parse_args()
    family = {"cfd": cfd, "cad": cad, "control": control, "data": data}[args.family]
    root = args.evidence.resolve() / "science" / args.family
    root.mkdir(parents=True, exist_ok=args.family == "control" or (args.resume and args.family in {"cad", "cfd"}))
    observations = family(root, Registry(root / "registry"), args)
    if args.prepare_control and args.family == "control":
        return
    if len(observations) != 3:
        raise RuntimeError(f"Expected three arms in {args.family}")
    write(root / "observations.json", observations)
    print(f"{args.family}: {len(observations)} measured arms", flush=True)


if __name__ == "__main__":
    main()
