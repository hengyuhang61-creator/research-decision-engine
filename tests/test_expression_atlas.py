import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rde.figure_atlas import render_figure, verify_figure
from rde.math_objects import compile_equation, render_equation, verify_equation
from rde.writing_atlas import analyze_writing, control_writing, writing_reference


class WritingAtlasTest(unittest.TestCase):
    def test_measurement_and_evidenced_style_control(self):
        sections = {"results": [{"id": "r", "move": "result", "claims": ["error"], "evidence": ["run"],
                                "variants": {"full": "We observed 0.1 errors. Figure 1 shows the results.",
                                             "concise": "We observed 0.1 errors in Figure 1."}}]}
        full = control_writing(sections, {})
        concise = control_writing(sections, {"variant": "concise", "sections": {
            "results": {"word_max": 9, "require_moves": ["result"]}}})
        self.assertEqual(full["science_fingerprint"], concise["science_fingerprint"])
        self.assertTrue(concise["met"])
        self.assertLess(concise["observed"]["sections"]["results"]["metrics"]["word_count"],
                        full["observed"]["sections"]["results"]["metrics"]["word_count"])
        self.assertIn("result", concise["observed"]["sections"]["results"]["move_locations"])
        sections["results"][0]["variants"]["concise"] = "We observed 0.9 errors in Figure 1."
        with self.assertRaisesRegex(ValueError, "numeric literals changed"):
            control_writing(sections, {"variant": "concise"})

    def test_paper_deduplication_and_insufficient_reference(self):
        paper = analyze_writing({"introduction": ["Previous work [14] has left the mechanism unclear."]},
                               discipline="engineering")
        report = paper | {"source": {"doi": "10.0000/test", "sha256": "abc", "format": "jats"}}
        repeated = paper | {"source": {"doi": "https://doi.org/10.0000/test",
                                      "sha256": "def", "format": "pdf"}}
        fitted = writing_reference([report, repeated], discipline="engineering")
        self.assertEqual(fitted["work_count"], 1)
        self.assertEqual(fitted["excluded"]["duplicate_work"], 1)
        self.assertIsNone(fitted["by_format"]["jats"]["introduction"]["word_count"]["quartiles"])


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("matplotlib", "pypdf")), "requires science and atlas")
class FigureAtlasTest(unittest.TestCase):
    def test_units_uncertainty_and_export_tamper(self):
        spec = {"id": "sample", "width_mm": 85, "height_mm": 60, "font_pt": 9,
                "data_source": {"id": "test", "kind": "schematic"}, "caption": "Positive test intervals.",
                "panels": [{"id": "response", "kind": "errorbar", "legend": True,
                            "x": {"quantity": "Time", "unit": "s", "ticks": [1, 2]},
                            "y": {"quantity": "Length", "unit": "m", "scale": "log"},
                            "series": [{"data": "points", "label": "Samples"}]}]}
        data = {"points": {"x": [1, 2], "y": [2, 1], "yerr": [[0.2, 0.1], [0.4, 0.3]]}}
        with TemporaryDirectory() as folder:
            root = Path(folder) / "figure"
            receipt = render_figure(spec, data, root)
            self.assertEqual(verify_figure(root), receipt)
            self.assertAlmostEqual(receipt["artifact_readback"]["svg"]["width_mm"], 85, places=5)
            self.assertIn("Length [m]", receipt["artifact_readback"]["svg"]["texts"])
            data["points"]["yerr"][0][0] = 3
            with self.assertRaisesRegex(ValueError, "crosses zero"):
                render_figure(spec, data, Path(folder) / "invalid")
            (root / "figure.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "files differ"):
                verify_figure(root)


@unittest.skipUnless(importlib.util.find_spec("sympy"), "requires science")
class MathObjectsTest(unittest.TestCase):
    def test_symbolic_units_editable_receipt_and_domain_error(self):
        spec = {"id": "definition", "symbols": {
                    "u": {"quantity": "Velocity", "units": {"m": 1, "s": -1}},
                    "x": {"quantity": "Distance", "units": {"m": 1}},
                    "t": {"quantity": "Time", "units": {"s": 1}}},
                "lhs": "u", "rhs": {"op": "div", "args": ["x", "t"]},
                "samples": [{"u": 2, "x": 6, "t": 3}]}
        observation = compile_equation(spec)
        self.assertEqual(observation["units"], {"m": 1, "s": -1})
        self.assertTrue(observation["verification"]["samples"][0]["holds"])
        with self.assertRaisesRegex(ValueError, "different dimensions"):
            compile_equation(spec | {"rhs": "x"})
        with self.assertRaisesRegex(ValueError, "outside the real finite domain"):
            compile_equation(spec | {"samples": [{"u": 1, "x": 1, "t": 0}]})
        with TemporaryDirectory() as folder:
            root = Path(folder) / "equation"
            receipt = render_equation(spec, root)
            self.assertEqual(verify_equation(root), receipt)
            inputs = json.loads((root / "equation.json").read_text(encoding="utf-8"))
            self.assertEqual(inputs, spec)
