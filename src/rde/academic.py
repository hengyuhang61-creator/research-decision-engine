"""Resolve academic standards, task paths and live capability candidates."""
import re

from .academic_evidence import inspect_evidence, STAGE_KINDS, task_fingerprint
from .io import SCHEMAS, read, validate
from .registry import executable

TIER_DEPTH = {"compact": "key reasoning", "standard": "complete reasoning", "audit": "auditable reasoning"}
DEFAULT_APPROACH = {
    "documentary": "documentary", "design": "engineering_design",
    "experiment": "experiment", "systematic": "systematic",
}
APPROACH = {
    "documentary": ["theory", "synthesis"], "systematic": ["data", "analysis", "validation", "synthesis"],
    "theoretical": ["theory", "derivation", "validation"],
    "data": ["data", "analysis", "validation"],
    "experiment": ["data", "experiment", "analysis", "validation"],
    "simulation": ["model", "simulation", "analysis", "validation"],
    "engineering_design": ["theory", "model", "validation"],
    "replication": ["data", "analysis", "validation"],
}
ACTIONS = {
    "understand": "Confirm the output, intended audience and available material.",
    "standards": "Find the official brief, rubric, degree policy or applicable author instructions.",
    "literature": "Retrieve relevant primary sources and locate the supporting passages.",
    "question": "Define the question, comparisons and success criteria.",
    "theory": "State assumptions and explain how the relevant theory applies.",
    "derivation": "Record each derivation, applicable conditions and an independent check.",
    "data": "Obtain original data or build a traceable study-selection record.",
    "model": "Record the model, assumptions, units, settings and native artifact.",
    "experiment": "Use real experimental records, methods, conditions and uncertainty.",
    "simulation": "Run the native solver with recorded model, version and settings.",
    "analysis": "Run the applicable analysis against traceable inputs.",
    "validation": "Evaluate the declared criteria with applicable independent evidence.",
    "synthesis": "Compare source findings and explain the limits of their combined evidence.",
    "figure": "Generate figures from traceable data and record the procedure.",
    "writing": "Compose from the available evidence and mark interpretations and limitations.",
    "references": "Resolve reference identity and verify its relationship to the text.",
    "layout": "Render with the applicable template and inspect the requested outputs.",
    "delivery": "Inspect the received deliverables against the task specification.",
}
ALTERNATIVES = {
    "standards": "Ask for the original brief or official policy when the public source cannot resolve applicability.",
    "literature": "Try official repositories, a different index or a locally available full text.",
    "simulation": "Check the native handoff path or find an approved solver with equivalent capability. Retain the failed log.",
    "experiment": "Request the original lab records. A changed study design requires an explicit task revision.",
    "data": "Locate a traceable equivalent dataset or withhold the data-dependent conclusion.",
    "layout": "Try an available approved renderer for the required format and retain the original format constraints.",
}
PIPELINE_STEPS = {
    "search-literature": {"stages": ["literature"], "input": "Public scholarly query",
                          "output": "Discovery metadata requiring source retrieval",
                          "entry": "rde literature QUERY or MCP search_papers"},
    "read-paper-evidence": {"stages": ["literature", "theory"], "input": "DOI or arXiv identifier",
                            "output": "Located original passages when available",
                            "entry": "rde acquire-paper ID --full-text --out FILE or MCP acquire_paper_evidence"},
    "publication-render": {"stages": ["layout"], "input": "Manuscript specification and evidence assets",
                           "output": "Rendered publication and integrity manifest",
                           "entry": "rde publication render MANUSCRIPT OUTPUT or MCP publish_study_manuscript",
                           "command": "pandoc"},
}
STRUCTURES = {
    "documentary": ["Question and scope", "Source selection", "Thematic analysis", "Synthesis and limits", "References"],
    "systematic": ["Question and protocol", "Search and selection", "Appraisal and synthesis", "Limits", "References"],
    "engineering_design": ["Requirements", "Methods and alternatives", "Design and results", "Verification", "References"],
    "theoretical": ["Question and assumptions", "Derivation or proof", "Checks and implications", "References"],
}
RESEARCH_STRUCTURE = ["Question", "Methods", "Results", "Discussion and limits", "References"]
PUBLICATION_FORMATS = {"docx", "pdf", "html", "quarto", "slides"}
REGISTRY_STEPS = {
    "simulate": "simulation", "design": "model", "model": "model", "fit": "analysis",
    "solve": "analysis", "analyze": "analysis", "plot": "figure", "validate": "validation",
    "verify": "validation", "derive": "derivation",
    "linear-least-squares": "analysis", "nonlinear-least-squares": "analysis",
    "certified-regression-benchmark": "analysis", "ode-integration": "simulation",
}


