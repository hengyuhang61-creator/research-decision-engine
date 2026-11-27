"""Section-level writing measurement and evidence-bound presentation control."""

from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
from statistics import mean, quantiles

from . import paper_profile
from .io import valid_id

SOURCES = {
    "rhetorical-moves": "https://www.phrasebank.manchester.ac.uk/introducing-work/",
    "stance": "https://doi.org/10.1177/1461445605050365",
    "citation-functions": "https://aclanthology.org/N19-1361/",
}

_MOVES = {
    "prior_work": r"\b(?:previous|prior|earlier|existing) (?:work|research|study|studies|models?)\b",
    "gap": r"\b(?:little (?:is known|attention)|remains unclear|has yet to|no (?:study|studies)|knowledge gap)\b",
    "objective": r"\b(?:we (?:aim|seek|investigate|examine|evaluate)|(?:study|paper) (?:examines|investigates)|(?:aim|objective) (?:is|was|of))\b",
    "definition": r"\b(?:defined as|denotes|we define|refers to)\b",
    "hypothesis": r"\b(?:hypothes[ie][sz]e|hypothesis|we assume|we expect)\b",
    "method": r"\b(?:we (?:used|computed|implemented|simulated|fitted|measured)|was (?:computed|implemented|measured|estimated|evaluated)|using (?:a|the))\b",
    "result": r"\b(?:results? (?:show|indicate|suggest)|we (?:found|observed)|increased|decreased|yielded|achieved)\b",
    "mechanism": r"\b(?:because|can be explained by|attribut(?:ed|able) to|is driven by)\b",
    "comparison": r"\b(?:compared (?:with|to)|relative to|in contrast|whereas|differ(?:s|ed) from)\b",
    "counterexample": r"\b(?:counterexample|does not hold|fails when|contrary to)\b",
    "qualification": r"\b(?:only (?:for|under|within)|within the (?:tested|observed)|provided that|conditional on)\b",
    "limitation": r"\b(?:limitation(?:s)?|cannot exclude|remains uncertain|did not evaluate|cannot establish)\b",
    "future_work": r"\b(?:future (?:work|studies|research)|should be (?:tested|investigated)|further research)\b",
}

_SIGNALS = paper_profile.LANGUAGE_SIGNALS | {
    "connector_rate": r"\b(?:therefore|thus|consequently|additionally|furthermore|similarly|however|then)\b",
    "past_form_marker_rate": r"\b(?:was|were|had|did|found|observed|measured|obtained|estimated)\b",
    "present_form_marker_rate": r"\b(?:is|are|has|have|shows?|indicates?|suggests?)\b",
    "future_form_marker_rate": r"\b(?:will|shall|is expected to|are expected to)\b",
    "citation_marker_rate": r"\[(?:@[^\]\n]+|\d+(?:\s*[,–\-]\s*\d+)*)\]|\([A-Z][A-Za-z'’\-]+(?: et al\.)?,?\s+\d{4}[a-z]?\)",
    "evidence_marker_rate": r"\b(?:data|measurements?|observations?|according to|based on|confidence interval|credible interval)\b",
}
_SENTENCE = re.compile(r"(?<=[.!?])(?:[”\"])?\s+(?=[A-Z0-9(\"])")
_ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|et al|Fig|Eq|Ref|Dr|vs|cf|Sec)\.", re.I)
_NUMBER = re.compile(r"(?<![\w.])[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?:\s?%)?(?!\w)")
_CITED_MOVES = {"prior_work", "result", "mechanism", "comparison", "counterexample"}
_DIMENSIONS = {
    "evidence_link_coverage": "deterministic: presence of evidence IDs on declared claims",
    "section_function_coverage": "deterministic: required declared moves per requested section",
    "scientific_claim_correctness": "requires subject-matter review of the original runs and data",
    "terminology_accuracy": "requires terminology review; supplied glossary match rate is a proxy",
    "citation_entailment": "requires identification and inspection of the cited evidence",
    "reasoning_coherence": "requires review of claims, assumptions and section transitions",
    "language_clarity": "requires human review; length and transitions are descriptive",
}


