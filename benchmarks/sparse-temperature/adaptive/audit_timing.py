"""Check raw NOAA interval labels and the causal clock against the frozen replay."""
import argparse
import csv
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent


def audit(cache, result_dir):
    pins = json.loads((HERE / "input-sha256.json").read_text(encoding="utf-8"))
    protocol = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    results = json.loads((result_dir / "results.json").read_text(encoding="utf-8"))
    phase = results["policy"]["phase"]
    decision = phase + 9
    assert decision < phase + 12 - 2
    clocks = {}
    raw_rows = 0
    for cohort in ("development", "confirmation"):
        partition = protocol[cohort]
        for station in partition["stations"]:
            name = f"CRNH0203-{partition['year']}-{station}.txt"
            raw = (cache / name).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == pins[name], name
            lookup = {}
            for line in raw.decode("ascii").splitlines():
                raw_rows += 1
                end = datetime.strptime(line[20:28] + line[29:33], "%Y%m%d%H%M")
                start = end - timedelta(hours=1)
                midpoint = end - timedelta(minutes=30)
                assert end.minute == 0 and (start.date(), start.hour) == (midpoint.date(), midpoint.hour)
                key = (start.date().isoformat(), start.hour)
                if key in lookup:
                    lookup[key] = None
                else:
                    lookup[key] = end
            if cohort == "confirmation":
                clocks[station] = lookup

    scored = 0
    methods = ("uniform", "static", "calendar", "adaptive", "oracle")
    with (result_dir / "daily.csv").open(newline="", encoding="utf-8") as stream:
        for record in csv.DictReader(stream):
            clock = clocks[record["station"]]
            date = record["date"]
            now = datetime.fromisoformat(date) + timedelta(hours=decision)
            assert clock[date, phase + 4] < now == clock[date, phase + 8]
            for method in methods:
                delta = int(record[f"{method}_delta_h"])
                assert -2 <= delta <= 2
                start = clock[date, phase + 12 + delta] - timedelta(hours=1)
                assert start > now
            scored += 1
    assert scored == results["scored_dates"]
    print(f"{len(pins)} source files and {raw_rows:,} raw rows: hour-start and midpoint bins agree.")
    print(f"{scored:,} held-out dates: second input ends {phase + 5:02}:00, third ends "
          f"{decision:02}:00, and earliest action starts {phase + 10:02}:00 LST.")
    print("Checked the observation clock; the oracle's action selection still uses hindsight.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    audit(args.cache, args.results)