def academic_standards():
    return validate("academic-atlas", read(SCHEMAS / "academic-atlas.json"))


REQUEST_PATTERNS = {
    "course_paper": r"课程.{0,12}的论文|paper for (?:my|a|the) course",
}
INDEXED_JOURNAL_REQUEST = re.compile(r"(?<![a-z])(?:sci|scie|ssci)\s*(?:期刊\s*)?论文")
FLUENT_REQUEST = re.compile(r"(?:使用|用|在)\s*(?:ansys\s+)?fluent(?![a-z]).{0,35}(?:研究|仿真|模拟|计算|求解)"
                            r"|(?:use|run) (?:ansys )?fluent\b.{0,50}(?:model|simulat|study|solv)", re.I)
BENCHMARK_REQUEST = re.compile(
    r"\b(?:recompute|recalculate|reproduce)\b.{0,80}\b(?:nist|benchmark|published|certified)\b"
    r"|(?:复算|重算|复现).{0,35}(?:nist|原文|基准|认证值)", re.I)


def _classify(task, types):
    if task.get("task_type"):
        return task["task_type"], [], "explicit"
    request = task["request"].casefold()
    matches = []
    for key, profile in types.items():
        for alias in profile["aliases"]:
            pattern = re.escape(alias)
            if alias.isascii():
                pattern = r"\b" + pattern + r"\b"
            matches.extend((match.start(), match.end(), key) for match in re.finditer(pattern, request))
    # Ignore shorter phrases within a more specific classification.
    candidates = sorted({key for start, end, key in matches if not any(
        left <= start and end <= right and (left, right) != (start, end) for left, right, _ in matches)})
    candidates = sorted(set(candidates) | {key for key, pattern in REQUEST_PATTERNS.items() if re.search(pattern, request)})
    if not candidates and FLUENT_REQUEST.search(request):
        return "engineering_report", ["engineering_report"], "provisional_from_solver_request"
    if not candidates and BENCHMARK_REQUEST.search(request):
        return "replication_study", ["replication_study"], "provisional_from_benchmark_request"
    if (not candidates and INDEXED_JOURNAL_REQUEST.search(request)
            and any(item["kind"] == "dataset" for item in task.get("available_inputs", []))):
        return "journal_research_article", ["journal_research_article"], "provisional_from_research_materials"
    if len(candidates) == 1:
        return candidates[0], candidates, "inferred_from_request"
    return None, candidates, "needs_type"


def _scope_equal(scope, context):
    return all(context.get(key, "").strip().casefold() == value.strip().casefold()
               for key, value in scope.items() if key != "task_types")


def _default(value, basis, meaning, adjustment, **extra):
    return {"value": value, "basis": basis, "meaning": meaning, "adjustment": adjustment, **extra}


