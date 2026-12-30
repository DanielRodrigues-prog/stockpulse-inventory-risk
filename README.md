# StockPulse | Inventory Risk Analytics

**An end-to-end industrial data pipeline and policy evaluation lab.** The goal is to answer a practical question: how can a materials team protect availability without carrying inventory that expires before use?

StockPulse generates a reproducible inventory environment, validates incoming demand, stores business-ready SQL marts, simulates competing reorder policies, evaluates whether a risk score identifies future delays, and delivers an offline interactive control room. It is deliberately independent from any employer, production system or proprietary data.

![StockPulse dashboard preview](example/dashboard_preview.png)

**[Live Azure dashboard](https://eventline-portfolio-web-hbe7cahtdycvhuap.chilecentral-01.azurewebsites.net/stockpulse/)** · **[Offline dashboard](example/dashboard.html)** · **[Data dictionary](docs/data_dictionary.md)** · **[Evaluation protocol](docs/methodology.md)** · **[Interview walkthrough (PT-BR)](docs/portfolio_walkthrough.md)**

> Portfolio project for inventory analytics and policy evaluation. All suppliers, sites, item demand, unit costs and inventory balances are synthetic. Monetary figures are model outputs, not savings realized by any company.

## 1 / What it demonstrates

- **Data engineering:** deterministic CSV source data, keyed staging ingestion, SQL-based deduplication, explicit quarantine, completeness/reference checks, reproducible SQLite warehouse.
- **Operations analytics:** first-expiry-first-out allocation, opening-lot and receipt lifecycle, stock and backlog reconciliations, review-cycle ordering, stochastic demand and supplier lead time.
- **Experimentation:** chronological calibration window, common random inputs for paired policy comparisons, 8 replicated scenarios, uncertainty estimates at scenario level instead of treating daily rows as independent.
- **Risk analytics:** causal coverage-gap score assessed against two simple ranking baselines using seven-day forward delay labels and tie-aware ranking metrics.
- **BI:** documented SQL marts, CSV exports for Power BI/Tableau, a self-contained HTML report with site/family filters, risk queue, and scenario-level confidence intervals.
- **Engineering:** runnable CLI, focused unit and integration tests, deterministic smoke workflow in GitHub Actions.

## 2 / Architecture

```mermaid
flowchart LR
    A[Synthetic source data<br/>products · sites · lots · demand · lead time] --> B[CSV staging]
    B --> C[SQLite raw tables]
    C --> D{SQL data quality gate}
    D -->|invalid or duplicate| Q[Rejected demand<br/>reason + source row]
    D -->|valid| E[Curated input tables]
    E --> F[Historical calibration: day 0–83]
    E --> G[FEFO policy simulator: day 84–364]
    F --> G
    G --> H[Inventory and backlog mass balance]
    H --> I[SQL daily, risk and policy marts]
    G --> J[8 paired scenario comparison<br/>7-day risk ranking evaluation]
    I --> K[CSV exports + offline control room]
    J --> K
```

The warehouse and FEFO simulation run locally. The generated static dashboard is deployed to Azure App Service Free F1 (shared portfolio host, Chile Central); Scenario Studio and the pipeline are not hosted or executed on Azure. The deployed HTML is pinned to the public source snapshot `3db9e350029bcf15ff2ba41be15cba237820f4ba`, SHA-256 `197068f9a0d4b251316377b258f95e64ef9fb35fdb389600bf391cf41a42f52d`. The site and site/family filters were tested after deployment on 2026-12-28 (BRT). No additional Azure resources were created for this static publication.

 A production adaptation could replace SQLite staging with Delta or a managed SQL warehouse and orchestrate ingestion with Airflow/Data Factory. Those services are not implemented here.

## 3 / Reproduce

Python 3.10+ (tested with Python 3.12). No API keys, external account, live data feed or server required.

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m stockpulse --out outputs/full
# Optional: run the local JavaScript report contract test (Node.js)
node tests/check_dashboard.mjs outputs/full/dashboard.html
```

A quick smoke run:

```bash
python -m stockpulse --skus 6 --sites 2 --days 63 --training-days 28 --replications 2 --out outputs/smoke
```

Choose a fresh, empty output directory for every run; existing artifacts are never overwritten. Open `outputs/full/dashboard.html` directly in a browser. A previously generated example is also committed in `example/`; download/open the HTML or use a local static server:

```bash
python -m http.server 8000 --directory example
# http://localhost:8000/dashboard.html
```

### Local Scenario Studio (SP-05)

A local browser interface lets you run the same checked synthetic pipeline without editing Python or memorizing command-line parameters:

```bash
python -m stockpulse.studio
# Open the printed URL: http://127.0.0.1:8765/
```

Choose a quick smoke, planning or full portfolio preset, then customize the seed, SKU/site count, total/calibration days and paired scenario count. Select **Run synthetic scenario** to start; the progress indicator tracks completed pairs and artifact creation. The verified dashboard link only appears after data quality, mass balance and saved-artifact checks pass. The most recent verified result in this session stays available after a failed run.

The studio runs entirely on your machine through IPv4 loopback (not LAN or internet). It uses no credentials, uploads, paid services, remote compute or external web assets. Inputs are bounded server-side before any output mutation: 1–60 SKUs, 1–3 sites, 36–365 days, 28+ calibration days, at least eight holdout days, 2–8 paired replications, and a seed from 0 to 2,147,483,647. The cap is 525,600 synthetic SKU-site-day inputs across pairs. The full preset can take several minutes. One simulation worker runs at a time. At most 16 concurrent HTTP request workers are accepted; requests are capped at 2 KiB. Browser write requests require the exact loopback origin and session CSRF token; this is not a multiuser account-based authorization service.

Every accepted run creates a new unique folder under `outputs/studio/` (or `--output-root <directory>`); earlier output files are never reused. A completed folder includes `studio_receipt.json`, which records the checked outcome and SHA-256 digests of the dashboard and summary. Failed or interrupted runs leave diagnostics/partial files in their unique folder, **without a successful studio receipt**. Previous completed folders remain available directly on disk after restarting the studio. Only a successful run from the current session can be opened through the local dashboard route, and a changed dashboard, summary or receipt is refused. Release requires the exact data-quality checklist, matching config, row counts and zero mass-balance violations. Artifact reads are capped at 8 MiB for dashboards and 2 MiB for evidence, and links/special files are refused.

Press Ctrl+C to stop the server; a running simulation is allowed to finish safely. Use `python -m stockpulse.studio --port 0` if the default loopback port is occupied (the chosen URL is printed).

QA: `python -m unittest discover -s tests -p test_studio*.py -v` verifies local HTTP routes, request/parameter guards, real synthetic smoke execution, preservation of prior successful artifacts, and refusal to serve failed/pending/modified dashboards. With Playwright's Chromium installed, `node tests/studio_browser_e2e.cjs` exercises the actual UI through the CLI.

The default run deterministically generates 60 SKUs × 3 centers × 365 days, with 84 calibration days and 281 evaluation days. The database and generated outputs are ignored by git; the compact demo and its measured results are included.

## 4 / Key findings from the default run

| Metric (primary seed 2027) | Fixed reorder | Expiry-aware challenger |
|---|---:|---:|
| Immediate unit fill rate | 94.41% | 91.57% |
| New units delayed | 10,437 | 15,745 |
| Expired units | 1,280 | 1,286 |
| Expiry cost (synthetic BRL) | 277,010.66 | 278,184.62 |
| Decision cost proxy (synthetic BRL) | 649,551.71 | 655,146.24 |
| Demand units, both policies | 186,764 | 186,764 |

**Data checks:** 65,703 raw demand records, 65,700 accepted, 3 quarantined (negative quantity, unknown SKU and duplicate key). All 8 automated quality checks passed. The 101,160 policy/SKU/site/day records reconcile with zero inventory or backlog mass-balance violations.

Across eight independent synthetic seeds, mean fill was **94.57%** (fixed) versus **91.19%** (challenger). Mean paired difference in service was **−3.38 percentage points** (95% scenario-bootstrap interval −3.71 to −3.06 pp). Mean paired decision cost proxy increased **BRL 14,959** (interval BRL 11,159–18,356).

**Decision: do not deploy the challenger as implemented.** The fixed policy was better in this experiment. Short-window adaptation can react to noise and increase delay; discounting quantities approaching expiry did not materially reduce cost. A real improvement would require refining the forecast and jointly calibrating service and waste objectives, then testing that change on fresh, held-out scenarios. This is an experimental result, not a generalized claim about inventory policy.

### Forward-looking risk ranking

For the fixed policy in the primary seed, 49,320 SKU/site/day snapshots have a complete seven-day forward label and 12.27% contain a future delay event. The simple inverse-stock-days baseline was the strongest observed ranking:

| Score | Average precision | ROC-AUC | Precision at top 10% |
|---|---:|---:|---:|
| Inverse stock days | 0.663 | 0.935 | 0.693 |
| Current backlog | 0.341 | 0.646 | 0.420 |
| Coverage gap | 0.280 | 0.625 | 0.378 |

The dashboard therefore defaults to reviewing low stock days under the fixed policy, while retaining the alternative coverage gap to inspect its failure modes. These are descriptive results from synthetic data; the next experiment must validate the selected ranking on unseen data before deployment.

The zero-leakage test changes future demand and lead-time realizations after a cutoff and verifies that all earlier outputs remain unchanged.

## 5 / SQL and BI handoff

The primary scenario is saved in `outputs/full/warehouse.sqlite`. SQL files are intentionally versioned in `stockpulse/sql/`.

Example: compare family-level fill and waste without averaging percent values at incompatible grains.

```sql
SELECT policy, family,
       ROUND(100.0 * SUM(immediate_units) /
             NULLIF(SUM(demand_units), 0), 2) AS fill_pct,
       ROUND(SUM(expiry_cost_brl), 2) AS expiry_loss_brl
FROM mart_daily
GROUP BY policy, family
ORDER BY family, policy;
```

Open `bi_exports/mart_daily.csv` in Power BI or Tableau. The chart must compute a ratio of aggregate immediate units to aggregate demand, not a simple average of daily fill rates. `mart_risk_snapshot.csv` contains last-day risk by policy/SKU/site; `mart_policy.csv` contains whole-scenario measures. See [data dictionary](docs/data_dictionary.md).

## 6 / Repository guide

```
stockpulse/
  config.py          Reproducible scenario assumptions
  generate.py        Synthetic source-event generator
  pipeline.py        SQLite load + quality gates
  simulate.py        FEFO and causal ordering policies
  risk.py            Forward risk-validation protocol
  report.py          Offline HTML and matplotlib preview
  __main__.py        Pipeline CLI
  sql/               Curated ingestion and business marts
tests/               Unit and end-to-end verification
docs/                Data contracts, experiment details and walkthrough
example/             Reproducible default-run report and metrics
.github/workflows/   Automated pipeline checks
```

## 7 / Constraints and next steps

- Demand, supplier reliability, stock costs, cost proxies and opening stock are synthetic assumptions; the scenario design is not calibrated to real manufacturing data.
- Purchase order lead times are simulated with common random potential draws and become known only after ordering. No partial receipts, cancellations, return flows, substitutions, inter-site transfers or supplier capacity constraints are modeled.
- The decision cost is the sum of expiry waste, daily holding cost, delayed-unit penalty and order setup cost. It excludes future purchase liabilities, expedited freight, contractual penalties and stockout duration.
- The paired bootstrap has only eight scenarios. The interval quantifies this simulation's scenario variation; it is not a population estimate for factories.
- Scores are rankings, not calibrated risk probabilities. Future seven-day labels overlap in time and should not be treated as independent rows.
- A genuine next version would calibrate priors with approved real historical data, tune candidate policies on separate scenarios, validate on new seeds, add supplier constraints, and test controlled rollout with business-approved KPIs.

---

**Resumo em português:** laboratório de engenharia de dados e inteligência de estoque industrial. Gera dados sintéticos, constrói uma camada SQL auditável, simula a regra FEFO e compara políticas de reposição com testes reproduzíveis. O resultado negativo da política candidata é mantido deliberadamente: o valor do projeto está em medir, explicar e evitar uma decisão ruim, não em inventar uma economia.

## Product management & release quality

- [Product requirements and acceptance criteria](docs/product_requirements.md)
- [Portfolio product strategy](docs/product_suite_strategy.md)
- [Release handoff and QA gates](docs/product_release_gate.md)
- [Independent QA findings and evidence](docs/qa_release_report.md)
- [Independent QA follow-up on local workflows](docs/qa_release_followup.md)
- [Release manager risk register and go/no-go gates](docs/release_management.md)
- [v0.3 release manager checkpoint](docs/release_manager_v03.md)
- [PO acceptance for local Scenario Studio](docs/p1_acceptance_note.md)

These documents distinguish shipped capabilities from proposed backlog; the product-ready decision depends on verified acceptance and deployment evidence.
