"""Orchestrate evidence-gated RDE studies and pass hash-bound files between them."""
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from .engine import run, verify
from .io import digest, inside, read, valid_id, validate, write
from .specification import _load, compile_plan
from .task import resolve_method


def _dependencies(step):
    return (set(step.get("after", []))
            | {item["step"] for item in step.get("bindings", {}).values()}
            | ({step["when"]["step"]} if "when" in step else set()))


def _load_workflow(source):
    path = Path(source).resolve(strict=True)
    data = validate("workflow", read(path))
    valid_id(data["id"])
    steps = {valid_id(item["id"]): item for item in data["steps"]}
    if len(steps) != len(data["steps"]):
        raise ValueError("Duplicate workflow step")
    graph = {key: _dependencies(step) for key, step in steps.items()}
    if unknown := set().union(*graph.values()) - steps.keys():
        raise ValueError(f"Unknown workflow dependencies: {sorted(unknown)}")
    try:
        tuple(TopologicalSorter(graph).static_order())
    except CycleError as error:
        raise ValueError("Workflow contains a dependency cycle") from error
    return path, data, steps, graph


def _recipes(path, steps):
    recipes = {}
    for item in steps.values():
        for name in (item["study"], *item.get("fallbacks", [])):
            if Path(name).is_absolute() or Path(name).drive:
                raise ValueError("Workflow study paths must be relative to the workflow file")
            data = _load(path.parent / name)
            for source in data["inputs"].values():
                location = Path(source["path"]).resolve(strict=True)
                checksum = digest(location)
                if source.get("sha256", checksum) != checksum:
                    raise ValueError(f"Static input checksum does not match in {name}")
                source["path"] = str(location)
                source["sha256"] = checksum
            recipes[name] = data
    return recipes


@contextmanager
def _lock(directory):
    with (directory / ".workflow.lock").open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError("Another process owns this workflow checkpoint") from error
        else:
            import fcntl
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise ValueError("Another process owns this workflow checkpoint") from error
        yield


def _attempt_path(root, attempt):
    path = inside(root, attempt["path"] + "/study.json")
    if digest(path) != attempt["study_sha256"]:
        raise ValueError(f"Study manifest hash mismatch: {attempt['path']}")
    return path.parent


def _checks(study, limits):
    scoped = [branch.get("result", {}).get("metrics", {}) for branch in study["branches"]]
    return {name: all(name in row and rule.get("min", float("-inf")) <= row[name]
                      <= rule.get("max", float("inf")) for row in scoped)
            for name, rule in limits.items()}


def _accepted(study, gates):
    return (study["runtime"] == "passed" and all(gates.values())
            and all(all(row["quantitative_checks"].values()) for row in study["branches"]))


def _execute(root, step, recipes, prior, registry, start):
    if "when" in step:
        gate = step["when"]
        upstream = prior[gate["step"]]["attempts"][-1]
        study = verify(_attempt_path(root, upstream))
        check = _checks(study, {gate["metric"]: gate["bounds"]})
        if not check[gate["metric"]]:
            return {"status": "skipped", "reason": f"Condition not met: {gate['metric']}", "attempts": []}
    bound = {}
    for key, binding in step.get("bindings", {}).items():
        upstream = prior[binding["step"]]["attempts"][-1]
        artifact = binding["artifact"]
        path = inside(_attempt_path(root, upstream), artifact)
        parent_study = verify(_attempt_path(root, upstream))
        if artifact not in parent_study["files"]:
            raise ValueError(f"Artifact absent from producer inventory: {artifact}")
        bound[valid_id(key)] = {"path": str(path), "type": binding["type"],
                                "sha256": parent_study["files"][artifact],
                                "source": f"{binding['step']}/{artifact}"}
    attempts = []
    choices = [step["study"]] * step.get("attempts", 1) + step.get("fallbacks", [])
    for number, recipe in enumerate(choices, start=start):
        relative = f"steps/{step['id']}/attempt-{number:03d}"
        directory = root / relative
        obs = {"path": relative, "recipe": recipe,
               "bindings": {key: {k: v for k, v in item.items() if k != "path"} for key, item in bound.items()}}
        try:
            specification = resolve_method(recipes[recipe], registry, bound_inputs=bound)
            plan = compile_plan(specification, registry, bound_inputs=bound)
            study = run(plan, directory, registry)
            checks = _checks(study, step.get("accept", {}))
            obs.update(runtime=study["runtime"], gates=checks, accepted=_accepted(study, checks),
                       study_sha256=digest(directory / "study.json"))
        except (ValueError, OSError) as error:
            obs.update(runtime="error", error=str(error), accepted=False)
        attempts.append(obs)
        if obs["accepted"]:
            return {"status": "passed", "attempts": attempts}
    return {"status": "failed", "attempts": attempts}


