"""Render the verified CAD manuscript as a Word article with editable equations."""

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from lxml import etree

MML = "http://www.w3.org/1998/Math/MathML"
OMML = "http://schemas.openxmlformats.org/officeDocument/2006/math"
EQUATIONS = (
    (r"I = \frac{b h^3}{12}", r"<mi>I</mi><mo>=</mo><mfrac><mrow><mi>b</mi><msup><mi>h</mi><mn>3</mn></msup></mrow><mn>12</mn></mfrac>"),
    (r"\delta = \frac{F L^3}{3 E I}", r"<mi>δ</mi><mo>=</mo><mfrac><mrow><mi>F</mi><msup><mi>L</mi><mn>3</mn></msup></mrow><mrow><mn>3</mn><mi>E</mi><mi>I</mi></mrow></mfrac>"),
)


def build(bundle, figure, office_xsl, output):
    manuscript = json.loads((bundle / "document.json").read_text(encoding="utf-8"))
    if manuscript["family"] != "cad" or manuscript["equations"] != ["I = b h^3 / 12", "delta = F L^3 / (3 E I)"]:
        raise ValueError("This Word recipe requires the verified cantilever equations")
    code = etree.XSLT(etree.parse(str(office_xsl)), access_control=etree.XSLTAccessControl.DENY_ALL)
    output.mkdir(parents=True, exist_ok=False)
    doc = Document()
    doc.core_properties.title = manuscript["title"]
    doc.core_properties.author = "Research Decision Engine"
    page = doc.sections[0]
    page.page_width, page.page_height = Inches(8.5), Inches(11)
    page.left_margin = page.right_margin = Inches(.85)
    page.top_margin = page.bottom_margin = Inches(.72)

    style = doc.styles["Normal"]
    style.font.name, style.font.size = "Cambria", Pt(11)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.07
    for name, size in (("Title", 24), ("Subtitle", 12), ("Heading 1", 13), ("Caption", 10)):
        s = doc.styles[name]
        s.font.color.rgb = RGBColor.from_string("151C21")
        s.font.name, s.font.size = "Cambria", Pt(size)
    for border in doc.styles["Title"].element.xpath(".//w:pBdr"):
        border.getparent().remove(border)
    doc.add_heading(manuscript["title"], level=0)
    doc.add_paragraph("A numerical comparison of three cantilever widths", style="Subtitle")

    def section(heading, paragraphs):
        doc.add_heading(heading, level=1)
        for text in paragraphs:
            doc.add_paragraph(text)

    section("Abstract", [manuscript["abstract"]])
    section("Introduction", manuscript["introduction"])
    section("Methods", manuscript["methods"])
    for number, (latex, markup) in enumerate(EQUATIONS, 1):
        mathml = f'<math xmlns="{MML}" display="block">{markup}</math>'
        target = code(etree.fromstring(mathml.encode("utf-8"))).getroot()
        if target.tag == f"{{{OMML}}}oMathPara":
            target = target.find(f"{{{OMML}}}oMath")
        if target is None or target.tag != f"{{{OMML}}}oMath":
            raise ValueError("Office transform did not create editable math")
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.keep_together = True
        paragraph._p.append(target)
        paragraph.add_run(f"    ({number})")
        (output / f"equation-{number}.mathml").write_text(mathml + "\n", encoding="utf-8")
        (output / f"equation-{number}.tex").write_text("\\[" + latex + "\\]\n", encoding="utf-8")

    doc.add_page_break()
    section("Results", manuscript["results"])
    picture = doc.add_paragraph()
    picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
    picture.add_run().add_picture(str(figure), width=Inches(5.5))
    picture.paragraph_format.keep_with_next = True
    doc.add_paragraph("Figure 1. " + manuscript["figure"]["caption"], style="Caption")
    table = doc.add_table(rows=1, cols=len(manuscript["table"]["columns"]) + 1)
    table.style = "Light Shading Accent 1"
    for cell, value in zip(table.rows[0].cells, ["Configuration", *[c["label"] for c in manuscript["table"]["columns"]]], strict=True):
        cell.text = value
    for values in manuscript["table"]["rows"]:
        for cell, value in zip(table.add_row().cells, values, strict=True):
            cell.text = value
    section("Discussion", manuscript["discussion"])
    section("Conclusion", manuscript["conclusion"])
    doc.add_page_break()
    section("Data and code availability", manuscript["reproducibility"])
    section("References", [f'{r["label"]} {r["url"]}' for r in manuscript["references"]])
    doc.save(output / "cantilever.docx")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("figure", type=Path)
    cli.add_argument("office_xsl", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    build(args.bundle, args.figure, args.office_xsl, args.output)
