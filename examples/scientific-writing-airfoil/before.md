```markdown
# Methods

The study aimed to predict NASA wind-tunnel airfoil self-noise across held-out archive conditions using a dataset from the UCI Airfoil Self-Noise archive (UCI, 2018; NASA TP 1218). The dataset consists of six features: frequency (Hz), angle of attack (degrees), chord (m), free-stream velocity (m/s), suction-side displacement thickness (m), and scaled sound pressure level (dB). The analysis focused on out-of-sample prediction, ensuring protocol fidelity by following a predefined partitioning and preprocessing strategy.

### Data Partitioning
Data were grouped by exact angle of attack, chord, and free-stream velocity tokens, joined by a vertical bar. Each group was assigned a unique SHA-256 digest, interpreted as a base-16 integer. Groups were designated as test conditions if the integer was divisible by 5. This resulted in 88 training groups and 18 test groups, with 1253 training rows and 250 test rows. No duplicate rows were found beyond the first occurrence.

### Preprocessing
Predictors were preprocessed using log10 transformation for frequency and suction-side displacement thickness. Features were scaled using training mean and population standard deviation. All models were trained on the training set, and predictions were evaluated on the held-out test set. The training-mean baseline, frequency-only ridge regression, and full ridge regression (using all five predictors) were compared.

### Model Specifications
- **Training-mean baseline**: Predicts the mean of the training set for each test row.
- **Frequency-only ridge**: Uses only frequency as a predictor, with alpha = 1 and an unpenalized intercept.
- **Full ridge**: Uses all five predictors (frequency, angle of attack, chord, free-stream velocity, and suction-side displacement thickness), with alpha = 1 and an unpenalized intercept.

### Evaluation Metrics
Pooled test mean absolute error (MAE) and root mean square error (RMSE) were calculated for each model, giving equal weight to each test row.

---

# Results

The results demonstrate the effectiveness of the full ridge regression model in predicting airfoil self-noise across held-out conditions. The following metrics were reported:

- **Training-rows**: 1253
- **Test-rows**: 250
- **Training-groups**: 88
- **Test-groups**: 18
- **Duplicate-rows**: 0

### Performance Metrics
- **Training-mean baseline**:
  - MAE: 5.20 dB
  - RMSE: 6.25 dB
- **Frequency-only ridge**:
  - MAE: 4.81 dB
  - RMSE: 5.99 dB
- **Full ridge**:
  - MAE: 3.58 dB
  - RMSE: 4.43 dB

The full ridge model significantly outperformed both the training-mean baseline and the frequency-only ridge model, indicating that incorporating additional predictors improves prediction accuracy.

### Condition-Level Performance
A scatter plot of MAE across each held-out condition (indexed lexicographically by group tokens) shows that the full ridge model achieved lower MAE than the frequency-only ridge in 15 of 18 conditions. This highlights the model's robustness across diverse conditions, although performance varied across groups.

---

# Discussion

The study successfully demonstrated the utility of ridge regression in predicting airfoil self-noise across held-out conditions from the UCI Airfoil Self-Noise archive. The full ridge model, which incorporates multiple predictors, significantly outperformed the frequency-only model and the training-mean baseline, suggesting that additional features such as angle of attack, chord, free-stream velocity, and suction-side displacement thickness contribute meaningfully to noise prediction.

However, the study has several limitations. First, the full model's performance cannot be attributed to any single predictor due to the collinearity and interdependence of features. Second, the held-out conditions are within the same archive and may share physical design with training conditions, limiting the generalizability of the results. Third, the study used a single fixed partition without confidence intervals or validation across independent facilities, fields, or flights.

Despite these limitations, the results provide a foundation for further research into the prediction of airfoil self-noise using machine learning techniques. Future work could explore cross-archive validation, causal attribution, and the integration of additional physical or environmental features to improve model robustness and interpretability.

---

# Figure Caption

The figure presents a scatter plot of mean absolute error (MAE) in decibels (dB) across each held-out condition, indexed lexicographically by group tokens. Points represent the three models: training-mean baseline, frequency-only ridge, and full ridge. The full ridge model achieves lower MAE than the frequency-only ridge in 15 of 18 conditions, highlighting its superior performance across diverse held-out conditions. The plot emphasizes uneven performance across conditions, differing from the pooled row-level metrics.
