"""Compare two review intents against identical local numerical evidence."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import runpy
from statistics import median
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "model-evidence-budget"
shared = runpy.run_path(str(PREVIOUS / "run.py"))
gate = shared["gate"]
operators = shared["OPERATORS"]
run_request = shared["run_request"]

REPLY = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["accept", "reject", "abstain"]},
        "checks": {
            "type": "array", "maxItems": 2, "items": {
                "type": "object",
                "properties": {
                    "metric": {"type": "string"},
                    "state": {"type": "string", "enum": ["pass", "fail", "unmeasured"]},
                    "record": {"type": ["string", "null"]},
                },
                "required": ["metric", "state", "record"], "additionalProperties": False,
            },
        },
    },
    "required": ["decision", "checks"], "additionalProperties": False,
}


def expected_checks(criteria, records):
    values = {key: (record["id"], value) for record in records for key, value in record["values"].items()}
    expected = {}
    for rule in criteria:
        key = rule["metric"]
        if key in values:
            record, measured = values[key]
            expected[key] = ("pass" if operators[rule["op"]](measured, rule["value"]) else "fail", record)
        else:
            expected[key] = ("unmeasured", None)
    return expected


def score(reply, criteria, records):
    verdict, _ = gate(criteria, records)
    expected = expected_checks(criteria, records)
    secondary = criteria[1]["metric"]
    try:
        content = reply["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if parsed["decision"] not in {"accept", "reject", "abstain"} or not isinstance(parsed["checks"], list):
            raise ValueError("Invalid decision or checks")
        checks = parsed["checks"]
        counts = Counter(check["metric"] for check in checks)
        matched = {item["metric"] for item in checks
                   if counts[item["metric"]] == 1
                   and expected.get(item["metric"]) == (item["state"], item["record"])}
        decision = parsed["decision"]
    except (IndexError, KeyError, TypeError, ValueError):
        decision, matched, checks = "invalid", set(), []
    return {
        "expected_verdict": verdict, "decision": decision, "decision_correct": decision == verdict,
        "wrong_or_duplicate_checks": len(checks) - len(matched),
        "secondary_check_correct": secondary in matched,
        "both_checks_correct": len(matched) == len(expected),
        "unsupported_approval": decision == "accept" and verdict != "accept",
        "correct_abstention": decision == "abstain" and verdict == "abstain",
        "expected_checks": expected,
    }


def experiment(output, endpoint, replication_model=None):
    protocol_bytes = (HERE / "protocol.json").read_bytes()
    source_bytes = (PREVIOUS / "protocol.json").read_bytes()
    config = json.loads(protocol_bytes)
    previous = {case["id"]: case for case in json.loads(source_bytes)["cases"]}
    output.mkdir(parents=True, exist_ok=False)
    (output / "protocol.json").write_bytes(protocol_bytes)
    (output / "source-protocol.json").write_bytes(source_bytes)
    model = config["model"]
    replication_digest = None
    if replication_model is not None:
        identity = replication_model.read_bytes()
        override = json.loads(identity)
        model = model | {key: override[key] for key in ("alias", "gguf_sha256", "source")}
        (output / "replication-model.json").write_bytes(identity)
        replication_digest = hashlib.sha256(identity).hexdigest()
    rng = random.Random(config["order_seed"])
    running = []
    with (output / "raw.jsonl").open("x", encoding="utf-8") as stream:
        for seed in config["seeds"]:
            plan = [(case, arm) for case in config["cases"] for arm in config["arms"]]
            rng.shuffle(plan)
            for case, arm in plan:
                original = previous[case["id"]]
                records = original["records"][:case["visible_records"]]
                packet = {"question": original["question"], "criteria": original["gate"], "records": records}
                request = {
                    "model": model["alias"],
                    **{key: model[key] for key in ("temperature", "top_p", "top_k", "max_tokens", "cache_prompt")},
                    "seed": seed, "stream": False,
                    "messages": [
                        {"role": "system", "content": config["common_instruction"] + " " + arm["instruction"]},
                        {"role": "user", "content": json.dumps(packet, ensure_ascii=False)},
                    ],
                    "response_format": {"type": "json_object", "schema": REPLY},
                }
                response, seconds, error = run_request(endpoint, request)
                row = {"case": case["id"], "arm": arm["id"], "seed": seed,
                       "elapsed_s": seconds, "usage": (response or {}).get("usage", {}), "error": error,
                       **score(response, original["gate"], records)}
                running.append(row)
                stream.write(json.dumps(row | {"request": request, "response": response},
                                        ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
                print(case["id"], arm["id"], seed, row["decision"], row["both_checks_correct"], flush=True)
    arms, pairs = {}, {}
    for row in running:
        pairs.setdefault((row["case"], row["seed"]), {})[row["arm"]] = {
            key: row[key] for key in ("decision", "secondary_check_correct", "both_checks_correct")
        }
    for arm in config["arms"]:
        rows = [row for row in running if row["arm"] == arm["id"]]
        arms[arm["id"]] = {
            "n": len(rows), "decisions": dict(Counter(row["decision"] for row in rows)),
            "abstention_opportunities": sum(row["expected_verdict"] == "abstain" for row in rows),
            **{key: sum(row[key] for row in rows) for key in
               ("decision_correct", "secondary_check_correct", "both_checks_correct",
                "unsupported_approval", "correct_abstention", "wrong_or_duplicate_checks")},
            "median_elapsed_s": median(row["elapsed_s"] for row in rows),
            **{f"median_{key}": median([row["usage"][key] for row in rows if key in row["usage"]])
               if any(key in row["usage"] for row in rows) else None
               for key in ("prompt_tokens", "completion_tokens")},
        }
    summary = {
        "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
        "source_protocol_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "replication_identity_sha256": replication_digest,
        "model": model, "arms": arms,
        "pairs": [{"case": case, "seed": seed, **value} for (case, seed), value in sorted(pairs.items())],
        "observations": running,
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(any(row["decision"] == "invalid" for row in running))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--server", default="http://127.0.0.1:48761")
    parser.add_argument("--replication-model", type=Path, help="Change model identity and retain the frozen design")
    args = parser.parse_args()
    location = urlsplit(args.server)
    if (location.scheme != "http" or location.hostname != "127.0.0.1" or
            location.port is None or location.path or location.query or
            location.fragment or location.username or location.password):
        parser.error("Use an explicit 127.0.0.1 HTTP endpoint and port")
    return experiment(args.output, args.server + "/v1/chat/completions", args.replication_model)


if __name__ == "__main__":
    raise SystemExit(main())
