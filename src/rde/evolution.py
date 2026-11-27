"""Evaluate and version data-only refinements of a bounded research decision."""

import hashlib
import json
import math
import sqlite3
from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .engine import MANIFEST, verify
from .io import adapter_inventory, digest, inside, read, valid_id


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _hash(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _seal(payload):
    return payload | {"revision": _hash(payload)}


def _check_revision(document, kind):
    body = {key: value for key, value in document.items()
            if key not in {"revision", "local_training_runs", "local_pairs"}}
    if (document.get("schema_version") != 1 or document.get("kind") != kind
            or document.get("revision") != _hash(body)):
        raise ValueError(f"Changed or unrecognized {kind} document")


def _observations(directory, decision, success_metric, cost_metric):
    root = Path(directory).resolve(strict=True)
    manifest = inside(root, MANIFEST)
    original_hash = digest(manifest)
    study = verify(root)
    if digest(manifest) != original_hash:
        raise ValueError("Study manifest changed during verification")
    plan = study["plan"]
    inputs = {key: item["sha256"] for key, item in plan["inputs"].items()}
    if not inputs or any(study["files"].get(item["path"]) != item["sha256"] for item in plan["inputs"].values()):
        raise ValueError("Policy evaluation requires frozen, content-identified task inputs")
    rule = plan["method"]["decisions"][decision]
    if rule.get("type") != "string" or not rule.get("choices") or "fixed" in rule:
        raise ValueError("Policy evolution requires a mutable, declared string choice")
    for branch in study["branches"]:
        name = valid_id(branch["id"])
        capability = valid_id(branch["capability"])
        adapter = branch.get("result")
        if branch["runtime"] != "passed" or not adapter:
            raise ValueError(f"Branch {name} lacks measured results for budgeted comparison")
        provenance = f"branches/{name}"
        if adapter != read(inside(root, f"{provenance}/result.json")):
            raise ValueError(f"Branch {name} result differs from the verified adapter output")
        request = read(inside(root, f"{provenance}/request.json"))
        for key in ("capability", "decisions", "seed"):
            if request[key] != branch[key]:
                raise ValueError(f"Branch {name} choices differ from the verified adapter request")
        if request["inputs"] != {key: "../../" + item["path"] for key, item in plan["inputs"].items()}:
            raise ValueError(f"Branch {name} references different inputs from the frozen plan")
        prefix = f"adapters/{capability}/"
        observed_files = {key.removeprefix(prefix): checksum for key, checksum in study["files"].items()
                          if key.startswith(prefix)}
        if not observed_files or observed_files != study["adapter_files"][capability]:
            raise ValueError(f"Branch {name} adapter identity differs from the verified source files")
        metrics = adapter["metrics"]
        success, work = metrics[success_metric], metrics[cost_metric]
        if type(success) not in (int, float) or success not in (0, 1) or (
                type(work) not in (int, float) or not math.isfinite(work) or work < 0):
            raise ValueError(f"Branch {name} requires a binary success metric and nonnegative measured cost")
        choice = branch["decisions"][decision]
        if choice not in rule["choices"]:
            raise ValueError(f"Branch {name} did not execute a declared policy choice")
        scope = {"method": plan["method"]["id"], "capability": capability,
                 "adapter_sha256": _hash(observed_files),
                 "decision_definition": rule, "software": adapter.get("software", [])}
        context = {key: value for key, value in branch["decisions"].items() if key != decision}
        yield scope, {"task": _hash({"inputs": inputs, "context": context, "seed": branch["seed"]}),
                      "input_sha256": sorted(set(inputs.values())), "choice": choice,
                      "context": context, "success": int(success), "cost": work,
                      "study_sha256": original_hash, "branch": name}


def _scores(rows):
    return {"tasks": len(rows), "successes": sum(row["success"] for row in rows),
            "cost": sum(row["cost"] for row in rows)}


def propose_policy(training_runs, *, decision, baseline, cost_metric, success_metric):
    """Select a declared strategy from paired development experiments."""
    tasks, scope = {}, None
    local_runs = [str(Path(directory).resolve(strict=True)) for directory in training_runs]
    for directory in local_runs:
        for observed_scope, row in _observations(directory, decision, success_metric, cost_metric):
            if scope is not None and observed_scope != scope:
                raise ValueError("Training observations have different capability, adapter, or software scopes")
            scope = observed_scope
            choices = tasks.setdefault(row["task"], {})
            if row["choice"] in choices:
                raise ValueError("Duplicate training task and decision")
            choices[row["choice"]] = row
    all_rows = [row for choices in tasks.values() for row in choices.values()]
    input_digests = sorted({value for row in all_rows for value in row["input_sha256"]})
    choices = set(next(iter(tasks.values()), {}))
    if (len(input_digests) < 2 or len(choices) < 2 or baseline not in choices
            or any(set(rows) != choices for rows in tasks.values())):
        raise ValueError("Development requires paired choices including baseline on two or more independent inputs")
    scores = {choice: _scores([rows[choice] for rows in tasks.values()]) for choice in sorted(choices)}
    selected = min(scores, key=lambda choice: (-scores[choice]["successes"], scores[choice]["cost"],
                                               choice != baseline, choice))
    return _seal({"schema_version": 1, "kind": "policy-candidate", "scope": scope, "decision": decision,
                  "baseline": baseline, "selected": selected, "success_metric": success_metric,
                  "cost_metric": cost_metric, "training_input_sha256": input_digests,
                  "training": sorted(all_rows, key=lambda row: (row["task"], row["choice"])),
                  "training_scores": scores}) | {"local_training_runs": local_runs}


def evaluate_policy(candidate, heldout_pairs):
    """Compare baseline and frozen policy on disjoint, paired held-out inputs."""
    _check_revision(candidate, "policy-candidate")
    used, inputs, base, selected, paths = set(), set(), [], [], []
    for baseline_run, selected_run in heldout_pairs:
        paths.append([str(Path(path).resolve(strict=True)) for path in (baseline_run, selected_run)])
        pair = []
        for directory, expected_choice in zip(paths[-1], (candidate["baseline"], candidate["selected"]), strict=True):
            observations = list(_observations(directory, candidate["decision"], candidate["success_metric"],
                                              candidate["cost_metric"]))
            if len(observations) != 1 or observations[0][0] != candidate["scope"]:
                raise ValueError("Each held-out arm needs one observation with the frozen adapter and software scope")
            row = observations[0][1]
            if row["choice"] != expected_choice:
                raise ValueError("Observed choice differs from the declared held-out policy arm")
            pair.append(row)
        if pair[0]["task"] != pair[1]["task"] or pair[0]["task"] in used:
            raise ValueError("Unpaired or duplicate held-out task")
        used.add(pair[0]["task"])
        inputs.update(pair[0]["input_sha256"])
        base.append(pair[0])
        selected.append(pair[1])
    if len(inputs) < 2 or inputs.intersection(candidate["training_input_sha256"]):
        raise ValueError("Held-out evaluation requires two or more distinct inputs, none seen in development")
    paired = list(zip(base, selected, strict=True))
    lost = sum(one["success"] > two["success"] for one, two in paired)
    recovered = sum(one["success"] < two["success"] for one, two in paired)
    base_scores, selected_scores = _scores(base), _scores(selected)
    qualifies = (candidate["selected"] != candidate["baseline"] and not lost
                 and selected_scores["cost"] <= base_scores["cost"]
                 and (recovered or selected_scores["cost"] < base_scores["cost"]))
    receipt = _seal({"schema_version": 1, "kind": "policy-evaluation", "candidate": candidate["revision"],
                     "baseline": base_scores, "selected": selected_scores,
                     "lost_successes": lost, "recovered_failures": recovered, "qualifies": bool(qualifies),
                     "holdout_inputs_sha256": sorted(inputs),
                     "observations": [list(rows) for rows in sorted(paired, key=lambda rows: rows[0]["task"])]})
    # Paths are local verification handles. They do not enter the revision or persistent store.
    return receipt | {"local_pairs": paths}


def _location(registry):
    root = registry if isinstance(registry, (str, Path)) else registry.root
    return Path(root).resolve() / "decision-policies.sqlite3"


def _initialize(connection):
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS revisions (
            revision TEXT PRIMARY KEY, method TEXT NOT NULL, parent TEXT,
            candidate TEXT NOT NULL, evaluation TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS active (method TEXT PRIMARY KEY, revision TEXT NOT NULL);
    """)


def _active_revision(connection, method):
    row = connection.execute("SELECT revision FROM active WHERE method = ?", (method,)).fetchone()
    return row[0] if row else None


def _move(connection, method, expected_active, revision):
    if _active_revision(connection, method) != expected_active:
        raise ValueError("Active policy changed. Inspect it before updating")
    if revision is None:
        connection.execute("DELETE FROM active WHERE method = ?", (method,))
    else:
        connection.execute("INSERT OR REPLACE INTO active VALUES (?, ?)", (method, revision))


def promote_policy(registry, candidate, evaluation, *, expected_active=None):
    """Reverify the paired evidence and atomically advance the active pointer."""
    training = propose_policy(candidate["local_training_runs"], decision=candidate["decision"],
                              baseline=candidate["baseline"], cost_metric=candidate["cost_metric"],
                              success_metric=candidate["success_metric"])
    receipt = {key: value for key, value in evaluation.items() if key != "local_pairs"}
    observed = evaluate_policy(candidate, evaluation["local_pairs"])
    if training != candidate or observed != evaluation or not evaluation["qualifies"]:
        raise ValueError("Promotion requires unchanged development evidence and qualifying held-out evidence")
    path = _location(registry)
    path.parent.mkdir(parents=True, exist_ok=True)
    revision = _hash({"candidate": candidate["revision"], "evaluation": receipt["revision"],
                      "parent": expected_active})
    method = valid_id(candidate["scope"]["method"])
    portable_candidate = {key: value for key, value in candidate.items() if key != "local_training_runs"}
    with closing(sqlite3.connect(path, timeout=5)) as connection:
        _initialize(connection)
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            _move(connection, method, expected_active, revision)
            connection.execute("INSERT OR IGNORE INTO revisions VALUES (?, ?, ?, ?, ?)",
                               (revision, method, expected_active, _canonical(portable_candidate), _canonical(receipt)))
    return revision


def active_policy(registry, method):
    """Read the active revision without creating a database or altering decisions."""
    path = _location(registry)
    valid_id(method)
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as connection:
        row = connection.execute("SELECT r.revision, r.parent, r.candidate, r.evaluation "
                                 "FROM revisions r JOIN active a ON a.revision = r.revision "
                                 "WHERE a.method = ? AND r.method = a.method", (method,)).fetchone()
        if row is None:
            return None
        candidate, evaluation = json.loads(row[2]), json.loads(row[3])
        _check_revision(candidate, "policy-candidate")
        _check_revision(evaluation, "policy-evaluation")
        if row[0] != _hash({"candidate": candidate["revision"], "evaluation": evaluation["revision"],
                            "parent": row[1]}):
            raise ValueError("Stored promotion revision is inconsistent")
        return {"revision": row[0], "parent": row[1], "candidate": candidate, "evaluation": evaluation}


def rollback_policy(registry, method, *, expected_active):
    """Return to the preceding revision or to the original static policy."""
    active = active_policy(registry, method)
    if not active or active["revision"] != expected_active:
        raise ValueError("Expected active policy revision was not found")
    with closing(sqlite3.connect(_location(registry), timeout=5)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        _move(connection, method, expected_active, active["parent"])
    return active["parent"]


def policy_hint(registry, method, context):
    """Return an opt-in decision hint for the observed context and software version."""
    active = active_policy(registry, method)
    if not active:
        return None
    candidate = active["candidate"]
    scope, decision = candidate["scope"], candidate["decision"]
    if (not any(row["context"] == context for row in candidate["training"])
            or registry.method(method)["decisions"].get(decision) != scope["decision_definition"]
            or _hash(adapter_inventory(registry.extension(scope["capability"]))) != scope["adapter_sha256"]):
        return None
    try:
        if any(version(item["name"]) != item["version"] for item in scope["software"]):
            return None
    except PackageNotFoundError:
        return None
    return {"revision": active["revision"], "capability": scope["capability"],
            "decisions": {decision: candidate["selected"]}}


def atlas_review(calibration):
    """Record condition-matched findings for review without changing an active policy."""
    if calibration.get("schema_version") != "1.0":
        raise ValueError("Expected atlas calibration version 1.0")
    signals = []
    selected = ("formula_density", "figure_count", "table_count", "word_count", "mean_sentence_words")
    for stratum, group in sorted(calibration["groups"].items()):
        if not stratum.startswith("discipline/") or "/format/" not in stratum:
            continue
        for name in selected:
            metric = group["metrics"].get(name, {})
            for stream in ("observed", "proxy"):
                ref = metric.get("distribution" if stream == "observed" else "proxy_distribution")
                test = metric.get("holdout", {}).get(stream)
                if not ref or not test or ref["n"] < 30 or test["n"] < 10:
                    continue
                percentile = test["median_percentile_in_reference"]
                signals.append({
                    "stratum": stratum, "metric": name, "measurement": stream,
                    "reference_n": ref["n"], "holdout_n": test["n"],
                    "holdout_median_percentile": percentile,
                    "status": "CHECK_SOURCE_OR_EXTRACTOR" if percentile < 25 or percentile > 75 else "CENTRAL_HOLDOUT",
                    "reference_examples": ref["examples"],
                })
    return {"schema_version": 1, "status": "REVIEW_REQUIRED", "calibration_sha256": _hash(calibration),
            "signals": signals,
            "scope": "Paper observations suggest research candidates. Run separate policy evaluations on native research outcomes before changing behavior."}
