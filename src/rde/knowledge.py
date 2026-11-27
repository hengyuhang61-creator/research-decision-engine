"""Acquire public paper records and ground a candidate method in source passages."""

from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from importlib.resources import files
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from .io import validate


_MAX_RESPONSE = 12 * 1024 * 1024
_MAX_SECTION_TEXT = 35_000
_ARXIV = re.compile(r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[a-z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?\Z", re.I)
_DOI = re.compile(r"10\.[0-9]{4,9}/[^\s]{1,500}\Z", re.I)
_ATOM = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
_SITES = {"api.crossref.org", "export.arxiv.org", "arxiv.org"}


class _ProviderRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if target.scheme != "https" or target.hostname not in _SITES or target.port not in (None, 443):
            raise ValueError("Provider redirected outside the supported public HTTPS services")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url):
    request = Request(url, headers={"User-Agent": "ResearchDecisionEngine/0.1 (public scholarly metadata)"})
    with build_opener(_ProviderRedirects()).open(request, timeout=20) as response:
        payload = response.read(_MAX_RESPONSE + 1)
        if len(payload) > _MAX_RESPONSE:
            raise ValueError("Public source exceeded the 12 MiB retrieval limit")
        return payload, response.geturl()


def _hash(body):
    return sha256(body).hexdigest()


def _clean(text):
    return " ".join(text.split())


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _strip(text):
    parser = _Text()
    parser.feed(text or "")
    return _clean(" ".join(parser.parts))


def _doi_url(doi):
    return "https://doi.org/" + quote(doi, safe="/().-_")


def _identify(identifier):
    value = identifier.strip()
    if "://" in value:
        url = urlsplit(value)
        if url.hostname in {"doi.org", "dx.doi.org"}:
            value = unquote(url.path.lstrip("/"))
        elif url.hostname in {"arxiv.org", "export.arxiv.org"} and re.match(r"^/(abs|pdf|html)/", url.path):
            value = url.path.split("/", 2)[2].removesuffix(".pdf")
        else:
            raise ValueError("Use a DOI or an arXiv identifier or URL")
    elif ":" in value and value.split(":", 1)[0].casefold() in {"doi", "arxiv"}:
        value = value.split(":", 1)[1].strip()
    if _DOI.fullmatch(value):
        return "crossref", value.lower()
    if _ARXIV.fullmatch(value):
        return "arxiv", value
    raise ValueError("Use a DOI or an arXiv identifier or URL")


def _crossref_record(item):
    doi = item["DOI"].lower()
    published = item.get("published") or item.get("issued") or {}
    return {
        "id": doi, "kind": "doi", "doi": doi, "url": _doi_url(doi),
        "title": _strip((item.get("title") or [doi])[0]),
        "authors": [_clean(f"{a.get('given', '')} {a.get('family', a.get('name', ''))}") for a in item.get("author", [])],
        "year": (published.get("date-parts") or [[None]])[0][0],
        "abstract": _strip(item.get("abstract")),
    }


def _arxiv_record(entry):
    url = entry.findtext("a:id", namespaces=_ATOM).replace("http://", "https://", 1)
    _, identifier = _identify(url)
    record = {
        "id": identifier, "kind": "arxiv", "url": url,
        "title": _clean(entry.findtext("a:title", namespaces=_ATOM)),
        "authors": [_clean(author.findtext("a:name", namespaces=_ATOM)) for author in entry.findall("a:author", _ATOM)],
        "year": int(entry.findtext("a:published", namespaces=_ATOM)[:4]),
        "abstract": _clean(entry.findtext("a:summary", namespaces=_ATOM)),
    }
    doi = entry.findtext("arxiv:doi", namespaces=_ATOM)
    if doi and _DOI.fullmatch(doi):
        record["doi"] = doi.lower()
    return record


def _arxiv_query(**parameters):
    body, resolved = _get("https://export.arxiv.org/api/query?" + urlencode(parameters))
    return [_arxiv_record(item) for item in ElementTree.fromstring(body).findall("a:entry", _ATOM)], body, resolved


def _tooluniverse_crossref(tool, arguments):
    try:
        from tooluniverse import ToolUniverse
    except ImportError as error:
        raise ValueError("ToolUniverse provider requires the optional tooluniverse package") from error
    crossref = files("tooluniverse").joinpath("data", "crossref_tools.json")
    instance = ToolUniverse(tool_files={"crossref": str(crossref)}, keep_default_tools=False,
                            load_workspace=False, log_level="ERROR")
    instance.load_tools(include_tools=[tool], clear_existing=True, quiet=True)
    response = instance.run({"name": tool, "arguments": arguments})
    if response.get("status") != "success":
        raise ValueError(str(response.get("error", f"{tool} failed")))
    return response


def _search(provider, query, limit):
    if provider == "crossref":
        body, source = _get("https://api.crossref.org/works?" + urlencode({"query.bibliographic": query, "rows": limit}))
        return [_crossref_record(item) for item in json.loads(body)["message"]["items"]], source
    if provider == "arxiv":
        records, _, source = _arxiv_query(search_query='all:"' + query.replace('"', " ") + '"', max_results=limit)
        return records, source
    response = _tooluniverse_crossref("Crossref_search_works", {"query": query, "limit": limit})
    return [_crossref_record(item) for item in response["data"]], response["url"]


def search_literature(query, *, providers=("crossref", "arxiv"), limit=6):
    """Search explicitly named scholarly providers and retain failures and duplicates' provenance."""
    if not isinstance(query, str) or not _clean(query) or len(query) > 300:
        raise ValueError("Query must contain 1 to 300 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit must be an integer from 1 to 20")
    providers = list(dict.fromkeys(providers))
    if not providers or set(providers) - {"crossref", "arxiv", "tooluniverse"}:
        raise ValueError("Choose crossref, arxiv or tooluniverse")
    records = {}
    observations = []
    query = _clean(query)
    for provider in providers:
        try:
            found, url = _search(provider, query, limit)
        except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError) as error:
            observations.append({"provider": provider, "status": "failed", "error": str(error)})
            continue
        observations.append({"provider": provider, "status": "ok", "source": url, "returned": len(found)})
        for rank, record in enumerate(found, 1):
            key = record.get("doi") or "arxiv:" + re.sub(r"v[1-9][0-9]*$", "", record["id"]).lower()
            records.setdefault(key, record | {"provenance": []})["provenance"].append({"provider": provider, "rank": rank})
    ranked = sorted(records.values(), key=lambda record: min(p["rank"] for p in record["provenance"]))
    return {"query": query, "results": ranked[:limit], "providers": observations}


