# Phase 10 | Defending the StockSight Power BI report

[Download the PBIX](https://raw.githubusercontent.com/Abhijeet01khot/retail-stockout-risk-inventory-analytics/main/powerbi/StockSight-Executive.pbix) · [See all 24 measures](../reports/phase10/measures.md) · [Try the browser simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/)

## Open the report

Download the PBIX and open it in Power BI Desktop. All five tables are embedded. You can explore all four tabs without database credentials, a gateway or a live Power BI account. The static snapshot covers 2024. Clicking a visual recalculates measures over this snapshot. It does not retrieve new store data.

Start on **Executive review**. Select a bar, read the cards, then select that bar again to clear the filter. In Desktop, click the bar itself, not the chart border. Hover for details. The 18 cities can be scrolled. Dates on the charts use month/day. City IDs and category IDs are anonymized. Never present them as real city names.

| Tab | Decision | What to demonstrate |
| --- | --- | --- |
| Executive review | Should we pilot the noon list? | Compare the two daily precision lines and select a city. |
| Shelf availability | When should staff intervene? | Select a category and see whether its peak differs from 17:00. |
| Hidden demand | How reliable is the estimate? | Select a forecast method and compare its error and modeled gap. |
| Inspection budget | How far down the list should staff go? | Click the fourth blue bar and compare hours and contribution against five checks. |

## 1. Start from the data

A table's **grain** is what one row represents. Ask this before writing a single measure. Adding numbers is safe only when the rows represent quantities that belong together.

| Table | Rows | Each row represents |
| --- | ---: | --- |
| [Noon](../reports/phase10/Noon.csv) | 126 | One anonymous city and one evaluation date, June 26 to July 2 |
| [Shelves](../reports/phase10/Shelves.csv) | 160 | One hour and one of ten category groups, March 28 to June 25 |
| [Demand](../reports/phase10/Demand.csv) | 42 | One June 12 to 25 test date and forecasting method |
| [Budget](../reports/phase10/Budget.csv) | 11 | One alternative weekly result for a daily limit from zero to ten |
| Intervention | 3 | One hypothetical success percentage, 10, 20 or 30 |

The model uses four independent summary tables and a disconnected scenario table. No relationships are needed for these particular visuals. A join on a short date label could drop days or multiply totals because one dataset has many cities per date and another has three models. The budget rows describe overlapping alternatives. Adding checks across those rows would count many inspections repeatedly.

The original PostgreSQL warehouse remains the detailed analytical system. [The extraction script](../scripts/report_inputs.py) uses DuckDB to produce the small reporting tables from the same data and saved predictions.

- **Noon** joins on store, product and date. The selected ranks are already calculated within each store and date before aggregation to city. Filtering a city never gives one store another store's budget.
- **Shelves** expands hourly lists and keeps the nine largest categories by product-days. The other 23 form one combined group. The first hour has no previous hour inside the reporting window.
- **Demand** keeps the all-hours segment and the test split. A partial-day segment and a sparse-history segment may overlap. Adding those segments together could double count.
- **Budget** puts LightGBM and history in separate columns for each limit. Both use the same inspection workload.

### How the data gets into Power BI

[The project builder](../scripts/build_powerbi.py) turns each table into a typed Power Query M expression in the [model](../powerbi/StockSight.SemanticModel/model.bim). Here is a two-row illustration.

```powerquery
let
    Source = #table({"DailyLimit", "Inspections"}, {{"4", "25116"}, {"5", "31382"}}),
    Typed = Table.TransformColumnTypes(Source,
        {{"DailyLimit", Int64.Type}, {"Inspections", Int64.Type}}, "en-US")
in
    Typed
```

1. `let` starts a sequence of named steps.
2. `#table` creates rows from local values. The first list contains column names.
3. `Table.TransformColumnTypes` changes text digits into numbers. `Int64.Type` means a whole number. The locale fixes how decimal points are read.
4. `in Typed` returns the final table.

Power Query prepares the rows during refresh. DAX calculates the values you see when you filter those rows. The imported PBIX has no connection to your private machine. Refreshing it reloads the embedded snapshot. Regenerate the project to change the source data.

## 2. Executive review | Measure the value of prioritization

A DAX **measure** is a formula evaluated under the current selection. A calculated column normally stores a value for each row. A measure is the better fit for ratios whose denominator changes with a selection.

In Desktop, choose the Noon table, then **New measure** to practice. Use a different name, such as Practice precision, to avoid replacing an existing measure.

```dax
Total checks = SUM(Noon[Checks])
Stockouts found = SUM(Noon[ModelHits])
Extra hits = [Stockouts found] - SUM(Noon[HistoryHits])
Model precision = DIVIDE([Stockouts found], [Total checks])
Event recall = DIVIDE([Stockouts found], SUM(Noon[Events]))
```

These are five separate measures. Define them one at a time.

- `Noon[Checks]` refers to a column. `SUM` adds the visible rows.
- `[Stockouts found]` refers to another measure. Referencing it avoids rewriting the same total.
- Subtract 10,760 history hits from 14,187 model hits to obtain **3,427 additional hits**.
- Precision uses 31,382 checks as the denominator, giving **45.21%**.
- Recall uses all 63,376 eligible events, giving **22.39%**. A check can find an upcoming event without preventing it.

**Filter context** is the set of rows a calculation can see. The point for June 26 sees just that date. Its model precision is 1,981 / 4,485 = 44.17%. The full week uses the sum of all hits divided by all checks. Averaging percentages would give every city the same weight despite unequal workloads.

**Try it.** Select City 0. A larger count of additional hits can reflect a larger city. Check its hit rate as well as the volume before calling it the best-performing city.

## 3. Shelf availability | Distinguish new problems from accumulated ones

```dax
Availability =
DIVIDE([Product hours] - [Hours flagged], [Product hours])

New stockout rate =
DIVIDE(SUM(Shelves[NewFlags]), SUM(Shelves[AtRisk]))
```

There are 72,000,000 observed product-hours and 14,311,536 flags. Availability is 80.12%. A product flagged out for four consecutive hours contributes four flagged hours. A switch from available to unavailable counts only once.

At 17:00, 248,675 of 3,420,569 previously available observations switched to out of stock, giving 7.27%. The absolute flagged share peaks later at 21:00. For timing intervention, the transition rate is the more relevant quantity.

```dax
Peak hour =
VAR HourRates = ADDCOLUMNS(VALUES(Shelves[HourLabel]), "@rate", [New stockout rate])
VAR Peak = TOPN(1, FILTER(HourRates, NOT ISBLANK([@rate])), [@rate], DESC, Shelves[HourLabel], ASC)
RETURN COALESCE(MAXX(Peak, Shelves[HourLabel]), "N/A")
```

1. `VALUES` lists the visible hours. `ADDCOLUMNS` evaluates the rate for each.
2. `VAR` names an intermediate result. Nothing is written to the underlying table.
3. `FILTER` excludes undefined rates. At 06:00 there is no prior comparison in this reporting window. Blank is different from zero.
4. `TOPN` places the highest rate first. A tie goes to the earlier hour.
5. `MAXX` retrieves the winning label. `COALESCE` supplies N/A if no valid hour remains.

The 17:00 peak is a reason to test an earlier inspection. It cannot establish the ideal replenishment time without lead-time data.

## 4. Hidden demand | Choose a forecast and explain its error

The weekday blend won validation. During the later test dates, LightGBM had lower store-day error. The original selection remains the default because the test dates should not determine the original choice.

```dax
Chosen method = SELECTEDVALUE(Demand[Method], "Weekday blend")
Store day WAPE = DIVIDE(SUM(Demand[AbsoluteError]), SUM(Demand[Actual]))
Test WAPE =
VAR MethodName = [Chosen method]
RETURN CALCULATE([Store day WAPE], Demand[Method] = MethodName)
```

`SELECTEDVALUE` returns a single selected method. If there is no single method, it uses the weekday blend. `CALCULATE` evaluates the error with that method in the filter context while keeping date filters. The comparison chart gives each method its own context. The cards use the selected method.

WAPE is weighted absolute percentage error. The Phase 7 calculation first combines predictions within each store-day, then takes the absolute error. The report reconstructs each day's error numerator from the published daily WAPE and actual volume. The CSV percentages were rounded, so tiny rounding differences are possible. Totals are checked against Phase 7.

For the weekday blend, store-day WAPE is **18.71%** across 1,383,679 masked hours. LightGBM had 15.68% on this later test, and the recorded mean had 35.19%. A second calculation uses real stockout flags. Estimated volume minus recorded volume gives a modeled gap of **114,517.32 normalized units**. These are separate samples. Never multiply the gap by an assumed retail price or use it as observed lost revenue.

## 5. Inspection budget | Evaluate the decision

```dax
Check limit = SELECTEDVALUE(Budget[DailyLimit], 5)
Success rate = DIVIDE(SELECTEDVALUE(Intervention[SuccessPct], 20), 100)
Identified events =
VAR K = [Check limit]
RETURN CALCULATE(SUM(Budget[ModelHits]), Budget[DailyLimit] = K)

Model net =
[Identified events] * [Success rate] * 60 - [Planned checks] * 5
```

A scenario table is disconnected because its values are inputs to a formula. Selecting 30 changes the assumed intervention probability to 0.30. It should not remove any historical candidate records.

The two defaults are five checks and 20% success. When multiple limits are selected, the card returns to five. The bars represent separate scenarios. The model cards always describe LightGBM, including when the comparison strategy appears alongside it.

| Limit | Hits | Checks | Hours at two minutes each | Modeled net at 20% |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 11,745 | 25,116 | 837.2 | ₹15,360 |
| 5 | 14,187 | 31,382 | 1,046.1 | ₹13,334 |

The fifth position adds 2,442 hits and 6,266 checks. The added labor costs ₹31,330 against ₹29,304 expected contribution. Under these assumptions, four checks leave ₹2,026 more modeled net. The break-even probability is 31,330 / (2,442 × 60) = **21.38%**. Time released is not automatically payroll savings.

Three checks performed best in hindsight on the later week. Four checks won on earlier development dates. Keep that distinction when explaining why the proposed pilot compares four and five. The [simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/) also allows variable costs and contribution, which the Power BI page holds fixed.

## 6. Rebuild and verify

The [PBIX](https://raw.githubusercontent.com/Abhijeet01khot/retail-stockout-risk-inventory-analytics/main/powerbi/StockSight-Executive.pbix) is the ready-to-open file. The [PBIP](../powerbi/StockSight.pbip) needs both adjacent folders. Clone the repository to edit the project. The enhanced report format may require a preview option on older Desktop versions. The single PBIX avoids this dependency.

Run from the repository root in the existing project environment.

```powershell
.\.venv\Scripts\python.exe scripts/build_powerbi.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

This regenerates the editable source using committed summaries. If you want to reconstruct the summaries from the original data, first reproduce [Phase 8](stockout-modeling.md#5-reproduce-the-study) and [Phase 9](inspection-budget.md), then run `scripts/report_inputs.py` before the builder. The builder overwrites the generated definitions. Preserve any manual changes in a separate copy.

For the July 2025 Desktop build, run `python scripts/desktop_copy.py` after the builder and open `tmp/powerbi/final/StockSight Executive.pbip`. Select **Refresh now** in Desktop, check the four pages, and use **Save As** with Power BI file (*.pbix). The Python scripts do not create a binary PBIX. The checked-in PBIX was exported in Desktop.

The [report tests](../tests/test_powerbi.py) verify 7 daily reconciliations, 16 hourly denominators, three model results, 66 financial scenarios, field bindings and canvas boundaries. Desktop verification is separate. The four-check selection in Desktop produced 11,745 hits, 837.2 hours and ₹15,360.

## Interview rehearsal

**Explain the report in 30 seconds.** I tested how a grocery team could prioritize limited shelf inspections. Across 898 stores, the model identified 3,427 more stockouts than a history rule at equal workload. I then compared the labor and contribution assumptions for different budgets. I would pilot four and five checks and track actual availability, replenishment, labor and waste before recommending a rollout.

**Why is the historical simulation separate from realized impact?** A hit tells us what happened without this proposed intervention. A trial would tell us whether a staff member could prevent it. We have no observed treatment assignment or prevented-loss data.

**What would you change in production?** Use a scheduled warehouse refresh with a full calendar, stable product and store keys, and a fact table of inspection actions. Keep separate facts for store-day decisions and hourly stock status. Validate daily counts and record forecast versions before making staffing recommendations.

Data adapted from [Dingdong FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
