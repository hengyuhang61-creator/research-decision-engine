"""Fit and replay a six-reading, one-slot USCRN sampling policy."""
import argparse
import calendar
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from replay import SPEC, errors, read_days, retrieve, summarize  # noqa: E402

DELTAS = (0, -1, 1, -2, 2)
SEASONS = ("cold", "warm")
TRENDS = ("falling", "flat", "rising")
METHODS = ("uniform", "static", "calendar", "adaptive", "oracle")


def load_cohort(spec, cache, pins):
    year = spec["year"]
    stations, sources = {}, []
    for station in spec["stations"]:
        path, source = retrieve(SPEC["source"], year, station, cache, pins)
        _, days = read_days(path, year)
        if not days:
            raise ValueError(f"No complete local dates in {path}")
        stations[station] = days
        sources.append(dict(source, complete_dates=len(days),
                            excluded_dates=365 + calendar.isleap(year) - len(days)))
    return stations, sources


def season(day):
    return "warm" if 4 <= day.month <= 9 else "cold"


def trend(change):
    if change <= -10:
        return "falling"
    if change >= 10:
        return "rising"
    return "flat"


def actions_for_day(policy, half_year, earlier_reading, latest_reading):
    """Plan the fourth hour from completed, budgeted readings in tenths of a degree."""
    state = trend(latest_reading - earlier_reading)
    return {"uniform": 0, "static": policy["static"], "calendar": policy["calendar"][half_year],
            "adaptive": policy["adaptive"][half_year][state]}


def hours(phase, delta):
    return (phase, phase + 4, phase + 8, phase + 12 + delta, phase + 16, phase + 20)


def candidate_errors(values, phase):
    return {delta: errors(values, hours(phase, delta)) for delta in DELTAS}


def site_equal_losses(by_station, candidates):
    return {action: mean(Fraction(sum(losses[action] for losses in rows), len(rows))
                         for rows in by_station if rows) for action in candidates}


def fit(stations):
    phase_losses = site_equal_losses(
        [[{p: sum(errors(values, hours(p, 0))) for p in range(4)} for values in days.values()]
         for days in stations.values()], range(4))
    phase = min(phase_losses, key=phase_losses.get)
    records = [
        [(season(day), trend(values[phase + 8] - values[phase + 4]),
          {d: sum(parts) for d, parts in candidate_errors(values, phase).items()})
         for day, values in days.items()] for days in stations.values()
    ]

    def fit_delta(half_year=None, state=None, fallback=0):
        selected = [[losses for half, signal, losses in rows
                     if (half_year is None or half_year == half) and (state is None or state == signal)]
                    for rows in records]
        size = sum(map(len, selected))
        coverage = sum(bool(rows) for rows in selected)
        used_fallback = size < 30 or coverage < 2
        scores = site_equal_losses(selected, DELTAS) if size else {}
        action = fallback if used_fallback else min(scores, key=scores.get)
        return action, {"days": size, "stations": coverage, "used_fallback": used_fallback,
                        "candidate_mean_loss_c": {d: round(float(v / 10), 6) for d, v in scores.items()}}

    static, static_fit = fit_delta()
    policy = {"phase": phase, "static": static, "calendar": {}, "adaptive": {}}
    fitting = {"static": static_fit, "calendar": {}, "adaptive": {},
               "uniform_phase_mean_loss_c": {p: round(float(v / 10), 6) for p, v in phase_losses.items()}}
    for half in SEASONS:
        policy["calendar"][half], fitting["calendar"][half] = fit_delta(half, fallback=static)
        policy["adaptive"][half], fitting["adaptive"][half] = {}, {}
        for state in TRENDS:
            action, diagnostic = fit_delta(half, state, policy["calendar"][half])
            policy["adaptive"][half][state] = action
            fitting["adaptive"][half][state] = diagnostic
    return policy, fitting


