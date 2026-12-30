# Release management — Eventline + StockPulse
**Decision register · 28 Dec 2026 (BRT) · v0.2 candidate**

This is a portfolio project organized around simulated workflow roles. It is not a staffed enterprise, commissioned product, production service or evidence of employer results. All report data are synthetic. Release approval is attached to a specific revision and evidence, not a role title or a green badge from an earlier commit.

## Roles and decision rights

| Role | Accountable for | Evidence / stop authority |
|---|---|---|
| Product Owner (PO) | User problems, roadmap, acceptance criteria and scope | PRD, acceptance IDs, explicit accepted/deferred outcomes; rejects unsupported claims or unfinished scope |
| Engineer | Implements changes, owns tests, documents reproducible setup and fixes | Reviewed diff, commands and artifacts; cannot self-approve acceptance |
| Independent QA | Reproduces operator journeys, tests failures and security/control cases, reports findings | Expected vs actual, exact build, objective severity; blocks unresolved release-critical findings |
| Release Manager | Coordinates dependencies, risk, evidence and go/no-go | Release checklist, decision record, exact CI links; blocks releases lacking required evidence |
| Project owner | Approves new scope, costs, credentials, account access, personal branding and external actions | Explicit approval where needed; no cloud charges are authorized by this register |

The operating sequence is PO acceptance → implementation → independent QA → manager review → owner-gated distribution. Failed cases stay recorded; fixes require fresh results. Simulated workflow roles do not constitute human sign-offs.

## Latest evidence inspected

