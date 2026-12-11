"""Independently reconstruct study coverage, fit, actions and losses from fixed-width NOAA data."""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
OFFSETS = (0, -1, 1, -2, 2)
DEPLOYABLE = ("uniform", "static", "calendar", "adaptive")


def read_sources(cache, partition, pins):
    for station in partition["stations"]:
        year = partition["year"]
        name = f"CRNH0203-{year}-{station}.txt"
        raw = (cache / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == pins[name], name
        days = defaultdict(list)
        for line in raw.decode("ascii").splitlines():
            end = datetime.strptime(line[20:28] + line[29:33], "%Y%m%d%H%M")
            start = end - timedelta(hours=1)
            assert start.minute == 0
            if start.year == year:
                days[start.date()].append((start.hour, Decimal(line[65:72])))
        bins = [(day, sorted(entries)) for day, entries in sorted(days.items())]
        yield station, {day: [int(t * 10) for _, t in entries] for day, entries in bins
                        if [hour for hour, _ in entries] == list(range(24))
                        and all(t != Decimal("-9999.0") for _, t in entries)}


def half_and_signal(day, temps, phase):
    half = "cold" if day.month in (1, 2, 3, 10, 11, 12) else "warm"
    slope = temps[phase + 8] - temps[phase + 4]
    signal = "flat" if -10 < slope < 10 else "rising" if slope > 0 else "falling"
    return half, signal


def loss(temps, phase, offset):
    sampled = list(temps[phase::4])
    sampled[3] = temps[phase + 12 + offset]
    return (max(temps) - min(temps)) - (max(sampled) - min(sampled))


def select(choices, groups, loss_function, minimum=1, min_sites=1, fallback=0):
    populated = [pool for pool in groups if pool]
    if len(populated) < min_sites or sum(map(len, populated)) < minimum:
        return fallback
    return min(choices, key=lambda option: mean(
        Fraction(sum(loss_function(series, option) for series in pool), len(pool)) for pool in populated))


def verify(cache, result_dir):
    protocol = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    pins = json.loads((HERE / "input-sha256.json").read_text(encoding="utf-8"))
    receipt = json.loads((result_dir / "results.json").read_text(encoding="utf-8"))
    development = dict(read_sources(cache, protocol["development"], pins))
    held = dict(read_sources(cache, protocol["confirmation"], pins))
    for label, cohort in (("development", development), ("confirmation", held)):
        expected = receipt["sources"][label]
        assert [len(dates) for dates in cohort.values()] == [x["complete_dates"] for x in expected]
        assert [x["sha256"] for x in expected] == [pins[x["file"]] for x in expected]
    phase = select(range(4), [list(days.values()) for days in development.values()],
                   lambda temps, p: loss(temps, p, 0))

    def select_shift(half=None, signal=None, fallback=0):
        groups = [[values for day, values in days.items()
                   if all(sought is None or sought == actual for sought, actual in
                          zip((half, signal), half_and_signal(day, values, phase)))]
                  for days in development.values()]
        return select(OFFSETS, groups, lambda temps, d: loss(temps, phase, d), 30, 2, fallback)

    static = select_shift()
    calendar = {half: select_shift(half, fallback=static) for half in ("warm", "cold")}
    adaptive = {half: {signal: select_shift(half, signal, calendar[half])
                       for signal in ("rising", "flat", "falling")} for half in calendar}
    assert receipt["policy"] == dict(phase=phase, static=static, calendar=calendar, adaptive=adaptive)
    with (result_dir / "daily.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    lookup = {(r["station"], r["date"]): r for r in rows}
    assert len(lookup) == len(rows) == receipt["scored_dates"] == sum(map(len, held.values()))

    totals = defaultdict(dict)
    for station, days in held.items():
        losses = defaultdict(list)
        for day, temps in days.items():
            row = lookup[station, day.isoformat()]
            half, signal = half_and_signal(day, temps, phase)
            assert row["season"] == half and int(row["range_dc"]) == max(temps) - min(temps)
            assert int(row["morning_change_dc"]) == temps[phase + 8] - temps[phase + 4]
            oracle = min(OFFSETS, key=lambda offset: loss(temps, phase, offset))
            shifts = (0, static, calendar[half], adaptive[half][signal], oracle)
            for method, shift in zip((*DEPLOYABLE, "oracle"), shifts, strict=True):
                value = loss(temps, phase, shift)
                assert int(row[f"{method}_delta_h"]) == shift
                assert int(row[f"{method}_loss_dc"]) == value >= 0
                losses[method].append(value)

        for method, values in losses.items():
            summary = receipt["stations"][station][method]
            n = len(values)
            p90 = sorted(values)[(9 * n + 9) // 10 - 1] / 10
            avg = mean(values) / 10
            assert summary["days"] == n and summary["p90_range_loss_c"] == p90
            totals[method][station] = round(avg, 4)
            assert summary["mean_range_loss_c"] == totals[method][station]
    assert receipt["site_equal_mean_loss_c"] == {m: round(mean(values.values()), 4)
                                                for m, values in totals.items()}
    print(f"Verified both cohorts, frozen policy, {len(rows) * 5:,} paired schedule losses "
          f"and {len(held) * 5} mean/P90 summaries from fixed-width raw data.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    verify(args.cache, args.results)
