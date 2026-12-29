# Release handoff — PO sequencing & independent QA

This is a working checklist, not proof of completion. The coordinating agent should
record actual results against the exact revision after implementation.

## First release slices (do in this order)

1. **StockPulse safety** — SP-01: stop unconditional deletion of an existing
   warehouse, reject invalid inputs before mutation; test artifact preservation.
2. **Eventline workflow** — EL-01, EL-02, EL-03 together: put warning investigation
   first, add per-run actual quarantine reason details and threshold metadata,
   safe next-action guidance/incident summary, correct filter scope and date.
3. **StockPulse workflow** — SP-02, SP-03, SP-04: queue count/detail/review
   explanation, fixed-versus-candidate verdict and evidence, quality/scope.
4. **QA** — independent operator journeys with malicious/malformed fixtures
   where applicable, invalid config, empty scopes, mobile/keyboard, deterministic
   business values and output persistence. Fix P0 before declaring release.
5. **Distribution** — public static aggregate bundle only, verify exact GitHub
   revision and live HTTPS content. Azure separately gated; absent eligibility or
   verification means local/public only, not "Azure deployed."

P1 local batch inspector and scenario studio are important for the next useful
iteration. Public dashboard interactivity alone is not equivalent to local input
processing. Do not label a product a fully operational ingestion app/simulator
unless the user-facing workflow can actually execute and verify new inputs.

## Evidence matrix

| Gate | Baseline inspected | Required release evidence | Status at PO review |
|---|---|---|---|
| Eventline correctness | Reproducible fixture metrics and prior unit smoke | New revision: exact closure and reconciliation, failure path | Recheck pending |
| Eventline incident UX | Ledger but no clear run detail/action | E-AC02, E-AC03, E-AC06, E-AC08 | Open |
| StockPulse correctness | Prior FEFO/mass-balance and leakage test evidence | New revision: verify core results unchanged | Recheck pending |
| StockPulse safety | Unconditional existing DB unlink observed | S-AC06, S-AC07 with preserved artifacts | P0 open |
| StockPulse decision UX | Static charts and capped queue | S-AC02, S-AC03, S-AC04, S-AC09 | Open |
| Public artifact | Static demos exist; publication reported by parent | Exact commit/site, inspect files, no credentials/real data/backend | Independent verification pending |
| Azure | Eventline cloud candidate code locally checked | Eligible exact resource, hard AutoPause, Free SWA, real reconciled smoke/HTTPS and cost review | Blocked/unverified unless actual proof obtained |

The current product decision is **NO-GO for product-ready marketing until P0
and QA are complete; GO for bounded implementation**. Existing assets can be
described as portfolio lab/demo prototypes with documented evidence.

## Suggested documentation destinations

Do not overwrite README or methodological docs. Add this documentation:

| Local source | Intended Eventline repo destination | Intended StockPulse repo destination |
|---|---|---|
| PORTFOLIO_PRODUCT_STRATEGY.md | docs/product_suite_strategy.md | docs/product_suite_strategy.md |
| EVENTLINE_PRODUCT_REQUIREMENTS.md | docs/product_requirements.md | — |
| STOCKPULSE_PRODUCT_REQUIREMENTS.md | — | docs/product_requirements.md |
| RELEASE_HANDOFF.md | docs/product_release_gate.md | docs/product_release_gate.md |

Link product requirements from each README. Publish these as PO proposals,
not as shipped features. When a release passes acceptance, update the gate
evidence separately while keeping roadmap and shipped claims distinct.
