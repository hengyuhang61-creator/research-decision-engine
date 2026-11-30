"""Check task evidence as it arrives while preserving failed attempts and review limits."""
from hashlib import sha256
import json

from .io import digest, inside, validate

STAGE_KINDS = {
    "understand": {"task_record"}, "standards": {"primary_standard", "standard_search"},
    "literature": {"literature_source"}, "question": {"question_record"},
    "theory": {"theory_analysis"}, "derivation": {"derivation"}, "data": {"dataset"},
    "model": {"engineering_model"}, "experiment": {"experimental_record"},
    "simulation": {"simulation_run"}, "analysis": {"data_analysis"},
    "validation": {"validation_record"}, "synthesis": {"synthesis"}, "figure": {"figure"},
    "writing": {"manuscript"}, "references": {"citation_record"}, "layout": {"publication"},
    "delivery": {"deliverable"},
}
SUPPORT = {
    "source_fact": {"primary_standard", "literature_source", "dataset"},
    "computed_result": {"simulation_run", "data_analysis"},
    "experimental_result": {"experimental_record"},
    "mathematical_result": {"derivation"},
}
CHECKED_METHODS = {
    "simulation_run": {"engineering_model", "dataset", "literature_source"},
    "data_analysis": {"dataset", "experimental_record", "simulation_run"},
    "derivation": {"theory_analysis", "literature_source", "question_record"},
    "validation_record": {"simulation_run", "data_analysis", "experimental_record", "derivation", "engineering_model"},
    "figure": {"dataset", "data_analysis", "experimental_record", "simulation_run"},
}
NATIVE = {"simulation_run", "data_analysis", "figure", "publication"}


