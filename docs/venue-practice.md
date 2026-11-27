# Published venue practice

The Journal Atlas now links its publication profiles to 11 publisher versions of record from five venues. The measurements span 19 selected body pages and seven explicitly located figures. The earlier two-paper PLOS One figure comparison remains linked from its own profile. Measurements describe these selected pages and figures, with article-level source hashes and locators.

| Venue | Papers | Body pages | Column estimate on sampled pages | Median dominant body font | Figure regions |
|---|---:|---:|---|---:|---:|
| Geoscientific Model Development | 2 | 4 | 4 two-column | 9.96 pt | 1 |
| Journal of Fluid Mechanics | 2 | 4 | 4 one-column | 10.70 pt | 2 |
| Journal of Open Source Software | 3 | 3 | 3 one-column | 10.06 pt | 0 |
| Physical Review Fluids | 2 | 4 | 4 one-column | 9.96 pt | 2 |
| Scientific Reports | 2 | 4 | 4 one-column | 9.00 pt | 2 |

The sample spans experimental fluid mechanics, ocean tracer modeling, geoscientific data assimilation, optimal control, solid mechanics and PDE software. Source selection was purposive. Each PDF printed its DOI on the first page. Each body or figure measurement names a one-based PDF page and a top-left point bounding box. Page dimensions come from the PDF crop box. Dominant font and column structure use geometric text proxies. Each figure width measures its manually selected region. Reported article presence, text coverage and figure counts carry no inference about venue-wide norms or sample independence.

## Use the evidence

- `rde.venue_practice.venue_practice()` returns the complete catalog. Pass a publication profile ID to get its bounded evidence. `rde.publication.journal_profile(id)["observed_practice"]` exposes the same venue records beside its rule and template references.
- The [source sample](../examples/atlas/venue-practice-sample.json) lists the publisher PDF URL and selected pages for each article. Obtain those licensed PDFs locally under their listed file names. Install PyMuPDF and rebuild with `python examples/atlas/measure_venue_practice.py PDF_DIRECTORY output.json`. PDF bytes stay local.
- Use `measure_venue_pdf(pdf_path, source, pages=[2, 3], figure_regions=[...])` for a new inspected version of record. The method rejects a source whose PDF lacks the quoted DOI on page one, an incorrect expected hash, a rotated selected page, or an invalid region.
- Physical measurements and font spans extend the existing Figure Atlas region reader. PyMuPDF supplies native PDF geometry, drawing and text extraction. [Drawing and graphics API](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html) · [Source tree](https://github.com/pymupdf/PyMuPDF/tree/1.28.2)
