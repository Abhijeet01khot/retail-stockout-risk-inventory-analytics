# Noon stockout backtest protocol

Written before downloading the publisher's evaluation split. This is a historical ranking experiment. The five checks are a case-study constraint.

- **Candidate.** One product per store and date with status 0 for 11 am to noon. Earlier hours may include stockouts.
- **Target.** One if any stockout flag occurs in the six hours starting at noon through 5 pm inclusive. Flags from 6 pm onward do not count.
- **Action.** Rank separately for each store and date. Check the first five or all eligible items if fewer. Break score ties by ascending product ID. No 0.5 threshold.
- **Available information.** Use the clock, calendar, morning observations through 11:59 and completed previous dates. Exclude full-day totals, unknown same-day promotions, weather, afternoon status, afternoon sales and Phase 7 estimates. Assume all morning data are available by noon.
- **History.** Use 28 days of warm-up. Replay three consecutive seven-day windows starting June 5, 12 and 19, 2024. Refit before each week on all earlier training dates after warm-up, sampling up to 10,000 eligible rows per date with seed 42. Recompute histories daily using only earlier dates. No midweek model refit.
- **Alternatives.** Uniform random selection in expectation, morning bestsellers, previous 28-day eligible event rate smoothed by five observations at the historical network rate, standardized logistic regression and a binary LightGBM classifier.
- **Choice.** Select the highest pooled hits per check across the three development weeks among deterministic strategies. Resolve exact ties in order of simplicity (bestsellers, history, logistic, trees). Also lock the stronger simple rule by the same measure. Inspect recall, the capacity ceiling and probability calibration separately.
- **Final replay.** After locking choices, refit on the 90-day training split following warm-up. Score the publisher's later dates once with fixed models and daily history updates. Require verified, consecutive dates and matching store-product keys. If these conditions fail, investigate the file before making any holdout claim. Do not retune on these results.
- **Interpretation.** Report actual hits, comparisons on identical eligible groups, per-day stability and the maximum possible hits under the local cap. Treat results as historical identification of risk. Interventions, savings and causal effects are unobserved.
