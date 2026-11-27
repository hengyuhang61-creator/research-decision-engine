"""Compile and check complete scientific manuscripts with editable Typst source."""

import csv
import json
import math
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

from . import paper_figure
from .io import inventory, read, write
from .registry import executable


_TEMPLATE = '''
#let d = json("document.json")
#let ink = rgb("#172e42")
#let accent = rgb("#145c6c")
#set document(title: d.title, author: "Research Decision Engine")
#set page(paper: "a4", margin: (x: 19mm, y: 16mm),
  footer: align(right)[#text(size: 8pt, fill: accent)[RDE  ·  #d.family  /  #context counter(page).display()]])
#set text(font: "Libertinus Serif", size: d.layout.text_pt * 1pt, fill: ink)
#set par(justify: true, leading: 0.66em)
#show heading.where(level: 1): set text(size: 12pt, fill: accent)
#show figure.caption: set text(size: 8.5pt, fill: ink)
#text(size: 9pt, weight: "bold", fill: accent)[RDE EXPERIMENTS  /  #upper(d.family)]
#v(2mm)
#text(size: 25pt, weight: "bold", fill: ink, hyphenate: false)[#d.title]
#linebreak()
#text(size: 11pt, fill: accent)[#d.subtitle]
#v(5mm)
#line(length: 100%, stroke: 0.8pt + accent)
#v(3mm)
#text(weight: "bold")[Abstract]
#par(d.abstract)
#v(3mm)

#let heading_text(heading_value, paragraphs) = [
  #heading(level: 1, heading_value)
  #for p in paragraphs { par(p) }
]
#let column_count = d.layout.columns
#columns(column_count, gutter: 11mm)[
  #heading_text("Introduction", d.introduction)
  #heading_text("Methods", d.methods)
  #for expression in d.equations {
    math.equation(block: true, numbering: "(1)", eval(expression, mode: "math"))
  }
  #heading_text("Results", d.results)
  #figure(
    image("figure.svg", width: d.figure.width_mm * 1mm),
    caption: [#d.figure.caption],
  )
  #table(
    columns: (1.35fr, ..d.table.columns.map(column => 1fr)),
    inset: (x: 4pt, y: 4pt),
    stroke: (bottom: 0.5pt + rgb("#dce6eb")),
    table.header([*Configuration*], ..d.table.columns.map(column => text(weight: "bold", column.label))),
    ..d.table.rows.map(row => (row.at(0), ..row.slice(1))).flatten(),
  )
  #heading_text("Discussion", d.discussion)
  #heading_text("Conclusion", d.conclusion)
  #heading_text("Data and code availability", d.reproducibility)
  #heading(level: 1, "References")
  #for reference in d.references {
    block(inset: (bottom: 3pt), [#link(reference.url)[#reference.label]])
  }
]
'''

_SECTIONS = ("introduction", "methods", "results", "discussion", "conclusion", "reproducibility")
_MATH_SYMBOLS = re.compile(r"[a-zA-Z0-9 _^=+\-*/().,|<>!\t]{1,260}\Z")
_MATH_CALLS = frozenset({"sqrt", "exp", "hat", "sum", "abs", "norm", "frac"})
_MATH_FORBIDDEN = re.compile(r"(?<![\w-])(eval|read|csv|json|image|include|import|plugin|sys|repr|panic)\b")


def _science_hash(data):
    # Measurements and their study identifiers are held fixed in style-only comparisons.
    return sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                              allow_nan=False).encode("utf-8")).hexdigest()


def _check_document(d):
    for key in ("family", "title", "subtitle", "abstract", "featured"):
        if not isinstance(d[key], str) or not d[key].strip():
            raise ValueError(f"Expected nonempty document field {key}")
    for key in _SECTIONS:
        if not d[key] or not all(isinstance(v, str) and v.strip() for v in d[key]):
            raise ValueError(f"Missing paragraphs in section {key}")
    for item in d["references"]:
        if not item["url"].startswith("https://") or not item["label"].strip():
            raise ValueError("Expected named HTTPS references")
    if not d["references"] or not d["equations"]:
        raise ValueError("A manuscript needs sources and editable equations")
    for formula in d["equations"]:
        if (not _MATH_SYMBOLS.fullmatch(formula) or _MATH_FORBIDDEN.search(formula)
                or set(re.findall(r"\b([a-zA-Z][a-zA-Z0-9]+)\(", formula)) - _MATH_CALLS):
            raise ValueError("Equation must use the supported Typst mathematical notation")
    rows = d["science"]["rows"]
    if len(rows) < 2 or len({row["label"] for row in rows}) != len(rows):
        raise ValueError("Expected at least two uniquely labeled observations")
    if sum(row["label"] == d["featured"] for row in rows) != 1:
        raise ValueError("Featured configuration is missing from observed results")
    dig = d["layout"]["digits"]
    if d["layout"]["columns"] not in (1, 2) or type(dig) is not int or not 2 <= dig <= 10:
        raise ValueError("Use one or two columns and two to ten significant digits")
    if not 8 <= d["layout"]["text_pt"] <= 13:
        raise ValueError("Use 8–13 point manuscript text")
    figure = d["figure"]
    max_width = 172 if d["layout"]["columns"] == 1 else 80
    if not 50 <= figure["width_mm"] <= max_width or not 35 <= figure["height_mm"] <= 120:
        raise ValueError("Figure dimensions are outside the supported page area")
    if not 6 <= figure["font_pt"] <= 14 or not 0.5 <= figure["line_pt"] <= 3:
        raise ValueError("Figure font or stroke is outside printable range")
    for axis in ("x_scale", "y_scale"):
        if figure[axis] not in ("linear", "log"):
            raise ValueError("Figure scales must be linear or log")
    if not figure["series"] or not d["table"]["columns"]:
        raise ValueError("Expected figure series and comparison-table columns")
    for key in {figure["x"], *(col["key"] for col in figure["series"]),
                *(col["key"] for col in d["table"]["columns"])}:
        for row in rows:
            if type(row[key]) not in (int, float):
                raise ValueError(f"Expected numeric observations for {key}")
            scale = figure["x_scale"] if key == figure["x"] else figure["y_scale"]
            if scale == "log" and (key == figure["x"] or key in {col["key"] for col in figure["series"]}) and row[key] <= 0:
                raise ValueError(f"Log scale requires positive observations for {key}")


