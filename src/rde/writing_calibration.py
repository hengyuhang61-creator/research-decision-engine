"""Full-corpus section-level writing calibration with paper-held-out readback."""

from array import array
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from math import floor, isfinite
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlsplit

from .io import digest, inside, read, write
from .paper_atlas import PUBLIC_SOURCES
from .paper_profile import PARSER_VERSION, UNKNOWN, _doi
from .writing_atlas import SOURCES, analyze_writing_document

_PROTOCOL = "writing-reference-2.0"
_HOLDOUT_PERCENT = 20
_ROLES = ("abstract", "introduction", "theory", "methods", "experiments", "results",
          "results-discussion", "discussion", "discussion-conclusions", "conclusion",
          "limitations", "body", "other")
_UNKNOWN_VALUES = {"", "unknown", "unspecified", "none", "n/a"}
_DISTRIBUTION_PROBABILITIES = (0.1, 0.25, 0.5, 0.75, 0.9)


def _is_english(language):
    return str(language).casefold().replace("_", "-").split("-", 1)[0] in {"en", "eng", "english"}


def _known(value):
    return isinstance(value, str) and value.casefold().strip() not in _UNKNOWN_VALUES


def _quantile(sorted_values, fraction):
    slot = fraction * (len(sorted_values) - 1)
    lower = floor(slot)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (slot - lower) * (sorted_values[upper] - sorted_values[lower])


def _split(identity):
    key = f"{_PROTOCOL}/{identity}".encode()
    return "holdout" if int(sha256(key).hexdigest()[:8], 16) % 100 < _HOLDOUT_PERCENT else "train"


def _label(value, facet):
    value = " ".join(value.casefold().split())
    return re.sub(r"[ _]+", "-", value) if facet == "article_type" else value


def _groups(report):
    yield "all", "all"
    for name in ("discipline", "article_type", "venue"):
        value = report[name]
        if _known(value):
            yield name, _label(value, name)


def _signature(values):
    return {f"p{int(percentile * 100)}": round(_quantile(values, percentile), 6)
            for percentile in _DISTRIBUTION_PROBABILITIES}


class _Calibration:
    def __init__(self, minimum_train, minimum_holdout):
        self.minimum_train = minimum_train
        self.minimum_holdout = minimum_holdout
        self.measures = defaultdict(lambda: defaultdict(lambda: [array("d"), array("d")]))
        self.cohort_counts = defaultdict(Counter)
        self.coverage = Counter()

    def add(self, report, partition):
        format_key = report["source"]["format"]
        index = 0 if partition == "train" else 1
        sections = report["sections"]
        self.coverage[f"{format_key}_works"] += 1
        self.coverage[f"{format_key}_section_roles"] += len(sections)
        for group in _groups(report):
            for role, section in sections.items():
                if role not in _ROLES:
                    continue
                key = (format_key, *group, role)
                self.cohort_counts[key][partition] += 1
                for metric, value in section["metrics"].items():
                    if type(value) in (float, int) and isfinite(value):
                        self.measures[key][metric][index].append(value)

    def result(self):
        groups = {}
        verified = sparse = 0
        supported = defaultdict(set)
        for (fmt, facet, label, role), counts in sorted(self.cohort_counts.items()):
            group = groups.setdefault(fmt, {}).setdefault(facet, {}).setdefault(label, {})
            metrics = {}
            entries = self.measures[(fmt, facet, label, role)]
            if counts["train"] < self.minimum_train or counts["holdout"] < self.minimum_holdout:
                sparse += len(entries)
                group[role] = {"train_works": counts["train"], "holdout_works": counts["holdout"],
                               "status": "insufficient_section_sample", "metrics": {}}
                continue
            for metric, (train, holdout) in sorted(entries.items()):
                record = {"train_n": len(train), "holdout_n": len(holdout), "status": "abstained"}
                if len(train) >= self.minimum_train and len(holdout) >= self.minimum_holdout:
                    training_order = sorted(train)
                    distribution = _signature(training_order)
                    low, high = _quantile(training_order, 0.1), _quantile(training_order, 0.9)
                    observed = sum(low <= value <= high for value in holdout)
                    record |= {"status": "descriptive", "train_quantiles": distribution,
                               "holdout_quantiles": _signature(sorted(holdout)),
                               "holdout_in_training_p10_p90": round(observed / len(holdout), 6)}
                    verified += 1
                    supported[f"{fmt}/{facet}"].add(label)
                else:
                    sparse += 1
                metrics[metric] = record
            group[role] = {"train_works": counts["train"], "holdout_works": counts["holdout"],
                           "status": "measured_section", "metrics": metrics}
        return groups, {"descriptive_metric_cells": verified, "abstained_metric_cells": sparse,
                        "facets_with_descriptive_support": {key: len(labels) for key, labels in sorted(supported.items())}}


