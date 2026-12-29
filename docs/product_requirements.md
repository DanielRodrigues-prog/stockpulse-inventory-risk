# StockPulse — Inventory decision workspace
**PRD · v0.2 · PO proposal, not shipped**

## Outcome and audience

Local decision support to **prioritize stock risk and evaluate whether a replenishment rule should change**. Connect a synthetic warehouse scenario to an explainable queue and paired validation. Not an autonomous purchasing system, calibrated risk probability, production ERP or proven business savings.

Primary user hypothesis: inventory/supply/materials analyst protecting service while avoiding expiry. Secondary: analyst testing scenario assumptions or interviewer wanting reproducible evidence rather than a mock-up.

**Value:** quantify review drivers and make the "do not deploy" decision visible when an experimental candidate is inadequate.

## Baseline evidence

Synthetic inventory/demand, SQL quality checks, FEFO mass balance, chronological calibration, paired policies under common random inputs and scenario bootstrap intervals, forward risk validation and static site/family/ranking filters are available. The default challenger lost: this is valuable experimental evidence.

| Primary seed 2027 metric | Fixed reorder | Expiry-aware candidate |
|---|---:|---:|
| Immediate unit fill | 94.41% | 91.57% |
| Newly delayed units | 10,437 | 15,745 |
| Expired units | 1,280 | 1,286 |
| Decision cost proxy (synthetic BRL) | 649,551.71 | 655,146.24 |

Eight scenarios: mean service difference −3.38 pp, mean paired decision-cost increase R$14,959. Inverse stock-days baseline stronger than coverage gap in observed validation. Synthetic descriptive results, not causal proof or employer outcome.

Current dashboard queue takes first 14 matching ordered items; no matched count, item rationale view or next-action workflow. CLI has basic scenario parameters. **P0 data safety defect observed in stockpulse/__main__.py: run() unconditionally unlinks an existing warehouse.sqlite in the selected output directory.** This is not a safe product reset, even for synthetic runs.

## User journeys

### A — Review simulated inventory priorities

1. Open snapshot: synthetic mode, seed, as-of simulation day, holdout period, quality and global policy decision visible.
2. Choose center/family and supported ranking; see matched vs displayed count. Default low stock days/fixed policy as the current evidence supports.
3. Select row: detail shows SKU, site, on-hand, backlog, stock-days/demand basis, outstanding orders, near-expiry units where available; units and snapshot day explicit.
4. Explain why ranked: low stock days, existing backlog, aging, etc. Facts from that row only; no invented prediction probability.
5. Choose next review tag (verify demand, review supply/lead time, investigate aging, monitor) and export/copy selected item summary. No automatic purchase order or ERP action.

Target: QA finds and explains a priority item within 3 minutes.

### B — Compare policies before recommending rollout

Open policy decision panel with global scope/assumptions. Compare fixed vs challenger under same random scenarios, primary metrics and paired difference/interval. State current fixed-policy verdict because service is worse and cost proxy increases under candidate. Choose keep baseline / investigate candidate. Export evidence summary (metrics, assumptions, sample, limitations, selected decision). No procurement action or real rollout claim.

### C — Run a new synthetic scenario (follow-on)

Choose seeded preset or bounded SKU/site count, days, training days, replications. Validate ranges, workload and assumptions before run. Explicit start to a fresh unique directory, status reflects actual progress. On failure/cancel preserve previous complete outputs and label incomplete result. On success verify mass balance/quality and open new dashboard. Prior comparisons only with compatible documented assumptions and seed protocol.

## Product layout

- Header: data mode, seed, period, as-of day, selected scope and quality.
- Decision card: **keep baseline / candidate under review / insufficient evidence**, actual supporting metrics and uncertainty.
- Priority queue: filters, matched count, stable sort, visible subset/pagination, item details and safe review actions.
- Item detail panel: stock/backlog/aging/in-flight, score definition, missing fields explicitly labeled.
- Scenario evidence: paired comparisons, risk methods and limitations; selected segment vs global experiment distinguished.
- Local-only scenario studio: presets and bounded parameters, output path, status/previous result.
- Audit and export: quality/mass-balance, methodology, scoped decision evidence.

## Prioritized backlog & acceptance

S/M/L are relative size, not deadlines.

