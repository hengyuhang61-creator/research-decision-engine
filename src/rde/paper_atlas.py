"""Build a layered, local-first index over previously held research evidence."""

from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
from statistics import median
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .io import digest, inside, read
from .paper_corpus import _database, _doi, _json, _title
from .paper_sources import SENSITIVE_TITLES

LAYERS = ("statistical", "professional", "layout", "deep", "inventory")
PUBLIC_SOURCES = {"pmc-oa-aws", "arxiv", "plos", "openalex", "ntrs", "joss", "gmd", "hess", "nist"}
_UNKNOWN = {None, "", "UNKNOWN"}
_FILE = "atlas2.sqlite"
_SCHEMA = """
    CREATE TABLE items (
        key TEXT PRIMARY KEY, source TEXT NOT NULL, visibility TEXT NOT NULL,
        identity TEXT NOT NULL, discipline TEXT NOT NULL, work_type TEXT NOT NULL,
        material TEXT NOT NULL, sha256 TEXT, path TEXT, parse_status TEXT NOT NULL,
        metadata TEXT NOT NULL, layout TEXT, metrics TEXT, deep TEXT, diagnostic TEXT
    );
    CREATE INDEX item_lookup ON items(visibility, discipline, work_type);
    CREATE INDEX source_hash ON items(sha256);
    CREATE TABLE notes (
        item_key TEXT REFERENCES items(key), origin TEXT NOT NULL,
        note_type TEXT NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(item_key, origin, note_type)
    );
    CREATE TABLE receipts (kind TEXT NOT NULL, locator TEXT NOT NULL, detail TEXT NOT NULL);
"""


def _identifier(metadata, fallback):
    return _doi(metadata) or _title(metadata) or fallback


def _present(value):
    return value if isinstance(value, str) and value.strip() not in _UNKNOWN else None


def _work_type(value):
    value = re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")
    return {
        "journalarticle": "journal-article", "research-article": "journal-article", "article": "journal-article",
        "conferencepaper": "conference-paper", "conference-proceedings": "conference-paper",
        "review-article": "review", "report": "technical-report", "contractor-report": "technical-report",
        "technical-memorandum": "technical-report", "technical-publication": "technical-report",
        "technical-note": "technical-report", "technical-report": "technical-report",
    }.get(value, value or "unknown")


def _insert(conn, source, identifier, visibility, metadata, *, path=None, content_hash=None,
            profile=None, parse_status="unprofiled", diagnostic=None, ignore_duplicate=False):
    profile = profile or {}
    paper = profile.get("paper", {})
    key = f"{source}:{identifier}" if visibility == "public" else f"local:{source}:{identifier}"
    material = metadata.get("format", "pdf") if path else "metadata"
    discipline = _present(metadata.get("discipline")) or _present(paper.get("discipline")) or "unknown"
    kind = _work_type(_present(metadata.get("type")) or _present(paper.get("document_type")) or paper.get("type"))
    details = {name: _present(metadata.get(name)) or _present(paper.get(name))
               for name in ("title", "url", "license", "metadata_url", "content_version", "source_version",
                            "rights_statement", "distribution", "format")}
    details.update(doi=_doi(metadata) or _doi(paper), year=metadata.get("year") or paper.get("year"),
                   venue=_present(metadata.get("journal")) or _present(paper.get("venue")))
    if visibility == "private":
        details["provenance"] = metadata.get("provenance")
    layout = profile.get("layout", {})
    sizes = layout.get("page_sizes_pt") if material == "pdf" else None
    metrics = {name: {k: value.get(k) for k in ("value", "unit", "status")}
               for name, value in profile.get("features", {}).items()
               if value.get("status") in {"OBSERVED", "PROXY"}
               and isinstance(value.get("value"), (int, float))}
    conn.execute(f"INSERT {'OR IGNORE' if ignore_duplicate else ''} INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                 (key, source, visibility, _identifier(details, content_hash or key), discipline, kind, material,
                  content_hash, str(path) if path else None, parse_status, _json(details),
                  _json({"page_count": layout["page_count"], "crop_box_sizes_pt": sizes}) if sizes else None,
                  _json(metrics) if metrics else None, None, diagnostic))
    return key


