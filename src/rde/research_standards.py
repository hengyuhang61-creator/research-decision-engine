"""Source-located, typed controls for reproducible native research."""
from .engine import verify
from .io import SCHEMAS, read
from .registry import BUILTINS
from .specification import _check_value


def parameter_catalog():
    catalog = read(SCHEMAS / "research-standards.json")
    methods = {method["id"]: method for path in BUILTINS.glob("*/method*.json")
               if (method := read(path))}
    for key, entry in catalog["parameters"].items():
        entry["id"] = key
        entry.setdefault("dependencies", {})
        entry.setdefault("conflicts", [])
        if mapping := entry.get("native"):
            method = methods[mapping["method"]]
            rule = method["decisions"][mapping["setting"]]
            entry |= {"scope": [method["id"]], "type": rule["type"], "default": rule.get("default"),
                      "description": rule["meaning"], "sources": method["sources"],
                      "dependencies": rule.get("active_if", {}),
                      "conflicts": ["User lock, explicit study value or experiment axis"],
                      "choices": rule.get("choices"),
                      "range": rule.get("choices", [rule.get("min"), rule.get("max")])}
            entry["observation"] = f"branches[].decisions.{mapping['setting']}"
            entry["readback"] = entry.get("metrics") or [entry["observation"]]
    return catalog


def apply_native_standards(task, settings):
    """Resolve typed controls while preserving fixed values and experimental axes."""
    if not settings:
        return task, []
    parameters = parameter_catalog()["parameters"]
    aggregate = "validation.precision-profile"
    direct = {}
    receipts = []
    if aggregate in settings:
        value = settings[aggregate]
        choices = parameters[aggregate]["variants"].get(task.get("method"), {})
        if not isinstance(value, str) or value not in choices:
            raise ValueError("Precision profile is unavailable for this method or value")
        direct.update(choices[value])
        receipts.append({"id": aggregate, "value": value, "mapped": choices[value]})
    for key, value in settings.items():
        if key == aggregate:
            continue
        entry = parameters.get(key, {})
        native = entry.get("native")
        if not native or native["method"] != task.get("method"):
            raise ValueError(f"Standard {key!r} has no execution mapping for this method")
        bounds = entry["range"]
        rule = {"type": entry["type"]}
        if entry["type"] == "string" or entry.get("choices"):
            rule["choices"] = bounds
        elif entry["type"] in {"number", "integer"}:
            rule |= {key: limit for key, limit in zip(("min", "max"), bounds) if limit is not None}
        _check_value(key, rule, value)
        setting = native["setting"]
        direct[setting] = value
        receipts.append({"id": key, "value": value, "mapped": {setting: value}})
    design = task.get("design", {})
    varied = design.get("axes", {}).keys() | design.get("ranges", {}).keys()
    varied |= {key for branch in design.get("branches", []) for key in branch["decisions"]}
    for setting, value in direct.items():
        if setting in varied or any(setting in task.get(group, {}) and task[group][setting] != value
                                    for group in ("fixed", "decisions")):
            raise ValueError(f"Standard conflicts with an explicit study value or experiment axis: {setting}")
    return task | {"decisions": task.get("decisions", {}) | direct}, receipts


def standard_observations(parameter=None, directory=None):
    """Read source observations and, optionally, a verified study's actual settings and outputs."""
    catalog = parameter_catalog()
    if parameter is not None and parameter not in catalog["parameters"]:
        raise ValueError(f"Unknown research standard {parameter!r}")
    result = {"published": [item for item in catalog["observations"] if parameter in (None, item["parameter"])],
              "run": {}}
    if directory is None:
        return result
    study = verify(directory)
    for key, entry in catalog["parameters"].items():
        mapping = entry.get("native", {})
        if mapping.get("method") != study["plan"]["method"]["id"] or parameter not in (None, key):
            continue
        rows = []
        for branch in study["branches"]:
            metrics = branch.get("result", {}).get("metrics", {})
            rows.append({"branch": branch["id"], "runtime": branch["runtime"],
                         "decision": branch["decisions"].get(mapping["setting"]),
                         "observed": {k: metrics[k] for k in entry.get("metrics", []) if k in metrics},
                         "checks": branch.get("quantitative_checks", {})})
        result["run"][key] = rows
    return result
