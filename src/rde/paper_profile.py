"""Evidence-located descriptive features for complete JATS articles and text PDFs."""

from collections import Counter
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from .io import digest


VERSION = "1.0"
PARSER_VERSION = "1.1"
UNKNOWN = "UNKNOWN"
WORD = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", re.UNICODE)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"(])")
ARTICLE_TAGS = {"article", "book-part"}
ASSET_TAGS = {"fig", "table-wrap", "disp-formula", "inline-formula", "ref-list", "supplementary-material"}
PARAGRAPH_TAGS = {"p", "statement"}
CAPTION = re.compile(r"^((?i:fig(?:ure)?\.?|table))\s+([Ss]?\d+[a-z]?)\s*[:.–—]?\s+([A-Z].{5,})$")
EQUATION = re.compile(r"(.{2,}?[=≤≥∑∫].*?)\s*\(([1-9]\d{0,2}[a-z]?)\)\s*$")
MAX_BYTES = 40 * 1024 * 1024
HEADING_NUMBER = re.compile(r"^(?:[IVX]+[. )]|\d+(?:\.\d+)*[a-z]?(?:[.)]|\s))\s*")
SECTION_KINDS = {
    "abstract": "abstract", "intro": "introduction", "introduction": "introduction",
    "background": "introduction", "theory": "theory", "formulation": "theory",
    "theoretical framework": "theory",
    "methods": "methods", "method": "methods", "materials": "methods",
    "methodology": "methods", "implementation": "methods", "experiment": "experiments",
    "experiments": "experiments", "experimental": "experiments",
    "materials and methods": "methods", "patients and methods": "methods",
    "experimental design": "methods", "study design": "methods",
    "result": "results", "results": "results", "discussion": "discussion",
    "test cases and results": "results", "results and discussion": "results-discussion",
    "discussion and conclusions": "discussion-conclusions",
    "conclusions": "conclusion", "conclusion": "conclusion",
    "limitations": "limitations", "appendix": "appendix",
    "reference": "references", "references": "references", "bibliography": "references",
}
LANGUAGE_SIGNALS = {
    "first_person_rate": r"\b(?:we|our|ours|us|I|my|mine)\b",
    "hedge_marker_rate": r"\b(?:may|might|could|possibly|appears? to|suggests? that|likely)\b",
    "emphasis_marker_rate": r"\b(?:clearly|indeed|demonstrates? that|strongly|undoubtedly)\b",
    "contrast_marker_rate": r"\b(?:however|nevertheless|whereas|in contrast|although)\b",
    "passive_form_marker_rate": r"\b(?:is|are|was|were|be|been|being)\s+(?:\w+\s+)?\w+(?:ed|en)\b",
    "subordination_marker_rate": r"\b(?:although|because|whereas|unless|which|whether)\b",
    "figure_reference_rate": r"\b(?:fig(?:ure)?s?\.?|tables?)\s+[A-Z]?\d",
    "equation_reference_rate": r"\b(?:eq(?:uation)?s?\.?)\s+\(?[A-Z]?\d",
}
METHOD_SIGNALS = {
    "objective_statement": r"\b(?:we (?:aim|seek|investigate|examine)|our (?:aim|goal)|objective (?:of|was|is))\b",
    "hypothesis_statement": r"\b(?:null hypothesis|a priori hypothesis|we hypothesi[sz]e|test(?:ed|ing)? the hypothesis)\b",
    "control_condition": r"\b(?:control group|control condition|positive control|negative control|control variables?)\b",
    "randomization": r"\b(?:randomi[sz](?:ed|ation)|random allocation)\b",
    "discretization": r"\b(?:finite (?:element|volume|difference)s?|mesh refinement|grid convergence|time.step(?:s|ping)?|discreti[sz]ation)\b",
    "convergence_reporting": r"\b(?:convergence criterion|convergence criteria|residual tolerance|grid convergence|mesh independence)\b",
    "conservation_reporting": r"\b(?:mass balance|conservation error|energy balance|momentum balance)\b",
    "measurement_error": r"\b(?:measurement uncertaint(?:y|ies)|instrument accuracy|measurement error)\b",
    "validation_reporting": r"\b(?:validated against|validation set|external validation|verification and validation|validation data)\b",
    "uncertainty_reporting": r"\b(?:confidence interval|credible interval|standard deviation|uncertainty quantification|standard error)\b",
    "repetition_reporting": r"\b(?:independent replicates?|repeated measurements?|replication experiments?|technical replicates?)\b",
    "limitations_reporting": r"\b(?:this study has (?:several |some )?limitations|limitat(?:ion|ions) of|cannot exclude|remains uncertain)\b",
    "negative_result_reporting": r"\b(?:failed to converge|did not improve|no significant difference|null result)\b",
    "data_access_statement": r"\b(?:data availability|data are available|dataset is available|data were deposited)\b",
    "code_access_statement": r"\b(?:code availability|source code is available|code is available|code and data are available)\b",
}
NUMERIC_SIGNALS = {
    "sample_size": (r"\b(?:sample size (?:of|was|is)|n\s*=)\s*([1-9][0-9,]{0,10})(?![\d.,])", "items"),
    "mesh_size": (r"\b([1-9][0-9,]{0,10})\s+(?:grid cells|mesh cells|finite elements|mesh nodes|grid points)\b", "items"),
    "replicate_count": (r"\b([1-9][0-9,]{0,10})\s+(?:independent|technical|biological)\s+replicates?\b", "items"),
    "time_step_seconds": (r"\b(?:time step (?:of|was|is)|time step\s*=|Δt\s*=)\s*(\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+s(?:econds?)?\b", "s"),
    "significance_level": (r"\b(?:significance level (?:of|was|is)|significance level\s*=)\s*(0\.\d+)", "proportion"),
}
SOFTWARE = re.compile(r"\b(?:ANSYS Fluent|OpenFOAM|ParaView|COMSOL|Abaqus|MATLAB|Simulink|Matplotlib|SciPy|Python|GROMACS|Stata|SPSS|TensorFlow|PyTorch|SU2|ggplot2)\b", re.I)
FIGURE_TYPES = {
    "contour": r"\bcontour(?:s| plot| map)?\b", "streamline": r"\bstreamlines?\b",
    "vector field": r"\bvector field\b", "scatter": r"\bscatter(?:plot| plot)\b",
    "bar": r"\bbar (?:chart|plot|graph)\b", "line": r"\b(?:line (?:chart|plot|graph)|time series plot)\b",
    "distribution": r"\b(?:histogram|boxplot|box plot|violin plot|density plot)\b",
    "flow diagram": r"\b(?:flow ?chart|flow diagram|block diagram|workflow diagram)\b",
    "apparatus": r"\b(?:experimental setup|experimental apparatus|test rig)\b",
    "geometry": r"\b(?:computational domain|CAD model|engineering drawing)\b",
    "finite element field": r"\b(?:displacement field|stress contour|strain field)\b",
}