def _load_corpus(conn, directory):
    root = Path(directory).resolve(strict=True)
    with _database(root, readonly=True) as source:
        for row in source.execute("""SELECT d.key, d.metadata, d.path, d.sha256,
            p.profile, p.status, p.error FROM documents d
            LEFT JOIN profiles p ON p.key=d.key AND p.sha256=d.sha256
            WHERE d.status='ready' ORDER BY d.key"""):
            meta = json.loads(row["metadata"])
            provider = meta.get("source", "local")
            visibility = "public" if provider in PUBLIC_SOURCES else "private"
            profile = json.loads(row["profile"]) if row["profile"] else {}
            try:
                path = inside(root, row["path"])
            except (ValueError, OSError) as error:
                conn.execute("INSERT INTO receipts VALUES ('unavailable_corpus_file', ?, ?)",
                             (str(root), _json({"key": row["key"], "reason": str(error)})))
                continue
            _insert(conn, provider, row["key"], visibility, meta, path=path, content_hash=row["sha256"],
                    profile=profile, parse_status=row["status"] or "unprofiled", diagnostic=row["error"],
                    ignore_duplicate=True)


def _private_pdf(conn, source, identifier, path, metadata, *, claimed_hash=None, seen_pdfs):
    from .paper_profile import parse_document

    content_hash, profile, status, error = None, None, "unavailable", None
    if path:
        try:
            with path.open("rb") as stream:
                if not stream.read(8).startswith(b"%PDF-"):
                    raise ValueError("Source bytes are not a PDF")
            content_hash = digest(path)
            if claimed_hash and claimed_hash.casefold() != content_hash:
                raise ValueError("Source SHA-256 differs from the owning manifest")
            if SENSITIVE_TITLES.search(metadata.get("title") or ""):
                return _insert(conn, source, identifier, "private", metadata, path=path, content_hash=content_hash,
                               parse_status="outside_scope")
        except (OSError, ValueError) as exc:
            error = str(exc)
            path = None
            content_hash = None
        else:
            if content_hash not in seen_pdfs:
                try:
                    profile = parse_document(path, {"format": "pdf", "sha256": content_hash} | metadata, details=False)
                    seen_pdfs[content_hash] = (profile, "ok", None)
                except Exception as exc:
                    # A malformed PDF can raise package-specific exceptions. Keep its hash and diagnostic.
                    seen_pdfs[content_hash] = (None, "failed", f"{type(exc).__name__}: {exc}")
            profile, status, error = seen_pdfs[content_hash]
    return _insert(conn, source, identifier, "private", metadata, path=path, content_hash=content_hash,
                   profile=profile, parse_status=status if error or path else "metadata_only", diagnostic=error)


def _local_path(path, root):
    supplied = Path(path)
    if supplied.is_absolute():
        supplied = supplied.relative_to(root)
    return inside(root, supplied)


def _library_version_path(version, root):
    try:
        return _local_path(version["path"], root)
    except (ValueError, OSError):
        # An old absolute library root can be relocated by its registered file
        # name. The recorded digest is still mandatory and checked on read.
        old = Path(version["path"])
        if not version.get("sha256") or old.parent.name != "01_papers":
            raise
        return inside(root / "01_papers", old.name)


def _pdf_files(root):
    """Only traverse explicit research roots and never descend into linked or hidden directories."""
    pending = [root]
    while pending:
        directory = pending.pop()
        children = sorted(directory.iterdir(), reverse=True)
        for child in children:
            if child.name.startswith(".") or child.is_symlink() or (
                getattr(child.lstat(), "st_file_attributes", 0) & 0x400
            ):
                continue
            if child.is_dir() and child.name not in {"node_modules", "__pycache__"}:
                pending.append(child)
            elif child.suffix.lower() == ".pdf" and child.is_file():
                yield child


def _record_note(conn, key, path, kind, value):
    conn.execute("INSERT OR REPLACE INTO notes VALUES (?, ?, ?, ?)", (key, str(path), kind, _json(value)))