def _output_check(root, document):
    from pypdf import PdfReader

    with (root / "results.csv").open(encoding="utf-8", newline="") as stream:
        observed = list(csv.DictReader(stream))
    expected = [{key: str(value) for key, value in row.items()} for row in document["science"]["rows"]]
    if observed != expected:
        raise ValueError("Results CSV differs from the frozen observations")
    pdf = PdfReader(root / "paper.pdf")
    pages = [page.extract_text() for page in pdf.pages]
    if not pages or any(len(page.split()) < 105 for page in pages):
        raise ValueError("Expected substantive PDF content on all pages")
    full_text = " ".join(" ".join(pages).split())
    for term in ("Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion",
                 "Data and code availability", "References", *[row["label"] for row in observed]):
        if term not in full_text:
            raise ValueError(f"Rendered PDF missing required text: {term}")
    for row in document["table"]["rows"]:
        for item in row[1:]:
            if item not in full_text:
                raise ValueError(f"Rendered table missing expected numerical value: {item}")
    svg = ElementTree.parse(root / "figure.svg").getroot()
    svg_text = "".join(svg.itertext())
    for dimension in ("width", "height"):
        device = svg.get(dimension, "")
        nominal = document["figure"][f"{dimension}_mm"] * 72 / 25.4
        if not device.endswith("pt") or not math.isclose(float(device[:-2]), nominal, abs_tol=0.01):
            raise ValueError(f"Rendered SVG {dimension} does not match the figure profile")
    for axis in ("x_label", "y_label"):
        if document["figure"][axis] not in svg_text:
            raise ValueError(f"Rendered SVG missing expected axis label: {axis}")
    return {"pdf_pages": len(pdf.pages), "pdf_text_words": len(full_text.split()),
            "svg_size": [svg.get("width"), svg.get("height")], "observations": len(observed)}


def render_paper(manuscript, output, *, typst=None):
    """Render a typed manuscript. Observations must come from verified scientific artifacts."""
    from . import paper_figure

    _check_document(manuscript)
    if not (typst := typst or executable("typst")):
        raise ValueError("Typst is required. Set RDE_TYPST or put typst on PATH.")
    root = Path(output).resolve()
    root.mkdir(parents=True, exist_ok=False)
    d = manuscript | {"table": manuscript["table"].copy()}
    rows = d["science"]["rows"]
    d["table"]["rows"] = [
        [row["label"], *(format(row[column["key"]], f".{d['layout']['digits']}g")
                         for column in d["table"]["columns"])]
        for row in rows
    ]
    write(root / "document.json", d)
    with (root / "results.csv").open("w", encoding="utf-8", newline="") as stream:
        keys = list(rows[0])
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    (root / "paper.typ").write_text(_TEMPLATE.lstrip(), encoding="utf-8")
    shutil.copyfile(paper_figure.__file__, root / "figure.py")
    paper_figure.draw(root)
    completed = subprocess.run([str(typst), "compile", "--root", str(root),
                                str(root / "paper.typ"), str(root / "paper.pdf")],
                               capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    if completed.returncode:
        raise ValueError(f"Typst compilation failed: {completed.stderr}")
    typst_version = subprocess.check_output([str(typst), "--version"], encoding="utf-8", timeout=10).strip()
    receipt = {"schema_version": 1, "files": inventory(root),
               "science_sha256": _science_hash(d["science"]), "publication_profile": d["layout"],
               "figure_profile": d["figure"], "software": typst_version,
               "observed": _output_check(root, d)}
    write(root / "manifest.json", receipt)
    return receipt


def verify_paper(output):
    """Reopen the PDF/VG outputs and verify the entire manuscript file inventory."""
    root = Path(output).resolve(strict=True)
    receipt = read(root / "manifest.json")
    if receipt["schema_version"] != 1 or inventory(root, excluded=("manifest.json",)) != receipt["files"]:
        raise ValueError("Paper inventory differs from its manifest")
    d = read(root / "document.json")
    if _science_hash(d["science"]) != receipt["science_sha256"] or _output_check(root, d) != receipt["observed"]:
        raise ValueError("Reopened paper differs from its receipt")
    return receipt
