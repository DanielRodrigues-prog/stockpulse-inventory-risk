# Independent QA release report — Eventline / StockPulse

## Scope and evidence

Audit conducted against isolated source snapshots corresponding to the verified public commits Eventline `efc7f69c422567881abb1d16ec0cdf223817b650` (baseline CI run 52417797578) and StockPulse `323d857b5c6eaa8ec1972a1f5dc96682773537d9` (baseline CI run 52416109476). Baseline remote CI was independently verified by the coordinating engineer. QA was performed without provisioning any cloud resource.

Local Python 3.12, actual CLI and installed packages were exercised. The new regression code was tested in isolated workspaces, not claimed as remote CI until merged and run. Node checks used a minimal DOM contract, not real Chromium; browser E2E is a separate team gate.

## Eventline

| Finding | Priority | Reproduction before QA | After isolated fix |
|---|---|---|---|
| Invalid escaped Unicode and numeric exponent overflow could abort an entire batch or pass parser | P1 ingestion availability | Lone surrogate in event ID produced UnicodeEncodeError and rollback | Strict canonical UTF-8/finite JSON validation; good neighbors commit, bad bytes quarantine |
| Missing alias registry silently passed reconciliation | P1 audit correctness | Delete alias registry; verify returned [] | Registry/source/version linkage and canonical payload checks detect |
| Tampering raw preserved bytes or coordinated Silver/Gold edits silently passed verification | P1 lineage integrity | Same-length quantity byte modification; verify returned [] | Recompute exact batch SHA/byte length and line sequence; compare raw payload with registry + Silver fields |
| Concurrent writer caused inconsistent report and false green reconciliation | P1 BI correctness | Insert between count and mart reads: count=1, mart=2, green | Reader transaction pins one consistent snapshot across JSON, CSV and verify |
| Existing generator directory could be overwritten or unrelated JSONL mixed into synthetic demo | P1 preservation/privacy | Generator used write/truncate; demo checked only warehouse file | Require new empty directories and exclusive source file creation |
| Corrupt report CLI returned success and Parquet could export bad marts | P1 release correctness | Mutate mart, report exit 0 | Report exits 1 with diagnostic output; Parquet export refuses until reconciled |
| Read verification could alter journal mode and inadvertently commit caller transaction | P2 side-effect/consistency | Connect unconditionally sets WAL | Read-only URI for CLI reads; nested read transactions do not commit caller work |

### Local acceptance evidence

- Original 18 + new 11 backend tests = **29 passing**.
- Original 10 + new 1 Azure stage/guard tests = **11 passing**. These are Python client/guard simulations, **not T-SQL or cloud integration tests**.
- 3 existing Node dashboard-contract tests pass.
- CLI 1,200-line run: 3,579 Bronze, 3,401 Silver, 40 quarantined, 138 duplicates, 56 stale, 316 marts, four hash-identical replays skipped, reconciliation pass.
- CLI full 6,000-line default run: 17,926 Bronze, 17,038 Silver, 197 quarantined, 691 duplicates, 302 stale, 435 marts, four replays skipped, reconciliation pass.
- Full local run observed ~3.28s, separate deep verification ~1.10s in this environment, not a capacity or SLA claim.
- Optional Parquet export actually produced all 13 snapshots from the reconciled warehouse.
- Built and installed package offline from local build backend; from /tmp ran installed module, verified 20 lines/57 deliveries/4 skipped replays and dashboard output.

### Exact patch files

Included paths: `src/lakehouse_observability/{contracts,pipeline,report,cli,generator}.py`, `tests/test_qa_regression.py`, `cloud/tests/test_qa_cloud_contract.py`; selectively merge README wording on empty dirs and consistent read. Dashboard HTML/JS template was not modified.

### Remaining Azure release gates

The local safety fixes cover the Python staging contract used by Azure; the T-SQL verifier still does not independently reproduce local raw-byte manifest hashing/canonical payload checks. Its multi-query cloud snapshot is not independently tested under concurrent writers. These are **P1 parity requirements before cloud production approval**, not claims of proven defects in live service. T-SQL compile/run, actual exact resource free configuration, Microsoft Entra/ODBC connectivity, read/write permission scope, SQL parity on adversarial inputs and static hosting are unverified. Do not provision or release without explicitly approved free-target integration and observed cloud reconciliation.

## StockPulse

| Finding | Priority | Before QA | After isolated fix |
|---|---|---|---|
| Output rerun deleted existing warehouse and overwrote artifacts | P1 destructive output | Existing SQLite path unlinked automatically | Require new empty output directory; prior content unchanged |
| Generated CSV was not read back into primary ingestion; direct reingest could replace raw tables before failing on derived tables | P1 data pipeline reproducibility/preservation | Raw staging was written but primary used in-memory frames; repeated ingest could partially overwrite | Primary explicitly reads staged CSV; source/warehouse must be new and empty |
| Invalid/missing dates, nonintegral dates/quantity, lead times or stock lots could bypass data quality or be truncated | P1 data integrity | NULL SQL comparison and integer casts not comprehensive | Preserve raw tokens, quarantine invalid event rows; validate master type/grain/reference before load; check opening-pair coverage and store failed DQ checks |
| Future label grouping ignored scenario seed when multiple seeds were passed together | P1 analytical correctness for general API | Cross-scenario lookahead contamination | Group on seed×policy×SKU×site; no label for incomplete horizon; mixed scenario metrics equal independent evaluations |
| Unescaped dynamic risk table/quality reason text could become HTML in a fixture | P1 output injection | Interpolated raw fields directly into innerHTML | Escaped five HTML metacharacters; JSON stays script-bounded; malicious fixture is rendered as inert text |

### Local acceptance evidence

- Original 11 + new 9 backend tests = **20 passing**.
- Existing Node dashboard contract + new malicious fixture Node contract pass.
- Full 8-pair default run through **actual CSV ingestion**: 65,700 accepted events; 3 quarantined; 101,160 policy-day facts; zero conservation failures.
- Exact equality against published example across data quality, primary metrics, paired differences, risk validation, scenario means and mass-balance violations.
- Installed local wheel from /tmp, generated 3 SKU ×2 sites ×63-day smoke report (378 clean source events, 420 policy-day facts) successfully; bundled SQL and report resources available.
- Holdout primary fill: fixed 94.41%, challenger 91.57%; no deployment recommendation or real company savings claim.

### Exact patch files

Included paths: `stockpulse/{pipeline,generate,__main__,risk}.py`, `stockpulse/sql/curate.sql`, `tests/test_qa_regression.py`, `tests/check_dashboard_security.mjs`. Merge only the JS escaping helper and dynamic value escaping in `stockpulse/report.py` if browser team edits overlap. Regenerated safe static example: `example/dashboard.html`; JSON outcome is unchanged. Add Node security check to CI using generated smoke dashboard.

## Release recommendation

**Conditional pass for local portfolio release** after merging independent QA changes, reviewing the exact diff and rerunning CI plus the coordinator's real browser checks. No P0 finding identified in tested local synthetic scope. Do not present either project as validated production cloud infrastructure. A subsequent product-grade milestone should include reproducible cloud integration, larger-volume/concurrency testing, and explicit operational reliability and cost gates.

## Integration note

The release candidate includes operational triage and policy/risk guidance, a responsive layout, and real-browser tests. Local QA and GitHub Actions results are distinct. The release is not a production or Azure deployment sign-off; consult the latest run on the target repository.
