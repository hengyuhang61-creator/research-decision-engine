"""Run the native Longley factorial comparison and a verified fallback in a new directory."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

from sympy import Matrix, Rational

from rde.engine import run, verify
from rde.io import digest, read, write
from rde.paper_decision import map_decisions
from rde.registry import Registry
from rde.specification import compile_plan
from rde.workflow import run_workflow, verify_workflow

SOURCE = "https://www.itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat"
SHA256 = "fc4b0c824f8f0b834eb8e7d1c4c7e0b3cebdd7987bcb085e8f5e1007582480ea"
BASE = {
    "schema_version": 1,
    "id": "longley-conditioning",
    "question": "How do numerical method and arithmetic affect a fixed certified linear regression?",
    "mode": "human",
    "method": "nist-longley-linear",
    "inputs": {"data": {"type": "nist-strd-longley-data", "path": "Longley.dat", "sha256": SHA256}},
    "fixed": {"tolerance": 1e-6},
}


def exact_check(source):
    lines = source.read_text(encoding="ascii").rsplit("Data:", 1)[1].splitlines()[1:]
    observations = [[Rational(token) for token in line.split()] for line in lines if line.strip()]
    design = Matrix([[1, *row[1:]] for row in observations])
    response = Matrix([row[0] for row in observations])
    gram = design.T * design
    reference = gram.inv() * design.T * response
    residual = response - design * reference
    assert design.T * residual == Matrix.zeros(design.cols, 1)
    return {"observations": design.rows, "columns": design.cols, "rank": design.rank(),
            "coefficients": [str(value) for value in reference],
            "residual_sse": str(residual.dot(residual)),
            "orthogonality_exact": True, "source_sha256": digest(source)}


def acquire(output, offline):
    # Validate before reserving the research directory.
    bundled = Path(__file__).with_name("Longley.dat")
    offline = offline or (bundled if bundled.is_file() else None)
    if offline:
        data = offline.read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            data = response.read(2**20)
    if sha256(data).hexdigest() != SHA256:
        raise ValueError("Official Longley source bytes differ from the frozen digest")
    output.mkdir(parents=True, exist_ok=False)
    source = output / "Longley.dat"
    source.write_bytes(data)
    return source


def single_case(output, name, standards):
    config = BASE | {"id": name, "goal": "Pass the original-unit coefficient and SSE criteria.",
                     "standards": standards}
    mapped = map_decisions(config)
    write(output / f"{name}.json", mapped["task"])
    write(output / f"{name}-mapping.json", mapped)


def comparison_rows(study):
    return [{"branch": branch["id"], "runtime": branch["runtime"], **branch["decisions"],
             **branch.get("result", {}).get("metrics", {})} for branch in study["branches"]]


def execute(output, offline=None):
    source = acquire(output, offline)
    write(output / "exact-reference.json", exact_check(source))
    design = {"kind": "factorial", "axes": {"solver": ["svd", "qr", "normal"],
                                           "arithmetic": ["float32", "float64"],
                                           "scaling": [False, True]},
              "max_branches": 12}
    write(output / "factorial.json", BASE | {"design": design})
    registry = Registry()
    run(compile_plan(output / "factorial.json", registry), output / "factorial", registry)
    study = verify(output / "factorial")
    rows = comparison_rows(study)
    with (output / "comparison.csv").open("w", encoding="utf-8", newline="") as stream:
        columns = list(dict.fromkeys(key for row in rows for key in row))
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    single_case(output, "quick", {"validation.precision-profile": "quick"})
    single_case(output, "reference", {"validation.precision-profile": "reference"})
    workflow = {"version": 1, "id": "longley-precision-recovery",
                "steps": [{"id": "fit", "study": "quick.json", "fallbacks": ["reference.json"],
                           "accept": {"certified_match": {"min": 1}}}]}
    write(output / "recovery.json", workflow)
    run_workflow(output / "recovery.json", output / "recovery", registry)
    proof = verify_workflow(output / "recovery")
    if proof["status"] != "passed":
        raise RuntimeError("Longley precision recovery did not pass")
    exact = read(output / "exact-reference.json")
    reference = [float(Rational(value)) for value in exact["coefficients"]]
    tolerances = []
    for row in rows:
        if row["runtime"] != "passed":
            continue
        source = output / "factorial" / "branches" / row["branch"] / "coefficients.csv"
        with source.open(encoding="utf-8", newline="") as stream:
            observed = [float(item["computed"]) for item in csv.DictReader(stream)]
        tolerances.append(max(abs(value / expected - 1) for value, expected in zip(observed, reference, strict=True)))
    summary = {"source": SOURCE, "source_sha256": SHA256, "configurations": rows,
               "exact_reference": exact,
               "smallest_max_relative_error_against_exact": min(tolerances),
               "recovery": proof["status"]}
    write(output / "summary.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--offline", type=Path, help="Previously acquired, byte-identical NIST data")
    arguments = parser.parse_args()
    print(execute(arguments.output, arguments.offline)["recovery"])