def _clean(text):
    return " ".join(text.split())


def _name(node):
    return node.tag.rsplit("}", 1)[-1]


def _text(node):
    return _clean("".join(node.itertext())) if node is not None else ""


def _body_text(node):
    parts = [node.text or ""]
    for child in node:
        tag = _name(child)
        if tag not in ASSET_TAGS and tag != "xref":
            parts.append(_body_text(child))
        else:
            parts.append(" ")
        parts.append(child.tail or "")
    return "".join(parts)


def _heading(heading):
    return HEADING_NUMBER.sub("", heading).casefold().strip(" :.")


def _kind(heading, tag="", fallback="other"):
    label = _heading(heading)
    for known in (label, tag.casefold(), " ".join(label.split()[:2]), label.split(" ", 1)[0]):
        if known in SECTION_KINDS:
            return SECTION_KINDS[known]
    return fallback if fallback != "body" else "other"


def _interior_text(root, *, paragraph_xrefs=None):
    """Return paragraph observations with stable source locators."""
    sections = []

    def add(section, trail, heading, kind):
        paragraphs = []
        xrefs = Counter()

        def visit(node, locator):
            for index, child in enumerate(node, 1):
                tag = _name(child)
                child_locator = f"{locator}/{tag}[{index}]"
                if tag == "sec":
                    title = _text(child.find("title"))
                    child_kind = "abstract" if kind == "abstract" else _kind(title, child.get("sec-type", ""), kind)
                    add(child, child_locator, title, child_kind)
                elif tag in PARAGRAPH_TAGS:
                    text = _clean(_body_text(child))
                    if text:
                        paragraphs.append((child_locator, text))
                    refs = Counter(item.get("ref-type", UNKNOWN) for item in child.iter("xref"))
                    xrefs.update(refs)
                    if paragraph_xrefs is not None and refs:
                        paragraph_xrefs[child_locator] = dict(refs)
                elif tag not in ASSET_TAGS | {"label", "title", "graphic", "app-group"}:
                    visit(child, child_locator)

        visit(section, trail)
        if paragraphs:
            sections.append((kind, heading, trail, paragraphs, xrefs))

    abstract = root.find("./front/article-meta/abstract")
    if abstract is not None:
        add(abstract, "/article/front/article-meta/abstract", "Abstract", "abstract")
    add(root.find("body"), "/article/body", "Body", "body")
    for index, appendix in enumerate(root.findall("./back/app-group/app"), 1):
        add(appendix, f"/article/back/app-group/app[{index}]", _text(appendix.find("title")), "appendix")
    return sections


