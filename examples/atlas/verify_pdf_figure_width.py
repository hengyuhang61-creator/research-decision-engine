"""Read physical white vector-canvas bounds inside each compiled manuscript."""

import json
import sys
from pathlib import Path
import pymupdf

root = Path(sys.argv[1])
source = json.loads((root / "calibration.json").read_text(encoding="utf-8"))
for row in source["results"]:
    with pymupdf.open(root / row["id"] / "paper.pdf") as doc:
        expected = row["target_mm"]
        candidates = []
        for i, page in enumerate(doc, 1):
            for drawing in page.get_drawings():
                rect = drawing["rect"]
                if drawing.get("fill") != (1., 1., 1.) or rect.width <= 150 or rect.height <= 70:
                    continue
                candidates.append((rect.get_area(), i, rect.width * 25.4 / 72))
        _, page, actual = max(candidates)
        if abs(expected - actual) > .02:
            raise ValueError(f"PDF canvas width mismatch: expected {expected}, read {actual}")
        row.update(pdf_page=page, pdf_canvas_mm=actual, pdf_canvas_error_mm=actual-expected)
print(json.dumps(source, indent=2))
