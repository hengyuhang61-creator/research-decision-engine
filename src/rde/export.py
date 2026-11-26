from pathlib import Path

from .engine import verify
from .io import write


def paperflow(directory, output):
    """Export the PaperFlow 0.1 run manifest for independent artifact verification."""
    root = Path(directory).resolve(strict=True)
    output = Path(output).resolve()
    if output.is_relative_to(root):
        raise ValueError("Place the export beside the study to keep its verified inventory unchanged")
    if output.exists():
        raise ValueError("Choose a new export destination")
    study = verify(root)
    software = sorted({(item["name"], item["version"]) for row in study["branches"]
                       for item in row.get("result", {}).get("software", [])})
    software = [{"name": name, "version": version} for name, version in software]
    data = {
        "schema_version": "0.1",
        "run_id": study["plan"]["id"].replace(".", "-"),
        "case_kind": "research",
        "description": study["plan"]["question"],
        "software": software or [{"name": "Python", "version": study["environment"]["python"]}],
        "status": {"RUNTIME_SUCCESS": "PASS" if study["runtime"] == "passed" else "FAIL",
                   "SCIENTIFIC_VALIDATION": "NOT_VALIDATED", "REPRODUCTION_STATUS": "NOT_ATTEMPTED"},
        "artifacts": [{"path": name, "sha256": checksum, "role": "research-evidence"}
                      for name, checksum in study["files"].items()],
        "limitations": ["RDE records adapter evidence and separate scientific decisions in study.json. "
                        "The export verifies file identities and makes no declaration of physical validation."],
    }
    write(output, data)
    return data