def _layout_unknown():
    return dict.fromkeys(("width_pt", "height_pt", "aspect_ratio", "font", "font_size_pt",
                          "line_width_pt", "palette", "axes", "ticks", "legend", "units",
                          "error_bars", "colorbar", "vector_structure", "software"), UNKNOWN)


def _figure(label, caption, location, references):
    types = [kind for kind, pattern in FIGURE_TYPES.items() if re.search(pattern, caption, re.I)]
    return {"label": label or UNKNOWN, "caption": caption or UNKNOWN, "locator": location,
            "type_hints": types, "type_evidence": "caption marker" if types else UNKNOWN,
            "media_references": references, "specification": _layout_unknown()}


def _formula(node, kind, location):
    math = next((item for item in node.iter() if _name(item) == "math"), None)
    tex = next((item for item in node.iter() if _name(item) == "tex-math"), None)
    tokens = [] if math is None else sorted({_text(item) for item in math.iter() if _name(item) == "mi" and _text(item)})
    return {
        "kind": kind, "locator": location, "label": _text(node.find("label")) or UNKNOWN,
        "mathml": ET.tostring(math, encoding="unicode") if math is not None else UNKNOWN,
        "latex": _text(tex) or UNKNOWN, "symbols": tokens or UNKNOWN,
        "mathml_nodes": sum(1 for _ in math.iter()) if math is not None else UNKNOWN,
        "derivation_completeness": UNKNOWN, "proof_validity": UNKNOWN, "model_applicability": UNKNOWN,
    }


