import tempfile
import unittest
from pathlib import Path

from rde.io import digest
from rde.paper_atlas import atlas_evidence, atlas_records, atlas_reference, atlas_summary, build_atlas
from rde.paper_corpus import _database, _store, import_fulltext, profile_corpus

from test_paper_profile import BODY


class AtlasTest(unittest.TestCase):
    def test_overlay_preserves_origin_and_defaults_to_public(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = root / "corpus"
            corpus.mkdir()
            metadata = {"id": "external", "title": "A public article", "discipline": "engineering",
                        "license": "CC BY", "url": "https://example.org/article", "format": "jats",
                        "source": "pmc-oa-aws"}
            with _database(corpus) as conn:
                self.assertEqual(_store(conn, corpus, "pmc:external", metadata, BODY.encode(), 0), "ready")
            original = root / "private.xml"
            original.write_text(BODY.replace("profile", "private"), encoding="utf-8")
            import_fulltext(corpus, original, metadata | {"id": "private", "title": "Private work"})
            profile_corpus(corpus, workers=1)
            before = digest(corpus / "atlas.sqlite")

            overlay = root / "overlay"
            self.assertEqual(build_atlas(overlay, corpora=[corpus])["public"]["layers"]["statistical"], 1)
            self.assertEqual(digest(corpus / "atlas.sqlite"), before)
            self.assertNotIn("private", atlas_summary(overlay))
            public = atlas_records(overlay, layer="inventory")
            self.assertEqual(len(public), 1)
            self.assertNotIn("path", public[0])
            self.assertEqual(atlas_records(overlay, layer="inventory", search="Private"), [])
            keys = atlas_records(overlay, layer="inventory", search="Private", include_private=True)
            self.assertEqual(keys[0]["visibility"], "private")
            self.assertTrue(keys[0]["path"])
            with self.assertRaisesRegex(ValueError, "No accessible"):
                atlas_evidence(overlay, keys[0]["key"])
            self.assertEqual(atlas_evidence(overlay, public[0]["key"])["full_text"]["sha256"], public[0]["sha256"])
            self.assertEqual(atlas_reference(overlay, "figure_count")["reference"][0]["median"], 1)


if __name__ == "__main__":
    unittest.main()
