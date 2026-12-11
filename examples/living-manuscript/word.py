"""Format a derivative of the verified publication. Import plain text only in author slots."""
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


def import_notes(pristine, edited, manuscript):
    before, after = Document(pristine), Document(edited)
    if len(before.paragraphs) != len(after.paragraphs):
        raise ValueError("Paragraph structure changed. Review the draft manually.")
    if [[cell.text for row in t.rows for cell in row.cells] for t in before.tables] != [
            [cell.text for row in t.rows for cell in row.cells] for t in after.tables]:
        raise ValueError("Managed table changed")
    slots = [s for s in manuscript["sections"] if s["id"].startswith("author-")]
    i = 0
    for a, b in zip(before.paragraphs, after.paragraphs):
        if a.style.name == "Author text":
            if b.style.name != a.style.name or not b.text.strip():
                raise ValueError("Keep the Author text style and nonempty paragraph")
            slots[i]["blocks"][0]["text"] = b.text
            i += 1
        elif a.text != b.text:
            raise ValueError("Review edited managed paragraph: " + b.text[:80])
    if i != len(slots):
        raise ValueError("Missing author paragraphs")


def format_doc(source, dest, manuscript):
    doc = Document(source)
    page = doc.sections[0]
    page.page_width, page.page_height = Inches(8.5), Inches(11)
    page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Inches(1)
    own = doc.styles.add_style("Author text", WD_STYLE_TYPE.PARAGRAPH)
    own.base_style = doc.styles["Normal"]
    authors = [s["blocks"][0]["text"] for s in manuscript["sections"] if s["id"].startswith("author-")]
    figure_number = 0
    for p in doc.paragraphs:
        if p.style.name == "Image Caption":
            figure_number += 1
            p.runs[0].text = f"Figure {figure_number}. " + p.runs[0].text
        elif p.style.name == "Table Caption":
            p.runs[0].text = "Table 1. " + p.runs[0].text
        if p.text in authors:
            p.style = own
        heading = p.style.name.startswith("Heading")
        title = p.style.name == "Title"
        small = p.style.name in ("Bibliography", "Image Caption", "Table Caption", "Caption")
        for run in p.runs:
            run.font.name = "Times New Roman"
            run.font.size = Pt(19 if title else 15 if heading else 10.5 if small else 12)
            run.font.color.rgb = RGBColor.from_string("101820")
            if heading or title:
                run.bold = True
        fmt = p.paragraph_format
        fmt.space_before = Pt(5 if heading else 0)
        fmt.space_after = Pt(5)
        fmt.line_spacing = 1.08
        fmt.first_line_indent = Inches(0)
        if heading or title:
            fmt.keep_with_next = True
        if p.text.startswith(("Where the measurements", "Sensitivity to the fit")):
            fmt.page_break_before = True
        if p._p.xpath(".//w:drawing"):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fmt.keep_with_next = True
        if small:
            fmt.keep_together = True
    for table in doc.tables:
        table.autofit = False
        for col in table.columns:
            col.width = Inches(1.06)
        for i, row in enumerate(table.rows):
            if not i:
                row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
            for j, cell in enumerate(row.cells):
                cell.width = Inches(1.06)
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "DCE9EF" if not i else ("F2F6F8" if i%2 else "FFFFFF"))
                cell._tc.get_or_add_tcPr().append(shade)
                for p in cell.paragraphs:
                    p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(3)
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if j else WD_ALIGN_PARAGRAPH.LEFT
                    for run in p.runs:
                        run.font.name = "Times New Roman"
                        run.font.size = Pt(11)
                        run.bold = not i
    bibliography = next(p for p in doc.paragraphs if p.style.name == "Bibliography")
    head = bibliography.insert_paragraph_before("References", style="Heading 1")
    head.paragraph_format.space_before = Pt(4)
    head.paragraph_format.space_after = Pt(4)
    head.runs[0].font.name = "Times New Roman"
    head.runs[0].font.size = Pt(15)
    head.runs[0].font.color.rgb = RGBColor.from_string("101820")
    foot = page.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    number = OxmlElement("w:fldSimple")
    number.set(qn("w:instr"), "PAGE")
    foot._p.append(number)
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.save(dest)
    check = Document(dest)
    if (len(check.inline_shapes) != 2 or len(check.tables) != 1 or
            not check._element.xpath(".//m:oMath") or
            sum(p.style.name == own.name for p in check.paragraphs) != 2):
        raise ValueError("Native figure, table, author or equation missing")
    for shape in check.inline_shapes:
        rid = shape._inline.graphic.graphicData.pic.blipFill.blip.embed
        if not check.part.related_parts[rid].blob.startswith(b"\x89PNG"):
            raise ValueError("Expected embedded PNG")