def _standards(task, kind, atlas):
    context = dict(task.get("context", {}))
    if "school" in context and "institution" not in context:
        context["institution"] = context["school"]
    selected = set(task.get("standard_ids", []))
    records = {row["id"]: row for row in atlas["records"]}
    if len(records) != len(atlas["records"]):
        raise ValueError("Academic standards contain duplicate identifiers")
    if selected - records.keys():
        raise ValueError("Unknown academic standards: " + ", ".join(sorted(selected - records.keys())))
    matches, rejected, conflicts = [], [], []
    settings = {
        "target_body_pages": _default(None, "automatic", "Length follows the task brief and evidence", "Use an official range when available"),
        "reference_count": _default(None, "automatic", "Select enough sources for coverage and substantiation", "Use official limits when available"),
        "section_structure": _default(None, "automatic", "Use the task type and official structure when available", "Adjust to the actual argument and brief"),
        "citation_style": _default(None, "automatic", "Resolve style from the task or venue standards", "Use an applicable recognized style"),
        "language": _default(context.get("language"), "task_context" if context.get("language") else "automatic",
                             "Language of the requested deliverable", "Follow the brief or the user's choice"),
        "review_detail": _default(TIER_DEPTH[task.get("tier", "standard")], "engineering_fallback",
                                  "Detail of the reasoning exposed for review", "compact, standard or audit",
                                  limitations=["Qualitative workflow choice without scientific calibration"]),
    }
    for row in records.values():
        scope = row["scope"]
        task_match = kind is not None and kind in scope.get("task_types", [])
        scope_match = task_match and _scope_equal(scope, context)
        specific = any(key != "task_types" for key in scope)
        applies = row["kind"] == "requirement" and scope_match and (specific or row["id"] in selected)
        if task_match:
            matches.append(row | {"applicability": "applied" if applies else "reference"})
        if row["id"] in selected and not scope_match:
            rejected.append(row["id"])
        if not applies:
            continue
        for entry in row.get("defaults", []):
            key, value = entry["parameter"], entry["value"]
            sources = settings.get(key, {}).get("sources", [])
            if sources and settings[key]["value"] != value:
                conflicts.append({"parameter": key, "kind": "authority_conflict", "sources": [*sources, row["id"]],
                                  "values": [settings[key]["value"], value]})
                continue
            settings[key] = _default(value, "scoped_requirement", entry["meaning"], entry["adjustment"],
                                     sources=[*sources, row["id"]], scope=scope, sample=row["sample"],
                                     method=row["method"], limitations=row["limitations"])
    for key, requested in task.get("overrides", {}).items():
        if settings.get(key, {}).get("basis") == "scoped_requirement":
            if requested != settings[key]["value"]:
                conflicts.append({"parameter": key, "kind": "override_conflict", "requested": requested,
                                  "official": settings[key]["value"], "sources": settings[key]["sources"]})
        else:
            settings[key] = _default(requested, "explicit_user", "User-specified control", "Change in the task configuration")
    return settings, matches, rejected, conflicts


def _approach(task, profile):
    if task.get("study_approach"):
        return task["study_approach"], "explicit"
    if profile.get("path") in {"research", "design", "replication"} and FLUENT_REQUEST.search(task["request"]):
        return "simulation", "requested_solver"
    inputs = {item["kind"] for item in task.get("available_inputs", [])}
    group = profile.get("path")
    if group in DEFAULT_APPROACH:
        return DEFAULT_APPROACH[group], "task_type_default"
    if group in {"research", "replication"}:
        if "experiment_records" in inputs:
            return "experiment", "recorded_inputs"
        if "dataset" in inputs:
            return "data", "recorded_inputs"
    if group == "replication":
        return "replication", "task_type_default"
    return None, "needs_approach"


