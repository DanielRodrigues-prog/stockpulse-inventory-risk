# QA follow-up: Eventline EL-05 / StockPulse SP-05

Independent local copies only. No repo writes, paid resources or cloud execution.

## EL-05 preview

- Existing tests: 37/37 passed before additional QA.
- Reproduced P1 liveness issue: altered recursive SQLite view can hang preview after online backup; source byte/page limits alone do not bound SQL evaluation.
- Isolated fix: compare the actual current Eventline SQLite schema with a fresh in-memory reference (reject arbitrary views/triggers), disable trusted schema, set a 45-second SQL processing deadline independent of 30-second backup timeout, and redact unknown SQLite query errors. This is not a guarantee of arbitrary Python runtime termination; it bounds SQLite instruction progress. A legitimate warehouse with manually added schema objects is intentionally refused.
- Added three tests (altered recursive view refusal, foreign trigger refusal, SQL deadline interruption with no source change). **40 Python tests passed.**
- Actual CLI journey on 600 synthetic lines: generated, applied initial batch, previewed 566-row update file, source DB SHA-256 unchanged, then explicit apply produced identical nine projected metrics; separate verify passed; repeating preview projected skipped.
- Patches: src/lakehouse_observability/preview.py, tests/test_preview_safety.py. README should describe strict current schema and deadline.

## SP-05 studio

- Existing tests: 25/25 passed before additional QA.
- P1 integrity reproduced: incomplete quality check dictionary and mismatched config still permitted dashboard release.
- P1 output liveness reproduced: replacing released dashboard with FIFO made request hang; unlimited artifact reads could exhaust memory.
- Isolated fixes: exact eight successful checks, exact config keys/value types, source row-count reconciliation; regular-file reads capped at 8 MiB dashboard / 2 MiB evidence and nonblocking/nofollow where supported; summary and release receipt hashes pinned as well as dashboard and rechecked at serving time. A failed or tampered run does not release a dashboard and previous verified state remains.
- HTTP hardening: exact singleton Host/Origin/token/Content-Length; reject duplicate JSON keys, non-finite numbers, deeply nested malformed JSON, transfer encoding, incomplete requests. Bound 16 request workers; worker-launch failure marks job failed and allows next run.
- Added five security regressions covering those acceptance gates; original mock updated for complete evidence. **30 Python tests passed.**
- Real process + HTTP journey proved loopback API: POST authorized scenario returned 202, worker completed, /dashboard/{id} returned 200, 378 accepted demand rows, two pairs, 9 artifacts and checked local receipt. Unauthorized/invalid routes covered separately in test suite.
- Patches: stockpulse/studio.py, tests/test_studio.py, tests/test_studio_security.py.
- Existing real Chromium studio E2E script could not run independently in this environment: Playwright browser executable absent and system Chromium wrapper points at missing binary. Add its invocation to CI after installing Chromium; parent/CI browser run remains release gate.
- Security boundary is local-only: authentication is origin and CSRF protection for browser writes, not an account/session service denying other processes under the same OS user. No claim of shared-host or public-internet readiness.

## Decision

Conditional pass for local portfolio release **after merging the isolated patches and passing remote CI/browser E2E**. No P0 remains identified in tested local synthetic scope. Cloud execution, cost controls and live Azure reconciliation are separate and not verified by this follow-up.
