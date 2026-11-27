"""Discovery and full-text transfer from named scholarly services."""

from hashlib import md5
import os
import re
from threading import Lock
import time
from urllib.parse import parse_qs, quote, urlsplit
from xml.etree import ElementTree as ET

from .knowledge import _ATOM, _arxiv_record

PMC = "pmc-oa-opendata.s3.amazonaws.com"
NIST_PDF_HOST = "nvlpubs.nist.gov"
_NIST_REPORT_DOI = re.compile(r"10\.6028/nist\.(?:tn|ir|sp|gcr|ams|hb)\.[a-z0-9.-]+\Z", re.I)
# Each journal has a fixed DOI family, publisher host and article type. A
# Crossref license for some other version never authorizes this PDF.
CROSSREF_PDF_JOURNALS = {
    "joss": ("2475-9066", "10.21105/joss.", "joss.theoj.org", "Journal of Open Source Software", "research-software-paper"),
    "gmd": ("1991-9603", "10.5194/gmd-", "gmd.copernicus.org", "Geoscientific Model Development", "journal-article"),
    "hess": ("1607-7938", "10.5194/hess-", "hess.copernicus.org", "Hydrology and Earth System Sciences", "journal-article"),
}
HOSTS = {
    PMC, "www.ebi.ac.uk", "eutils.ncbi.nlm.nih.gov", "api.openalex.org", "api.crossref.org",
    "export.arxiv.org", "arxiv.org", "api.plos.org", "journals.plos.org",
    "ntrs.nasa.gov", "api.unpaywall.org", "content.openalex.org",
    "corpus-prod.f505aadad1e46610c8f8563037eb3c4b.r2.cloudflarestorage.com",
    "joss.theoj.org", "gmd.copernicus.org", "hess.copernicus.org", "doi.org", NIST_PDF_HOST,
}
USER_AGENT = "ResearchDecisionEngine/0.4 (scholarly corpus; https://github.com/hengyuhang61-creator/research-decision-engine)"
GAPS = {"eutils.ncbi.nlm.nih.gov": 0.41, "export.arxiv.org": 3.2, "arxiv.org": 1.1,
        "www.ebi.ac.uk": 0.5, "api.plos.org": 0.6, "journals.plos.org": 0.7,
        "api.crossref.org": 1.1, "ntrs.nasa.gov": 0.8, "joss.theoj.org": 0.6, "gmd.copernicus.org": 0.6,
        "hess.copernicus.org": 0.6, "doi.org": 0.6, NIST_PDF_HOST: 0.8}
SENSITIVE_TITLES = re.compile(
    r"\b(virolog\w*|virus(?:es)?|viral|pathogen\w*|bioweapon\w*|weapon\w*|warhead\w*|hiv|sars|covid|influenza|ebola|"
    r"explosive\w*|gain.of.function|aerosoli[sz]\w*|phage\w*|fentanyl\w*)\b", re.I)
_NTRS_OUT_OF_SCOPE = re.compile(
    r"\b(ballistic\w*|missile\w*|military|fighter\w*|ordnance|stealth|munition\w*|"
    r"hypersonic\w*|scramjet\w*|warfare|bomb\w*)\b", re.I)
_VO_R_LICENSE = re.compile(r"https?://creativecommons\.org/licenses/by/[34]\.0/?\Z")


