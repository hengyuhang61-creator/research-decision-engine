"""Journal profiles and reproducible, evidence-bound publication bundles."""

import json
import re
import shutil
import subprocess
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

from .io import inside, inventory, read, valid_id, validate, write
from .registry import executable
from .venue_practice import venue_practice


_DATA = Path(__file__).with_name("publication_data")
_FORMATS = {
    "markdown": ("markdown", "paper.md"), "quarto": ("markdown", "paper.qmd"),
    "latex": ("latex", "paper.tex"), "typst": ("typst", "paper.typ"),
    "docx": ("docx", "paper.docx"), "html": ("html5", "paper.html"),
    "pdf": ("typst", "paper.pdf"),
}
_MATH_COMMANDS = frozenset("""
  alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi
  pi varpi rho varrho sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda
  Xi Pi Sigma Upsilon Phi Psi Omega frac dfrac tfrac sqrt exp log ln sin cos tan sinh cosh tanh
  cot sec csc arcsin arccos arctan min max inf sup lim limsup liminf arg gcd det ker dim hom Pr
  sum prod int iint iiint oint infty partial nabla cdot times div pm mp circ ast star bullet
  le leq ge geq ne neq approx sim simeq equiv propto cong ll gg subset subseteq supset supseteq in
  notin ni cap cup setminus emptyset varnothing forall exists land lor lnot implies iff to mapsto
  leftarrow rightarrow leftrightarrow Leftarrow Rightarrow Leftrightarrow longrightarrow uparrow
  downarrow ldots cdots vdots ddots dots left right middle big Big bigg Bigg bigl bigr Bigl Bigr
  langle rangle lvert rvert lVert rVert vert Vert overline underline hat widehat tilde widetilde
  bar vec dot ddot breve check acute grave mathbf mathit mathrm mathsf mathtt mathcal mathbb
  mathfrak boldsymbol text operatorname quad qquad space overset underset binom underbrace overbrace
  mathop displaystyle textstyle scriptstyle scriptscriptstyle Re Im top bot parallel perp angle
  otimes oplus oslash odot degree boxed hbar ell wp prime mod bmod pmod limits nolimits
  begin end
""".split())
_MATH_ENVIRONMENTS = frozenset({
    "aligned", "alignedat", "gathered", "split", "cases", "matrix", "pmatrix",
    "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "smallmatrix",
})
_WORDS = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", flags=re.UNICODE)


def _fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode()).hexdigest()


def list_journals():
    """List resolved outlet profiles and first-party sources."""
    return [journal_profile(item["id"]) for item in read(_DATA / "journals.json")]


def journal_profile(profile_id):
    """Resolve a bundled, versioned publication profile by its identifier."""
    valid_id(profile_id)
    profiles = read(_DATA / "journals.json")
    base = read(_DATA / "layout.json")
    entry = next((item for item in profiles if item["id"] == profile_id), None)
    if entry is None:
        raise ValueError(f"Unknown publication profile: {profile_id}")
    inherited = base[entry["inherits"]]
    if observed := venue_practice(profile_id):
        entry["observed_practice"] = observed
    return entry | {"layout": inherited | entry.get("layout", {})}


def _node(kind, value=None):
    return {"t": kind} if value is None else {"t": kind, "c": value}


def _text(value):
    words = str(value).split()
    nodes = []
    for word in words:
        if nodes:
            nodes.append(_node("Space"))
        nodes.append(_node("Str", word))
    return nodes


def _attr(identifier="", *, width=None):
    return [identifier, [], [["width", f"{width}mm"]] if width is not None else []]


def _caption(text):
    return [None, [_node("Plain", _text(text))] if text else []]


def _row(values):
    return [_attr(), [[_attr(), _node("AlignDefault"), 1, 1, [_node("Plain", _text(value))]]
                      for value in values]]


def _safe_math(expression):
    if ("^^" in expression or any(character in expression for character in "$#%\x00")
            or set(re.findall(r"\\([a-zA-Z]+)", expression)) - _MATH_COMMANDS):
        raise ValueError("Equation contains unsupported LaTeX markup")
    for marker in re.finditer(r"\\(begin|end)\s*(?:\{([A-Za-z]+)\})?", expression):
        if marker.group(2) not in _MATH_ENVIRONMENTS:
            raise ValueError("Equation contains an unsupported LaTeX environment")
    return expression