def _jats(path, *, paragraph_xrefs=None):
    raw = path.read_bytes()
    # JATS routinely declares a public DTD. Its URL is never loaded by ElementTree.
    # Reject local/custom entity and internal subset declarations before parsing.
    if b"\x00" in raw or re.search(rb"<!ENTITY\b|<!DOCTYPE[^>]*\[", raw, re.I):
        raise ValueError("JATS custom entities, internal subsets and UTF-16 are unsupported")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError(f"Invalid JATS XML: {error}") from error
    for node in root.iter():
        # Retain MathML namespace while normalizing optional JATS namespaces.
        if node.tag.startswith("{") and "MathML}" not in node.tag:
            node.tag = _name(node)
    if _name(root) == "pmc-articleset" and len(root) == 1:
        root = root[0]
    if _name(root) not in ARTICLE_TAGS or root.find("body") is None:
        raise ValueError("A single JATS article with a body is required")
    sections = _interior_text(root, paragraph_xrefs=paragraph_xrefs)
    body_words = sum(len(WORD.findall(text)) for kind, _, _, items, _ in sections
                     if kind != "abstract" for _, text in items)
    if body_words < 100:
        raise ValueError("JATS article body has fewer than 100 lexical words")
    figures, tables, formulas = [], [], []
    for part in root:
        if _name(part) not in {"body", "back"}:
            continue
        for index, node in enumerate(part.iter(), 1):
            tag = _name(node)
            location = f"/article/{_name(part)}/descendant-or-self::*[{index}]"
            if tag == "fig":
                media = [child.get("{http://www.w3.org/1999/xlink}href") for child in node.iter("graphic")]
                figures.append(_figure(_text(node.find("label")), _text(node.find("caption")), location,
                                       [value for value in media if value]))
            elif tag == "table-wrap":
                body_rows = node.findall(".//tbody/tr") or node.findall(".//tr")
                headers = node.findall(".//th")
                tables.append({"label": _text(node.find("label")) or UNKNOWN,
                               "caption": _text(node.find("caption")) or UNKNOWN,
                               "locator": location, "rows": len(body_rows) if body_rows else UNKNOWN,
                               "headers": [_text(header) for header in headers] or UNKNOWN})
            elif tag in {"disp-formula", "inline-formula"}:
                formulas.append(_formula(node, "display" if tag == "disp-formula" else "inline", location))
    front = root.find("./front/article-meta")
    keyword_nodes = front.findall(".//kwd-group/kwd") if front is not None else []
    doi = front.findtext("./article-id[@pub-id-type='doi']") if front is not None else None
    publication_year = front.findtext("./pub-date/year") if front is not None else None
    authors = [] if front is None else [
        _clean(" ".join(value for value in (item.findtext("given-names"), item.findtext("surname")) if value))
        for item in front.findall("./contrib-group/contrib[@contrib-type='author']/name")
    ]
    license_node = front.find("./permissions/license") if front is not None else None
    journal = root.find("./front/journal-meta")
    paper_updates = {
        "venue": _text(journal.find(".//journal-title")) if journal is not None else None,
        "publisher": _text(journal.find("./publisher/publisher-name")) if journal is not None else None,
        "language": root.get("{http://www.w3.org/XML/1998/namespace}lang"),
        "type": root.get("article-type"), "doi": doi,
        "title": _text(front.find("./title-group/article-title")) if front is not None else None,
        "year": int(publication_year) if publication_year and publication_year.isdecimal() else None,
        "authors": [author for author in authors if author],
        "license": license_node.get("{http://www.w3.org/1999/xlink}href") if license_node is not None else None,
        "keywords": [_text(node) for node in keyword_nodes],
    }
    extras = {
        "references_count": len(root.findall("./back/ref-list//ref")),
        "supplementary_count": len(root.findall(".//supplementary-material")),
    }
    return sections, figures, tables, formulas, paper_updates, extras


