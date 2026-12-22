# Phase 9 | How many products should a store check?

[Try the simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/) · [Business report](../reports/phase9/README.md) · [Rules written before the replay](budget-protocol.md) · [Python](../scripts/budget.py) · [SQL](../sql/postgres/12_inspection_budget.sql)

## 1. Start with one shelf

Imagine the first four checks are done. A fifth item looks risky. An employee could check the shelf, find backroom stock and refill it. Or the employee could discover there is nothing in the back. That difference explains why a correct prediction and a successful intervention are two separate events.

Phase 8 sorted products within each store and date. Phase 9 chooses **how far down each list to go**. This is a discrete optimization problem because the choices are whole numbers. We can inspect every option from zero through ten. There is no need for a new machine learning model.

| Term | Meaning |
| --- | --- |
| Decision variable | A single daily limit k shared by stores |
| Constraint | Choose at most k eligible items per store per day. Spare checks expire locally. |
| Hit | A selected item that later ran out between noon and 6 pm, counted once |
| Intervention success | A check on a hit leads to action that prevents the loss |
| Objective | Maximize expected contribution preserved minus the cost of every inspection |
| Baseline | Five checks with the same ranking method |
| Alternative strategy | Order products by smoothed 28-day history instead of LightGBM |

This optimizes inspection effort. Reorder points and order quantities would need inventory balances, lead times and ordering costs. Human reviewers should also consider availability targets and critical products before changing staffing.

## 2. Calculate the fifth check by hand

The [capacity file](../reports/phase9/capacity.csv) has counts from the historical replay. The [scenario file](../reports/phase9/scenarios.csv) adds assumptions. Keep the two layers separate.

| Later week, LightGBM | Up to four | Up to five | Fifth position only |
| --- | ---: | ---: | ---: |
| Checks | 25,116 | 31,382 | 6,266 |
| Hits | 11,745 | 14,187 | 2,442 |
| Staff hours at two minutes each | 837.20 | 1,046.07 | 208.87 |
| Labor at ₹5 each | ₹125,580 | ₹156,910 | ₹31,330 |
| Expected contribution at 20% success and ₹60 per success | ₹140,940 | ₹170,244 | ₹29,304 |
| Modeled net | ₹15,360 | ₹13,334 | −₹2,026 |

Why 6,266 extra checks when 898 stores × 7 days = 6,286? Twenty store-days had fewer than five eligible products. We cannot spend their unused slots elsewhere.

**Marginal** means the change caused by adding one more position. Here the fifth position identifies 2,442 / 6,266 = 38.97% hits per check. Overall precision at five is higher, 45.21%, because the first four positions pull up the average.

**Expected value** is a probability-weighted average. One correctly identified stockout yields ₹60 with probability 0.20 and ₹0 with probability 0.80. Its expected contribution is ₹12. We still pay ₹5 on every check, including misses. The two minutes per check at ₹150 per hour already produce the ₹5 cost. Do not charge labor twice.

**Break-even** means the expected value equals the cost. Let p be the fraction of correctly flagged events where intervention actually works.

```text
2,442 × p × ₹60 = 6,266 × ₹5
p = 31,330 / 146,520 = 0.213827... ≈ 21.38%
```

At 20% the fifth check loses ₹2,026 relative to stopping at four. At 25% it adds ₹5,300. This threshold compares four with five. It cannot tell us which of all eleven budgets is best.

### Run one calculation without downloading data

From the repository root, run `python scripts/budget_example.py`. This [small program](../scripts/budget_example.py) needs only standard Python.

