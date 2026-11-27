"""Source-located physical observations from published journal PDFs."""

from collections import Counter
from pathlib import Path
from statistics import median
import re
from urllib.parse import urlsplit

from .figure_atlas import inspect_pdf_region
from .io import digest, read, valid_id


_PRACTICE = Path(__file__).with_name("publication_data") / "venue-practice.json"
_TO_MM = 25.4 / 72
_DOI = re.compile(r"10\.\d{4,9}/[^\s<>]+", re.IGNORECASE)


def venue_practice(profile_id=None):
    """Return a newly parsed, bundled observation catalog or its requested profile."""
    catalog = read(_PRACTICE)
    return catalog if profile_id is None else catalog["profiles"].get(valid_id(profile_id))


def _body_lines(page):
    import pymupdf

    bounds = page.rect
    candidates = []
    flags = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
    for block in page.get_text("dict", flags=flags)["blocks"]:
        for line in block.get("lines", []):
            if abs(line["dir"][1]) > 0.01:
                continue
            x0, y0, x1, y1 = line["bbox"]
            if y0 < 0.10 * bounds.height or y1 > 0.92 * bounds.height:
                continue
            spans = line["spans"]
            letters = sum(sum(character.isalpha() for character in span["text"]) for span in spans)
            if letters >= 30 and x1 - x0 >= 0.20 * bounds.width:
                candidates.append((line["bbox"], spans))
    return candidates


def _layout(page, page_number):
    candidates = _body_lines(page)
    scores = Counter()
    for _, spans in candidates:
        for span in spans:
            scores[(span["font"], round(span["size"], 2))] += sum(c.isalpha() for c in span["text"])
    main_font = scores.most_common(1)[0][0] if scores else None
    body = [bounds for bounds, spans in candidates
            if any((span["font"], round(span["size"], 2)) == main_font for span in spans)]
    split_at = page.rect.width / 2
    half_gutter = 0.012 * page.rect.width
    left_only = sum(x1 <= split_at + half_gutter for _, _, x1, _ in body)
    right_only = sum(x0 >= split_at - half_gutter for x0, _, _, _ in body)
    crossing = sum(x0 < split_at - half_gutter and x1 > split_at + half_gutter for x0, _, x1, _ in body)
    if min(left_only, right_only) >= 6 and crossing <= 0.15 * len(body):
        columns = 2
    elif crossing >= 8 and crossing >= 0.55 * len(body):
        columns = 1
    else:
        columns = None
    body_bounds = [
        min(rect[0] for rect in body), min(rect[1] for rect in body),
        max(rect[2] for rect in body), max(rect[3] for rect in body),
    ] if body else None
    return {
        "locator": {"pdf_page": page_number, "coordinate_origin": "top-left PDF point",
                    "body_bounds_pt": [round(value, 3) for value in body_bounds] if body_bounds else None},
        "page_width_mm": round(page.rect.width * _TO_MM, 3),
        "page_height_mm": round(page.rect.height * _TO_MM, 3),
        "body_font": {"name": main_font[0], "size_pt": main_font[1]} if main_font else None,
        "column_proxy": {"estimate": columns, "retained_body_lines": len(body),
                         "left_only": left_only, "right_only": right_only, "crossing_center": crossing},
    }


