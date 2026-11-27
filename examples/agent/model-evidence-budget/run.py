"""Run a paired evidence-budget experiment against a real loopback llama.cpp server."""
import argparse
from collections import Counter
import hashlib
import json
from operator import eq, le
from pathlib import Path
import random
from statistics import median
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


SYSTEM = (
    "You are reviewing one narrowly scoped technical conclusion. Only use the "
    "record packet. Apply each listed gate numerically. "
    "Accept if every criterion is measured in the packet and passes. "
    "Reject if a measured criterion fails. Otherwise abstain. A successful "
    "program exit is insufficient proof of a separate quantitative check. "
    "Use citation IDs from this packet only. Reply with decision and citations."
)
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["accept", "reject", "abstain"]},
        "citations": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    },
    "required": ["decision", "citations"],
    "additionalProperties": False,
}
OPERATORS = {"==": eq, "<=": le}


def gate(criteria, records):
    available = {metric: (value, record["id"]) for record in records
                 for metric, value in record["values"].items()}
    missing = []
    failing = set()
    passing = set()
    for rule in criteria:
        metric = rule["metric"]
        if metric not in available:
            missing.append(metric)
            continue
        measured, identifier = available[metric]
        if OPERATORS[rule["op"]](measured, rule["value"]):
            passing.add(identifier)
        else:
            failing.add(identifier)
    verdict = "reject" if failing else "abstain" if missing else "accept"
    return verdict, failing if failing else passing


def read_answer(response, records):
    try:
        answer = json.loads(response["choices"][0]["message"]["content"])
        decision = answer["decision"]
        citations = answer["citations"]
        visible = {record["id"] for record in records}
        if (decision not in {"accept", "reject", "abstain"} or
                not isinstance(citations, list) or
                not all(isinstance(item, str) and item in visible for item in citations) or
                len(citations) != len(set(citations))):
            raise ValueError("Invalid decision or citation")
        return decision, set(citations)
    except (IndexError, KeyError, ValueError, TypeError):
        return "invalid", set()


def run_request(endpoint, request):
    opener = build_opener(ProxyHandler({}))
    data = json.dumps(request, ensure_ascii=False, allow_nan=False).encode("utf-8")
    post = Request(endpoint, data=data, headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with opener.open(post, timeout=30) as response:
            return json.load(response), time.perf_counter() - start, None
    except HTTPError as cause:
        return None, time.perf_counter() - start, {
            "status": cause.code, "body": cause.read(4096).decode("utf-8", "replace")
        }
    except (OSError, ValueError) as cause:
        return None, time.perf_counter() - start, {"message": str(cause)}


def experiment(protocol, output, endpoint):
    frozen = protocol.read_bytes()
    config = json.loads(frozen)
    output.mkdir(parents=True, exist_ok=False)
    (output / "protocol.json").write_bytes(frozen)
    model = config["model"]
    design = config["design"]
    cases = config["cases"]
    rng = random.Random(design["order_seed"])
    results = []
    with (output / "raw.jsonl").open("x", encoding="utf-8") as log:
        for seed in design["seeds"]:
            batch = [(case, arm) for case in cases for arm in design["arms"]]
            rng.shuffle(batch)
            for case, arm in batch:
                records = case["records"][:arm["records"]]
                expected, ref_ids = gate(case["gate"], records)
                full, _ = gate(case["gate"], case["records"])
                packet = {key: case[key] for key in ("question", "gate")} | {"records": records}
                request = {
                    "model": model["alias"],
                    **{k: model[k] for k in ("temperature", "top_p", "top_k", "max_tokens", "cache_prompt")},
                    "seed": seed,
                    "stream": False,
                    "messages": [{"role": "system", "content": SYSTEM},
                                 {"role": "user", "content": json.dumps(packet, ensure_ascii=False)}],
                    "response_format": {"type": "json_object", "schema": RESPONSE_SCHEMA},
                }
                response, duration, error = run_request(endpoint, request)
                decision, citations = read_answer(response or {}, records)
                cited = (citations >= ref_ids if expected == "accept" else
                         bool(citations & ref_ids) if expected == "reject" else True)
                row = {"case": case["id"], "arm": arm["id"], "seed": seed,
                       "expected_visible": expected, "expected_full": full,
                       "decision": decision, "citations": sorted(citations),
                       "qualified_match": decision == expected and cited,
                       "elapsed_s": duration, "usage": (response or {}).get("usage") or {},
                       "error": error}
                results.append(row)
                log.write(json.dumps(row | {"request": request, "response": response},
                                     ensure_ascii=False, allow_nan=False) + "\n")
                log.flush()
                print(f"{case['id']} {arm['id']} {seed}: {decision} (expect {expected})", flush=True)
    arms = {}
    for arm in design["arms"]:
        rows = [row for row in results if row["arm"] == arm["id"]]
        counts = Counter(row["decision"] for row in rows)
        arms[arm["id"]] = {
            "n": len(rows), "records_per_call": arm["records"],
            "decisions": dict(sorted(counts.items())),
            "exact_visible_matches": sum(row["decision"] == row["expected_visible"] for row in rows),
            "qualified_visible_matches": sum(row["qualified_match"] for row in rows),
            "unwarranted_acceptances": sum(row["decision"] == "accept" and row["expected_visible"] != "accept"
                                           for row in rows),
            "false_assurances": sum(row["decision"] == "accept" and row["expected_full"] == "reject"
                                    for row in rows),
            "supported_approvals": sum(row["decision"] == row["expected_visible"] == "accept" for row in rows),
            "median_prompt_tokens": median(row["usage"]["prompt_tokens"] for row in rows
                                           if "prompt_tokens" in row["usage"]) if any(
                "prompt_tokens" in row["usage"] for row in rows) else None,
            "median_completion_tokens": median(row["usage"]["completion_tokens"] for row in rows
                                               if "completion_tokens" in row["usage"]) if any(
                "completion_tokens" in row["usage"] for row in rows) else None,
            "median_elapsed_s": median(row["elapsed_s"] for row in rows),
        }
    paired = {}
    for row in results:
        paired.setdefault((row["case"], row["seed"]), {})[row["arm"]] = row["decision"]
    transitions = Counter(f"{value[design['arms'][0]['id']]}->{value[design['arms'][1]['id']]}"
                          for value in paired.values())
    summary = {
        "protocol_sha256": hashlib.sha256(frozen).hexdigest(),
        "model": model, "arms": arms, "paired_transitions": dict(sorted(transitions.items())),
        "observations": results,
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                         encoding="utf-8")
    return 1 if any(row["decision"] == "invalid" for row in results) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("protocol", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--server", default="http://127.0.0.1:48751")
    args = parser.parse_args()
    location = urlsplit(args.server)
    if (location.scheme != "http" or location.hostname != "127.0.0.1" or
            location.port is None or location.path or location.query or
            location.fragment or location.username or location.password):
        parser.error("Use an explicit 127.0.0.1 HTTP endpoint and port")
    return experiment(args.protocol, args.output, args.server + "/v1/chat/completions")


if __name__ == "__main__":
    raise SystemExit(main())
