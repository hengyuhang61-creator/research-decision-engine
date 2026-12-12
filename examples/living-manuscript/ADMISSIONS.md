# What changes when both groups share a department mix?

[Live comparison](https://hengyuhang61-creator.github.io/research-decision-engine/studio/rates/) · [中文](https://hengyuhang61-creator.github.io/research-decision-engine/zh/studio/rates/) · [Editable study](../../site/studio/rates/analysis.docx) · [Figure source](../../site/studio/rates/targets.svg)

For 4,526 applications to Berkeley's six largest departments in 1973, the female minus male admission gap was 100 × (557/1835 − 1198/2691) = −14.165 percentage points. The groups applied in different proportions to departments with different admission rates. Applying a single distribution to both groups answers another question.

|Target for both groups|Difference (percentage points)|
|---|---:|
|Pooled applications|+4.264|
|Equal shares|+3.600|
|Female application mix|+0.109|
|Male application mix|+7.097|

With pooled weights the gap drops to +0.087 points if department A is omitted. In A alone, the difference was +20.347 points. Two departments, C and E, had negative gaps. The aggregate and standardized comparisons describe different populations. The analysis cannot establish a causal effect, discrimination, or its absence. The five targets and six omissions are retrospective sensitivity checks. They supply no sampling intervals.

[Source table documentation](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/UCBAdmissions.html) · [Machine-readable copy of the 24 frequencies](https://raw.githubusercontent.com/vincentarelbundock/Rdatasets/master/csv/datasets/UCBAdmissions.csv) · [Historical context](https://doi.org/10.1126/science.187.4175.398). The input CSV SHA-256 was `92ae5a362fd3a09847ee388823286381b847b48fd1c9a1eca387c987a1b5eba3`. In [counts.csv](counts.csv), each gender and department pair retains its admitted count as events and admitted plus rejected as total. The counts are historical facts from R datasets. RDE's MIT license covers its own code. The direct standardization and omissions are this example's calculations.

## Rebuild in this directory

```sh
python -m pip install "rde-science[science]==1.4.0" "python-docx>=1.2,<2" pypandoc_binary==1.17
python admissions.py first crude
python admissions.py revised pooled --previous first
rde claims first/claims.json revised/claims.json --draft first/result.md --save new.md
```

To carry an edit forward, copy first/Manuscript.docx to edited.docx and edit text in the Question or Interpretation paragraph, preserving the Author text style. Close the file and run `python admissions.py edited-run pooled --previous first --edited edited.docx`. Keep the pristine run. Only the two plain-text paragraphs carry over. Changes in other paragraph text, table text or paragraph count can stop import. Formatting, equations, figures, revisions, comments and fields edited in Word are outside the merge contract. Review the source and the new file. The author paragraphs always require scientific review.

The output includes Manuscript.docx, an editable SVG for each graph, a LaTeX source in publication/, the input digest and a change report in record.json. Word embeds PNG previews. The browser uses a separate calculation and a shorter Word export. It accepts 2–10 complete strata with simple unquoted labels. Python supports 2–100. Both require exactly two groups and integer counts with positive totals. For custom data use the SDK directly.

```python
import csv
from rde.claims import standardize
with open("counts.csv", encoding="utf-8") as f:
    print(standardize(csv.DictReader(f), "Female", "Male"))
```

## Connect a paper-specific MCP server

[Run the four Paper2Agent verification cases](bridge/). Compare two snapshots in one FastMCP tool, including an explicit change of reference. Only the RDE base package is needed alongside FastMCP.

## Update a Jupyter export

[Start with one self-contained notebook](rerun.ipynb). It includes the counts, a frozen baseline, a real nbconvert export and an intentional edit conflict. [Watch the output](https://hengyuhang61-creator.github.io/research-decision-engine/studio/notes/notebook/).

[Download the two-cell notebook](rates.ipynb). It intentionally starts with the crude-rate sentence and code for a pooled comparison. For a ready-to-run check, install `nbclient nbconvert ipykernel` with rde-science 1.4 and use this directory as the working directory. Read the two cells before executing.

```python
import nbformat
from nbclient import NotebookClient
from nbconvert import MarkdownExporter
from notebook_claims import bind_result
from admissions import analyze, snapshot

book = nbformat.read("rates.ipynb", as_version=4)
previous = snapshot(analyze(), "crude")  # for this fixed, hash-checked table only
NotebookClient(book, kernel_name="python3", timeout=45).execute()
plain, _ = MarkdownExporter().from_notebook_node(book)
exporter = MarkdownExporter()
exporter.register_preprocessor(bind_result, enabled=True)
body, audit = exporter.from_notebook_node(book, resources={"previous": previous})
assert "below the reference" in plain and "above the reference" in body
assert audit["changes"]["gap"]["action"] == "direction_reversed"
print(body)
```

For your own study, retain a separate frozen snapshot. The following example uses first/claims.json from the rebuild above.

Install nbconvert 7 and nbformat 5 in your notebook environment. Use a trusted, freshly executed notebook. Tag one Markdown cell `result` with the generated lines from [revise_markdown](../../docs/claims.md) and one code cell `snapshot` with a single JSON display, e.g. `from admissions import analyze, snapshot` and `from IPython.display import JSON, display` followed by `display(JSON(snapshot(analyze(), "pooled")))`. Save the notebook after running it.

```python
import nbformat
from nbconvert import MarkdownExporter
from notebook_claims import bind_result
from rde.io import read

exporter = MarkdownExporter()
exporter.register_preprocessor(bind_result, enabled=True)
body, audit = exporter.from_notebook_node(nbformat.read("rerun.ipynb", as_version=4),
                                         resources={"previous": read("first/claims.json")})
print(body, audit["changes"])
```

The optional hook changes the export copy only. It cannot tell whether a cached output was freshly executed. The caller supplies a trusted previous snapshot. No upstream dependency change is needed.
