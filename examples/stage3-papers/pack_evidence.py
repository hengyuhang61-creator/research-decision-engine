"""Assemble the public manuscript and generated-native evidence allowlist."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from rde.io import digest, inside, read
from rde.paper_output import verify_paper

HERE = Path(__file__).resolve().parent
NATIVE = {
    "cfd": ("cavity.su2", "cavity.cfg", "restart_flow.csv", "flow.vtu", "centerlines.csv",
            "history.csv", "result.json"),
    "cad": ("displacement.vtu", "node-displacements.csv", "fe-inputs.json", "result.json"),
    "control": ("rde_lorenz_benchmark.slx", "lorenz.fig", "trajectory.csv", "trajectory.mat", "result.json"),
    "data": ("parameters.csv", "optimizer.json", "result.json"),
}


def pack(evidence, output, public_summary=None):
    comparison = read(evidence / "papers/comparison.json")
    files = {"comparison.json": evidence / "papers/comparison.json", "README.md": HERE / "README.md",
             "LICENSE": HERE.parents[1] / "LICENSE"}
    rejected = evidence / "science/cfd/excluded-arms.json"
    if rejected.is_file():
        files["native/cfd/excluded-arms.json"] = rejected
    for case in comparison["families"]:
        for run in case["runs"]:
            identifier = run["id"]
            paper = evidence / "papers" / identifier
            verify_paper(paper)
            for name in ("paper.typ", "paper.pdf", "results.csv", "document.json",
                         "figure.py", "figure.svg", "manifest.json"):
                files[f"papers/{identifier}/{name}"] = inside(paper, name)
            if identifier.endswith("-compact"):
                continue
            family = case["family"]
            observation = run["observation"]
            native = evidence / "science" / family / observation["study"] / "branches" / observation["branch"]
            prefix = f"native/{identifier}"
            for name in NATIVE[family]:
                files[f"{prefix}/{name}"] = inside(native, name)
            if family == "cad":
                root = evidence / "science" / family
                geometry = root / observation["geometry"] / "branches/b0001-r1"
                analytical = root / observation["analytical"] / "branches/b0001-r1"
                for name in ("model.py", "model.step", "drawing.svg", "geometry.json"):
                    files[f"{prefix}/{name}"] = inside(geometry, name)
                files[f"{prefix}/beam-solution.tex"] = inside(analytical, "beam-solution.tex")
    checksums = {name: digest(path) for name, path in files.items()}
    with ZipFile(output, "x", compression=ZIP_DEFLATED, compresslevel=8) as archive:
        for name, path in sorted(files.items()):
            archive.write(path, name)
        archive.writestr("SHA256SUMS.txt", "".join(f"{value}  {name}\n" for name, value in sorted(checksums.items())))
    archive_hash = digest(output)
    if public_summary:
        summary = comparison | {"bundle_file": output.name, "bundle_sha256": archive_hash}
        # Exclusive create avoids replacing pre-existing receipts.
        with public_summary.open("x", encoding="utf-8") as stream:
            json.dump(summary, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    return {"zip_sha256": archive_hash, "files": len(files) + 1, "papers": comparison["count"]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--public-summary", type=Path)
    args = parser.parse_args()
    print(pack(args.evidence.resolve(strict=True), args.output, args.public_summary))


if __name__ == "__main__":
    main()
