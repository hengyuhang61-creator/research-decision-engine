"""Evidence requirements for numerical claims over verified studies."""

from math import isclose
from pathlib import Path

from .engine import MANIFEST, verify
from .io import SCHEMAS, digest, read, validate


def evidence_policy_catalog():
    return read(SCHEMAS / "evidence-policy-controls.json")


def resolve_evidence_policy(config):
    validate("evidence-policy", config)
    gates = config["gates"]
    for name, interval in gates.items():
        if interval.get("min", float("-inf")) > interval.get("max", float("inf")):
            raise ValueError(f"Inverted bounds for {name}")
    tier = config.get("tier", "source-linked")
    defaults = evidence_policy_catalog()["tiers"][tier]
    return {"schema_version": 1, "claim": config["claim"], "tier": tier,
            "requirements": defaults | config.get("requirements", {}), "gates": gates}


def _compare_branch(branch, gates, settings):
    metrics = branch.get("result", {}).get("metrics", {})
    evidence = branch.get("result", {}).get("evidence", {})
    result = {}
    for name, rule in gates.items():
        value = metrics.get(name)
        if value is None:
            state = "missing"
        elif not rule.get("min", float("-inf")) <= value <= rule.get("max", float("inf")):
            state = "outside"
        elif settings["require_source_locators"] and not evidence.get(name):
            state = "unlinked"
        else:
            state = "met"
        result[name] = {"value": value, "status": state, "bounds": rule, "artifacts": evidence.get(name, [])}
    if settings["require_method_gates"]:
        result["method-gates"] = {"status": "missing" if branch["runtime"] != "passed" else
                                 "met" if all(branch["quantitative_checks"].values()) else "outside",
                                 "checks": branch.get("quantitative_checks", {})}
    return result


def _replay_check(study, replay, wanted, digests, metrics, settings):
    if not settings["require_replay"]:
        return {"status": "not_requested"}
    if replay is None:
        return {"status": "missing", "reason": "No repeat run provided"}
    if (study["plan"] != replay["plan"] or study["adapter_files"] != replay["adapter_files"]
            or study["environment"] != replay["environment"] or digests[0] == digests[1]):
        return {"status": "incompatible", "reason": "Need distinct runs of the same frozen plan and environment"}
    a = {branch["id"]: branch for branch in study["branches"]}
    b = {branch["id"]: branch for branch in replay["branches"]}
    verified = study["plan"]["method"]["verification"]
    outcomes = {}
    for key in sorted(wanted):
        left = a[key].get("result", {}).get("metrics", {})
        right = b[key].get("result", {}).get("metrics", {})
        outcomes[key] = {
            name: ("missing" if not (name in left and name in right) else
                   "met" if isclose(left[name], right[name], rel_tol=verified.get("replay_rtol", 1e-7),
                                    abs_tol=verified.get("replay_atol", 1e-10)) else "outside")
            for name in metrics
        }
    values = {value for branch in outcomes.values() for value in branch.values()}
    state = "outside" if "outside" in values else "missing" if "missing" in values else "met"
    return {"status": state, "metrics": outcomes}


def evaluate_evidence_policy(config, directory, *, branches=(), replay=None):
    """Read verified results and decide a declared numerical claim without collapsing missing evidence."""
    policy = resolve_evidence_policy(config)
    settings = policy["requirements"]
    source = verify(directory)
    replica = verify(replay) if replay is not None else None
    digests = [digest(Path(path) / MANIFEST) if path is not None else None for path in (directory, replay)]
    known = {branch["id"]: branch for branch in source["branches"]}
    names = set(branches) if branches else set(known)
    if names - known.keys():
        raise ValueError("Evidence policy refers to an unknown branch")
    selected = {key: _compare_branch(known[key], policy["gates"], settings) for key in sorted(names)}
    repeat = _replay_check(source, replica, names, digests, policy["gates"], settings)
    states = {rule["status"] for branch in selected.values() for rule in branch.values()}
    states.add(repeat["status"])
    if len(selected) < settings["minimum_branches"]:
        states.add("missing")
    conclusion = "REJECTED" if "outside" in states else "INSUFFICIENT" if (
        states - {"met", "not_requested"}) else "MET"
    return {"schema_version": 1, "status": conclusion, "policy": policy,
            "scope": "Prespecified numerical claim in the selected recorded branches",
            "method": source["plan"]["method"]["id"], "study_sha256": digests[0], "replay_sha256": digests[1],
            "observed_branches": len(selected), "checks": selected, "replay": repeat}
