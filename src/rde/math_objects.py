"""Dimension-checked mathematical objects with editable publication formats."""

from fractions import Fraction
from html import unescape
from math import isfinite
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .io import inventory, read, valid_id, write
from .registry import executable

_SI = ("m", "kg", "s", "A", "K", "mol", "cd")
_ZERO = (Fraction(0),) * len(_SI)
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]{0,15}\Z")
_GREEK = frozenset(("alpha", "beta", "gamma", "delta", "epsilon", "eta", "theta", "lambda",
                    "mu", "nu", "xi", "pi", "rho", "sigma", "tau", "phi", "psi", "omega"))
_OPERATIONS = {"add": (2, 8), "sub": (2, 2), "mul": (2, 8), "div": (2, 2),
               "pow": (2, 2), "neg": (1, 1), "sqrt": (1, 1), "sin": (1, 1),
               "cos": (1, 1), "exp": (1, 1), "log": (1, 1), "derivative": (2, 3)}
_RELATIONS = {"eq": ("Eq", "=", "=", "="), "lt": ("Lt", "<", "<", "<"),
              "le": ("Le", r"\le", "≤", "<="), "gt": ("Gt", ">", ">", ">"),
              "ge": ("Ge", r"\ge", "≥", ">=")}
_OMML = "http://schemas.openxmlformats.org/officeDocument/2006/math"
_MATHML = "http://www.w3.org/1998/Math/MathML"

SOURCES = {"si_dimensions": "https://www.bipm.org/en/publications/si-brochure",
           "mathml": "https://www.w3.org/TR/MathML3/",
           "office_math": "https://ecma-international.org/publications-and-standards/standards/ecma-376/",
           "symbolic_printer": "https://docs.sympy.org/latest/modules/printing.html"}


def _scaled(dimension, factor):
    return tuple(value * factor for value in dimension)


def _combine(dimensions):
    return tuple(map(sum, zip(*dimensions, strict=True)))


def _units(dimension):
    return {unit: int(value) if value.denominator == 1 else str(value)
            for unit, value in zip(_SI, dimension, strict=True) if value}


def _number(value):
    return type(value) in {int, float} and -1e15 <= value <= 1e15 and isfinite(value)


def _symbols(spec, sympy):
    variables = spec.get("symbols", {})
    if not isinstance(variables, dict) or len(variables) > 64:
        raise ValueError("Provide up to 64 declared symbols")
    symbols = {}
    for name, metadata in variables.items():
        if not _NAME.fullmatch(name):
            raise ValueError(f"Invalid formula symbol: {name}")
        if (not isinstance(metadata, dict) or set(metadata) - {"quantity", "units", "positive", "nonzero"}
                or not isinstance(metadata.get("quantity"), str) or not metadata["quantity"].strip()):
            raise ValueError(f"{name}: provide a named quantity, SI unit exponents and optional assumptions")
        powers = metadata.get("units")
        if (not isinstance(powers, dict) or set(powers) - set(_SI)
                or any(type(power) is not int or abs(power) > 12 for power in powers.values())):
            raise ValueError(f"{name}: declare SI base-unit exponents as integers −12 through 12; use {{}} for dimensionless")
        assumptions = {key: metadata[key] for key in ("positive", "nonzero") if key in metadata}
        if any(value is not True for value in assumptions.values()):
            raise ValueError(f"{name}: omit assumptions or set them to true")
        expression = sympy.Symbol(name, real=True, **assumptions)
        rendered = name if len(name) == 1 or name in _GREEK else f'upright("{name}")'
        symbols[name] = expression, tuple(Fraction(powers.get(unit, 0)) for unit in _SI), rendered
    return symbols


