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
        _check_receipt(row, root)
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
        claims.append(item | {"review": "semantic_review_required"})
    return {"receipts": ledger["receipts"], "claims": claims}