| Line | Python | Explanation |
| ---: | --- | --- |
| 1 | `"""Price one additional inspection per store using only the saved CSV."""` | A docstring summarizes what we want to calculate. |
| 3 | `import csv` | Load Python's built-in CSV reader. |
| 4 | `from pathlib import Path` | Use Path to build a file path safely. |
| 6 | `path = Path(__file__).resolve().parents[1] / "reports" / "phase9" / "capacity.csv"` | Find the project root from the script and locate the published table. |
| 7 | `with path.open() as file:` | Open the file for reading. The with block closes it automatically. |
| 8 | `rows = {int(r["cap"]): r for r in csv.DictReader(file)` | Read each CSV row as a dictionary. Convert the limit from text to an integer so rows[5] works. |
| 9 | `if r["period"] == "holdout" and r["policy"] == "lightgbm"}` | Keep only LightGBM on the later week. This prevents different policies overwriting each other. |
| 11 | `extra_checks = int(rows[5]["checks"]) - int(rows[4]["checks"])` | Subtract the four-check workload from the five-check workload. |
| 12 | `extra_hits = int(rows[5]["hits"]) - int(rows[4]["hits"])` | Do the same for observed hits. |
| 13 | `labor = extra_checks * 5` | Apply ₹5 to every extra check. |
| 14 | `benefit = extra_hits * 0.20 * 60` | Apply a hypothetical 20% success probability and ₹60 contribution to the extra hits. |
| 15 | `print(f"Additional checks: {extra_checks:,} \| Additional hits: {extra_hits:,}")` | Use a formatted string with thousands separators. |
| 16 | `print(f"Modeled change: INR {benefit - labor:,.0f}")` | Subtract labor and display whole rupees. |
| 17 | `print(f"Break-even success rate: {labor / (extra_hits * 60):.2%}")` | Divide cost by the value at 100% success. The percentage formatter multiplies by 100. |

## 3. Read the main Python code

Open [budget.py](../scripts/budget.py) beside this guide. Each table follows the actual source lines. Blank lines are omitted.

### Count every budget in one pass

Consider two stores. Store A has ranks 1, 2 and 3. Store B has only rank 1. The actual events are at A's first and third positions. A Boolean array stores each true or false answer.

```text
ranks                   [1, 2, 3, 1]
events                  [True, False, True, False]
ranks[events]           [1, 3]

cap or rank              0  1  2  3
checks at rank           0  2  1  1
hits at rank             0  1  0  1
cumulative checks        0  2  3  4
cumulative hits          0  1  1  2
```

At a limit of two we get three checks because store B has a single product. The cumulative sum adds everything up to a position. Ranks already restart in every store on every date.

| Line | Python | Explanation |
| ---: | --- | --- |
| 1 | `"""Replay store-level inspection caps and price explicit intervention scenarios."""` | Document the purpose of the module. |
| 3 | `import csv` | Read the earlier results and write summary files. |
| 4 | `import json` | Encode the small public dataset for the browser. |
| 5 | `from pathlib import Path` | Handle paths independently of the terminal folder. |
| 7 | `import numpy as np` | Use NumPy for array operations. |
| 9 | `ROOT = Path(__file__).resolve().parents[1]` | Move up from scripts to the repository root. |
| 10 | `OUT = ROOT / "reports" / "phase9"` | Choose where Phase 9 reports go. |
| 11 | `CAPS = range(11)` | Python excludes the end of a range, giving 0 through 10. |
| 12 | `POLICIES = ("lightgbm", "history")` | Define two alternative ranking methods. |
| 15 | `def curve(ranks, events):` | Receive one rank and one actual outcome per candidate. |
| 16 | `"""Count each position once, then add positions up to each cap."""` | Describe the calculation. |
| 17 | `positions = np.minimum(ranks, len(CAPS))` | Put every rank above 10 in a single overflow bin numbered 11. This avoids counting rank 11 as rank 10. |
| 18 | `counts = np.bincount(positions, minlength=len(CAPS))[:len(CAPS)]` | Count how often each rank occurs. Keep bins 0 to 10 and discard the overflow. minlength preserves empty bins. |
| 19 | `hits = np.bincount(positions[events], minlength=len(CAPS))[:len(CAPS)]` | Filter the positions with the Boolean event mask and count only true events. |
| 20 | `return np.column_stack((counts.cumsum(), hits.cumsum()))` | Compute running totals. Each output row now contains checks and hits for one cap. |

