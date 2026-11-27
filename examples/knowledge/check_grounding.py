"""Offline regression for the source-to-method contract, with a short published excerpt."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import unittest

from rde.io import read
from rde.knowledge import paper_to_method


class GroundingTest(unittest.TestCase):
    def test_cavity_passages_bind_to_candidate_and_reject_changed_source(self):
        url = "https://arxiv.org/pdf/2407.10093v1"
        passage = ("the other three walls obey the no slip condition. "
                   "so in this study Re=100 is adopted as an example.")
        digest = sha256(passage.encode()).hexdigest()
        paper = {"paper": {"title": "Non-uniform mesh based FDM simulation of lid-driven cavity problem", "url": url},
                 "sections": [{"id": "pdf-page-2", "text": passage, "text_sha256": digest,
                               "url": url, "locator": "PDF viewer page 2"}],
                 "metadata": {"provider": "arxiv"}, "full_text": {"status": "fixture"}, "linked_assets": []}
        mapping = read(Path(__file__).with_name("cavity_mapping.json"))
        grounded = paper_to_method(paper, mapping)
        self.assertEqual(grounded["method"]["status"], "candidate")
        self.assertEqual(grounded["method"]["sources"][1]["text_sha256"], digest)
        self.assertEqual(len(grounded["evidence"]["reported_claims"]), 2)
        self.assertEqual([claim["kind"] for claim in grounded["evidence"]["proposed_claims"]], ["inferred", "hypothesis"])

        altered = deepcopy(paper)
        altered["sections"][0]["text"] += " Edited source."
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            paper_to_method(altered, mapping)
        mapping["claims"][0]["excerpt"] = "independent experimental measurements"
        with self.assertRaisesRegex(ValueError, "verbatim passage"):
            paper_to_method(paper, mapping)


if __name__ == "__main__":
    unittest.main()
