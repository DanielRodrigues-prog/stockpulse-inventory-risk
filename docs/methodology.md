# Evaluation methodology

## Decision scenario

A synthetic distributor handles six industrial product families with distinct shelf lives, demand intensities, acquisition costs and lead times. The demand generator combines Poisson counts, weekday variation, family/SKU seasonality, simulated regime changes and occasional spikes. Supplier delay is an independently generated discrete draw per item/site/order day. The supplier IDs and distribution centers are anonymous.

## Chronological protocol

For each seed, the input model generates 365 days. Days 0–83 estimate fixed policy demand mean and sample standard deviation. The simulated inventory starts on day 84 with common opening lot quantities and expiry dates and lasts through day 364. That opening state is part of the experimental design, not an output of the calibration policy. Any new order is placed *after* today's observed demand. An order arrival is computed using the potential lead draw for that order day; future potential draws are never input to the order decision.

Both policies use the same item master, demand sequence, starting stocks and possible supplier lead times. Common random inputs remove incidental demand differences within each scenario pair. The current simulated supplier arrival schedule represents already-placed orders only.

## Policy comparison

Both policies review every seven days and allocate all lots FEFO. Expired units leave stock before issues. Past backlog is served before current demand.

**Fixed baseline** uses the calibration mean `μ` and standard deviation `σ`, with a fixed lookahead horizon `H = base lead + 2 assumed delay days + 7 review days`. Target position is `ceil(μH + 1.28 σ sqrt(H))`. Order quantity is the positive gap between target and closing on-hand + outstanding inbound − backlog. It is a weekly order-up-to rule, not a continuous-review reorder point despite the internal identifier `fixed_rop`.

**Expiry-aware challenger** uses the past 28 observations (including today), the same horizon and safety factor, and estimates stock unlikely to be consumed before expiry. For each lot sorted by expiry date, forecast demand before that expiry (plus backlog, minus demand already assigned to earlier lots) bounds usable stock. Predicted stranded units are subtracted from the inventory position. Purchase quantity is also capped to estimated demand over a fresh lot's lifetime, plus the safety factor and backlog. No tuning on evaluation outcomes was performed.

## Service, cost and uncertainty

Immediate fill = newly requested units allocated that same day / total new demand. It excludes later fulfillment of backlog from the numerator, preventing double-counting. Delay count is the sum of new unfilled units, not backlog-days. Inventory and backlog must reconcile on every simulated day.

Decision cost proxy = modeled expiry waste + daily holding cost + BRL 3 per newly delayed unit + BRL 30 per purchase order. These illustrative costs are not an operating budget. The 18% annual carrying rate is an illustrative assumption, not a claim about any employer. Unfulfilled demand and inbound stock can remain at the horizon. Purchase liabilities, service duration penalties and terminal inventory valuation are excluded.

The default eight scenario seeds (2027–2034) are independent synthetic replications with paired policy runs. Differences are challenger minus baseline for each seed. A fixed-seed 10,000-draw nonparametric paired bootstrap resamples those seed-level differences and reports percentile 95% intervals. This avoids the false precision of treating 101,160 correlated daily records as independent experimental units. Eight pairs are still few; results remain exploratory.

## Coverage-risk validation

The risk score at day t estimates lead-time demand shortfall:

```text
need = 28-day rolling demand mean × (base lead + assumed delay)
supply = usable closing stock + inbound already due by horizon − backlog
score = max(0, (need − supply)/max(1, need))
```

The ranking is compared with two simple alternatives: current backlog and inverse days of current stock. The label is whether there is any newly delayed demand in days t+1 through t+7, excluding today. The last seven observations per item/site are discarded because a full label cannot be observed.

Average precision is computed at distinct score thresholds (ties are not given arbitrary ordering). ROC-AUC uses average ranks. For a tie spanning the top-decile cutoff, fractional expected membership estimates precision and recall, avoiding a seemingly favorable arbitrary order. Neither thresholds nor coefficients are fitted on these labels. They overlap day to day, so the scores are descriptive, not independent risk observations. A production validation would evaluate on future periods and independent sites after model calibration.

The experiment includes a test that changes all demand and potential supplier delays after a cutoff. Every output at or before the cutoff must remain identical.