def _candidates(corpora, exclusions):
    selection = """
        SELECT documents.path, documents.sha256, documents.metadata, profiles.profile
        FROM documents JOIN profiles USING (key)
        WHERE documents.status='ready' AND profiles.status='ok' AND documents.path IS NOT NULL
        ORDER BY CASE WHEN json_extract(documents.metadata, '$.format')='jats' THEN 0 ELSE 1 END,
                 documents.sha256, documents.key
    """
    seen = set()
    for entry in corpora:
        directory = Path(entry).resolve(strict=True)
        database = (directory / "atlas.sqlite").resolve(strict=True)
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
            connection.execute("PRAGMA temp_store=MEMORY")
            for relative, fingerprint, encoded, old_profile in connection.execute(selection):
                metadata = json.loads(encoded)
                source = metadata.get("source")
                if source not in PUBLIC_SOURCES:
                    exclusions["nonpublic_source"] += 1
                    continue
                url = str(metadata.get("url") or metadata.get("download_url") or "")
                address = urlsplit(url)
                if address.scheme != "https" or not address.netloc or address.username or address.password:
                    exclusions["missing_public_source_url"] += 1
                    continue
                if not fingerprint or fingerprint in seen:
                    exclusions["duplicate_or_missing_content_hash"] += 1
                    continue
                try:
                    fulltext = inside(directory, relative)
                except (OSError, TypeError, ValueError):
                    exclusions["missing_or_external_path"] += 1
                    continue
                seen.add(fingerprint)
                paper = json.loads(old_profile or "{}").get("paper", {})
                # Corpus profiles retain resolved publisher fields. Supply only those used by the writing analyzer.
                for key in ("venue", "type", "license", "language", "doi"):
                    if not _known(metadata.get(key)) and _known(paper.get(key)):
                        metadata[key] = paper[key]
                if not _known(metadata.get("venue")) and _known(metadata.get("journal")):
                    metadata["venue"] = metadata["journal"]
                yield str(fulltext), metadata | {"sha256": fingerprint, "url": url}


def _measure_one(candidate):
    path, metadata = candidate
    try:
        report = analyze_writing_document(path, metadata, include_locators=False)
    except (OSError, ValueError, KeyError, RecursionError) as error:
        return None, {"kind": type(error).__name__, "source": metadata["source"],
                      "id": metadata.get("id", UNKNOWN), "sha256": metadata["sha256"]}
    # Reuse the measured per-section floats. No original article text enters the worker results or exports.
    for role, section in report["sections"].items():
        report["sections"][role] = {"metrics": section["metrics"]}
    return report, None


