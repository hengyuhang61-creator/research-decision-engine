"""Evaluate forecast-time feature eligibility on the UCI Bike Sharing Dataset."""

import argparse
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

import matplotlib
from matplotlib import pyplot
import sklearn
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error


def read_hours(archive):
    with ZipFile(archive) as source, source.open("hour.csv") as content:
        rows = {}
        for row in csv.DictReader(TextIOWrapper(content, encoding="utf-8-sig")):
            date = datetime.fromisoformat(row["dteday"])
            hour = date.replace(hour=int(row["hr"]))
            if hour in rows:
                raise ValueError(f"Duplicate hour {hour}")
            counts = tuple(int(row[key]) for key in ("cnt", "casual", "registered"))
            if counts[0] != sum(counts[1:]):
                raise ValueError(f"Target components disagree at {hour}")
            rows[hour] = counts
    return rows


def features(hour, rows, use):
    result = {"hour": str(hour.hour), "weekday": str(hour.weekday()),
              "month": str(hour.month)}
    if use == "prior_hour":
        result["prior_total"] = rows[hour - timedelta(hours=1)][0]
    elif use == "same_hour_components":
        _, result["casual"], result["registered"] = rows[hour]
    return result


def replay(archive, output):
    rows = read_hours(archive)
    cutoff = datetime(2012, 1, 1)
    hours = sorted(hour for hour in rows if hour - timedelta(hours=1) in rows)
    train = [hour for hour in hours if hour < cutoff]
    test = [hour for hour in hours if hour >= cutoff]
    y_train = [rows[hour][0] for hour in train]
    y_test = [rows[hour][0] for hour in test]

    # The same holdout rows and model family isolate the change in feature availability.
    predictions = {}
    for use in ("calendar", "prior_hour", "same_hour_components"):
        encode = DictVectorizer(sparse=False)
        fit = encode.fit_transform(features(hour, rows, use) for hour in train)
        held_out = encode.transform(features(hour, rows, use) for hour in test)
        predictions[use] = LinearRegression().fit(fit, y_train).predict(held_out)

    issue = test[0]
    available = {hour: row for hour, row in rows.items() if hour < issue}
    changed = rows.copy()
    total, casual, registered = changed[issue]
    changed[issue] = (total + 100, casual + 100, registered)
    prior = features(issue, rows, "prior_hour")
    assert features(issue, available, "prior_hour") == prior
    assert features(issue, changed, "prior_hour") == prior
    assert features(issue, changed, "same_hour_components") != features(issue, rows, "same_hour_components")

    metrics = {
        "archive_sha256": sha256(archive.read_bytes()).hexdigest(),
        "versions": {"scikit-learn": sklearn.__version__, "matplotlib": matplotlib.__version__},
        "archive_hours": len(rows),
        "excluded_missing_previous_hour": len(rows) - len(hours),
        "train_hours": len(train),
        "test_hours": len(test),
        "train_range": [train[0].isoformat(), train[-1].isoformat()],
        "test_range": [test[0].isoformat(), test[-1].isoformat()],
        "forecast_origin_replay": {
            "hour": issue.isoformat(),
            "prior_hour_invariant_when_truncated": True,
            "prior_hour_invariant_when_target_component_changed": True,
            "same_hour_feature_changed": True,
            "casual_count_delta": 100,
        },
        "metrics_rentals_per_hour": {
            use: {"MAE": round(mean_absolute_error(y_test, fitted), 8),
                  "RMSE": round(root_mean_squared_error(y_test, fitted), 8)}
            for use, fitted in predictions.items()
        },
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    with (output / "hourly-predictions.csv").open("w", newline="", encoding="utf-8") as data:
        writer = csv.writer(data)
        writer.writerow(["hour", "observed", *predictions])
        for i, hour in enumerate(test):
            writer.writerow([hour.isoformat(), y_test[i], *(round(float(y[i]), 8) for y in predictions.values())])

    matplotlib.rcParams.update({"svg.fonttype": "none", "svg.hashsalt": "bike-sharing-forecast"})
    fig, ax = pyplot.subplots(figsize=(7.5, 3.0), layout="constrained")
    names = ["Calendar only", "Calendar + prior hour*", "Same-hour target components †"]
    errors = [row["MAE"] for row in metrics["metrics_rentals_per_hour"].values()]
    bars = ax.barh(names, errors, color=["#40617d", "#347c6d", "#b05a32"])
    ax.invert_yaxis()
    ax.set_xlim(0, max(errors) * 1.17)
    ax.bar_label(bars, fmt="%.2f", padding=4)
    ax.set_xlabel("Mean absolute error (rentals/hour)")
    ax.set_title(f"2012 holdout · {len(test):,} matched hours", loc="left")
    fig.savefig(output / "forecast-errors.svg", metadata={"Date": None})
    pyplot.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    replay(args.archive, args.output)
