import json
import unittest

from rde.decision_evidence import _compare_branch, resolve_evidence_policy
from rde.study_writing import _endpoint, _generated_prose, _materialize, _prompt
from rde.writing_standards import resolve_writing_policy


class EvidenceDraftTests(unittest.TestCase):
    def test_composition_preserves_values_and_rejects_new_digits(self):
        policy = resolve_writing_policy({"schema_version": 1, "citation_granularity": "claim",
                                         "sections": {"results": {"additional_words": [5, 15]}}})
        claims = {"value": {"statement": "The observed error was 2.03 mm.", "evidence": ["paper"]}}
        sources = {"paper": {"reference": {}}}
        draft = {"paragraphs": ["The primary metric expresses displacement discrepancy."]}
        report = _materialize(json.dumps(draft), "results", claims, sources, policy)
        self.assertTrue(report[0]["text"].endswith("The observed error was 2.03 mm."))
        self.assertEqual(report[0]["citations"], ["paper"])
        draft["paragraphs"][0] = "Displacement changed by 9 mm."
        with self.assertRaisesRegex(ValueError, "digit"):
            _materialize(json.dumps(draft), "results", claims, sources, policy)
        draft["paragraphs"] = ["The primary metric expresses displacement discrepancy."] * 2
        with self.assertRaisesRegex(ValueError, "exactly"):
            _materialize(json.dumps(draft), "results", claims, sources, policy)

    def test_inline_markers_bind_verbatim_claims_to_sentence_positions(self):
        policy = resolve_writing_policy({"schema_version": 1, "claim_layout": "inline",
                                         "sections": {"results": {"additional_words": [5, 15]}}})
        claims = {
            "value-1": {"kind": "computed", "statement": "The observed error was 2.03 mm.", "evidence": ["paper"]},
            "scope": {"kind": "limitation", "statement": "The error describes the supplied cases.", "evidence": ["study"]},
        }
        sources = {"paper": {"reference": {}}, "study": {}}
        prose = "The metric captures local displacement. [[scope]] This comparison concerns one baseline. [[value-1]]"
        report, = _materialize(json.dumps({"paragraphs": [prose]}), "results", claims, sources, policy)
        self.assertEqual(report["text"], "The metric captures local displacement. The error describes the supplied cases."
                         " This comparison concerns one baseline. The observed error was 2.03 mm.")
        self.assertEqual(report["claims"], ["scope", "value-1"])
        self.assertEqual(report["evidence"], ["paper", "study"])
        self.assertEqual(report["citations"], ["paper"])
        self.assertEqual(report["additional_words"], 10)
        self.assertEqual(_generated_prose(report, claims),
                         "The metric captures local displacement.\nThis comparison concerns one baseline.")
        self.assertIn('"marker": "[[value-1]]"', _prompt("results", claims, policy, None, "Displacement"))
        for invalid, message in (
            (prose.replace("[[scope]]", ""), "exactly once"),
            (prose.replace("[[scope]]", "[[value-1]]"), "exactly once"),
            (prose.replace("[[scope]]", "[[other]]"), "exactly once"),
            (prose.replace("[[scope]]", "[[scope]]."), "separate sentences"),
            (prose.replace("[[scope]]", "[[scope]] [[broken."), "exact claim markers"),
            (prose.replace("one baseline", "9 baselines"), "digit"),
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, message):
                _materialize(json.dumps({"paragraphs": [invalid]}), "results", claims, sources, policy)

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