def _library(conn, root, seen_pdfs):
    root = Path(root).resolve(strict=True)
    catalog = inside(root, "02_metadata/verified_records.json")
    manifest = inside(root, "01_papers/download_manifest.json")
    files = list(_pdf_files(inside(root, "01_papers/download_manifest.json").parent))
    by_id = {}
    for row in read(manifest):
        by_id.setdefault(row["id"], []).append(row)
    matched = set()
    by_code = {}
    for row in read(catalog):
        code = row["id"]
        meta = {"title": row["title"], "doi": row.get("DOI"), "url": row.get("url"),
                "year": str(row.get("date", ""))[:4], "type": row.get("itemType"),
                "journal": row.get("publicationTitle"), "license": row.get("rights"),
                "provenance": str(catalog)}
        available = False
        for index, version in enumerate(by_id.get(code, []), 1):
            if not version.get("ok") or not version.get("path"):
                conn.execute("INSERT INTO receipts VALUES ('library_transfer', ?, ?)",
                             (str(manifest), _json({"id": code, "status": "not_available", "detail": version.get("error")})))
                continue
            try:
                path = _library_version_path(version, root)
            except (ValueError, OSError):
                conn.execute("INSERT INTO receipts VALUES ('library_transfer', ?, ?)",
                             (str(manifest), _json({"id": code, "status": "file_unavailable"})))
                continue
            matched.add(path)
            key = _private_pdf(conn, "library", f"{code}:{index}", path,
                               meta | {"content_version": version.get("version"), "metadata_url": version.get("url")},
                               claimed_hash=version.get("sha256"), seen_pdfs=seen_pdfs)
            by_code.setdefault(code, key)
            available = True
        if not available:
            by_code[code] = _private_pdf(conn, "library", code, None, meta, seen_pdfs=seen_pdfs)
    for path in sorted(set(files) - matched):
        _private_pdf(conn, "library-file", path.relative_to(root).as_posix(), path,
                     {"title": path.stem, "type": "unclassified-pdf", "provenance": str(manifest)},
                     seen_pdfs=seen_pdfs)
    for relative in ("02_metadata/verified_library.bib", "02_metadata/reading_plan.md",
                     "03_zotero/reading_notes.json", "03_zotero/main_import_receipt.json",
                     "03_zotero/attachment_receipt.json", "05_github/illinois-ceesd_mirgecom_activity.json",
                     "04_reproduction/first_matlab_project.md",
                     "00_audit/codex_second_pass.md"):
        path = root / relative
        if path.is_file():
            checked = inside(root, relative)
            conn.execute("INSERT INTO receipts VALUES ('library_supporting_asset', ?, ?)",
                         (str(checked), _json({"sha256": digest(checked)})))
    return by_code


def _bridge_data(path):
    envelope = read(path)
    if envelope.get("status") not in {"OK", "ok"} or not isinstance(envelope.get("data"), dict):
        raise ValueError(f"Expected a successful Factory bridge export at {path.name}")
    return envelope["data"]


