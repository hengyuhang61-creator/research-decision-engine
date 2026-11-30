from hashlib import sha256
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rde.paper_profile import _doi
from rde.writing_atlas import _document_sections, _sentences, analyze_writing_document
from rde.writing_benchmark import benchmark_writing
from rde.writing_calibration import _Calibration, lookup_writing_reference


class WritingCalibrationTest(unittest.TestCase):
    def test_partitioned_cohorts_normalize_case_and_abstain(self):
        fitter = _Calibration(minimum_train=2, minimum_holdout=2)
        for partition, values in (("train", (10, 20)), ("holdout", (8, 16))):
            for i, value in enumerate(values):
                fitter.add({"discipline": "engineering", "article_type": ["Research Article", "research-article"][i],
                            "venue": ["PLOS ONE", "PLoS ONE"][i], "source": {"format": "jats"},
                            "sections": {"methods": {"metrics": {"word_count": value}},
                                         **({"results": {"metrics": {"word_count": value}}} if i else {})}},
                           partition)
        cohorts, coverage = fitter.result()
        reference = {"protocol": "writing-reference-2.0", "cohorts": cohorts}
        for filter in ({"venue": "PLOS ONE"}, {"article_type": "Research Article"}):
            readback = lookup_writing_reference(reference, "methods", metric="word_count", **filter)
            self.assertEqual(readback["status"], "descriptive")
            self.assertEqual(readback["measurement"]["train_quantiles"]["p50"], 15)
            self.assertEqual(readback["measurement"]["holdout_in_training_p10_p90"], 0.5)
        sparse = lookup_writing_reference(reference, "results", venue="PLOS ONE", metric="word_count")
        self.assertEqual(sparse["status"], "abstained")
        self.assertEqual(sparse["cohort_coverage"], {"train_works": 1, "holdout_works": 1})
        self.assertEqual(coverage["facets_with_descriptive_support"]["jats/venue"], 1)
        venue = next(iter(cohorts["jats"]["venue"].values()))
        for section in ("methods", "results"):
            venue[section].pop("status")
        self.assertEqual(lookup_writing_reference(reference, "methods", venue="PLOS ONE")["status"], "available")
        self.assertEqual(lookup_writing_reference(reference, "results", venue="PLOS ONE")["status"], "abstained")
        with self.assertRaises(ValueError):
            lookup_writing_reference(reference, "methods", venue="PLOS ONE", discipline="engineering")

    def test_jats_structured_citation_and_gold_fingerprint(self):
        article_text = """<article xml:lang="en" article-type="research-article">
         <front><article-meta><article-id pub-id-type="doi">10.1234/example</article-id></article-meta></front>
         <body><sec><title>Results</title>
           <p>We observed quantitative agreement with the finite reference in all trials <xref ref-type="fig">Figure 1</xref>.</p>
           <p>""" + ("The study used a fixed measurement protocol across all trials. " * 20) + """</p>
         </sec></body></article>"""
        with TemporaryDirectory() as folder:
            path = Path(folder) / "source.xml"
            path.write_text(article_text, encoding="utf-8")
            evaluation = analyze_writing_document(path, {"discipline": "engineering"})
            section = evaluation["sections"]["results"]["metrics"]
            self.assertEqual(section["structured_reference_paragraph_fraction"], 0.5)
            self.assertEqual(section["assertion_with_reference_fraction"], 1)
            sections, paper, _ = _document_sections(path, {})
            locator, paragraph = sections[0][3][0]
            sentence = _sentences(paragraph)[0]
            gold = {"schema_version": 1, "labels": {"result": "Reports a finding"}, "works": [{
                "id": "test", "doi": _doi(paper["doi"]), "doc_sha256": paper["sha256"],
                "discipline": "engineering", "sentences": [{"code": "test-1", "role": "results",
                    "paragraph_locator": locator, "sentence_index": 1,
                    "sentence_sha256": sha256(sentence.encode()).hexdigest(), "gold": ["result"]}]}]}
            receipt = benchmark_writing(gold, {"test": path})
            self.assertEqual(receipt["labels"]["result"]["tp"], 1)
            gold["works"][0]["sentences"][0]["sentence_sha256"] = "wrong"
            with self.assertRaisesRegex(ValueError, "fingerprint differs"):
                benchmark_writing(gold, {"test": path})

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "requires atlas")
    def test_actual_pdf_path_has_no_sentence_statistics(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        with TemporaryDirectory() as folder:
            path = Path(folder) / "document.pdf"
            writer = PdfWriter()
            page = writer.add_blank_page(width=612, height=792)
            name = NameObject
            font = DictionaryObject({name("/Type"): name("/Font"), name("/Subtype"): name("/Type1"),
                                     name("/BaseFont"): name("/Helvetica")})
            page[name("/Resources")] = DictionaryObject({
                name("/Font"): DictionaryObject({name("/F1"): writer._add_object(font)})})
            paragraph = "The complete test for article length and reading order needs sufficient text."
            content = DecodedStreamObject()
            joined = " Tj T* ".join(["(Methods)", *[f"({paragraph})"] * 40])
            content.set_data(f"BT /F1 9 Tf 55 770 Td 12 TL {joined} Tj ET".encode())
            page[name("/Contents")] = writer._add_object(content)
            with path.open("wb") as stream:
                writer.write(stream)
            profile = analyze_writing_document(path, {"language": "en"})
            self.assertGreater(profile["sections"]["methods"]["metrics"]["word_count"], 350)
            self.assertNotIn("sentence_count", profile["sections"]["methods"]["metrics"])
            self.assertIsNone(profile["sections"]["methods"]["metrics"]["paragraph_count"])
