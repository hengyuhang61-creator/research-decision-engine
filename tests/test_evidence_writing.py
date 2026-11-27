import json
import unittest

from rde.decision_evidence import _compare_branch, resolve_evidence_policy
from rde.study_writing import _endpoint, _materialize
from rde.writing_standards import resolve_writing_policy


class EvidenceDraftTests(unittest.TestCase):
    def test_composition_preserves_values_and_rejects_new_digits(self):
        policy = resolve_writing_policy({"schema_version": 1, "citation_granularity": "claim",
                                         "sections": {"results": {"additional_words": [5, 15]}}})
        claims = {"value": {"statement": "The observed error was 2.03 mm.", "evidence": ["paper"]}}
        sources = {"paper": {"reference": {}}}
        draft = {"paragraphs": [{"text": "The primary metric expresses displacement discrepancy.", "claims": ["value"]}]}
        report = _materialize(json.dumps(draft), "results", claims, sources, policy)
        self.assertTrue(report[0]["text"].endswith("The observed error was 2.03 mm."))
        self.assertEqual(report[0]["citations"], ["paper"])
        draft["paragraphs"][0]["text"] = "Displacement changed by 9 mm."
        with self.assertRaisesRegex(ValueError, "digit"):
            _materialize(json.dumps(draft), "results", claims, sources, policy)
        draft["paragraphs"][0].update(text="The primary metric expresses displacement discrepancy.", claims=["value", "value"])
        with self.assertRaisesRegex(ValueError, "one anchor"):
            _materialize(json.dumps(draft), "results", claims, sources, policy)

    def test_writing_endpoint_rejects_remote_and_redirect_paths(self):
        self.assertTrue(_endpoint("http://127.0.0.1:4000/v1/chat/completions"))
        for endpoint in ("http://example.com:4000/v1/chat/completions", "http://127.0.0.1:4000/else"):
            with self.assertRaises(ValueError):
                _endpoint(endpoint)

    def test_research_gates_distinguish_missing_and_outside(self):
        policy = resolve_evidence_policy({"schema_version": 1, "claim": "Reference agreement",
                                          "gates": {"e": {"max": 0.02}, "coefficient": {"max": 0.01}},
                                          "tier": "source-linked"})
        row = {"runtime": "passed", "quantitative_checks": {"observed": True},
               "result": {"metrics": {"e": 0.03}, "evidence": {}}}
        checks = _compare_branch(row, policy["gates"], policy["requirements"])
        self.assertEqual(checks["e"]["status"], "outside")
        self.assertEqual(checks["coefficient"]["status"], "missing")