def _compile(tree, symbols, sympy, budget, constraints, depth=0):
    budget[0] -= 1
    if depth > 10 or budget[0] < 0:
        raise ValueError("Mathematical expression exceeds its depth or node limit")
    if isinstance(tree, str):
        if tree not in symbols:
            raise ValueError(f"Undeclared formula symbol: {tree}")
        expression, dimension, typst = symbols[tree]
        return expression, dimension, typst, 1
    if _number(tree):
        pretty = format(tree, ".15g") if isinstance(tree, float) else str(tree)
        if "e" in pretty:
            coefficient, exponent = pretty.split("e")
            pretty = f"{coefficient} times 10^({int(exponent)})"
        return sympy.Rational(str(tree)), _ZERO, pretty, 1
    if not isinstance(tree, dict) or set(tree) != {"op", "args"}:
        raise ValueError("Use a number, declared symbol or {op, args} mathematical expression")
    op, args = tree["op"], tree["args"]
    if not isinstance(op, str) or op not in _OPERATIONS or not isinstance(args, list):
        raise ValueError(f"Invalid formula operation: {op}")
    minimum, maximum = _OPERATIONS[op]
    if not minimum <= len(args) <= maximum:
        raise ValueError(f"{op}: expected {minimum}–{maximum} operands")
    operands = [_compile(arg, symbols, sympy, budget, constraints, depth + 1) for arg in args]
    expressions, dimensions, typst, cost = zip(*operands, strict=True)
    a = expressions[0]
    if op in {"add", "sub"}:
        if any(dim != dimensions[0] for dim in dimensions):
            raise ValueError(f"{op}: operand dimensions differ")
        values = expressions if op == "add" else (a, sympy.Mul(-1, expressions[1], evaluate=False))
        return sympy.Add(*values, evaluate=False), dimensions[0], f"({' + '.join(typst) if op == 'add' else ' - '.join(typst)})", sum(cost)
    if op == "mul":
        return sympy.Mul(*expressions, evaluate=False), _combine(dimensions), "(" + " times ".join(typst) + ")", sum(cost)
    if op == "div":
        if expressions[1].is_zero is True:
            raise ValueError("Division denominator is identically zero")
        constraints.append(("neq_zero", expressions[1]))
        inverse = sympy.Pow(expressions[1], -1, evaluate=False)
        return (sympy.Mul(a, inverse, evaluate=False),
                _combine((dimensions[0], _scaled(dimensions[1], -1))),
                f"frac({typst[0]}, {typst[1]})", sum(cost))
    if op == "pow":
        exponent = args[1]
        if type(exponent) is not int or abs(exponent) > 8:
            raise ValueError("Power exponent must be an integer −8 through 8")
        complexity = max(1, abs(exponent)) * cost[0]
        if complexity > 80:
            raise ValueError("Nested powers exceed the symbolic complexity limit")
        if exponent < 0:
            constraints.append(("neq_zero", a))
        if exponent < 0 and a.is_zero is True:
            raise ValueError("A zero base cannot have a negative exponent")
        return (sympy.Pow(a, exponent, evaluate=False), _scaled(dimensions[0], exponent),
                f"({typst[0]})^({typst[1]})", complexity)
    if op == "neg":
        return sympy.Mul(-1, a, evaluate=False), dimensions[0], f"(-{typst[0]})", cost[0]
    if op == "sqrt":
        constraints.append(("nonnegative", a))
        return (sympy.Pow(a, sympy.Rational(1, 2), evaluate=False),
                _scaled(dimensions[0], Fraction(1, 2)), f"sqrt({typst[0]})", cost[0])
    if op == "derivative":
        order = args[2] if len(args) == 3 else 1
        if not isinstance(args[1], str) or type(order) is not int or not 1 <= order <= 4:
            raise ValueError("Derivative requires a declared variable and an order from 1 through 4")
        from sympy.printing.conventions import requires_partial
        differential = "partial" if requires_partial(a) else "d"
        count = f"^({order})" if order > 1 else ""
        return (sympy.Derivative(a, (expressions[1], order), evaluate=False),
                _combine((dimensions[0], _scaled(dimensions[1], -order))),
                f"frac({differential}{count}, {differential} {typst[1]}{count}) {typst[0]}", order * sum(cost))
    if dimensions[0] != _ZERO:
        raise ValueError(f"{op}: function argument must be dimensionless")
    if op == "log":
        constraints.append(("positive", a))
    return getattr(sympy, op)(a, evaluate=False), _ZERO, f"{op}({typst[0]})", cost[0]


def _unicode_xml(fragment):
    # SymPy presentation MathML emits named Unicode entities without a DTD.
    return re.sub(r"&[A-Za-z][A-Za-z0-9]+;", lambda match: (
        match[0] if match[0] in {"&amp;", "&lt;", "&gt;", "&quot;", "&apos;"} else unescape(match[0])
    ), fragment)