def _pdf(pages, *, allow_software_note=False):
    sections, figures, tables, formulas, boxes = [], {}, {}, {}, []
    headings = set()
    heading, kind = "PDF text", "body"
    paragraph_items, first_locator = [], "page:1"
    for page_index, page in enumerate(pages, 1):
        boxes.append([float(page.cropbox.width), float(page.cropbox.height)])
        for line_index, raw in enumerate((page.extract_text() or "").splitlines(), 1):
            line = _clean(raw)
            if not line:
                continue
            location = f"page:{page_index}/text-line:{line_index}"
            possible_title = _heading(line)
            if allow_software_note and possible_title in {"summary", "statement of need", "references"}:
                headings.add(possible_title)
            if possible_title in SECTION_KINDS:
                if paragraph_items:
                    sections.append((kind, heading, first_locator, paragraph_items, Counter()))
                    paragraph_items = []
                kind, heading, first_locator = SECTION_KINDS[possible_title], line, location
                continue
            caption = CAPTION.fullmatch(line)
            if caption:
                tag, label, text = caption.groups()
                if tag.casefold().startswith("fig"):
                    figures.setdefault(label.casefold(), _figure(label, text, location, []))
                else:
                    tables.setdefault(label.casefold(), {"label": label, "caption": text, "locator": location,
                                                        "rows": UNKNOWN, "headers": UNKNOWN})
            formula = EQUATION.search(line)
            if formula and kind != "references":
                text, label = formula.groups()
                formulas.setdefault(label, {"kind": "numbered_pdf_candidate", "locator": location, "label": label,
                                            "text_candidate": text, "mathml": UNKNOWN, "latex": UNKNOWN,
                                            "symbols": UNKNOWN, "mathml_nodes": UNKNOWN,
                                            "derivation_completeness": UNKNOWN, "proof_validity": UNKNOWN,
                                            "model_applicability": UNKNOWN})
            if kind != "references" and not caption:
                paragraph_items.append((location, line))
    if paragraph_items:
        sections.append((kind, heading, first_locator, paragraph_items, Counter()))
    meaningful = sum(len(WORD.findall(text)) for key, _, _, items, _ in sections
                     if key in {"introduction", "methods", "experiments", "results", "discussion", "theory", "conclusion"}
                     for _, text in items)
    body_words = sum(len(WORD.findall(text)) for key, _, _, items, _ in sections
                     if key not in {"abstract", "references"} for _, text in items)
    is_software_note = len(boxes) >= 2 and len(headings) == 3 and body_words >= 350
    if not is_software_note and (body_words < 350 or (meaningful < 100 and body_words < 750)):
        raise ValueError("PDF text coverage is insufficient to distinguish full article from an abstract or scan")
    return sections, list(figures.values()), list(tables.values()), list(formulas.values()), {}, {
        "page_count": len(boxes), "page_sizes_pt": dict(Counter(f"{width:g}×{height:g}" for width, height in boxes)),
    }


def _observation(value, unit, method, location, paper, *, proxy=False):
    status = UNKNOWN if value == UNKNOWN else "PROXY" if proxy else "OBSERVED"
    return {"value": value, "unit": unit, "method": method, "evidence": location,
            "discipline": paper["discipline"], "confidence": UNKNOWN if status == UNKNOWN else "unvalidated" if proxy else "direct",
            "status": status, "version": VERSION}


def _language(paragraphs, english, *, structured):
    words_by_paragraph = [len(WORD.findall(text)) for _, text in paragraphs]
    text = " ".join(text for _, text in paragraphs)
    words = sum(words_by_paragraph)
    if english:
        sentence_lengths = [len(WORD.findall(sentence)) for sentence in SENTENCE.split(text)]
        sentence_lengths = [length for length in sentence_lengths if length]
    else:
        sentence_lengths = []
    measures = {
        "word_count": (words, "lexical words", "Unicode token count", not structured),
        "paragraph_count": (len(paragraphs) if structured else UNKNOWN, "paragraphs", "JATS p/statement", False),
        "mean_paragraph_words": (round(words / len(paragraphs), 6) if structured and paragraphs else UNKNOWN,
                                  "words/paragraph", "JATS p/statement and Unicode tokens", False),
        "sentence_count": (len(sentence_lengths) if sentence_lengths else UNKNOWN,
                           "sentences", "English punctuation boundaries", True),
        "mean_sentence_words": (round(words / len(sentence_lengths), 6) if sentence_lengths else UNKNOWN,
                                "words/sentence", "English punctuation boundaries", True),
    }
    for key, pattern in LANGUAGE_SIGNALS.items():
        value = round(len(re.findall(pattern, text, re.I)) * 1000 / words, 6) if words and english else UNKNOWN
        measures[key] = (value, "markers/1000 words", "English lexical cue", True)
    return measures


