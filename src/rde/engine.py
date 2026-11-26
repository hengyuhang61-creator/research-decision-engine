import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from urllib.parse import quote

from .analysis import summarize
from .io import adapter_inventory, digest, inside, inventory, read, valid_id, validate, write

MANIFEST = "study.json"


def _claim(directory):
    path = Path(directory).resolve()
    path.mkdir(parents=True, exist_ok=False)
    return path


def _snapshot_file(source, target, expected=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    before = digest(source)
    if expected and before != expected:
        raise ValueError(f"Input checksum differs from the declared checksum: {source.name}")
    shutil.copyfile(source, target)
    if digest(target) != before or digest(source) != before:
        raise ValueError(f"Input changed during snapshot: {source.name}")
    return before


def _bounds(metrics, method):
    return {key: key in metrics and bounds.get("min", float("-inf")) <= metrics[key]
            <= bounds.get("max", float("inf"))
            for key, bounds in method["verification"].get("bounds", {}).items()}


def _native_environment(root, entry, resolved, timeout):
    env = os.environ.copy()
    for name, executable in resolved.items():
        key = "RDE_" + re.sub(r"[^A-Z0-9]", "_", name.upper())
        env[key] = executable
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    log = root / "adapter.log"
    start = perf_counter()
    try:
        process = subprocess.run([sys.executable, str(entry), "request.json"], cwd=root,
                                 env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        log.write_bytes(error.stdout or b"")
        return {"runtime": "timeout", "wall_seconds": perf_counter() - start,
                "error": f"Adapter exceeded {timeout} seconds"}
    except OSError as error:
        log.write_text(str(error) + "\n", encoding="utf-8")
        return {"runtime": "failed", "wall_seconds": perf_counter() - start,
                "error": str(error)}
    log.write_bytes(process.stdout)
    return {"runtime": "passed" if process.returncode == 0 else "failed",
            "wall_seconds": perf_counter() - start, "returncode": process.returncode}


def _execute_branch(root, branch, plan, caps):
    folder = _prepare_branch(root, branch, plan)
    cap = caps[branch["capability"]]
    entry = inside(root / "adapters" / branch["capability"], cap["manifest"]["command"])
    observation = _native_environment(folder, entry, cap["commands"], plan["timeout_seconds"])
    return _observe_branch(folder, branch, plan, observation)


def _request(branch, plan):
    return {"schema_version": 1, "branch": branch["id"], "seed": branch["seed"],
            "capability": branch["capability"], "decisions": branch["decisions"],
            "inputs": {key: "../../" + item["path"] for key, item in plan["inputs"].items()},
            "timeout_seconds": plan["timeout_seconds"]}


def _prepare_branch(root, branch, plan):
    branch_id = valid_id(branch["id"])
    folder = root / "branches" / branch_id
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "request.json", _request(branch, plan))
    return folder


def _observe_branch(folder, branch, plan, observation):
    if observation["runtime"] == "passed":
        try:
            result = validate("result", read(inside(folder, "result.json")))
            metrics = result["metrics"]
            expected = set(plan["method"]["verification"]["metrics"])
            if expected - metrics.keys():
                raise ValueError(f"Missing required metrics: {sorted(expected - metrics.keys())}")
            for metric, paths in result.get("evidence", {}).items():
                if metric not in metrics:
                    raise ValueError(f"Evidence refers to an unknown metric: {metric}")
                for path in paths:
                    inside(folder, path)
        except (OSError, ValueError) as error:
            observation |= {"runtime": "invalid_result", "error": str(error)}
        else:
            observation["result"] = result
            observation["quantitative_checks"] = _bounds(metrics, plan["method"])
    return branch | observation


def _crate(root, manifest):
    paths = [{"@id": quote(name), "@type": "File", "sha256": checksum}
             for name, checksum in manifest["files"].items()]
    graph = [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork",
         "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"}, "about": {"@id": "./"}},
        {"@id": "./", "@type": "Dataset", "name": manifest["plan"]["id"],
         "description": manifest["plan"]["question"], "datePublished": manifest["started"],
         "license": "Inspect the source and software licenses for reuse rights.",
         "hasPart": [{"@id": item["@id"]} for item in paths]},
        *paths,
    ]
    write(root / "ro-crate-metadata.json",
          {"@context": "https://w3id.org/ro/crate/1.1/context", "@graph": graph})


