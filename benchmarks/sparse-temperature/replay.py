"""Replay an equal-budget USCRN daily-temperature sampling experiment."""
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
METHODS = ("uniform", "fixed-clusters", "solar-clusters", "solar-spread")


def read_days(path, year):
    by_day = defaultdict(dict)
    metadata = set()
    bad_days = set()
    for line in path.read_text(encoding="ascii").splitlines():
        fields = line.split()
        utc = datetime.strptime(fields[1] + fields[2], "%Y%m%d%H%M")
        local = datetime.strptime(fields[3] + fields[4], "%Y%m%d%H%M")
        metadata.add((fields[0], float(fields[6]), float(fields[7]),
                      (local - utc).total_seconds() / 3600))
        midpoint = local - timedelta(minutes=30)
        day, hour = midpoint.date(), midpoint.hour
        if day.year != year:
            continue
        temperature = round(10 * float(fields[9]))
        if hour in by_day[day] or temperature == -99990:
            bad_days.add(day)
        by_day[day][hour] = temperature
    assert len(metadata) == 1, f"Inconsistent station metadata: {metadata}"
    info, = metadata
    days = {
        day: tuple(values[hour] for hour in range(24))
        for day, values in sorted(by_day.items())
        if len(values) == 24 and day not in bad_days
    }
    return info, days


def solar_hours(day, lon, lat, utc_offset):
    """Approximate sunrise and solar noon in local standard time."""
    angle = 2 * math.pi * (day.timetuple().tm_yday - 81) / 365.2422
    declination = math.radians(23.44 * math.sin(angle))
    lat = math.radians(lat)
    cosine = (math.sin(math.radians(-0.833)) - math.sin(lat) * math.sin(declination))
    cosine /= math.cos(lat) * math.cos(declination)
    half_day = math.degrees(math.acos(max(-1, min(1, cosine)))) / 15
    noon = 12 + utc_offset - lon / 15
    return noon - half_day, noon


def midpoint_bin(clock_hour):
    return max(0, min(23, math.floor(clock_hour)))


def schedules(day, info, phase):
    _, lon, lat, utc_offset = info
    dawn, noon = solar_hours(day, lon, lat, utc_offset)
    cold, hot = midpoint_bin(dawn + 0.5), midpoint_bin(noon + 3)
    solar = {cold, hot}
    clustered = tuple(sorted((cold - 1, cold, cold + 1, hot - 1, hot, hot + 1)))
    while len(solar) < 6:
        # Fill the largest circular gap first. Break ties towards earlier hours.
        hour = max(set(range(24)) - solar, key=lambda h: (
            min(min(abs(h - j), 24 - abs(h - j)) for j in solar), -h))
        solar.add(hour)
    hours = {
        "uniform": tuple(range(phase, 24, 4)),
        "fixed-clusters": (5, 6, 7, 14, 15, 16),
        "solar-clusters": clustered,
        "solar-spread": tuple(sorted(solar)),
    }
    assert all(len(set(h)) == 6 and min(h) >= 0 and max(h) < 24 for h in hours.values())
    return hours


def errors(values, hours):
    sparse = [values[h] for h in hours]
    return max(values) - max(sparse), min(sparse) - min(values)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def retrieve(source, year, station, data_dir, pins):
    name = f"CRNH0203-{year}-{station}.txt"
    url = f"{source}{year}/{name}"
    path = data_dir / name
    if not path.exists():
        with urlopen(url, timeout=60) as response:
            content = response.read()
        if pins and hashlib.sha256(content).hexdigest() != pins[name]:
            raise ValueError(f"Source changed: {url}")
        path.write_bytes(content)
    checksum = digest(path)
    if pins and checksum != pins[name]:
        raise ValueError(f"Source changed: {path}")
    return path, {"file": name, "url": url, "sha256": checksum}


def summarize(rows):
    total = sorted(row["error"] for row in rows)
    return {
        "days": len(rows),
        "mean_range_loss_c": round(mean(total) / 10, 4),
        "p90_range_loss_c": total[math.ceil(0.9 * len(total)) - 1] / 10,
        "mean_missed_high_c": round(mean(row["missed_high"] for row in rows) / 10, 4),
        "mean_missed_low_c": round(mean(row["missed_low"] for row in rows) / 10, 4),
    }


