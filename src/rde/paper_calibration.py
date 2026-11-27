"""Descriptive corpus references with parser strata and visible missingness."""

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from math import ceil, exp, isfinite, lgamma, log, log1p

from .paper_profile import UNKNOWN, VERSION


QUANTILES = (("p10", .10), ("p25", .25), ("p50", .50), ("p75", .75), ("p90", .90))
MIN_REFERENCE_N = 30


@lru_cache(maxsize=512)
def _interval_ranks(n, p):
    # The binomial rank interval is conditional on independent draws from one distribution.
    # Censor bounds when the observed sample cannot support a two-sided 95% interval.
    lower, upper = None, None
    mass = 0.0
    log_n_factorial = lgamma(n + 1)
    for k in range(n + 1):
        mass += exp(log_n_factorial - lgamma(k + 1) - lgamma(n - k + 1)
                    + k * log(p) + (n - k) * log1p(-p))
        if lower is None and mass >= .025:
            lower = k
        if mass >= .975:
            upper = k + 1
            break
    return (lower - 1, upper - 1) if lower and upper and upper <= n else None


def _quantile(values, q):
    at = (len(values) - 1) * q
    lower, upper = int(at), ceil(at)
    return values[lower] + (values[upper] - values[lower]) * (at - lower)


def _midrank(sorted_values, value):
    return round((bisect_left(sorted_values, value) + bisect_right(sorted_values, value)) * 50
                 / len(sorted_values), 6)


def empirical_percentile(distribution, value):
    """Tie-midrank percentile for an exact empirical CDF."""
    if not distribution or not distribution.get("ecdf") or type(value) not in (int, float) or not isfinite(value):
        return UNKNOWN
    points = distribution["ecdf"]
    x = [point[0] for point in points]
    i = bisect_left(x, value)
    below = points[i - 1][1] if i else 0
    at_or_below = points[i][1] if i < len(points) and x[i] == value else below
    return round(50 * (below + at_or_below) / distribution["n"], 6)