def _factory(conn, folder, library, by_code, seen_pdfs):
    root = Path(folder).resolve(strict=True)
    papers = inside(root, "papers.json")
    file_root = Path(library).resolve(strict=True) if library else None
    keys = {}
    for row in _bridge_data(papers)["papers"]:
        identifier = row["paper_id"]
        pdf = row.get("pdf") or {}
        doi = row.get("identifiers", {}).get("doi")
        metadata = {"title": row["title"], "doi": doi, "year": row.get("year"), "journal": row.get("venue"),
                    "provenance": str(papers), "url": "https://doi.org/" + doi if doi else None}
        path = None
        if file_root and pdf.get("path"):
            try:
                path = _local_path(pdf["path"], file_root)
            except (ValueError, OSError):
                conn.execute("INSERT INTO receipts VALUES ('factory_pdf_unavailable', ?, ?)",
                             (str(papers), _json({"paper_id": identifier})))
        key = _private_pdf(conn, "factory", identifier, path, metadata, claimed_hash=pdf.get("sha256"),
                           seen_pdfs=seen_pdfs)
        keys[identifier] = key
        _record_note(conn, key, papers, "factory-verification", {
            "reported_level": row.get("verification"), "has_abstract": bool(row.get("has_abstract")),
            "library_item": by_code.get(row.get("canonical_code")),
        })
    for weekly in sorted(root.glob("weekly-*.json")):
        week = read(inside(root, weekly.name))
        for rank, row in enumerate(week["all_candidates"], 1):
            doi = row.get("identifiers", {}).get("doi")
            key = _private_pdf(conn, "factory-discovery", f"{week['run_id']}:{rank}", None,
                               {"title": row["title"], "doi": doi, "year": row.get("year"), "journal": row.get("venue"),
                                "discipline": row.get("topic_match", {}).get("topic_id"), "provenance": str(weekly)},
                               seen_pdfs=seen_pdfs)
            if row.get("paper_id"):
                keys.setdefault(row["paper_id"], key)
            _record_note(conn, key, weekly, "factory-discovery", row)
    for analysis in sorted(root.glob("analysis-*.json")):
        item = _bridge_data(inside(root, analysis.name))["analysis"]
        source = item.get("source") or {}
        owner = item.get("paper_id") or source.get("paper_id")
        key = keys.get(owner)
        if not key:
            doi = source.get("doi")
            key = _private_pdf(conn, "factory-analysis-source", owner or item["analysis_id"], None,
                               {"title": source.get("title"), "doi": doi, "year": source.get("year"),
                                "journal": source.get("venue"), "provenance": str(analysis)},
                               seen_pdfs=seen_pdfs)
            if owner:
                keys[owner] = key
            conn.execute("INSERT INTO receipts VALUES ('unlinked_factory_analysis', ?, ?)",
                         (str(analysis), _json({"paper_id": owner, "reported_material": source.get("material_level")})))
        _record_note(conn, key, analysis, "factory-analysis", item)
    for name in ("citation-index.json", "discovery-citation-index.json"):
        if not (root / name).is_file():
            continue
        index = inside(root, name)
        groups = {}
        for citation in read(index):
            groups.setdefault(citation.get("citing_paper_id"), []).append(citation)
        linked = 0
        for owner, citations in groups.items():
            if owner in keys:
                _record_note(conn, keys[owner], index, "factory-citations", citations)
                linked += len(citations)
        conn.execute("INSERT INTO receipts VALUES ('factory_citation_index', ?, ?)",
                     (str(index), _json({"sha256": digest(index), "linked_rows": linked,
                                         "total_rows": sum(map(len, groups.values()))})))
    if (root / "pdf-sources.json").is_file():
        index = inside(root, "pdf-sources.json")
        for pdf in read(index):
            for row in conn.execute("SELECT key FROM items WHERE visibility='private' AND sha256=?",
                                    (pdf["pdf_sha256"],)):
                _record_note(conn, row["key"], index, f"factory-pdf-index:{pdf['version_id']}", pdf)
    for name in ("screened.bib", "evidence.csv", "matrix.md", "artifacts.json", "runs.json",
                 "pdf-sources.json", "analysis_modes.json", "source-integrity.json"):
        if (root / name).is_file():
            path = inside(root, name)
            conn.execute("INSERT INTO receipts VALUES ('factory_export', ?, ?)",
                         (str(path), _json({"sha256": digest(path)})))


def _add_deep(conn, annotations):
    from pypdf import PdfReader

    source = read(annotations)
    if source.get("schema_version") != 1 or not isinstance(source.get("works"), list):
        raise ValueError("Expected version 1 deep annotation records")
    for annotation in source["works"]:
        visibility = annotation.get("visibility", "private")
        if visibility not in {"public", "private"}:
            raise ValueError("Deep annotation visibility must be public or private")
        rows = conn.execute("""SELECT key, path, sha256 FROM items
            WHERE sha256=? AND visibility=? AND material='pdf' AND parse_status='ok' ORDER BY key""",
                            (annotation["sha256"], visibility)).fetchall()
        if not rows:
            raise ValueError(f"Deep annotation has no matching profiled PDF: {annotation['sha256']}")
        path = Path(rows[0]["path"])
        if digest(path) != rows[0]["sha256"]:
            raise ValueError("Deep annotation source SHA-256 mismatch")
        pages = PdfReader(path).pages
        analysis = annotation["analysis"]
        if any(not _present(analysis.get(key)) for key in ("question", "method", "limitations")):
            raise ValueError("Deep analysis requires question, method and limitations")
        observations = annotation["observations"]
        if not isinstance(observations, list) or not observations:
            raise ValueError("Deep analysis requires source-located observations")
        checked = []
        for observation in observations:
            number = observation["page"]
            quote = " ".join(observation["quote"].split())
            if (type(number) is not int or not 1 <= number <= len(pages) or not 12 <= len(quote) <= 240
                    or quote not in " ".join((pages[number - 1].extract_text() or "").split())):
                raise ValueError("Deep observation lacks a matching short excerpt on its declared PDF page")
            checked.append({k: observation[k] for k in ("parameter", "value", "unit", "page", "conditions")})
        note = {"analysis": analysis, "observations": checked, "status": "source-located-interpretation"}
        conn.executemany("UPDATE items SET deep=? WHERE key=?", [(_json(note), row["key"]) for row in rows])


