"""Portable research and manuscript controls with explicit execution mappings."""

from copy import deepcopy

from .io import SCHEMAS, read, validate


def parameter_registry():
    from .research_standards import parameter_catalog
    return read(SCHEMAS / "research-decision-parameters.json") | {"ontology": parameter_catalog()}


def map_decisions(config, registry=None):
    """Resolve native method settings and separate verified presentation controls."""
    validate("paper-decision", config)
    settings = config.get("controls", {})
    requirements = dict(config.get("requirements", {}))
    domain = config.get("domain")
    if domain and domain != "auto":
        requirements["domain"] = domain
    task = {"schema_version": 1, "id": config["id"], "question": config["question"],
            "mode": config["mode"]}
    for key in ("method", "inputs", "fixed", "software", "capability", "decisions", "design"):
        if key in config:
            task[key] = deepcopy(config[key])
    if requirements:
        task["requirements"] = requirements
    if registry is not None and not task.get("method"):
        from .task import resolve_method

        task = resolve_method(task, registry)
    preset = settings.get("numerical_precision")
    if preset:
        presets = parameter_registry()["parameters"]["numerical_precision"]["by_method"]
        if task.get("method") not in presets:
            raise ValueError("This numerical precision preset needs a supported native method")
        chosen = presets[task["method"]][preset]
        task["decisions"] = chosen | task.get("decisions", {})
        if any(key in task.get("fixed", {}) and task["fixed"][key] != value
               for key, value in task["decisions"].items()):
            raise ValueError("Precision preset conflicts with a fixed decision")
    if "configuration_budget_percent" in settings:
        task["design"] = task.get("design", {}) | {"budget_percent": settings["configuration_budget_percent"]}
    from .research_standards import apply_native_standards
    task, mappings = apply_native_standards(task, config.get("standards", {}))
    validate("rds", task)
    layout_keys = ("columns", "text_pt", "digits")
    figure_keys = ("width_mm", "height_mm", "font_pt", "line_pt", "grid", "x_scale", "y_scale")
    return {
        "schema_version": 1, "goal": config["goal"], "task": task,
        **({"standard_mappings": mappings} if mappings else {}),
        **({"publication": config["publication"]} if "publication" in config else {}),
        "paper": {"layout": {k: settings[k] for k in layout_keys if k in settings},
                  "figure": {k: settings[k] for k in figure_keys if k in settings}},
        "reference_targets": {key: settings[key] for key in ("formula_density_percentile", "mean_sentence_words")
                              if key in settings},
        "experimental_controls": {key: settings[key] for key in ("exploration", "criticality", "innovation")
                                  if key in settings},
    }


def configure_manuscript(manuscript, decision):
    """Apply output-only overrides to a record with frozen observations."""
    return manuscript | {
        "layout": manuscript["layout"] | decision["paper"]["layout"],
        "figure": manuscript["figure"] | decision["paper"]["figure"],
    }