def _distribution(records, papers, include_ecdf):
    if not records:
        return None
    rows = sorted(records)
    values = [item[0] for item in rows]
    n = len(values)
    confidence_intervals = {}
    for name, q in QUANTILES:
        ranks = _interval_ranks(n, q)
        confidence_intervals[name] = [values[ranks[0]], values[ranks[1]]] if ranks else None
    representative = []
    for index in sorted({0, (n - 1) // 2, n - 1}):
        value, paper_id = rows[index]
        paper = papers[paper_id]
        representative.append({"value": value, "id": paper_id,
                               **{key: paper[key] for key in ("title", "doi", "url", "source")}})
    result = {
        "n": n, "min": values[0], "max": values[-1],
        "quantiles": {name: _quantile(values, q) for name, q in QUANTILES},
        "quantile_ci95": confidence_intervals, "examples": representative,
        "reference_status": "DESCRIPTIVE_REFERENCE" if n >= MIN_REFERENCE_N else "SMALL_SAMPLE",
    }
    if include_ecdf:
        cumulative = 0
        result["ecdf"] = []
        for value, count in Counter(values).items():
            cumulative += count
            result["ecdf"].append([value, cumulative])
    return result


def _normalize_doi(text):
    value = str(text or "").strip().casefold()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        value = value.removeprefix(prefix)
    return value if value.startswith("10.") else ""


def _partition(paper):
    doi = _normalize_doi(paper.get("doi"))
    identifier = doi or paper["id"] or paper["sha256"]
    return "holdout" if sha256(str(identifier).encode("utf-8")).digest()[0] < 51 else "reference"


def _add_metrics(group, features, paper_id, split):
    for name, observation in features.items():
        value = observation["value"]
        status = observation["status"]
        entry = group["metrics"].setdefault(name, {
            "unit": observation["unit"], "methods": set(), "status": Counter(), "observed": [], "proxy": [],
            "holdout_observed": [], "holdout_proxy": [],
        })
        entry["status"][status] += 1
        entry["methods"].add(observation["method"])
        if status in {"OBSERVED", "PROXY"} and type(value) in (int, float) and isfinite(value):
            branch = status.lower() if split == "reference" else f"holdout_{status.lower()}"
            entry[branch].append((value, paper_id))


def _holdout(records, reference):
    if not records or not reference:
        return None
    baseline_values = sorted(value for value, _ in reference)
    values = sorted(value for value, _ in records)
    return {
        "n": len(values), "median": _quantile(values, .5),
        "median_percentile_in_reference": _midrank(baseline_values, _quantile(values, .5)),
        "below_reference_p10": sum(value < _quantile(baseline_values, .10) for value in values),
        "above_reference_p90": sum(value > _quantile(baseline_values, .90) for value in values),
    }


def calibrate(profiles, *, include_ecdf=True):
    """Aggregate full-text profiles once per work and section role, withholding an ID-hash sample."""
    papers = {}
    seen_doi, seen_hash = set(), set()
    groups = defaultdict(lambda: {"paper_count": 0, "partitions": Counter(), "formats": Counter(),
                                  "sources": Counter(), "metrics": {}})
    coverage = Counter()
    sources, domains, years, formats, paper_types, languages, parser_revisions = (Counter() for _ in range(7))

    def add(stratum, features, paper_id, paper, split):
        group = groups[stratum]
        group["paper_count"] += 1
        group["partitions"][split] += 1
        group["formats"][paper["format"]] += 1
        group["sources"][paper["source"]] += 1
        _add_metrics(group, features, paper_id, split)

    for profile in profiles:
        coverage["profiles_seen"] += 1
        if not profile["quality"]["full_text"]:
            coverage["full_text_excluded"] += 1
            continue
        paper = profile["paper"]
        paper_id = str(paper["id"])
        doi, digest = _normalize_doi(paper.get("doi")), paper.get("sha256")
        if paper_id in papers or (doi and doi in seen_doi) or (digest and digest != UNKNOWN and digest in seen_hash):
            coverage["duplicate_profiles_excluded"] += 1
            continue
        if doi:
            seen_doi.add(doi)
        if digest and digest != UNKNOWN:
            seen_hash.add(digest)
        papers[paper_id] = {key: paper.get(key, UNKNOWN) for key in ("title", "doi", "url", "source")}
        split = _partition(paper)
        features = profile["features"]
        domain, source_format = paper["discipline"], paper["format"]
        paper_type = paper.get("type", UNKNOWN)
        sources[paper["source"]] += 1
        domains[domain] += 1
        years[str(paper.get("year", UNKNOWN))] += 1
        formats[source_format] += 1
        parser = profile["parser"]
        parser_revisions[f"{parser['name']}:{parser['version']}"] += 1
        paper_types[paper_type] += 1
        languages[paper.get("language", UNKNOWN)] += 1
        coverage["full_text_parsed"] += 1
        coverage[f"{split}_papers"] += 1
        has_structured_assets = profile["quality"]["structured_assets"]
        coverage["structured_asset_coverage_papers"] += has_structured_assets
        coverage["method_signals_papers"] += profile["quality"]["method_markers"]
        coverage["calibration_eligible_papers"] += any(item["status"] == "OBSERVED" for item in features.values())
        counts = {
            "structured_figures": "figure_count", "structured_tables": "table_count",
            "structured_display_formulas": "display_formula_count", "structured_inline_formulas": "inline_formula_count",
            "editable_formula_elements": "editable_formula_count", "pdf_figure_candidates": "figure_caption_candidates",
            "pdf_table_candidates": "table_caption_candidates", "pdf_formula_candidates": "explicit_numbered_formula_candidates",
        }
        for coverage_name, feature in counts.items():
            value = features[feature]["value"]
            if type(value) is int:
                coverage[coverage_name] += value
                coverage[f"{coverage_name}_papers"] += value > 0
        for stratum in ("all", f"format/{source_format}", f"discipline/{domain}",
                        f"discipline/{domain}/format/{source_format}", f"type/{paper_type}",
                        f"discipline/{domain}/type/{paper_type}"):
            add(stratum, features, paper_id, paper, split)
        for section, section_features in profile.get("section_features", {}).items():
            for stratum in (f"section/{section}", f"section/{section}/discipline/{domain}",
                            f"section/{section}/discipline/{domain}/format/{source_format}"):
                add(stratum, section_features, paper_id, paper, split)

    for key, group in groups.items():
        group["mixed_parser_formats"] = len(group["formats"]) > 1
        for name, item in group["metrics"].items():
            # An ECDF is only retained for documents and explicitly parser-stratified sections.
            # This bounds replicated data when the same paper contributes to many overlapping groups.
            ecdf = include_ecdf and (not key.startswith("section/") or "/format/" in key)
            group["metrics"][name] = {
                "unit": item["unit"], "methods": sorted(item["methods"]), "counts": dict(item["status"]),
                "observed_n": item["status"]["OBSERVED"], "proxy_n": item["status"]["PROXY"],
                "unknown_n": item["status"][UNKNOWN],
                "distribution": _distribution(item["observed"], papers, ecdf),
                "proxy_distribution": _distribution(item["proxy"], papers, ecdf),
                "holdout": {
                    "observed": _holdout(item["holdout_observed"], item["observed"]),
                    "proxy": _holdout(item["holdout_proxy"], item["proxy"]),
                },
            }
    return {
        "schema_version": VERSION, "paper_count": len(papers),
        "coverage": dict(coverage), "metrics": groups.get("all", {}).get("metrics", {}),
        "groups": dict(groups),
        "inventory": {"sources": dict(sources), "disciplines": dict(domains), "years": dict(years),
                      "formats": dict(formats), "types": dict(paper_types), "languages": dict(languages),
                      "parser_revisions": dict(parser_revisions)},
        "rules": {
            "reference_split": "First SHA-256 byte of normalized DOI or stable ID below 51 is held out (about 20%).",
            "percentile": "Fraction below the target plus half the fraction tied at it, times 100.",
            "quantile_ci95": "Binomial order-statistic interval. Null means a two-sided interval needs more observations.",
            "reference_min_n": MIN_REFERENCE_N,
            "inference_scope": "Descriptive convenience sample of accessible English and other eligible full texts. "
                               "Sampling intervals condition on the observed sources and do not quantify selection or parser error.",
            "proxy_scope": "Proxy distributions describe detector output and require human validation for interpretation.",
            "distribution_count": "Distribution n counts only reference records. Counts and unknown_n include held-out records.",
        },
    }
