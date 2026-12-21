# Phase 8 • Predicting afternoon stockouts at noon

[Results](../reports/phase8/README.md) · [One store](#1-rank-eight-products-by-hand) · [Inputs](#2-what-was-known-at-noon) · [Models](#3-learn-two-ranking-models) · [Backtest](#4-replay-the-decision-in-order) · [Run it](#5-reproduce-the-study) · [Interview practice](#interview-practice)

Phase 7 estimated **how much** might sell. That was regression. Phase 8 asks **whether** a product will be flagged out at least once between noon and 6 pm. Two possible outcomes make this binary classification. We then use the scores for a separate decision, choosing up to five items in each store. Neither model sees Phase 7 demand estimates.

| Term | Meaning in this study |
| --- | --- |
| Observation | One eligible product at one store on one date |
| Feature | Information available before scoring, such as sales before noon |
| Label or target | 1 if any of the six afternoon flags is 1, otherwise 0 |
| Score | Estimated risk for an eligible product, used to sort it against competitors |
| Positive decision | A product chosen for a check, meaning rank 1 to 5 |
| Hit | A chosen product whose label was 1 |

## 1. Rank eight products by hand

Run the [small example](../scripts/stockout_example.py) in PowerShell from the repository root. It uses the saved scores, needs only standard Python and does not retrain anything.

```powershell
python scripts/stockout_example.py
```

These are real [June 26 results](../reports/phase8/store86.csv) at store 86. Cover the outcome column first. Choose five products, then reveal the outcomes.

| Product | Model score | Rank | Afternoon flag |
| ---: | ---: | ---: | --- |
| 834 | 23.62% | 1 | No |
| 385 | 23.38% | 2 | No |
| 580 | 20.25% | 3 | No |
| 44 | 11.10% | 4 | Yes |
| 832 | 10.83% | 5 | No |
| 836 | 9.49% | 6 | No |
| 188 | 8.26% | 7 | No |
| 4 | 4.80% | 8 | No |

A 50% threshold would pick nothing. Ranking uses the available budget and finds product 44. One of five picks ran out, so precision is 20%. There was only one event to find, so recall is 100%. A probability of 11% still allows an event. One observed outcome cannot tell you whether that probability was well calibrated.

### The small program, line by line

| Line | Code | Purpose |
| ---: | --- | --- |
| 1 | `"""Rebuild the five picks from exported scores for store 86 on June 26."""` | State the task. We are reading predictions already made. |
| 3 | `import csv` | Use Python's built-in CSV reader. |
| 4 | `from pathlib import Path` | Use file paths that work from different working directories. |
| 7 | `def main():` | Define a function for the demonstration. |
| 8 | `path = Path(__file__).resolve().parents[1] / "reports" / "phase8" / "store86.csv"` | Start from this script and find the project folder, then the saved example. |
| 9 | `with path.open(encoding="utf-8") as file:` | Open the file. The context manager closes it automatically. |
| 10 | `products = list(csv.DictReader(file))` | Each row becomes a dictionary. CSV values start as strings. |
| 12 | `def priority(row):` | Define how to compare two rows. |
| 13 | `return -float(row["lightgbm"]), int(row["product_id"])` | Use a minus sign to sort high scores first. Break ties by numeric ID from low to high. |
| 15 | `ranked = sorted(products, key=priority)` | Apply that key to the eight rows. |
| 16 | `picks = ranked[:5]` | A slice ending at 5 keeps positions 0 through 4. |
| 17 | `for row in picks:` | Visit the picks one by one. |
| 18 | `print(row["product_id"], f'{float(row["lightgbm"]):.2%}')` | Display each ID and its probability as a percentage. |
| 20 | `# Only now reveal each answer.` | Keep labels out of the decision. |
| 21 | `events = {r["product_id"] for r in products if r["event"] == "True"}` | Create a set of the products that actually ran out. The CSV text True is a string. |
| 22 | `selected = {r["product_id"] for r in picks}` | Make a set of the products selected for review. |
| 23 | `hits = selected & events` | Set intersection keeps IDs belonging to both sets. |
| 24 | `print("Hits:", sorted(hits))` | Print the correct picks. |
| 25 | `print(f"Precision: {len(hits) / len(picks):.1%}")` | Divide correct picks by checks. This example always has candidates. |
| 26 | `if events:` | Only calculate recall when at least one event occurred. |
| 27 | `print(f"Recall: {len(hits) / len(events):.1%}")` | Divide correct picks by actual events. |
| 30 | `if __name__ == "__main__":` | Check that the program was launched directly. |
| 31 | `main()` | Run the demonstration. |

## 2. What was known at noon?

[Open stockout.py](../scripts/stockout.py). The input is one row per store-product-date with lists of hourly observations. We assume the last completed hour is available to the system at noon. A delayed feed would require a different cutoff and another replay.

| Time | DuckDB list positions | Purpose |
| --- | --- | --- |
| 06:00–11:59 | 7–12 | Morning sales |
| 10:00–11:59 | 11–12 | Recent sales |
| 11:00–11:59 | 12 | Keep products marked available |
| 12:00–17:59 | 13–18 | Outcome used for later scoring |
| 18:00 onward | 19–24 | Outside this outcome window |

### Loading the observations

| Line | Code | Purpose |
| ---: | --- | --- |
| 1 | `"""Noon features, daily ranking and fitting for the five-check policy."""` | Describe the module. |
| 3 | `import duckdb` | Use SQL to extract daily observations. |
| 4 | `import lightgbm as lgb` | Load the gradient boosting library. |
| 5 | `import numpy as np` | Import NumPy for array calculations. |
| 6 | `from sklearn.linear_model import LogisticRegression` | Import the classifier that predicts from a linear log-odds score. |
| 7 | `from sklearn.pipeline import make_pipeline` | Combine preprocessing with training. |
| 8 | `from sklearn.preprocessing import StandardScaler` | Standardize feature scales using only fitting rows. |
| 9 | `from threadpoolctl import threadpool_limits` | Limit processor usage during fitting. |
| 11 | `N_PAIRS = 50_000` | The snapshot has this many distinct store-product pairs. |
| 12 | `LOOKBACK = 28` | Require four weeks of historical data. |
| 13 | `POLICIES = ("bestsellers", "history", "logistic", "lightgbm")` | List the strategies in tie-break order, from simplest to most complex. |
| 16 | `def read_days(path, start, days):` | Read one split with expected dates. |
| 17 | `"""Return daily arrays with the same store-product order on every date."""` | We need the same pair at the same column position every day. |
| 18 | `with duckdb.connect() as db:` | Open an in-memory DuckDB session. |
| 19 | `db.execute("SET threads = 3")` | Limit query threads. |
| 20 | `db.read_parquet(str(path)).create_view("source")` | Create a view over the Parquet file. |
| 21 | `data = db.sql("""` | Begin the SQL query. |
| 22 | `SELECT dt::date AS day, store_id, product_id,` | Read dates and IDs. |
| 23 | `round(list_sum(hours_sale[7:12]), 6) AS sales,` | Sum six completed hours. Match the rounding in the original SQL. |
| 24 | `round(list_sum(hours_sale[11:12]), 6) AS late_sales,` | Sum the last two completed hours. |
| 25 | `list_sum(hours_stock_status[7:11])::int AS early_flags,` | Count earlier morning flags through 10:59. A product may have returned by 11 am. |
| 26 | `hours_stock_status[12] = 0 AS eligible,` | Eligibility means the last completed flag is zero. |
| 27 | `list_contains(hours_stock_status[13:18], 1) AS event,` | Construct a label for later evaluation. Computing it here is safe only if predictors never use the target day's value. |
| 28 | `length(hours_sale) = 24 AND list_count(hours_sale) = 24` | Check sales list length and missing entries. |
| 29 | `AND length(hours_stock_status) = 24 AND list_count(hours_stock_status) = 24` | Check status list length and missing entries. |
| 30 | `AND list_has_all([0,1], hours_stock_status) AS valid` | Check allowed status values. |
| 31 | `FROM source ORDER BY day, store_id, product_id` | Sort each day by the same keys. |
| 32 | `""").fetchnumpy()` | Return columns as NumPy arrays. |
| 34 | `if any(np.ma.is_masked(v) for v in data.values()) or not data.pop("valid").all():` | Reject masked values and malformed rows. |
| 35 | `raise ValueError("Missing values or malformed hourly lists")` | Stop on invalid input. |
| 36 | `dates = np.datetime64(start) + np.arange(days)` | Build the expected sequence of dates. |
| 37 | `if not np.array_equal(data.pop("day"), np.repeat(dates, N_PAIRS)):` | Each day should have 50,000 rows in this source. |
| 38 | `raise ValueError("Unexpected daily coverage")` | Stop on a date mismatch. |
| 39 | `arrays = {k: v.reshape(days, N_PAIRS) for k, v in data.items()}` | Reshape each column into one row per day and one column per pair. |
| 40 | `for key in ("store_id", "product_id"):` | Inspect both ID arrays. |
| 41 | `if not np.all(arrays[key] == arrays[key][0]):` | Compare every date with the first row. |
| 42 | `raise ValueError("Store-product order changed across dates")` | Stop if positions no longer represent the same pairs. |
| 43 | `store, product = arrays["store_id"][0], arrays["product_id"][0]` | Get the two sorted first-day ID vectors. |
| 44 | `if np.any((np.diff(store) == 0) & (np.diff(product) == 0)):` | Two adjacent identical keys would indicate a duplicate. |
| 45 | `raise ValueError("Duplicate store-product keys")` | Reject duplicate observations. |
| 46 | `return arrays` | Return the daily arrays. |

### What counts as historical risk?

Imagine an item that was eligible on 10 of the previous 28 days and ran out on 4 of those 10. The raw rate is 40%. Treating the other 18 days as ordinary negatives would give 14.29%, even though the manager could not have chosen those items. We restrict both numerator and denominator to eligible days.

If the network rate is 20%, we add the equivalent of five observations at that rate. The adjusted risk is (4 + 5 × 0.20) / (10 + 5) = **33.33%**. This is smoothing. It limits the influence of unusually short histories. Five is a design choice. With zero local evidence the score equals the prior network rate.

| Line | Code | Purpose |
| ---: | --- | --- |
| 49 | `def features(data, day):` | Build feature arrays for one date. |
| 50 | `"""Every index references a completed date or the current morning."""` | State the cutoff for all predictors. |
| 51 | `if day < LOOKBACK:` | Check the warm-up period. |
| 52 | `raise ValueError("Four full weeks required")` | Stop if there is too little history. |
| 53 | `past = slice(day - LOOKBACK, day)` | A Python slice includes its first date and excludes its final date. |
| 54 | `eligible = data["eligible"][past]` | Find historical opportunities for the noon rule. |
| 55 | `hits = eligible & data["event"][past]` | Require both availability before noon and a later event on that earlier date. |
| 56 | `prior = hits.sum() / eligible.sum()` | Estimate the training history's network event rate from eligible observations. |
| 58 | `def rate(window):` | Define a nested function using the arrays above. |
| 59 | `return (hits[window].sum(0) + 5 * prior) / (eligible[window].sum(0) + 5)` | Count events and eligible days down the date axis. Add five observations at the network rate. |
| 61 | `morning = data["sales"][day]` | Read the current morning total. |
| 62 | `typical = data["sales"][past].mean(0)` | Average the same pair's previous 28 morning totals. |
| 63 | `return {` | Return a dictionary with stable feature order. |
| 64 | `"sales": morning,` | Morning sales provide the original baseline. |
| 65 | `"last_two_hours": data["late_sales"][day],` | Recent two-hour sales measure late-morning activity. |
| 66 | `"early_flags": data["early_flags"][day],` | Earlier flags can indicate interrupted morning availability. |
| 67 | `"usual_sales": typical,` | Historical sales establish a local reference. |
| 68 | `"sales_difference": morning - typical,` | Subtract normal sales to measure an unusual morning. This is signed. |
| 69 | `"risk_28d": rate(slice(None)),` | Use all 28 prior days. |
| 70 | `"risk_7d": rate(slice(-7, None)),` | Use just the last seven. |
| 71 | `"risk_weekday": rate(slice(None, None, 7)),` | Take every seventh date, starting 28 days back. All four have the same weekday as the target. |
| 72 | `"available_share": eligible.mean(0),` | The average of true/false eligibility equals the share of eligible days. |
| 73 | `"yesterday_event": hits[-1].astype(float),` | Record yesterday's eligible event. |
| 74 | `"yesterday_eligible": eligible[-1].astype(float),` | Indicate whether yesterday was eligible so a missing opportunity is distinguishable. |
| 75 | `"weekday": np.full_like(morning, (day + 3) % 7),  # 28 March 2024 was Thursday` | Encode Monday as zero and Sunday as six. Day zero was a Thursday. |
| 76 | `}` | End the feature dictionary. |
| 79 | `def matrix(columns, rows):` | Select the rows to score or train on. |
| 80 | `return np.column_stack([v[rows] for v in columns.values()])` | Stack the twelve predictors side by side, producing a matrix with one row per candidate. |

**Leakage test.** Imagine a copy of the data in which every afternoon label on the target date is reversed. The predictors must stay identical. [The test](../tests/test_stockout.py) makes that change and also changes future sales. The model can still use yesterday's outcome because that afternoon has already finished.

## 3. Learn two ranking models

**Training** means using examples where the answer is already known to learn a relationship between inputs and the answer. Picture a table with twelve columns of information, called `x`, and a separate column of zeros and ones, called `y`. Each row has a matching answer. Inference means using the fitted relationship on a new morning.

### Logistic regression

Suppose one input is morning sales. Subtract the training mean, then divide by the training standard deviation. If the mean is 10 and the standard deviation is 2, a morning with 14 becomes (14 − 10) / 2 = 2. That means two standard deviations above average. The scaler learns these quantities on the training fold and reuses them unchanged for predictions.

The model adds up weighted inputs and an intercept to obtain a number called the log-odds, `z = intercept + w1*x1 + ... + w12*x12`. The sigmoid transforms it into a probability, `p = 1 / (1 + exp(-z))`. Zero gives 50%. A value of ln(3) gives 75%, or odds of three to one. A coefficient of 0.2 would multiply the odds by exp(0.2), about 1.22, per standardized unit holding the other inputs fixed. It would be wrong to call this a 20 percentage point increase.

Training penalizes confident mistakes. For an actual event the log loss is `-ln(p)`. For a non-event it is `-ln(1-p)`. When an event happens, predicting 0.9 costs about 0.105 and predicting 0.1 costs about 2.303. Logistic regression also penalizes large weights by default. Scaling makes this penalty more comparable across inputs.

### LightGBM

A decision tree asks a sequence of yes/no questions. For example, did sales exceed the usual level, and among those products was historical risk high? Each final group is a leaf. Different groups can respond differently to the same sales increase. These questions illustrate interactions, without claiming they are the exact learned splits.

Boosting trains trees sequentially. With binary log loss, the negative gradient with respect to the current log-odds is `y - p`. An event with p = 0.2 gives +0.8, pushing the prediction upward. A non-event at the same score gives −0.2. LightGBM uses this feedback and the curvature of the loss to compute leaf adjustments. The learning rate scales each adjustment before it is added to the running log-odds. A sigmoid converts the final sum to a score.

Both models learn from binary loss. **We choose between policies using hits under the actual check budget.** A probability model and a decision rule are separate parts of the system.

### Fit, rank and predict, line by line

| Line | Code | Purpose |
| ---: | --- | --- |
| 83 | `def fit(data, cutoff):` | Define the fit function. The cutoff is the first date reserved for prediction. |
| 84 | `rng = np.random.default_rng(42)` | Seed a local random number generator for reproducible sampling. |
| 85 | `blocks, labels = [], []` | Create lists to collect daily predictor matrices and matching labels. |
| 86 | `for day in range(LOOKBACK, cutoff):` | Skip the 28 warm-up dates. Python excludes the cutoff, keeping the replay week out of fitting. |
| 87 | `pool = np.flatnonzero(data["eligible"][day])` | Get positions where the product was eligible that morning. |
| 88 | `sample = rng.choice(pool, min(10_000, pool.size), replace=False)` | Take at most 10,000 distinct examples per day to limit memory. This gives large days less weight per row. It does not balance the classes. |
| 89 | `blocks.append(matrix(features(data, day), sample))` | Build features as of that day, then keep the sampled positions. |
| 90 | `labels.append(data["event"][day, sample])` | Select the answers using exactly the same positions. |
| 91 | `x, y = np.vstack(blocks), np.concatenate(labels)` | Stack daily tables vertically and join daily answer vectors end to end. |
| 92 | `logistic = make_pipeline(StandardScaler(), LogisticRegression(max_iter=300))` | Chain the scaler and classifier. The solver can take up to 300 iterations to converge. |
| 93 | `with threadpool_limits(limits=2):` | Limit numerical library threads on this laptop. |
| 94 | `logistic.fit(x, y)` | Estimate training means, scales and logistic coefficients. |
| 95 | `trees = lgb.LGBMClassifier(objective="binary", n_estimators=100, learning_rate=0.06,` | Build a binary model with 100 trees. Apply 6% of each new adjustment. |
| 96 | `num_leaves=24, min_child_samples=200, n_jobs=3,` | Limit each tree to 24 leaves. A minimum leaf size of about 200 discourages fitting tiny groups. Use three workers. |
| 97 | `random_state=42, deterministic=True, force_col_wise=True,` | Use a fixed seed and deterministic column-wise CPU training to improve reproducibility. |
| 98 | `verbosity=-1)` | Suppress training messages. |
| 99 | `trees.fit(x, y)` | Learn from the same rows as logistic regression. Trees can split directly on raw values. |
| 100 | `return logistic, trees` | Send both fitted models back to the replay. |
| 103 | `def rank(store, product, score):` | Accept parallel arrays for store IDs, product IDs and one policy's scores on a date. |
| 104 | `"""Rank within each store, highest score first. Ties go to lower product ID."""` | Document the tie rule so Python and SQL make the same picks. |
| 105 | `order = np.lexsort((product, -score, store))` | NumPy uses the last key first. Sort by store, descending score, then ascending product ID. |
| 106 | `sorted_store = store[order]` | Read the reordered store IDs. |
| 107 | `starts = np.r_[0, np.flatnonzero(np.diff(sorted_store)) + 1]` | Find where the store changes and prepend zero for the first group. |
| 108 | `positions = np.arange(len(order))` | Count row positions starting at zero. |
| 109 | `ranks = np.empty_like(order)` | Allocate one output slot per input row. |
| 110 | `ranks[order] = 1 + positions - np.repeat(starts, np.diff(np.r_[starts, len(order)]))` | Subtract the group's start position and add one. Assign back into the original row order. |
| 111 | `return ranks` | Return the per-store rank of every candidate. |
| 114 | `def predict_day(data, day, models):` | Start a single morning prediction using the already fitted models. |
| 115 | `rows = np.flatnonzero(data["eligible"][day])` | Restrict the decision to eligible products. |
| 116 | `columns = features(data, day)` | Calculate the twelve columns using that morning and completed history. |
| 117 | `x = matrix(columns, rows)` | Select the eligible rows in the expected column order. |
| 118 | `logistic, trees = models` | Unpack the two fitted objects. |
| 119 | `scores = {` | Collect all four deterministic strategies in one dictionary. |
| 120 | `"bestsellers": columns["sales"][rows],` | Use morning sales as the first rule. These scores are sales amounts, not probabilities. |
| 121 | `"history": columns["risk_28d"][rows],` | Use the smoothed 28-day rate as the second rule. |
| 122 | `"logistic": logistic.predict_proba(x)[:, 1],` | Take every row and column index 1, the probability of the positive class. |
| 123 | `"lightgbm": trees.booster_.predict(x, num_threads=3),` | Request binary probabilities directly from the fitted LightGBM booster. |
| 124 | `}` | Finish the dictionary. |
| 125 | `return rows, scores` | Return candidate positions and scores. The current outcome has played no role. |

Try the rank operation by hand. After sorting, store IDs might be `[2, 2, 2, 9, 9]`. Group starts are `[0, 3]`. Repeat the starts once per product to get `[0, 0, 0, 3, 3]`. Subtract from `[0, 1, 2, 3, 4]` and add one. The result is `[1, 2, 3, 1, 2]`. That reset ensures a large store cannot consume another store's checks.

### What did the model learn?

Open [features.csv](../reports/phase8/features.csv). The largest share of LightGBM's training split gain, 44.02%, came from the difference between today's morning sales and the previous 28-day average. The 28-day risk accounted for 24.61%. Gain measures the improvement in the training objective attributed to splits on a feature. It cannot tell us how many stockouts an intervention would prevent.

A subtle limitation is that sales difference equals sales minus usual sales. All three columns appear in the model. They contain overlapping information, and it is impossible to vary one independently while fixing both others. Avoid causal interpretations of individual logistic coefficients or tree gains. Another simplification is encoding weekday as 0 to 6, which gives logistic regression a linear weekday effect and treats Sunday and Monday as far apart.

## 4. Replay the decision in order

A backtest replays what we could have known at earlier decision times, then checks what happened. A random row split could use later dates from the same store and product to train a model for yesterday. Instead we move the cutoff forward, expanding the available fitting history. The first 28 dates, March 28 through April 24, initialize features.

| Fold | Eligible fitting dates, sampled daily | Replay dates, every eligible row | LightGBM precision |
| --- | --- | --- | ---: |
| 1 | Apr 25 – Jun 4 | Jun 5–11 | 47.13% |
| 2 | Apr 25 – Jun 11 | Jun 12–18 | 51.09% |
| 3 | Apr 25 – Jun 18 | Jun 19–25 | 49.92% |
| Locked comparison | Apr 25 – Jun 25 | Jun 26 – Jul 2 | 45.21% |

The model stays fixed for seven days. The inputs change every morning. On June 27, June 26's afternoon outcome can enter history because that day has finished. It could never enter the prediction for June 26 itself. This is a sequence of daily decisions. Predicting all seven dates on June 26 would require a different design.

[backtest.py](../scripts/backtest.py) starts with imports, the calendar origin and the report path. Lines 19–24 save CSV files, rounding floating point results for display after ranking. Here is the evaluation code in execution context.

### How to count fairly

| Line | Code | Purpose |
| ---: | --- | --- |
| 27 | `def measure(store, event, ranks):` | Compare the four rankings on the same eligible rows. |
| 28 | `sizes = np.bincount(store)` | Count products by integer store ID. Missing IDs have zero rows. |
| 29 | `events = np.bincount(store, weights=event)` | Count actual events per store by using the binary labels as weights. |
| 30 | `slots = np.minimum(sizes, 5)` | Cap checks at five. A store with three products gets three. |
| 31 | `chances = slots / np.maximum(sizes, 1)` | For uniform draws the chance of any item being chosen is slots divided by store size. Guard against empty groups. |
| 32 | `hits = {"random": (events * chances).sum()}` | Multiply each store's events by its inclusion chance and add. This expectation can be fractional. |
| 33 | `for name, positions in ranks.items():` | Visit each deterministic strategy. |
| 34 | `picked = positions <= 5` | Create a Boolean mask for positions 1 to 5. |
| 35 | `if not np.array_equal(np.bincount(store[picked], minlength=len(sizes)), slots):` | Compare actual picks with permitted slots in every store, including empty groups. |
| 36 | `raise ValueError("Unequal check budgets")` | Stop if any policy has a different workload. |
| 37 | `hits[name] = int(event[picked].sum())` | Select the answers for chosen products. Summing true values counts hits. |
| 38 | `return dict(eligible=len(event), events=int(event.sum()), checks=int(slots.sum()),` | Return candidate count, event count and total checks. |
| 39 | `ceiling=int(np.minimum(events, slots).sum()), **hits)` | Sum the maximum possible hits in each store. Expand the policy dictionary into the same record. |
| 42 | `def summarize(period, rows):` | Combine the daily records for a week or a set of weeks. |
| 43 | `totals = {key: sum(row[key] for row in rows) for key in rows[0] if key != "date"}` | Add counts by field. Skip the date string. |
| 44 | `return [dict(period=period, policy=name, eligible=totals["eligible"],` | Create one report row per policy using the same overall candidate count. |
| 45 | `events=totals["events"], checks=totals["checks"], hits=totals[name],` | Include total events, total checks and policy-specific hits. |
| 46 | `max_hits=totals["ceiling"],` | Include the best possible hit count given the cap. |
| 47 | `precision_pct=100 * totals[name] / totals["checks"],` | Precision answers how many of every 100 checks would identify an event. |
| 48 | `recall_pct=100 * totals[name] / totals["events"])` | Recall answers how many of every 100 events were covered. |
| 49 | `for name in ("random", *POLICIES)]` | Repeat the calculation for random and the four named policies. |
| 52 | `def replay(data, cutoff, directory=None):` | Replay the week. Only the final run needs a directory for candidate details. |
| 53 | `print("Fitting through", START + timedelta(days=cutoff - 1), flush=True)` | Print the last fitting date, one day before scoring. |
| 54 | `models = fit(data, cutoff)` | Fit both models once outside the daily loop. |
| 55 | `records = []` | Start a list for the daily results. |
| 56 | `for day in range(cutoff, cutoff + 7):` | Visit seven days beginning on the cutoff. |
| 57 | `dt = (START + timedelta(days=day)).isoformat()` | Convert the day number to an ISO date string. |
| 58 | `rows, scores = predict_day(data, day, models)` | Get eligible positions and scores for the current morning. |
| 59 | `store = data["store_id"][day, rows]` | Look up store IDs for those positions. |
| 60 | `product = data["product_id"][day, rows]` | Look up product IDs for those positions. |
| 61 | `ranks = {k: rank(store, product, v) for k, v in scores.items()}` | Turn each vector of scores into within-store ranks. |
| 62 | `# Reveal the labels only after ranking.` | Keep the outcome separate until the decision has been made. |
| 63 | `event = data["event"][day, rows]` | Fetch the correct labels using the same positions. |
| 64 | `records.append(dict(date=dt, **measure(store, event, ranks)))` | Measure the picks and save one dated row. |
| 65 | `if directory is not None:` | Check if detailed exports were requested. |
| 66 | `write_detail(directory, dt, store, product, event, scores, ranks)` | Save all scores, ranks and outcomes for auditing. |
| 67 | `return records, models` | Return seven summary rows and the fitted objects. |

**Check your intuition.** Suppose store A has eight events in ten products. Store B has one event in ten. Five slots in each store give an expected 8 × 0.5 + 1 × 0.5 = 4.5 random hits. Even with perfect foresight the limit is min(8, 5) + min(1, 5) = 6. Spare capacity cannot travel between stores.

### How the winner was chosen

Lines 70–76 save one local Parquet file per date for the final run. The model selection happens in the next block.

| Line | Code | Purpose |
| ---: | --- | --- |
| 79 | `def development(train):` | Start development using just the training file. |
| 80 | `daily, table = [], []` | Prepare containers for daily results and weekly summaries. |
| 81 | `for fold in (69, 76, 83):` | Day offsets from March 28 give the three June cutoffs. |
| 82 | `records, _ = replay(train, fold)` | Run one week. The underscore means we do not need to keep these fitted models. |
| 83 | `daily.extend(records)` | Append all seven daily records. |
| 84 | `table.extend(summarize(records[0]["date"], records))` | Label the weekly summary by its first date. |
| 85 | `table.extend(summarize("pooled", daily))` | Compute overall totals across 21 days before calculating ratios. This weights each check equally. |
| 86 | `save("development_daily.csv", daily)` | Write the 21 daily observations. |
| 87 | `save("development.csv", table)` | Write the three weekly comparisons plus the pooled comparison. |
| 88 | `totals = {k: sum(row[k] for row in daily) for k in POLICIES}` | Count hits per strategy. Every strategy has the same number of checks. |
| 89 | `selection = dict(policy=max(POLICIES, key=totals.get),` | Choose the highest hit count. An exact tie favors the first strategy listed. |
| 90 | `comparator=max(POLICIES[:2], key=totals.get))` | Repeat for only the two simple rules so there is a credible benchmark. |
| 91 | `save("selection.csv", [selection])` | Save the choices before opening the evaluation file. |
| 92 | `print(selection, totals)` | Print the decision and the evidence behind it. |
| 95 | `def evaluate(train):` | Start a separate evaluation run. |
| 96 | `with (OUT / "selection.csv").open(encoding="utf-8") as file:` | Open the existing development choice. |
| 97 | `selected, = csv.DictReader(file)` | Read the single selection row. The trailing comma requires exactly one. |
| 98 | `check_file(EVAL)` | Verify the publisher's evaluation file. |
| 99 | `later = read_days(EVAL, START + timedelta(days=90), 7)` | Read seven later dates starting after the original 90. |
| 100 | `for key in ("store_id", "product_id"):` | Verify both parts of the product-store identifier. |
| 101 | `if not np.array_equal(train[key][0], later[key][0]):` | Compare ordered pairs across the two files. The loader already checked order within each. |
| 102 | `raise ValueError("Publisher split has different store-product pairs")` | Stop if rows would be aligned to the wrong history. |
| 103 | `data = {k: np.concatenate((train[k], later[k])) for k in train}` | Join the arrays along the date axis. Date slices still control information access. |
| 104 | `directory = TRAIN.parents[1] / "derived" / "noon"` | Choose a local directory for scores. |
| 105 | `directory.mkdir(parents=True, exist_ok=True)` | Create missing folders. |
| 106 | `daily, models = replay(data, 90, directory)` | Use day 90 as the cutoff. Fit on earlier dates and score the following week. |
| 107 | `table = summarize("holdout", daily)` | Pool the resulting counts. |
| 108 | `save("holdout.csv", table)` | Save the comparison table. |
| 109 | `save("holdout_daily.csv", daily)` | Save individual days to check consistency. |

The three development weeks produced **46,500 hits in 94,164 checks** for LightGBM. Its 49.38% beat logistic regression at 46.12%, history at 38.95% and bestsellers at 30.85%. Both LightGBM and the history comparator were recorded in [selection.csv](../reports/phase8/selection.csv) before downloading the last week. The final replay reports every strategy for transparency. It never chooses a new winner from those results.

Lines 110–115 pair feature names with logistic weights and tree gain. Lines 116–129 group predicted probabilities into ten bands and compare them with observed frequencies. Lines 130–139 export the worked store example and print the chosen policies and counts. Lines 141–155 parse the command line, verify the training file and choose development or final evaluation.

### Turn the final week into an interview answer

| LightGBM decision | Afternoon event | No event | Total |
| --- | ---: | ---: | ---: |
| Picked for review | 14,187 | 17,195 | 31,382 |
| Left off list | 49,189 | 229,955 | 279,144 |
| Total | 63,376 | 247,150 | 310,526 |

- **Precision** = 14,187 / 31,382 = 45.21%. These are hits per check.
- **Recall** = 14,187 / 63,376 = 22.39%. These are hits per actual event.
- **Absolute gain** = (14,187 − 10,760) / 31,382 = 10.92 percentage points over history.
- **Relative gain** = 3,427 / 10,760 = 31.85% more hits at the same workload.
- **Recall ceiling** = 26,933 / 63,376 = 42.50%. Even perfect ordering would miss 36,443 events under these local limits.

A model that always predicts availability would get 247,150 / 310,526 = 79.59% accuracy while finding zero events. It would also fail to provide a prioritized list. This is why we lead with precision at the store's budget and report recall alongside it.

**Calibration** asks whether a score of 0.3 corresponds to roughly 30 events per 100 such predictions. The [calibration table](../reports/phase8/calibration.csv) lets you compare means within each band. The Brier score averages `(p - y)²` across candidates. An event with p = 0.8 contributes 0.04. A non-event at the same score contributes 0.64. Sum the squared errors for a model across bins and divide by its total count. LightGBM scored 0.1408 versus 0.1485 for logistic regression. Lower is better. Among the selected products, mean risk was 47.40% and the actual rate was 45.21%, so the model overpredicted risk on average there.

Read the [business report](../reports/phase8/README.md) for the full comparison. The model beat history each day, yet 74 stores lost hits over the week. The 310,526 rows include repeated stores, products and dates. Treating them all as independent draws would overstate how much we know about future weeks.

## 5. Reproduce the study

Start in the project root in PowerShell. If you have already done Phase 7, reuse the virtual environment. For a new checkout, first run `python -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/stockout_example.py
.\.venv\Scripts\python.exe scripts/fetch_train.py
.\.venv\Scripts\python.exe scripts/backtest.py
```

Check [the selection](../reports/phase8/selection.csv) against [the protocol](noon-protocol.md). The development result should give LightGBM and history. The next commands reproduce the published comparison. The evaluation results are now known. Future changes need fresh dates for another independent test.

```powershell
.\.venv\Scripts\python.exe scripts/fetch_eval.py
.\.venv\Scripts\python.exe scripts/backtest.py --evaluate
.\.venv\Scripts\python.exe scripts/audit_backtest.py
```

The [audit](../scripts/audit_backtest.py) reads raw hourly lists again and uses a full join to catch missing or extra keys. It recalculates each ranking in SQL with `row_number()` and compares it with the Python result. The seven local candidate files are in `data/derived/noon`. Git keeps the smaller summary tables and one worked example. To regenerate the optional chart, install `matplotlib==3.11.2` in the interpreter that runs [plot_stockout.py](../scripts/plot_stockout.py).

### Verify it in PostgreSQL

With the [Phase 5 warehouse](postgresql-warehouse.md) already built and running, add `--warehouse` to the audit command. This loads the [separate evaluation table](../sql/postgres/11_noon_backtest.sql). The original training calendar still ends June 25. Repeated runs check that existing predictions match.

```sql
SELECT product_id, round(lightgbm::numeric, 4) AS risk,
       lightgbm_rank, lightgbm_rank <= 5 AS picked, event
FROM warehouse.fact_noon_backtest
WHERE dt = DATE '2024-06-26' AND store_id = 86
ORDER BY lightgbm_rank;
```

Cover the event column. Choose the first five, then check whether you found product 44. Next, reproduce the headline by aggregating the store-day view. Multiplying by 100.0 keeps fractional percentages.

```sql
SELECT sum(checks) AS checks,
       sum(model_hits) AS hits,
       sum(model_hits - history_hits) AS extra_hits,
       round(100.0 * sum(model_hits) / sum(checks), 2) AS precision_pct,
       round(100.0 * sum(model_hits) / sum(events), 2) AS recall_pct
FROM reporting.noon_backtest;
```

You should get 31,382 checks, 14,187 hits, 3,427 extra hits, 45.21% precision and 22.39% recall.

## Interview practice

Try each answer aloud before opening it.

<details>
<summary>Why did you avoid a 50% threshold?</summary>

The question was which five products deserve attention. A fixed threshold can leave the team with no candidates or more than it can check. At store 86 the fourth-ranked product had only 11.10% predicted risk and was the only event. Ranking fits the fixed workload. If each check had a known cost and benefits varied, I would revisit the decision rule.
</details>

<details>
<summary>Could the model have cheated by reading tomorrow's sales?</summary>

I limited predictors to the completed morning and earlier dates. I fit preprocessing within each training window. A test changes the current afternoon labels and future sales and checks that the current features stay identical. I also recomputed the rankings and outcomes independently in SQL.
</details>

<details>
<summary>Why use a more complex model when history already works?</summary>

History was my strongest simple rule. LightGBM could learn how unusually high morning sales interact with historical risk. It beat history in all three development windows and found 3,427 extra events on the later week at the same workload. I would inspect the 74 stores where it lost hits and check performance on more weeks before rolling it out.
</details>

<details>
<summary>What would you say if a manager asked how much money you saved?</summary>

I measured how well we could identify risk. The file has normalized sales and no record of a manager acting on these recommendations. I would run a store-level randomized pilot and collect labor, completed checks, replenishment, stockout duration, margins and waste before estimating net value.
</details>

**Practice exercise.** Reduce the budget to three for the eight products in store 86. Which metrics change? Rank four drops out. Both precision and recall fall to zero. Now raise the budget to eight. Recall is 100% again but precision falls to 12.5%. More checks can find more events while making each check less productive.

**Resume bullet**

Backtested a LightGBM stockout ranking across 898 stores using Python and SQL, identifying 3,427 additional afternoon stockouts over a 28-day history rule in 31,382 simulated checks on a held-out week.
