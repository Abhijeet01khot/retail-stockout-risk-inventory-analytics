# Phase 7 • Estimating hidden demand in Python

[Results](../reports/phase7/README.md) · [One example](#1-one-product-by-hand) · [NumPy](#2-from-one-item-to-50000) · [Models](#3-how-the-models-learn) · [Statistics](#4-scoring-without-peeking) · [Warehouse](#5-reproduce-the-results) · [Practice](#interview-practice)

**The question.** If an item became unavailable, what would it have sold had it stayed available? We can observe fulfilled sales. We cannot directly observe the counterfactual, the outcome under a different inventory condition. We forecast expected sales under availability and subtract what was already sold. That difference is an estimate.

When inventory limits what can be sold, the measured quantity can fall short of demand. This is **censoring**. In a simplified example, if ten people want an item and only six are available, recorded sales can reach six while demand is ten. In our data the label describes an hour. Some customers could buy before stock ran out. Even positive sales can be censored.

## 1. One product by hand

Run this small [worked example](../scripts/demand_example.py) from the project folder. It reads the real file. It needs only DuckDB and the downloaded training data.

```powershell
.\.venv\Scripts\python.exe scripts/demand_example.py
```

On Wednesday 12 June 2024 at 4 pm, store 564 had product 129 flagged out. We will estimate the quantity without using sales on 12 June. Of the preceding 28 dates, only three had this item marked available at 4 pm.

| Date | Day | Recorded sales while available |
| --- | --- | ---: |
| 17 May | Friday | 0.100 |
| 3 June | Monday | 0.300 |
| 10 June | Monday | 0.100 |

1. The **recorded mean** takes all 28 observations. The sum is 0.5. Dividing by 28 gives **0.017857**.
2. The **available mean** uses the three observations above. Dividing 0.5 by 3 gives **0.166667**. An available hour with zero sales would also count.
3. There were no available Wednesdays at this hour. The **weekday blend** falls back to the available mean of 0.166667.
4. The flagged hour had 0 recorded sales. The blend's modeled difference is 0.166667. LightGBM gave 0.135398. Neither has a known correct answer here.

This is a thin-history example. A large gap between two methods can result from the tiny denominator. Three available observations deserve caution.

### First Python program, line by line

Python uses indentation to show which instructions belong together. `=` stores a value and `==` compares values. Each row contains a date, quantity and flag. The source's list indices start at 1 in DuckDB. Python's row positions start at 0.

| Line | Code | Purpose |
| ---: | --- | --- |
| 1 | `"""Reproduce the Wednesday estimate for store 564 and product 129 by hand."""` | A docstring summarizes the script. Triple quotes also allow text to span several lines. |
| 3 | `from datetime import date, timedelta` | Import a date type and a duration type for date subtraction. |
| 5 | `import duckdb` | Load the library that reads the Parquet file. |
| 7 | `from fetch_train import TRAIN, verify` | Reuse the project path and checksum function. |
| 10 | `def main():` | Define the main function. Parentheses here mean it takes no arguments. |
| 11 | `verify(TRAIN)` | Check the download against the publisher's hash before using any numbers. |
| 12 | `target = date(2024, 6, 12)` | Build the calendar date of the example. |
| 13 | `with duckdb.connect() as db:` | Open a temporary database connection and close it when the indented block ends. |
| 14 | `db.read_parquet(str(TRAIN)).create_view("train")` | Create a view pointing to the file. |
| 15 | `rows = db.execute("""` | Start a SQL command inside a Python string. |
| 16 | `SELECT dt::date, hours_sale[17], hours_stock_status[17]` | Select the date, sales and status in position 17, the hour beginning at 16. |
| 17 | `FROM train` | Read the training view. |
| 18 | `WHERE store_id = 564 AND product_id = 129` | Isolate a specific store and product. |
| 19 | `AND dt::date BETWEEN ? AND ?` | Use placeholders for the first and last dates. BETWEEN includes both. |
| 20 | `ORDER BY dt` | Sort oldest first so the target is last. |
| 21 | `""", [target - timedelta(days=28), target]).fetchall()` | Bind the two dates and collect the rows as a Python list. |
| 23 | `history, outcome = rows[:-1], rows[-1]` | Slice off the last row for the outcome. Negative indexing counts from the end. |
| 24 | `if len(history) != 28 or outcome[0] != target or outcome[2] != 1:` | Confirm that the history has four weeks and the target really is flagged. |
| 25 | `raise ValueError("Worked example no longer matches the training snapshot")` | Stop if the example no longer matches the file. |
| 27 | `available = []` | Start an empty list to collect observations marked available. |
| 28 | `wednesdays = []` | Create a second list for available observations on the target weekday. |
| 29 | `for day, quantity, flag in history:` | Iterate over the historical rows and unpack each into three named values. |
| 30 | `if flag == 0:` | Keep hours where the flag equals zero. |
| 31 | `available.append(quantity)` | Add the quantity to the available list, even when the quantity itself is zero. |
| 32 | `if day.weekday() == target.weekday():` | Compare weekday numbers. Python uses Monday 0 through Sunday 6. |
| 33 | `wednesdays.append(quantity)` | Save matching Wednesday quantities. |
| 34 | `print(day, "available sales", quantity)` | Show the observations so someone can check the calculation. |
| 36 | `baseline = sum(row[1] for row in history) / len(history)` | Sum the second field for all rows, then divide by the number of rows. |
| 37 | `typical = sum(available) / len(available)` | Compute the mean for just the available observations. This particular case has three. |
| 38 | `blended = (sum(wednesdays) + 4 * typical) / (len(wednesdays) + 4)` | Give the broader mean a weight of four. The next section explains that choice. |
| 39 | `print(f"Recorded average: {baseline:.6f}")` | Print the baseline. The format .6f displays six digits after the decimal. |
| 40 | `print(f"Available average: {typical:.6f}")` | Display the available mean. |
| 41 | `print(f"Available Wednesdays: {len(wednesdays)}")` | Report the sample size for this weekday. |
| 42 | `print(f"Weekday blend: {blended:.6f}")` | Show the blended estimate. |
| 43 | `print(f"Observed during flag: {outcome[1]:.6f}")` | Reveal sales in the target hour only after computing the prediction. |
| 44 | `print(f"Modeled difference: {blended - outcome[1]:.6f}")` | Subtract those sales so we never count them twice. |
| 47 | `if __name__ == "__main__":` | Run the program only when launched as a script. |
| 48 | `main()` | Call the function defined on line 10. |

### Why add four?

The four-week window gives at most four observations for a specific weekday. A single unusual Wednesday can move their average sharply. **Shrinkage** means pulling that average toward a more stable reference. We give the in-stock mean a weight of four. That is a modeling choice, not a universal constant. The same weekdays also contribute to the broader reference.

```text
weekday estimate = (sum on matching available weekdays + 4 × available mean)
                   / (count of matching available weekdays + 4)
```

For a made-up case with two matching observations of 0.6 and 0.4 and a broader available mean of 0.2, the result is (1.0 + 0.8) / 6 = **0.30**. The two-day average alone is 0.50. With four matching dates, the two means have equal weight. With none, the broader mean carries all the weight. If even that is missing, the main program uses the network mean at that hour over the preceding 28 days.

## 2. From one item to 50,000

[Open demand.py](../scripts/demand.py). NumPy stores numbers in arrays. A two-dimensional array is like a spreadsheet. Imagine stacking 90 sheets, one per date. Each sheet has 50,000 rows and 16 hourly columns. `sales[day, pair, hour]` reads one cell. Here hour index 0 means 6 am and index 10 means 4 pm. The store-product position is an array index, not a product ID.

### Reading the panel

| Line | Code | Purpose |
| ---: | --- | --- |
| 1 | `"""Historical forecasts of normalized sales for one store-product-hour at a time."""` | State the unit of prediction. |
| 3 | `from datetime import date, timedelta` | Import calendar arithmetic. |
| 5 | `import duckdb` | DuckDB extracts the columns. |
| 6 | `import lightgbm as lgb` | LightGBM trains decision trees. |
| 7 | `import numpy as np` | Use np as the short name for NumPy. |
| 9 | `START = date(2024, 3, 28)` | Day zero is the first date in the source. |
| 10 | `LOOKBACK, VALID, TEST, END = 28, 62, 76, 90` | Set history length, validation start, test start and the exclusive end index. |
| 11 | `MODELS = ("recorded_mean", "weekday", "lightgbm")` | Set the order of methods for every comparison and database export. |
| 14 | `def read_panel(path):` | Define the data reader. |
| 15 | `"""Build aligned [day, store-product, trading hour] arrays from the audited file."""` | Describe its three axes. |
| 16 | `sales = np.empty((END, 50_000, 16), dtype=np.float64)` | Reserve space for 72 million sales values. Empty arrays must be filled before reading. |
| 17 | `flags = np.empty_like(sales, dtype=bool)` | Reserve the same shape for true/false flags. |
| 18 | `with duckdb.connect() as db:` | Open an in-memory connection. |
| 19 | `db.execute("SET threads = 3")` | Bound the number of query threads. |
| 20 | `db.read_parquet(str(path)).create_view("train")` | Name the verified Parquet source. |
| 21 | `# Read primitive columns in batches to avoid millions of Python lists.` | Read individual numbers to avoid holding millions of Python lists. |
| 22 | `for first in range(0, END, 10):` | Load nine batches of ten days each for this pinned file. |
| 23 | `columns = ", ".join(` | Join SQL column expressions with commas. |
| 24 | `f"hours_sale[{h + 7}] AS y{h}, hours_stock_status[{h + 7}] AS f{h}"` | For each clock hour take one sales and one status entry. DuckDB position seven is 6 am. |
| 25 | `for h in range(16)` | Generate offsets 0 through 15. |
| 26 | `)` | End the column generator. |
| 27 | `rows = db.sql(f"""` | Build the batch query. |
| 28 | `SELECT store_id, product_id, dt::date - DATE '{START}' AS day_no, {columns}` | Convert calendar dates to integer positions and select hourly values. |
| 29 | `FROM train` | Use the training split only. |
| 30 | `WHERE dt::date - DATE '{START}' BETWEEN {first} AND {first + 9}` | Select ten consecutive dates. |
| 31 | `ORDER BY day_no, store_id, product_id` | Put every store and product in the same position each day. |
| 32 | `""").fetchnumpy()` | Fetch the result as NumPy columns. |
| 33 | `if first == 0:` | Only the first batch needs to initialize the ID mapping. |
| 34 | `stores = rows["store_id"][:50_000].copy()` | Copy the first day's store IDs. |
| 35 | `products = rows["product_id"][:50_000].copy()` | Copy the corresponding product IDs. |
| 36 | `if not (np.array_equal(rows["day_no"], np.repeat(np.arange(first, first + 10), 50_000))` | Check that each date appears exactly 50,000 times and in order. |
| 37 | `and np.all(rows["store_id"].reshape(10, -1) == stores)` | Verify store order day by day. |
| 38 | `and np.all(rows["product_id"].reshape(10, -1) == products)):` | Verify product order day by day. |
| 39 | `raise ValueError("Date or store-product alignment changed")` | Stop if a position would refer to different products on different days. |
| 40 | `for h in range(16):` | Loop over the hours in this batch. |
| 41 | `sales[first:first + 10, :, h] = rows[f"y{h}"].reshape(10, -1)` | Reshape the sales column into ten dates by 50,000 pairs and fill one hour. |
| 42 | `flags[first:first + 10, :, h] = rows[f"f{h}"].reshape(10, -1)` | Do the same for the flags. |
| 43 | `if flags.sum() != 14_311_536 or flags[TEST:].sum() != 2_105_235:` | Compare total and test flags against audited warehouse counts. |
| 44 | `raise ValueError("Hourly flags disagree with PostgreSQL")` | Abort on a window or alignment discrepancy. |
| 45 | `return sales, flags, stores, products` | Return sales, flags and the mapping back to real IDs. |

### Calculating history without looking ahead

The slice `sales[day - 28:day]` includes the left endpoint and excludes the right endpoint. For June 12, it ends on June 11. In NumPy, `axis=0` means combine rows along the first dimension, here the days. The result still has a separate value for every product, store and hour.

| Line | Code | Purpose |
| ---: | --- | --- |
| 48 | `def history(sales, flags, day):` | Build predictors for a single forecast day. |
| 49 | `"""Only days strictly before the forecast date may contribute features."""` | State the information cutoff. |
| 50 | `if day < LOOKBACK:` | Check whether four weeks are present. |
| 51 | `raise ValueError("Need four complete weeks of history")` | Reject shorter windows. |
| 52 | `y = sales[day - LOOKBACK:day]` | Read only earlier sales. |
| 53 | `available = ~flags[day - LOOKBACK:day]` | Flip the boolean flags. An unflagged observation becomes True. |
| 54 | `count = available.sum(axis=0)` | Add True values as ones to count available days. |
| 55 | `total = np.sum(y, axis=0, where=available)` | Sum those available sales. A recorded zero remains in the denominator. |
| 56 | `# When a pair has no available observations, borrow the overall hour mean.` | Explain the sparse-history rule. |
| 57 | `hour_count = count.sum(axis=0)` | Add observation counts across pairs for each hour. |
| 58 | `if np.any(hour_count == 0):` | Detect an hour without any source of historical evidence. |
| 59 | `raise ValueError("No available history anywhere for a trading hour")` | Refuse to invent a substitute in that case. |
| 60 | `pool = total.sum(axis=0) / hour_count` | Divide all available sales for each clock hour by the corresponding count. |
| 61 | `typical = np.divide(total, count, out=np.broadcast_to(pool, count.shape).copy(),` | Begin with copies of the hourly network averages in every pair position. |
| 62 | `where=count > 0)` | Overwrite those defaults only where local history exists. This avoids division by zero. |
| 63 | `same_count = available[::7].sum(axis=0)` | Take every seventh date, starting 28 days back. These are the four previous matching weekdays. |
| 64 | `same_total = np.sum(y[::7], axis=0, where=available[::7])` | Sum sales for the matching dates that were available. |
| 65 | `weekday = (same_total + 4 * typical) / (same_count + 4)` | Apply the weighted formula from the example. |
| 66 | `recent_count = available[-7:].sum(axis=0)` | Find how many of the last seven dates were available. |
| 67 | `recent_total = np.sum(y[-7:], axis=0, where=available[-7:])` | Sum available sales in the last week. |
| 68 | `recent = (recent_total + 4 * typical) / (recent_count + 4)` | Smooth this more recent mean too. It becomes a feature for LightGBM. |
| 69 | `return {"recorded_mean": y.mean(axis=0), "typical": typical, "weekday": weekday,` | Return named arrays. The unfiltered average intentionally retains flagged sales as a benchmark. |
| 70 | `"recent": recent, "available_days": count, "same_days": same_count,` | Include the seven-day estimate and counts of supporting dates. |
| 71 | `"recent_days": recent_count}` | End the dictionary with recent support. |

## 3. How the models learn

| Dates in 2024 | Purpose | What changes |
| --- | --- | --- |
| 28 Mar – 24 Apr | Warm-up, 28 days | Supply the initial history |
| 25 Apr – 28 May | Fit, 34 days | Learn tree rules from 816,000 sampled observations |
| 29 May – 11 Jun | Validation, 14 days | Choose the method with the smallest store-day WAPE |
| 12 Jun – 25 Jun | Historical test, 14 days | Score all competitors and estimate flagged-hour scenarios |

These are chronological windows within the training file. Daily forecasts roll forward. On June 13, June 12 sales are now legitimate historical records, including yesterday's temporarily masked observations. Each mask hides a label for that day's prediction only. The learned tree rules stay fixed.

A **feature** is something the model can use before making a prediction. A **label** is the value it tries to predict. LightGBM learns small decision trees. Each tree splits examples into groups, for example by historical sales and hour. Later trees adjust the ensemble to reduce prediction loss. This differs from the weekday blend, whose formula we chose directly.

| Line | Code | Purpose |
| ---: | --- | --- |
| 74 | `def features(stats, pair, hour, day):` | Select rows of the predictor arrays. |
| 75 | `dow = (START + timedelta(days=day)).weekday()` | Compute the target weekday from the calendar. |
| 76 | `columns = [pair_values[pair, hour] for pair_values in stats.values()]` | Extract one value from each named historical predictor at every chosen position. |
| 77 | `return np.column_stack([*columns, hour + 6, np.full(len(pair), dow)])` | Stack seven predictors, clock hour and weekday into nine numeric columns. |
| 80 | `def fit(sales, flags):` | Define the training routine. |
| 81 | `rng = np.random.default_rng(42)` | Use a fixed seed for reproducible sampling. |
| 82 | `inputs, labels = [], []` | Create storage for predictors and observed sales. |
| 83 | `for day in range(LOOKBACK, VALID):` | Iterate over 34 dates. The stop index excludes validation. |
| 84 | `available = np.flatnonzero(~flags[day])` | Find positions that were available on the training date. |
| 85 | `sample = rng.choice(available, size=24_000, replace=False)` | Choose 24,000 different positions each day, with equal sample size per date. |
| 86 | `pair, hour = np.unravel_index(sample, flags[day].shape)` | Convert flat positions to paired row and hour indices. |
| 87 | `inputs.append(features(history(sales, flags, day), pair, hour, day))` | Build predictors using only earlier days. |
| 88 | `labels.append(sales[day, pair, hour])` | Attach observed sales as the target, including zero sales. |
| 89 | `data = lgb.Dataset(np.vstack(inputs), label=np.concatenate(labels))` | Stack the feature blocks and labels in the same order. |
| 90 | `settings = dict(objective="poisson", learning_rate=0.08, num_leaves=24,` | Choose a positive-mean objective, step size 0.08 and at most 24 leaves per tree. |
| 91 | `min_data_in_leaf=200, seed=42, num_threads=3, verbosity=-1,` | Require at least 200 training observations per leaf and limit parallelism. |
| 92 | `deterministic=True, force_col_wise=True)` | Specify deterministic CPU training and a fixed processing layout. |
| 93 | `return lgb.train(settings, data, num_boost_round=90)` | Fit 90 boosting rounds. These are fixed settings, not an optimized search. |
| 96 | `def predict(model, stats, pair, hour, day):` | Define the three-method prediction routine. |
| 97 | `return {` | Start a mapping from model name to estimates. |
| 98 | `"recorded_mean": stats["recorded_mean"][pair, hour],` | Take the 28-day recorded mean including flags. |
| 99 | `"weekday": stats["weekday"][pair, hour],` | Take the in-stock weekday blend. |
| 100 | `"lightgbm": model.predict(features(stats, pair, hour, day), num_threads=3),` | Apply the trained trees to the same positions. No target-date sales enter the feature matrix. |
| 101 | `}` | Close the prediction mapping. |

**Why a Poisson objective for decimals?** The sales scale is nonnegative and contains many zeros. Here Poisson loss is a way to fit a positive conditional mean. The normalized quantities are fractional. No assumption that they are literal Poisson counts is needed for this use of the loss. We do not use a Poisson distribution to generate confidence intervals. The training objective and the business evaluation metric differ.

## 4. Scoring without peeking

We have two populations on each day. A **mask** is a boolean array saying which positions to use. At 4 pm on Wednesday, a product flagged last Wednesday but available today is eligible for the masked test. A product flagged today has no known unconstrained outcome. It goes into the scenario analysis.

| Last week | Today | Role today |
| --- | --- | --- |
| Flagged | Available | Hide the observed sales, predict and score |
| Available | Available | Outside this replay sample |
| Either | Flagged | Estimate a scenario only |

This reuses the calendar pattern of real flags without extracting any current sales to determine the mask. The current flag chooses which outcomes we can score. It is not a predictor of demand. The sample can differ from real stockouts in ways we cannot observe.

| Line | Code | Purpose |
| ---: | --- | --- |
| 104 | `def masks(flags, day):` | Build two separate selectors. |
| 105 | `# Replay last week's stockout pattern where today's sales are observable.` | Match the same weekday, store, product and hour one week earlier. |
| 106 | `return flags[day - 7] & ~flags[day], flags[day]` | The ampersand means elementwise AND. The tilde flips today's boolean flag to available. Return today's real flags separately. |
| 109 | `def errors(actual, estimate, store):` | Measure errors for one date at a time. |
| 110 | `"""Summaries that can be added across dates without averaging percentages."""` | Add raw components across dates so high-volume days receive appropriate weight. |
| 111 | `residual = estimate - actual` | Positive error means overprediction. Negative error means underprediction. |
| 112 | `store_residual = np.bincount(store, weights=residual)` | Group signed errors by integer store ID. NumPy bincount adds the weights with matching IDs. |
| 113 | `return (len(actual), actual.sum(), residual.sum(), np.abs(residual).sum(),` | Keep the row count, sales, net error and total absolute error. |
| 114 | `np.abs(store_residual).sum())` | Sum absolute store errors only after adding the signed errors within each store. |
| 117 | `def score(totals):` | Convert the pooled totals into interpretable measures. |
| 118 | `n, actual, error, absolute, store_absolute = totals` | Unpack the five values in the order returned above. |
| 119 | `if n == 0 or actual == 0:` | Check that there is something to score and the total sales denominator is positive. |
| 120 | `raise ValueError("No observations or zero actual volume for scoring")` | Fail explicitly if percentage errors are undefined. |
| 121 | `return {"hours": int(n), "actual": actual, "mae": absolute / n,` | Divide the absolute hour errors by the number of observations for mean absolute error. |
| 122 | `"hour_wape_pct": 100 * absolute / actual,` | Divide the same absolute errors by total sales to get hourly weighted absolute percentage error. |
| 123 | `"store_day_wape_pct": 100 * store_absolute / actual,` | Use absolute errors on store-day totals for the primary decision measure. |
| 124 | `"bias_pct": 100 * error / actual}` | Divide total signed error by sales to measure systematic overprediction or underprediction. |

### Work out the four statistics

Imagine that we predict three hidden observations on the same day.

| Store | Actual | Estimate | Signed error | Absolute error |
| --- | ---: | ---: | ---: | ---: |
| A | 2 | 1 | −1 | 1 |
| A | 1 | 2 | +1 | 1 |
| B | 3 | 4 | +1 | 1 |
| Total | 6 | 7 | +1 | 3 |

1. **MAE** (mean absolute error) = 3 / 3 = **1 normalized unit per hour**. A prediction can be too high or too low.
2. **Hourly WAPE** = 100 × 3 / 6 = **50%**. An hour with zero actual sales still contributes any absolute prediction error. Unlike a separate percentage error per observation, there is no division by that zero.
3. **Store-day WAPE** = 100 × (|−1 + 1| + |+1|) / 6 = **16.67%**. The two errors in A cancel in A's total. Errors cannot cancel across stores or dates. This is useful for estimating aggregate opportunity but can hide poor item-level forecasts.
4. **Bias** = 100 × (7 − 6) / 6 = **+16.67%**. This time the net error is positive. A model can have zero bias and large MAE.

WAPE can exceed 100%. It is an error ratio, so subtracting it from 100 does not produce classification accuracy. The mask contains 862,593 zero-sales observations out of 1,383,679. In a sparse sample a method predicting small amounts can achieve relatively low absolute error while severely underestimating total demand.

![Measured results](../reports/phase7/model-comparison.png)

We chose store-day WAPE because the decision is how much demand might be hidden at the store level. The weekday method improved this metric from 35.19% to 18.71% in the test. That is **16.47 percentage points** using unrounded scores, or **46.82% relative error reduction**. It had slightly worse hourly WAPE than the recorded mean. LightGBM did best at the store-day level on the later dates. We would need fresh dates to assess a switch.

### Follow the [experiment runner](../scripts/estimate_demand.py)

| Lines | Python operation | Reason |
| --- | --- | --- |
| 1–14 | Import functions and resolve the report folder relative to this file | Keep input verification, modeling and exports separate |
| 17–23 | Write a list of dictionaries with a CSV header and six decimal places | Round for display after scoring |
| 26–31 | Verify the source, build the panel and fit once | Keep validation and test dates out of tree training |
| 32–38 | Loop over validation first, then test. Convert the day index to a date and find masked positions with np.where | All models score identical observations |
| 39–44 | Count rows with fewer than seven prior in-stock observations, then those with none | Check whether the replay resembles the real flags |
| 45–50 | Predict before reading the target. Add error components and save daily diagnostics | Avoid averaging daily percentages |
| 52–57 | Skip actual stockout scenarios during validation. Obtain all three estimates for flagged test hours | Separate scoring from unobservable outcomes |
| 58–61 | Optionally write detail. Test whether every hour of that product-day is flagged | Audit coverage and full-day sensitivity |
| 62–72 | Select subsets, sum predictions and actuals, subtract sales already recorded | Keep the **signed net gap**. Full and partial windows partition the total. Sparse and no-history subsets overlap them |
| 73–76 | Select store 564, product 129 and export the individual predictions | Verify one calculation by hand |
| 78–84 | Divide totals to score each method. On validation only, choose the smallest store-day WAPE | Prevent the test result from determining the selected method |
| 86–97 | Sum across dates for each method and subset. Check hours, positive sales and observed total | Verify the same population as the source |
| 98–106 | Optionally load PostgreSQL and write the six aggregate and example CSVs | Keep detailed predictions local |
| 109–116 | Parse the warehouse switch and manage a temporary CSV if requested | The default run needs only the training file |

**Why signed gaps?** If the estimated amounts are 2 and 4 while observed amounts are 3 and 2, the net difference is (2 − 3) + (4 − 2) = 1. Replacing the negative residual with zero gives 2 and keeps overpredictions selectively. In StockSight clipping increases the weekday scenario from 114,517.32 to 119,997.18. Neither measures known lost revenue.

## 5. Reproduce the results

Run these commands from the repository root after [setup](../README.md#reproduce-the-results). The short example reads a single product. The full run loads the 90-day panel into memory in ten-day batches. The two main arrays use about 648 MB before working memory.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/demand_example.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/estimate_demand.py
```

For PostgreSQL, use the [existing warehouse](postgresql-warehouse.md). With the server running, the following replaces the last command above. It runs the same experiment and loads the predictions. The output chart uses the optional Matplotlib package from Phase 6.

```powershell
.\.venv\Scripts\python.exe scripts/estimate_demand.py --warehouse
.\.venv\Scripts\python.exe -m pip install matplotlib==3.11.2
.\.venv\Scripts\python.exe scripts/plot_demand.py
.\.venv\Scripts\python.exe scripts/local_pg.py psql
```

### Behind the PostgreSQL switch

[Python loader](../scripts/demand_warehouse.py) · [Table and view](../sql/postgres/10_demand.sql) · [Tests](../tests/test_demand.py)

- Lines 12–14 use zip to pair each store, date, product and clock hour with its support and three forecasts. Strict mode detects mismatched array lengths.
- Lines 17–24 rewind the temporary file, create the table if needed and stream one-megabyte chunks into staging. The key is store, date, product and hour. A foreign key ties each observation to the Phase 5 daily fact.
- Lines 25–34 insert rows and update changed predictions on key conflicts. This is a snapshot for this test period. It does not archive previous model versions.
- Lines 35–44 compare the 2,105,235 expected rows, their flag status, observed sales and all model totals with Python before committing. The view retrieves observed sales from the original arrays. No daily sales values are repeated as hourly totals.

In psql, reproduce the example and the aggregate. The view contains the real flags only. The accuracy measures are in [scores.csv](../reports/phase7/scores.csv).

```sql
SELECT available_days, observed, recorded_mean, weekday, lightgbm
FROM reporting.demand_scenarios
WHERE store_id = 564 AND product_id = 129
  AND sales_date = DATE '2024-06-12' AND hour_of_day = 16;

SELECT count(*) AS flagged_hours, sum(observed) AS sold,
       round(sum(weekday)::numeric, 2) AS modeled_total,
       round(sum(weekday_gap)::numeric, 2) AS modeled_difference
FROM reporting.demand_scenarios;
```

## Interview practice

**1. If you cannot observe missed demand, what did you validate?**

<details><summary>Answer</summary>

I tested reconstruction on available hours at times flagged one week earlier. I could score those because recorded sales existed. The true demand in real stockouts is unobserved. The two groups may differ because high demand can itself lead to a stockout.

</details>

**2. Why keep the weekday estimate when LightGBM won the test?**

<details><summary>Answer</summary>

I selected the model using the earlier validation window. The later results showed the ranking could change. If I switched based on the test, those dates would become part of selection. I would assess that switch using later evidence.

</details>

**3. What if the only available observations were zero?**

<details><summary>Answer</summary>

The available mean would be zero. I would not borrow the network estimate because the denominator is positive. The fallback handles missing evidence, which is different from observing zero sales.

</details>

**4. Why not present the three model results as a confidence interval?**

<details><summary>Answer</summary>

The models make different assumptions on the same history. Their spread illustrates sensitivity, but has no specified probability of containing the truth. Hours from the same store and day are correlated, and the two-week test does not capture a full seasonal cycle.

</details>

**5. Can these results go on a resume?**

<details><summary>Defensible wording</summary>

Backtested three demand estimators on 1.38 million masked in-stock observations using Python, NumPy and LightGBM. Reduced store-day WAPE from 35.19% to 18.71% versus a 28-day recorded-sales baseline using an availability-aware weekday estimate.

</details>
