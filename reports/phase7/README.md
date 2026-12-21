# How much demand might be hidden during stockouts?

**Use these estimates for store-level investigation. Individual product-hour predictions are too noisy to set order quantities.** In the June 12–25 replay, the method chosen on validation reduced store-day WAPE from 35.19% to 18.71% against the recorded-sales average. Its individual-hour WAPE was 95.04%. The error rate depends on the decision being evaluated.

![Store-day WAPE for the baseline, weekday blend and LightGBM across validation and test](model-comparison.png)

## What we could test

For each day, hide in-stock sales at the hours when the same product in the same store was flagged out seven days earlier. Predict from preceding dates. Compare the prediction with the observed sales. There were **1,383,679** such test hours. The masked amount summed to **97,138.08** normalized units. Of those hours, 862,593 had genuine zero sales. They all count.

| Method | Validation store-day WAPE | Test store-day WAPE | Test hourly MAE | Test hourly WAPE | Test bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recorded mean | 30.51% | 35.19% | 0.06525 | 92.94% | −34.24% |
| **Weekday blend** | **15.93%** | 18.71% | 0.06672 | 95.04% | −12.51% |
| LightGBM | 16.73% | **15.68%** | 0.06821 | 97.16% | −7.11% |

The weekday blend won validation. LightGBM then had lower store-day error on 12 of 14 test dates. We kept the original choice to avoid using the test window for model selection. The simple recorded mean had the lowest hourly absolute error but underpredicted volume substantially. Recheck the ranking across new dates before deployment.

Store-day WAPE adds predictions and actuals within each store and day before calculating absolute error. It measures the masked subset only. The test period belongs to the training file and had previously appeared in descriptive analysis. Phase 7 used only the training split. The later [Phase 8 backtest](../phase8/README.md) used the publisher's evaluation file for stockout classification.

## What we could only estimate

In the same 14 days, **2,105,235 different hours** were flagged out. Customers still purchased 11,006.36 normalized units across 63,226 of those observations. The table subtracts those recorded sales from each model's expected sales under availability. All quantities use the source's normalized scale.

| Model | Estimated if available | Recorded during flags | Net modeled gap |
| --- | ---: | ---: | ---: |
| Recorded mean | 93,079.61 | 11,006.36 | 82,073.25 |
| Weekday blend | 125,523.68 | 11,006.36 | **114,517.32** |
| LightGBM | 133,358.02 | 11,006.36 | 122,351.66 |

These are alternative scenarios. Their range has no statistical coverage guarantee. No price, margin or customer substitution information enters the calculation. The figures cannot establish lost revenue, recoverable purchases or incremental sales.

### Which assumptions move the result?

- **Availability all day.** Of the weekday gap, 23,809.27 comes from days flagged in every reporting hour. Restricting the analysis to partial-day flags gives 90,708.05. Verify whether all-day flags reflect genuine shortages, missing listings or a supply policy.
- **History.** Only 1.32% of masked test hours had fewer than seven prior available observations, versus 2.37% of actual flagged hours. On 4,358 flagged hours no same-pair history was available at that time of day. The weekday method then borrowed the network hour mean. Restricting to partial days with at least seven available observations gives 87,913.96. These restrictions change the population.
- **Negative errors.** Recorded sales exceeded the weekday forecast in 47,978 flagged hours. Setting all negative differences to zero would increase the result to 119,997.18. Keeping signed differences avoids systematically discarding underestimates. A negative row reflects prediction error, not negative customer demand.
- **Transfer.** Real stockouts may coincide with demand surges. Sales from an available hour cannot fully recreate that situation. The −12.51% test bias describes masked observations and supplies no automatic adjustment factor for real stockouts.

**Next decision.** Inspect repeated all-day flags with store operations and compare model performance across additional weeks. To measure actual sales recovered, test an inventory intervention with comparable control stores, tracking sales across substitute products as well as spoilage and labor.

[Python walkthrough](../../docs/hidden-demand.md) · [Scores](scores.csv) · [Daily errors](daily_scores.csv) · [Scenarios](scenarios.csv) · [Daily gaps](daily_gaps.csv) · [History coverage](coverage.csv) · [Store 564 example](store564_product129.csv)

Calculated from [Dingdong FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), training split, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
