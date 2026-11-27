"""Executable manuscript-writing decisions and scoped evaluation criteria."""

from .io import SCHEMAS, read, validate

ROLES = ("abstract", "introduction", "methods", "results", "discussion", "conclusion")


def writing_catalog():
    """Expose the cross-cutting standards independently of a selected solver."""
    return read(SCHEMAS / "writing-standards.json")


def resolve_writing_policy(config):
    """Expand a writing preset, then apply and validate explicit controls."""
    validate("writing-policy", config)
    data = writing_catalog()
    selected = config.get("preset", "standard")
    preset = data["presets"][selected]
    overrides = config.get("sections", {})
    sections = {}
    for role in ROLES:
        settings = preset["sections"][role] | overrides.get(role, {})
        lower, upper = settings["additional_words"]
        if lower > upper:
            raise ValueError(f"{role}: minimum additional words exceeds maximum")
        sections[role] = settings
    return {
        "schema_version": 1,
        "preset": selected,
        "citation_granularity": config.get("citation_granularity", "paragraph"),
        "repair_budget": config.get("repair_budget", 3),
        "scope": "evidence_bound",
        "sections": sections,
    }