def _asset(root, path, assets, copied):
    if path in copied:
        return copied[path]
    source = inside(root, path)
    suffix = source.suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".svg"}:
        raise ValueError(f"Unsupported figure format: {suffix}. Use PNG, JPEG or SVG.")
    raw = source.read_bytes()
    if suffix == ".svg":
        # Matplotlib includes this historical DTD declaration even for self-contained figures.
        raw = re.sub(rb'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1\.1//EN"\s+"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>',
                     b"", raw)
        urls = re.findall(rb"url\(\s*([^)]*)\)", raw, re.IGNORECASE)
        if (re.search(rb"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet|@import", raw, re.IGNORECASE)
                or any(not value.strip().strip(b"'\"").startswith(b"#") for value in urls)):
            raise ValueError("SVG must be self-contained and free of external references")
        for element in ElementTree.fromstring(raw).iter():
            tag = element.tag.rsplit("}", 1)[-1].lower()
            if tag in {"script", "foreignobject", "animate", "set"} or tag == "style" and "\\" in (element.text or ""):
                raise ValueError("SVG cannot contain active content")
            for key, value in element.attrib.items():
                attribute = key.rsplit("}", 1)[-1].lower()
                if (attribute.startswith("on") or attribute in {"href", "src"} and not
                        value.startswith(("#", "data:image/png;base64,", "data:image/jpeg;base64,"))
                        or attribute == "style" and "\\" in value):
                    raise ValueError("SVG cannot contain active content or external resources")
    name = f"{sha256(raw).hexdigest()[:24]}{suffix}"
    target = assets / name
    assets.mkdir(exist_ok=True)
    target.write_bytes(raw)
    chosen = f"assets/{name}"
    copied[path] = chosen
    return chosen


def _profile_readback(manuscript, profile):
    abstract_words = len(_WORDS.findall(manuscript.get("abstract", "")))
    abstract_rule = profile.get("official_requirements", {}).get("abstract_words", {})
    if abstract_rule.get("min", 0) > abstract_words or abstract_words > abstract_rule.get("max", float("inf")):
        raise ValueError(f"{profile['id']} abstract has {abstract_words} words; expected {abstract_rule}")
    if abstract_rule.get("single_paragraph") and re.search(r"\n\s*\n", manuscript.get("abstract", "")):
        raise ValueError(f"{profile['id']} requires an abstract in a single paragraph")
    title_words = len(_WORDS.findall(manuscript["title"]))
    title_max = profile.get("official_requirements", {}).get("title_max_words")
    if title_max is not None and title_words > title_max:
        raise ValueError(f"{profile['id']} title has {title_words} words; expected a maximum of {title_max}")
    sections = [valid_id(section["id"]) for key in ("sections", "supplements") for section in manuscript.get(key, [])]
    if len(sections) != len(set(sections)) or set(sections) & {"refs", "references", "supplementary-material"}:
        raise ValueError("Section identifiers must be unique and cannot use reserved output anchors")
    required = profile.get("official_requirements", {}).get("required_sections", [])
    if missing := set(required) - {section["id"] for section in manuscript["sections"]}:
        raise ValueError(f"{profile['id']} requires sections: {', '.join(sorted(missing))}")
    declarations = profile.get("official_requirements", {}).get("required_declarations", [])
    if missing := set(declarations) - set(manuscript.get("declarations", {})):
        raise ValueError(f"{profile['id']} requires declarations: {', '.join(sorted(missing))}")
    return {"abstract_words": abstract_words, "title_words": title_words, "sections": sections,
            "declarations": sorted(manuscript.get("declarations", {}))}