def task_fingerprint(task):
    raw = json.dumps(task, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return sha256(raw.encode("utf-8")).hexdigest()


def _check_receipt(row, root):
    kind = row["kind"]
    artifact = row.get("artifact")
    path = None
    if artifact:
        path = inside(root, artifact["path"])
        if digest(path) != artifact["sha256"]:
            raise ValueError(f"{row['id']}: artifact SHA-256 mismatch")
    if row["status"] != "completed":
        if row.get("validator"):
            raise ValueError(f"{row['id']}: failed attempts may attach logs without a success validator")
        return
    if kind in {"primary_standard", "literature_source"}:
        if "source" not in row:
            raise ValueError(f"{row['id']}: a source URL and precise locator are required")
    elif not path:
        raise ValueError(f"{row['id']}: completed work requires an artifact with a matching hash")
    if kind in NATIVE and "software" not in row:
        raise ValueError(f"{row['id']}: native work requires software version and parameters")
    if kind in CHECKED_METHODS and not row.get("checks"):
        raise ValueError(f"{row['id']}: record the executed method, derivation conditions or validation checks")
    validator = row.get("validator")
    if validator == "rde_study":
        from .engine import verify

        if kind not in {"simulation_run", "data_analysis"} or path.name != "study.json":
            raise ValueError(f"{row['id']}: expected an RDE study manifest")
        if verify(path.parent)["runtime"] != "passed":
            raise ValueError(f"{row['id']}: RDE study did not pass runtime verification")

    if validator == "rde_analysis":
        from .academic_analysis import verify_analysis

        if kind != "data_analysis" or path.name != "analysis-manifest.json":
            raise ValueError(f"{row['id']}: expected an analysis execution manifest")
        return verify_analysis(root, path)
    if validator == "rde_publication":
        from .publication import verify_publication

        if kind != "publication" or path.name != "publication-manifest.json":
            raise ValueError(f"{row['id']}: expected an RDE publication manifest")
        verify_publication(path.parent)


def inspect_evidence(task, ledger, root):
    if ledger is None:
        return {"receipts": [], "claims": []}
    validate("academic-evidence", ledger)
    if ledger["task_id"] != task["id"] or ledger["task_sha256"] != task_fingerprint(task):
        raise ValueError("Evidence ledger belongs to a different task or task revision")
    seen = {}
    for row in ledger["receipts"]:
        identifier, kind = row["id"], row["kind"]
        if identifier in seen:
            raise ValueError(f"Duplicate evidence receipt: {identifier}")
        allowed = STAGE_KINDS[row["stage"]] | ({"literature_search"} if row["stage"] == "literature" else set())
        if kind not in allowed:
            raise ValueError(f"{identifier}: {kind} cannot be filed under {row['stage']}")
        inputs = row.get("inputs", [])
        if set(inputs) - seen.keys():
            raise ValueError(f"{identifier}: inputs must reference earlier receipts")
        if row["status"] == "completed" and kind in CHECKED_METHODS:
            supporting = {seen[key]["kind"] for key in inputs if seen[key]["status"] == "completed"}
            if not supporting.intersection(CHECKED_METHODS[kind]):
                raise ValueError(f"{identifier}: attach a completed {', '.join(sorted(CHECKED_METHODS[kind]))} input")

        native = _check_receipt(row, root)
        if native:
            declared = {seen[key]["artifact"]["path"] for key in inputs
                        if seen[key]["kind"] == "dataset" and seen[key]["status"] == "completed"}
            if not declared or not set(native["input_files"]).issubset(declared):
                raise ValueError(f"{identifier}: executed inputs must match the linked dataset receipts")
        seen[identifier] = row
    claims = []
    claim_ids = set()
    for item in ledger.get("claims", []):
        identifier, kind = item["id"], item["kind"]
        if identifier in claim_ids or set(item["evidence"]) - seen.keys():
            raise ValueError(f"{identifier}: duplicate claim ID or unknown evidence")
        claim_ids.add(identifier)
        supporting = {seen[key]["kind"] for key in item["evidence"] if seen[key]["status"] == "completed"}
        if kind in SUPPORT and not supporting.intersection(SUPPORT[kind]):
            raise ValueError(f"{identifier}: {kind} requires matching completed evidence")
        if kind == "interpretation" and not supporting:
            raise ValueError(f"{identifier}: link interpretation to completed evidence")
        rendered = _measurement(item, seen, root) if "measurement" in item else item["statement"]
        claims.append(item | {"statement": rendered, "review": "semantic_review_required"})
    return {"receipts": ledger["receipts"], "claims": claims}


def _measurement(item, seen, root):
    reference = item["measurement"]
    key = reference["receipt"]
    receipt = seen.get(key, {})
    if (item["kind"] != "computed_result" or key not in item["evidence"]
            or receipt.get("validator") != "rde_analysis" or receipt.get("status") != "completed"):
        raise ValueError(f"{item['id']}: measurement requires its own completed analysis receipt")
    from .academic_analysis import measurements

    manifest = inside(root, receipt["artifact"]["path"])
    metric = measurements(manifest.parent / "metrics.json").get(reference["metric"])
    if not metric or any(metric[field] != reference[field] for field in ("unit", "statistic")):
        raise ValueError(f"{item['id']}: measurement key, unit or statistic differs from evidence")
    digits = reference["decimals"]
    text = f"{metric['value']:.{digits}f}"
    if reference["value"] != float(text) or item["statement"].count("{value}") != 1:
        raise ValueError(f"{item['id']}: reported value differs from evidence or lacks one value placeholder")
    if item["statement"].count("{unit}") != 1:
        raise ValueError(f"{item['id']}: use one unit placeholder")
    unit = reference["unit"]
    return item["statement"].replace("{value} {unit}", text if unit in {"1", "count"} else f"{text} {unit}").replace(
        "{value}", text).replace("{unit}", unit)


def inspect_impact(ledger, root):
    """Locate changed artifacts and propagate stale state through receipts and claims."""
    validate("academic-evidence", ledger)
    receipts = {}
    for row in ledger["receipts"]:
        identifier = row["id"]
        if identifier in receipts or set(row.get("inputs", [])) - receipts.keys():
            raise ValueError(f"{identifier}: duplicate receipt or input referenced before definition")
        upstream = [key for key in row.get("inputs", []) if receipts[key]["status"] == "stale"]
        if upstream:
            result = {"status": "stale", "upstream": upstream}
        else:
            try:
                _check_receipt(row, root)
            except (ValueError, OSError) as error:
                result = {"status": "stale", "reason": str(error)}
            else:
                result = {"status": "current" if row["status"] == "completed" else row["status"]}
        receipts[identifier] = result
    claims = {}
    for item in ledger.get("claims", []):
        identifier = item["id"]
        if identifier in claims or set(item["evidence"]) - receipts.keys():
            raise ValueError(f"{identifier}: duplicate claim or unknown evidence")
        dependencies = [key for key in item["evidence"] if receipts[key]["status"] == "stale"]
        claims[identifier] = {"status": "stale", "upstream": dependencies} if dependencies else {"status": "review_required"}
    return {"receipts": receipts, "claims": claims}
