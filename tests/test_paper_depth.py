from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rde.io import digest, write
from rde.paper_atlas import build_atlas
from rde.paper_corpus import import_fulltext, profile_corpus
from rde.paper_depth import analyze_paper, evaluate_depth

from test_paper_profile import BODY


class PaperDepthTest(unittest.TestCase):
    def test_jats_source_check_and_private_abstention(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "paper.xml"
            source.write_text(BODY.replace("Grid convergence was evaluated", "The weak form uses quadrature points. Grid convergence was evaluated"),
                              encoding="utf-8")
            corpus = root / "corpus"
            import_fulltext(corpus, source, {
                "id": "fixture", "title": "Local weak form manuscript", "discipline": "structural-engineering",
                "url": "https://example.org/article", "license": "private", "format": "jats",
            })
            profile_corpus(corpus, workers=1)
            overlay = root / "overlay"
            build_atlas(overlay, corpora=[corpus])
            key = "local:local:local:fixture"
            with self.assertRaisesRegex(ValueError, "No accessible"):
                analyze_paper(overlay, key)
            report = analyze_paper(overlay, key, include_private=True)
            quadrature = next(item for item in report["observations"] if item["slot"] == "quadrature")
            self.assertEqual(quadrature["level"], "machine_candidate")
            self.assertEqual(report["reuse_rules"][0]["level"], "candidate_reuse_rule")
            self.assertTrue(quadrature["evidence"]["locator"].startswith("/article/body/"))
            self.assertEqual(report["subject_matter_validation"], "not_performed")
            fixture = {"schema_version": 1, "cases": [{
                "key": key, "sha256": digest(source), "profile": "finite-element", "checks": [
                    {"slot": "weak_form", "expected": "present", "locator": quadrature["evidence"]["locator"],
                     "excerpt": "The weak form uses quadrature points."},
                    {"slot": "quadrature", "expected": "present", "locator": quadrature["evidence"]["locator"],
                     "excerpt": "The weak form uses quadrature points."},
                    {"slot": "symbolic_backend", "expected": "abstain"},
                ],
            }]}
            path = root / "review.json"
            write(path, fixture)
            self.assertEqual(evaluate_depth(overlay, path, include_private=True)["outcomes"],
                             {"recovered": 2, "verified_abstention": 1})
            reviewed = analyze_paper(overlay, key, include_private=True, review=path)
            self.assertEqual(reviewed["reuse_rules"][0]["level"], "source_checked_reuse_rule")
            fixture["cases"][0]["sha256"] = "0" * 64
            write(path, fixture)
            with self.assertRaisesRegex(ValueError, "exact source digest"):
                analyze_paper(overlay, key, review=path, include_private=True)


if __name__ == "__main__":
    unittest.main()