def _sentences(paragraph):
    protected = _ABBREVIATION.sub(lambda match: match[0].replace(".", "\u2024"), paragraph)
    return [sentence.replace("\u2024", ".") for sentence in _SENTENCE.split(protected)
            if paper_profile.WORD.search(sentence)]


def _measure(paragraphs, *, language, glossary, citations=None, structured=True):
    word_lengths = [len(paper_profile.WORD.findall(text)) for text in paragraphs]
    count = sum(word_lengths)
    english = language.lower().replace("_", "-").split("-", 1)[0] in {"en", "eng", "english"}
    text = "\n".join(paragraphs)
    metrics = {"word_count": count, "paragraph_count": len(paragraphs) if structured else None,
               "mean_paragraph_words": round(mean(word_lengths), 4) if structured and word_lengths else None}
    if english and count:
        sentences = [sentence for paragraph in paragraphs for sentence in _sentences(paragraph)]
        lengths = [len(paper_profile.WORD.findall(sentence)) for sentence in sentences]
        metrics.update({"sentence_count": len(sentences), "mean_sentence_words": round(mean(lengths), 4)})
        metrics.update({key: round(len(re.findall(pattern, text, re.I)) * 1000 / count, 4)
                        for key, pattern in _SIGNALS.items()})
        moves = Counter()
        move_locations = {}
        for index, paragraph in enumerate(paragraphs, 1):
            for number, sentence in enumerate(_sentences(paragraph), 1):
                for move, pattern in _MOVES.items():
                    if re.search(pattern, sentence, re.I):
                        moves[move] += 1
                        locations = move_locations.setdefault(move, [])
                        if len(locations) < 8:
                            locations.append({"segment": index, "sentence": number})
        metrics.update({f"move_{move}_rate": round(moves[move] * 1000 / count, 4)
                        for move in _MOVES})
        transitions = [i for i, paragraph in enumerate(paragraphs, 1)
                       if re.match(r"\W*(?:however|therefore|in contrast|similarly|consequently|furthermore)\b", paragraph, re.I)]
    else:
        lengths, move_locations, transitions = [], {}, []
    if glossary and count:
        alternatives = "|".join(re.escape(term) for term in sorted(glossary, key=len, reverse=True))
        metrics["glossary_term_rate"] = round(len(re.findall(rf"(?<!\w)(?:{alternatives})(?!\w)", text, re.I)) * 1000 / count, 4)
    if citations is not None and count:
        metrics.update({f"structured_{role}_reference_rate": round(citations.get(tag, 0) * 1000 / count, 4)
                        for role, tag in {"bibliography": "bibr", "figure": "fig", "table": "table", "equation": "disp-formula"}.items()})
    return {"metrics": metrics, "sentence_words_histogram": dict(sorted(Counter(lengths).items())),
            "paragraph_words_histogram": dict(sorted(Counter(word_lengths).items())) if structured else None,
            "move_locations": move_locations, "transition_starts": transitions,
            "measurement": "structured paragraphs" if structured else "PDF text segments"}


def analyze_writing(sections, *, discipline="unspecified", article_type="unspecified",
                    venue="unspecified", language="en", glossary=()):
    """Measure independently interpretable signals in role-keyed manuscript paragraphs."""
    if not isinstance(sections, dict) or not sections:
        raise ValueError("Provide a nonempty mapping from section role to paragraphs")
    if isinstance(glossary, str) or any(not isinstance(term, str) or not term.strip() for term in glossary):
        raise ValueError("Glossary terms must be nonempty strings")
    results = {}
    for role, paragraphs in sections.items():
        if isinstance(paragraphs, str):
            paragraphs = paragraphs.split("\n\n")
        if not isinstance(paragraphs, (list, tuple)) or any(not isinstance(p, str) for p in paragraphs):
            raise ValueError(f"{role}: expected text or a sequence of paragraphs")
        results[valid_id(role)] = _measure([p.strip() for p in paragraphs if p.strip()],
                                          language=language, glossary=glossary)
    return _report(results, discipline=discipline, article_type=article_type, venue=venue, language=language)