def _render_document(manuscript, profile, root, source, api):
    meta = {field: _node("MetaInlines", _text(manuscript[field]))
            for field in ("title", "subtitle", "abstract") if manuscript.get(field)}
    for key in ("authors", "keywords"):
        if key in manuscript:
            meta["author" if key == "authors" else key] = _node(
                "MetaList", [_node("MetaInlines", _text(item)) for item in manuscript[key]])
    meta["abstract-title"] = _node("MetaInlines", _text(profile.get("abstract_title", "Abstract")))
    layout = profile["layout"]
    meta["margin"] = _node("MetaMap", {axis: _node("MetaString", f'{layout[f"margin_{axis}_mm"]}mm')
                                      for axis in ("x", "y")})

    references = manuscript.get("references", [])
    reference_ids = {valid_id(item["id"]) for item in references}
    if len(reference_ids) != len(references):
        raise ValueError("CSL reference identifiers must be unique")
    for item in references:
        if item.get("URL") and urlsplit(item["URL"]).scheme.lower() not in {"https", "http"}:
            raise ValueError("CSL URL must use HTTP or HTTPS")
    if references:
        write(root / "references.json", references)
        meta["bibliography"] = _node("MetaString", "references.json")
        meta["nocite"] = _node("MetaInlines", [_cite(["*"])])
        meta["reference-section-title"] = _node("MetaString", "References")

    copied = {}
    blocks = []
    anchors = {"refs", "references", "supplementary-material"}
    anchors.update(section["id"] for key in ("sections", "supplements") for section in manuscript.get(key, []))
    for section in manuscript["sections"]:
        blocks.extend(_section(section, profile, 1, root, source, copied, anchors, reference_ids))
    for key, value in manuscript.get("declarations", {}).items():
        display = profile.get("declaration_titles", {}).get(key, key.replace("-", " ").capitalize())
        blocks.append(_node("Header", [1, _attr(), _text(display)]))
        blocks.append(_node("Para", _text(value)))
    supplements = manuscript.get("supplements", [])
    if supplements:
        blocks.append(_node("Header", [1, _attr("supplementary-material"), _text("Supplementary material")]))
        for section in supplements:
            blocks.extend(_section(section, profile, 2, root, source, copied, anchors, reference_ids))
    if references:
        blocks.append(_node("Div", [_attr("refs"), []]))
    return {"pandoc-api-version": api, "meta": meta, "blocks": blocks}, copied


def _cite(identifiers):
    citations = [{"citationId": item, "citationPrefix": [], "citationSuffix": [],
                  "citationMode": _node("NormalCitation"), "citationNoteNum": 0, "citationHash": 0}
                 for item in identifiers]
    return _node("Cite", [citations, _text("[" + "; ".join("@" + item for item in identifiers) + "]")])


def _section(section, profile, level, root, source, copied, anchors, reference_ids):
    section_id = section["id"]
    name = profile.get("section_titles", {}).get(section_id, section.get("title") or
                                                  section_id.replace("-", " ").capitalize())
    output = [_node("Header", [level, _attr(section_id), _text(name)])]
    for block in section["blocks"]:
        if "text" in block:
            text = _text(block["text"])
            if citations := block.get("citations", []):
                if missing := set(citations) - reference_ids:
                    raise ValueError(f"Unknown citation IDs: {', '.join(sorted(missing))}")
                text += [_node("Space"), _cite(citations)]
            output.append(_node("Para", text))
        elif "equation" in block:
            output.append(_node("Para", [_node("Math", [_node("DisplayMath"), _safe_math(block["equation"])])]))
        elif "figure" in block:
            figure = block["figure"]
            identifier = valid_id(figure["id"]) if "id" in figure else ""
            if identifier:
                if identifier in anchors:
                    raise ValueError(f"Duplicate manuscript anchor: {identifier}")
                anchors.add(identifier)
            asset = _asset(source, figure["path"], root / "assets", copied)
            width = figure.get("width_mm", profile["layout"]["figure_width_mm"])
            if width > profile["layout"]["max_figure_width_mm"]:
                raise ValueError(f"Figure width {width} mm exceeds the publication column")
            caption = figure["caption"]
            image = _node("Image", [_attr(width=width), _text(figure.get("alt") or caption), [asset, ""]])
            output.append(_node("Figure", [_attr(identifier), _caption(caption), [_node("Plain", [image])]]))
        else:
            table = block["table"]
            headers = table["headers"]
            if any(len(row) != len(headers) for row in table["rows"]):
                raise ValueError("All table rows must match the header count")
            spec = [[_node("AlignDefault"), _node("ColWidthDefault")] for _ in headers]
            head = [_attr(), [_row(headers)]]
            body = [_attr(), 0, [], [_row(row) for row in table["rows"]]]
            foot = [_attr(), []]
            output.append(_node("Table", [_attr(), _caption(table.get("caption")), spec, head, [body], foot]))
    return output


