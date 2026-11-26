from collections import defaultdict
from itertools import combinations, product
from statistics import mean, stdev


def _dominates(first, second, objectives):
    differences = []
    for objective in objectives:
        key = objective["metric"]
        direction = 1 if objective["direction"] == "min" else -1
        differences.append(direction * (first[key] - second[key]))
    return all(value <= 0 for value in differences) and any(value < 0 for value in differences)


def _weighted_ranks(groups, objectives):
    weights = {item["metric"]: item.get("weight", 1) for item in objectives}
    if not weights or not sum(weights.values()) or not groups:
        return []
    spans = {key: (min(row[key] for row in groups.values()), max(row[key] for row in groups.values()))
             for key in weights}
    ranks = []
    for configuration, metrics in groups.items():
        value = 0
        for objective in objectives:
            key = objective["metric"]
            lower, upper = spans[key]
            if upper == lower:
                continue
            loss = ((metrics[key] - lower) if objective["direction"] == "min" else
                    (upper - metrics[key])) / (upper - lower)
            value += weights[key] * loss
        ranks.append({"configuration": configuration, "normalized_weighted_loss": value / sum(weights.values())})
    return sorted(ranks, key=lambda row: (row["normalized_weighted_loss"], row["configuration"]))


def _complete_factorial(plan, complete):
    design = plan["design"]
    axes = design["axes"]
    if (design["kind"] != "factorial" or not axes
            or len(complete) != design["candidate_configurations"]):
        return None
    by_cell = {}
    controls = set()
    for rows in complete.values():
        branch = rows[0]
        values = branch["decisions"]
        if any(name not in values for name in axes):
            return None
        cell = tuple(values[name] for name in axes)
        if cell in by_cell:
            return None
        controls.add((branch["capability"], tuple(sorted((key, value) for key, value in values.items()
                                                         if key not in axes))))
        by_cell[cell] = rows
    if len(controls) != 1 or set(by_cell) != set(product(*axes.values())):
        return None
    return by_cell


def _effects(plan, complete, metrics):
    cells = _complete_factorial(plan, complete)
    if cells is None:
        return None
    axes = plan["design"]["axes"]
    effects = {}
    for metric in metrics:
        averages = {cell: mean(row["result"]["metrics"][metric] for row in rows)
                    for cell, rows in cells.items()}
        marginal = {}
        for index, (axis, levels) in enumerate(axes.items()):
            marginal[axis] = [{"level": level, "mean": mean(value for cell, value in averages.items()
                                                             if cell[index] == level)} for level in levels]
        interactions = []
        for (i, name_a), (j, name_b) in combinations(enumerate(axes), 2):
            steps_a, steps_b = axes[name_a], axes[name_b]
            for a1 in steps_a[1:]:
                for b1 in steps_b[1:]:
                    def cell_mean(a, b):
                        return mean(value for cell, value in averages.items() if cell[i] == a and cell[j] == b)

                    a0, b0 = steps_a[0], steps_b[0]
                    contrast = cell_mean(a1, b1) - cell_mean(a1, b0) - cell_mean(a0, b1) + cell_mean(a0, b0)
                    interactions.append({"axes": [name_a, name_b], "baseline": [a0, b0],
                                         "levels": [a1, b1], "difference_of_differences": contrast})
        effects[metric] = {"marginal_means": marginal,
                           "sensitivity_range": {axis: max(row["mean"] for row in values) -
                                                 min(row["mean"] for row in values)
                                                 for axis, values in marginal.items()},
                           "two_factor_contrasts": interactions}
    return effects


def summarize(study):
    """Compute descriptive effects from comparable branches and report excluded failures."""
    plan = study["plan"]
    grouped = defaultdict(list)
    for branch in study["branches"]:
        grouped[branch["configuration"]].append(branch)
    expected_reps = plan["design"]["repetitions"]
    complete = {name: rows for name, rows in grouped.items() if len(rows) == expected_reps and
                all(row["runtime"] == "passed" and all(row["quantitative_checks"].values()) for row in rows)}
    metric_sets = [set(row["result"]["metrics"]) for rows in complete.values() for row in rows]
    metrics = sorted(set.intersection(*metric_sets)) if metric_sets else []
    groups = {}
    dispersion = {}
    costs = {}
    for name, rows in complete.items():
        groups[name] = {}
        dispersion[name] = {}
        costs[name] = {"mean_wall_seconds": mean(row["wall_seconds"] for row in rows),
                       "observations": len(rows)}
        for metric in metrics:
            values = [row["result"]["metrics"][metric] for row in rows]
            groups[name][metric] = mean(values)
            dispersion[name][metric] = stdev(values) if len(values) > 1 else None
    objectives = plan["objectives"]
    if {objective["metric"] for objective in objectives} - set(metrics):
        objectives = []
    frontier = [name for name, values in groups.items()
                if objectives and not any(_dominates(other, values, objectives) for other in groups.values())]
    return {"study": plan["id"], "design": plan["design"], "observations": len(study["branches"]),
            "complete_configurations": sorted(complete),
            "excluded_configurations": sorted(grouped.keys() - complete.keys()),
            "mean_metrics": groups, "sample_sd": dispersion, "observed_cost": costs,
            "pareto_front": frontier, "weighted_ranks": _weighted_ranks(groups, objectives),
            "factorial_effects": _effects(plan, complete, metrics),
            "interpretation": "Descriptive within the frozen design. No population inference or physical validation."}