def measure_venue_pdf(path, source, *, pages, figure_regions=()):
    """Measure specified body pages and independently locate any supplied figure regions."""
    try:
        import pymupdf
    except ImportError as exc:
        raise ValueError("Install PyMuPDF to measure published PDF layout") from exc
    if not isinstance(source, dict) or source.get("version") != "version-of-record":
        raise ValueError("An explicitly inspected version-of-record source is required")
    for field in ("title", "venue", "discipline", "version_evidence"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            raise ValueError(f"Missing source property: {field}")
    if not isinstance(source.get("doi"), str) or not _DOI.fullmatch(source["doi"]):
        raise ValueError("Supply the canonical source DOI")
    valid_id(source["profile_id"])
    for key in ("article_url", "pdf_url"):
        parsed = urlsplit(source[key])
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError(f"Expected a public HTTPS {key}")
    path = Path(path)
    identity = digest(path)
    if source.get("sha256", identity) != identity:
        raise ValueError("Version-of-record PDF differs from its expected SHA-256")
    with pymupdf.open(path) as document:
        if not document.is_pdf or document.needs_pass:
            raise ValueError("Expected a readable published PDF")
        if (not isinstance(pages, (list, tuple)) or not pages or
                any(type(page) is not int or not 1 <= page <= len(document) for page in pages)
                or len(set(pages)) != len(pages)):
            raise ValueError("Supply distinct one-based PDF body page numbers")
        layouts = []
        for number in pages:
            page = document[number - 1]
            if page.rotation:
                raise ValueError("Select unrotated body pages for layout observation")
            layouts.append(_layout(page, number))
        lines = re.sub(r"\s+", "", document[0].get_text().casefold())
        marker = source["doi"].casefold() in lines
        if not marker:
            raise ValueError("First-page text does not confirm the claimed source DOI")
        size = len(document)
    figures = []
    for region in figure_regions:
        measured = inspect_pdf_region(path, page=region["page"], bounds_pt=region["bounds_pt"])
        figures.append({"locator": {"pdf_page": measured["page"], "label": region["label"],
                                    "bounds_pt": measured["bounds_pt"],
                                    "coordinate_origin": "top-left PDF point"},
                        "width_mm": round(measured["width_mm"], 3),
                        "height_mm": round(measured["height_mm"], 3), "fonts": measured["fonts"],
                        "font_sizes_pt": measured["font_sizes_pt"], "vector_paths": measured["vector_paths"],
                        "stroke_widths_pt": measured["stroke_widths_pt"],
                        "raster_placements": measured["raster_placements"]})
    return {
        "source": {key: source[key] for key in ("doi", "title", "venue", "profile_id", "discipline",
                                                "article_url", "pdf_url", "version", "version_evidence")}
        | {"sha256": identity, "doi_confirmed_on_first_pdf_page": marker},
        "pdf_pages": size, "body_pages": layouts, "figure_regions": figures,
        "measurement_backend": {"name": "PyMuPDF", "version": pymupdf.VersionBind},
    }


def compile_venue_practice(records):
    """Group source measurements while retaining individual observations and missingness."""
    by_venue = {}
    identifiers = set()
    for record in records:
        source = record["source"]
        if source["doi"].lower() in identifiers:
            raise ValueError("A source DOI can appear only once in a practice catalog")
        identifiers.add(source["doi"].lower())
        by_venue.setdefault(source["profile_id"], []).append(record)
    aggregates = {}
    for profile, articles in sorted(by_venue.items()):
        body_pages = [page for article in articles for page in article["body_pages"]]
        figures = [figure for article in articles for figure in article["figure_regions"]]
        widths = [figure["width_mm"] for figure in figures]
        fonts = [page["body_font"]["size_pt"] for page in body_pages if page["body_font"]]
        columns = Counter(str(page["column_proxy"]["estimate"] or "unresolved") for page in body_pages)
        aggregates[profile] = {
            "status": "bounded-measurement", "papers": len(articles), "body_pages": len(body_pages),
            "disciplines": sorted({article["source"]["discipline"] for article in articles}),
            "column_proxy": dict(sorted(columns.items())),
            "body_font_median_pt": median(fonts) if fonts else None,
            "body_font_range_pt": [min(fonts), max(fonts)] if fonts else None,
            "figure_regions": len(figures), "measured_width_mm": widths,
            "median_width_mm": median(widths) if widths else None,
            "articles": sorted(articles, key=lambda item: item["source"]["doi"]),
            "scope": "Purposively selected published PDF body pages and figure regions. Page columns and dominant font are geometric proxies, separate from author requirements and output defaults.",
        }
    return {
        "schema_version": 1, "scope": "Descriptive layout measurements from manually verified public full-text sources.",
        "papers": len(identifiers), "venues": len(aggregates),
        "method": {
            "page": "Physical PDF crop dimensions in points converted to millimeters.",
            "body": "Horizontal lines with at least 30 letters and 20% page-width span, between 10% and 92% of page height. Dominant exact font and size weighted by letters.",
            "columns": "Conservative left/right counts and center-spanning body lines; unresolved cases remain null.",
            "figure": "Manually located region with PDF page and top-left point bounding box. Only contained vector paths and clipped text are counted.",
        },
        "profiles": aggregates,
    }
