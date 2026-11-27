import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rde.academic import academic_standards, resolve_academic_task
from rde.academic_evidence import task_fingerprint
from rde.registry import Registry


class AcademicTaskTests(unittest.TestCase):
    def test_scope_types_and_override(self):
        course = {"schema_version": 1, "id": "course", "request": "请帮我写一份课程论文。",
                  "context": {"institution": "MIT", "course": "11.013J Spring 2025"},
                  "overrides": {"target_body_pages": 20}}
        report = resolve_academic_task(course)
        self.assertEqual(report["task_type"]["id"], "course_paper")
        self.assertEqual(report["settings"]["target_body_pages"]["value"], {"min": 8, "max": 10})
        self.assertEqual(report["completion"]["status"], "needs_decision")
        self.assertIn("pdf", report["deliverables"])
        self.assertNotIn("simulation", [step["id"] for step in report["path"]])
        course["context"]["course"] = "11.013J Spring 2026"
        report = resolve_academic_task(course)
        self.assertEqual(report["settings"]["target_body_pages"]["value"], 20)
        self.assertNotIn("pdf", report["deliverables"])
        self.assertEqual(len({task_type for row in academic_standards()["records"]
                              for task_type in row["scope"]["task_types"]}), 13)
        ambiguous = {"schema_version": 1, "id": "ambiguous", "request": "写篇 SCI论文"}
        self.assertIsNone(resolve_academic_task(ambiguous)["task_type"]["id"])

    def test_novel_mcp_candidate_and_registry_constraint(self):
        task = {"schema_version": 1, "id": "simulation", "request": "工程技术报告",
                "study_approach": "simulation", "preferred_capabilities": ["lab-tools:run_model"],
                "capability_requirements": {"simulation": {"software": "approved-native-solver"}}}
        inventory = {
            "schema_version": 1, "mcp_servers": [{"id": "lab-tools", "tools": [
                {"name": "run_model", "description": "Run a reviewed model",
                 "inputSchema": {"type": "object"}}]}],
            "bindings": {"lab-tools:run_model": ["simulation"]},
        }
        with TemporaryDirectory() as root:
            report = resolve_academic_task(task, inventory=inventory, registry=Registry(root))
        stage = next(step for step in report["path"] if step["id"] == "simulation")
        self.assertEqual(stage["selected_capability"], "lab-tools:run_model")
        self.assertEqual(stage["status"], "pending")
        self.assertEqual(stage["candidate_capabilities"], ["lab-tools:run_model"])

    def test_late_evidence_preserves_failure_and_blocks_unrun_claim(self):
        task = {"schema_version": 1, "id": "data-study", "request": "Engineering report",
                "study_approach": "data"}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data.csv"
            data.write_bytes(b"a,b\n1,2\n")
            artifact = {"path": data.name, "sha256": hashlib.sha256(data.read_bytes()).hexdigest()}
            ledger = {"schema_version": 1, "task_id": task["id"], "task_sha256": task_fingerprint(task),
                      "receipts": [{"id": "data", "stage": "data", "kind": "dataset",
                                    "status": "completed", "summary": "Observed dataset", "artifact": artifact},
                                   {"id": "attempt", "stage": "analysis", "kind": "data_analysis",
                                    "status": "failed", "summary": "Tool failed to start"}]}
            report = resolve_academic_task(task, ledger=ledger, root=root)
            stage = next(step for step in report["path"] if step["id"] == "analysis")
            self.assertEqual(stage["status"], "needs_recovery")
            ledger["claims"] = [{"id": "result", "kind": "computed_result", "statement": "Observed an effect.",
                                 "evidence": ["attempt"]}]
            with self.assertRaisesRegex(ValueError, "requires matching completed evidence"):
                resolve_academic_task(task, ledger=ledger, root=root)
            del ledger["claims"]
            data.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "artifact SHA-256 mismatch"):
                resolve_academic_task(task, ledger=ledger, root=root)


if __name__ == "__main__":
    unittest.main()
