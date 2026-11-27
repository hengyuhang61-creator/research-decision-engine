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
        sentence = settings.get("mean_sentence_words")
        if sentence and sentence[0] > sentence[1]:
            raise ValueError(f"{role}: minimum mean sentence length exceeds maximum")
        sections[role] = settings
    return {
        "schema_version": 1,
        "preset": selected,
        "citation_granularity": config.get("citation_granularity", "paragraph"),
        **({"claim_layout": config["claim_layout"]} if "claim_layout" in config else {}),
        "repair_budget": config.get("repair_budget", 3),
        "scope": "evidence_bound",
        "sections": sections,
    }


def align_writing_policy(config, reference, role, *, discipline=None, article_type=None, venue=None):
    """Use the exact cohort's measured percentiles as an optional sentence-length target."""
    from .writing_calibration import lookup_writing_reference
    resolve_writing_policy(config)
    if role not in ROLES:
        raise ValueError("Choose a generated manuscript section")
    observation = lookup_writing_reference(reference, role, discipline=discipline, article_type=article_type,
                                           venue=venue, metric="mean_sentence_words")
    if observation["status"] != "descriptive":
        return {"status": "ABSTAINED", "reference": observation}
    quantiles = observation["measurement"]["train_quantiles"]
    settings = config.get("sections", {})
    adjusted = config | {"sections": settings | {role: settings.get(role, {}) | {
        "mean_sentence_words": [quantiles["p10"], quantiles["p90"]]}}}
    resolve_writing_policy(adjusted)
    return {"status": "ALIGNED", "reference": observation, "configuration": adjusted}
