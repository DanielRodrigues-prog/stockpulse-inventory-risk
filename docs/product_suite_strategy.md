# Eventline + StockPulse — Portfolio product strategy
**Product Owner working brief · 28 Dec 2026 · v0.2 proposal**

This is a planning document, not a release announcement. It is based on the inspected local implementations and their existing demo evidence. No user interviews, adoption, production savings, employer data, Azure operation, or paid infrastructure are claimed.

## Executive decision

Develop two complementary products, not two dashboards with interchangeable branding.

| Product | Job-to-be-done | Outcome |
|---|---|---|
| **Eventline** | When a data pipeline delivers suspect or late records, help a data operator find the failing run, understand what changed, and decide the next safe action. | Auditable, reconciled data and a defensible incident decision. |
| **StockPulse** | When materials risk stockout or expiry, help a planner review priorities and evaluate a stocking-policy change before it reaches operations. | A justified next review action or a documented decision not to adopt a candidate. |

Eventline is the **trust and observability layer**; StockPulse is the **decision-support and experimentation layer**. They have different data contracts and domains today. Do not claim one feeds the other; a future shared contract is optional, not a prerequisite.

**Resumo:** o Eventline precisa virar ferramenta de investigação de falhas nos dados: localizar lote, causa e próxima ação. O StockPulse precisa virar ferramenta de decisão: priorizar itens, explicar a recomendação e comparar políticas sem inventar economia. Uso completo local; demonstração pública navegável com dados sintéticos. Azure apenas se gratuito, executado e verificado, nunca como promessa.

## Users and assumptions

The following are hypotheses, not personas derived from interviews.

| User hypothesis | Need | Initial use |
|---|---|---|
| Junior data engineer / analytics operator | Reconcile a batch, distinguish duplicates from rejects, trace a changed record. | Eventline incident workflow and local contract validation. |
| Analyst / BI engineer | Understand metric trust, aggregation and scope. | Eventline business view + scoped export. |
| Inventory analyst / materials planner | Rank risk; decide whether to review backlog, expiry or supplier assumptions. | StockPulse queue and scenario comparison. |
| Recruiter / interviewer | Navigate working demo quickly, reproduce results, inspect evidence. | Public static demonstration and repository artifacts. |

Hypothesis: usefulness increases when a viewer can answer an action-oriented question without reading source code first. Validate via task walkthroughs, not invented market research.

## Product boundary — v0.2

**Included:** offline-first local workflow, synthetic sample, transparent metrics, traceable evidence, explicit user-driven actions, reproducible scenarios, exportable incident/decision summaries, static public demonstrations and independent release verification.

**Excluded:** ERP integration, live employer data, autonomous purchasing, remote ingestion of company/customer data, user accounts, 24/7 scheduling, notification gateways, production SLA, paid API/AI, paid cloud or claimed ROI.

### Operating modes

- **Public demo:** read-only synthetic snapshot, clearly dated and labeled. No upload, credentials, API endpoint, DB connection or local-only evidence in public bundle. Filter and explore.
- **Local workspace:** user-driven Python/SQL tooling and optional loopback-only UI. Export from selected workspace; mutations deliberate after validation. No network required. Real data handling outside this release, requires separate authorization.
- **Optional Azure:** only verified eligible Azure SQL Free with exhaustion AutoPause and Static Web Apps Free serving aggregate synthetic snapshots. No browser-to-database connection or periodic refresh. Verify resource properties and actual usage; no claim of zero cost for entire subscription/supporting services. If unavailable, stop Azure portion; local product remains useful and is not mislabeled Azure.

## Current baseline vs target

| Capability | Baseline evidence | v0.2 target |
|---|---|---|
| Data engine | Eventline CDC/reconciliation; StockPulse FEFO simulation and quality checks. Local tests/artifacts exist. | Preserve semantics and deterministic results while adding user workflows. |
| UX | Interactive static reports and CLI entry points. | Guided journeys, incident/decision detail, clear scope and empty states, safe local workflows. |
| Distribution | Initial repos reported public by coordinating agent; not independently verified via web indexing in this review. | Confirm exact revision, working live demo if applicable, downloadable artifacts and limitations. |
| Cloud | Eventline T-SQL port locally tested, no verified real Azure smoke in inspected baseline. StockPulse baseline local. | Independent optional release gate, not proof of usability. |
| QA | Existing developer tests/smokes. | Independent scenario acceptance, browser checks, release evidence and known issues. |

## Shared experience standard

