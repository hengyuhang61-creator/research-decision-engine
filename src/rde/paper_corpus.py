"""Persist, inspect and replay a stratified scholarly full-text corpus."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from itertools import zip_longest
from xml.etree.ElementTree import ParseError, iterparse
import json
from pathlib import Path
import re
from shutil import disk_usage
import sqlite3
from tempfile import NamedTemporaryFile
import time
import unicodedata

from .io import SCHEMAS, digest, inside, read, write
from .paper_sources import PublicSources, SENSITIVE_TITLES

_SCHEMA = """
    CREATE TABLE IF NOT EXISTS discovery (
        stratum TEXT PRIMARY KEY, definition TEXT NOT NULL, requested INTEGER NOT NULL,
        observed_at TEXT NOT NULL, detail TEXT NOT NULL, records TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS documents (
        key TEXT PRIMARY KEY, status TEXT NOT NULL, metadata TEXT NOT NULL, path TEXT,
        sha256 TEXT, doi TEXT, title_key TEXT, duplicate_of TEXT, error TEXT
    );
    CREATE UNIQUE INDEX IF NOT EXISTS unique_document_hash ON documents(sha256) WHERE status='ready';
    CREATE UNIQUE INDEX IF NOT EXISTS unique_document_doi ON documents(doi) WHERE status='ready';
    CREATE UNIQUE INDEX IF NOT EXISTS unique_document_title ON documents(title_key) WHERE status='ready';
    CREATE TABLE IF NOT EXISTS profiles (
        key TEXT PRIMARY KEY REFERENCES documents(key), sha256 TEXT NOT NULL, version TEXT NOT NULL,
        status TEXT NOT NULL, profile TEXT, error TEXT
    );
"""


def _database(directory, *, readonly=False):
    database = (Path(directory) / "atlas.sqlite").resolve()
    uri = database.as_uri() + ("?mode=ro" if readonly else "?mode=rwc")
    connection = sqlite3.connect(uri, timeout=45, uri=True)
    connection.row_factory = sqlite3.Row
    if readonly:
        return closing(connection)
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA temp_store=MEMORY")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.executescript(_SCHEMA)
    return closing(connection)


def _json(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _time():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _plan(path, provider):
    sampling = read(path or SCHEMAS / "paper-atlas-sampling.json")
    if sampling["version"] != 1 or not isinstance(sampling["strata"], list):
        raise ValueError("Expected a version 1 atlas sampling plan")
    selected = []
    seen = set()
    for row in sampling["strata"]:
        if provider and row["provider"] not in provider:
            continue
        if (row["id"] in seen or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", row["id"])
                or not 0 < float(row.get("weight", 1)) <= 1
                or len(row["years"]) != 2 or not 1600 <= row["years"][0] <= row["years"][1] <= 2100):
            raise ValueError(f"Invalid or duplicate atlas stratum: {row['id']}")
        selected.append(row)
        seen.add(row["id"])
    if not selected:
        raise ValueError("No sampling strata selected")
    return selected


def _key(record):
    provider = "pmc" if record["provider"] == "europe-pmc" else record["provider"]
    identifier = str(record["id"]).lower()
    if provider == "arxiv":
        identifier = re.sub(r"v\d+$", "", identifier)
    return f"{provider}:{identifier}"


def _doi(record):
    value = (record.get("doi") or "").strip().casefold()
    value = value.removeprefix("https://doi.org/").removeprefix("http://dx.doi.org/").removeprefix("doi:")
    return value if re.fullmatch(r"10\.\d{4,9}/\S+", value) else None


def _title(record):
    text = unicodedata.normalize("NFKD", str(record.get("title") or "")).casefold()
    words = re.findall(r"[^\W_]+", text)
    # Very short or generic titles are too ambiguous to use for identity.
    key = "".join(words)
    return key if len(key) >= 35 and len(words) >= 5 else None


def _retry(action):
    from httpx import TransportError

    for attempt in range(3):
        try:
            return action(), None
        except (ValueError, KeyError, TypeError, ParseError) as error:
            return None, f"{type(error).__name__}: {error}"
        except (OSError, TransportError) as error:
            message = str(error)
            transient = isinstance(error, TransportError) or re.search(r"HTTP (429|5\d\d)", message)
            # Respect provider backoff and leave extended cooldowns for explicit batch resumption.
            after = re.search(r"Retry-After=(\d+)", message)
            if not transient or attempt == 2 or (after and int(after[1]) > 30):
                return None, f"{type(error).__name__}: {message}"
            time.sleep(max(1.5 * 2**attempt, int(after[1]) if after else 0))


def _shape(raw, expected):
    if expected == "pdf" and raw.startswith(b"%PDF-") and b"%%EOF" in raw[-16_384:]:
        return ".pdf"
    if (expected == "jats" and len(raw) >= 1200
            and re.search(rb"<(?:[\w.-]+:)?article[ >]", raw[:20_000])
            and re.search(rb"<(?:[\w.-]+:)?body[ >]", raw)):
        return ".xml"
    raise ValueError(f"Downloaded bytes lack a complete-looking {expected} document")


def _store(connection, directory, key, record, raw, minimum_free, *, error=None):
    file_hash, doi, title_key, duplicate, relative = None, _doi(record), _title(record), None, None
    if raw is not None:
        try:
            suffix = _shape(raw, record["format"])
            file_hash = sha256(raw).hexdigest()
            matches = connection.execute(
                "SELECT key FROM documents WHERE status='ready' AND key<>? AND (sha256=? OR doi=? OR title_key=?)",
                (key, file_hash, doi, title_key)).fetchall()
            if matches:
                duplicate = sorted(row["key"] for row in matches)[0]
            else:
                if disk_usage(directory).free - len(raw) < minimum_free:
                    raise RuntimeError("Corpus disk reserve reached")
                relative = f"fulltext/{file_hash[:2]}/{file_hash}{suffix}"
                path = directory / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists() or digest(path) != file_hash:
                    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                        temporary = Path(stream.name)
                        stream.write(raw)
                    try:
                        temporary.replace(path)
                    finally:
                        temporary.unlink(missing_ok=True)
        except ValueError as exc:
            error = str(exc)
    status = "duplicate" if duplicate else "ready" if relative else "failed"
    if file_hash:
        record = {"acquired_at": _time()} | record | {"sha256": file_hash}
    values = (key, status, _json(record), relative, file_hash, doi, title_key, duplicate, error)
    for attempt in range(4):
        try:
            with connection:
                connection.execute("INSERT OR REPLACE INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", values)
            break
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", 0) & 0xFF
            if attempt == 3 or code not in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_IOERR}:
                raise
            time.sleep(0.4 * 2**attempt)
    return status


def _materialize(sources, entry):
    pair, error = _retry(lambda: sources.materialize(entry))
    if error:
        return entry, None, error
    record, expected_md5 = pair
    raw, error = _retry(lambda: sources.fulltext(record, expected_md5))
    return record, raw, error


def _discover(connection, sources, selected, per_stratum):
    candidates = []
    jobs = []
    for stratum in selected:
        limit = max(1, round(per_stratum * float(stratum.get("weight", 1))))
        prior = connection.execute("SELECT * FROM discovery WHERE stratum=?", (stratum["id"],)).fetchone()
        definition = _json(stratum)
        if prior and prior["definition"] != definition:
            raise ValueError(f"Definition changed for {stratum['id']}; choose a new stratum ID")
        if prior and prior["requested"] >= limit and "error" not in json.loads(prior["detail"]):
            candidates.append((stratum, json.loads(prior["records"])[:limit]))
        else:
            jobs.append((stratum, limit, json.loads(prior["records"]) if prior else []))

    def query(job):
        stratum, limit, _ = job
        return _retry(lambda: sources.discover(stratum, limit))

    with ThreadPoolExecutor(max_workers=5) as pool:
        # Each service has a request interval. Start long-lived arXiv work behind other discovery.
        for (stratum, limit, earlier), (outcome, error) in zip(jobs, pool.map(query, jobs), strict=True):
            records, detail = ([], {"error": error}) if error else outcome
            by_id = {record["id"]: record for record in earlier}
            for record in records:
                by_id.setdefault(record["id"], record)
            records = list(by_id.values())[:limit]
            with connection:
                connection.execute("INSERT OR REPLACE INTO discovery VALUES (?, ?, ?, ?, ?, ?)",
                                   (stratum["id"], _json(stratum), limit, _time(), _json(detail), _json(records)))
            candidates.append((stratum, records))
    ordered = dict((stratum["id"], records) for stratum, records in candidates)
    per_group = [
        [r | {"provider": s["provider"], "discipline": s["discipline"], "stratum": s["id"],
              "year_min": s["years"][0], "year_max": s["years"][1], "discovery_rank": rank}
         for rank, r in enumerate(ordered[s["id"]], 1)] for s in selected
    ]
    return (entry for row in zip_longest(*per_group) for entry in row if entry is not None)


def acquire_corpus(directory, *, sampling=None, per_stratum=12, providers=None,
                   workers=12, retry_failed=False, reserve_gib=30, known_corpora=()):
    """Cache discovery lists and retrieve candidate full texts, keeping failed attempts resumable."""
    import httpx

    if not 1 <= per_stratum <= 500 or not 1 <= workers <= 24 or reserve_gib < 1:
        raise ValueError("Choose 1–500 works per stratum, 1–24 workers and a disk reserve of at least 1 GiB")
    minimum_free = reserve_gib * 1024**3
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if disk_usage(directory).free < minimum_free:
        raise ValueError("Corpus disk reserve reached")
    selected = _plan(sampling, providers)
    acquired = Counter()
    known_keys, known_dois, known_titles = set(), set(), set()
    for prior in known_corpora:
        with _database(prior, readonly=True) as connection:
            for row in connection.execute("SELECT key, doi, title_key FROM documents WHERE status='ready'"):
                known_keys.add(row["key"])
                if row["doi"]:
                    known_dois.add(row["doi"])
                if row["title_key"]:
                    known_titles.add(row["title_key"])
    timeout = httpx.Timeout(16, connect=8, pool=30)
    limits = httpx.Limits(max_connections=workers + 4, max_keepalive_connections=workers, keepalive_expiry=20)
    with _database(directory) as connection, httpx.Client(timeout=timeout, limits=limits) as client:
        sources = PublicSources(client)
        candidates = _discover(connection, sources, selected, per_stratum)
        existing = {}
        for row in connection.execute("SELECT key, status, path, sha256 FROM documents"):
            if row["status"] == "ready":
                try:
                    inside(directory, row["path"])
                except (OSError, ValueError):
                    continue
            if row["status"] != "failed" or not retry_failed:
                existing[row["key"]] = row["status"]
        seen = set(existing)
        pending = []
        for entry in candidates:
            key = _key(entry)
            if key in known_keys or _doi(entry) in known_dois or _title(entry) in known_titles:
                acquired["already_held"] += 1
            elif key not in seen:
                seen.add(key)
                pending.append((key, entry))
        # Stream bounded waves so waiting for a slow document never queues the entire corpus in RAM.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0, len(pending), workers * 3):
                wave = pending[start:start + workers * 3]
                results = pool.map(lambda job: _materialize(sources, job[1]), wave)
                for (key, _), (record, raw, error) in zip(wave, results, strict=True):
                    acquired[_store(connection, directory, key, record, raw, minimum_free, error=error)] += 1
    return corpus_status(directory) | {"this_run": dict(acquired)}


def import_fulltext(directory, path, metadata):
    """Index a user-authorized local paper with explicit source metadata."""
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    path = Path(path).resolve(strict=True)
    if path.stat().st_size > 24 * 1024 * 1024:
        raise ValueError("Local paper exceeds the 24 MiB corpus limit")
    for field in ("id", "title", "discipline", "license", "url", "format"):
        if not metadata.get(field):
            raise ValueError(f"Missing local paper metadata: {field}")
    raw = path.read_bytes()
    _shape(raw, metadata["format"])
    if SENSITIVE_TITLES.search(metadata["title"]):
        raise ValueError("Outside the scope of the research sampling design")
    record = metadata | {"provider": "local", "source": "local", "acquired_at": _time()}
    with _database(directory) as connection:
        key = _key(record)
        row = connection.execute("SELECT status, sha256 FROM documents WHERE key=?", (key,)).fetchone()
        if row:
            if row["sha256"] != sha256(raw).hexdigest():
                raise ValueError("This local paper ID already identifies different bytes")
            status = row["status"]
        else:
            status = _store(connection, directory, key, record, raw, 1024**3)
    return {"status": status, "key": key}


def corpus_status(directory):
    directory = Path(directory).resolve(strict=True)
    with _database(directory, readonly=True) as connection:
        documents = {r["status"]: r["n"] for r in connection.execute(
            "SELECT status, count(*) AS n FROM documents GROUP BY status")}
        profiles = {r["status"]: r["n"] for r in connection.execute(
            "SELECT p.status, count(*) AS n FROM profiles p JOIN documents d USING(key) "
            "WHERE d.status='ready' GROUP BY p.status")}
        strata = [dict(id=r["stratum"], requested=r["requested"], candidates=len(json.loads(r["records"])),
                       observed_at=r["observed_at"], **json.loads(r["detail"]))
                  for r in connection.execute("SELECT * FROM discovery ORDER BY stratum")]
        sources = Counter()
        disciplines = Counter()
        for row in connection.execute("SELECT metadata FROM documents WHERE status='ready'"):
            metadata = json.loads(row[0])
            sources[metadata.get("source", "unknown")] += 1
            disciplines[metadata.get("discipline", "unknown")] += 1
        counts = {"documents": documents, "profiles": profiles, "sources": dict(sources),
                  "disciplines": dict(disciplines), "strata": strata}
        counts["fulltext_downloads"] = documents.get("ready", 0) - sources["local"]
    return counts


def profile_corpus(directory, *, workers=4, retry_failed=False):
    """Verify source hashes and compute or refresh versioned profiles."""
    from .paper_profile import parse_document, PARSER_VERSION as PROFILE_VERSION

    directory = Path(directory).resolve(strict=True)
    if not 1 <= workers <= 16:
        raise ValueError("Choose 1–16 profile workers")
    with _database(directory) as connection:
        exclusions = [(r["key"],) for r in connection.execute("SELECT key, metadata FROM documents WHERE status='ready'")
                      if SENSITIVE_TITLES.search(json.loads(r["metadata"]).get("title") or "")]
        with connection:
            connection.executemany("UPDATE documents SET status='outside_scope' WHERE key=?", exclusions)
        rows = connection.execute(
            """SELECT d.* FROM documents d LEFT JOIN profiles p USING (key) WHERE d.status='ready'
            AND (p.status IS NULL OR p.sha256<>d.sha256 OR p.version<>? OR (p.status='failed' AND ?))
            ORDER BY d.key""", (PROFILE_VERSION, retry_failed)).fetchall()

        def profile(row):
            try:
                source = inside(directory, row["path"])
                if digest(source) != row["sha256"]:
                    raise ValueError("Raw source SHA-256 mismatch")
                return _json(parse_document(source, json.loads(row["metadata"]), details=False)), None
            except (ValueError, OSError, TypeError, KeyError, MemoryError) as error:
                return None, f"{type(error).__name__}: {error}"

        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0, len(rows), workers * 4):
                batch = rows[start:start + workers * 4]
                results = pool.map(profile, batch)
                with connection:
                    for row, (data, error) in zip(batch, results, strict=True):
                        connection.execute("INSERT OR REPLACE INTO profiles VALUES (?, ?, ?, ?, ?, ?)",
                                           (row["key"], row["sha256"], PROFILE_VERSION,
                                            "ok" if data else "failed", data, error))
    return corpus_status(directory)


def _journal_metadata(path):
    try:
        with path.open("rb") as stream:
            for _, node in iterparse(stream, events=("end",)):
                tag = node.tag.rsplit("}", 1)[-1]
                if tag == "journal-meta":
                    values = {}
                    for item in node.iter():
                        name = item.tag.rsplit("}", 1)[-1]
                        if name in {"journal-title", "publisher-name"} and name not in values:
                            values[name] = " ".join("".join(item.itertext()).split())
                    return {"journal": values.get("journal-title"), "publisher": values.get("publisher-name")}
                if tag == "front":
                    return {}
    except ParseError:
        return {}
    return {}


def export_corpus(directory, output):
    """Export published locators and aggregate measurements, without full text or extracted passages."""
    from .paper_calibration import calibrate

    directory, output = Path(directory).resolve(strict=True), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    fields = ("id", "title", "doi", "year", "discipline", "source", "journal", "license",
              "url", "format", "type", "language", "sha256", "stratum", "source_version", "publisher")
    with _database(directory, readonly=True) as connection:
        with (output / "manifest.jsonl").open("w", encoding="utf-8") as stream:
            for row in connection.execute("""SELECT d.metadata, d.path, p.profile, p.status
                FROM documents d LEFT JOIN profiles p USING (key) WHERE d.status='ready' ORDER BY d.key"""):
                profile = json.loads(row["profile"]) if row["profile"] else {}
                record = json.loads(row["metadata"]) | profile.get("paper", {})
                # Reopen front matter for records profiled before the bibliographic fields were added.
                if record.get("format") == "jats":
                    if record.get("venue") not in {None, "UNKNOWN"}:
                        record["journal"] = record["venue"]
                    else:
                        record.update(_journal_metadata(inside(directory, row["path"])))
                stream.write(_json({key: record.get(key) for key in fields}
                                    | {"profile_status": row["status"] or "unprofiled"}) + "\n")
        observations = (json.loads(r[0]) for r in connection.execute(
            "SELECT p.profile FROM profiles p JOIN documents d USING(key) "
            "WHERE p.status='ok' AND d.status='ready' ORDER BY key"))
        calibration = calibrate(observations)
        write(output / "calibration.json", calibration)
    status = corpus_status(directory)
    write(output / "status.json", status)
    return {key: status[key] for key in ("documents", "profiles", "sources", "disciplines")}



def corpus_paper(directory, key):
    """Reopen raw evidence by corpus key and prepare an RDE paper-to-method input."""
    from .knowledge import attach_pdf
    from .paper_profile import attach_jats

    directory = Path(directory).resolve(strict=True)
    with _database(directory, readonly=True) as connection:
        row = connection.execute("SELECT * FROM documents WHERE key=? AND status='ready'", (key,)).fetchone()
    if row is None:
        raise ValueError(f"No ready paper at {key}")
    metadata = json.loads(row["metadata"])
    path = inside(directory, row["path"])
    if digest(path) != row["sha256"]:
        raise ValueError("Raw source SHA-256 mismatch")
    paper = {"schema_version": 1, "paper": metadata, "metadata": {"corpus_key": key, "sha256": row["sha256"]},
             "full_text": {}, "sections": [], "linked_assets": []}
    if metadata["format"] == "jats":
        return attach_jats(paper, path, source_url=metadata["url"], sha256=row["sha256"])
    return attach_pdf(paper, path, source_url=metadata["url"])



def merge_corpus(directory, incoming):
    """Merge a completed atlas shard. Recheck raw bytes, identifiers and provenance."""
    directory, incoming = Path(directory).resolve(), Path(incoming).resolve(strict=True)
    if directory == incoming:
        raise ValueError("Choose a different corpus shard")
    directory.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    source_uri = (incoming / "atlas.sqlite").as_uri() + "?mode=ro"
    with _database(directory) as destination, closing(sqlite3.connect(source_uri, uri=True)) as source:
        source.row_factory = sqlite3.Row
        for row in source.execute("SELECT * FROM discovery ORDER BY stratum"):
            with destination:
                prior = destination.execute("SELECT * FROM discovery WHERE stratum=?", (row["stratum"],)).fetchone()
                if prior and prior["definition"] != row["definition"]:
                    raise ValueError(f"Shard definition differs for {row['stratum']}")
                if prior and (prior["requested"] >= row["requested"] or "error" in json.loads(row["detail"])):
                    continue
                if prior:
                    by_id = {record["id"]: record for record in json.loads(prior["records"])}
                    for record in json.loads(row["records"]):
                        by_id.setdefault(record["id"], record)
                    row = tuple(row)[:-1] + (_json(list(by_id.values())),)
                destination.execute("INSERT OR REPLACE INTO discovery VALUES (?, ?, ?, ?, ?, ?)", tuple(row))
        for row in source.execute("SELECT * FROM documents ORDER BY rowid"):
            prior = destination.execute("SELECT status FROM documents WHERE key=?", (row["key"],)).fetchone()
            if prior and prior["status"] != "failed":
                counts["already_present"] += 1
                continue
            if row["status"] == "duplicate":
                counts["source_duplicates"] += 1
                continue
            metadata = json.loads(row["metadata"])
            raw = None
            if row["status"] == "ready":
                path = inside(incoming, row["path"])
                if path.stat().st_size > 24 * 1024 * 1024:
                    raise ValueError(f"Shard document exceeds the corpus limit: {row['key']}")
                raw = path.read_bytes()
                if sha256(raw).hexdigest() != row["sha256"]:
                    raise ValueError(f"Shard document SHA-256 mismatch: {row['key']}")
            state = _store(destination, directory, row["key"], metadata, raw, 30 * 1024**3, error=row["error"])
            counts[state] += 1
            if state == "ready":
                profile = source.execute("SELECT * FROM profiles WHERE key=? AND sha256=?",
                                         (row["key"], row["sha256"])).fetchone()
                if profile:
                    with destination:
                        destination.execute("INSERT OR REPLACE INTO profiles VALUES (?, ?, ?, ?, ?, ?)", tuple(profile))
    return dict(counts)
