"""Bind measured writing changes to existing manuscript evidence and structure."""
from .io import validate
from .writing_atlas import control_writing


def apply_writing(manuscript, writing_sections, policy, **metadata):
    """Replace authored text blocks while preserving the study, citations, equations and assets."""
    validate("manuscript", manuscript)
    report = control_writing(writing_sections, policy, **metadata)
    if not report["met"]:
        raise ValueError("Writing targets were not met")
    sections = []
    replacements = report["sections"]
    if replacements.keys() - {section["id"] for section in manuscript["sections"]}:
        raise ValueError("Writing variant refers to an unknown manuscript section")
    for section in manuscript["sections"]:
        role = section["id"]
        if role not in replacements:
            sections.append(section)
            continue
        texts = [block["text"] for block in section["blocks"] if "text" in block]
        if texts != [item["variants"]["full"] for item in writing_sections[role]]:
            raise ValueError(f"Authored full text differs from manuscript section {role}")
        selected = iter(replacements[role])
        blocks = [block | {"text": next(selected)} if "text" in block else block
                  for block in section["blocks"]]
        sections.append(section | {"blocks": blocks})
    return manuscript | {"sections": sections}, report
