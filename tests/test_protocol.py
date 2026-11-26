import tempfile
import unittest
from pathlib import Path

from rde import Registry, compare, compile_plan, learn, replay, run, verify
from rde.io import write


class ResearchProtocol(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        extension = self.root / "extension"
        extension.mkdir()
        write(extension / "capability.json", {
            "schema_version": 1, "id": "fixture", "description": "Deterministic numerical fixture",
            "domain": "fixture", "operations": ["measure"], "methods": ["fixture-method"],
            "input_types": ["integer-text"], "output_types": ["number"], "software": ["Python"],
            "requires": {"executables": [], "python_modules": []}, "command": "adapter.py",
            "evidence": [], "limits": ["Synthetic fixture"], "alternatives": [], "recovery": [],
            "cost": 0.1, "quality": 0.5,
        })
        write(extension / "method.json", {
            "schema_version": 1, "id": "fixture-method", "title": "Fixture", "question": "What is x times n?",
            "sources": [{"id": "fixture", "url": "https://example.com", "locator": "Test", "kind": "other"}],
            "requirements": [], "missing": [], "capability": "fixture",
            "decisions": {"x": {"type": "integer", "default": 1}, "n": {"type": "integer", "default": 2},
                          "detail": {"type": "integer", "default": 1, "active_if": {"x": 9}}},
            "verification": {"metrics": ["value"]}, "status": "candidate",
        })
        (extension / "adapter.py").write_text(
            "import json\nfrom pathlib import Path\n"
            "r = json.loads(Path('request.json').read_text())\n"
            "v = int(Path(r['inputs']['constant']).read_text())\n"
            "d = r['decisions']\n"
            "assert 'detail' not in d\n"
            "Path('result.json').write_text(json.dumps("
            "{'metrics': {'value': v + d['x'] * d['n']}, "
            "'scientific_status': 'fixture', 'findings': [], 'limitations': ['Synthetic fixture']}))\n",
            encoding="utf-8")
        (self.root / "constant.txt").write_text("7", encoding="utf-8")
        self.registry = Registry(self.root / "registry")
        with self.assertRaisesRegex(ValueError, "trust"):
            self.registry.register(extension)
        self.registry.register(extension, trust_local_code=True)
        self.study = self.root / "science.json"
        self.seed = {
            "schema_version": 1, "id": "fixture", "question": "How does the product change?",
            "method": "fixture-method",
            "inputs": {"constant": {"type": "integer-text", "path": "constant.txt"}},
            "design": {"axes": {"x": [1, 2], "n": [2, 3]}, "repetitions": 2},
            "objectives": [{"metric": "value", "direction": "max"}],
        }

    def test_factorial_freeze_replay_and_tamper(self):
        write(self.study, self.seed)
        output = self.root / "run"
        plan = compile_plan(self.study, self.registry)
        original = run(plan, output, self.registry)
        self.assertEqual(original["runtime"], "passed")
        stats = compare(output)
        self.assertEqual(stats["factorial_effects"]["value"]["two_factor_contrasts"][0]
                         ["difference_of_differences"], 1)
        self.assertEqual(stats["observations"], 8)
        (self.root / "constant.txt").write_text("9", encoding="utf-8")
        rerun = self.root / "rerun"
        second = replay(output, rerun, self.registry)
        self.assertEqual(stats["mean_metrics"], compare(rerun)["mean_metrics"])
        self.assertEqual(second["plan"], original["plan"])
        with self.assertRaises(FileExistsError):
            run(plan, output, self.registry)
        qualified = learn(output, rerun, self.root / "learned")
        self.assertEqual(qualified["status"], "executable_verified")
        learned = compile_plan(self.root / "learned" / "study-spec.json", self.registry)
        self.assertEqual(len(learned["branches"]), len(original["branches"]))
        self.assertEqual(Path(learned["inputs"]["constant"]["path"]).read_text(encoding="utf-8"), "7")
        (output / "report.md").write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Changed=.*report.md"):
            verify(output)

    def test_budget_and_fixed_conflict(self):
        write(self.study, self.seed | {"design": self.seed["design"] | {"budget_percent": 50}})
        plan = compile_plan(self.study, self.registry)
        self.assertEqual(len(plan["branches"]), 4)
        self.assertEqual(plan["design"]["candidate_configurations"], 4)
        write(self.study, self.seed | {"fixed": {"x": 1}})
        with self.assertRaisesRegex(ValueError, "Fixed decision conflict"):
            compile_plan(self.study, self.registry)
        write(self.study, self.seed | {"decisions": {"detail": 2}})
        with self.assertRaisesRegex(ValueError, "inactive"):
            compile_plan(self.study, self.registry)


if __name__ == "__main__":
    unittest.main()
