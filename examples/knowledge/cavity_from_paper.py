"""Acquire Mao's public PDF and run an independent paper-derived SU2 comparison."""

from argparse import ArgumentParser
from pathlib import Path
import shutil

from rde.engine import learn, replay, run, verify
from rde.io import read, write
from rde.knowledge import acquire_paper, paper_to_method
from rde.registry import Registry
from rde.specification import compile_plan


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New directory for the method and study outputs")
    parser.add_argument("--qualify", action="store_true", help="Repeat the run and write a qualified method Skill")
    arguments = parser.parse_args()
    root = arguments.destination.resolve()
    root.mkdir(parents=True)
    record = acquire_paper("arXiv:2407.10093v1", full_text=True)
    if record["full_text"].get("format") != "pdf_text":
        raise ValueError("This sourced mapping needs PDF pages. Install pypdf and inspect the acquisition result: "
                         + str(record["full_text"]))
    mapping = read(Path(__file__).with_name("cavity_mapping.json"))
    grounded = paper_to_method(record, mapping)
    write(root / "method.json", grounded["method"])
    write(root / "method-evidence.json", grounded["evidence"])

    registry = Registry(root / "registry")
    base_id = "su2.lid-cavity"
    base = registry.extension(base_id)
    capability = registry.capabilities[base_id] | {"id": mapping["capability"], "methods": [mapping["id"]]}
    adapter = root / "reviewed-adapter"
    adapter.mkdir()
    # Register the installed RDE adapter under the new method's explicit scope.
    # The paper's MATLAB appendix is evidence and is never run by this workflow.
    for source in base.iterdir():
        if source.is_file() and source.name != "capability.json" and not source.match("method*.json"):
            shutil.copyfile(source, adapter / source.name)
    write(adapter / "capability.json", capability)
    registry.register(adapter, trust_local_code=True)
    registry.import_paper(root / "method.json")
    study = {"schema_version": 1, "id": mapping["id"], "question": mapping["question"], "method": mapping["id"],
             "design": {"kind": "factorial", "axes": {"mesh_nodes": [17, 33]}}, "timeout_seconds": 90}
    path = root / "study.json"
    write(path, study)
    result_path = root / "run"
    run(compile_plan(path, registry), result_path, registry)
    result = verify(result_path)
    for branch in result["branches"]:
        print(branch["id"], branch["runtime"], branch.get("result", {}).get("metrics", {}))
    if any(branch["runtime"] != "passed" or not all(branch.get("quantitative_checks", {}).values())
           for branch in result["branches"]):
        raise SystemExit(f"The paper method was created, but a study branch failed. See {result_path / 'report.md'}.")
    if arguments.qualify:
        replay_path = root / "replay"
        replay(result_path, replay_path, registry)
        qualified = learn(result_path, replay_path, root / "skill", registry)
        print(qualified["status"], root / "skill" / "SKILL.md")


if __name__ == "__main__":
    main()
