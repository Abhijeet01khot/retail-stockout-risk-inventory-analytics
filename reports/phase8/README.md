# Which five products should the manager check?

**Pilot LightGBM alongside the existing stock review.** At the same workload it identified 3,427 more afternoon stockouts than the strongest simple rule. The result covers one week in familiar stores. A prospective trial is needed to establish what staff can actually prevent.

![LightGBM identified 45.21 stockouts per 100 checks, ahead of the history rule on each of seven dates](precision.png)

## Results on June 26 – July 2, 2024

The [protocol](../../docs/noon-protocol.md) and [model choice](selection.csv) were committed before the publisher split was downloaded. The 350,000 rows cover seven later dates for the same 50,000 store-product pairs. Of 310,526 eligible candidates, 63,376 had at least one flagged hour in the following six hours. Every strategy used up to five checks at each store each day, totaling 31,382.

| Strategy | Hits | Precision | Recall |
| --- | ---: | ---: | ---: |
| Random, expected | 6,196.16 | 19.74% | 9.78% |
| Morning bestsellers | 8,470 | 26.99% | 13.36% |
| Smoothed 28-day history | 10,760 | 34.29% | 16.98% |
| Logistic regression | 12,500 | 39.83% | 19.72% |
| **LightGBM** | **14,187** | **45.21%** | **22.39%** |

**Against history**, the gain was 10.92 percentage points of precision or 31.85% more hits. Both strategies chose 13,559 of the same items on the same store-days. Among the remaining checks, LightGBM gained 8,070 hits but gave up 4,643 that history would have caught. Over the week, 755 stores gained hits, 69 tied and 74 lost hits. Investigate those 74 stores before a wider rollout.

**Against bestsellers**, the gain was 5,717 hits. The 32.67% from Phase 4 covers different dates. For this comparison use the 26.99% obtained by replaying that rule on the new dates.

**The capacity limit matters.** Even perfect ranking could have caught only 26,933 events, or 42.50% recall, because checks cannot move between store-days. Of 49,189 events the model missed, 36,443 were beyond the five-check capacity and 12,746 more were theoretically identifiable. The experiment gives each hit equal value regardless of demand, severity or replenishment feasibility.

## Stability and probability quality

| Period | Bestsellers | History | Logistic | LightGBM |
| --- | ---: | ---: | ---: | ---: |
| June 5–11 | 29.54% | 34.66% | 43.74% | 47.13% |
| June 12–18 | 31.16% | 43.11% | 48.37% | 51.09% |
| June 19–25 | 31.83% | 39.09% | 46.26% | 49.92% |
| Pooled development | 30.85% | 38.95% | 46.12% | 49.38% |
| Later week | 26.99% | 34.29% | 39.83% | 45.21% |

The model led on every development week and all seven later dates. Precision decreased by about 4.17 points from pooled development to the later week. These observations share stores, dates and products. Seven days cannot establish long-run stability or performance in new stores.

LightGBM's mean score was 21.62% against an event rate of 20.41%. Among its top picks the mean score was 47.40%, while 45.21% ran out. Mean squared probability error (Brier score, lower is better) was 0.1408 for LightGBM, 0.1485 for logistic regression and 0.1591 for history. Use the ranking and check calibration on more dates before pricing decisions from probabilities.

The largest split gain came from morning sales relative to the previous 28-day average (44.02%). Earlier eligible stockout frequency accounted for 24.61%. These describe how this model split training examples. Correlated inputs can exchange importance. They do not identify causal effects.

**Next decision.** Replay different review budgets, then test a fixed-budget policy in similar stores randomly assigned to model or history recommendations. Track flagged hours on the same product list, completed checks, labor time, replenishment and waste. Interventions can change the outcomes themselves, so a lower post-intervention hit rate alone cannot measure success.

[Python walkthrough](../../docs/stockout-modeling.md) · [Training folds](development.csv) · [Development days](development_daily.csv) · [Final scores](holdout.csv) · [Daily results](holdout_daily.csv) · [Store comparisons](store_deltas.csv) · [Calibration](calibration.csv) · [Feature diagnostics](features.csv) · [Store 86](store86.csv)

Aggregations and example adapted from [Dingdong FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