def _method_observations(sections, english):
    observations, quantities, software = {}, {}, {}
    if not english:
        return observations, quantities, software
    for section_kind, _, _, paragraphs, _ in sections:
        if section_kind in {"abstract", "references", "appendix"}:
            continue
        for location, text in paragraphs:
            for key, pattern in METHOD_SIGNALS.items():
                match = re.search(pattern, text, re.I)
                if match:
                    item = observations.setdefault(key, {"matched_paragraphs_or_lines": 0,
                                                          "examples": [], "status": "PROXY"})
                    item["matched_paragraphs_or_lines"] += 1
                    if len(item["examples"]) < 4:
                        item["examples"].append({"locator": location, "section": section_kind,
                                                 "marker": match.group().casefold()})
            for key, (pattern, unit) in NUMERIC_SIGNALS.items():
                match = re.search(pattern, text, re.I)
                if match:
                    raw = match.group(1).replace(",", "")
                    value = float(raw) if unit in {"s", "proportion"} else int(raw)
                    if value > 0 and value != float("inf") and len(quantities.get(key, [])) < 12:
                        quantities.setdefault(key, []).append({"value": value, "unit": unit, "locator": location,
                                                               "section": section_kind, "status": "PROXY"})
            for match in SOFTWARE.finditer(text):
                software.setdefault(match.group().casefold(), {"name": match.group(), "locator": location,
                                                                "status": "PROXY", "version": UNKNOWN})
    return observations, quantities, software


def _paper(metadata, updates, path, source_format):
    known = ("id", "title", "doi", "year", "discipline", "source", "license", "url", "format",
             "type", "language", "authors", "venue", "identifier", "publisher", "publication_type")
    paper = {key: metadata.get(key) or UNKNOWN for key in known}
    confirmed_doi = updates.get("doi")
    supplied_doi = paper["doi"]
    if confirmed_doi and supplied_doi != UNKNOWN and _doi(supplied_doi) != _doi(confirmed_doi):
        raise ValueError("Supplied DOI conflicts with the DOI in the JATS article")
    for key, value in updates.items():
        if value and paper.get(key, UNKNOWN) == UNKNOWN:
            paper[key] = value
    for key, fallback in {"type": "publication_type", "id": "identifier"}.items():
        if paper[key] == UNKNOWN:
            paper[key] = paper[fallback]
    source_hash = digest(path)
    if metadata.get("sha256") and str(metadata["sha256"]).lower() not in {source_hash, "unknown"}:
        raise ValueError("Supplied SHA-256 does not match the paper bytes")
    paper.update({"format": source_format, "sha256": source_hash})
    if paper["id"] == UNKNOWN:
        paper["id"] = paper["sha256"]
    return paper


def _doi(value):
    return str(value).strip().casefold().removeprefix("https://doi.org/").removeprefix("doi:")


def _read_pdf(path, metadata):
    try:
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError
    except ImportError as error:
        raise ValueError("PDF paper profiles require rde[knowledge] (pypdf)") from error
    try:
        with path.open("rb") as stream:
            is_joss_vor = metadata.get("source") == "joss" and metadata.get("content_version") == "vor"
            return _pdf(PdfReader(stream).pages, allow_software_note=is_joss_vor)
    except PyPdfError as error:
        raise ValueError(f"Invalid or inaccessible PDF: {error}") from error

