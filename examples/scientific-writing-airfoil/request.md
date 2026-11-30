# Archived writing task

The following instructions were the opening of the 2026-11-30 frozen run's user message. The full message appended the archive description, frozen protocol, execution metrics, figure semantics, and inference boundaries. Those records are available from the [case](README.md).

> Scientific task:
> Write English Markdown sections Methods, Results, Discussion, and Figure caption for a journal research article
> on predicting NASA wind-tunnel airfoil self-noise across held-out archive conditions. Prioritize out-of-sample prediction,
> protocol fidelity, and a concise scientifically useful caption. Report training and test sizes, condition grouping and
> partition rule, preprocessing and comparisons, and test MAE and RMSE for each of the three models. Identify the limits
> of attribution and transfer. Use the archived material and computed evidence below.

The frozen study kept entire angle/chord/velocity groups in one partition using SHA-256 modulo five. Both ridge models used a fixed penalty of one and an unpenalized intercept, and predictor standardization used the training rows. The three comparisons used the same held-out rows. There was no hyperparameter selection or repeated split. The [archived initial response](before.md) came from local Qwen3-8B at temperature zero and seed 42.

For the 2026-12-01 edit, the request was to make the first draft into usable Methods, Results, Discussion, and a caption. The edit kept the executed study and reported quantities, corrected unsupported interpretations, and returned an editable manuscript and a short description of the scientific changes.