### Optimize without looking ahead

For k checks per store at most, write H(k) for total hits and C(k) for total checks. Let p be intervention success, m the contribution per success and c the cost per check.

```text
Net(k) = H(k) × p × m − C(k) × c
```

In the script, success is entered as 20 rather than 0.20. One rupee equals 100 paise. Multiplying the formula by 100 makes every term an integer for the supported whole-number assumptions. That avoids close floating-point comparisons when ranking budgets.

| Line | Python | Explanation |
| ---: | --- | --- |
| 23 | `def net(checks, hits, success_pct, margin=60, cost=5):` | Accept totals and whole-number assumptions. The default margin and cost are in rupees. |
| 24 | `"""Expected contribution less labor, in paise, using whole rupee inputs."""` | State that the result is in paise. |
| 25 | `return hits * success_pct * margin - 100 * checks * cost` | For 10 checks, 4 hits and 20% success, 4 × 20 × 60 − 100 × 10 × 5 = −200 paise, or −₹2. |
| 28 | `def choose(rows, success_pct, margin=60, cost=5):` | Start the optimizer. |
| 29 | `"""Select on development only, preferring the smaller cap on a tie."""` | Explain the tie rule. |
| 30 | `pool = [r for r in rows if r["period"] == "development"]` | Filter to development before comparing values. Later outcomes cannot choose the budget. |
| 31 | `return max(pool, key=lambda r: (` | Ask max to compare each row using a pair of values. A lambda is a short function. |
| 32 | `net(r["checks"], r["hits"], success_pct, margin, cost), -r["cap"]` | Compare modeled net first. If tied, the larger negative cap corresponds to the smaller workload. |
| 33 | `))["cap"]` | Return the winning limit from that row. |

**Why include zero?** If every inspection policy loses money under the assumptions, the objective can select no discretionary checks. Mandatory inspections would need a minimum limit. The recommendation only covers this proposed program.

### Recreate earlier weeks and reuse the later predictions

| Line | Python | Explanation |
| ---: | --- | --- |
| 36 | `def development():` | Start a generator that produces batches of evidence. |
| 37 | `from backtest import START` | Reuse the Phase 8 calendar origin. |
| 38 | `from fetch_train import TRAIN, verify` | Load the path and file verifier. |
| 39 | `from stockout import fit, predict_day, rank, read_days` | Import the original model code to keep the experiment consistent. |
| 41 | `verify(TRAIN)` | Check the training file against the expected hash. |
| 42 | `data = read_days(TRAIN, START, 90)` | Read 90 consecutive dates and verify the same product-store order. |
| 43 | `for start in (69, 76, 83):` | Start on June 5, 12 and 19. |
| 44 | `print("Replaying development week at day", start, flush=True)` | Display progress while the models fit. |
| 45 | `models = fit(data, start)` | Fit using earlier dates only, once for the whole week. |
| 46 | `for day in range(start, start + 7):` | Score seven daily decisions. |
| 47 | `rows, scores = predict_day(data, day, models)` | Get the eligible indices and scores before examining the current afternoon. |
| 48 | `stores = data["store_id"][day, rows]` | Retrieve store IDs for the eligible products. |
| 49 | `products = data["product_id"][day, rows]` | Retrieve product IDs for consistent tie breaking. |
| 50 | `ranks = {p: rank(stores, products, scores[p]) for p in POLICIES}` | Compute a separate rank per store and method. |
| 51 | `yield ranks, data["event"][day, rows]` | Yield ranks and actual outcomes for the caller to count, then resume on the next date. |
| 54 | `def holdout():` | Start loading the later week, June 26 through July 2. |
| 55 | `import duckdb` | Use DuckDB to read local Parquet data. |
| 56 | `from audit_backtest import verify` | Import the Phase 8 audit that checks labels, keys and rankings. |
| 57 | `from fetch_eval import EVAL, check_file` | Import the evaluation file and its verification routine. |
| 59 | `check_file(EVAL)` | Check the source file. |
| 60 | `with duckdb.connect() as db:` | Open an in-memory database. |
| 61 | `verify(db)` | Reconcile raw hours with all candidate predictions and register the predictions view. |
| 62 | `data = db.sql("SELECT event, lightgbm_rank, history_rank FROM predictions").fetchnumpy()` | Fetch only the three needed columns as NumPy arrays. |
| 63 | `yield {p: data[p + "_rank"] for p in POLICIES}, data["event"]` | Return the same batch format as development. No later-week model refitting occurs here. |

