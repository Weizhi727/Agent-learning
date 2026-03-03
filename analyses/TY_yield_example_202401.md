---
factory: TY
date: 2024-01-15
dataset: TY_production_2024Q1.xlsx
analyst: Wei-Zhi
tags: yield, temperature, correlation, defect
---

# TY Factory — Yield & Temperature Correlation (2024 Q1)

## Context
Production yield in TY factory dropped ~3% in January compared to Q4 2023.
The process team suspected ambient temperature and furnace setpoint deviation
were contributing factors. This analysis was conducted to confirm or rule out
those hypotheses before scheduling hardware maintenance.

## Dataset Info
- **Factory**: TY
- **Time Range**: 2024-01-01 ~ 2024-03-31
- **Rows**: 1,842
- **Key Columns**:
  - `yield_pct`: Final batch yield percentage (0–100)
  - `amb_temp_C`: Ambient temperature in the clean room (°C)
  - `furnace_dev`: Furnace setpoint deviation (actual − target, °C)
  - `humidity_pct`: Relative humidity (%)
  - `batch_id`: Unique batch identifier
  - `shift`: Shift code — A (morning), B (afternoon), C (night)

## Findings

### Finding 1: Moderate negative correlation — yield vs furnace deviation
- **Type**: Correlation
- **Columns involved**: `yield_pct`, `furnace_dev`
- **Method**: Pearson
- **Result**: r = −0.61, p < 0.001, n = 1,842
- **Interpretation**: Higher furnace setpoint deviation is associated with lower
  yield. Every 1°C deviation above target correlates with approximately
  −0.8% yield loss. This is practically significant given process tolerances.
- **Visualisation**: `outputs/scatter_yield_pct_vs_furnace_dev_TY.png`

### Finding 2: Weak correlation — yield vs ambient temperature
- **Type**: Correlation
- **Columns involved**: `yield_pct`, `amb_temp_C`
- **Method**: Pearson
- **Result**: r = −0.22, p = 0.003
- **Interpretation**: Statistically significant but practically weak. Ambient
  temperature alone is unlikely to explain the yield drop. The effect may be
  mediated through furnace deviation (rooms are warmer → furnace calibration drifts).
- **Visualisation**: `outputs/scatter_yield_pct_vs_amb_temp_C_TY.png`

### Finding 3: Yield distribution is left-skewed
- **Type**: Distribution
- **Columns involved**: `yield_pct`
- **Method**: Descriptive stats + Shapiro-Wilk
- **Result**: mean=91.3%, median=93.1%, skew=−1.4, 47 outliers (IQR method)
- **Interpretation**: The distribution has a long left tail — most batches perform
  well but a subset drags the mean down. Outlier batches (yield < 80%) mostly
  occurred during Shift C (night). Not normally distributed (p < 0.001).
- **Visualisation**: `outputs/hist_yield_pct_TY.png`

### Finding 4: Night shift has notably lower median yield
- **Type**: Distribution / Group comparison
- **Columns involved**: `yield_pct`, `shift`
- **Method**: Visual (boxplot)
- **Result**: Shift A median=93.4%, Shift B median=92.9%, Shift C median=88.1%
- **Interpretation**: Night shift shows clearly lower and more variable yield.
  This correlates with the larger furnace deviations observed during Shift C,
  possibly due to reduced monitoring frequency overnight.
- **Visualisation**: `outputs/box_yield_pct_TY.png`

## Conclusions
- Furnace setpoint deviation is the primary controllable factor driving yield loss.
- Ambient temperature has a weak secondary effect, possibly indirect.
- Night shift performance is an operational concern worth escalating to maintenance.
- Humidity showed no meaningful correlation with yield (not worth re-investigating).

## Recommended Next Steps
- [x] Confirm furnace deviation → yield correlation (done above)
- [x] Check shift-level yield differences (done above)
- [ ] Time-series analysis: does furnace deviation worsen progressively within a shift?
- [ ] Cross-factory comparison: is the same pattern present in GL factory?
- [ ] Investigate whether specific furnace units (if column available) drive the deviation

## Notes / Caveats
- 12 rows had missing `furnace_dev` values and were excluded from correlation analyses.
- `batch_id` is not sequential in time — use `timestamp` column for time-series work.
- Data before 2024-01-05 may have calibration artifacts (sensor replaced on that date).
