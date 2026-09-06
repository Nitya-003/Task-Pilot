# ML HANDOFF — SIH Attack Forecasting

## 1. Dataset analyzed

File:
`cic_ids2018_core_training_dataset.csv`

Dataset:
- 17,356 rows/windows
- 77 columns total
- 75 model feature columns
- `window_start` = timestamp
- `Future_Attack_Target` = target

Target distribution:
- Negative (0): 15,916
- Positive (1): 1,440
- Positive rate: ~8.30%

This is an attack **forecasting** task. A target value of 1 means an attack occurs in the next 12 windows (120 seconds), not that the current window is under attack.

## 2. Important split rule

Use a chronological, day-wise split.

DO NOT randomly split the dataset because consecutive temporal windows can be highly similar and may cause temporal leakage.

### TRAIN
Dates:
- 2018-02-14
- 2018-02-15
- 2018-02-21
- 2018-02-22
- 2018-02-23

Rows: 11,357
- Negative: 9,982
- Positive: 1,375
- Positive rate: 12.11%

### VALIDATION
Date:
- 2018-02-28

Rows: 2,526
- Negative: 2,502
- Positive: 24
- Positive rate: 0.95%

### TEST
Dates:
- 2018-03-01
- 2018-03-02

Rows: 3,473
- Negative: 3,432
- Positive: 41
- Positive rate: 1.18%

## 3. Baseline model already completed

Pipeline:
`StandardScaler → Logistic Regression`

Configuration:
`class_weight="balanced"`

### Baseline results

TRAIN:
- PR-AUC: 0.3093
- ROC-AUC: 0.7463
- Recall: 0.7076
- F1: 0.3234
- Precision: 0.2096
- Accuracy: 0.6415

VALIDATION:
- PR-AUC: 0.0103
- ROC-AUC: 0.4725
- Recall: 0
- F1: 0
- Precision: 0
- Accuracy: 0.9889

TEST:
- PR-AUC: 0.0117
- ROC-AUC: 0.4927
- Recall: 0
- F1: 0
- Precision: 0
- Accuracy: 0.9620

## 4. What these results indicate

The Logistic Regression model learns some signal on the training period but generalizes poorly to the later days. There is substantial temporal/distribution shift between the training days and later validation/test days.

Accuracy should NOT be treated as the main success metric because the target is imbalanced.

Primary metrics to compare:
- PR-AUC
- ROC-AUC
- Recall
- Precision
- F1

## 5. Next ML work

Train stronger models while keeping the EXACT SAME temporal split so results remain comparable.

Recommended next models:
1. Random Forest
2. XGBoost / LightGBM, if available
3. Other suitable tree-based/boosting models

For the best model:
- Calculate PR-AUC and ROC-AUC
- Calculate precision, recall and F1
- Generate a confusion matrix
- Check feature importance
- Compare against the Logistic Regression baseline

Do not cross temporal gaps when creating any sequence-based features or sequences.

## 6. Files to use

1. `cic_ids2018_core_training_dataset.csv`
2. `cic_ids2018_core_training_dataset.README.md`
3. This file: `ML_HANDOFF.md`

The README is the authoritative source for the dataset's preprocessing and forecasting definition. Use it alongside this handoff.