class _Article(HTMLParser):
    """Index arXiv HTML sections and public research links without evaluating markup."""
    def __init__(self):
        super().__init__()
        self.parts = {}
        self.links = []
        self.article = False
        self.skip = False
        self.section = "article"

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if tag == "article":
            self.article = True
        if not self.article:
            return
        if tag in {"script", "style", "nav", "svg"}:
            self.skip = True
        if tag == "section":
            self.section = values.get("id") or "section-" + str(len(self.parts) + 1)
        if self.skip:
            return
        if tag == "math" and values.get("alttext"):
            self.handle_data(values["alttext"])
        if tag == "a" and values.get("href"):
            href = values["href"]
            url = urlsplit(href)
            if url.scheme == "https" and url.hostname in {"github.com", "zenodo.org", "osf.io", "figshare.com", "dataverse.harvard.edu"}:
                self.links.append({"url": href, "section": self.section, "kind": "code" if url.hostname == "github.com" else "research_asset"})

    def handle_endtag(self, tag):
        if tag == "article":
            self.article = False
        if tag in {"script", "style", "nav", "svg"}:
            self.skip = False

    def handle_data(self, data):
        if self.article and not self.skip and data.strip():
            self.parts.setdefault(self.section, []).append(data)


def _section(identifier, text, url, locator):
    text = _clean(text)[:_MAX_SECTION_TEXT]
    return {"id": identifier, "text": text, "text_sha256": _hash(text.encode()), "url": url, "locator": locator}