### Pool counts and verify Phase 8

| Line | Python | Explanation |
| ---: | --- | --- |
| 66 | `def replay(period, batches):` | Accept a label for the period and a sequence of batches. |
| 67 | `totals = {p: np.zeros((len(CAPS), 2), dtype=np.int64) for p in POLICIES}` | For each policy, build an 11-row, two-column integer array initially full of zeros. |
| 68 | `events = 0` | Initialize a count of all actual events for recall. |
| 69 | `for ranks, labels in batches:` | Take each batch of rankings and answers. |
| 70 | `events += int(labels.sum())` | Summing Boolean labels counts all the true values, including unchecked items. |
| 71 | `for policy in POLICIES:` | Visit each method. |
| 72 | `totals[policy] += curve(ranks[policy], labels)` | Add the current cumulative counts to the running table. |
| 73 | `if not np.array_equal(totals["history"][:, 0], totals["lightgbm"][:, 0]):` | Column zero contains check counts. The workload must match across methods for every limit. |
| 74 | `raise ValueError("Check budgets disagree")` | Stop if policies used unequal resources. |
| 75 | `with (ROOT / "reports" / "phase8" / f"{period}.csv").open() as file:` | Open the Phase 8 summary for the relevant period. |
| 76 | `expected = {r["policy"]: r for r in csv.DictReader(file)` | Index the earlier results by policy name. |
| 77 | `if r["period"] in ("pooled", "holdout")}` | Keep the pooled development summary or later week. |
| 78 | `for policy, values in totals.items():` | Loop through each completed array. |
| 79 | `old = expected[policy]` | Retrieve the matching Phase 8 row. |
| 80 | `if (*values[5], events) != tuple(int(old[k]) for k in ("checks", "hits", "events")):` | Unpack the fifth-limit row and add total events. Compare the three numbers with the earlier CSV. |
| 81 | `raise ValueError(f"Five-check result changed for {period} {policy}")` | Reject any change in the original benchmark. |
| 82 | `for cap, (checks, hits) in enumerate(values):` | Turn the row number into a cap and unpack the two counts. |
| 83 | `yield dict(period=period, policy=policy, cap=cap, checks=int(checks),` | Yield a record per cap. Convert NumPy integers for JSON export. |
| 84 | `hits=int(hits), events=events)` | Retain the total possible events to calculate recall. |

Pool counts before dividing. For instance, one hit in one check and zero hits in nine checks give 1/10 = 10% across all checks. Averaging 100% and 0% would give the small store the same weight as the large store.

### Run scenarios and quantify the trade-off

