# Can the forecast time reveal the failure time?

A point-in-time audit can pass every sensor timestamp and still leak the target through the rule that chooses when to issue a forecast. This small witness uses the original NASA C-MAPSS FD001 training archive. It deliberately chooses each simulated engine's forecast time from its eventual life, then reconstructs that life without reading any sensor value or training a model.

## Run the witness

Download [`CMAPSSData.zip` from NASA](https://data.nasa.gov/docs/legacy/CMAPSSData.zip), then use Python 3.9+ and its standard library.

```console
python replay.py CMAPSSData.zip --output results.json
```

The script verifies the exact `train_FD001.txt` SHA-256, the 100 unit identifiers and the contiguous cycle sequences. It reports the allowed lifetime interval and midpoint for each unit. The expected summary is 62 unique lifetimes, 38 two-candidate lifetimes and an RMSE of approximately 0.308221 cycles over 100 simulated trajectories.

## How the shortcut works

For a lifetime of `T` cycles, define the forecast issue time `t = floor(4*T/5)`. The resulting `t` confines the lifetime to the closed integer interval `[ceil(5*t/4), ceil(5*(t+1)/4)-1]`. Unit 1 has `t = 153`; the interval is `[192, 192]`. For the 38 two-candidate cases, the midpoint is 0.5 cycles away from either possible integer. This yields `sqrt(38 * 0.5**2 / 100)`.

The 80% rule is an intentionally invalid retrospective convention when the issue time or window length is visible. NASA did not specify this convention for deployment. The result is a deterministic leakage witness on simulation data. It measures neither prediction skill nor the prevalence of this defect in published work. For an operational forecast, fix the issue policy in advance using information available then, and separately check the availability of features and training labels.

Related evidence: [NASA data card](https://catalog.data.gov/dataset/cmapss-jet-engine-simulated-data), [the RDE point-in-time feature witness](https://github.com/hengyuhang61-creator/research-decision-engine/pull/3), and [an interactive demonstration of a distinct cross-split window-overlap failure](https://engine-split-lab.lacydrum129.chatgpt.site/).