def acquire_paper(identifier, *, full_text=False, provider=None):
    """Resolve a paper and optionally acquire official arXiv HTML, without following unrelated links."""
    natural_provider, value = _identify(identifier)
    provider = provider or natural_provider
    if provider == "tooluniverse" and natural_provider == "crossref":
        response = _tooluniverse_crossref("Crossref_get_work", {"doi": value})
        record, source = _crossref_record(response["data"]), response["url"]
        payload = json.dumps(response["data"], sort_keys=True, ensure_ascii=False).encode()
    elif provider != natural_provider:
        raise ValueError("Use Crossref or ToolUniverse for a DOI, and arXiv for an arXiv identifier")
    elif provider == "crossref":
        payload, source = _get("https://api.crossref.org/works/" + quote(value, safe="/"))
        record = _crossref_record(json.loads(payload)["message"])
    else:
        records, payload, source = _arxiv_query(id_list=value)
        if len(records) != 1:
            raise ValueError(f"arXiv did not return exactly one record for {value}")
        record = records[0]
    paper = {"schema_version": 1, "paper": record,
             "metadata": {"provider": provider, "url": source, "sha256": _hash(payload),
                          "digest_of": "canonical ToolUniverse record" if provider == "tooluniverse" else "provider response bytes",
                          "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")},
             "sections": [], "linked_assets": [], "full_text": {"status": "not_requested"}}
    if record["abstract"]:
        paper["sections"].append(_section("abstract", record["abstract"], record["url"], "Provider abstract"))
    if not full_text:
        return paper
    if provider != "arxiv":
        paper["full_text"] = {"status": "not_available_from_provider", "reason": "Crossref supplies metadata. Attach an accessible PDF or use an arXiv edition."}
        return paper
    try:
        raw, url = _get("https://arxiv.org/html/" + record["id"])
        parser = _Article()
        parser.feed(raw.decode("utf-8"))
        if not parser.parts:
            raise ValueError("No article text in the official HTML response")
        for name, parts in parser.parts.items():
            paper["sections"].append(_section("html-" + name, " ".join(parts), url, "Official arXiv HTML, " + name))
        paper["linked_assets"] = list({item["url"]: item for item in parser.links}.values())
        paper["full_text"] = {"status": "available", "format": "arxiv_html", "url": url, "sha256": _hash(raw),
                              "limitations": ["Text sections and MathML alternate text; figures and table layout may require inspection."]}
    except (OSError, ValueError) as html_error:
        pdf_url = "https://arxiv.org/pdf/" + record["id"]
        try:
            pdf_data, source = _get(pdf_url)
            paper = _attach_pdf_bytes(paper, pdf_data, source, first_page=1, last_page=None, public_fetch=True)
        except (OSError, ValueError) as pdf_error:
            paper["full_text"] = {"status": "not_available_from_provider", "html_error": str(html_error),
                                  "pdf_error": str(pdf_error), "official_pdf_url": pdf_url}
    return paper


