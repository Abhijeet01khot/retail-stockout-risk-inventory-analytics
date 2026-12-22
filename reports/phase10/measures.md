# StockSight DAX reference

[Return to the walkthrough](../../docs/power-bi.md). Each block below is an individual measure. Percentage and currency display formats are stored in the model.

## Noon

### Total checks

```dax
Total checks =
SUM(Noon[Checks])
```

### Stockouts found

```dax
Stockouts found =
SUM(Noon[ModelHits])
```

### Extra hits

```dax
Extra hits =
[Stockouts found] - SUM(Noon[HistoryHits])
```

### Model precision

```dax
Model precision =
DIVIDE([Stockouts found], [Total checks])
```

### History precision

```dax
History precision =
DIVIDE(SUM(Noon[HistoryHits]), [Total checks])
```

### Event recall

```dax
Event recall =
DIVIDE([Stockouts found], SUM(Noon[Events]))
```

## Shelves

### Product hours

```dax
Product hours =
SUM(Shelves[Observations])
```

### Hours flagged

```dax
Hours flagged =
SUM(Shelves[Flagged])
```

### Availability

```dax
Availability =
DIVIDE([Product hours] - [Hours flagged], [Product hours])
```

### New stockout rate

```dax
New stockout rate =
DIVIDE(SUM(Shelves[NewFlags]), SUM(Shelves[AtRisk]))
```

### Flagged share

```dax
Flagged share =
DIVIDE([Hours flagged], [Product hours])
```

### Peak hour

```dax
Peak hour =
VAR HourRates = ADDCOLUMNS(VALUES(Shelves[HourLabel]), "@rate", [New stockout rate])
VAR Peak = TOPN(1, FILTER(HourRates, NOT ISBLANK([@rate])), [@rate], DESC, Shelves[HourLabel], ASC)
RETURN COALESCE(MAXX(Peak, Shelves[HourLabel]), "N/A")
```

## Demand

### Chosen method

```dax
Chosen method =
SELECTEDVALUE(Demand[Method], "Weekday blend")
```

### Store day WAPE

```dax
Store day WAPE =
DIVIDE(SUM(Demand[AbsoluteError]), SUM(Demand[Actual]))
```

### Test WAPE

```dax
Test WAPE =
VAR MethodName = [Chosen method]
RETURN CALCULATE([Store day WAPE], Demand[Method] = MethodName)
```

### Estimated gap

```dax
Estimated gap =
VAR MethodName = [Chosen method]
RETURN CALCULATE(SUM(Demand[Estimated]) - SUM(Demand[Observed]), Demand[Method] = MethodName)
```

### Hours masked

```dax
Hours masked =
CALCULATE(SUM(Demand[MaskedHours]), REMOVEFILTERS(Demand[Method]), Demand[Method] = "Weekday blend")
```

## Budget

### Check limit

```dax
Check limit =
SELECTEDVALUE(Budget[DailyLimit], 5)
```

### Planned checks

```dax
Planned checks =
VAR K = [Check limit]
RETURN CALCULATE(SUM(Budget[Inspections]), Budget[DailyLimit] = K)
```

### Identified events

```dax
Identified events =
VAR K = [Check limit]
RETURN CALCULATE(SUM(Budget[ModelHits]), Budget[DailyLimit] = K)
```

### Labor hours

```dax
Labor hours =
DIVIDE([Planned checks], 30)
```

### Model net

```dax
Model net =
[Identified events] * [Success rate] * 60 - [Planned checks] * 5
```

### History net

```dax
History net =
VAR K = [Check limit]
VAR Hits = CALCULATE(SUM(Budget[HistoryHits]), Budget[DailyLimit] = K)
RETURN Hits * [Success rate] * 60 - [Planned checks] * 5
```

## Intervention

### Success rate

```dax
Success rate =
DIVIDE(SELECTEDVALUE(Intervention[SuccessPct], 20), 100)
```