def _command(arguments, root, *, data=None, seconds=90):
    try:
        result = subprocess.run([str(value) for value in arguments], cwd=root, check=False,
                                input=data, capture_output=True, timeout=seconds,
                                encoding="utf-8", errors="replace")
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"Cannot run {Path(arguments[0]).name}: {error}") from error
    if result.returncode:
        raise ValueError(f"{Path(arguments[0]).name} returned {result.returncode}: {result.stderr.strip()}")
    return result


def _variables(profile, backend, *, has_tables, native_latex=False):
    d = profile["layout"]
    if backend == "latex" and native_latex:
        native = profile["native_latex"]
        options = native["one_column_options"] if has_tables else native["options"]
        return [f'--variable=documentclass:{native["class"]}',
                *[f"--variable=classoption:{option}" for option in options]]
    if backend == "typst":
        values = {"papersize": d["paper"], "columns": d["columns"],
                  "fontsize": f'{d["font_pt"]}pt', "page-numbering": "1"}
        if d["number_sections"]:
            values["section-numbering"] = "1."
        if d["number_equations"]:
            values["header-includes"] = '#set math.equation(numbering: "(1)")'
    else:
        paper = "letter" if d["paper"] == "us-letter" else d["paper"]
        values = {"papersize": paper, "fontsize": f'{d["font_pt"]}pt',
                  "geometry": f'hmargin={d["margin_x_mm"]}mm,vmargin={d["margin_y_mm"]}mm',
                  "documentclass": "article"}
        # Pandoc's breakable longtable writer needs one column.
        if d["columns"] == 2 and not has_tables:
            values["classoption"] = "twocolumn"
    return [f"--variable={key}:{value}" for key, value in values.items()]


def _figure_variants(document, kind, root, typst):
    """Use native vector PDF for TeX and compatible PNG media for Word."""
    if typst is None or kind not in {"latex", "docx"}:
        return document
    variant = deepcopy(document)
    for block in variant["blocks"]:
        if block["t"] != "Figure":
            continue
        image = block["c"][2][0]["c"][0]["c"][2]
        if not image[0].endswith(".svg"):
            continue
        source = Path(image[0])
        extension = ".pdf" if kind == "latex" else ".png"
        rendered = source.with_suffix(extension)
        if not (root / rendered).is_file():
            program = root / "figure-conversion.typ"
            program.write_text('#set page(width: auto, height: auto, margin: 0pt)\n'
                               f'#image("{source.as_posix()}")\n', encoding="utf-8")
            raster_options = ["--ppi", "300"] if kind == "docx" else []
            _command([typst, "compile", "--root", root, *raster_options, program, rendered], root)
            program.unlink()
        image[0] = rendered.as_posix()
    return variant


def _observed(root, formats, *, pdf_readback):
    observations = {}
    if "docx" in formats:
        with ZipFile(root / "paper.docx") as archive:
            doc = ElementTree.fromstring(archive.read("word/document.xml"))
            images = [Path(name).suffix for name in archive.namelist() if name.startswith("word/media/")]
            observations["docx"] = {"native_equations": len(doc.findall(".//{*}oMath")),
                                    "tables": len(doc.findall(".//{*}tbl")),
                                    "images": len(images), "image_formats": sorted(images)}
    if "html" in formats:
        html = (root / "paper.html").read_text(encoding="utf-8")
        observations["html"] = {"mathml_equations": len(re.findall(r"<math\b", html))}
    if "pdf" in formats:
        if pdf_readback:
            from pypdf import PdfReader

            pdf = PdfReader(root / "paper.pdf")
            pages = [page.extract_text() or "" for page in pdf.pages]
            if not pages or not any(page.strip() for page in pages):
                raise ValueError("Rendered PDF is missing readable page content")
            observations["pdf"] = {"pages": len(pages), "words": sum(len(_WORDS.findall(p)) for p in pages),
                                   "page_pt": [round(float(pdf.pages[0].mediabox.width), 3),
                                               round(float(pdf.pages[0].mediabox.height), 3)]}
        else:
            with (root / "paper.pdf").open("rb") as stream:
                if stream.read(5) != b"%PDF-":
                    raise ValueError("Output is missing a valid PDF header")
            observations["pdf"] = {"header": "%PDF-"}
    return observations



