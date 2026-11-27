"""Create a bounded, paper-level Writing Atlas reference from the local Stage 3 corpus."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import sqlite3

from rde.io import inside, write
from rde.writing_atlas import analyze_writing_document, writing_reference

DEFAULT = ("fluid-dynamics", "structural-mechanics", "control-systems", "mathematics", "computer-science-ai")


def build(root, output, disciplines, sample):
    root = Path(root).resolve(strict=True)
    database = root / "atlas.sqlite"
    columns = """
        SELECT documents.path, documents.metadata
        FROM documents JOIN profiles USING (key)
        WHERE documents.status = 'ready' AND profiles.status = 'ok'
        AND json_extract(documents.metadata, '$.format') = 'jats'
        AND json_extract(documents.metadata, '$.discipline') = ?
        ORDER BY documents.sha256
    """
    reports, skipped = [], Counter()
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as connection:
        connection.execute("PRAGMA temp_store = MEMORY")
        for discipline in disciplines:
            count = 0
            for relative, encoded in connection.execute(columns, (discipline,)):
                metadata = json.loads(encoded)
                if metadata.get("source") not in {"pmc-oa-aws", "plos"}:
                    skipped["source_excluded"] += 1
                    continue
                if not str(metadata.get("url", "")).startswith("https://"):
                    skipped["missing_public_url"] += 1
                    continue
                try:
                    report = analyze_writing_document(inside(root, relative),
                                                     metadata | {"venue": metadata.get("journal")})
                except (ValueError, OSError):
                    skipped["unreadable_or_inconsistent"] += 1
                    continue
                if report["language"].lower().split("-", 1)[0] != "en":
                    skipped["language_excluded"] += 1
                    continue
                reports.append(report)
                count += 1
                if count == sample:
                    break
    groups = {"discipline": {key: writing_reference(reports, discipline=key) for key in disciplines},
              "article_type": {key: writing_reference(reports, article_type=key)
                               for key in sorted({report["article_type"] for report in reports})},
              "venue": {key: writing_reference(reports, venue=key)
                        for key in sorted({report["venue"] for report in reports})}}
    write(output, {"schema_version": 1, "selected": len(reports), "skipped": dict(skipped),
                   "selection": "One XML fulltext per sorted corpus hash, with English JATS and public provenance; bounded discipline strata. No representative sample claim.",
                   "witnesses": [{"discipline": report["discipline"], "venue": report["venue"],
                                  "article_type": report["article_type"], **report["source"]} for report in reports],
                   "reference_groups": groups})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample", type=int, default=8)
    parser.add_argument("--disciplines", nargs="+", default=DEFAULT)
    args = parser.parse_args()
    if not 5 <= args.sample <= 1000:
        parser.error("Use 5 to 1000 papers per discipline")
    build(args.root, args.output, args.disciplines, args.sample)