class PublicSources:
    def __init__(self, client):
        self.client = client
        self.locks = {host: Lock() for host in GAPS}
        self.last = dict.fromkeys(GAPS, 0.0)

    def fetch(self, url, *, params=None, limit=24 * 1024 * 1024, missing=False, required_host=None):
        for attempt in range(5):
            target = urlsplit(url)
            host = target.hostname
            approved_redirect_entry = (attempt == 0 and host == "doi.org" and required_host == NIST_PDF_HOST
                                       and _NIST_REPORT_DOI.fullmatch(target.path.lstrip("/")))
            if (target.scheme != "https" or host not in HOSTS or target.port not in (443, None)
                    or target.username or target.password or (required_host and host != required_host
                                                               and not approved_redirect_entry)
                    or (host == "doi.org" and not approved_redirect_entry)
                    or (host == NIST_PDF_HOST and (required_host != NIST_PDF_HOST
                         or not target.path.startswith("/nistpubs/") or not target.path.lower().endswith(".pdf")))):
                raise ValueError(f"Unsupported scholarly endpoint: {host}")
            if host in GAPS:
                with self.locks[host]:
                    time.sleep(max(0, GAPS[host] + self.last[host] - time.monotonic()))
                    self.last[host] = time.monotonic()
            headers = {"User-Agent": USER_AGENT}
            if host in {"api.openalex.org", "content.openalex.org"} and os.environ.get("OPENALEX_API_KEY"):
                headers["Authorization"] = "Bearer " + os.environ["OPENALEX_API_KEY"]
            with self.client.stream("GET", url, params=params, headers=headers, follow_redirects=False) as response:
                if response.is_redirect:
                    url = str(response.url.join(response.headers["location"]))
                    params = None
                    continue
                if approved_redirect_entry:
                    raise ValueError("NIST DOI did not redirect to an official PDF")
                if missing and response.status_code == 404:
                    return None
                if response.status_code != 200:
                    retry_after = response.headers.get("retry-after")
                    hint = f"; Retry-After={retry_after}" if retry_after else ""
                    raise OSError(f"{host}: HTTP {response.status_code}{hint}")
                body = bytearray()
                for block in response.iter_bytes():
                    body.extend(block)
                    if len(body) > limit:
                        raise ValueError(f"Response exceeds {limit} bytes at {host}")
                return bytes(body)
        raise ValueError("Too many provider redirects")

    def discover(self, stratum, limit):
        import json

        source, query = stratum["provider"], stratum["query"]
        start, end = stratum["years"]
        if source == "pmc":
            # ESearch supplies PMCID numeric components, the AWS record supplies license and version.
            term = (f'open access[filter] AND english[lang] AND ({query}) AND '
                    f'("{start}/01/01"[dp] : "{end}/12/31"[dp])')
            raw = self.fetch("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                             params={"db": "pmc", "term": term, "retmode": "json",
                                     "retmax": limit, "tool": "ResearchDecisionEngine"})
            value = json.loads(raw)["esearchresult"]
            records = [{"id": "PMC" + n, "format": "jats"} for n in value["idlist"]]
            detail = {"provider_hits": int(value["count"]), "provider_query": value.get("querytranslation")}
        elif source == "europe-pmc":
            term = f'OPEN_ACCESS:Y AND HAS_FT:Y AND LANG:eng AND ({query}) AND FIRST_PDATE:[{start}-01-01 TO {end}-12-31]'
            raw = self.fetch("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                             params={"query": term, "format": "json", "resultType": "core", "pageSize": limit})
            value = json.loads(raw)
            records = [{"id": row["pmcid"], "title": row["title"], "doi": row.get("doi"),
                        "year": int(row["pubYear"]), "journal": row.get("journalTitle"),
                        "format": "jats", "authors": [a["fullName"] for a in
                            row.get("authorList", {}).get("author", []) if a.get("fullName")]}
                       for row in value["resultList"]["result"] if row.get("pmcid")]
            detail = {"provider_hits": value["hitCount"]}
        elif source == "arxiv":
            term = f"({query}) AND submittedDate:[{start}01010000 TO {end}12312359]"
            raw = self.fetch("https://export.arxiv.org/api/query",
                             params={"search_query": term, "max_results": limit})
            feed = ET.fromstring(raw)
            records = [{k: v for k, v in _arxiv_record(entry).items() if k not in {"abstract", "kind"}}
                       | {"format": "pdf", "type": "preprint", "journal": "arXiv",
                          "license": "UNKNOWN", "discovery_category": query}
                       for entry in feed.findall("a:entry", _ATOM)]
            detail = {"provider_hits": int(feed.findtext("{http://a9.com/-/spec/opensearch/1.1/}totalResults", "0"))}
        elif source == "plos":
            term = (f'({query}) AND publication_date:[{start}-01-01T00:00:00Z TO {end}-12-31T23:59:59Z]'
                    ' AND -article_type:"Correction" -article_type:"Retraction"')
            raw = self.fetch("https://api.plos.org/search", params={
                "q": term, "fl": "id,title,author,publication_date,journal,article_type",
                "rows": limit, "wt": "json"})
            value = json.loads(raw)["response"]
            records = [{"id": row["id"], "doi": row["id"], "title": row["title"],
                        "authors": row.get("author", []), "year": int(row["publication_date"][:4]),
                        "journal": row.get("journal"), "type": row.get("article_type"),
                        "format": "jats", "license": "CC BY"} for row in value["docs"]]
            detail = {"provider_hits": value["numFound"]}
        elif source == "openalex":
            if limit > 100:
                raise ValueError("OpenAlex supports up to 100 works per sampled stratum")
            raw = self.fetch("https://api.openalex.org/works", params={
                "search": query, "filter": f"is_oa:true,has_content.pdf:true,language:en,publication_year:{start}-{end}",
                "per-page": limit, "select": "id,doi,title,publication_year,type,authorships,best_oa_location",
            })
            value = json.loads(raw)
            records = [{"id": r["id"].rsplit("/", 1)[-1], "doi": r["doi"], "title": r["title"],
                        "authors": [a["author"]["display_name"] for a in r["authorships"]],
                        "year": r["publication_year"], "type": r["type"], "format": "pdf",
                        "license": (r.get("best_oa_location") or {}).get("license") or "UNKNOWN"}
                       for r in value["results"]]
            detail = {"provider_hits": value["meta"]["count"]}
        elif source == "ntrs":
            raw = self.fetch("https://ntrs.nasa.gov/api/citations/search",
                             params={"q": query, "page.size": limit, "publicationYear": f"{start}-{end}"})
            value = json.loads(raw)
            records = []
            for r in value["results"]:
                if (r.get("distribution") != "PUBLIC" or r.get("status") != "CURATED"
                        or not r.get("downloadsAvailable") or r.get("sensitiveInformation") is True
                        or r.get("cui") is True or _NTRS_OUT_OF_SCOPE.search(r["title"])):
                    continue
                link = next((d.get("links", {}).get("pdf") for d in r.get("downloads", [])
                             if not d.get("draft") and d.get("links", {}).get("pdf")), None)
                if not link:
                    continue
                publications = sorted(str(p["publicationDate"]) for p in r.get("publications", [])
                                      if p.get("publicationDate"))
                published = str(r.get("publicationDate") or (publications[0] if publications else ""))[:4]
                year = int(published) if published.isdecimal() else None
                if year and not start <= year <= end:
                    continue
                records.append({"id": str(r["id"]), "title": r["title"], "format": "pdf", "language": "en",
                                "type": r.get("stiType"), "journal": "NASA NTRS", "license": "UNKNOWN",
                                "distribution": r["distribution"], "public_download": link, "year": year,
                                "content_version": "repository-attachment",
                                "rights_statement": (r.get("copyright") or {}).get("determinationType")})
            detail = {"provider_hits": value.get("stats", {}).get("total"),
                      "year_basis": "reported publication date where available"}
        elif source == "nist":
            raw = self.fetch("https://api.crossref.org/prefixes/10.6028/works", params={
                "query.bibliographic": query, "rows": min(limit * 3, 1000),
                "filter": f"from-pub-date:{start}-01-01,until-pub-date:{end}-12-31,type:report",
                "select": "DOI,title,author,published,type",
            })
            value = json.loads(raw)["message"]
            records = []
            for row in value["items"]:
                doi = row.get("DOI", "")
                title = next(iter(row.get("title", [])), "")
                date = row.get("published", {}).get("date-parts", [[]])[0]
                if (not _NIST_REPORT_DOI.fullmatch(doi) or not title or not date
                        or not start <= date[0] <= end or _NTRS_OUT_OF_SCOPE.search(title)):
                    continue
                records.append({"id": doi, "doi": doi, "title": title, "year": date[0], "language": "en",
                                "format": "pdf", "type": "technical-report", "journal": "NIST Publications",
                                "license": "UNKNOWN", "content_version": "institutional-report",
                                "rights_statement": "official-public-access-redistribution-unverified",
                                "metadata_url": "https://api.crossref.org/works/" + doi})
                if len(records) == limit:
                    break
            detail = {"provider_hits": value["total-results"], "license_basis":
                      "public NIST PDF linked by DOI; redistribution remains unverified"}
        elif source in CROSSREF_PDF_JOURNALS:
            issn, prefix, host, journal, kind = CROSSREF_PDF_JOURNALS[source]
            raw = self.fetch(f"https://api.crossref.org/journals/{issn}/works", params={
                "query.bibliographic": query, "rows": min(limit * 2, 1000),
                "filter": f"from-pub-date:{start}-01-01,until-pub-date:{end}-12-31,type:journal-article",
                "select": "DOI,title,author,published,license,link,relation",
            })
            value = json.loads(raw)["message"]
            records = []
            for r in value["items"]:
                doi = r["DOI"].casefold()
                title = next(iter(r.get("title", [])), "")
                year = r["published"]["date-parts"][0][0]
                link = next((x["URL"] for x in r.get("link", [])
                             if x.get("content-version") == "vor"
                             and _publisher_pdf(x.get("URL", ""), host)), None)
                license_url = next((x["URL"] for x in r.get("license", [])
                                    if x.get("content-version") == "vor"
                                    and x.get("delay-in-days", 0) == 0
                                    and _VO_R_LICENSE.fullmatch(x.get("URL", ""))), None)
                if (not doi.startswith(prefix) or not title or not link or not license_url
                        or not start <= year <= end or r.get("relation", {}).get("is-preprint-of")
                        or re.match(r"^(corrigendum|erratum|retraction|correction)\b", title, re.I)):
                    continue
                author_names = [" ".join(filter(None, (a.get("given"), a.get("family")))) or a.get("name")
                                for a in r.get("author", [])]
                records.append({"id": doi, "doi": doi, "title": title, "authors": list(filter(None, author_names)),
                                "year": year, "format": "pdf", "language": "en", "type": kind, "journal": journal,
                                "license": license_url.replace("http:", "https:"), "content_version": "vor",
                                "public_download": link, "metadata_url": f"https://api.crossref.org/works/{doi}"})
                if len(records) >= limit:
                    break
            detail = {"provider_hits": value["total-results"], "license_basis": "Crossref VoR CC BY + publisher PDF"}
        else:
            raise ValueError(f"Unknown corpus provider: {source}")
        return records, detail | {"query": query, "response_bytes": len(raw)}

    def materialize(self, entry):
        import json

        source, identifier = entry["provider"], entry["id"]
        record = dict(entry)
        if source in {"pmc", "europe-pmc"}:
            if not re.fullmatch(r"PMC[0-9]+", identifier):
                raise ValueError("Invalid PMCID")
            key = f"{identifier}.1"
            url = f"https://{PMC}/{key}/{key}.json"
            raw = self.fetch(url, missing=True)
            if raw is None:
                # Versions can be absent or replaced in the bulk bucket.
                index = self.fetch(f"https://{PMC}/", params={"list-type": 2, "prefix": identifier + ".",
                                                              "delimiter": "/"})
                keys = [el.text.rstrip("/") for el in ET.fromstring(index).findall(".//{*}CommonPrefixes/{*}Prefix")]
                if not keys:
                    raise ValueError("PMCID absent from the PMC bulk object store")
                key = max(keys, key=lambda k: int(k.rsplit(".", 1)[-1]))
                url = f"https://{PMC}/{key}/{key}.json"
                raw = self.fetch(url)
            meta = json.loads(raw)
            if (not meta.get("is_pmc_openaccess") or meta.get("is_retracted") or meta.get("is_historical_ocr")
                    or not meta.get("xml_url")):
                raise ValueError("PMC record is retracted, non-OA, historical OCR or missing JATS")
            record.update(title=meta["title"], doi=meta.get("doi"), license=meta.get("license_code") or "UNKNOWN",
                          source="pmc-oa-aws", source_version=meta["version"], metadata_url=url,
                          url="https://pmc.ncbi.nlm.nih.gov/articles/" + identifier + "/")
            ref = urlsplit(meta["xml_url"])
            download = f"https://{PMC}{ref.path}"
            declared_md5 = parse_qs(ref.query).get("md5", [None])[0]
        elif source == "arxiv":
            if not re.fullmatch(r"[a-z./-]*[0-9.]+(?:v[0-9]+)?", identifier, re.I) or ".." in identifier:
                raise ValueError("Invalid arXiv ID")
            download = "https://arxiv.org/pdf/" + identifier
            record.update(url="https://arxiv.org/abs/" + identifier, source="arxiv")
            declared_md5 = None
        elif source == "plos":
            if not re.fullmatch(r"10\.1371/journal\.[a-z]+\.[a-z0-9]+", identifier):
                raise ValueError("Invalid PLOS DOI")
            download = "https://journals.plos.org/plosone/article/file?id=" + quote(identifier, safe="/") + "&type=manuscript"
            record.update(url="https://doi.org/" + identifier, source="plos")
            declared_md5 = None
        elif source == "openalex":
            if not re.fullmatch(r"W[0-9]+", identifier):
                raise ValueError("Invalid OpenAlex work ID")
            download = f"https://content.openalex.org/works/{identifier}.pdf"
            record.update(url=f"https://openalex.org/{identifier}", source="openalex")
            declared_md5 = None
        elif source == "ntrs":
            if not identifier.isdecimal():
                raise ValueError("Invalid NTRS ID")
            record.update(url="https://ntrs.nasa.gov/citations/" + identifier, source="ntrs")
            link = str(record.get("public_download") or "")
            if not re.fullmatch(rf"/api/citations/{identifier}/downloads/[^/?#]+\.pdf", link, re.I):
                raise ValueError("NASA record does not identify a public PDF attachment")
            download = "https://ntrs.nasa.gov" + link
            declared_md5 = None
        elif source == "nist":
            if not _NIST_REPORT_DOI.fullmatch(identifier):
                raise ValueError("NIST requires an approved technical report DOI")
            download = "https://doi.org/" + identifier
            record.update(url=download, source=source, distribution="PUBLIC")
            declared_md5 = None
        elif source in CROSSREF_PDF_JOURNALS:
            _, prefix, host, _, _ = CROSSREF_PDF_JOURNALS[source]
            download = str(record.get("public_download") or "")
            if (not identifier.startswith(prefix) or not _publisher_pdf(download, host)
                    or record.get("content_version") != "vor" or not _VO_R_LICENSE.fullmatch(record.get("license", ""))):
                raise ValueError("Journal record does not identify an approved publisher PDF")
            record.update(url="https://doi.org/" + identifier, source=source)
            declared_md5 = None
        else:
            raise ValueError(f"Unsupported corpus source: {source}")
        if SENSITIVE_TITLES.search(record.get("title") or ""):
            raise ValueError("Outside the scope of the research sampling design")
        return record | {"download_url": download}, declared_md5

    def fulltext(self, record, declared_md5):
        journal = CROSSREF_PDF_JOURNALS.get(record["provider"])
        required_host = NIST_PDF_HOST if record["provider"] == "nist" else journal[2] if journal else None
        raw = self.fetch(record["download_url"], required_host=required_host)
        if declared_md5 and md5(raw, usedforsecurity=False).hexdigest() != declared_md5:
            raise ValueError("Published PMC MD5 does not match downloaded bytes")
        return raw


def _publisher_pdf(url, host):
    target = urlsplit(url)
    return (target.scheme == "https" and target.netloc.lower() in {host, host + ":443"}
            and target.path.endswith(".pdf"))


def unpaywall_locations(identifier, contact):
    """Resolve DOI locations through Unpaywall using the caller's contact address."""
    import httpx
    import json

    from .knowledge import _identify

    provider, doi = _identify(identifier)
    if provider != "crossref":
        raise ValueError("Unpaywall lookup requires a DOI")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", contact):
        raise ValueError("Unpaywall requires a valid caller-supplied contact email")
    with httpx.Client(timeout=15) as client:
        source = PublicSources(client)
        payload = json.loads(source.fetch("https://api.unpaywall.org/v2/" + quote(doi, safe="/"),
                                          params={"email": contact}))
    fields = ("host_type", "license", "version", "url_for_pdf", "url_for_landing_page", "evidence")
    return {"doi": doi, "is_oa": payload.get("is_oa"), "oa_status": payload.get("oa_status"),
            "locations": [{key: row.get(key) for key in fields} for row in payload.get("oa_locations", [])]}
