# Point-in-time feature witness

An exact join on a 17:10 feature label is not proof that the feature was
available at 17:10. If the 17:10 value was interpolated using 18:00 weather,
changing the 18:00 input changes the earlier feature even when the join is
exact or backward on the **already interpolated** table.

From the repository root, run this offline with Python 3.12 (standard library only):

```sh
python benchmarks/point-in-time/test_availability.py -v
```

The manufactured test moves the 18:00 reading by +0.60. The retrospective
17:10 feature changes by +0.10, but the point-in-time feature does not. It
also verifies that a delayed 18:00 observation cannot be used at 18:07 and
becomes eligible at its declared 18:08 arrival, while unknown arrival or no
eligible observation produces no feature.

For a real forecasting workflow, retain each original input's observation
time and earliest usable time (including upstream parents and publication or
ingestion delay). Within the relevant source and entity, select the latest
eligible observation, set a suitable staleness policy, and replay with a
truncated or perturbed future input. Unknown provenance does not become a
pass. A forecast already issued at prediction time is a different source
from a future observation.

Inspired by the [UCI Appliances Energy Prediction archive](https://archive.ics.uci.edu/dataset/374/appliances-energy-prediction),
which documents interpolation of hourly weather. This witness is a
synthetic regression, not a claim about the archive's publication latency,
forecast performance, or suitability for its original retrospective purpose.

The [UCI Bike Sharing example](../../examples/bike-sharing-forecast) applies the forecast-origin question to real rows. It measures how a target-component leak affects a chronological holdout and retains the editable figure and replay code.
