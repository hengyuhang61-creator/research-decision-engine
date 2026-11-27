import unittest

from rde import map_decisions, parameter_catalog
from rde.registry import Registry
from rde.specification import compile_plan


class StandardsTest(unittest.TestCase):
    def setUp(self):
        self.config = {"schema_version": 1, "id": "longley-test", "question": "Which precision is suitable?",
                       "goal": "Match certified results", "mode": "human", "method": "nist-longley-linear"}

    def test_catalog_and_execution_mapping(self):
        catalog = parameter_catalog()["parameters"]
        entry = catalog["statistics.arithmetic"]
        self.assertEqual(entry["range"], ["float32", "float64"])
        self.assertTrue(entry["name"]["zh"])
        mapped = map_decisions(self.config | {"standards": {"validation.precision-profile": "quick",
                                                           "statistics.linear-solver": "svd"}})
        self.assertEqual(mapped["task"]["decisions"], {"arithmetic": "float32", "scaling": True, "solver": "svd"})
        registry = Registry()
        if any(option["eligible"] for option in registry.discover({"method": self.config["method"]})):
            plan = compile_plan(mapped["task"], registry)
            self.assertEqual(plan["branches"][0]["decisions"]["arithmetic"], "float32")

    def test_disallows_unmapped_values_and_axis_conflict(self):
        with self.assertRaisesRegex(ValueError, "no execution mapping"):
            map_decisions(self.config | {"standards": {"mathematics.formula-density": 90}})
        with self.assertRaisesRegex(ValueError, "experiment axis"):
            map_decisions(self.config | {"standards": {"statistics.scaling": False},
                                         "design": {"axes": {"scaling": [True, False]}}})
        with self.assertRaisesRegex(ValueError, "requires boolean"):
            map_decisions(self.config | {"standards": {"statistics.scaling": 1}})
