"""Derive the Euler–Bernoulli reference with SymPy and compare a verified numerical result."""
import json
from pathlib import Path
import sys

import sympy as sp


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    inputs = load(sys.argv[1])["inputs"]
    model = load(inputs["elastic_inputs"])
    observed = load(inputs["elastic_result"])["metrics"]["tip_deflection_mm"]
    length, width, height = (sp.Rational(str(value)) for value in model["dimensions_m"])
    modulus, force = (sp.Rational(str(model[key])) for key in ("young_pa", "force_n"))
    if min(length, width, height, modulus, force) <= 0:
        raise ValueError("This derivation requires positive dimensions, modulus and load")

    x = sp.Symbol("x", real=True)
    L, E, I, F = sp.symbols("L E I F", positive=True)
    a, b, c, d = sp.symbols("a b c d")
    deflection = a + b * x + c * x**2 + d * x**3
    conditions = [deflection.subs(x, 0), sp.diff(deflection, x).subs(x, 0),
                  sp.diff(deflection, x, 2).subs(x, L),
                  E * I * sp.diff(deflection, x, 3).subs(x, L) + F]
    constants = sp.solve(conditions, (a, b, c, d))
    solution = sp.factor(deflection.subs(constants))
    tip = sp.simplify(solution.subs(x, L))
    reference = float(1000 * tip.subs({L: length, E: modulus, I: width * height**3 / 12, F: force}))
    discrepancies = [sp.simplify(value.subs(constants)) for value in conditions]
    if any(discrepancies) or sp.diff(solution, x, 4) != 0:
        raise ValueError("Symbolic boundary or governing-equation check failed")

    Path("beam-solution.tex").write_text(
        "\\[\n" + "w(x)=" + sp.latex(solution) + ",\\qquad w(L)=" + sp.latex(tip) + "\n\\]\n",
        encoding="utf-8")
    result = {
        "metrics": {"tip_reference_mm": reference, "observed_tip_mm": observed,
                    "tip_relative_discrepancy": abs(observed - reference) / reference},
        "scientific_status": "symbolically_verified_reference",
        "findings": ["The solved deflection polynomial satisfies four boundary equations and w'''' = 0.",
                     "The numerical result was compared with the independently derived tip reference."],
        "limitations": ["Euler–Bernoulli theory assumes a slender beam and neglects shear deformation and three-dimensional clamp effects."],
        "software": [{"name": "SymPy", "version": sp.__version__}],
        "evidence": {"tip_reference_mm": ["beam-solution.tex"]},
    }
    Path("result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
