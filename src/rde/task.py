from pathlib import Path

from .io import read, validate, write
from .specification import compile_plan


def resolve_method(task, registry, *, bound_inputs=None):
    """Resolve a typed research task against live capabilities and sourced methods."""
    if "method" in task:
        return task
    if not task.get("question") or task.get("extends"):
        raise ValueError("New tasks require a question and cannot inherit before choosing a method")
    requirements = dict(task.get("requirements", {}))
    if "software" in task:
        requirements["software"] = task["software"]
    inputs = task.get("inputs", {}) | (bound_inputs or {})
    requirements["input_types"] = sorted(set(requirements.get("input_types", [])) |
                                         {item["type"] for item in inputs.values()})
    candidates = registry.discover(requirements, question=task["question"])
    options = []
    for capability in candidates:
        if not capability["eligible"] or task.get("capability", capability["id"]) != capability["id"]:
            continue
        if not capability["matched_terms"] and not {"operation", "domain", "method"}.intersection(requirements):
            continue
        for name in capability["methods"]:
            method = registry.methods.get(name)
            if method and not method["missing"] and requirements.get("method", name) == name:
                options.append((capability, method))
    if not options:
        raise ValueError("No executable method matches. Supply a typed operation or import a sourced method.")
    capability, method = options[0]
    if len(options) > 1:
        other, alternative = options[1]
        if (alternative["id"] != method["id"] and
                set(other["matched_terms"]) == set(capability["matched_terms"])):
            raise ValueError(f"Method choice is ambiguous: {method['id']} or {alternative['id']}")
    return {"mode": "agent"} | task | {"method": method["id"]}


def plan_task(source, registry, output=None):
    """Resolve a typed task, including capability and method discovery."""
    path = Path(source).resolve(strict=True)
    task = validate("rds", read(path))
    if "method" in task:
        return compile_plan(path, registry)
    if output is None:
        raise ValueError("Provide --out to save the selected method as a runnable study specification")
    task = resolve_method(task, registry)
    task["inputs"] = {key: item | {"path": str((path.parent / item["path"]).resolve(strict=True))}
                      for key, item in task.get("inputs", {}).items()}
    output = Path(output)
    if output.exists():
        raise ValueError("Choose a new plan destination")
    write(output, task)
    return compile_plan(output, registry)
