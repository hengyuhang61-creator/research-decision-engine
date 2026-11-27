"""Extract source-located scientific claims and assess them on frozen reviews."""

from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
import unicodedata

from .io import digest, read
from .paper_atlas import _open
from .paper_profile import SECTION_KINDS, _heading, _jats

VERSION = "1.1"
_PAGE_LIMIT = 60
_PER_SLOT = 18
_FIGURE = re.compile(r"(?im)^\s*(?:Figure|Fig\.)\s*([a-z]?\d+[a-z]?)\s*[:.\-–—]\s*(\S.{10,})$")
_CITATION_LINE = re.compile(r"(?i)^(references|bibliography|literature cited|works cited)$")
_DOMAIN = {
    "aerodynamics": "cfd", "fluid-mechanics": "cfd", "computational-fluid-dynamics": "cfd",
    "structural-engineering": "finite-element", "mechanical-design": "finite-element",
    "materials": "finite-element", "hydrology": "hydrology", "earth-environment": "hydrology",
    "statistics": "statistics", "statistical-learning": "statistics", "applied-mathematics": "numerical",
    "numerical-analysis": "numerical",
}

# The fields name reusable evidence, rather than a keyword score. Quantities
# require a local grammatical cue and retain adjacent experimental context.
_COMMON = {
    "study_objective": ("argument", r"\b(?:we (?:aim to|investigate|examine|evaluate)|(?:the|our) (?:aim|objective) (?:is|was) to)\b", None, None),
    "comparison": ("argument", r"\b(?:compar(?:e|ed|ing|ison of) (?:(?:near|results|observed|with|to|the|predictions|against|simulated|independent)\b)|benchmark(?:ed|ing) against)\b", None, None),
    "paper_limit": ("argument", r"\b(?:the (?:biggest|main|most important) limitation|(?:the|this) (?:current )?(?:implementation|study|method) (?:is limited to|does not support|cannot))\b", None, None),
    "equation_example": ("mathematics", r"(?:[∇∂∫∑].{0,55}[=≤≥].{0,40}|\b[a-zA-Z]\s*=\s*[∑∫∇∂].{0,75})", None, None),
}
_RULES = {
    "cfd": {
        "grid_refinement": ("method", r"\b(?:(?:grid|mesh) refinement(?: study)?|refinement \(edge splitting\))", None, None),
        "asymptotic_regime": ("mathematics", r"\basymptotic range of convergence\b", None, None),
        "submitted_data_sets": ("setting", r"\b(?P<number>\d{1,4}) data sets? (?:were|was) submitted\b", None, "datasets"),
        "turbulence_model": ("setting", r"\bSpalart[-– ]Allmaras (?:one[- ]equation )?turbulence model\b", "Spalart–Allmaras", None),
        "reference_mach": ("setting", r"\b(?:reference|free[- ]?stream) Mach number(?:\s+M\s*ref)?\s*(?:of|=|is)\s*(?P<number>\d+(?:\.\d+)?)\b", None, "dimensionless"),
        "grid_cells": ("setting", r"(?<![\d.,])\b(?P<number>\d{1,12}(?:,\d{3})*)(?:\s+(?:grid|mesh))?\s+cells\b", None, "cells"),
        "grid_cells_million": ("setting", r"\b(?P<number>\d+(?:\.\d+)?)\s+million (?:grid |mesh )?cells\b", None, "million cells"),
        "independent_codes": ("method", r"\b(?:several|multiple|\d+) independent codes\b", None, None),
        "residual_tolerance": ("setting", r"\bresidual tolerance\s*(?:of|=|is)\s*(?P<number>\d+(?:\.\d+)?(?:e[-+]?\d+)?)\b", None, "reported residual units"),
    },
    "finite-element": {
        "weak_form": ("mathematics", r"\bweak forms?\b", None, None),
        "basis_functions": ("mathematics", r"\bbasis functions\b", None, None),
        "quadrature": ("method", r"\bquadrature points\b", None, None),
        "named_quadrature": ("setting", r"\bCellQuadrature\([^)]{1,80}\)", None, None),
        "basis_degree": ("setting", r"\b(?:polynomial degree\s*(?:of|=|is)?\s*(?P<number>\d{1,2})\b|degree[- ](?P<degree>\d{1,2})\s+polynomials?\b)", None, "degree"),
        "adaptive_refinement": ("method", r"\badaptive mesh refinement\b", None, None),
        "symbolic_backend": ("setting", r"\b(?:using|with) SymPy\b", "SymPy", None),
        "poisson_demo": ("method", r"\bPoisson (?:or Stokes )?(?:problem|equation)\b", None, None),
    },
    "statistics": {
        "segmented_estimation": ("method", r"\b(?:described|derived|proposed) by Muggeo\b|\bsegmented regression\b", None, None),
        "davies_test": ("method", r"\bDavies (?:hypothesis )?test\b", None, None),
        "confidence_interval": ("method", r"\bconfidence intervals?\b", None, None),
        "confidence_level": ("setting", r"\b(?P<number>\d{1,2}(?:\.\d+)?)\s*%\s+(?:confidence intervals?|CIs?)\b", None, "percent"),
        "bootstrap_samples": ("setting", r"\b(?P<number>\d{1,7}(?:,\d{3})*)\s+bootstrap (?:resamples|replicates|samples)\b", None, "bootstrap samples"),
        "sample_size": ("setting", r"\bsample size\s*(?:of|=|is|was)\s*(?P<number>\d{1,12}(?:,\d{3})*)\b(?![.,]\d)", None, "observational units"),
        "breakpoints_demo": ("setting", r"\bdata (?:was|were) generated with (?P<number>\d{1,3}) breakpoints\b", None, "breakpoints"),
        "gaussian_mixture": ("mathematics", r"\bGaussian mixture model\b", None, None),
        "expectation_maximization": ("method", r"\bexpectation[- ]maximi[zs]ation\b", None, None),
    },
    "numerical": {
        "fourier_basis": ("mathematics", r"\bFourier basis\b", None, None),
        "chebyshev_basis": ("mathematics", r"\b(?:Chebyshev (?:polynomials?|basis)|spectral Chebyshev)\b", None, None),
        "bayesian_filtering": ("method", r"\bbased on Bayesian filtering(?: and smoothing)?\b", None, None),
        "order_of_accuracy": ("mathematics", r"\b(?P<number>\d{1,2})(?:st|nd|rd|th)[- ]order accurate\b", None, "order"),
        "explicit_tolerance": ("setting", r"\b(?:absolute|relative)(?: error)? tolerance\s*(?:of|=|is)\s*(?P<number>\d+(?:\.\d+)?(?:e[-+]?\d+)?)\b", None, "reported solver tolerance"),
    },
    "hydrology": {
        "observed_discharge": ("method", r"\bcompar(?:e|ed|ing) (?:with|to|against) observed discharges?\b", None, None),
        "nse_metric": ("mathematics", r"\bNash\s*[–-]\s*Sutcliffe efficiency\b", None, None),
        "kge_metric": ("mathematics", r"\bKling\s*[–-]\s*Gupta efficiency\b", None, None),
        "study_catchment": ("setting", r"\b(?:application|case study)\s+in\s+(?:the\s+)?(?P<label>[a-z0-9][a-z0-9 -]{0,24}?)\s+(?:basin|catchment)\b", None, "basin"),
        "nse_score": ("setting", r"\b(?:efficiency\s*\(NSE\)|NSE)\s*(?:of|=|was)\s*(?P<number>[-−]?\d+(?:\.\d+)?)\b", None, "dimensionless"),
        "kge_score": ("setting", r"\b(?:efficiency\s*\(KGE\)|KGE)\s*(?:of|=|was)\s*(?P<number>[-−]?\d+(?:\.\d+)?)\b", None, "dimensionless"),
        "simulation_step": ("setting", r"\btime step\s*(?:of|=|is|was)\s*(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>hours?|minutes?|seconds?|days?)\b", None, None),
        "bootstrap": ("method", r"\bbootstrapping\b", None, None),
    },
}
_REUSE = {
    "cfd": ("Check observed order and the asymptotic range for the quantity of interest before extrapolation.",
            ("grid_refinement", "asymptotic_regime")),
    "finite-element": ("Archive the weak form together with the quadrature and element definitions used for assembly.",
                       ("weak_form", "quadrature")),
    "statistics": ("Report how breakpoints were estimated with the uncertainty interval procedure and breakpoint hypothesis test.",
                   ("segmented_estimation", "confidence_interval", "davies_test")),
    "numerical": ("Record the basis separately in each coordinate direction when comparing spectral solutions.",
                  ("fourier_basis", "chebyshev_basis")),
    "hydrology": ("Retain the reference discharge series and report each skill metric with its observation coverage.",
                  ("observed_discharge", "kge_metric", "nse_metric")),
}