def run(data_dir, output):
    pins_file = HERE / "input-sha256.json"
    pins = json.loads(pins_file.read_text(encoding="utf-8")) if pins_file.exists() else {}
    manifest, development, held = [], {}, {}
    for cohort, spec in SPEC["cohorts"].items():
        for station in spec["stations"]:
            path, receipt = retrieve(SPEC["source"], spec["year"], station, data_dir, pins)
            info, days = read_days(path, spec["year"])
            receipt.update(cohort=cohort, rows=sum(1 for _ in path.open(encoding="ascii")),
                           complete_days=len(days))
            manifest.append(receipt)
            (development if cohort == "development" else held)[station] = (info, days)

    phases = {
        phase: round(mean(mean(sum(errors(x, range(phase, 24, 4))) / 10
                               for x in days.values())
                          for _, days in development.values()), 10)
        for phase in range(4)
    }
    phase = min(phases, key=phases.get)
    all_rows, station_results, cases = [], {}, []
    for station, (info, days) in held.items():
        by_method = defaultdict(list)
        for day, values in days.items():
            first_high, first_low = values.index(max(values)), values.index(min(values))
            off_window = first_high < 6 or first_high >= 20 or 10 <= first_low <= 18
            season = "warm" if 4 <= day.month <= 9 else "cold"
            plans = schedules(day, info, phase)
            day_losses = {}
            for method, hours in plans.items():
                high, low = errors(values, hours)
                assert high + low == max(values) - min(values) - (
                    max(values[h] for h in hours) - min(values[h] for h in hours))
                row = dict(station=station, date=day.isoformat(), method=method, season=season,
                           off_window=int(off_window), hours=" ".join(map(str, hours)),
                           missed_high=high, missed_low=low, error=high + low)
                day_losses[method] = (high + low) / 10
                by_method[method].append(row)
                all_rows.append(row)
            cases.append(dict(station=station, date=day.isoformat(), values=[x / 10 for x in values],
                              hours=plans, losses=day_losses, off_window=off_window))
        station_results[station] = {method: summarize(rows) for method, rows in by_method.items()}
        for method, rows in by_method.items():
            ref = [row["error"] for row in by_method["uniform"]]
            paired = [row["error"] - base for row, base in zip(rows, ref, strict=True)]
            station_results[station][method]["better_tied_worse_days"] = [
                sum(x < 0 for x in paired), sum(x == 0 for x in paired), sum(x > 0 for x in paired)]
    grouped = {(season, off_window): [r for r in all_rows if r["season"] == season and
                                      r["off_window"] == off_window]
               for season in ("cold", "warm") for off_window in (0, 1)}
    summary = {
        "sources": manifest,
        "development_uniform_phase_mean_losses_c": phases,
        "selected_uniform_phase": phase,
        "held_out_stations": station_results,
        "station_equal_mean_loss_c": {
            method: round(mean(x[method]["mean_range_loss_c"] for x in station_results.values()), 4)
            for method in METHODS},
        "diagnostics_pooled_days": {
            f"{season}-{'off-window' if off else 'typical'}": {
                method: summarize([r for r in rows if r["method"] == method])
                for method in METHODS}
            for (season, off), rows in grouped.items() if rows},
        "practical_threshold_pass": {
            method: (
                sum(round(x["uniform"]["mean_range_loss_c"] - x[method]["mean_range_loss_c"], 4)
                    >= 0.25 for x in station_results.values()) >= 3
                and all(round(x[method]["p90_range_loss_c"] - x["uniform"]["p90_range_loss_c"], 2)
                        <= 0.5 for x in station_results.values()))
            for method in METHODS[1:]},
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with (output / "daily-errors.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    # Two illustrative days per site, selected by declared contrast, not the aggregate score.
    examples = []
    for station in held:
        candidates = [c for c in cases if c["station"] == station]
        contrast = lambda c: c["losses"]["uniform"] - c["losses"]["solar-clusters"]
        examples.extend([max(candidates, key=contrast), min(candidates, key=contrast)])
    (output / "example-days.json").write_text(json.dumps(examples, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: val for key, val in summary.items() if key != "sources"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path("uscrn-cache"))
    parser.add_argument("--out", type=Path, default=Path("uscrn-results"))
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    run(args.cache, args.out)