def build_atlas(directory, *, corpora=(), library=None, factory_export=None, project_roots=(),
                deep_annotations=None):
    """Atomically rebuild a small overlay; input corpora, PDFs and Factory exports are read only."""
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=root, suffix=".sqlite", delete=False) as stream:
        scratch = Path(stream.name)
    try:
        with closing(sqlite3.connect(scratch)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.executescript(_SCHEMA)
            with conn:
                for corpus in corpora:
                    _load_corpus(conn, corpus)
                seen_pdfs = {}
                by_code = _library(conn, library, seen_pdfs) if library else {}
                if factory_export:
                    _factory(conn, factory_export, library, by_code, seen_pdfs)
                for location in sorted(set(project_roots), key=str):
                    project = Path(location).resolve(strict=True)
                    origin = sha256(str(project).encode()).hexdigest()[:12]
                    for path in _pdf_files(project):
                        rel = path.relative_to(project).as_posix()
                        _private_pdf(conn, "project", f"{origin}:{rel}", path, {
                            "title": path.stem, "type": "unclassified-pdf", "provenance": str(project),
                        }, seen_pdfs=seen_pdfs)
                if deep_annotations:
                    _add_deep(conn, deep_annotations)
        scratch.replace(root / _FILE)
    finally:
        scratch.unlink(missing_ok=True)
    return atlas_summary(root, include_private=bool(library or factory_export or project_roots))


def _open(directory):
    path = (Path(directory) / _FILE).resolve(strict=True)
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA temp_store=MEMORY")
    return closing(conn)


def _layer(layer):
    filters = {
        "statistical": "parse_status='ok'",
        "professional": "parse_status='ok' AND discipline<>'unknown' AND work_type<>'unknown'",
        "layout": "layout IS NOT NULL AND parse_status='ok'",
        "deep": "deep IS NOT NULL",
        "inventory": "1=1",
    }
    if layer not in filters:
        raise ValueError(f"Choose an Atlas layer from {', '.join(LAYERS)}")
    return filters[layer]


def _stats(conn, visibility):
    result = {}
    for name in ("source", "discipline", "work_type", "material", "parse_status"):
        result[name] = {row[0]: row[1] for row in conn.execute(
            f"SELECT {name}, count(*) FROM items WHERE visibility=? GROUP BY {name}", (visibility,))}
    total, distinct_works, distinct_files = conn.execute(
        """SELECT count(*), count(DISTINCT identity), count(DISTINCT sha256)
        FROM items WHERE visibility=?""", (visibility,)).fetchone()
    result.update(total_records=total, unique_work_identities=distinct_works, unique_fulltext_files=distinct_files)
    result["layers"] = {layer: conn.execute(
        f"SELECT count(DISTINCT sha256) FROM items WHERE visibility=? AND {_layer(layer)}",
        (visibility,)).fetchone()[0] for layer in LAYERS if layer != "inventory"}
    if visibility == "public":
        result["source_share_pct"] = {key: round(100 * value / total, 3) for key, value in result["source"].items()}
        result["rights"] = dict(Counter(
            (json.loads(row[0]).get("license") or "unknown").strip().casefold()
            for row in conn.execute("SELECT metadata FROM items WHERE visibility='public'")))
    return result


def atlas_summary(directory, *, include_private=False):
    """Public by default. The private option returns counts, never locators or abstracts."""
    with _open(directory) as conn:
        result = {"schema_version": 1, "public": _stats(conn, "public")}
        if include_private:
            private = _stats(conn, "private")
            private["notes"] = dict(conn.execute("SELECT note_type, count(*) FROM notes GROUP BY note_type"))
            private["receipts"] = dict(conn.execute("SELECT kind, count(*) FROM receipts GROUP BY kind"))
            result["private"] = private
        return result


def atlas_records(directory, *, layer="professional", discipline=None, search=None, limit=20, include_private=False):
    """Query a layer without returning full article text or any private records by default."""
    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Choose an Atlas record limit from 1 to 500")
    with _open(directory) as conn:
        rows = conn.execute(f"""SELECT * FROM items WHERE {_layer(layer)}
            AND (visibility='public' OR ?) AND (? IS NULL OR discipline=?)
            AND (? IS NULL OR instr(lower(key), lower(?))>0
                          OR instr(lower(json_extract(metadata, '$.title')), lower(?))>0
                          OR instr(lower(json_extract(metadata, '$.doi')), lower(?))>0)
            ORDER BY visibility, discipline, key LIMIT ?""",
                            (include_private, discipline, discipline, search, search, search, search, limit))
        result = []
        for row in rows:
            data = {name: row[name] for name in ("key", "source", "visibility", "discipline", "work_type",
                                                 "material", "sha256", "parse_status")}
            data["metadata"] = json.loads(row["metadata"])
            for name in ("layout", "metrics", "deep"):
                if row[name]:
                    data[name] = json.loads(row[name])
            if row["visibility"] == "private":
                data.update(path=row["path"], diagnostic=row["diagnostic"], notes=[{
                    "source": note[0], "type": note[1], "record": json.loads(note[2]),
                } for note in conn.execute("SELECT origin, note_type, payload FROM notes WHERE item_key=?",
                                           (row["key"],))])
            result.append(data)
        return result


def atlas_reference(directory, feature, *, discipline=None, work_type=None, material=None, status="OBSERVED"):
    """Summarize public measurements by parser format and type, using one value per work identity per group."""
    if status not in {"OBSERVED", "PROXY"}:
        raise ValueError("Choose OBSERVED or PROXY measurements")
    groups = {}
    with _open(directory) as conn:
        for row in conn.execute("""SELECT identity, discipline, material, work_type, metrics FROM items
                WHERE visibility='public' AND metrics IS NOT NULL AND (? IS NULL OR discipline=?)
                AND (? IS NULL OR work_type=?) AND (? IS NULL OR material=?) ORDER BY key""",
                                (discipline, discipline, work_type, work_type, material, material)):
            value = json.loads(row["metrics"]).get(feature)
            if value and value["status"] == status:
                key = (row["discipline"], row["work_type"], row["material"], value["unit"])
                groups.setdefault(key, {}).setdefault(row["identity"], value["value"])
    return {"feature": feature, "status": status, "reference": [{
        "discipline": d, "work_type": kind, "format": f, "unit": unit, "n": len(vals),
        "min": min(vals.values()), "median": median(vals.values()), "max": max(vals.values()),
    } for (d, kind, f, unit), vals in sorted(groups.items())]}


def atlas_evidence(directory, key, *, include_private=False):
    """Reopen referenced bytes and feed the original paper-to-method evidence system."""
    from .knowledge import _attach_pdf_bytes, _MAX_RESPONSE, attach_pdf
    from .paper_profile import attach_jats

    with _open(directory) as conn:
        row = conn.execute("""SELECT * FROM items WHERE key=? AND path IS NOT NULL
            AND parse_status='ok' AND (visibility='public' OR ?)""", (key, include_private)).fetchone()
    if row is None:
        raise ValueError("No accessible profiled full text at that Atlas key")
    path = Path(row["path"])
    if digest(path) != row["sha256"]:
        raise ValueError("Atlas source SHA-256 changed since indexing")
    meta = json.loads(row["metadata"])
    meta.update(id=key, discipline=row["discipline"], type=row["work_type"], sha256=row["sha256"])
    url = meta.get("url") or path.as_uri()
    if row["visibility"] == "public" and urlsplit(url).scheme != "https":
        raise ValueError("Public evidence requires an HTTPS source locator")
    paper = {"schema_version": 1, "paper": meta, "metadata": {"atlas_key": key, "sha256": row["sha256"]},
             "full_text": {}, "sections": [], "linked_assets": []}
    if row["material"] == "jats":
        return attach_jats(paper, path, source_url=url, sha256=row["sha256"])
    if urlsplit(url).scheme == "file":
        with path.open("rb") as stream:
            data = stream.read(_MAX_RESPONSE + 1)
        return _attach_pdf_bytes(paper, data, url, first_page=1, last_page=None)
    return attach_pdf(paper, path, source_url=url)