def _basic_markdown(document, manuscript, profile):
    """Serialize the validated manuscript subset as editable Markdown without a converter."""
    refs = manuscript.get("references", [])
    indices = {item["id"]: index for index, item in enumerate(refs, 1)}

    def escape(value):
        return re.sub(r"([\\\[\]*_|\x60$])", r"\\\1", str(value)).replace("<", "&lt;").replace(">", "&gt;")

    def inlines(nodes):
        chunks = []
        for node in nodes:
            kind = node["t"]
            if kind == "Str":
                chunks.append(escape(node["c"]))
            elif kind == "Space":
                chunks.append(" ")
            elif kind == "Math":
                chunks.append(f"$$\n{node['c'][1]}\n$$")
            else:  # Citation IDs are checked when the manuscript AST is constructed.
                chunks.append("[" + ", ".join(str(indices[x["citationId"]]) for x in node["c"][0]) + "]")
        return "".join(chunks)

    def table_row(row):
        return "| " + " | ".join(inlines(cell[4][0]["c"]) for cell in row[1]) + " |"

    content = [f"# {escape(manuscript['title'])}"]
    for item in (manuscript.get("subtitle"), ", ".join(manuscript.get("authors", []))):
        if item:
            content.append(escape(item))
    if manuscript.get("abstract"):
        content.extend((f"## {escape(profile.get('abstract_title', 'Abstract'))}", escape(manuscript["abstract"])))
    if keywords := manuscript.get("keywords"):
        content.append(f"**Keywords** · {escape(', '.join(keywords))}")
    for block in document["blocks"]:
        kind, data = block["t"], block["c"]
        if kind == "Header":
            content.append(f"{'#' * (1 + data[0])} {inlines(data[2])}")
        elif kind == "Para":
            content.append(inlines(data))
        elif kind == "Figure":
            image = data[2][0]["c"][0]["c"]
            content.extend((f"![{inlines(image[1])}]({image[2][0]})", inlines(data[1][1][0]["c"])))
        elif kind == "Table":
            header = data[3][1][0]
            rows = [table_row(header), "| " + " | ".join("---" for _ in header[1]) + " |"]
            rows.extend(table_row(row) for row in data[4][0][3])
            if data[1][1]:
                content.append(inlines(data[1][1][0]["c"]))
            content.append("\n".join(rows))
    if refs:
        content.append("## References")
        for index, item in enumerate(refs, 1):
            names = ", ".join(author.get("literal") or " ".join(
                author.get(key, "") for key in ("given", "family")).strip() for author in item.get("author", []))
            entry = ". ".join(escape(value) for value in (names, item.get("title"), item.get("container-title")) if value)
            # URLs are kept as text because the built-in output has no citeproc or URL renderer.
            source = item.get("URL") or item.get("DOI")
            content.append(f"{index}. {entry}" + (f". {escape(source)}" if source else ""))
    return "\n\n".join(content) + "\n"


