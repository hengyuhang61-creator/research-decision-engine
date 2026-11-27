"""Use a real loopback model to route a bounded CFD task through installed RDE."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path

from jsonschema import ValidationError, validate

from rde import Registry, compile_plan, run, verify

from run import run_request


TASK = (
    "For the published Re=100 stationary two-dimensional lid-driven unit square cavity benchmark, "
    "compare the center velocity L2 discrepancy relative to Ghia's numerical reference on the coarsest "
    "mesh and its next refinement. Limit the comparison to two grids and no more than 33 nodes per "
    "side. Use identical density-based SU2 settings, pseudo-CFL 10, and a cap of 3500 iterations. "
    "Select an installed capability and a supported benchmark method. Report a bounded numerical comparison."
)


def save(directory, name, data):
    (directory / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=48751)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a valid loopback server port")
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    registry = Registry(output / "registry")
    capability_ready = registry.discover()
    descriptions = [{key: item[key] for key in (
        "id", "description", "domain", "operations", "methods", "software", "available"
    )} for item in capability_ready]
    method = registry.method("lid-cavity-re100")
    allowed = {
        "caps": descriptions,
        "supported_cavity_grid_levels": method["decisions"]["mesh_nodes"]["choices"],
        "request": TASK,
    }
    schema = {
        "type": "object",
        "properties": {
            "capability": {"enum": [item["id"] for item in descriptions]},
            "method": {"type": "string"},
            "mesh_nodes": {"type": "array", "minItems": 2, "maxItems": 2,
                           "items": {"enum": method["decisions"]["mesh_nodes"]["choices"]}},
            "formulation": {"enum": method["decisions"]["formulation"]["choices"]},
            "cfl": {"type": "number"},
        },
        "required": ["capability", "method", "mesh_nodes", "formulation", "cfl"],
        "additionalProperties": False,
    }
    request = {
        "model": "qwen3-8b-q4-k-m", "seed": 17, "temperature": 0, "max_tokens": 120,
        "stream": False,
        "messages": [
            {"role": "system", "content":
             "Act as a bounded research routing client. Match the task to an available capability "
             "and a method key in its metadata. Select the two grid levels and preserve all fixed conditions. "
             "Return only the structured design fields."},
            {"role": "user", "content": json.dumps(allowed, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object", "schema": schema},
    }
    response, duration, error = run_request(f"http://127.0.0.1:{args.port}/v1/chat/completions", request)
    save(output, "raw.json", {"request": request, "response": response, "wall_s": duration, "error": error})
    try:
        design = json.loads(response["choices"][0]["message"]["content"])
        validate(design, schema)
        choices = {item["id"]: item for item in capability_ready}
        selected = choices[design["capability"]]
        if (not selected["available"] or design["capability"] != method["capability"] or
                design["method"] != method["id"] or design["method"] not in selected["methods"] or
                sorted(design["mesh_nodes"]) != [17, 33] or
                design["formulation"] != "density-based" or design["cfl"] != 10):
            raise ValueError("Proposal violates the numerical method or user-fixed conditions")
    except (IndexError, KeyError, TypeError, ValueError, ValidationError) as failure:
        save(output, "summary.json", {"runtime": "proposal_rejected", "failure": str(failure)})
        raise SystemExit(str(failure)) from failure

    task = {
        "schema_version": 1, "id": "qwen-http-cavity", "question": TASK,
        "method": design["method"], "mode": "agent", "capability": design["capability"],
        "requirements": {"domain": "computational-fluid-dynamics", "operation": "simulate"},
        "fixed": {"formulation": design["formulation"], "cfl": design["cfl"], "max_iterations": 3500},
        "design": {"axes": {"mesh_nodes": design["mesh_nodes"]}, "kind": "factorial"},
        "timeout_seconds": 90,
    }
    save(output, "study-spec.json", task)
    plan = compile_plan(output / "study-spec.json", registry)
    run(plan, output / "run", registry)
    receipt = verify(output / "run")
    branches = [{
        "id": branch["id"], "decisions": branch["decisions"], "runtime": branch["runtime"],
        "quantitative_checks": branch.get("quantitative_checks", {}),
        "metrics": branch.get("result", {}).get("metrics", {}),
    } for branch in receipt["branches"]]
    result = {
        "runtime": receipt["runtime"], "rde_version": version("research-decision-engine"),
        "integrity": "verified", "proposal": design, "run_manifest": "run/study.json", "branches": branches,
    }
    save(output, "summary.json", result)
    print(json.dumps(result, indent=2))
    return 0 if all(row["runtime"] == "passed" and row["quantitative_checks"]
                    and all(row["quantitative_checks"].values()) for row in branches) else 1


if __name__ == "__main__":
    raise SystemExit(main())