def verify_workflow(directory):
    """Check every finalized attempt and its linkage to the workflow checkpoint."""
    root = Path(directory).resolve(strict=True)
    state = read(inside(root, "workflow-report.json"))
    for member, key in (("workflow.json", "definition_sha256"), ("recipes.json", "recipes_sha256")):
        if digest(inside(root, member)) != state[key]:
            raise ValueError(f"Workflow checksum mismatch: {member}")
    definition = validate("workflow", read(root / "workflow.json"))
    steps = {step["id"]: step for step in definition["steps"]}
    if definition["id"] != state["id"] or state["steps"].keys() - steps.keys():
        raise ValueError("Workflow checkpoint IDs do not match its definition")
    verified = {}
    for step, row in state["steps"].items():
        accepted = []
        for attempt in row["attempts"]:
            if "study_sha256" not in attempt:
                if attempt.get("accepted"):
                    raise ValueError(f"Accepted attempt has no verified study: {step}")
                continue
            study = verify(_attempt_path(root, attempt))
            gates = _checks(study, steps[step].get("accept", {}))
            if gates != attempt["gates"] or _accepted(study, gates) != attempt["accepted"]:
                raise ValueError(f"Workflow gate receipt does not match its study: {step}")
            if attempt["accepted"]:
                accepted.append(study)
        if row["status"] == "passed":
            if len(accepted) != 1 or not row["attempts"][-1]["accepted"]:
                raise ValueError(f"Passed step lacks one accepted final attempt: {step}")
            verified[step] = accepted[0]
        elif accepted:
            raise ValueError(f"Inconsistent workflow acceptance: {step}")
    for step, row in state["steps"].items():
        for attempt in row["attempts"]:
            expected = {}
            for key, binding in steps[step].get("bindings", {}).items():
                source, artifact = binding["step"], binding["artifact"]
                if source not in verified or artifact not in verified[source]["files"]:
                    raise ValueError(f"Missing verified binding producer: {step}/{key}")
                expected[key] = {"type": binding["type"], "sha256": verified[source]["files"][artifact],
                                 "source": f"{source}/{artifact}"}
            if attempt["bindings"] != expected:
                raise ValueError(f"Workflow binding receipt does not match the producer: {step}")
        if step in verified:
            inputs = verified[step]["plan"]["inputs"]
            for key, binding in row["attempts"][-1]["bindings"].items():
                if key not in inputs or any(inputs[key].get(field) != value for field, value in binding.items()):
                    raise ValueError(f"Workflow binding does not match the consumer input: {step}/{key}")
    return state


def run_workflow(source, directory, registry, *, jobs=1, resume=False):
    """Run a checked DAG. Resume verifies completed steps and keeps their outputs."""
    if not 1 <= jobs <= 16:
        raise ValueError("jobs must be between 1 and 16")
    path, definition, steps, graph = _load_workflow(source)
    recipes = _recipes(path, steps)
    root = Path(directory).resolve()
    if not resume:
        root.mkdir(parents=True, exist_ok=False)
    with _lock(root):
        checkpoint = root / "workflow-report.json"
        if resume:
            state = verify_workflow(root)
            if read(root / "workflow.json") != definition or read(root / "recipes.json") != recipes:
                raise ValueError("Workflow inputs changed. Start a new workflow directory.")
        else:
            write(root / "workflow.json", definition)
            write(root / "recipes.json", recipes)
            state = {"id": definition["id"], "definition_sha256": digest(root / "workflow.json"),
                     "recipes_sha256": digest(root / "recipes.json"), "steps": {}, "status": "running"}
            write(checkpoint, state)
        prior = state["steps"]
        pending = set(steps) - prior.keys()
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            while pending:
                ready = sorted(key for key in pending if graph[key] <= prior.keys())
                if not ready:
                    raise ValueError("Checkpoint is inconsistent with the workflow graph")
                futures = {}
                for key in ready:
                    blocked = [name for name in sorted(graph[key]) if prior[name]["status"] != "passed"]
                    if blocked:
                        prior[key] = {"status": "skipped", "reason": f"Dependency unavailable: {blocked}",
                                      "attempts": []}
                    else:
                        attempts_dir = root / "steps" / key
                        used = [int(p.name[8:]) for p in attempts_dir.glob("attempt-*")
                                if p.name[8:].isdigit()]
                        futures[key] = pool.submit(_execute, root, steps[key], recipes, dict(prior),
                                                   registry, 1 + max(used, default=0))
                for key, future in futures.items():
                    try:
                        prior[key] = future.result()
                    except (OSError, ValueError) as error:
                        prior[key] = {"status": "failed", "reason": str(error), "attempts": []}
                    write(checkpoint, state)
                pending.difference_update(ready)
                write(checkpoint, state)
        state["status"] = "has_failures" if any(row["status"] == "failed" for row in prior.values()) else "passed"
        write(checkpoint, state)
        return state
