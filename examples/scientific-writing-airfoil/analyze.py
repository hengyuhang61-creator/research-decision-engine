"""Frozen condition-group test of archived wind-tunnel sound levels."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np


source = Path(sys.argv[-1]) / "airfoil_self_noise.dat"
with source.open(encoding="utf8", newline="") as stream:
    reader = csv.reader(stream)
    expected = ["frequency", "attack-angle", "chord-length", "free-stream-velocity",
                "suction-side-displacement-thickness", "scaled-sound-pressure"]
    if next(reader) != expected:
        raise ValueError("Unexpected UCI input columns")
    rows = list(reader)
data = np.array(rows, dtype=float)
if data.ndim != 2 or data.shape[1] != len(expected) or not np.isfinite(data).all():
    raise ValueError("Expected complete finite numerical records")
if np.any(data[:, [0, 4]] <= 0):
    raise ValueError("Log-transformed inputs must be positive")

groups = [tuple(row[1:4]) for row in rows]
if len({tuple(map(float, group)) for group in groups}) != len(set(groups)):
    raise ValueError("Mixed source spellings for the same wind-tunnel condition")
test_groups = sorted(group for group in set(groups)
                     if int.from_bytes(sha256("|".join(group).encode()).digest()) % 5 == 0)
test = np.array([group in test_groups for group in groups])
train = ~test
train_groups = set(group for group, selected in zip(groups, train, strict=True) if selected)
assert not train_groups.intersection(test_groups) and train.any() and test.any()

target = data[:, 5]
mean = target[train].mean()
predictors = data[:, :5].copy()
predictors[:, [0, 4]] = np.log10(predictors[:, [0, 4]])

predictions = {"mean": np.full(test.sum(), mean)}
for key, columns in (("frequency-ridge", [0]), ("full-ridge", list(range(5)))):
    values = predictors[:, columns]
    spread = values[train].std(axis=0)
    if np.any(spread == 0):
        raise ValueError(f"{key}: training predictor has zero variance")
    values = (values - values[train].mean(axis=0)) / spread
    x = values[train]
    coefficient = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ (target[train] - mean))
    predictions[key] = mean + values[test] @ coefficient

metrics = {}


def metric(key, value, unit, statistic):
    metrics[key] = dict(value=value.item() if isinstance(value, np.generic) else value,
                        unit=unit, statistic=statistic)


metric("train-rows", train.sum(), "row", "count")
metric("test-rows", test.sum(), "row", "count")
metric("train-groups", len(train_groups), "condition", "count")
metric("test-groups", len(test_groups), "condition", "count")
metric("duplicate-rows", len(rows) - len(set(map(tuple, rows))), "row", "identical source records beyond first")
condition_ids = {group: i for i, group in enumerate(test_groups, 1)}
ids = np.array([condition_ids[group] for group, selected in zip(groups, test, strict=True) if selected])
counts = Counter(ids.tolist())
condition_data = {"condition": list(condition_ids.values()), "rows": [counts[i] for i in condition_ids.values()]}
for key, values in predictions.items():
    errors = values - target[test]
    metric(key + "-mae", np.abs(errors).mean(), "dB", "pooled test mean absolute error")
    metric(key + "-rmse", np.sqrt(np.mean(errors**2)), "dB", "pooled test root mean square error")
    condition_data[key] = [np.abs(errors[ids == i]).mean().item() for i in condition_ids.values()]

Path("metrics.json").write_text(json.dumps({"metrics": metrics, "numpy": np.__version__}, indent=2), encoding="utf8")
with Path("condition-errors.csv").open("w", encoding="utf8", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["condition", *expected[1:4], "rows", *predictions.keys()])
    for group, index in condition_ids.items():
        writer.writerow([index, *group, counts[index], *(condition_data[key][index - 1] for key in predictions)])
Path("figure-data.json").write_text(json.dumps(condition_data, indent=2), encoding="utf8")
