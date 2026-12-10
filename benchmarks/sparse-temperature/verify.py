"""Recalculate released result from fixed-width data and the emitted schedule CSV."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path


def verify(cache, results):
    receipt = json.loads((results / "results.json").read_text())
    inputs = {}
    for entry in receipt["sources"]:
        if entry["cohort"] != "held_out":
            continue
        filename = entry["file"]
        lookup = {}
        for line in (cache / filename).read_text(encoding="ascii").splitlines():
            stamp = datetime.strptime(line[20:28] + line[29:33], "%Y%m%d%H%M")
            mid = stamp - timedelta(minutes=30)
            lookup[(mid.date().isoformat(), mid.hour)] = Decimal(line[65:72])
        inputs[filename.removeprefix("CRNH0203-2025-").removesuffix(".txt")] = lookup

    losses = defaultdict(list)
    with (results / "daily-errors.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            station, day, method = row["station"], row["date"], row["method"]
            values = [inputs[station][day, hour] for hour in range(24)]
            hours = {int(hour) for hour in row["hours"].split()}
            assert len(hours) == 6 and min(values) != Decimal("-9999.0")
            observed = [values[hour] for hour in hours]
            value = max(values) - min(values) - (max(observed) - min(observed))
            assert value * 10 == int(row["error"])
            losses[station, method].append(value)

    for (station, method), values in losses.items():
        result = receipt["held_out_stations"][station][method]
        assert len(values) == result["days"]
        assert round(sum(values) / len(values), 4) == Decimal(str(result["mean_range_loss_c"]))
        rank = (9 * len(values) + 9) // 10
        assert sorted(values)[rank - 1] == Decimal(str(result["p90_range_loss_c"]))
    print(f"Verified {sum(map(len, losses.values()))} daily schedule errors and {len(losses)} station summaries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    verify(args.cache, args.results)