1. Lead with the operator's immediate decision, not implementation detail.
2. Show dataset mode, run/seed, data date, source engine and snapshot freshness.
3. Clarify selected filters versus global totals; provide reset.
4. Meaningful empty/error states; never unexplained blank charts, NaN/Infinity or success on failure.
5. At 360 px and desktop, no whole-page horizontal overflow; labeled scroll region for tables. Keyboard controls, visible focus, warnings in text not only color.
6. Stable identifiers, metric definitions, units/currency; preserve integer cents on export; disclose display rounding.
7. Synthetic amounts are not employer results; risk ranking not a probability.
8. Separate public aggregate artifacts from raw/lineage/private records. Public bundle only approved static files, no secrets or real customer data.

## Prioritized release slices

Priority reflects ability to solve the target task. S/M/L represent relative size, not delivery-time promises.

| Priority | Slice | Dependency | Value |
|---|---|---|---|
| P0 | SP-01 safe output; EL-01 run/snapshot truth labels | Existing CLI | Avoid data loss and false confidence |
| P0 | EL-02 incident drilldown; SP-02 risk details | Existing run/queue fields | Turn charts into workflow |
| P0 | SP-03 explicit policy verdict; EL-03 action guidance and audit summary | Existing evidence | End with decision |
| P0 | Safe-public artifact and independent QA | Both UX slices | Honest, reviewable demo |
| P1 | Eventline local inspect/dry-run/apply; StockPulse bounded local scenario studio | Engine safeguards and P0 clarity | Run new tasks without editing code |
| P1 | Saved local incident/decision summaries and scoped CSV | P0 data/UX contracts | Evidence usable outside demo |
| P2 | Verified free Azure demonstration | Eligibility, billing safeguards, cloud QA | Real deployment only when possible |
| Deferred | ERP, advanced enterprise forecasting/auth, automation | Research, safe data, separate authority | Avoid invented requirements/paid dependencies |

## Success metrics and validation plan

No productivity improvement is asserted. These are proposed targets for a disclosed task-test sample.

| Metric | Measurement / target |
|---|---|
| Eventline task completion | QA operator identifies warning run, explains its top reason and selects safe next action in ≤3 min from dashboard load. |
| StockPulse task completion | QA operator filters queue, explains one item's priority and states if candidate policy ships in ≤3 min. |
| Correctness | 100% selected fixture accounting, reconciliation and mass-balance tests pass; zero known P0 correctness/data-loss/security defects. |
| Reproducibility | Fresh clone + documented commands produce executable demo, expected deterministic business/disposition metrics, readable artifacts. Durations/timestamps excluded from equality. |
| UX | Primary tasks keyboard operable; no unhandled console errors in tested browsers; mobile and desktop evidence recorded. |
| Cloud cost guard | Every cloud release verifies exact required free configurations, reconciled cloud execution and synthetic static artifact only. If ineligible or unverified, no Azure-complete claim. |
| Discovery | Voluntary task walkthrough from 3 relevant reviewers if available; future activity, not observed feedback. Record friction and misunderstandings, not cherry-picked praise. |

No tracking pixel, third-party analytics or automated collection required.

## Definition of ready / done

**Ready:** owner, task, acceptance criteria, data/UX scope, dependencies and reproducible fixture identified.

**Done:** user-facing entry point works; public artifacts reviewed; unit/integration and task-based browser QA pass; failure paths demonstrated; docs/limitations match exact revision; defects recorded by severity. PO reviews acceptance; QA independently records actual result. Missing verification is blocked, not passed.

Release labels distinct:
- **Local verified:** exact local revision and tests confirmed.
- **Public demo verified:** exact URL/commit and visible static artifact confirmed.
- **Azure verified:** actual eligible resource properties, cloud smoke, reconciled outputs, HTTPS content and usage/cost evidence confirmed.

Local and public can ship without Azure. Do not use one green badge to imply all three.

### Release evidence template (fill only actual results)

    Revision/build hash:
    Environment (OS, Python, browser, screen):
    Dataset mode/seed:
    Acceptance cases executed/pass/fail/blocked:
    Local expected vs observed:
    Public URL/commit/artifact hash (if verified):
    Azure free properties + reconciliation (if verified):
    Known defects/mitigations:
    QA reviewer:
    PO decision: GO / CONDITIONAL GO / NO-GO
    Reason:

**PO decision:** approve P0 workflow improvements and independent QA; do not approve product-ready or Azure-complete claims based only on the baseline README or visual appearance. Individual PRDs contain acceptance criteria.