def _capabilities(task, registry, inventory):
    declared = validate("capability-inventory", inventory) if inventory is not None else {}
    bindings = declared.get("bindings", {})
    requirements = dict(task.get("capability_requirements", {}))
    if FLUENT_REQUEST.search(task["request"]):
        requirements.setdefault("simulation", {"software": "Fluent"})
    preferred = task.get("preferred_capabilities", [])
    options = []
    for key, row in PIPELINE_STEPS.items():
        command = row.get("command")
        options.append({"id": key, "source": "rde", **row,
                        "availability": "available" if not command or executable(command) else "missing_dependency"})
    if registry is not None:
        matching = {stage: {item["id"] for item in registry.discover(criteria) if item["eligible"]}
                    for stage, criteria in requirements.items()}
        for row in registry.discover(question=task["request"]):
            key = row["id"]
            stages = sorted({REGISTRY_STEPS[item] for item in row["operations"] if item in REGISTRY_STEPS} |
                            {stage for stage, ids in matching.items() if key in ids})
            selectable = [stage for stage in stages if
                          (stage in matching and key in matching[stage]) or
                          (stage not in matching and (key in preferred or row["matched_terms"]))]

            if stages:
                options.append({"id": key, "source": "rde_registry", "stages": stages,
                                "entry": "rde method METHOD then rde plan and rde run",
                                "methods": row["methods"], "input": row["input_types"], "output": row["output_types"],
                                "selectable_stages": selectable,
                                "availability": "available" if row["eligible"] else "missing_dependency",
                                "reasons": row["reasons"]})
    for server in declared.get("mcp_servers", []):
        for tool in server["tools"]:
            key = f"{server['id']}:{tool['name']}"
            options.append({"id": key, "source": "mcp", "locator": server.get("source", server["id"]),
                            "stages": bindings.get(key, []), "entry": f"Host MCP tools/call {tool['name']}",
                            "description": tool.get("description", ""), "input": tool["inputSchema"],
                            "output": tool.get("outputSchema"), "availability": "host_advertised"})
    for skill in declared.get("skills", []):
        key = f"skill:{skill['name']}"
        options.append({"id": key, "source": "agent_skill", "locator": skill["locator"],
                        "stages": bindings.get(key, []), "entry": "Load the reviewed SKILL.md through the host",
                        "description": skill["description"], "availability": "host_advertised"})
    for command in declared.get("commands", []):
        key = f"command:{command}"
        options.append({"id": key, "source": "local_command", "locator": command,
                        "stages": bindings.get(key, []), "entry": "Review and call via the host",
                        "availability": "available" if executable(command) else "missing_dependency"})
    keys = [row["id"] for row in options]
    if len(set(keys)) != len(keys) or set(bindings) - set(keys):
        raise ValueError("Duplicate capability or binding to a missing capability")
    options.sort(key=lambda row: (row["availability"] == "missing_dependency",
                                  preferred.index(row["id"]) if row["id"] in preferred else len(preferred)))
    # External tools use host stage bindings. For an explicitly constrained stage,
    # require an explicit host choice unless the registry could check the constraints.
    for row in options:
        if "selectable_stages" not in row:
            row["selectable_stages"] = [stage for stage in row["stages"]
                                        if stage not in requirements or row["id"] in preferred]
    return options


def _path(task, approach, evidence, capabilities, authority_required, deliverables):
    required = ["understand", "standards", "literature", "question"]
    required.extend(APPROACH.get(approach, []))
    if "figure" in deliverables:
        required.append("figure")
    required.extend(["writing", "references"])
    if PUBLICATION_FORMATS.intersection(deliverables):
        required.append("layout")
    required.append("delivery")
    steps = []
    for stage in required:
        rows = [row for row in evidence["receipts"] if row["stage"] == stage]
        done = [row["id"] for row in rows if row["status"] == "completed"
                and row["kind"] in STAGE_KINDS[stage]
                and (stage != "standards" or not authority_required or row["kind"] == "primary_standard")]
        failed = [row["id"] for row in rows if row["status"] in {"blocked", "failed"}]
        if stage == "delivery":
            requested = set(deliverables)
            offered = {output for row in rows if row["id"] in done for output in row.get("outputs", [])}
            if requested - offered:
                done = []
        available = [row["id"] for row in capabilities if stage in row["selectable_stages"]
                     and row["availability"] != "missing_dependency"]
        preferred = [name for name in available if name in task.get("preferred_capabilities", [])]
        selected = preferred[0] if preferred else (
            "search-literature" if stage == "literature" and "search-literature" in available else
            available[0] if len(available) == 1 else None)

        steps.append({"id": stage, "action": ACTIONS[stage], "accepted_evidence": sorted(STAGE_KINDS[stage]),
                      "status": "evidence_present" if done else "needs_recovery" if failed else "pending",
                      "evidence_ids": done, "attempt_ids": [row["id"] for row in rows], "selected_capability": selected,
                      "candidate_capabilities": available, "fallback": ALTERNATIVES.get(stage)})
    return steps