def publish_manuscript(manuscript, output, *, profile="research-report", formats=None,
                       asset_root=None, pandoc=None, typst=None, csl=None, latex_template=None,
                       reference_docx=None, native_latex=False):
    """Render the same evidence-bound manuscript under a chosen output profile.

    Custom CSL, LaTeX template and DOCX reference paths designate trusted user files.
    An output directory is created only after all selected formats return successfully.
    """
    validate("manuscript", manuscript)
    selected = journal_profile(profile)
    profile_checks = _profile_readback(manuscript, selected)
    requested = selected["default_formats"] if formats is None else formats
    chosen = [requested] if isinstance(requested, str) else list(dict.fromkeys(requested))
    if not chosen or set(chosen) - _FORMATS.keys():
        raise ValueError(f"Choose publication formats from: {', '.join(_FORMATS)}")
    if native_latex and ("latex" not in chosen or latex_template or "native_latex" not in selected):
        raise ValueError("Native LaTeX requires a supported profile, latex output and no custom template")
    target = Path(output).resolve()
    if target.exists():
        raise FileExistsError(f"Publication output already exists: {target}")
    source = Path(asset_root or ".").resolve(strict=True)
    pandoc = pandoc or executable("pandoc")
    typst = typst or executable("typst")
    if not pandoc and (chosen != ["markdown"] or csl or latex_template or reference_docx):
        raise ValueError("Pandoc 3.1+ is required for this output. Set RDE_PANDOC or request plain Markdown.")
    if "pdf" in chosen and not typst:
        raise ValueError("Typst is required for PDF. Set RDE_TYPST or request editable formats.")
    if pandoc:
        pandoc = Path(pandoc).resolve(strict=True)
    if typst:
        typst = Path(typst).resolve(strict=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".rde-publication-", dir=target.parent) as staging:
        root = Path(staging) / "bundle"
        root.mkdir()

        if pandoc:
            software = {"pandoc": _command([pandoc, "--version"], root).stdout.splitlines()[0]}
            api = json.loads(_command([pandoc, "--from=markdown", "--to=json"], root, data="").stdout)
        else:
            software = {"markdown": "RDE built-in Markdown"}
            api = {"pandoc-api-version": []}
        document, copies = _render_document(manuscript, selected, root, source, api["pandoc-api-version"])
        has_tables = any(block["t"] == "Table" for block in document["blocks"])
        write(root / "manuscript.json", manuscript)
        write(root / "profile.json", selected)
        if pandoc:
            write(root / "manuscript.pandoc.json", document)

        style = (csl or selected.get("csl")) if pandoc else None
        if style:
            candidate = Path(csl) if csl else _DATA / style
            shutil.copyfile(candidate.resolve(strict=True), root / "publication.csl")
            # Embedded here so editable Markdown and QMD keep the style outside RDE.
            document["meta"]["csl"] = _node("MetaString", "publication.csl")
            write(root / "manuscript.pandoc.json", document)
            if csl is None:
                shutil.copyfile(_DATA / "CSL-NOTICE.md", root / "CSL-NOTICE.md")
        if latex_template:
            if "latex" not in chosen:
                raise ValueError("A LaTeX template requires the latex output format")
            shutil.copyfile(Path(latex_template).resolve(strict=True), root / "publication.latex")
        if reference_docx:
            if "docx" not in chosen:
                raise ValueError("A reference DOCX requires the docx output format")
            shutil.copyfile(Path(reference_docx).resolve(strict=True), root / "reference.docx")

        outputs = {}
        diagnostics = {}
        for kind in chosen:
            backend, filename = _FORMATS[kind]

            if not pandoc:
                (root / filename).write_text(_basic_markdown(document, manuscript, selected), encoding="utf-8")
                outputs[kind] = filename
                diagnostics[kind] = "Built-in Markdown. Citeproc and journal layout were not applied."
                continue
            if backend == "typst" and (root / "paper.typ").is_file():
                if kind == "typst":
                    outputs[kind] = filename
                continue
            arguments = [pandoc, "--from=json", f"--to={backend}", "--standalone"]
            if backend != "markdown" and manuscript.get("references"):
                arguments.append("--citeproc")
            if backend in {"typst", "latex"}:
                arguments.extend(_variables(selected, backend, has_tables=has_tables, native_latex=native_latex))
            if backend == "latex" and latex_template:
                arguments.append("--template=publication.latex")
            if backend == "latex" and selected["layout"]["number_sections"]:
                arguments.append("--number-sections")
            if backend == "docx" and reference_docx:
                arguments.append("--reference-doc=reference.docx")
            if backend == "html5":
                arguments.extend(["--mathml", "--embed-resources"])
            if kind == "quarto":
                arguments.extend(["--metadata=format:html", "--markdown-headings=atx"])
            variant = _figure_variants(document, kind, root, typst)
            result = _command([*arguments, "--output", "paper.typ" if kind == "pdf" else filename], root,
                              data=json.dumps(variant, ensure_ascii=False, allow_nan=False))
            if kind == "latex" and native_latex and selected["native_latex"].get("abstract_before_title"):
                path = root / filename
                source_tex = path.read_text(encoding="utf-8")
                # REVTeX needs front matter inside the document and the abstract before \maketitle.
                # The generic caption package conflicts with REVTeX's table definitions.
                source_tex = re.sub(r"^\\(?:usepackage\{caption\}|captionsetup\[table\]\{[^\n]+\})\n",
                                    "", source_tex, flags=re.MULTILINE)
                header, body = source_tex.split("\n\\begin{document}\n", 1)
                prefix, front_matter = header.split("\n\\title{", 1)
                source_tex = prefix + "\n\\begin{document}\n\\title{" + front_matter + "\n" + body
                position = source_tex.index("\n\\maketitle\n")
                after_abstract = source_tex.index("\\end{abstract}\n", position) + len("\\end{abstract}\n")
                path.write_text(source_tex[:position] + source_tex[position:after_abstract].replace(
                    "\n\\maketitle\n", "\n", 1) + "\\maketitle\n" + source_tex[after_abstract:], encoding="utf-8")
            notes = []
            if kind == "latex" and has_tables and selected["layout"]["columns"] == 2:
                notes.append("LaTeX source uses a single column for breakable tables. Typst retains two columns.")
            if result.stderr.strip():
                notes.append(result.stderr.strip())
            if notes:
                diagnostics[kind] = "\n".join(notes)
            if kind != "pdf":
                outputs[kind] = filename
        if typst and ("pdf" in chosen or set(chosen) & {"latex", "docx"} and
                      any(name.endswith(".svg") for name in copies.values())):
            # The compiler version is also relevant when it exports backend-specific figure derivatives.
            software["typst"] = _command([typst, "--version"], root).stdout.strip()
        if "pdf" in chosen:
            result = _command([typst, "compile", "--root", root, "paper.typ", "paper.pdf"], root)
            if result.stderr.strip():
                diagnostics["pdf"] = result.stderr.strip()
            outputs["pdf"] = "paper.pdf"

        try:
            import pypdf  # noqa: F401
        except ImportError:
            pdf_readback = False
        else:
            pdf_readback = "pdf" in chosen
        observed = _observed(root, outputs, pdf_readback=pdf_readback)
        receipt = {
            "schema_version": 1, "profile": selected["id"], "profile_sha256": _fingerprint(selected),
            "manuscript_sha256": _fingerprint(manuscript), "study_sha256": _fingerprint(manuscript["study"]),
            "outputs": outputs, "figure_files": copies, "software": software,
            "profile_readback": profile_checks, "observed": observed, "diagnostics": diagnostics,
            "files": inventory(root),
        }
        if native_latex:
            receipt["native_latex"] = {"class": selected["native_latex"]["class"],
                                       "options": selected["native_latex"][
                                           "one_column_options" if has_tables else "options"]}
        write(root / "publication-manifest.json", receipt)
        root.rename(target)
    return receipt


