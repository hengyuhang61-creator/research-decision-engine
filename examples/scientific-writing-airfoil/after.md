# Predicting self-noise at withheld wind-tunnel conditions

## Methods

We tested whether a ridge model that uses airfoil and flow characteristics predicts scaled sound pressure level at withheld wind-tunnel conditions more accurately than frequency alone. The Airfoil Self-Noise archive contains five predictors: frequency (Hz), angle of attack (degrees), chord (m), free-stream velocity (m/s), and suction-side boundary-layer displacement thickness (m). The response is scaled sound pressure level (dB). The source measurements came from an anechoic wind tunnel. [UCI data](https://doi.org/10.24432/C5VW2C) · [NASA TP 1218](https://ntrs.nasa.gov/citations/19890016302)

All frequency rows sharing the same angle, chord, and velocity tokens were assigned to one partition. We joined those tokens with a vertical bar and assigned the group to test if the integer represented by its SHA-256 digest was divisible by five. The split left 1,253 rows from 88 conditions for training and 250 rows from 18 conditions for testing. No records were identical across all six fields.

The baseline predicted the mean sound level of the training rows. Ridge models used either frequency alone or all five predictors. We log-transformed frequency and displacement thickness in base ten and standardized included predictors using training means and population standard deviations. Both models used a ridge penalty of one and an unpenalized intercept. Pooled mean absolute error (MAE) and root mean square error (RMSE) weighted each test row equally. Figure 1 averages the absolute errors separately within each test condition.

## Results

On the same 250 test rows, the five-predictor model reduced mean absolute error (MAE) to 3.58 dB, compared with 4.81 dB for frequency-only ridge and 5.20 dB for the training mean. RMSE followed the same ordering.

| Model | Pooled MAE (dB) | Pooled RMSE (dB) |
| --- | ---: | ---: |
| Training mean | 5.20 | 6.25 |
| Frequency-only ridge | 4.81 | 5.99 |
| Five-predictor ridge | 3.58 | 4.43 |

The five-predictor model had lower MAE than frequency-only ridge in 15 of the 18 conditions. The ordering reversed in conditions 5, 6, and 17 (Figure 1).

![Mean absolute error by condition for three models](figure.svg)

**Figure 1.** Mean absolute prediction error in dB for each held-out wind-tunnel condition. Condition indices follow the lexicographic order of the archived angle, chord, and velocity tokens. Circles show the training mean, squares show frequency-only ridge, and triangles show five-predictor ridge. Each mark represents the observed error within one condition. Uncertainty intervals were unavailable.

## Discussion

Angle, chord, velocity, and displacement thickness improved the pooled prediction when added together to frequency on this partition. The incremental value of displacement thickness remains unresolved. To estimate it, compare the full model with a model using frequency, angle, chord, and velocity on the same held-out rows. That comparison would address predictive value conditional on those inputs. A physical explanation would require evidence from a design that can distinguish the proposed mechanisms.

Holding out whole conditions tests transfer to unseen combinations of angle, chord, and velocity within this archive. Training and test cases may share an airfoil design and facility. The reported errors characterize one partition. Performance across partitions or external data remains unmeasured, and a prospective use would have to establish whether displacement thickness is available at prediction time.