def compile_equation(spec):
    """Compile a bounded expression tree without evaluating user-provided source strings."""
    try:
        import sympy
        from sympy.printing.mathml import mathml
    except ImportError as exc:
        raise ValueError("Install this RDE distribution with the science extra to use symbolic equations") from exc

    if not isinstance(spec, dict) or set(spec) - {
            "id", "symbols", "lhs", "rhs", "source", "relation", "identity", "samples"}:
        raise ValueError("Unsupported equation specification")
    name = valid_id(spec["id"])
    source = spec.get("source")
    if source is not None and (not isinstance(source, str) or not source.startswith("https://")):
        raise ValueError("The equation source must be an HTTPS URL")
    if "lhs" not in spec or "rhs" not in spec:
        raise ValueError("An equation requires lhs and rhs expression trees")
    operation = spec.get("relation", "eq")
    if operation not in _RELATIONS:
        raise ValueError("Unsupported mathematical relation")
    symbols = _symbols(spec, sympy)
    budget = [160]
    constraints = []
    left, dimension, left_typst, left_cost = _compile(spec["lhs"], symbols, sympy, budget, constraints)
    # A literal zero can denote the zero of the other expression's dimension.
    right, right_dim, right_typst, right_cost = _compile(spec["rhs"], symbols, sympy, budget, constraints)
    if dimension != right_dim and left != 0 and right != 0:
        raise ValueError("Equation relates quantities with different dimensions")
    if left == 0:
        dimension = right_dim
    if left_cost + right_cost > 160:
        raise ValueError("Equation exceeds the symbolic complexity limit")
    free_symbols = sorted(left.free_symbols | right.free_symbols, key=lambda item: item.name)
    relation, latex_relation, _, typst_relation = _RELATIONS[operation]
    symbol_relation = getattr(sympy, relation)
    identity = spec.get("identity", False)
    if type(identity) is not bool or (identity and operation != "eq"):
        raise ValueError("Symbolic identity checking applies to equations only")
    symbolic = "not_requested"
    if identity:
        difference = sympy.simplify(left.doit() - right.doit())
        symbolic = "zero_after_simplification" if difference == 0 else "not_established"
    samples = spec.get("samples", [])
    if not isinstance(samples, list) or len(samples) > 32:
        raise ValueError("Provide at most 32 numerical samples")
    checked = []
    variable_names = [value.name for value in free_symbols]
    for sample in samples:
        if (not isinstance(sample, dict) or set(sample) != set(variable_names)
                or any(not _number(value) for value in sample.values())):
            raise ValueError("Sample values must be finite numbers for exactly the free symbols")
        values = {symbols[name][0]: sympy.Rational(str(value)) for name, value in sample.items()}
        if any((symbol.is_positive and raw <= 0) or (symbol.is_nonzero and raw == 0)
               for symbol, raw in values.items()):
            raise ValueError("Sample conflicts with a declared symbol assumption")
        for rule, expression in constraints:
            datum = expression.doit().subs(values, simultaneous=True)
            if (datum.is_real is not True or datum.is_finite is not True
                    or {"neq_zero": datum.is_nonzero, "nonnegative": datum.is_nonnegative,
                        "positive": datum.is_positive}[rule] is not True):
                raise ValueError("Sample is outside the real finite domain of the equation")
        # Derivatives must be taken before replacing their independent variables.
        a, b = (item.doit().subs(values, simultaneous=True) for item in (left, right))
        if a.is_real is not True or b.is_real is not True or a.is_finite is not True or b.is_finite is not True:
            raise ValueError("Sample is outside the real finite domain of the equation")
        checked.append({"values": sample, "lhs": str(a), "rhs": str(b),
                        "holds": symbol_relation(a, b) == sympy.true})
    latex = f"{sympy.latex(left)} {latex_relation} {sympy.latex(right)}"
    fragment = _unicode_xml(mathml(symbol_relation(left, right, evaluate=False), printer="presentation"))
    markup = f'<math xmlns="{_MATHML}" display="block">{fragment}</math>'
    ET.fromstring(markup)
    return {"schema_version": 1, "id": name, "latex": latex, "mathml": markup,
            "typst": f"{left_typst} {typst_relation} {right_typst}", "units": _units(dimension),
            "free_symbols": variable_names, "source": source, "sympy_version": sympy.__version__,
            "verification": {"dimensions": "consistent", "symbolic_identity": symbolic,
                             "samples": checked, "domain_constraints": [{"rule": rule, "latex": sympy.latex(term)} for rule, term in constraints],
                             "scope": "Declared real-variable assumptions and selected samples. Simplification can omit singularities and does not verify physical applicability."}}