| Line | Python | Explanation |
| ---: | --- | --- |
| 87 | `def scenarios(records):` | Accept the pooled counts. |
| 88 | `for policy in POLICIES:` | Keep the two ranking policies separate. |
| 89 | `rows = [r for r in records if r["policy"] == policy]` | Restrict rows to one policy across both periods. |
| 90 | `later = {r["cap"]: r for r in rows if r["period"] == "holdout"}` | Look up later results directly by cap. |
| 91 | `for success in (10, 20, 30):` | Run a low, middle and higher success assumption. |
| 92 | `cap = choose(rows, success)` | Choose using the earlier dates, once for each policy and success assumption. |
| 93 | `for k, row in later.items():` | Report every later-week cap so anyone can compare outcomes. |
| 94 | `extra_checks = row["checks"] - later[5]["checks"]` | Measure checks relative to the original five-check policy. |
| 95 | `extra_hits = row["hits"] - later[5]["hits"]` | Measure hits relative to the same comparison. |
| 96 | `added = row["checks"] - later[max(k - 1, 0)]["checks"]` | Subtract the previous limit for a one-position comparison. Cap zero compares with itself. |
| 97 | `found = row["hits"] - later[max(k - 1, 0)]["hits"]` | Do the same for hits, isolating the additional position. |
| 98 | `yield dict(policy=policy, success_pct=success, cap=k, selected=k == cap,` | Mark whether this limit was chosen on development. |
| 99 | `hours=round(row["checks"] * 2 / 60, 2),` | Multiply actual checks by two minutes and divide by 60. |
| 100 | `net_inr=net(row["checks"], row["hits"], success) // 100,` | Convert paise to whole rupees. The three published scenarios give exact whole amounts. |
| 101 | `checks_vs_5=extra_checks, hits_vs_5=extra_hits,` | Keep the difference from five checks. |
| 102 | `net_vs_5_inr=net(extra_checks, extra_hits, success) // 100,` | Value the difference using the same assumptions. Linearity makes this equivalent to subtracting the two net totals. |
| 103 | `marginal_checks=added, marginal_hits=found,` | Save marginal quantities separately from differences against the baseline. |
| 104 | `marginal_break_even_pct=round(100 * added * 5 / (found * 60), 2)` | Calculate the intervention success required for the last added position to cover its labor. |
| 105 | `if found else None)` | If no hits were added, the threshold is undefined. Leave it blank. |

If you change the published Python scenarios to percentages that yield fractional rupees, retain paise or use true division by 100 in lines 100 and 102. The browser already keeps fractional rupees.

### Export the evidence

| Line | Python | Explanation |
| ---: | --- | --- |
| 108 | `def save(name, rows):` | Define a repeatable CSV writer. |
| 109 | `with (OUT / name).open("w", newline="", encoding="utf-8") as file:` | Open the target file with UTF-8 encoding. |
| 110 | `writer = csv.DictWriter(file, fieldnames=rows[0], lineterminator="\n")` | Take column names from the first record and set consistent line endings. |
| 111 | `writer.writeheader()` | Write the column names. |
| 112 | `writer.writerows(rows)` | Write every dictionary as a row. |
| 115 | `def main():` | Start the workflow. |
| 116 | `records = list(replay("development", development()))` | Collect the three development weeks. |
| 117 | `records.extend(replay("holdout", holdout()))` | Append results from the seven later dates. |
| 118 | `priced = list(scenarios(records))` | Calculate 2 strategies × 3 assumptions × 11 caps = 66 scenarios. |
| 119 | `OUT.mkdir(parents=True, exist_ok=True)` | Create the report directory if needed. |
| 120 | `save("capacity.csv", records)` | Write the observed counts separately from monetary assumptions. |
| 121 | `save("scenarios.csv", priced)` | Write the scenario results. |
| 122 | `demo = ROOT / "demo"` | Locate the static browser application. |
| 123 | `demo.mkdir(exist_ok=True)` | Create its directory if necessary. |
| 124 | `payload = json.dumps(records, indent=2)` | Convert the 44 aggregate rows into readable JSON. |
| 125 | `(demo / "capacity.js").write_text(f"const capacity = {payload};\n", encoding="utf-8")` | Make the counts available as a local JavaScript constant. No database login or raw candidate records go to the browser. |
| 126 | `for row in priced:` | Loop through the results. |
| 127 | `if row["selected"]:` | Keep only the chosen budget for each strategy and assumption for printing. |
| 128 | `print(row)` | Print six decisions to the terminal. |
| 131 | `if __name__ == "__main__":` | Guard against starting a long replay when a test imports this module. |
| 132 | `main()` | Launch the main workflow for a direct script invocation. |