| Project | Last observed remote workflow | Candidate evidence and decision |
|---|---|---|
| Eventline | [Run 52419167780](https://github.com/DanielRodrigues-prog/eventline-lakehouse-observability/actions/runs/52419167780), `0ec09d4bbc2c75378f54cd3e2c1645efbb67e48c`: **success**, both Python 3.11/3.12 jobs; demo, verification, browser E2E and artifact-upload steps passed. | Independent isolated QA: 29 backend + 11 Azure Python/mock tests; no live cloud verification. New merged candidate must be verified on its own SHA. **Conditional GO for local portfolio demo only after G1–G5 and current CI.** |
| StockPulse | [Run 52419176828](https://github.com/DanielRodrigues-prog/stockpulse-inventory-risk/actions/runs/52419176828), `5166d378da9dc84945d923a9cd196027ed1db205`: **failure** at Chromium browser E2E; install, Python, smoke and Node dashboard-contract steps passed; artifact upload skipped. | Independent isolated QA: 20 Python tests + two JS contract checks; browser assertion changed locally but the previous workflow remains red. **NO-GO until fresh CI passes on the merged candidate, G1–G5 hold.** |

The snapshot above records the latest completed workflows visible at review on 28 Dec 2026, about 21:49 BRT. It does not certify future changes.

## Mandatory release gates

| Gate / reviewer | Required observable evidence |
|---|---|
| G1 — product/PO | Scope reviewed against `docs/product_requirements.md` (E-AC01…09 or S-AC01…10); each criterion marked PASS, FAIL or explicitly deferred. No marketing as a fully operational service if interactive static snapshot only. |
| G2 — engineering | Full default synthetic fixture matches documented golden metrics; malformed inputs fail safely or quarantine; idempotency, reconciliations, stock conservation/causality and previous-output preservation pass as applicable. Installation and all commands work on the stated Python versions. |
| G3 — QA | New merged revision independently tested, including warning/risk journey, empty/invalid input, malicious values, filter/reset scope, mobile and keyboard, zero page errors/external requests. The PRDs specify 360 px; checking only 390 px is not equivalent. No unresolved P0/P1 for the release scope. |
| G4 — CI | **All** jobs/steps green on the candidate commit SHA, including browser E2E. Inspect artifact names and downloads; no secrets in logs or artifacts. Do not re-run a known deterministic failure without correcting/reproducing it first. |
| G5 — release | Verify exact repository SHA and distributed dashboard path; publish only synthetic static output and safe aggregate assets, no raw/lineage/customer/credential files. Record artifact SHA256; if hosting is enabled, check deployed HTTPS content and confirm correct revision. A downloaded offline demo is not a hosted app. |
| G6 — Azure (separate, optional) | **BLOCKED by default.** Before any provisioning: independently verify active Azure for Students funding/eligibility, resource-specific free configuration and $0 exposure; set SQL free allowance exhaustion to AutoPause and Static Web Apps Free only. No automatic upgrade, paid supporting services, or credentials in source. Then actual T-SQL execution, least privilege/Entra authentication, adversarial parity and cloud reconciliation; verify HTTPS static artifact and usage. Local mocks, credit balance, or local SQL tests are never proof. If any free guard or cost is uncertain: stop cloud and report that blocker. |

G6 is not needed for a local synthetic portfolio demo. A production claim, production data, employer data, paid resources, integrations and autonomous purchase actions are outside current approved scope.

## Active risk register

| ID | Severity | Risk / current disposition | Owner / mitigation |
|---|---|---|---|
| R1 | P0 cloud boundary | Unexpected Azure charges or incorrect resource eligibility. No verified cloud execution. | Manager/owner: enforce G6, fail closed; never spend to obtain a green badge. |
| R2 | P1 cloud integrity | Eventline cloud parity differs from local verifier: raw-byte manifest/registry validation and consistent snapshot not independently exercised under live Azure. | Engineering + QA: actual isolated synthetic T-SQL parity, concurrent-read and adversarial test before cloud approval. |
| R3 | P1 data preservation | StockPulse previous warehouse overwrite and Eventline generated-source overwrite addressed in local isolated QA. Merged CI must prove fresh-directory refusals preserve existing content. | QA: rerun preservation regression on exact candidate. |
| R4 | P1 release confidence | StockPulse most recent completed browser run failed. Local assertion fix is not remote evidence. | Engineering: publish candidate and inspect new E2E result; QA independently verify site/rank, empty scope and no horizontal overflow at 360 px. Manager holds release until green. |
| R5 | P1 dashboard trust | Run-specific quarantine details, threshold and scope must match actual report; stock decision must include actual evidence, matched count, uncertainty and safe recommendation. | PO and QA: trace UI to underlying data; no global-to-scoped mislabel; no ROI claim. |
| R6 | P1 security/privacy | Public artifact may leak sensitive material via inputs, logs, source names or HTML injection. Malicious-value escaping locally regression-tested for StockPulse. | Engineering/QA: synthetic-only fixture, inspect generated output, public paths and logs; no employer data. |
| R7 | P2 accessibility and product completeness | Existing E2E covers 390 px; 360 px and task-complete keyboard journeys must be checked, not inferred. | QA/PO: test 360 and desktop, actionable warning/risk journeys; document unaccepted gaps before product-ready claims. |

## Release disposition and record

- **GO:** bounded local engineering, testing and synthetic portfolio prototypes. For a new release, complete G1–G5 per repo.
- **HOLD:** StockPulse release while last evidenced workflow is red; Eventline new candidate until exact integrated CI and acceptance gates are rechecked.
- **NO-GO:** Azure hosted/cloud claims unless G6 is observed; no paid provisioning or employer data; no production/SLA/adoption/savings claims.

Append a release record per revision, not generic retrospective approval:

```text
Product / version / commit SHA:
CI run URL + completion time / all jobs + artifact links:
QA regression outputs + operator journey / acceptance IDs:
Default fixture metrics compared / artifact SHA256:
PO acceptance or explicit deferrals:
Known risks (IDs + severity):
Deployment mode (offline static / verified HTTPS / live Azure if G6 passed):
Cost guard evidence (Azure only):
Decision (GO / HOLD / NO-GO), manager and timestamp:
```

Next release sequence: finish integrating the independent QA fixes; rerun both complete pipelines; inspect acceptance gaps and exact public artifacts; update the decision record. Do not claim the new release until the evidence exists.

### Integrated candidate checkpoint

After the initial review, the coordinator integrated QA and PO changes (local commands pass: Eventline 29 backend / 11 Azure local+mock / 4 JS; StockPulse 20 Python / two JS checks). Full synthetic snapshots regenerated. Eventline default fixture reconciled (17,926 Bronze and 6,000 current); StockPulse simulation results match its earlier snapshot. These are local acceptance signals; no live Azure execution occurred.

Independent GitHub observation immediately after integration:
- [Eventline candidate CI](https://github.com/DanielRodrigues-prog/eventline-lakehouse-observability/actions/runs/52420099463), exact commit `a34b6de60f4ee2f5cfbd71518869364c9270ad08`: **in progress**, conclusion pending.
- [StockPulse candidate CI](https://github.com/DanielRodrigues-prog/stockpulse-inventory-risk/actions/runs/52420090401), exact commit `1b1f1c185a9c46ca4c0fc2d0d2eb356088ec08e2`: **in progress**, conclusion pending; prior case-sensitive browser assertion corrected, retest pending.

Manager disposition at this checkpoint: **HOLD both new release candidates** until current CI succeeds and any in-scope acceptance gaps are resolved. Azure remains **NO-GO** (unverified eligibility/activation and cloud execution).
