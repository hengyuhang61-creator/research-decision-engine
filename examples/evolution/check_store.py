"""Smoke-test actual promotion and rollback using manufactured square-root studies."""

from pathlib import Path
from tempfile import TemporaryDirectory

from rde.engine import run
from rde.evolution import active_policy, evaluate_policy, policy_hint, promote_policy, propose_policy, rollback_policy
from rde.io import write
from rde.registry import Registry
from rde.specification import compile_plan


ADAPTER = '''import json, math, pathlib, sys
request = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
target = int(pathlib.Path(request["inputs"]["number"]).read_text(encoding="utf-8"))
solver = request["decisions"]["solver"]
lower, upper, x = 0, target, target
for calls in range(1, 101):
    if solver == "newton":
        x = (x + target / x) / 2
    else:
        x = (lower + upper) / 2
        if x*x > target:
            upper = x
        else:
            lower = x
    if abs(x - math.sqrt(target)) < 1e-10:
        break
passed = int(abs(x - math.sqrt(target)) < 1e-10)
pathlib.Path("result.json").write_text(json.dumps({
    "metrics": {"calls": calls, "pass": passed}, "scientific_status": "manufactured-check",
    "findings": ["Calculated a square root"], "limitations": ["Software smoke test"]}), encoding="utf-8")
'''


def main():
    with TemporaryDirectory() as temporary:
        root = Path(temporary)
        extension = root / "fixture"
        extension.mkdir()
        (extension / "adapter.py").write_text(ADAPTER, encoding="utf-8")
        method = "evolution-test-sqrt"
        write(extension / "capability.json", {
            "schema_version": 1, "id": method, "description": "Audit policy state transitions",
            "domain": "mathematics", "operations": ["sqrt"], "methods": [method],
            "input_types": ["integer-text"], "output_types": ["json"], "software": ["CPython"],
            "requires": {"executables": [], "python_modules": []}, "command": "adapter.py",
            "evidence": ["manufactured square-root check"], "limits": ["software smoke only"],
            "alternatives": [], "recovery": [], "cost": 0, "quality": 1})
        write(extension / "method.json", {
            "schema_version": 1, "id": method, "title": "Square-root software smoke",
            "question": "Can the policy store activate and roll back a measured change?",
            "sources": [{"id": "sqrt-reference", "url": "https://docs.python.org/3/library/math.html#math.sqrt",
                         "locator": "math.sqrt", "kind": "manual"}],
            "requirements": [], "missing": [], "capability": method, "status": "candidate",
            "decisions": {"solver": {"type": "string", "default": "bisection", "choices": ["bisection", "newton"]}},
            "verification": {"metrics": ["calls", "pass"]}})
        registry = Registry(root / "registry")
        registry.register(extension, trust_local_code=True)

        def execute(number, solver=None):
            name = f"sqrt-{number}-{solver or 'development'}"
            source = root / f"{number}.txt"
            source.write_text(str(number), encoding="utf-8")
            path = root / f"{name}.json"
            spec = {"schema_version": 1, "id": name, "method": method, "question": f"Calculate sqrt({number}).",
                    "inputs": {"number": {"path": source.name, "type": "integer-text"}}}
            if solver:
                spec["decisions"] = {"solver": solver}
            else:
                spec["design"] = {"axes": {"solver": ["bisection", "newton"]}}
            write(path, spec)
            output = root / name
            run(compile_plan(path, registry), output, registry)
            return output

        candidate = propose_policy([execute(2), execute(3)], decision="solver", baseline="bisection",
                                   cost_metric="calls", success_metric="pass")
        assert candidate["selected"] == "newton"
        heldout = [(execute(n, "bisection"), execute(n, "newton")) for n in (5, 7)]
        evaluation = evaluate_policy(candidate, heldout)
        assert evaluation["qualifies"]
        leaked = (execute(2, "bisection"), execute(2, "newton"))
        try:
            evaluate_policy(candidate, [*heldout, leaked])
        except ValueError as error:
            assert "none seen in development" in str(error), error
        else:
            raise AssertionError("Training input leaked into held-out evaluation")

        revision = promote_policy(registry, candidate, evaluation)
        assert active_policy(registry.root, method)["revision"] == revision
        assert policy_hint(registry, method, {})["decisions"] == {"solver": "newton"}
        assert policy_hint(registry, method, {"budget": 999}) is None
        assert rollback_policy(registry, method, expected_active=revision) is None
        assert not active_policy(registry, method)
        print(f"Promoted, read and rolled back {revision}. Overlapping evaluation input was rejected.")


if __name__ == "__main__":
    main()
