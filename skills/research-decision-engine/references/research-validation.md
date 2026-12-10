# Decide what a scientific score supports

## CFD and experimental profiles

Before computing an error, identify the quantity and component, units, normalization, coordinate origin and direction, station, averaging method and operating conditions for both sources. Keep the physical definitions beside the data. Report the number of supported reference points and the supported coordinate span separately. A point can be available while the interval to its neighbor crosses a gap. Check interior gaps and the common support before interpolation. If only a subset is supported, name it when reporting any overlap-only error. For a saved CSV or Tecplot comparison, search the RDE repository for `cfd-profile-audit` and use its `audit` entry point.

## Solver results

Write down what the numerical result is meant to demonstrate. Retain solver settings, the actual controls read back from the native run, relevant monitor histories and the data-extraction convention. Check a known result and a case that changes the proposed inference, such as a compatible variation in sampling, coordinate frame or boundary response. A numerical residual measures the declared solver criterion. Physical agreement requires comparable measurements or an explicitly scoped reference. The RDE repository's SolverFails casebook provides runnable examples of failures in those links.

## Predictive studies

Declare the forecast origin, horizon, target construction, unit of independence and the operational arrival time of each source. Walk through a single training and test row from source records to features. Check every parent of derived inputs, including resampling, interpolation, scaling and target components. Fit learned transformations inside the training partition. Check both the temporal split and the meaning of each input. Use a plausible baseline on the same held-out rows. Use [Feast historical retrieval](https://docs.feast.dev/getting-started/concepts/point-in-time-joins) if it matches how source events are made available. Use scikit-learn's [pipeline and leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage) for learned preprocessing. An as-of join on a derived table depends on that table's upstream time provenance.

Replay at a fixed forecast origin with a source truncated there or with a controlled change after it. The eligible features should remain identical. Unknown release or publication times leave the corresponding availability unresolved. Report what was actually tested, including any train/test assumptions and comparison population. See the point-in-time witness in the RDE repository for interpolation and delayed-arrival examples.