def _report(sections, *, discipline, article_type, venue, language):
    return {"schema_version": 1, "discipline": discipline,
            "article_type": article_type, "venue": venue, "language": language,
            "sections": sections, "sources": SOURCES, "evaluation_dimensions": _DIMENSIONS,
            "measurement_note": "Counts describe textual features. English lexical cues approximate syntax, rhetorical moves and stance."}


def analyze_writing_document(path, metadata, *, glossary=()):
    """Measure an existing XML or PDF article and record source identity without returning its text."""
    path = Path(path)
    if path.stat().st_size > paper_profile.MAX_BYTES:
        raise ValueError("Paper exceeds the 40 MiB parser limit")
    format_key = str(metadata.get("format") or path.suffix).lower().lstrip(".")
    if format_key in {"jats", "jats_xml", "xml", "nxml", "application/xml", "text/xml"}:
        structured = True
        extracted = paper_profile._jats(path)
    elif format_key in {"pdf", "application/pdf"}:
        structured = False
        extracted = paper_profile._pdf(path)
    else:
        raise ValueError("Use JATS XML or a text PDF")
    sections, _, _, _, updates, _ = extracted
    paper = paper_profile._paper(metadata, updates, path, "jats" if structured else "pdf")
    grouped = {}
    for role, _, _, paragraphs, xrefs in sections:
        if role in {"appendix", "references"}:
            continue
        locators, text, citations = grouped.setdefault(role, ([], [], Counter()))
        for locator, value in paragraphs:
            locators.append(locator)
            text.append(value)
        citations.update(xrefs)
    measured = {role: _measure(text, language=paper["language"], glossary=glossary,
                               citations=citations if structured else None, structured=structured) | {"locators": locators}
                for role, (locators, text, citations) in grouped.items()}
    return _report(measured, discipline=paper["discipline"], article_type=paper["type"],
                   venue=paper["venue"], language=paper["language"]) | {
        "source": {key: paper[key] for key in ("id", "doi", "sha256", "source", "url", "format", "license")}}


def writing_reference(reports, *, discipline=None, article_type=None, venue=None,
                      minimum=5, language="en", source_format=None):
    """Fit per-section descriptive distributions with one contribution per source work."""
    if type(minimum) is not int or minimum < 2:
        raise ValueError("A distribution requires at least two observations")
    filters = {"discipline": discipline, "article_type": article_type, "venue": venue}
    observed, seen = {}, set()
    excluded = Counter()
    for report in reports:
        source = report.get("source", {})
        doi = source.get("doi", "UNKNOWN")
        source_hash = source.get("sha256")
        if not source_hash:
            excluded["missing_source_hash"] += 1
            continue
        if any(value is not None and report.get(key) != value for key, value in filters.items()):
            excluded["cohort_filter"] += 1
            continue
        report_language = report.get("language", "").lower().replace("_", "-").split("-", 1)[0]
        if language is not None and report_language != language:
            excluded["language_filter"] += 1
            continue
        if source_format is not None and source.get("format") != source_format:
            excluded["format_filter"] += 1
            continue
        identity = doi.casefold().removeprefix("https://doi.org/").removeprefix("doi:") if doi != "UNKNOWN" else source_hash
        if identity in seen:
            excluded["duplicate_work"] += 1
            continue
        seen.add(identity)
        # Keep PDF segments and structured paragraphs in different reference groups.
        format_key = source["format"]
        for role, section in report["sections"].items():
            metrics = observed.setdefault(format_key, {}).setdefault(role, {})
            for key, value in section["metrics"].items():
                if type(value) in (int, float) and isfinite(value):
                    metrics.setdefault(key, []).append(value)
    distributions = {}
    for fmt, sections in observed.items():
        distributions[fmt] = {}
        for role, metrics in sections.items():
            distributions[fmt][role] = {}
            for key, values in sorted(metrics.items()):
                result = {"n": len(values), "status": "insufficient_sample", "quartiles": None}
                if len(values) >= minimum:
                    result.update(status="descriptive", quartiles=[round(x, 4) for x in quantiles(values, n=4, method="inclusive")])
                distributions[fmt][role][key] = result
    return {"schema_version": 1, "cohort": filters | {"language": language, "source_format": source_format},
            "work_count": len(seen), "minimum": minimum, "excluded": dict(excluded), "by_format": distributions}


