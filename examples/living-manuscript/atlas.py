"""Recompute argument-context counts. Only hashes, IDs and locators leave the corpus."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from rde.paper_profile import _jats
from rde.writing_atlas import writing_sentence_signals


def audit(index, root):
    papers = [json.loads(line) for line in index.read_text(encoding="utf8").splitlines()]
    reports = {}
    for field in ("fluid-dynamics", "materials", "earth-environment", "computer-science-ai"):
        candidates = sorted((r for r in papers if r["partition"] == "train" and
                             r["discipline"] == field and r["format"] == "jats" and
                             r["article_type"] == "research-article" and r["language"] == "en"
                             and r["source"] == "pmc-oa-aws"), key=lambda r: r["sha256"])[:100]
        counts, examples, skipped = Counter(), [], []
        for paper in candidates:
            key = paper["sha256"]
            path = root / key[:2] / (key + ".xml")
            if not path.is_file():
                skipped.append(paper["id"])
                continue
            if hashlib.sha256(path.read_bytes()).hexdigest() != key:
                raise ValueError("Source mismatch: " + key)
            refs = {}
            sections = _jats(path, paragraph_xrefs=refs)[0]
            counts["papers"] += 1
            for role in ("introduction", "methods", "results", "discussion"):
                paras = [(loc, body) for kind, _, _, ps, _ in sections if kind == role for loc, body in ps]
                if not paras:
                    continue
                counts[role] += 1
                marks = [writing_sentence_signals(body) for _, body in paras]
                if any("gap" in m["moves"] for m in marks):
                    counts[role + "_gap"] += 1
                if any("qualification_candidate" in m["argument"] for m in marks):
                    counts[role + "_hedge"] += 1
                first = next((i for i, (loc, _) in enumerate(paras) if refs.get(loc, {}).get("fig")), None)
                if first is None:
                    continue
                counts[role + "_figure"] += 1
                counts[role + "_opening_figure"] += int(first == 0)
                if role != "results":
                    continue
                pair = marks[first:first + 2]
                for signal in ("comparison", "mechanism", "result"):
                    counts["near_" + signal] += int(any(signal in m["moves"] for m in pair))
                if any("comparison" in m["moves"] for m in pair):
                    examples.append({"id": paper["id"], "doi": paper.get("doi"), "url": paper["url"],
                                     "sha256": key, "locator": paras[first][0], "ordinal": first+1})
        reports[field] = dict(sample=len(candidates), counts=counts, examples=examples, skipped=skipped)
    return reports


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