def calibrate_writing_corpora(corpora, output, *, workers=4, minimum_train=25, minimum_holdout=10):
    """Build an English lexical and structure reference from already-held public corpus bytes."""
    if (type(workers) is not int or not 1 <= workers <= 12 or
            type(minimum_train) is not int or minimum_train < 2 or
            type(minimum_holdout) is not int or minimum_holdout < 2):
        raise ValueError("Use 1–12 workers and cohort sample floors of at least two works")
    roots = list(corpora)
    if not roots:
        raise ValueError("Provide at least one corpus directory")
    destination = Path(output).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    counter = _Calibration(minimum_train, minimum_holdout)
    excluded = Counter()
    items = _candidates(roots, excluded)
    by_provider, by_discipline, by_type, by_venue, partition_counts = (Counter() for _ in range(5))
    assessment = Counter()
    venue_names = defaultdict(Counter)
    seen_works = set()

    def collect(measured, identities, errors):
        for report, error in measured:
            assessment["attempted"] += 1
            if error:
                excluded["fulltext_measurement_failed"] += 1
                errors.write(json.dumps(error, ensure_ascii=False) + "\n")
                continue
            source = report["source"]
            doi = source.get("doi")
            identity = f"doi:{_doi(doi)}" if _known(doi) else f"sha256:{source['sha256']}"
            if identity in seen_works:
                excluded["duplicate_work_identity"] += 1
                continue
            english = _is_english(report["language"])
            if source["format"] == "jats" and not english:
                excluded["structured_article_language_unknown_or_non_english"] += 1
                continue
            seen_works.add(identity)
            partition = _split(identity)
            partition_counts[partition] += 1
            counter.add(report, partition)
            by_provider[source["source"]] += 1
            by_discipline[report["discipline"]] += 1
            by_type[_label(report["article_type"], "article_type")] += 1
            venue_key = _label(report["venue"], "venue")
            by_venue[venue_key] += 1
            venue_names[venue_key][report["venue"]] += 1
            record = {field: source[field] for field in ("format", "id", "sha256", "source", "doi", "url", "license")}
            record |= {field: report[field] for field in ("discipline", "article_type", "venue", "language")}
            record |= {"identity": identity, "partition": partition, "section_roles": sorted(report["sections"])}
            identities.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            if len(seen_works) % 500 == 0:
                identities.flush()

    identity_path = destination / "works.jsonl"
    error_path = destination / "parse-failures.jsonl"
    with identity_path.open("w", encoding="utf-8", newline="\n") as identities, error_path.open(
        "w", encoding="utf-8", newline="\n"
    ) as errors:
        if workers == 1:
            collect(map(_measure_one, items), identities, errors)
        else:
            with ProcessPoolExecutor(max_workers=workers) as executor:
                collect(executor.map(_measure_one, items, chunksize=16), identities, errors)
    if not seen_works:
        raise ValueError("The supplied corpora produced no eligible public writing records")
    cohorts, support = counter.result()
    summary = {
        "schema_version": 1, "protocol": _PROTOCOL, "upstream_parser_version": PARSER_VERSION,
        "partition_rule": {"unit": "DOI or distinct content SHA-256 when DOI unavailable",
                           "holdout_percent": _HOLDOUT_PERCENT, "hash_seed": _PROTOCOL},
        "sample_floor": {"train": minimum_train, "holdout": minimum_holdout},
        "coverage": dict(counter.coverage) | support | dict(assessment) | {
            "works": len(seen_works), "partition_counts": dict(partition_counts),
            "providers": dict(by_provider), "disciplines": dict(by_discipline),
            "article_types": dict(by_type), "venues": dict(by_venue), "excluded": dict(excluded)},
        "artifacts": {item.name: digest(item) for item in (identity_path, error_path)},
        "provenance": SOURCES, "cohorts": cohorts,
        "venue_display_labels": {key: list(names.most_common(1))[0][0] for key, names in venue_names.items()},
        "limitations": [
            "The corpus is an available-source sample. Source and discipline proportions do not estimate global publishing frequencies.",
            "JATS work identity is deduplicated before paper-held-out comparison. PDF roles come from recognized headings and carry lower confidence.",
            "English cue calibration uses structured sections. PDF language may be unknown, and PDF sentence, paragraph, rhetorical and argument distributions are suppressed.",
            "Cues and assertion-plus-reference co-location describe surface evidence; scientific correctness, citation entailment and paper quality require independent review.",
            "Calibration is per section within one facet at a time. Cutoffs indicate descriptive support only and values from sparse cells are withheld.",
            "Venue spelling is merged case-insensitively. Article-type spacing and case variants are merged; stronger taxonomic equivalence requires a separately verified mapping.",
        ],
    }
    write(destination / "reference.json", summary)
    return summary


def lookup_writing_reference(reference, role, *, discipline=None, article_type=None, venue=None,
                             source_format="jats", metric=None):
    """Look up an exact section cohort and abstain on missing or insufficient evidence."""
    if role not in _ROLES or source_format not in {"jats", "pdf"}:
        raise ValueError("Choose a known writing role and JATS or PDF source format")
    filters = [(kind, value) for kind, value in (("discipline", discipline),
               ("article_type", article_type), ("venue", venue)) if value is not None]
    if len(filters) > 1 or (filters and not _known(filters[0][1])):
        raise ValueError("Filter by one known discipline, article type or named venue")
    if not isinstance(reference, dict):
        path = Path(reference)
        reference = read(path / "reference.json" if path.is_dir() else path)
    if reference.get("protocol") != _PROTOCOL:
        raise ValueError("Unsupported writing reference protocol")
    key, value = filters[0] if filters else ("all", "all")
    label = _label(value, key)
    result = reference["cohorts"].get(source_format, {}).get(key, {}).get(label, {}).get(role)
    measurement = result and result["metrics"].get(metric) if metric else result
    coverage = {name: result[name] for name in ("train_works", "holdout_works")} if result else None
    status = "abstained"
    if measurement and metric:
        status = measurement["status"]
    elif measurement:
        section_status = measurement.get("status")
        # Early v2 references record support per metric without a section status.
        if section_status == "measured_section" or (section_status is None and any(
                row.get("status") == "descriptive" for row in measurement["metrics"].values())):
            status = "available"
    return {"format": source_format, "facet": key, "value": value, "role": role,
            "cohort_coverage": coverage,
            "protocol": _PROTOCOL, "metric": metric, "status": status, "measurement": measurement}
