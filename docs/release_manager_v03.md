# Release manager change record — v0.3 candidate
**28 Dec 2026 · 22:01 BRT** · AI-assisted independent role; synthetic portfolio products, not production applications.

## Baseline disposition

The previously held hardened **v0.2 local-demo baseline is GO**; independently inspected GitHub Actions now shows:

| Product | Verified revision | Evidence |
|---|---|---|
| Eventline | `4ee96dfd9bc7c52aab9f9a123e603c1a29b0ddae` | [CI 52420362739](https://github.com/DanielRodrigues-prog/eventline-lakehouse-observability/actions/runs/52420362739): completed successfully; Python 3.11 and 3.12 jobs and browser E2E successful. |
| StockPulse | `da6e46726c88c7cfea5bb66aa4ef4a633540eac9` | [CI 52420366194](https://github.com/DanielRodrigues-prog/stockpulse-inventory-risk/actions/runs/52420366194): completed successfully, including browser E2E. |

The coordinator reports both hardened browser suites include the 360 px check. This certifies the tested local demo revisions only, not the v0.3 candidate or live hosting.

## Candidate change and acceptance

| Change | PO disposition | Independent QA reported | Outstanding release condition |
|---|---|---|---|
| EL-05 · Eventline local CLI batch preview | PASS locally. Read-only, bounded preview; explicit ingest remains separate. | Corrected P1 strict-schema validation and preview deadline; 40 Python tests passed in isolation. | Merge exact fixes, run current CI and CLI preview→apply→replay with original warehouse preservation; document point-in-time preview (not hash-bound apply). |
| SP-05 · StockPulse local scenario studio | PASS locally. Loopback-only explicit synthetic run; checked output/receipt and previous-result preservation. | Corrected P1 authentication, receipt integrity, bounded reads and HTTP concurrency; 30 Python tests passed in isolation. | Merge exact fixes; rerun HTTP valid/invalid and failed-job journeys; prove prior good artifact preserved and no pending/modified report exposure. |

PO deferrals remain explicit: Eventline integrated operator UI and hash/snapshot-bound apply; StockPulse in-run cancellation/timeout and persistent browsable history; full-preset and independent visual/mobile/keyboard Studio review. These are not shipped capabilities. No employer data, external uploads, paid compute, autonomous procurement, or production/SLA/ROI claims.

## Release checklist — engineering → QA → manager

- [ ] Integrate only reviewed PO/QA changes; record exact v0.3 SHA for each repo.
- [ ] Run full backend, cloud-mock (where applicable), CLI/HTTP/security regressions and Chromium E2E against that revision; all current jobs must pass.
- [ ] Confirm default demo numbers remain reproducible; verify no destructive overwrite, false-success state or unsafe report output.
- [ ] Verify Studio stays loopback-only and authenticated, artifacts are hash/receipt-verified and bounded, with no public upload/backend. Check preview cannot change the source warehouse/audit.
- [ ] Independently check new user-facing workflows and capture acceptance commands/results; if Studio browser-specific behavior or full preset is not in scope, keep it explicitly deferred.
- [ ] Review actual distributed synthetic snapshots, docs, and safe artifact paths; link CI evidence and record known limitations on the final exact revision.

**Manager decision:** GO for continued engineering; **HOLD v0.3 release** until the integrated candidate evidence passes. Any unresolved in-scope P0/P1, red CI, or privacy/cost uncertainty blocks that release. The baseline may remain available as a local portfolio demo.

## Azure: separate G6 gate

**Partial infrastructure verification reported by coordinator:** dedicated SQL database online; free target checked at 32 GB and 100,000 vCore-seconds; AutoPause on exhaustion, local backup redundancy, no zone redundancy, paid overage disabled, Microsoft Entra-only access. A wizard-created broad network exception was removed and no firewall rules remain. This is a bounded infrastructure checkpoint, not cloud application acceptance or a whole-subscription zero-cost guarantee.

**HOLD Azure distribution:** no observed T-SQL workload execution, adversarial parity/reconciliation, static web hosting or public HTTPS demo verification yet. Confirm the free resource properties remain effective before doing anything; no paid resource, upgrade or fallback. Access must be least privilege and no broad firewall exception; use a narrowly scoped, approved temporary route only if needed, then remove it and verify removal. Do not expose live credentials, raw data or database access from a browser.

Release only after actual synthetic SQL execution/reconciliation, explicit comparison to local golden metrics and cloud parity tests, static aggregate bundle on a verified Free Static Web Apps SKU (if approved and actually available), exact deployed revision/HTTPS smoke, and cost/usage inspection. Stop with a specific blocker if any gate is uncertain; the local release does not depend on Azure. Do not describe Azure as deployed until the above evidence exists.

**Recorded by Release Manager role.** This record supersedes the prior HOLD for v0.2 only. Reopen decision when the exact v0.3 CI runs complete.
