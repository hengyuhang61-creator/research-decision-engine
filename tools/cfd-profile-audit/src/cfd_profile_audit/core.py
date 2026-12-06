"""One-dimensional CFD profile coverage: standard library, no implicit extrapolation.

This is a small independent implementation of the support-domain audit demonstrated
in A09/A10. It does not reuse or modify a third-party interpolation implementation.
"""
from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass
import csv
from fractions import Fraction
from math import isfinite, sqrt, ulp
from pathlib import Path
from typing import TextIO


class ProfileError(ValueError):
    """Invalid or scientifically incomparable input."""


@dataclass(frozen=True)
class Profile:
    x: tuple[float, ...]
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        if not self.x or len(self.x) != len(self.values):
            raise ProfileError("profile must have matching, nonempty coordinate and value arrays")
        if any(not isfinite(v) for v in (*self.x, *self.values)):
            raise ProfileError("NaN and infinite coordinates/fields are not allowed")
        if any(b <= a for a, b in zip(self.x, self.x[1:])):
            raise ProfileError("coordinates must be strictly increasing (no duplicates)")


def _read_csv_records(handle: TextIO, path: str | Path) -> tuple[list[str], Iterator[tuple[int, list[str]]]]:
    """Read the header and stream validated records while the handle is open."""
    reader = csv.reader(handle, strict=True)
    try:
        columns = next(reader, [])
    except csv.Error as exc:
        raise ProfileError(f"{path}: invalid CSV at line {reader.line_num}: {exc}") from exc
    if len(set(columns)) != len(columns):
        raise ProfileError(f"{path}: duplicate column names")

    def records() -> Iterator[tuple[int, list[str]]]:
        try:
            for row in reader:
                if not row:
                    continue
                if len(row) != len(columns):
                    raise ProfileError(f"{path}: CSV row at line {reader.line_num} has {len(row)} cells; "
                                       f"expected {len(columns)} from the header")
                yield reader.line_num, row
        except csv.Error as exc:
            raise ProfileError(f"{path}: invalid CSV at line {reader.line_num}: {exc}") from exc

    return columns, records()


def read_csv_rows(handle: TextIO, path: str | Path) -> tuple[list[str], list[tuple[int, list[str]]]]:
    """Materialize validated CSV records for structured intake."""
    columns, records = _read_csv_records(handle, path)
    return columns, list(records)


def load_csv(path: str | Path, coordinate: str, field: str, *, sort: bool = False) -> Profile:
    rows: list[tuple[float, float]] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        columns, records = _read_csv_records(handle, path)
        try:
            if coordinate not in columns or field not in columns:
                raise ProfileError(f"CSV requires named columns {coordinate!r} and {field!r}")
            if coordinate == field:
                raise ProfileError("coordinate and field must be different columns")
            x_index, value_index = columns.index(coordinate), columns.index(field)
            for line, row in records:
                try:
                    x, value = float(row[x_index]), float(row[value_index])
                except ValueError as exc:
                    raise ProfileError(f"invalid numeric cell in {path} at line {line}") from exc
                if not isfinite(x) or not isfinite(value):
                    raise ProfileError(f"non-finite cell in {path} at line {line}")
                rows.append((x, value))
        except ProfileError:
            # Preserve CSV structure errors ahead of column selection and numeric errors.
            for _ in records:
                pass
            raise
    if sort:
        rows.sort(key=lambda r: r[0])
    try:
        return Profile(tuple(r[0] for r in rows), tuple(r[1] for r in rows))
    except ProfileError as exc:
        raise ProfileError(f"{path}: {exc}; use --sort to reorder unsorted input") from exc


def _gap_exceeds_limit(left: float, right: float, max_gap: float | None) -> bool:
    if max_gap is None:
        return False
    gap = right - left
    if isfinite(gap) and isfinite(max_gap):
        # Subtraction can expose rounding of the endpoints, whose ULPs may be
        # larger than the gap's. Near the limit, compare the shortest round-trip
        # decimals exactly; the ULP bound only selects this comparison.
        roundoff = ulp(left) + ulp(right) + ulp(gap) + ulp(max_gap)
        if abs(gap - max_gap) <= roundoff:
            return Fraction(str(right)) - Fraction(str(left)) > Fraction(str(max_gap))
    return gap > max_gap


def sample(computed: Profile, x: float, max_gap: float | None = None) -> float | None:
    """Value only when supported by an exact node or an allowed interior segment.

    Max gap is in the reference coordinate units; a gap larger than it excludes
    interior query locations but retains exact computed nodes.
    """
    j = bisect_left(computed.x, x)
    if j < len(computed.x) and computed.x[j] == x:
        return computed.values[j]
    if j == 0 or j == len(computed.x):
        return None
    lo, hi = computed.x[j - 1], computed.x[j]
    if _gap_exceeds_limit(lo, hi, max_gap):
        return None
    t = (x - lo) / (hi - lo)
    return computed.values[j - 1] + t * (computed.values[j] - computed.values[j - 1])