def score(stations, policy):
    phase = policy["phase"]
    station_results, examples, rows = {}, [], []
    for station, days in stations.items():
        method_rows = {m: [] for m in METHODS}
        marginal_actions = {half: Counter() for half in SEASONS}
        marginal_costs = {half: Counter() for half in SEASONS}
        station_rows = []
        for day, values in days.items():
            half = season(day)
            prior, latest = values[phase + 4], values[phase + 8]
            actions = actions_for_day(policy, half, prior, latest)
            candidates = candidate_errors(values, phase)
            actions["oracle"] = min(candidates, key=lambda d: sum(candidates[d]))
            marginal_actions[half][actions["adaptive"]] += 1
            marginal_costs[half].update({d: sum(parts) for d, parts in candidates.items()})
            row = {"station": station, "date": day.isoformat(), "season": half,
                   "morning_change_dc": latest - prior, "range_dc": max(values) - min(values)}
            for method, delta in actions.items():
                high, low = candidates[delta]
                if high < 0 or low < 0:
                    raise ValueError("A subset cannot extend the full reference range")
                method_rows[method].append(dict(error=high + low, missed_high=high, missed_low=low))
                row[f"{method}_delta_h"] = delta
                row[f"{method}_loss_dc"] = high + low
            station_rows.append(row)
        results = {method: summarize(records) for method, records in method_rows.items()}
        for baseline in ("uniform", "static", "calendar"):
            differences = [r[f"{baseline}_loss_dc"] - r["adaptive_loss_dc"] for r in station_rows]
            results["adaptive"][f"wins_ties_losses_vs_{baseline}"] = [
                sum(d > 0 for d in differences), differences.count(0), sum(d < 0 for d in differences)]
        permuted_cost = 0
        for half in SEASONS:
            total = sum(marginal_actions[half].values())
            if total:
                permuted_cost += Fraction(sum(n * marginal_costs[half][d]
                                              for d, n in marginal_actions[half].items()), total)
        station_results[station] = dict(results, permuted_mean_loss_c=round(
            float(permuted_cost / (10 * len(days))), 6), adaptive_action_counts=marginal_actions)
        rows.extend(station_rows)
        if len(station_rows) > 1:
            contrast = lambda row: row["calendar_loss_dc"] - row["adaptive_loss_dc"]
            best, worst = max(station_rows, key=contrast), min(station_rows, key=contrast)
            for example in (best, worst):
                day = next(d for d in days if d.isoformat() == example["date"])
                examples.append(dict(example, temperature_dc=days[day]))
    return station_results, rows, examples


def paired_bootstrap(rows, baseline):
    from datetime import date

    rng = random.Random(20261211)
    sites = defaultdict(lambda: defaultdict(list))
    for row in rows:
        day_of_year = date.fromisoformat(row["date"]).timetuple().tm_yday
        sites[row["station"]][(day_of_year - 1) // 7].append(
            row[f"{baseline}_loss_dc"] - row["adaptive_loss_dc"])
    sites = [[(sum(values), len(values)) for values in blocks.values()] for blocks in sites.values()]
    gains = []
    for _ in range(2000):
        site_gains = []
        for blocks in sites:
            selected = rng.choices(blocks, k=len(blocks))
            site_gains.append(sum(gain for gain, _ in selected) / sum(n for _, n in selected))
        gains.append(mean(site_gains) / 10)
    gains.sort()
    return [round(gains[49], 6), round(gains[1949], 6)]


def practical_gate(station_results):
    comparisons = ("uniform", "calendar")
    sites = list(station_results.values())
    covered = all(site["adaptive"]["days"] >= 300 for site in sites)
    beneficial = sum(all(round(site[m]["mean_range_loss_c"] - site["adaptive"]["mean_range_loss_c"], 4)
                         >= 0.10 for m in comparisons) for site in sites)
    tail_ok = all(round(site["adaptive"]["p90_range_loss_c"] - site[m]["p90_range_loss_c"], 4)
                  <= 0.25 for site in sites for m in comparisons)
    return {"pass": covered and beneficial >= 4 and tail_ok, "complete_date_gate": covered,
            "sites_with_mean_gain_vs_both": beneficial, "p90_gate": tail_ok}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def run(cache, output):
    protocol = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    old_pins = json.loads((HERE / "input-sha256.json").read_text(encoding="utf-8"))
    development, dev_sources = load_cohort(protocol["development"], cache, old_pins)
    policy, fitting = fit(development)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "policy.json", policy)
    confirmation, held_sources = load_cohort(protocol["confirmation"], cache, old_pins)
    station_results, rows, examples = score(confirmation, policy)
    results = {
        "sources": {"development": dev_sources, "confirmation": held_sources},
        "policy": policy, "fitting": fitting, "scored_dates": len(rows), "stations": station_results,
        "site_equal_mean_loss_c": {m: round(mean(stats[m]["mean_range_loss_c"]
                                               for stats in station_results.values()), 4)
                                   for m in METHODS},
        "site_equal_permuted_mean_loss_c": round(mean(stats["permuted_mean_loss_c"]
                                                     for stats in station_results.values()), 6),
        "paired_block_interval_adaptive_gain_c": {m: paired_bootstrap(rows, m) for m in ("uniform", "calendar")},
        "practical_gate": practical_gate(station_results),
    }
    write_json(output / "results.json", results)
    write_json(output / "example-days.json", examples)
    with (output / "daily.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({k: v for k, v in results.items() if k not in ("sources", "fitting", "stations")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    run(args.cache, args.out)
