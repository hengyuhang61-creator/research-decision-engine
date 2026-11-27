"""Check the real CAD to elasticity adapter handoff when optional solvers are installed."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

from rde import Registry, compile_plan, run, verify
from rde.io import read, write


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "stage2"


@unittest.skipUnless(
    all(importlib.util.find_spec(module) for module in ("build123d", "skfem", "meshio")),
    "Requires the optional CAD/FEA dependencies",
)
class CantileverHandoff(unittest.TestCase):
    def test_step_handoff_deflection_and_checksum_refusal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            registry = Registry(root / "registry")
            cad = root / "cad"
            generated = run(compile_plan(EXAMPLES / "cantilever-cad.json", registry), cad, registry)
            self.assertEqual(generated["runtime"], "passed")
            self.assertEqual(generated["branches"][0]["result"]["metrics"]["solid_count"], 1)
            self.assertTrue(all(generated["branches"][0]["quantitative_checks"].values()))
            verify(cad)
            geometry = cad / "branches" / "b0001-r1"
            step = geometry / "model.step"
            inputs = {"geometry_step": {"type": "step", "path": str(step)},
                      "geometry_spec": {"type": "json", "path": str(geometry / "geometry.json")}}
            spec = read(EXAMPLES / "cantilever-fea.json")
            spec["design"]["axes"]["axial_cells"] = [16]
            spec["inputs"] = inputs
            plan_path = root / "fea.json"
            write(plan_path, spec)

            fea = root / "elasticity"
            calculated = run(compile_plan(plan_path, registry), fea, registry)
            self.assertEqual(calculated["runtime"], "passed")
            outcome = calculated["branches"][0]
            self.assertTrue(all(outcome["quantitative_checks"].values()))
            metrics = outcome["result"]["metrics"]
            self.assertAlmostEqual(metrics["beam_theory_mm"], 2 / 7, places=10)
            self.assertAlmostEqual(metrics["tip_deflection_mm"], 0.23591007, delta=1e-5)
            self.assertAlmostEqual(metrics["tip_center_z_mm"], metrics["tip_deflection_mm"], delta=1e-4)
            self.assertTrue((fea / "branches" / "b0001-r1" / "displacement.vtu").is_file())
            verify(fea)

            changed = root / "changed.step"
            changed.write_bytes(step.read_bytes() + b"\n")
            inputs["geometry_step"]["path"] = str(changed)
            write(plan_path, spec)
            refusal = root / "refusal"
            rejected = run(compile_plan(plan_path, registry), refusal, registry)
            self.assertEqual(rejected["runtime"], "has_failures")
            branch = refusal / "branches" / "b0001-r1"
            self.assertIn("STEP SHA-256 does not match", (branch / "adapter.log").read_text())
            self.assertFalse((branch / "displacement.vtu").exists())


if __name__ == "__main__":
    unittest.main()