def attach_pdf(paper, path, *, source_url, first_page=1, last_page=None):
    """Attach text from an explicitly supplied PDF file with page and byte provenance."""
    url = urlsplit(source_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("PDF provenance needs a public HTTPS citation URL")
    with Path(path).open("rb") as stream:
        data = stream.read(_MAX_RESPONSE + 1)
    return _attach_pdf_bytes(paper, data, source_url, first_page=first_page, last_page=last_page)


def _attach_pdf_bytes(paper, data, source_url, *, first_page, last_page, public_fetch=False):
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise ValueError("PDF attachment requires the optional pypdf package") from error
    from pypdf.errors import PyPdfError
    if len(data) > _MAX_RESPONSE or not data.startswith(b"%PDF-"):
        raise ValueError("Expected a PDF no larger than 12 MiB")
    try:
        document = PdfReader(BytesIO(data))
        count = len(document.pages)
        end = min(count, first_page + 39) if last_page is None else last_page
        if not 1 <= first_page <= end <= count or end - first_page >= 40:
            raise ValueError("Select a range of at most 40 pages present in this PDF")
        sections = [section for section in paper["sections"] if not section["id"].startswith("pdf-page-")]
        attached = []
        for number in range(first_page, end + 1):
            text = document.pages[number - 1].extract_text() or ""
            if text.strip():
                attached.append(_section(f"pdf-page-{number}", text, source_url, f"PDF viewer page {number}"))
    except PyPdfError as error:
        raise ValueError(f"Could not extract PDF pages: {error}") from error
    limitations = ["PDF text extraction does not validate equations, figures or tables."]
    if not public_fetch:
        limitations.append("The citation URL is supplied by the caller. The hash identifies the supplied bytes.")
    full_text = {"status": "available" if attached else "no_extractable_text", "format": "pdf_text", "url": source_url,
                 "sha256": _hash(data), "pages_read": [first_page, end], "page_count": count,
                 "origin": "official_provider" if public_fetch else "caller_supplied", "limitations": limitations}
    return paper | {"sections": sections + attached, "full_text": full_text}


def paper_to_method(paper, mapping):
    """Validate an agent-authored method and bind reported claims to verbatim source evidence."""
    claimed = mapping.get("claims", [])
    if not any(item.get("kind") == "reported" for item in claimed):
        raise ValueError("Provide at least one reported claim anchored to acquired source text")
    sections = {item["id"]: item for item in paper["sections"]}
    main = paper["paper"]
    sources = [{"id": "paper", "url": main["url"], "locator": "Publication metadata and cited source sections", "kind": "paper", "title": main["title"]}]
    facts = []
    proposals = []
    cited_sections = {}
    for item in claimed:
        statement = _clean(item["statement"])
        if not statement or item["kind"] not in {"reported", "inferred", "hypothesis"}:
            raise ValueError("Claims need a statement and kind: reported, inferred, or hypothesis")
        if item["kind"] != "reported":
            if "excerpt" in item or "section" in item:
                raise ValueError("Proposed claims use statement and kind; source excerpts belong to reported claims")
            proposals.append({"kind": item["kind"], "statement": statement})
            continue
        section = sections.get(item.get("section"))
        excerpt = _clean(item.get("excerpt", ""))
        if section is None or not 12 <= len(excerpt) <= 300 or excerpt not in section["text"]:
            raise ValueError(f"Reported claim requires a verbatim passage from a known source section: {item.get('section')}")
        if _hash(section["text"].encode()) != section["text_sha256"]:
            raise ValueError(f"Source section digest mismatch: {section['id']}")
        if section["id"] not in cited_sections:
            source_id = f"paper-section-{len(cited_sections) + 1}"
            cited_sections[section["id"]] = source_id
            sources.append({"id": source_id, "url": section["url"], "kind": "paper", "locator": section["locator"],
                            "text_sha256": section["text_sha256"]})
        facts.append({"kind": "reported", "statement": statement, "excerpt": excerpt,
                      "section": section["id"], "source_id": cited_sections[section["id"]]})
    for source in mapping.get("related_sources", []):
        sources.append(source)
    if len({source["id"] for source in sources}) != len(sources):
        raise ValueError("Method source identifiers must be unique")
    fields = ("id", "question", "capability", "requirements", "missing", "decisions", "verification")
    if missing := [name for name in fields if name not in mapping]:
        raise ValueError("Method mapping is missing: " + ", ".join(missing))
    method = {name: mapping[name] for name in fields}
    if "constraints" in mapping:
        method["constraints"] = mapping["constraints"]
    method.update(schema_version=1, status="candidate", title=mapping.get("title", main["title"]), sources=sources)
    validate("method", method)
    evidence = {"schema_version": 1, "paper": main, "metadata": paper["metadata"], "full_text": paper["full_text"],
                "reported_claims": facts, "proposed_claims": proposals, "linked_assets": paper["linked_assets"],
                "scope": "Passage identity checked. Interpretation, executable qualification, and scientific reproduction are separate checks."}
    return {"method": method, "evidence": evidence}
