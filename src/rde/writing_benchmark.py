"""Score English rhetorical and argument cues against source-anchored annotations."""

from collections import Counter
from hashlib import sha256
from math import sqrt

from .io import valid_id
from .writing_atlas import _document_sections, _sentences, writing_sentence_signals


def _ratio(numerator, total):
    return round(numerator / total, 6) if total else None


def _wilson(successes, trials):
    if not trials:
        return None
    z = 1.95996398454
    observed = successes / trials
    middle = (observed + z * z / (2 * trials)) / (1 + z * z / trials)
    delta = z * sqrt((observed * (1 - observed) + z * z / (4 * trials)) / trials) / (1 + z * z / trials)
    return [round(max(0.0, middle - delta), 6), round(min(1.0, middle + delta), 6)]


def _summary(tally):
    tp, fp, fn, tn = (tally[key] for key in ("tp", "fp", "fn", "tn"))
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "positive_annotations": tp + fn,
            "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn),
            "f1": _ratio(2 * tp, 2 * tp + fp + fn),
            "precision_wilson_95": _wilson(tp, tp + fp),
            "recall_wilson_95": _wilson(tp, tp + fn)}


def benchmark_writing(benchmark, sources):
    """Reopen the exact sources and rescore the frozen annotation without returning prose."""
    classes = benchmark.get("labels", {})
    works = benchmark.get("works", [])
    if benchmark.get("schema_version") != 1 or not classes or not works:
        raise ValueError("Provide a versioned writing benchmark with labels and source works")
    tally = {key: Counter() for key in classes}
    report = []
    observed_slots = set()
    seen_hashes = set()
    for work in works:
        name = valid_id(work["id"])
        if name not in sources:
            raise ValueError(f"Missing fulltext source for {name}")
        sections, paper, _ = _document_sections(sources[name], {
            "format": "jats", "doi": work["doi"], "sha256": work["doc_sha256"],
            "discipline": work["discipline"],
        })
        if paper["sha256"] in seen_hashes:
            raise ValueError("Benchmark cannot repeat a source document")
        seen_hashes.add(paper["sha256"])
        by_location = {locator: (role, _sentences(text)) for role, _, _, paragraphs, _ in sections
                       for locator, text in paragraphs}
        for item in work["sentences"]:
            code, locator, index = (item[k] for k in ("code", "paragraph_locator", "sentence_index"))
            if (code in observed_slots or locator not in by_location or type(index) is not int or index < 1):
                raise ValueError(f"Missing or repeated labelled source sentence: {code}")
            observed_slots.add(code)
            role, sentences = by_location[locator]
            if role != item["role"] or index > len(sentences):
                raise ValueError(f"Source sentence moved: {code}")
            sentence = sentences[index - 1]
            if sha256(sentence.encode()).hexdigest() != item["sentence_sha256"]:
                raise ValueError(f"Source sentence fingerprint differs: {code}")
            annotated = set(item["gold"])
            inferred = writing_sentence_signals(sentence)
            predicted = set(inferred["moves"] + inferred["argument"]) & classes.keys()
            if annotated - classes.keys():
                raise ValueError(f"Unknown annotation labels for {code}")
            for label in classes:
                if label in annotated:
                    tally[label]["tp" if label in predicted else "fn"] += 1
                else:
                    tally[label]["fp" if label in predicted else "tn"] += 1
            report.append({"id": code, "work": name, "role": role, "gold": sorted(annotated),
                           "predicted": sorted(predicted), "misses": sorted(annotated - predicted),
                           "false_positives": sorted(predicted - annotated)})
    metrics = {label: _summary(values) for label, values in tally.items()}
    aggregate = _summary(sum(tally.values(), Counter()))
    return {"schema_version": 1, "documents": len(seen_hashes), "sentences": len(report),
            "labels": metrics, "micro": aggregate, "mismatches": [
                row for row in report if row["misses"] or row["false_positives"]],
            "scope": "Fixed-position sample, single assistant annotation pass. Cue accuracy is distinct from factual validity and citation entailment."}