def _report(root, study):
    plan = study["plan"]
    lines = [f"# {plan['id']}", "", plan["question"], "", "## Method and sources", "",
             plan["method"]["title"], "",
             *[f"- {source['locator']} [{source['id']}]({source['url']})"
               for source in [*plan["method"]["sources"], *plan["sources"]]],
             "", "## Branch results", ""]
    for branch in study["branches"]:
        branch_id = branch["id"]
        where = f"branches/{branch_id}"
        lines += [f"### {branch_id}", "",
                  f"- Capability `{branch['capability']}`, seed {branch['seed']}, "
                  f"runtime `{branch['runtime']}`. [Decisions]({where}/request.json) · [Log]({where}/adapter.log)"]
        result = branch.get("result", {})
        if result:
            lines.extend(f"- {key} = `{value:.8g}`" for key, value in result["metrics"].items())
            lines += [f"- Adapter scientific status `{result['scientific_status']}`. [Evidence]({where}/result.json)"]
            lines.extend(f"- {claim}" for claim in result["findings"])
            lines.extend(f"- Limitation — {limit}" for limit in result["limitations"])
        else:
            lines.append(f"- {branch.get('error', 'See the native execution log and exit code.')}")
        lines.append("")
    lines += ["## Replay", "", "Run `rde verify RUN` and `rde replay RUN NEW_DIRECTORY`.",
              "The exact decisions, source declarations and artifact checksums are in [study.json](study.json)."]
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _prepare(plan, directory, registry, frozen_from=None):
    root = _claim(directory)
    plan = dict(plan)
    started = datetime.now(timezone.utc).isoformat()
    frozen = {}
    for key, item in plan["inputs"].items():
        key = valid_id(key)
        source = inside(frozen_from, item["path"]) if frozen_from else Path(item["path"]).resolve(strict=True)
        filename = source.name
        relative = f"inputs/{key}/{filename}"
        frozen[key] = item | {"path": relative, "sha256": _snapshot_file(source, root / relative,
                                                                       item.get("sha256"))}
    plan["inputs"] = frozen
    available = {item["id"]: item for item in registry.discover()}
    caps, adapter_files = {}, {}
    for name in sorted({branch["capability"] for branch in plan["branches"]}):
        data = available.get(name)
        if not data or not data["available"]:
            raise ValueError(f"Capability is unavailable for execution: {name}")
        source = registry.extension(name)
        target = root / "adapters" / valid_id(name)
        before = adapter_inventory(source)
        if frozen_from and before != read(frozen_from / MANIFEST)["adapter_files"][name]:
            raise ValueError(f"Local adapter differs from the frozen study: {name}")
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"))
        if inventory(target) != before or adapter_inventory(source) != before:
            raise ValueError(f"Adapter changed during snapshot: {name}")
        adapter_files[name] = before
        caps[name] = {"manifest": registry.capabilities[name], "commands": data["resolved_executables"]}
    environment = {"python": platform.python_version(), "platform": platform.platform(),
                   "executables": {name: {key: {"file": Path(value).name, "sha256": digest(value)}
                                          for key, value in cap["commands"].items()}
                                   for name, cap in caps.items()}}
    return root, {"schema_version": 1, "started": started, "plan": plan,
                  "environment": environment, "adapter_files": adapter_files}, caps


