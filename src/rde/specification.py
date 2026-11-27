from itertools import product
from math import ceil, prod
from pathlib import Path
from random import Random

from .io import read, valid_id, validate

MERGED = ("requirements", "decisions", "agent_decisions", "fixed", "inputs")


def _load(path, stack=()):
    path = Path(path).resolve(strict=True)
    if path in stack or len(stack) >= 32:
        raise ValueError("Research specification inheritance cycle or depth limit")
    data = validate("rds", read(path))
    data["inputs"] = {valid_id(key): item | {"path": str(path.parent / item["path"])}
                      for key, item in data.get("inputs", {}).items()}
    parent_path = data.pop("extends", None)
    if parent_path is None:
        return data
    parent = _load(path.parent / parent_path, (*stack, path))
    result = parent | data
    for key in MERGED:
        result[key] = parent.get(key, {}) | data.get(key, {})
    if any(result["fixed"][key] != value for key, value in parent.get("fixed", {}).items()):
        raise ValueError("An inherited fixed decision cannot be changed")
    return result


def _check_value(name, rule, value):
    kind = rule["type"]
    valid = {"integer": type(value) is int, "number": type(value) in (int, float),
             "string": type(value) is str, "boolean": type(value) is bool}
    if not valid[kind]:
        raise ValueError(f"{name} requires {kind}, got {value!r}")
    if "choices" in rule and value not in rule["choices"]:
        raise ValueError(f"{name} must be one of {rule['choices']}, got {value!r}")
    for key, comparison in (("min", lambda a, b: a >= b), ("max", lambda a, b: a <= b)):
        if key in rule and (kind not in {"integer", "number"} or not comparison(value, rule[key])):
            raise ValueError(f"{name} violates {key}={rule[key]}")


def _matches(when, values):
    return all(key in values and values[key] == value for key, value in when.items())


def _decisions(study, method, variation):
    rules = method["decisions"]
    defaults = {key: rule["default"] for key, rule in rules.items() if "default" in rule}
    method_fixed = {key: rule["fixed"] for key, rule in rules.items() if "fixed" in rule}
    fixed = study.get("fixed", {}) | method_fixed
    agent = study.get("agent_decisions", {})
    declared = study.get("decisions", {})
    if study.get("mode") in {"human", "fixed"} and agent:
        raise ValueError("The chosen study mode excludes agent decisions")
    if any(study["fixed"][key] != value for key, value in method_fixed.items()
           if key in study.get("fixed", {})):
        raise ValueError("A method's fixed decision cannot be changed")
    supplied = agent | declared | variation
    conflict = {key for key in supplied.keys() & fixed.keys() if supplied[key] != fixed[key]}
    if conflict:
        raise ValueError(f"Fixed decision conflict: {', '.join(sorted(conflict))}")
    values = defaults | supplied | fixed
    unknown = values.keys() - rules.keys()
    if unknown:
        raise ValueError(f"Unknown decision: {', '.join(sorted(unknown))}")
    for name, value in values.items():
        _check_value(name, rules[name], value)
    active = dict(values)
    pending = {name for name, rule in rules.items() if rule.get("active_if")}
    while pending:
        ready = sorted(name for name in pending if not (rules[name]["active_if"].keys() & pending))
        if not ready:
            raise ValueError("Cyclic decision activation")
        for name in ready:
            if rules[name]["active_if"].keys() - rules.keys():
                raise ValueError(f"Unknown activation dependency for {name}")
            if not _matches(rules[name]["active_if"], active):
                if name in supplied or name in fixed:
                    raise ValueError(f"Decision is inactive: {name}")
                active.pop(name, None)
        pending.difference_update(ready)
    for name, rule in rules.items():
        if rule.get("required") and _matches(rule.get("active_if", {}), active) and name not in active:
            raise ValueError(f"Required decision is missing: {name}")
    constraints = [*method.get("constraints", []), *study.get("constraints", [])]
    for rule in constraints:
        if _matches(rule["if"], active) and not _matches(rule["then"], active):
            raise ValueError(rule["message"])
    origins = {}
    for source, values in (("default", defaults), ("agent", agent), ("human", declared),
                           ("experiment", variation), ("fixed", fixed)):
        origins.update(dict.fromkeys(active.keys() & values.keys(), source))
    return active, origins


def _variations(design, baseline):
    kind = design.get("kind", "factorial")
    axes = design.get("axes", {})
    if kind == "stratified":
        ranges = design.get("ranges", {})
        count = design.get("samples", 0)
        if axes or design.get("branches") or not ranges or count < 1:
            raise ValueError("Stratified designs require continuous ranges and a sample count")
        generator = Random(design.get("seed", 0))
        levels = {}
        for key, bounds in sorted(ranges.items()):
            lower, upper = bounds["min"], bounds["max"]
            if not lower < upper:
                raise ValueError(f"Invalid continuous range for {key}")
            strata = list(range(count))
            generator.shuffle(strata)
            levels[key] = [lower * (1 - fraction) + upper * fraction
                           for fraction in ((index + 0.5) / count for index in strata)]
        combinations = (dict(zip(levels, values)) for values in zip(*levels.values(), strict=True))
        return ({"id": f"b{index:04d}", "decisions": values}
                for index, values in enumerate(combinations, start=1)), count, {}
    if "ranges" in design or "samples" in design:
        raise ValueError("Continuous ranges and sample counts require a stratified design")
    if kind == "manual":
        if axes or not design.get("branches"):
            raise ValueError("Manual designs require branches and no axes")
        return design["branches"], len(design["branches"]), {}
    if design.get("branches"):
        raise ValueError("Explicit branches require a manual design")
    for key, values in axes.items():
        valid_id(key)
        for index, value in enumerate(values):
            if value in values[:index]:
                raise ValueError(f"Duplicate level in axis: {key}")
    if kind == "ofat" and axes.keys() - baseline.keys():
        raise ValueError("OFAT requires a baseline for each varied decision")
    count = (prod(map(len, axes.values())) if kind == "factorial" else
             1 + sum(sum(value != baseline[key] for value in values) for key, values in axes.items()))
    if kind == "factorial":
        combinations = (dict(zip(axes, values)) for values in product(*axes.values()))
    else:
        combinations = iter([{}, *({key: value} for key, values in axes.items()
                                    for value in values if value != baseline[key])])
    return ({"id": f"b{index:04d}", "decisions": values}
            for index, values in enumerate(combinations, start=1)), count, axes


