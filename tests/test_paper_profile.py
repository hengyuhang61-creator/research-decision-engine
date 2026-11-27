import tempfile
import unittest
from pathlib import Path

from rde.io import validate
from rde.paper_calibration import calibrate, empirical_percentile
from rde.paper_profile import UNKNOWN, parse_document


BODY = """
<article xmlns:m="http://www.w3.org/1998/Math/MathML" xml:lang="en" article-type="research-article">
 <front><article-meta><article-id pub-id-type="doi">10.1234/profile</article-id>
  <title-group><article-title>Measurement illustration</article-title></title-group>
  <abstract><sec><title>Background</title><p>THIS ABSTRACT must remain outside the main word count.</p></sec></abstract>
 </article-meta></front>
 <body>
  <sec sec-type="methods"><title>Methods</title>
   <p>We examined the effect of the alternate numerical method on the selected reference problem using a fixed
   initial condition and a reproducible stopping rule. Grid convergence was evaluated with 4096 grid cells
   and with a comparison across earlier grids. Python was used for analysis. The estimates may change with a
   wider comparison. The confidence interval was computed under the stated assumptions.</p>
   <sec><title>Implementation</title><p>The exact source term, material constants, unit conversions and boundary
   values are stated in the supplementary material. The analysis may miss local trends under the chosen
   model. Each run used the same scalar output conditions and the same evaluation window.
   <inline-formula id="x"><m:math><m:mi>x</m:mi></m:math></inline-formula> appears in Equation 1.</p></sec>
   <disp-formula id="e1"><label>(1)</label><m:math><m:mi>x</m:mi><m:mo>=</m:mo><m:mn>2</m:mn></m:math></disp-formula>
   <fig id="f1"><label>Figure 1</label><caption><p>A scatter plot of candidates.</p></caption></fig>
   <table-wrap id="t1"><label>Table 1</label><table><tbody><tr><td>2</td></tr></tbody></table></table-wrap>
  </sec>
  <sec sec-type="conclusions"><title>4. Discussion</title><p>The computational scope is deliberately narrow.</p></sec>
 </body>
 <back><ref-list><ref id="r1"><mixed-citation>A reference.</mixed-citation></ref></ref-list></back>
</article>
"""


class PaperProfileTest(unittest.TestCase):
    def test_private_assets_and_descriptive_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "article.xml"
            path.write_text(BODY, encoding="utf-8")
            profile = parse_document(path, {"id": "a", "discipline": "engineering", "source": "local"})
            compact = parse_document(path, {"id": "a", "discipline": "engineering", "source": "local"}, details=False)
            with self.assertRaisesRegex(ValueError, "DOI conflicts"):
                parse_document(path, {"doi": "10.1234/elsewhere"})
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                parse_document(path, {"sha256": "0" * 64})
        validate("paper-profile", profile)
        validate("paper-profile", compact)
        f = profile["features"]
        self.assertEqual(f["figure_count"]["value"], 1)
        self.assertEqual(f["references_count"]["value"], 1)
        self.assertEqual(f["mesh_size"]["value"], 4096)
        self.assertEqual(f["mesh_size"]["status"], "PROXY")
        self.assertEqual(f["measurement_error"]["value"], UNKNOWN)
        self.assertEqual(f["editable_formula_count"]["value"], 2)
        self.assertEqual(profile["formulas"][0]["symbols"], ["x"])
        self.assertEqual(profile["figures"][0]["type_hints"], ["scatter"])
        self.assertEqual(profile["tables"][0]["rows"], 1)
        self.assertEqual(len(profile["software_mentions"]), 1)
        self.assertIn("methods", profile["section_features"])
        self.assertIn("discussion", profile["section_features"])
        self.assertNotIn("introduction", profile["section_features"])
        self.assertEqual(compact["figures"], [])
        self.assertEqual(compact["features"], f)

        # Profile identities vary while the repeated feature value exposes tie handling.
        papers = [compact | {"paper": compact["paper"] | {"id": f"work-{i}",
                  "doi": f"10.1122/work-{i}", "sha256": f"{i:064x}"}} for i in range(40)]
        result = calibrate([*papers, papers[3]])
        self.assertEqual(result["paper_count"], 40)
        self.assertEqual(result["coverage"]["duplicate_profiles_excluded"], 1)
        metric = result["groups"]["discipline/engineering/format/jats"]["metrics"]["figure_count"]
        self.assertEqual(metric["observed_n"], 40)
        self.assertEqual(empirical_percentile(metric["distribution"], 1), 50)
        self.assertEqual(empirical_percentile(metric["distribution"], 0), 0)
        self.assertEqual(metric["distribution"]["quantile_ci95"]["p50"], [1, 1])
        self.assertGreater(metric["holdout"]["observed"]["n"], 0)
        self.assertIsNone(result["metrics"]["mesh_size"]["distribution"])

    def test_missing_body_and_xml_entities_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.xml"
            for value in ("<article><front/></article>",
                          '<!DOCTYPE article [<!ENTITY example SYSTEM "https://example.com/test">]><article/>'):
                path.write_text(value, encoding="utf-8")
                with self.assertRaises(ValueError):
                    parse_document(path, {})


if __name__ == "__main__":
    unittest.main()