def _finalize(root, study, observations):
    plan = study["plan"]
    adapter_files = study["adapter_files"]
    if any(inventory(root / "adapters" / name) != files for name, files in adapter_files.items()):
        raise ValueError("An adapter changed its frozen source during execution")
    if any(digest(inside(root, item["path"])) != item["sha256"] for item in plan["inputs"].values()):
        raise ValueError("An adapter changed a frozen scientific input")
    study |= {"branches": observations,
              "runtime": "passed" if all(item["runtime"] == "passed" for item in observations) else "has_failures"}
    write(root / "comparison.json", summarize(study))
    _report(root, study)
    study["files"] = inventory(root)
    _crate(root, study)
    study["files"]["ro-crate-metadata.json"] = digest(root / "ro-crate-metadata.json")
    write(root / MANIFEST, study)
    return study


def run(plan, directory, registry, *, frozen_from=None):
    """Execute a compiled study. The destination is always new."""
    root, study, caps = _prepare(plan, directory, registry, frozen_from)
    observations = [_execute_branch(root, branch, study["plan"], caps) for branch in study["plan"]["branches"]]
    return _finalize(root, study, observations)


def handoff(plan, directory, registry, *, frozen_from=None):
    """Freeze a study for a host-managed native session."""
    root, study, _ = _prepare(plan, directory, registry, frozen_from)
    for branch in study["plan"]["branches"]:
        _prepare_branch(root, branch, study["plan"])
    study["launch_mode"] = "host-managed"
    write(root / "handoff.json", study)
    return study


def collect(directory):
    """Validate branch receipts and complete a host-managed study."""
    root = Path(directory).resolve(strict=True)
    if (root / MANIFEST).exists():
        raise ValueError("This handoff has already been collected")
    study = read(inside(root, "handoff.json"))
    plan = study["plan"]
    observations = []
    for branch in plan["branches"]:
        folder = root / "branches" / valid_id(branch["id"])
        if read(inside(folder, "request.json")) != _request(branch, plan):
            raise ValueError(f"Frozen branch request changed: {branch['id']}")
        receipt = read(inside(folder, "host-receipt.json"))
        code = receipt["returncode"]
        seconds = receipt["wall_seconds"]
        if type(code) is not int or type(seconds) not in (int, float) or seconds < 0:
            raise ValueError(f"Invalid host receipt: {branch['id']}")
        if receipt.get("executables") != study["environment"]["executables"][branch["capability"]]:
            raise ValueError(f"Host executable differs from the frozen environment: {branch['id']}")
        inside(folder, "adapter.log")
        observations.append(_observe_branch(folder, branch, plan, {
            "runtime": "passed" if code == 0 else "failed",
            "returncode": code, "wall_seconds": seconds, "launch_mode": "host-managed",
        }))
    return _finalize(root, study, observations)


def verify(directory):
    """Check the complete inventory of a study against its manifest."""
    root = Path(directory).resolve(strict=True)
    study = read(root / MANIFEST)
    if study.get("schema_version") != 1:
        raise ValueError("Unsupported study schema version")
    files = inventory(root, excluded=(MANIFEST,))
    expected = study["files"]
    changed = sorted(key for key in expected.keys() & files.keys() if expected[key] != files[key])
    missing, extra = sorted(expected.keys() - files.keys()), sorted(files.keys() - expected.keys())
    if changed or missing or extra:
        raise ValueError(f"Artifact verification failed. Changed={changed}, missing={missing}, extra={extra}")
    return study


def compare(directory):
    return summarize(verify(directory))


def replay(directory, destination, registry):
    root = Path(directory).resolve(strict=True)
    study = verify(root)
    return run(study["plan"], destination, registry, frozen_from=root)