def compile_plan(specification, registry, *, bound_inputs=None):
    """Resolve a local specification or frozen workflow recipe into branches."""
    study = specification.copy() if isinstance(specification, dict) else _load(specification)
    if bound_inputs:
        existing = study.get("inputs", {})
        if conflict := existing.keys() & bound_inputs.keys():
            raise ValueError(f"Workflow bindings would override declared inputs: {sorted(conflict)}")
        study["inputs"] = existing | bound_inputs
    name = valid_id(study["id"])
    if not study.get("question") or not study.get("method"):
        raise ValueError("Resolved study requires question and method")
    method = registry.method(study["method"])
    if method["missing"]:
        raise ValueError(f"Method prerequisites missing: {', '.join(method['missing'])}")
    requirements = study.get("requirements", {}) | {"method": method["id"]}
    frozen_types = sorted({item["type"] for item in study.get("inputs", {}).values()})
    requirements["input_types"] = sorted(set(requirements.get("input_types", [])) | set(frozen_types))
    if "software" in study:
        requirements["software"] = study["software"]
    choices = registry.discover(requirements, question=study["question"])
    eligible = {item["id"]: item for item in choices if item["eligible"]}
    requested = study.get("capability")
    default = requested or next(iter(eligible), None)
    if default not in eligible:
        reasons = {item["id"]: item["reasons"] for item in choices if method["id"] in item["methods"]}
        raise ValueError(f"No eligible capability for {method['id']} ({requested or 'automatic'}): {reasons}")
    design = study.get("design", {})
    if study.get("mode") == "fixed" and (design.get("axes") or design.get("branches") or design.get("ranges")):
        raise ValueError("The fixed mode requires a single decision configuration")
    axes = design.get("axes", {})
    ranges = design.get("ranges", {})
    if (axes.keys() | ranges.keys()) - method["decisions"].keys():
        raise ValueError("Experiment references an unknown decision axis")
    for key, bounds in ranges.items():
        rule = method["decisions"][key]
        if rule["type"] != "number" or "choices" in rule:
            raise ValueError(f"A continuous numeric method decision is required for {key}")
        _check_value(key, rule, bounds["min"])
        _check_value(key, rule, bounds["max"])
    base = {key: rule["default"] for key, rule in method["decisions"].items() if "default" in rule}
    base |= study.get("agent_decisions", {}) | study.get("decisions", {}) | study.get("fixed", {})
    combos, total, axes = _variations(design, base)
    repetitions = design.get("repetitions", 1)
    maximum = design.get("max_branches", 128)
    keep = ceil(design.get("budget_percent", 100) / 100 * total)
    if keep < 1 or keep * repetitions > maximum:
        raise ValueError(f"Decision design schedules {keep * repetitions} runs with limit {maximum}")
    # Deterministic, spaced selection across the candidate list. Full factorial effects
    # are only interpreted when the complete design and all observations are available.
    selected = {index * total // keep for index in range(keep)}
    branches = []
    used = set()
    last = max(selected)
    for index, variation in enumerate(combos):
        if index > last:
            break
        if index not in selected:
            continue
        branch = valid_id(variation["id"])
        if branch in used:
            raise ValueError(f"Duplicate branch: {branch}")
        used.add(branch)
        capability = variation.get("capability", default)
        if capability not in eligible:
            raise ValueError(f"Branch {branch} refers to ineligible capability {capability}")
        if requested and capability != requested:
            raise ValueError("An explicit capability lock cannot be overridden in a branch")
        values, origins = _decisions(study, method, variation["decisions"])
        for repeat in range(repetitions):
            branches.append({"id": f"{branch}-r{repeat + 1}", "configuration": branch,
                             "replicate": repeat + 1, "seed": design.get("seed", 0) + repeat,
                             "capability": capability, "decisions": values, "origins": origins,
                             **({"agent": variation["agent"]} if "agent" in variation else {})})
    objectives = study.get("objectives", [])
    if len({metric["metric"] for metric in objectives}) != len(objectives):
        raise ValueError("Duplicate objective metrics")
    return {"schema_version": 1, "id": name, "question": study["question"],
            "mode": study.get("mode", "hybrid"), "method": method,
            "inputs": study.get("inputs", {}), "sources": study.get("sources", []),
            "requirements": requirements, "branches": branches, "objectives": objectives,
            "design": {"kind": design.get("kind", "factorial"), "axes": axes,
                       "candidate_configurations": total, "scheduled_configurations": keep,
                       "repetitions": repetitions, "budget_percent": design.get("budget_percent", 100),
                       **({"ranges": ranges, "sampling_seed": design.get("seed", 0),
                           "sampling_rule": "latin-hypercube-midpoint"} if ranges else {})},
            "timeout_seconds": study.get("timeout_seconds", 600),
            "selection": [{key: item[key] for key in ("id", "eligible", "reasons", "declared_policy_score",
                                                      "matched_terms")} for item in choices]}
