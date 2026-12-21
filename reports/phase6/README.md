# Where to investigate stockouts first

**Test an inventory check before 5 pm and investigate opening availability separately.** The first decision concerns items that are available and may run out. The second concerns items already flagged out when the team prepares its noon list.

Review period • 28 March to 25 June 2024 • FreshRetailNet-50K training split • 898 stores • 50,000 store-product pairs

![New stockout flags peak at 17:00, while the share of all items flagged out peaks at 21:00.](hourly.png)

## What changes the decision

| Operations question | Evidence | First action to test |
| --- | --- | --- |
| When could staff intervene? | At 5 pm, 248,675 of 3,420,569 previously available observations switched to out of stock (7.27%). By 9 pm the share already or newly out reached 40.99%, while the transition rate had fallen to 3.91%. | Pilot a check before the late-afternoon increase. Allow for replenishment lead time. |
| Where is the recurring gap largest? | Store 564 recorded 4,312.33 more flagged product-hours than its same-product peer estimate, a 3.19 percentage point gap. All 94 products had comparisons. | Verify the opening stock record and supply schedule for product 129. It was flagged throughout the 16-hour window on 56 days and eligible for the noon rule on only 26. |
| Where is the five-check limit most restrictive? | 179 stores had more than five eligible events every day. Store 235 alone had 2,918 events beyond five per day, summed across the 90 days. | Test staffing or check allocation at 235. A different ranking alone cannot cover those events. |
| Where might planned activity matter? | Comparing the same product, store and weekday, promotion days had a 4.12 percentage point higher flagged share. With three or more of each day type, the gap was 3.90 points. | Review stock plans against the campaign calendar. The comparison does not isolate a promotional effect. |

## Read the denominators

- **Availability was 80.12%.** Across 72 million product-hours from 6 am to 10 pm, 14,311,536 were flagged. Consecutive flags form 2,121,376 visible runs averaging 6.75 hourly slots. Runs stop at the reporting boundary.
- **The burden was spread widely.** The most affected 20% of store-product pairs accounted for 32.77% of flagged hours. It took 35,190 of 50,000 pairs to account for 80%. A short watchlist leaves substantial exposure elsewhere.
- **Volume and rate point to different categories.** Category 4 had the greatest total (3,138,317 flagged hours, 20.02%). Category 28 had the highest rate (27.77% across 179,820 product-days). Product names are unavailable.
- **A flag cannot measure lost sales.** Of 181,791 product-days flagged across all 16 reporting hours, 22,299 also recorded sales within those hours. Verify the timing of the stock signal before estimating unmet demand.

## How to evaluate a pilot

Compare similar stores assigned at random to the current routine or an earlier check with the same check budget. Measure the afternoon flagged share across the same fixed product list in both arms. Record check completion, labor minutes, replenishment lead time and spoilage. Keep morning-only problems separate. The historical comparison cannot establish how many stockouts staff could prevent.

[Hourly data](hourly.csv) · [Availability](availability.csv) · [Stores](stores.csv) · [Categories](categories.csv) · [Recurrence](recurrence.csv) · [Promotions](promotions.csv) · [SQL walkthrough](../../docs/stockout-diagnostics.md)

Source: [Dingdong FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). StockSight calculated the summaries and chart from the training data.