def learn(directory, rerun, destination, registry=None):
    import math

    first, second = verify(directory), verify(rerun)
    method = first["plan"]["method"]
    if first["plan"] != second["plan"] or first["adapter_files"] != second["adapter_files"]:
        raise ValueError("Qualification requires the same frozen plan and reviewed adapter files")
    if first["environment"] != second["environment"]:
        raise ValueError("Qualification requires the same recorded executable environment")
    if first["runtime"] != "passed" or second["runtime"] != "passed" or method["missing"]:
        raise ValueError("Qualification requires two successful complete study runs")
    capability = method["capability"]
    if {row["capability"] for row in first["branches"]} != {capability}:
        raise ValueError("Qualify one capability per method, using its declared capability")
    checks = method["verification"]
    for observed, replayed in zip(first["branches"], second["branches"], strict=True):
        if not all([*observed["quantitative_checks"].values(), *replayed["quantitative_checks"].values()]):
            raise ValueError("An observation missed a declared quantitative gate")
        for key in checks["metrics"]:
            if not math.isclose(observed["result"]["metrics"][key], replayed["result"]["metrics"][key],
                                rel_tol=checks.get("replay_rtol", 1e-7),
                                abs_tol=checks.get("replay_atol", 1e-10)):
                raise ValueError(f"Replay differs outside tolerance for {key}")
    evidence = {"schema_version": 1, "method": method["id"], "capability": capability,
                "study_sha256": digest(Path(directory) / MANIFEST),
                "replay_sha256": digest(Path(rerun) / MANIFEST),
                "adapter_files": first["adapter_files"][capability],
                "scope": [row["decisions"] for row in first["plan"]["branches"]],
                "experimental_context": first["environment"],
                "verified_metrics": checks["metrics"]}
    if evidence["study_sha256"] == evidence["replay_sha256"]:
        raise ValueError("Qualification requires a new run")
    if registry is not None:
        registry.assert_qualification(capability, evidence["adapter_files"])
    target = _claim(destination)
    write(target / "qualification.json", evidence)
    qualified = method | {"status": "executable_verified", "execution_evidence": {
        "qualification_sha256": digest(target / "qualification.json"),
        "scope": ["Numerical replay within declared tolerances", "See qualification.json for executed decisions"]}}
    write(target / "method.json", qualified)
    skill_name = method["id"].replace(".", "-").replace("_", "-")[:64].rstrip("-")
    (target / "SKILL.md").write_text(
        f"---\nname: {skill_name}\ndescription: Execute the qualified method {method['id']} with RDE.\n"
        f"---\n\n# {method['title']}\n\n"
        f"Run `rde method {method['id']}` for decisions, sources and limits. "
        f"Use capability `{capability}` and the verified `study-spec.json` settings. "
        "See qualification.json for the coverage of the replay. Verify native outputs before drawing a conclusion.\n",
        encoding="utf-8")
    plan = first["plan"]
    replay_inputs = {}
    for key, item in plan["inputs"].items():
        source = inside(directory, item["path"])
        destination_path = target / item["path"]
        _snapshot_file(source, destination_path, item["sha256"])
        replay_inputs[key] = item
    branches = [{"id": branch["configuration"], "decisions": branch["decisions"]}
                for branch in plan["branches"] if branch["replicate"] == 1]
    write(target / "study-spec.json", {
        "schema_version": 1, "id": method["id"][:74] + "-reuse",
        "question": plan["question"], "method": method["id"], "mode": "human", "capability": capability,
        "inputs": replay_inputs, "sources": plan["sources"], "objectives": plan["objectives"],
        "timeout_seconds": plan["timeout_seconds"],
        "design": {"kind": "manual", "branches": branches, "seed": plan["branches"][0]["seed"],
                   "repetitions": plan["design"]["repetitions"], "max_branches": len(plan["branches"])},
    })
    if registry is not None:
        for kind, source in (("qualifications", target / "qualification.json"),
                             ("methods", target / "method.json")):
            owner = registry.root / kind
            owner.mkdir(parents=True, exist_ok=True)
            write(owner / (method["id"] + ".json"), read(source))
    return qualified