def clamped_sample(computed: Profile, x: float) -> float:
    """Intentional baseline reproducing NumPy interp's default endpoint behavior."""
    v = sample(computed, x)
    if v is not None:
        return v
    return computed.values[0] if x < computed.x[0] else computed.values[-1]


def _interval_support(ref: Profile, computed: Profile,
                      max_gap: float | None) -> tuple[float | None, bool, bool]:
    start, end = ref.x[0], ref.x[-1]
    if start == end:
        return None, False, False
    # Halve coordinates before subtracting when the reference span would overflow.
    scale = 1.0 if isfinite(end - start) else 0.5
    ref_length = end * scale - start * scale
    length = 0.0
    gap_excluded = False
    for left, right in zip(computed.x, computed.x[1:]):
        overlap_start, overlap_end = max(left, start), min(right, end)
        if overlap_start >= overlap_end:
            continue
        if _gap_exceeds_limit(left, right, max_gap):
            gap_excluded = True
            continue
        length += overlap_end * scale - overlap_start * scale
    full = computed.x[0] <= start and end <= computed.x[-1] and not gap_excluded
    return (1.0 if full else min(1.0, length / ref_length)), full, gap_excluded


def audit(ref: Profile, computed: Profile, *, mode: str = "strict",
          max_gap: float | None = None, max_rmse: float | None = None) -> dict:
    if mode not in ("strict", "overlap"):
        raise ProfileError("mode must be 'strict' or 'overlap'")
    if max_gap is not None and (not isfinite(max_gap) or max_gap <= 0):
        raise ProfileError("max_gap must be positive and finite")
    if max_rmse is not None and (not isfinite(max_rmse) or max_rmse < 0):
        raise ProfileError("max_rmse must be nonnegative and finite")
    overlap_min = max(ref.x[0], computed.x[0])
    overlap_max = min(ref.x[-1], computed.x[-1])
    paired = [(x, value, v) for x, value in zip(ref.x, ref.values)
              if (v := sample(computed, x, max_gap)) is not None]
    n = len(paired)
    errors = [computed_value - reference_value for _, reference_value, computed_value in paired]
    full_samples = n == len(ref.x)
    interval_coverage, full_interval, gap_excluded = _interval_support(ref, computed, max_gap)
    full = full_samples and full_interval
    if not n:
        verdict = "NOT_EVALUABLE"
    elif not full and mode == "strict":
        verdict = "FAIL_INCOMPLETE_SUPPORT"
    elif not full:
        verdict = "OVERLAP_ONLY"
    elif max_rmse is None:
        verdict = "FULL_COVERAGE_NO_THRESHOLD"
    else:
        verdict = "PASS" if sqrt(sum(v*v for v in errors) / n) <= max_rmse else "FAIL_RMSE"
    messages = []
    if not full_samples:
        messages.append("Incomplete sample support: reported errors use only supported reference samples.")
    if interval_coverage is None:
        messages.append("A singleton reference is sample-only. Full-domain eligibility requires a positive-length reference interval.")
    elif not full_interval:
        messages.append("Incomplete interval support: full-domain eligibility requires coverage of the entire reference interval.")
    if gap_excluded:
        messages.append("A computed gap wider than --max-gap excludes part of the reference interval.")
    if max_gap is None:
        messages.append("Gap quality not checked: convex-hull interpolation may bridge sparse computed samples; use --max-gap.")
    return {
        "reference_samples": len(ref.x),
        "computed_samples": len(computed.x),
        "supported_reference_samples": n,
        "sample_coverage": n / len(ref.x),
        "full_sample_support": full_samples,
        "reference_domain": [ref.x[0], ref.x[-1]],
        "computed_domain": [computed.x[0], computed.x[-1]],
        "domain_intersection": [overlap_min, overlap_max] if overlap_min <= overlap_max else None,
        "interval_length_coverage": interval_coverage,
        "full_interval_support": full_interval,
        "gap_excludes_reference_interval": gap_excluded,
        "overlap_mae": sum(abs(v) for v in errors) / n if n else None,
        "overlap_rmse": sqrt(sum(v*v for v in errors) / n) if n else None,
        "full_domain_eligible": full,
        "mode": mode,
        "verdict": verdict,
        "warnings": messages,
    }


def scaled(profile: Profile, factor: float) -> Profile:
    if not isfinite(factor) or factor <= 0:
        raise ProfileError("coordinate scale must be a positive finite number")
    return Profile(tuple(x * factor for x in profile.x), profile.values)


def validate_units(ref_unit: str | None, computed_unit: str | None,
                   scale: float | None, *, kind: str) -> None:
    if (ref_unit is None) != (computed_unit is None):
        raise ProfileError(f"{kind}: supply both reference and computed unit labels, or neither")
    if ref_unit is not None and ref_unit != computed_unit and scale is None:
        raise ProfileError(f"{kind}: units differ; explicit --computed-coordinate-scale required for coordinates; field conversion is not automatic")
    if kind == "field" and scale is not None:
        raise ProfileError("field scaling is not supported")
