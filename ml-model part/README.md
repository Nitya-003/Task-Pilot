# VectorFlow - Network Attack Forecasting
**SIH 2026 | PS 26153**

Forecasts network attacks from aggregated 10-second traffic windows using CIC-IDS2018.


## Quick start

```bash
pip install pandas numpy scikit-learn xgboost matplotlib seaborn
python run.py
```

## Dataset

- 17,356 rows × 75 features + timestamp + target
- One row = one 10-second window of aggregated network traffic
- `Future_Attack_Target = 1` if an attack starts within the next 120 s

## Split (chronological - never random)

| Split | Dates | Rows |
|-------|-------|------|
| Train | Feb 14, 15, 22, 23 | 11,296 |
| Val   | Feb 28 | 2,526 |
| Test  | Mar 01, Mar 02 | 3,473 |

> `2018-02-21` is excluded - only 61 rows, all positive, Excel truncation artifact.
> `2018-02-16` contributes 0 rows (confirmed absent).

## Key findings

- All three models (LR, RF, XGBoost) show **F1 = 0** on val/test at the default
  0.5 threshold due to temporal distribution shift between training and eval days.
- Val ROC-AUC of ~0.73 (RF) and ~0.74 (XGBoost) confirms real ranking signal exists.
- Top features: `RST Flag Cnt_sum` lags, `Flow IAT Mean_mean` lags, `Dst Port_nunique` lags.
- **Next step**: threshold tuning on val at recall ≥ 0.5.