def verify_publication(output):
    """Check the preserved manuscript, profile, file inventory and native readback."""
    root = Path(output).resolve(strict=True)
    receipt = read(root / "publication-manifest.json")
    if receipt["schema_version"] != 1 or inventory(root, excluded=("publication-manifest.json",)) != receipt["files"]:
        raise ValueError("Publication inventory differs from its manifest")
    manuscript = validate("manuscript", read(root / "manuscript.json"))
    profile = read(root / "profile.json")
    expectations = {
        "profile": profile["id"], "profile_sha256": _fingerprint(profile),
        "manuscript_sha256": _fingerprint(manuscript), "study_sha256": _fingerprint(manuscript["study"]),
        "profile_readback": _profile_readback(manuscript, profile),
        "observed": _observed(root, receipt["outputs"],
                              pdf_readback="pages" in receipt["observed"].get("pdf", {})),
    }
    if any(receipt[key] != value for key, value in expectations.items()):
        raise ValueError("Reopened publication differs from its receipt")
    if any(_FORMATS[kind][1] != name or name not in receipt["files"]
           for kind, name in receipt["outputs"].items()):
        raise ValueError("Publication format is absent or inconsistent")
    if native := receipt.get("native_latex"):
        source = (root / "paper.tex").read_text(encoding="utf-8")
        definition = re.search(r"\\documentclass\[(.*?)\]\{([^}]+)\}", source, flags=re.DOTALL)
        if definition is None or {"class": definition[2], "options": [
                token.strip() for token in definition[1].split(",") if token.strip()]} != native:
            raise ValueError("Reopened native TeX class differs from its receipt")
    return receipt
