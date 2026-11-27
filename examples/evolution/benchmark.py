"""Evaluate certified fits with real SciPy runs, then reuse verified study evidence."""

import argparse
import importlib.util
import json
import subprocess
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen

from rde.engine import run, verify
from rde.evolution import active_policy, evaluate_policy, promote_policy, propose_policy, rollback_policy
from rde.io import digest, read, write
from rde.registry import Registry
from rde.specification import compile_plan


HERE = Path(__file__).resolve().parent
EXTENSION = HERE.parents[1] / "extensions" / "nist-fitting"
METHOD = "nist-strd-fit"


def get_dataset(root, design, phase, name, cache):
    target = root / name
    url = design["nist_url_template"].format(dataset=name)
    if cache:
        target.write_bytes((cache / f"{name}.dat").read_bytes())
    else:
        with urlopen(url, timeout=30) as response:
            target.write_bytes(response.read(1_000_000))
    checksum = design[phase][name]
    if digest(target) != checksum:
        raise ValueError(f"NIST download no longer matches the pinned source: {name}")
    return target, checksum, url


def specification(root, design, phase, name, start, source, strategy=None):
    target = root / f"{name.lower()}-{start}-{strategy or 'development'}.json"
    data, checksum, url = source
    spec = {"schema_version": 1, "id": target.stem, "method": METHOD,
            "question": f"Match the NIST certified nonlinear regression for {name}, published start {start}.",
            "mode": "fixed", "decisions": {"start": start, "budget": design["budget"]},
            "inputs": {"data": {"path": str(data), "sha256": checksum, "type": "nist-strd-nonlinear-data"}},
            "sources": [{"id": name.lower(), "url": url, "locator": "Certified parameter and observation sections",
                         "kind": "data", "sha256": checksum}], "timeout_seconds": 45}
    if phase == "development":
        spec["mode"] = "human"
        spec["design"] = {"axes": {"strategy": design["choices"]}}
    else:
        spec["decisions"]["strategy"] = strategy
    write(target, spec)
    return target


def rc2_call(python, registry, *args):
    command = [str(python), "-I", "-m", "rde.cli", "--registry", str(registry), *map(str, args)]
    process = subprocess.run(command, capture_output=True, timeout=60, text=True, encoding="utf-8", errors="replace")
    if process.returncode:
        raise RuntimeError(f"rc2 command {args[0]} failed ({process.returncode}): {process.stderr or process.stdout}")


def check_rc2(python):
    packages = ("research-decision-engine", "numpy", "scipy")
    command = [str(python), "-I", "-c",
               "from importlib.metadata import version; import json, sys; print(json.dumps([version(k) for k in sys.argv[1:]]))",
               *packages]
    old = json.loads(subprocess.check_output(command, timeout=30))
    if old != ["0.1.0rc2", version("numpy"), version("scipy")]:
        raise ValueError(f"Expected released rc2 with matching numerical libraries, saw {dict(zip(packages, old))}")


def one_metric(study):
    if len(study["branches"]) != 1 or study["branches"][0]["runtime"] != "passed":
        raise ValueError("Expected a measured one-branch benchmark arm")
    return study["branches"][0]["result"]["metrics"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("development", "heldout"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--data-cache", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--rc2-python", type=Path)
    parser.add_argument("--design", type=Path, default=HERE / "design.json")
    args = parser.parse_args()
    if args.phase == "heldout" and not (args.candidate and args.rc2_python):
        parser.error("heldout requires the sealed development --candidate and an independently installed --rc2-python")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    design = read(args.design)
    registry = Registry(root / "registry")
    case_data = root / "case-data"
    case_data.mkdir()
    results, pairs, development = [], [], []
    if args.phase == "heldout":
        candidate = read(args.candidate)
        rc2_registry = root / "rc2-registry"
        check_rc2(args.rc2_python)
        rc2_call(args.rc2_python, rc2_registry, "register", EXTENSION, "--trust-local-code")
        spec = importlib.util.spec_from_file_location("nist_fit", EXTENSION / "adapter.py")
        direct = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(direct)

    for name in design[args.phase]:
        source = get_dataset(case_data, design, args.phase, name, args.data_cache)
        for start in design["starts"]:
            stem = f"{name.lower()}-{start}"
            print(stem, flush=True)
            if args.phase == "development":
                study_spec = specification(root, design, args.phase, name, start, source)
                destination = root / stem
                run(compile_plan(study_spec, registry), destination, registry)
                development.append(destination)
                continue
            baseline = design["baseline"]
            base_spec = specification(root, design, args.phase, name, start, source, baseline)
            learned = candidate["selected"]
            learned_spec = (specification(root, design, args.phase, name, start, source, learned)
                            if learned != baseline else base_spec)
            folders = {arm: root / f"{stem}-{arm.lower()}" for arm in "BCD"}
            elapsed = {}
            started = perf_counter()
            plain = direct.fit(source[0], start=start, budget=design["budget"], strategy=baseline)["metrics"]
            elapsed["A"] = perf_counter() - started
            started = perf_counter()
            rc2_call(args.rc2_python, rc2_registry, "run", base_spec, folders["B"])
            elapsed["B"] = perf_counter() - started
            # Alternate C/D order across tasks to avoid always charging cold startup to one arm.
            for arm in ("CD" if len(results) % 2 == 0 else "DC"):
                started = perf_counter()
                current = base_spec if arm == "C" else learned_spec
                run(compile_plan(current, registry), folders[arm], registry)
                elapsed[arm] = perf_counter() - started
            observations = {"A": plain, **{arm: one_metric(verify(folder)) for arm, folder in folders.items()}}
            results.append({"dataset": name, "start": start, "seconds": elapsed, "arms": observations})
            pairs.append((folders["C"], folders["D"]))

    if args.phase == "development":
        policy = propose_policy(development, decision="strategy", baseline=design["baseline"],
                                cost_metric="residual_calls", success_metric="certified_match")
        write(root / "candidate.json", policy)
        print(policy["selected"], policy["training_scores"], flush=True)
        return
    evaluation = evaluate_policy(candidate, pairs)
    write(root / "paired-evaluation.json", evaluation)
    scores = {arm: {"certified": sum(row["arms"][arm]["certified_match"] for row in results),
                    "residual_calls": sum(row["arms"][arm]["residual_calls"] for row in results)} for arm in "ABCD"}
    promotion = None
    if evaluation["qualifies"]:
        promotion = promote_policy(registry, candidate, evaluation)
        assert active_policy(registry, METHOD)["revision"] == promotion
        assert rollback_policy(registry, METHOD, expected_active=promotion) is None
        assert active_policy(registry, METHOD) is None
    write(root / "summary.json", {"scores": scores, "rows": results, "promotion_verified": promotion,
                                  "rolled_back_after_check": bool(promotion)})
    print(scores, evaluation["qualifies"], flush=True)


if __name__ == "__main__":
    main()
