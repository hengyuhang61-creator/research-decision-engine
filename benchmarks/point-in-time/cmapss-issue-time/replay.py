#!/usr/bin/env python3
"""Reproduce the cutoff-only witness from NASA's unchanged C-MAPSS ZIP."""

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

DATA_SHA256 = "963b5e22825b34d8b21c69e1aeb4af3e647050eb672ee8834ba4b5d91d2de0f8"


def compute(archive):
    with ZipFile(archive) as source:
        (member,) = [name for name in source.namelist() if name.split("/")[-1] == "train_FD001.txt"]
        raw = source.read(member)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != DATA_SHA256:
        raise ValueError(f"Unexpected train_FD001.txt SHA-256: {digest}")

    cycles = defaultdict(list)
    for row in raw.splitlines():
        values = row.split()
        if values:
            if len(values) != 26:
                raise ValueError("Expected 26 FD001 columns per row")
            unit, cycle = map(int, values[:2])
            cycles[unit].append(cycle)
    if set(cycles) != set(range(1, 101)):
        raise ValueError("Expected 100 FD001 training units")

    results = []
    for unit, observed in sorted(cycles.items()):
        lifetime = len(observed)
        if observed != list(range(1, lifetime + 1)):
            raise ValueError(f"Noncontiguous cycles for unit {unit}")
        cutoff = 4 * lifetime // 5
        first = (5 * cutoff + 3) // 4
        last = (5 * (cutoff + 1) + 3) // 4 - 1
        predicted = (first + last) / 2
        if not first <= lifetime <= last or last - first not in (0, 1):
            raise ValueError(f"Invalid lifetime interval for unit {unit}")
        results.append({"unit": unit, "lifetime": lifetime, "cutoff": cutoff,
                        "first": first, "last": last, "prediction": predicted})

    unique = sum(row["first"] == row["last"] for row in results)
    rmse = math.sqrt(sum((row["prediction"] - row["lifetime"]) ** 2 for row in results) / len(results))
    return {"sha256": digest, "units": len(results), "rows": sum(map(len, cycles.values())),
            "unique": unique, "two": len(results) - unique, "rmse_cycles": rmse,
            "example": results[0], "records": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(compute(args.archive), indent=2)
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)

