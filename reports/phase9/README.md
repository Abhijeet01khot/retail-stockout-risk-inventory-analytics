# Is a fifth inventory check worth the time?

[Try the simulator](https://abhijeet01khot.github.io/retail-stockout-risk-inventory-analytics/) · [Read the Python walkthrough](../../docs/inspection-budget.md) · [Review the protocol](../../docs/budget-protocol.md)

**Pilot four checks against five.** Under the illustrative assumptions, a fifth position needs a 21.38% intervention success rate to cover labor in the later week. Cutting the list would lose 2,442 opportunities to act. Establish a minimum availability target before deciding whether that trade is acceptable.

## One week across 898 stores

We replayed the [Phase 8 rankings](../phase8/README.md) for June 26 to July 2, 2024. There were 63,376 eligible stockout events. One hit means a selected product later ran out at least once during the six-hour window. The check limit applies separately to each store each day.

| LightGBM limit | Checks | Hits | Precision | Recall | Hours at 2 min | Modeled net |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | N/A | 0% | 0 | ₹0 |
| 3 | 18,839 | 9,182 | 48.74% | 14.49% | 627.97 | ₹15,989 |
| **4** | **25,116** | **11,745** | **46.76%** | **18.53%** | **837.20** | **₹15,360** |
| 5 | 31,382 | 14,187 | 45.21% | 22.39% | 1,046.07 | ₹13,334 |
| 7 | 43,877 | 18,399 | 41.93% | 29.03% | 1,462.57 | ₹1,403 |
| 10 | 62,444 | 23,928 | 38.32% | 37.76% | 2,081.47 | −₹25,084 |

The first five columns come from the replay. Staff time and rupee amounts are hypothetical. We assume two minutes per check at ₹150 an hour, a 20% chance of successful action on a true hit and ₹60 contribution per success after replenishment costs. Every check costs ₹5. The data contain normalized quantities and no intervention outcomes.

**Four versus five.** Four checks remove 6,266 inspections and 208.87 modeled staff hours. The ₹31,330 reduction in labor exceeds the ₹29,304 expected contribution forgone by ₹2,026. Released time may be redeployed rather than converted into payroll savings.

**Ten versus five.** Ten checks identify 9,741 more events and require 31,062 more inspections. Coverage rises by 15.37 percentage points, but weekly modeled net falls by ₹38,418. The business case changes when prevention works more often.

## What changes the decision?

We chose each limit by maximizing modeled net on June 5 to 25 across all 11 options, including zero. The figures below evaluate that choice on the later week.

| Assumed success on a hit | LightGBM choice | Modeled net | History choice | Modeled net |
| ---: | ---: | ---: | ---: | ---: |
| 10% | 0 | ₹0 | 0 | ₹0 |
| 20% | 4 | ₹15,360 | 2 | −₹3,645 |
| 30% | 10 | ₹118,484 | 7 | ₹31,031 |

Zero means no discretionary checks for this program. Ten is the largest limit tested. At 20%, three checks had the highest later-week LightGBM net, ₹629 above four. We kept the earlier choice. The same later dates informed Phase 8, so further validation needs new observations.

## What to measure next

Randomly assign comparable stores to four or five checks. Measure completed inspections, stockout duration, replenishment, labor, contribution and spoilage. A useful intervention changes subsequent inventory and can make an event disappear. This historical replay cannot measure prevention, actual savings or the optimal order quantity.

[Observed capacity counts](capacity.csv) · [All 66 scenarios](scenarios.csv) · [Independent PostgreSQL comparison](../../sql/postgres/12_inspection_budget.sql)

Aggregates adapted from [Dingdong FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
