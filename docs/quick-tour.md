# Is a fifth shelf check worth it?

**A 90-second tour** · [Open the simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/) · [Download the one-page summary](../output/pdf/StockSight-Case-Study.pdf)

At noon, a grocery manager can ask staff to check a few products. Which ones are likely to run out before 6 pm? Does the fifth check justify the extra time?

## 0–30 seconds · Compare two lists

Press **Reset**. Leave the daily limit at five and switch between **LightGBM** and **28-day history**.

| Ranking | Simulated checks | Stockouts identified | Hits per 100 checks |
| --- | ---: | ---: | ---: |
| 28-day history | 31,382 | 10,760 | 34.29 |
| LightGBM | 31,382 | 14,187 | 45.21 |

Both lists use the same store-days across 898 stores from June 26 to July 2, 2024. A hit means a product available in the hour before noon had at least one stockout flag in the next six hours. The model identified **3,427 more events** at the same workload. The data cannot tell us how many staff could prevent.

## 30–60 seconds · Price the fifth slot

Press **Reset**, then select **4** on the chart. Compare the four- and five-check rows. Moving from four to five would add 6,266 checks, about 209 staff hours at two minutes each, and 2,442 opportunities to intervene.

At ₹5 per check, extra labor costs ₹31,330. If staff prevent 20% of the additional events and each prevention contributes ₹60, the expected benefit is ₹29,304. That leaves the fifth slot **₹2,026 short** for this week.

## 60–90 seconds · Change one assumption

Keep four selected. Move **Successful interventions** to **25%**. Four now falls **₹5,300 below five**. The crossover occurs at ₹31,330 ÷ (2,442 × ₹60), or **21.38%**. The costs, contribution and success rates are illustrative.

**Recommendation** — Pilot four versus five in comparable stores. Randomize stores, track stockout duration, labor and spoilage, and set an availability target before the trial. Four was chosen on earlier weeks at 20% success. Three earned the highest modeled net on the later week, a useful warning about relying on one week.

## Check the evidence

- [See one store's eight candidates](../reports/phase8/store86.csv). On June 26, product 44 ranked fourth in store 86. It was the only eligible product there that later ran out.
- [Read the ranking rules](noon-protocol.md) and [inspect the PostgreSQL counts](../sql/postgres/11_noon_backtest.sql). Compare [all four deterministic strategies](../reports/phase8/README.md) on identical dates.
- [Trace the budget calculation](../reports/phase9/README.md) or [download the counts](../reports/phase9/capacity.csv). Use the holdout rows to reproduce the simulator.
- [Open the Power BI guide](power-bi.md) to explore hourly availability, hidden demand and the inspection budget offline.