def control_writing(sections, policy, **metadata):
    """Select authored prose variants and measure the output against explicit writing targets."""
    if not isinstance(sections, dict) or not sections:
        raise ValueError("Provide role-keyed evidence-bound writing sections")
    if set(policy) - {"variant", "sections"}:
        raise ValueError("Unknown writing policy options")
    config = policy.get("sections", {})
    if set(config) - set(sections):
        raise ValueError("Writing policy refers to a missing section")
    baseline, outcome, structure = {}, {}, {}
    ids = set()
    for role, blocks in sections.items():
        settings = config.get(role, {})
        if set(settings) - {"variant", "word_min", "word_max", "require_moves"}:
            raise ValueError(f"{role}: unknown section writing option")
        variant = valid_id(settings.get("variant", policy.get("variant", "full")))
        baseline[role], outcome[role], structure[role] = [], [], []
        for block in blocks:
            key = valid_id(block["id"])
            move = valid_id(block["move"])
            if key in ids:
                raise ValueError(f"Duplicate writing block {key}")
            ids.add(key)
            if move not in _MOVES:
                raise ValueError(f"{key}: unknown rhetorical move {move}")
            claims, evidence = ([valid_id(item) for item in block.get(field, [])]
                                for field in ("claims", "evidence"))
            if (claims or move in _CITED_MOVES) and not evidence:
                raise ValueError(f"{key}: an evidence identifier is required for this block")
            variants = block["variants"]
            if "full" not in variants or variant not in variants:
                raise ValueError(f"{key}: full and {variant} variants must be supplied")
            original, selected = variants["full"], variants[variant]
            if not isinstance(original, str) or not original.strip() or not isinstance(selected, str) or not selected.strip():
                raise ValueError(f"{key}: versions must contain prose")
            if set(_NUMBER.findall(original)) != set(_NUMBER.findall(selected)):
                raise ValueError(f"{key}: numeric literals changed across writing variants")
            baseline[role].append(original)
            outcome[role].append(selected)
            structure[role].append({"id": key, "move": move, "claims": claims, "evidence": evidence})
        if not structure[role]:
            raise ValueError(f"{role}: no evidence-bound blocks")
    original_report = analyze_writing(baseline, **metadata)
    observed = analyze_writing(outcome, **metadata)
    checks = {}
    for role, requested in config.items():
        found = observed["sections"][role]["metrics"]["word_count"]
        moves = {item["move"] for item in structure[role]}
        missing = sorted(set(requested.get("require_moves", [])) - moves)
        if set(requested.get("require_moves", [])) - set(_MOVES):
            raise ValueError(f"{role}: unknown requested rhetorical moves")
        bounds = [requested.get("word_min"), requested.get("word_max")]
        if any(value is not None and (type(value) is not int or value < 0) for value in bounds):
            raise ValueError(f"{role}: word limits must be nonnegative integers")
        lower, upper = bounds
        if lower is not None and upper is not None and lower > upper:
            raise ValueError(f"{role}: inverted word limits")
        checks[role] = {"words": found, "missing_moves": missing,
                        "met": (lower is None or lower <= found) and (upper is None or found <= upper) and not missing}
    fingerprint = sha256(json.dumps(structure, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"schema_version": 1, "sections": outcome, "policy": policy, "baseline": original_report,
            "observed": observed, "checks": checks, "met": all(check["met"] for check in checks.values()),
            "science_fingerprint": fingerprint, "claim_evidence_links": structure,
            "invariant_scope": "Ordered blocks, declared claim and evidence IDs, and literal numbers are checked. Equivalent scientific meaning requires review."}
