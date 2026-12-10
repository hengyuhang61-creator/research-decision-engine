# Forecast leakage in hourly bicycle demand

Can a chronological holdout identify an operationally unusable forecast? Use the UCI Capital Bikeshare archive to test three feature sets with the same linear model and matched test hours.

## Replay

Download the [UCI ZIP](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip) and run:

```sh
python -m pip install "scikit-learn>=1.6,<2" "matplotlib>=3.9,<4"
python replay.py bike-sharing-dataset.zip run
```

The reference environment used scikit-learn 1.10.0 and Matplotlib 3.11.2. The program writes the input digest, measured MAE and RMSE, prediction rows and an editable SVG to a new directory. The numbers below are rounded for display. [UCI dataset and field definitions](https://doi.org/10.24432/C5W894) · [scikit-learn on lagged features and time splits](https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html)

## Results

The forecast is issued at the start of the target hour. The model trains on 8,584 hours in 2011 and evaluates on the same 8,719 hours in 2012 across all three arms. It excludes 76 archive hours without the immediately preceding hour. The chronological split is fixed, and the calendar encoding is fitted on training data.

| Features | MAE (rentals/hour) | RMSE (rentals/hour) | Operational interpretation |
| --- | ---: | ---: | --- |
| Calendar | 119.37 | 167.21 | Available at issue |
| Calendar and prior-hour total | 57.34 | 87.03 | Depends on immediately available prior-hour counts |
| Calendar and same-hour casual and registered counts | 0.00 | 0.00 | These two counts sum to the target for every archive row |

![Editable SVG bar chart of the three holdout errors](forecast-errors.svg)

At the first 2012 forecast origin, removing the target hour and all later rows leaves the prior-hour input unchanged. Increasing the target-hour casual count by 100 in an isolated replay also leaves that input unchanged, while the model input using target components changes. This witness checks a property of the named feature at one issue time. The retrospective archive does not establish real reporting latency. The use of the prior-hour total therefore remains conditional. The gap between the two eligible specifications is a descriptive result for one city and split.

For manuscript use, explain the target identity and availability first, then report the common holdout and units. A prospective replay with station timestamps and release logs would test whether the prior-hour input arrives on time.