| ID / priority | User story / change | Acceptance criteria |
|---|---|---|
| **SP-01 / P0 / S** | Safe outputs and parameter validation. | Existing output directory/warehouse triggers refusal or new unique output path, not unconditional deletion. Clear explicit separately approved overwrite only if deliberately offered. Invalid ranges fail before mutation; test prior artifact bytes unchanged after refusal/failure. |
| **SP-02 / P0 / M** | Actionable priority queue. | Filter by site/family/rank; matched and displayed counts, deterministic tie order and reset. Selecting row exposes actual quantities, backlog, stock days, aging and in-flight units; supported explanation and next review suggestions. No unsupported probability and no autonomous action; empty scope explicit. |
| **SP-03 / P0 / M** | Explicit policy verdict. | Original seed 2027 UI recommends keep fixed/investigate candidate because lower fill and higher cost. Show primary and paired evidence/interval/metric definition. Alternative follows transparent disclosed rule, insufficient evidence labeled inconclusive, not automatic endorsement when one KPI improves. |
| **SP-04 / P0 / S** | Snapshot, quality and grain. | Header identifies simulated mode, window, seed, scope and quality. Clearly separate selected segment and global replicated evidence. Fill is sum immediate ÷ sum demand, not averaged percentages. Zero denominator/missing score displays N/A or empty. Failed mass balance cannot be verified success. |
| **SP-05 / P1 / M** | Local scenario studio. | Fresh install allows a bounded synthetic preset/parameters and explicit run without editing Python. Progress/error, resource cap and safe output path; previous complete result retained. Opens completed dashboard if checks pass. No remote jobs or paid compute. |
| **SP-06 / P1 / M** | Export scoped queue/evidence. | Selected filters/sort produce CSV for all matching rows or clearly labeled displayed subset; count/units match display. Summary has seed/config, paired metrics/interval, decision and limitations. Public synthetic only. |
| **SP-07 / P1 / M** | Hypothesis-led challenger refinement. | Separate calibration and fresh holdout scenarios, predeclared service/waste/cost tradeoffs agreed with PO. Common random inputs, scenario-level uncertainty and leakage tests. Inconclusive/worse result means keep baseline. No forced ROI or post-hoc benchmark selection. |
| **SP-08 / P2 / L** | Optional real free-cloud execution. | Verify approved eligible free cloud resources, no paid overage; actual cloud run matches chosen synthetic scenario/evaluation against local results. Publish aggregate snapshot only, no browser-to-DB/ERP. Cloud blocker keeps local workflow valid; don't claim deployed. |
| **SP-09 / Deferred** | Production optimizer / ERP action. | Out of scope; requires authorized data, business objectives, supplier constraints, controlled rollout and separate decision authority. No paid capability. |

### Decision rule for safe product evaluation

The fixed policy is baseline. Candidate only warrants further evaluation if service does not materially deteriorate at a **predeclared** margin, cost/waste tradeoffs align with explicit objectives, and paired evidence has adequate coverage. If unavailable, show inconclusive. Meaningful degradation means keep baseline/investigate. Thresholds are disclosed experiment assumptions and must not be chosen afterward to force a win. Today's synthetic candidate decreases service and increases cost, so keep baseline for this simulated case.

## Product acceptance test matrix

| Case ID | Scenario | Expected operator-visible behavior |
|---|---|---|
| S-AC01 | Checked-in default snapshot | Correct seed, holdout, primary and eight scenario metrics; no ROI claim. |
| S-AC02 | Site/family selection and ranking | Matched count, visible queue, stable ordering, meaningful detail; no silent truncation. |
| S-AC03 | High-expiry or low-stock selection | Actual aging/backlog/inventory/in-flight; safe review suggestion, no autonomous buy. |
| S-AC04 | Policy comparison | Explicit fixed verdict, synthetic uncertainty and cost/fill definitions; no fabricated savings. |
| S-AC05 | Zero demand, missing score, empty scope | N/A/empty, no NaN/Infinity or stale row/denominator. |
| S-AC06 | Repeat run in nonempty output | Existing artifact unchanged; safe explicit refusal or fresh path. |
| S-AC07 | Invalid/interrupted/failed run | Validate before mutation; previous complete result available; diagnostic not verified. |
| S-AC08 | Accounting / causality | Mass balances pass; changing future demand after cutoff preserves earlier outputs; report uses causal definitions. |
| S-AC09 | Keyboard/mobile | Queue-to-decision navigable at 360 px and desktop, no JS error, clear scoped/global labels. |
| S-AC10 | Public artifact review | Synthetic-only, no secrets/private data/backend upload, verified free guard if Azure included. |

Record expected, observed, environment and pass/fail/blocked. Do not mark real browser or cloud tests passed from unit tests alone.

## Metrics and release gate

Proposed task target: a reviewer identifies a high-risk SKU, explains why and states whether candidate ships in ≤3 minutes. Measure in disclosed walkthrough; no company cost saving or observed productivity improvement claimed.

Release gate: safe output, correct scope/units, explicit evidence-based policy decision, risk item detail, successful mass-balance/causality checks, independent task QA and reviewed synthetic public bundle. Local product can ship without Azure. Azure must pass actual free-config, execution/reconciliation and live snapshot verification independently.