def parse_document(path, metadata, *, details=True):
    """Extract a local profile. A compact profile retains calibration metrics and provenance."""
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Paper exceeds the 40 MiB parser limit")
    source_format = str(metadata.get("format") or path.suffix).lower().lstrip(".")
    structured = source_format in {"jats", "xml", "nxml", "application/xml", "text/xml", "jats_xml"}
    if not structured and source_format not in {"pdf", "application/pdf"}:
        raise ValueError("Use a JATS XML document or a text PDF")
    if structured:
        sections, figures, tables, formulas, updates, extras = _jats(path)
    else:
        sections, figures, tables, formulas, updates, extras = _read_pdf(path, metadata)
    paper = _paper(metadata, updates, path, "jats" if structured else "pdf")
    english = str(paper["language"]).lower().replace("_", "-").split("-", 1)[0] in {"en", "eng", "english"}
    body = [pair for kind, _, _, paragraphs, _ in sections if kind not in {"abstract", "references"}
            for pair in paragraphs]
    features = {}
    layout = {"single_or_double_column": UNKNOWN, "physical_margins_pt": UNKNOWN,
              "font_family": UNKNOWN, **{key: extras[key] for key in ("page_count", "page_sizes_pt") if key in extras}}
    location = "/article/body; /article/back" if structured else "PDF page/text lines"
    asset_method = "JATS elements" if structured else "PDF caption candidates"
    counts = {
        "figure_count": (len(figures) if structured else UNKNOWN, "figures", asset_method, False),
        "table_count": (len(tables) if structured else UNKNOWN, "tables", asset_method, False),
        "figure_caption_candidates": (len(figures) if not structured else UNKNOWN, "captions", "PDF caption prefix regex", True),
        "table_caption_candidates": (len(tables) if not structured else UNKNOWN, "captions", "PDF caption prefix regex", True),
        "display_formula_count": (sum(item["kind"] == "display" for item in formulas) if structured else UNKNOWN,
                                  "formula elements", "JATS disp-formula", False),
        "inline_formula_count": (sum(item["kind"] == "inline" for item in formulas) if structured else UNKNOWN,
                                 "formula elements", "JATS inline-formula", False),
        "editable_formula_count": (sum(item["latex"] != UNKNOWN or item["mathml"] != UNKNOWN for item in formulas)
                                   if structured else UNKNOWN, "formula elements", "JATS MathML or tex-math present", False),
        "explicit_numbered_formula_candidates": (len(formulas) if not structured else UNKNOWN, "candidates", "PDF number and operator regex", True),
        "references_count": (extras.get("references_count", UNKNOWN), "bibliographic records", "JATS back ref-list", False),
        "supplementary_count": (extras.get("supplementary_count", UNKNOWN), "elements", "JATS supplementary-material", False),
        "page_count": (extras.get("page_count", UNKNOWN), "pages", "PDF page tree", False),
        "proof_validity": (UNKNOWN, "not scored", "Requires mathematical review", False),
        "derivation_completeness": (UNKNOWN, "not scored", "Requires mathematical review", False),
        "plot_line_width_pt": (UNKNOWN, "pt", "Requires measured figure geometry", False),
        "plot_font_size_pt": (UNKNOWN, "pt", "Requires measured figure geometry", False),
        "publication_quality": (UNKNOWN, "not scored", "Descriptive profile", False),
    }
    counts.update(_language(body, english, structured=structured))
    if structured:
        words = counts["word_count"][0]
        formula_count = counts["display_formula_count"][0] + counts["inline_formula_count"][0]
        counts["formula_density"] = (round(formula_count * 1000 / words, 6), "elements/1000 words",
                                     "JATS body and back formula elements per body and appendix lexical words", False)
    else:
        counts["formula_density"] = (UNKNOWN, "elements/1000 words", "Requires structured formula elements", False)
    for key, (value, unit, method, proxy) in counts.items():
        features[key] = _observation(value, unit, method, location, paper, proxy=proxy)

    methods, numeric, software = _method_observations(sections, english)
    for key in METHOD_SIGNALS:
        datum = methods.get(key)
        features[key] = _observation(datum["matched_paragraphs_or_lines"] if datum else UNKNOWN, "text units",
                                     "English cue; non-detection is UNKNOWN", [sample["locator"] for sample in datum["examples"]] if datum else location,
                                     paper, proxy=True)
    for key, (_, unit) in NUMERIC_SIGNALS.items():
        values = {item["value"] for item in numeric.get(key, [])}
        # Multiple mentions can represent separate arms, grids or conditions. There is no paper-level scalar here.
        features[key] = _observation(next(iter(values)) if len(values) == 1 else UNKNOWN, unit,
                                     "Explicit numeric cue; unique reported value only",
                                     [item["locator"] for item in numeric.get(key, [])] or location, paper, proxy=True)

    grouped_sections = {}
    section_data = []
    for kind, heading, trail, paragraphs, xrefs in sections:
        if details:
            summary = {"kind": kind, "heading": heading or UNKNOWN, "locator": trail,
                       "xrefs": dict(xrefs) if structured else UNKNOWN,
                       "paragraph_locators": [locator for locator, _ in paragraphs]}
            summary["features"] = {name: _observation(value, unit, method, trail, paper, proxy=proxy)
                                   for name, (value, unit, method, proxy) in _language(paragraphs, english, structured=structured).items()}
            section_data.append(summary)
        if kind not in {"body", "other", "references"}:
            grouped_sections.setdefault(kind, []).extend(paragraphs)
    # A paper contributes one observation per section role to calibration.
    section_features = {
        kind: {key: _observation(value, unit, method, f"sections:{kind}", paper, proxy=proxy)
               for key, (value, unit, method, proxy) in _language(paragraphs, english, structured=structured).items()}
        for kind, paragraphs in grouped_sections.items()
    }

    profile = {
        "schema_version": VERSION, "paper": paper,
        "parser": {"name": "jats-elementtree" if structured else "pypdf-text", "version": PARSER_VERSION,
                   "full_text_class": "structured-body" if structured else "text-with-coverage-heuristic",
                   "limitations": (["Article XML does not establish typography or the correctness of claims."]
                                   if structured else ["No OCR or verified reading order.", "PDF labels and equations are candidates only."])},
        "sections": section_data, "section_features": section_features, "features": features,
        "formulas": formulas if details else [], "figures": figures if details else [], "tables": tables if details else [],
        "methods": [{"feature": key, **item} for key, item in methods.items()],
        "numeric_reports": numeric, "software_mentions": list(software.values()), "layout": layout,
        "quality": {"full_text": True, "structured_assets": structured, "method_markers": bool(methods),
                    "language_markers_applicable": english, "profile_details": details},
    }
    return profile


def attach_jats(paper, path, *, source_url, sha256=None):
    """Attach byte-identified JATS sections to the existing paper-to-method record."""
    from .knowledge import _section

    url = urlsplit(source_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("JATS provenance needs a public HTTPS citation URL")
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Paper exceeds the 40 MiB parser limit")
    sections, _, _, _, updates, _ = _jats(path)
    source = _paper(paper["paper"] | {"sha256": sha256}, updates, path, "jats")
    attached = [_section(f"jats-{kind}-{index}", " ".join(text for _, text in paragraphs), source_url,
                         f"{title or kind} ({locator})")
                for index, (kind, title, locator, paragraphs, _) in enumerate(sections, 1)]
    previous = [section for section in paper["sections"] if not section["id"].startswith("jats-")]
    full_text = {"status": "available", "format": "jats", "url": source_url,
                 "sha256": source["sha256"], "origin": "caller_supplied",
                 "limitations": ["Citation URL is supplied by the caller. The hash identifies the supplied bytes.",
                                 "Sections contain normalized paragraph text."]}
    return paper | {"sections": previous + attached, "full_text": full_text}
