# Choosing a daily inspection budget

Use the existing noon eligibility, six-hour label, tie rule and frozen model specification from the [Phase 8 protocol](noon-protocol.md). Optimize the number of shelf checks. Inventory balances, replenishment lead times and order costs are unavailable, so this study cannot identify optimal order quantities.

1. Replay integer caps from 0 to 10 per store and day. Include doing nothing. Each policy picks the first eligible products up to its cap. Unused slots expire locally.
2. Reproduce the three development weeks with the Phase 8 model and verify the five-check totals. Use the original seven later dates from the saved candidate files. Report the history rule and LightGBM at every cap.
3. Assume checks take two minutes at ₹150 per labor hour (₹5 per check), a successful intervention preserves ₹60 in contribution after replenishment costs, and success occurs on 10%, 20% or 30% of correctly flagged events. These illustrative rupee inputs are independent of the source geography and normalized sales. Use 20% for the worked example. Include all checks in the cost.
4. Maximize total modeled contribution less labor across the 21 development days for each strategy and scenario. Break exact ties toward the smaller cap. Compare the chosen cap with the same strategy at five checks on the later week. Also report incremental hits, hours and break-even success rates. A negative result is possible.
5. Phase 8 already revealed the later week at five checks. This is an exploratory budget replay on familiar stores, not fresh confirmation of the business case. Interactive changes after seeing results are sensitivity analyses. No observed savings, intervention effects, order recommendations or production deployment are implied.
