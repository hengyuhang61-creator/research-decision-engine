import tempfile
import unittest
from pathlib import Path

from rde.publication import journal_profile, list_journals, publish_manuscript, verify_publication
from rde.registry import executable


MANUSCRIPT = {
    "schema_version": 1,
    "title": "A numerical comparison",
    "abstract": "The same observations appear under two settings.",
    "study": {"id": "frozen", "values": [1.5, 2.5]},
    "sections": [
        {"id": "methods", "blocks": [
            {"text": "We evaluated the arithmetic mean."},
            {"equation": r"\bar{x} = \frac{x_1 + x_2}{2}"},
        ]},
        {"id": "results", "blocks": [{"table": {
            "headers": ["Observation", "Value"], "rows": [["First", 1.5], ["Second", 2.5]],
            "caption": "Unchanged observations.",
        }}]},
    ],
}


class PublicationTest(unittest.TestCase):
    def test_registry_limits(self):
        identifiers = {item["id"] for item in list_journals()}
        self.assertIn("ieee-tac-paper", identifiers)
        self.assertEqual(journal_profile("compact-conference")["layout"]["columns"], 2)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "rejected"
            with self.assertRaisesRegex(ValueError, "abstract has"):
                publish_manuscript(MANUSCRIPT, root, profile="aiaa-journal-full-paper")
            self.assertFalse(root.exists())

    @unittest.skipUnless(executable("pandoc"), "Requires Pandoc for actual backend readback")
    def test_backend_readback_and_integrity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            standard = publish_manuscript(MANUSCRIPT, root / "standard", formats=["docx", "html"])
            theory = publish_manuscript(MANUSCRIPT, root / "theory", profile="theoretical-study",
                                       formats=["latex", "typst"])
            self.assertEqual(standard["study_sha256"], theory["study_sha256"])
            self.assertEqual(standard["manuscript_sha256"], theory["manuscript_sha256"])
            self.assertNotEqual(standard["profile_sha256"], theory["profile_sha256"])
            self.assertEqual(standard["observed"]["docx"]["native_equations"], 1)
            self.assertEqual(standard["observed"]["html"]["mathml_equations"], 1)
            self.assertEqual(verify_publication(root / "standard"), standard)
            (root / "standard" / "paper.html").write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inventory differs"):
                verify_publication(root / "standard")

            unsafe = MANUSCRIPT | {"sections": [{"id": "methods", "blocks": [{"equation": r"\input{secret}"}]}]}
            with self.assertRaisesRegex(ValueError, "unsupported LaTeX"):
                publish_manuscript(unsafe, root / "unsafe", formats=["latex"])
            self.assertFalse((root / "unsafe").exists())
