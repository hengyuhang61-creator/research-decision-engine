import csv
from pathlib import Path

import pytest

from rde.claims import compare_claims, revise_markdown, standardize
from rde.cli import main
from rde.io import write

POINT = dict(unit="m", comparison="Distance", estimate=3, reference=2, source="run 1", method="mean")
OLD = {"distance": POINT}
NEW = {"distance": dict(POINT, method="median", estimate=1)}


def test_revision(tmp_path):
    draft = "Keep me.\r\n" + revise_markdown({}, OLD)
    updated = revise_markdown(OLD, NEW, draft)
    assert updated.startswith("Keep me.\r\n") and "below" in updated
    assert compare_claims(OLD, NEW)["distance"]["action"] == "direction_reversed"
    assert compare_claims(OLD, {})["distance"]["action"] == "withdrawn"
    assert compare_claims(OLD, {"distance": dict(POINT, estimate=2)})["distance"]["action"] == "threshold_crossing"
    for broken in (draft + draft, draft.replace("above", "near"), "Gone"):
        with pytest.raises(ValueError):
            revise_markdown(OLD, NEW, broken)
    for key, value in [("unit", "ft"), ("reference", 5), ("comparison", "Other")]:
        other = {"distance": dict(POINT, **{key: value})}
        assert compare_claims(OLD, other)["distance"]["action"] == "redefined"
        with pytest.raises(ValueError):
            revise_markdown(OLD, other, draft)
    for bad in (True, float("nan"), float("inf"), "3"):
        with pytest.raises(ValueError):
            compare_claims({}, {"a": dict(POINT, estimate=bad)})
    paths = [tmp_path/name for name in ("a.json", "b.json", "prior.md", "new.md")]
    write(paths[0], OLD)
    write(paths[1], NEW)
    paths[2].write_bytes(draft.encode())
    a, b, prior, new = map(str, paths)
    args = ["claims", a, b, "--draft", prior, "--save", new]
    assert main(args) == 0 and paths[3].read_bytes() == updated.encode()
    assert main(args) == 2


def test_standardization():
    path = Path(__file__).parents[1]/"examples/living-manuscript/counts.csv"
    rows = list(csv.DictReader(path.read_text().splitlines()))
    result = standardize(rows, "Female", "Male")
    assert result["total"] == 4526
    assert result["estimates"]["crude"] == pytest.approx(100*(557/1835-1198/2691))
    assert result["estimates"]["pooled"] == pytest.approx(4.263679777)
    assert result["strata"][0]["without"] == pytest.approx(.087350129)
    reverse = standardize(reversed(rows), "Male", "Female")
    assert reverse["estimates"]["pooled"] == -result["estimates"]["pooled"]
    for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], events=9999)] + rows[1:],
                [dict(rows[0], total=0)] + rows[1:]):
        with pytest.raises(ValueError):
            standardize(bad, "Female", "Male")
