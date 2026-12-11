"""Compare explicit quantitative claims and update only owned Markdown lines."""
from decimal import Decimal
from fractions import Fraction
import re

from .io import ID


def _label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 240 or not value.isprintable():
        raise ValueError("Expected a short, printable label")
    return value


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected a JSON number")
    n = Decimal(str(value))
    if not n.is_finite():
        raise ValueError("Nonfinite claim value")
    return Decimal(0) if not n else n


def _describe(item):
    required = {"estimate", "reference", "unit", "comparison", "method", "source"}
    if not isinstance(item, dict) or set(item) != required:
        raise ValueError(f"Provide exactly {sorted(required)} for each claim")
    for key in required - {"estimate", "reference"}:
        _label(item[key])
    point, ref = map(_number, (item["estimate"], item["reference"]))
    direction = "above" if point > ref else "below" if point < ref else "at"
    return direction, (f"{item['comparison']} ({item['method']}): {point} {item['unit']}, "
                       f"{direction} the reference of {ref} {item['unit']}.")


def compare_claims(before, after):
    """Audit point estimates against a reference in the same units. No significance test.

    Bind each stable ID to estimate, reference, unit, comparison, method and source.
    Change comparison when changing the population, outcome, group order or controls.
    A changed method can reverse the displayed direction without refuting the old estimate.
    """
    for snapshot in (before, after):
        if not isinstance(snapshot, dict) or any(not isinstance(k, str) or not ID.fullmatch(k) for k in snapshot):
            raise ValueError("Expected a mapping of stable claim IDs")
    changes = {}
    for key in sorted(before.keys() | after.keys()):
        old, new = before.get(key), after.get(key)
        prior, original = _describe(old) if key in before else (None, None)
        now, line = _describe(new) if key in after else (None, None)
        changed = sorted(k for k in old if old[k] != new[k]) if old and new else []
        if old is None:
            action = "added"
        elif new is None:
            action = "withdrawn"
        elif {"comparison", "unit", "reference"}.intersection(changed):
            action = "redefined"
        elif prior != now:
            action = "threshold_crossing" if "at" in (prior, now) else "direction_reversed"
        elif changed:
            action = "revised"
        else:
            action = "unchanged"
        changes[key] = dict(action=action, changed=changed, previous=original, current=line,
                            previous_direction=prior, direction=now,
                            review=action != "unchanged")
    return changes


def _line(key, sentence):
    # Keep labels literal in Markdown, including embedded HTML and link punctuation.
    escaped = re.sub(r"([&<>\\*_\x60\[\]$|~])", r"\\\1", sentence)
    return f"{escaped} <!-- rde:{key} -->"


def revise_markdown(before, after, draft=None):
    """Return a new draft, rejecting missing, duplicated or edited managed lines.

    Omit draft to create an initial fragment from after. Supply the exact unmodified
    before snapshot and a draft for subsequent revisions. Review unbound prose separately.
    """
    changes = compare_claims(before, after)
    if draft is None:
        if before:
            raise ValueError("Supply the previous draft for a revision")
        return "\n\n".join(_line(k, c["current"]) for k, c in changes.items()) + "\n"
    lines = draft.splitlines(keepends=True)
    seen = set()
    for i, raw in enumerate(lines):
        if "<!-- rde:" not in raw:
            continue
        match = re.search(r"<!-- rde:([^ ]+) -->", raw)
        key = match[1] if match else None
        body = raw.rstrip("\r\n")
        if key not in before or key in seen or body != _line(key, changes[key]["previous"]):
            raise ValueError(f"Conflicting managed line {i+1}")
        seen.add(key)
        current = changes[key]["current"]
        if changes[key]["action"] == "redefined":
            raise ValueError(f"Review changed comparison, reference or units for {key} before rebinding")
        lines[i] = (_line(key, current) if current else "") + raw[len(body):]
    if seen != before.keys():
        raise ValueError("Missing managed lines")
    for key in sorted(after.keys() - before.keys()):
        lines.append("\n\n" + _line(key, changes[key]["current"]) + "\n")
    return "".join(lines)


def standardize(rows, group, control):
    """Compute crude and directly standardized rate differences in percentage points.

    Supply group,stratum,events,total records. Both groups must cover every stratum.
    Return pooled, equal and group-specific target mixes, with leave-one-out sensitivity.
    """
    if _label(group) == _label(control):
        raise ValueError("Choose two different groups")
    cells = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"group", "stratum", "events", "total"}:
            raise ValueError("Expected group, stratum, events, total")
        g, s = _label(row["group"]), _label(row["stratum"])
        if g not in (group, control) or (g, s) in cells:
            raise ValueError("Unexpected group or duplicate cell")
        pair = []
        for x in (row["events"], row["total"]):
            if type(x) not in (str, int) or not re.fullmatch(r"[0-9]{1,12}", str(x)):
                raise ValueError("Expected integer counts of up to 12 digits")
            pair.append(int(x))
        e, n = pair
        if not 0 <= e <= n or not n:
            raise ValueError("Expected 0 <= events <= total with positive denominator")
        cells[g, s] = e, n
    strata = sorted({s for _, s in cells})
    if not 2 <= len(strata) <= 100 or len(cells) != 2 * len(strata):
        raise ValueError("Need two complete groups across 2–100 strata")

    def aggregate(g):
        return Fraction(sum(cells[g, s][0] for s in strata), sum(cells[g, s][1] for s in strata))

    diffs = {s: 100 * (Fraction(*cells[group, s]) - Fraction(*cells[control, s])) for s in strata}
    weights = {s: cells[group, s][1] + cells[control, s][1] for s in strata}
    numerator = sum(weights[s] * diffs[s] for s in strata)
    total = sum(weights.values())
    result = {"crude": 100 * (aggregate(group) - aggregate(control)), "pooled": numerator / total,
              "equal": sum(diffs.values()) / len(strata)}
    for label, g in (("group", group), ("control", control)):
        result[label] = sum(cells[g, s][1] * diffs[s] for s in strata) / sum(cells[g, s][1] for s in strata)
    return dict(group=group, control=control, total=total, unit="percentage points",
                estimates={k: float(v) for k, v in result.items()},
                strata=[dict(name=s, difference=float(diffs[s]), weight=weights[s]/total,
                             without=float((numerator - weights[s]*diffs[s])/(total - weights[s])))
                        for s in strata])