def _run(args):
    process = subprocess.run([str(arg) for arg in args], capture_output=True, encoding="utf-8",
                             errors="replace", timeout=60)
    if process.returncode:
        raise ValueError(process.stderr.strip() or f"{Path(args[0]).name} exited {process.returncode}")
    return process.stdout.strip()


def _native_math(docx):
    with ZipFile(docx) as package:
        document = ET.fromstring(package.read("word/document.xml"))
    equations = document.findall(f".//{{{_OMML}}}oMath")
    if len(equations) != 1 or not any(node.text for node in equations[0].iter(f"{{{_OMML}}}t")):
        raise ValueError("DOCX does not contain one readable native Office equation")
    return equations[0]


def render_equation(spec, output, *, pandoc=None, typst=None):
    """Write and reopen TeX, MathML, Typst and optional native DOCX/PDF math."""
    equation = compile_equation(spec)
    root = Path(output).resolve()
    if root.exists():
        raise FileExistsError(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    pandoc = pandoc or executable("pandoc")
    typst = typst or executable("typst")
    with TemporaryDirectory(dir=root.parent, prefix=".rde-equation-") as temporary:
        stage = Path(temporary) / "equation"
        stage.mkdir()
        write(stage / "equation.json", spec)
        write(stage / "analysis.json", equation)
        (stage / "equation.tex").write_text(f"\\[{equation['latex']}\\]\n", encoding="utf-8")
        (stage / "equation.mathml").write_text(equation["mathml"] + "\n", encoding="utf-8")
        typ = stage / "equation.typ"
        typ.write_text(f"$ {equation['typst']} $\n", encoding="utf-8")
        backends = {"sympy": equation["sympy_version"]}
        if pandoc:
            markdown = stage / "equation.md"
            markdown.write_text("$$\n" + equation["latex"] + "\n$$\n", encoding="utf-8")
            docx = stage / "equation.docx"
            _run([pandoc, "--from=markdown", "--to=docx", markdown, "-o", docx])
            (stage / "equation.omml").write_bytes(ET.tostring(_native_math(docx), encoding="utf-8"))
            backends["pandoc"] = _run([pandoc, "--version"]).splitlines()[0]
        if typst:
            _run([typst, "compile", "--root", stage, typ, stage / "equation.pdf"])
            backends["typst"] = _run([typst, "--version"])
        receipt = {"schema_version": 1, "files": inventory(stage), "backends": backends,
                   "verification": equation["verification"]}
        write(stage / "manifest.json", receipt)
        verify_equation(stage)
        stage.rename(root)
    return receipt


def verify_equation(output):
    """Reopen the native equation hierarchy and verify each file's identity."""
    root = Path(output).resolve(strict=True)
    receipt = read(root / "manifest.json")
    if receipt.get("schema_version") != 1 or receipt["files"] != inventory(root, excluded=("manifest.json",)):
        raise ValueError("Equation files differ from their manifest")
    observed = read(root / "analysis.json")
    mathml = ET.parse(root / "equation.mathml").getroot()
    if mathml.tag != f"{{{_MATHML}}}math" or not list(mathml):
        raise ValueError("Missing native MathML expression")
    if (root / "equation.typ").read_text(encoding="utf-8").strip() != f"$ {observed['typst']} $":
        raise ValueError("Typst expression differs from its compilation record")
    if (root / "equation.tex").read_text(encoding="utf-8").strip() != f"\\[{observed['latex']}\\]":
        raise ValueError("TeX expression differs from its compilation record")
    if "pandoc" in receipt["backends"]:
        math = ET.parse(root / "equation.omml").getroot()
        if ET.tostring(math) != ET.tostring(_native_math(root / "equation.docx")):
            raise ValueError("OMML source differs from the editable DOCX equation")
    if "typst" in receipt["backends"]:
        with (root / "equation.pdf").open("rb") as stream:
            if stream.read(5) != b"%PDF-":
                raise ValueError("Typeset equation is missing its PDF signature")
    return receipt