def _text(value):
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"(?<=[A-Za-z])[-–]\s*\n\s*(?=[a-z])", "", value)
    return " ".join(value.split())


def _digest_text(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _source(directory, key, include_private):
    with _open(directory) as conn:
        row = conn.execute("""SELECT key, source, visibility, discipline, material, path, sha256, metadata, parse_status
            FROM items WHERE key=? AND (visibility='public' OR ?)""", (key, include_private)).fetchone()
    if row is None:
        raise ValueError("No accessible Atlas record for that key")
    source = dict(row)
    source["metadata"] = json.loads(source["metadata"])
    if source["path"] and digest(source["path"]) != source["sha256"]:
        raise ValueError("Atlas depth source SHA-256 changed since indexing")
    return source


def _figure_purpose(caption):
    for label, cues in {
        "workflow-or-design": r"\b(?:schematic|work ?flow|architecture|layout|study area)\b",
        "comparative-result": r"\b(?:comparison|compared|versus|against)\b",
        "method-demonstration": r"\b(?:example|model fit|multimodal regression|used to solve)\b",
        "sensitivity-or-uncertainty": r"\b(?:sensitivity|confidence|uncertainty|intervals?)\b",
    }.items():
        if re.search(cues, caption, re.I):
            return label
    return None


def _pdf_content(path):
    from pypdf import PdfReader

    units, reference_text, figures = [], {}, []
    with Path(path).open("rb") as stream:
        pdf = PdfReader(stream)
        total = len(pdf.pages)
        reference = False
        role = "body-or-unknown"
        for page_number, page in enumerate(pdf.pages[:_PAGE_LIMIT], 1):
            raw = page.extract_text() or ""
            locator = f"page:{page_number}"
            reference_text[locator] = _text(raw)
            substantive = []
            block = []
            first_line = 1

            def save_block(last_line):
                if block:
                    trail = f"{locator}/text-lines:{first_line}-{last_line}"
                    units.append((trail, role, _text("\n".join(block))))
                    block.clear()

            for line_number, line in enumerate(raw.splitlines(), 1):
                heading = _heading(line)
                if _CITATION_LINE.fullmatch(heading):
                    save_block(line_number - 1)
                    reference = True
                elif re.match(r"^(?:appendix|supplementary)\b", heading):
                    save_block(line_number - 1)
                    reference = False
                    role = "appendix"
                elif not reference and heading in SECTION_KINDS:
                    save_block(line_number - 1)
                    role = SECTION_KINDS[heading]
                if not reference:
                    if not block:
                        first_line = line_number
                    block.append(line)
                    substantive.append(line)
            body = "\n".join(substantive)
            save_block(len(raw.splitlines()))
            for match in _FIGURE.finditer(body):
                figures.append((match[1], locator, _text(match[0]), _text(match[2])))
    return units, reference_text, figures, [], {"pages_examined": min(total, _PAGE_LIMIT), "pages_in_document": total}


def _xml_content(path):
    sections, figures, _, equations, _, _ = _jats(Path(path))
    units = [(locator, role, _text(text))
             for role, _, _, paragraphs, _ in sections for locator, text in paragraphs]
    references = {locator: text for locator, _, text in units}
    captions = []
    for figure in figures:
        label = re.search(r"(?:Figure|Fig\.?)?\s*([a-z]?\d+[a-z]?)", figure["label"], re.I)
        if label and figure["caption"] != "UNKNOWN":
            captions.append((label[1], figure["locator"], _text(figure["caption"]), _text(figure["caption"])))
    return units, references, captions, equations, {"jats_text_units_examined": len(units)}


def _citation(locator, text, start=None, end=None):
    excerpt = text if start is None else text[max(0, start - 65): min(len(text), end + 105)]
    return {"locator": locator, "excerpt": excerpt[:250], "normalized_unit_sha256": _digest_text(text)}


def _value(match, constant):
    if constant is not None:
        return constant
    number = match.groupdict().get("number") or match.groupdict().get("degree")
    if number is not None:
        number = number.replace(",", "").replace("−", "-")
        if number.isdecimal():
            return int(number)
        value = float(number)
        return value if isfinite(value) else None
    return match.groupdict().get("label") or match[0]


def _extract(units, figures, equations, profile):
    patterns = [(slot, facet, re.compile(regex, re.I), value, unit)
                for slot, (facet, regex, value, unit) in (_COMMON | _RULES[profile]).items()]
    observations = defaultdict(list)

    def record(slot, facet, value, unit, evidence, **details):
        claims = observations[slot]
        if len(claims) >= _PER_SLOT:
            return
        identifier = f"{slot}-{len(claims) + 1}"
        claims.append({"id": identifier, "slot": slot, "facet": facet, "value": value,
                       "unit": unit, "evidence": evidence, "level": "machine_candidate", **details})

    for locator, role, text in units:
        for slot, facet, pattern, constant, unit in patterns:
            for match in pattern.finditer(text):
                value = _value(match, constant)
                if value is not None:
                    record(slot, facet, value, match.groupdict().get("unit") or unit,
                           _citation(locator, text, *match.span()),
                           source_role=role)
                if len(observations[slot]) >= _PER_SLOT:
                    break
    for label, locator, citation, caption in figures:
        refs = []
        pattern = re.compile(rf"\b(?:Fig\.?|Figure)\s*{re.escape(label)}\b(?!\s*[:.])", re.I)
        for trail, role, text in units:
            reference = pattern.search(text)
            if reference:
                refs.append(_citation(trail, text, *reference.span()))
                if len(refs) >= 2:
                    break
        record("figure_caption", "figure", label, None, _citation(locator, citation),
               purpose_candidate=_figure_purpose(caption), related_text=refs)
    for equation in equations:
        forms = {name: equation[name] for name in ("mathml", "latex", "symbols") if equation[name] != "UNKNOWN"}
        if equation["kind"] == "display" and forms:
            text = forms.get("latex") or forms.get("mathml", "")
            record("equation_example", "mathematics", equation["label"], None,
                   _citation(equation["locator"], _text(text)), native_structure=forms)
    return observations


def _review(checks, source, profile, references, observations):
    if checks["sha256"] != source["sha256"] or checks["profile"] != profile:
        raise ValueError("Frozen review must match the exact source digest and profile")
    if checks.get("source_url") and checks["source_url"] != source["metadata"].get("url"):
        raise ValueError("Frozen review source URL differs from the Atlas record")
    results = []
    for item in checks["checks"]:
        slot = item["slot"]
        if slot not in _COMMON and slot not in _RULES[profile] and slot != "figure_caption":
            raise ValueError(f"Unknown frozen review slot: {slot}")
        choices = observations.get(slot, [])
        if item["expected"] == "abstain":
            result = "spurious_candidate" if choices else "verified_abstention"
        elif item["expected"] == "present":
            loc = item.get("locator") or f"page:{item['page']}"
            quote = _text(item["excerpt"]).casefold()
            min_length = 5 if slot == "equation_example" and re.search(r"[∇∂∫∑=]", quote) else 12
            if len(quote) < min_length or quote not in references.get(loc, "").casefold():
                raise ValueError(f"Frozen review excerpt failed source readback: {slot} at {loc}")
            winners = [candidate for candidate in choices
                       if (candidate["evidence"]["locator"] == loc
                           or candidate["evidence"]["locator"].startswith(loc + "/text-lines:"))
                       and quote in candidate["evidence"]["excerpt"].casefold()
                       and ("value" not in item or candidate["value"] == item["value"])]
            for candidate in winners:
                candidate["level"] = "source_checked"
            result = "recovered" if winners else "grounding_mismatch" if choices else "missed"
        else:
            raise ValueError(f"Unknown review expectation for {slot}")
        results.append({"slot": slot, "facet": next((candidate["facet"] for candidate in choices),
                        (_COMMON | _RULES[profile]).get(slot, ("figure",))[0]), "result": result})
    return results


def _fixture(value):
    if value is None:
        return {}
    data = read(value)
    if data.get("schema_version") != 1 or not isinstance(data.get("cases"), list):
        raise ValueError("Expected a version 1 paper depth review")
    cases = {case["key"]: case for case in data["cases"]}
    if not cases or len(cases) != len(data["cases"]):
        raise ValueError("Review cases require unique Atlas keys")
    return cases


def _analyze(source, profile, review):
    inferred = _DOMAIN.get(source["discipline"])
    profile = profile or inferred
    public_id = {field: source[field] for field in ("key", "source", "visibility", "discipline", "material", "sha256")}
    public_id.update(title=source["metadata"].get("title"), url=source["metadata"].get("url"))
    result = {"schema_version": 1, "parser_version": VERSION, "source": public_id, "profile": profile,
              "observations": [], "abstentions": [], "reuse_rules": [], "review": [],
              "subject_matter_validation": "not_performed"}
    if profile is None:
        return result | {"status": "abstained", "reason": "No supported profile for this discipline"}
    if profile not in _RULES:
        raise ValueError(f"Unknown depth profile: {profile}")
    if not source["path"] or source["parse_status"] != "ok":
        return result | {"status": "abstained", "reason": "No profiled full text available for this record"}
    if source["material"] == "jats":
        content = _xml_content(source["path"])
    elif source["material"] == "pdf":
        content = _pdf_content(source["path"])
    else:
        return result | {"status": "abstained", "reason": "Registry material is unsupported"}
    units, references, figures, equations, scope = content
    observations = _extract(units, figures, equations, profile)
    checks = _review(review, source, profile, references, observations) if review else []
    recommendation, required = _REUSE[profile]
    present = {slot: observations[slot] for slot in required if observations.get(slot)}
    if len(present) == len(required):
        validated = all(any(item["level"] == "source_checked" for item in group) for group in present.values())
        supporting = [next((item for item in group if item["level"] == "source_checked"), group[0])["id"]
                      for group in present.values()]
        result["reuse_rules"].append({"instruction": recommendation, "support": supporting,
                                      "level": "source_checked_reuse_rule" if validated else "candidate_reuse_rule"})
    expected = (_COMMON | _RULES[profile]) | {"figure_caption": ("figure",)}
    result["abstentions"] = [{"slot": name, "facet": rule[0], "reason": "No eligible evidence located in inspected content"}
                             for name, rule in expected.items() if not observations.get(name)]
    result["observations"] = [item for values in observations.values() for item in values]
    result["ambiguous_settings"] = sorted(
        slot for slot, items in observations.items()
        if items and items[0]["facet"] == "setting" and items[0]["unit"] is not None
        and len({item["value"] for item in items}) > 1)
    result["review"] = checks
    result["scope"] = scope
    if not result["observations"]:
        result["status"] = "abstained"
        result["reason"] = "No evidence pattern matched the inspected text"
    else:
        result["status"] = "source_checked_in_part" if any(
            i["level"] == "source_checked" for i in result["observations"]) else "machine_candidates"
    return result


def analyze_paper(atlas, key, *, profile=None, include_private=False, review=None):
    """Produce a bounded paper analysis with candidate and source-checked levels."""
    fixtures = _fixture(review)
    if review is not None and key not in fixtures:
        raise ValueError("Requested Atlas key is absent from the supplied depth review")
    chosen = profile or (fixtures[key]["profile"] if key in fixtures else None)
    return _analyze(_source(atlas, key, include_private), chosen, fixtures.get(key))


def evaluate_depth(atlas, benchmark, *, include_private=False):
    """Evaluate frozen source checks and abstentions without exporting article excerpts."""
    cases = _fixture(benchmark)
    if not cases:
        raise ValueError("A frozen source review is required")
    counts = defaultdict(int)
    facets = defaultdict(lambda: defaultdict(int))
    profiles = defaultdict(int)
    papers = []
    for key, case in cases.items():
        result = _analyze(_source(atlas, key, include_private), case["profile"], case)
        if len(result["review"]) != len(case["checks"]):
            raise ValueError(f"Frozen review could not be evaluated for {key}")
        profiles[result["profile"]] += 1
        for check in result["review"]:
            counts[check["result"]] += 1
            facets[check["facet"]][check["result"]] += 1
        papers.append({"key": key, "sha256": result["source"]["sha256"], "profile": result["profile"],
                       "source_url": result["source"]["url"], "checks": result["review"],
                       "source_checked_reuse_rules": sum(r["level"] == "source_checked_reuse_rule"
                                                          for r in result["reuse_rules"])})
    return {"schema_version": 1, "parser_version": VERSION, "paper_count": len(papers),
            "benchmark_sha256": digest(benchmark),
            "profiles": dict(profiles), "checks": sum(counts.values()), "outcomes": dict(counts),
            "by_facet": {name: dict(items) for name, items in facets.items()}, "papers": papers,
            "subject_matter_validation": "not_performed",
            "limits": "A purposive source-check fixture measures extraction on the checked slots. Unchecked claims, source validity and transfer performance remain unevaluated."}
