# StockSight

**Which five products should a grocery store check at noon?**

A manager has time for five inventory checks before the afternoon rush.
Would checking recent bestsellers catch more stockouts than checking items
that often ran out in the past?

## How the comparison works

- Make one list per store per day. Only consider products marked available
  in the last complete hour before noon. Pick at most five distinct products.
- Count a hit if the product is marked out of stock at least once from noon
  up to 6 pm. A product missing for three hours still counts as one hit.
- Compare strategies on the same eligible products and dates. Report hits
  per 100 checks (precision) alongside the share of all eligible stockouts
  identified (recall). Count actual checks when fewer than five are possible.
- Build rankings from information available at noon. Full-day sales and
  stockout totals would give away part of the afternoon outcome.

Five checks and the six-hour window are operating assumptions for this case
study. Historical results can show which alerts would have identified a
problem. Measuring prevented stockouts would require a store trial.

## Data

[Dingdong's FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) records hourly sales
and stock status. Sales quantities are normalized. A zero during a stockout
leaves demand unknown, and the file cannot establish lost revenue.