def resolve_academic_task(task, *, registry=None, inventory=None, atlas=None, ledger=None, root=None):
    """Resolve one task without executing discovered code or turning planning into evidence."""
    validate("academic-task", task)
    if ledger is not None and root is None:
        raise ValueError("Evidence inspection requires an explicit artifact root")
    types = read(SCHEMAS / "academic-taxonomy.json")
    catalog = academic_standards()
    if atlas is not None:
        validate("academic-atlas", atlas)
        catalog = catalog | {"records": [*catalog["records"], *atlas["records"]]}
    kind, candidates, classification = _classify(task, types)
    profile = types.get(kind, {})
    approach, approach_basis = _approach(task, profile)
    settings, matches, rejected, conflicts = _standards(task, kind, catalog)
    if settings["section_structure"]["basis"] == "automatic" and approach:
        if official := settings.get("manuscript_main_sections"):
            settings["section_structure"] = official
        else:
            settings["section_structure"] = _default(
                STRUCTURES.get(approach, RESEARCH_STRUCTURE), "engineering_fallback",
                "An editable starting outline for the selected study approach", "Rearrange using the brief and evidence",
                limitations=["Structural recommendation without a calibrated task distribution"])
    submission = settings.get("submission_format", {})
    file_format = submission.get("value")
    deliverables = list(task.get("deliverables") or [])
    if submission.get("basis") == "scoped_requirement" and file_format in PUBLICATION_FORMATS and file_format not in deliverables:
        deliverables.append(file_format)
    if not deliverables:
        deliverables.append("markdown")
    evidence = inspect_evidence(task, ledger, root)
    capabilities = _capabilities(task, registry, inventory)
    context = task.get("context", {})
    scope_str = " ".join(context.get(key, "") for key in ("institution", "school", "course", "venue", "article_type")).strip()
    path = _path(task, approach, evidence, capabilities, bool(scope_str or task.get("standard_ids")), deliverables)
    search_topic = context.get("research_question", task["request"])
    search = [
        {"target": "applicable requirements", "query": f"{scope_str or profile.get('label', 'academic')} official brief rubric author instructions",
         "channels": ["official course, institution, journal or professional body", "locally supplied assignment"]},
        {"target": "methods, papers and data", "query": search_topic,
         "channels": ["scholarly indexes", "primary publication", "official data or institutional repository"]},
        {"target": "execution and reusable workflows", "query": f"{search_topic} {approach or ''} official tool workflow".strip(),
         "channels": ["installed tools and Agent Skills", "MCP tools/list", "official API and GitHub",
                      "public skill registries", "existing research workflows"]},
    ]
    gaps = []
    if not kind:
        gaps.append("Resolve the deliverable's academic task type.")
    if not approach:
        gaps.append("Choose a study approach from the task and available evidence.")
    if kind == "journal_research_article" and not all(context.get(key) for key in ("discipline", "venue", "article_type")):
        gaps.append("Identify the discipline, journal and article type before making submission claims.")
    if rejected:
        gaps.append("Selected standard outside the declared scope: " + ", ".join(rejected))
    if conflicts:
        gaps.append("Resolve conflicting requirements using the primary authority.")
    required = [step["id"] for step in path if step["status"] != "evidence_present"]
    status = "needs_decision" if gaps else "in_progress" if required else "ready_for_review"
    return {"schema_version": 1, "task": task, "task_sha256": task_fingerprint(task),
            "task_type": {"id": kind, "label": profile.get("label"), "basis": classification, "candidates": candidates},
            "approach": {"id": approach, "basis": approach_basis}, "tier": task.get("tier", "standard"),
            "settings": settings, "deliverables": deliverables, "standards": matches, "conflicts": conflicts, "search_first": search,
            "path": path, "capabilities": capabilities, "evidence": evidence,
            "completion": {"status": status, "decisions_needed": gaps, "pending_stages": required,
                           "scientific_review": "required"}}