## 4. Read the results honestly

At 20% success, ₹60 contribution and ₹5 labor, these are the totals for LightGBM. Compare limits **within** each period. The earlier period spans three weeks and the later one spans a single week.

| Limit | Earlier modeled net | Later modeled net |
| ---: | ---: | ---: |
| 3 | ₹82,531 | ₹15,989 |
| 4 | **₹88,509** | ₹15,360 |
| 5 | ₹87,180 | ₹13,334 |

Four beat the other ten choices on the earlier dates. Three would have gained another ₹629 on the later week. Reporting three as the policy we selected beforehand would give us the benefit of hindsight. The seven later days were already studied in Phase 8. This replay is exploratory and the financial assumptions have never been tested in stores.

One more distinction matters. At a budget of four, LightGBM covers 18.53% of actual events. If leadership requires at least 20% coverage, that budget fails the target in the later week. A service constraint would change the optimization problem. Choose and validate such a rule on new data before making operational claims.

## 5. Reproduce and demonstrate

[Run Phase 8 first](stockout-modeling.md#5-reproduce-the-study) if the original Parquet files and saved predictions are missing. With those files available, run these from the project root.

```powershell
python scripts/budget_example.py
.\.venv\Scripts\python.exe scripts/budget.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The [PostgreSQL query](../sql/postgres/12_inspection_budget.sql) requires the Phase 8 warehouse load. It recomputes ranks from raw scores using a window per store and date. A cross join with 0 through 10 tests all caps. Filtered counts give checks and hits under each strategy. Compare all eleven rows against the holdout part of [capacity.csv](../reports/phase9/capacity.csv).

The [tests](../tests/test_budget.py) cover short lists, excluded ranks, losses on misses, zero checks, ties, future outcomes and published scenarios. The [browser](../demo/app.js) reads the same aggregated counts. Open `demo/index.html` locally or use the [public simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/). Changing a slider recalculates the scenario in your browser. It does not train a new model.

**One-minute demonstration**

1. Reset the simulator. Read off 14,187 hits in 31,382 checks.
2. Select 28-day history. The hit count falls to 10,760 for identical effort.
3. Reset and click **Use 4**. Show the smaller workload, 2,442 fewer hits and ₹2,026 higher modeled net.
4. Click five, then change success to 25%. Compare it against four. Explain the 21.38% break-even rate.
5. Change success to 10%. Show why the optimizer can choose zero. Open the table and download the scenario.

## Interview practice

**Why use enumeration instead of an optimization library?** There are eleven feasible limits. Comparing them all gives the exact best choice within this set and makes the decision easy to audit. Location-specific staffing with shared resources would be a different problem.

**Does 45.21% precision mean we prevented 45.21% of stockouts?** It means 45.21% of picks later ran out. A successful intervention also needs timely action, enough back stock and genuine demand. We did not observe those actions.

**Why can a smaller list be worth more?** We pay for every check. The marginal chance of a hit can fall as we move down the ranking. Once expected contribution falls below labor, one more position can reduce net value even if it finds additional events.

**How would you test this in real stores?** Block comparable stores by size and prior stockout rate, then randomly assign four or five checks for multiple weeks. Track completed checks, actual labor time, flagged hours for all eligible products, incremental contribution, spoilage and service levels. Compare by assigned group, including stores that missed checks. A successful action can remove the event from the data, so a lower observed hit rate alone cannot establish improvement.

**What are the main limitations?** Short time horizon, overlapping stores, constant cost and contribution, unknown intervention success, no explicit inventory or supplier data, no substitution between products, and no feedback from one day's actions into later stock. Treat the analysis as a way to select a pilot.
