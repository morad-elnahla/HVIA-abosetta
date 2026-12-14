<div align="center">
  <img src="web/public/mark.svg" width="80" alt="Abo Setta">
  <p><strong>HVIA abosetta</strong></p>
  <h1>Abo Setta — Business Intelligence &amp; Data Science Platform</h1>
  <p>An Arabic-first dashboard for understanding invoices, customer behavior and the limits of a sales forecast.</p>
  <p>
    <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-306998?logo=python&amp;logoColor=white">
    <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-087E72?logo=fastapi&amp;logoColor=white">
    <img alt="React and TypeScript" src="https://img.shields.io/badge/React-TypeScript-175996?logo=react&amp;logoColor=white">
    <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-17-336791?logo=postgresql&amp;logoColor=white">
    <a href="https://github.com/morad-elnahla/HVIA-abosetta/actions/workflows/ci.yml"><img alt="Release verification" src="https://github.com/morad-elnahla/HVIA-abosetta/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  </p>
  <p><a href="https://hvia-abosetta.vercel.app/">Live showcase</a> · <a href="#quick-start">Quick start</a> · <a href="#architecture">Architecture</a> · <a href="#analytical-methods">Methods</a> · <a href="#verification">Verification</a> · <a href="#scope-and-deployment">Deployment</a> · <a href="#arabic">العربية</a></p>
</div>

![Executive dashboard with the branch mix, daily trend and a comparison period](docs/images/showcase-dashboard.png)

*June 2025 in the deterministic showcase. Every screenshot comes from the running application with invented accounts, products and transactions.*

## The question behind the project

A manager opens two reports for the same month. One adds the payments attached to that month's invoices. The other adds receipts dated that month. Why do the totals differ? A deposit received before invoicing or an installment paid next month changes the answer.

This internship project follows that question from a nested operational export to the Arabic report a manager sees. The pipeline preserves invoice and receipt dates, checks monetary totals to the piastre and keeps unassigned branches visible. A manager can open a transaction, compare periods, inspect the assumptions behind a metric or export a filtered CSV.

<a id="arabic"></a>
<div dir="rtl" lang="ar">

### نبذة عن المشروع

أبو ستة مشروع تدريبي يجمع هندسة البيانات وتحليل الأعمال وتطوير تطبيقات الويب. يتيح متابعة المبيعات والمشتريات والمخزون وسلوك العملاء بواجهة عربية من اليمين إلى اليسار. يفصل بين قيمة الفاتورة والدفعات وتاريخ التحصيل، ويوضح متى تكون البيانات غير كافية لحساب الربح أو الاعتماد على التوقع. جميع لقطات العرض مبنية على بيانات اصطناعية.

</div>

## What you can explore

| Area | Questions the report answers |
|---|---|
| Executive dashboard | How did billed value, invoice count, average value and attached payments change? Which branches recorded them? |
| Sales and financial KPIs | How do discounts, returns, expenses, receipt dates, excess payments and account types affect the totals? |
| Customers | Which accounts returned on another day? What was their RFM segment and how long could each cohort be followed? |
| Suppliers and importers | Which vendors account for the most purchase spend? How much was invoiced to those same parties as sales? |
| Products and inventory | Which line names contribute most value? Which tracked catalog positions have nonpositive balances? |
| Forecast and alerts | How did four simple methods compare? Which large transactions, coverage gaps or concentration rules need review? |
| Data quality | Which records were accepted, which fields were missing and when was the snapshot loaded? |

<details>
<summary><strong>See customer, forecast and mobile views</strong></summary>

![Customer purchase frequency and repeat-day rates](docs/images/showcase-customers.png)

*The bars use registered accounts. Repeat purchase rates use active accounts.*

![Seven-day billed-value projection and error metrics](docs/images/showcase-forecast.png)

*The forecast view shows a holdout error and a descriptive daily range. Its synthetic results differ from the historical evaluation below.*

<p align="center"><img src="docs/images/showcase-mobile.png" width="330" alt="Arabic right-to-left mobile sales dashboard"></p>

</details>

## Quick start

Use a fresh checkout with Git access to the private repository, Python 3.12 and Node.js 24. These PowerShell commands use [uv](https://docs.astral.sh/uv/) to create a virtual environment. Standard `py -3.12 -m venv .venv` also works with an installed Python 3.12. Start with no inherited database or production variables.

```powershell
git clone https://github.com/morad-elnahla/HVIA-abosetta.git
Set-Location HVIA-abosetta
uv venv --python 3.12 --seed .venv
.venv/Scripts/python -m pip install -r requirements-dev.lock
npm.cmd --prefix web ci
npm.cmd --prefix web run build
Copy-Item .env.example .env
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m alembic check
.venv/Scripts/python -m server.cli showcase
.venv/Scripts/python -m uvicorn server.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the local dashboard](http://127.0.0.1:8000). Sign in as **admin** with the random password saved locally in `private/showcase-password.txt`. Keep the password private. Repeating the showcase command retains the existing snapshot and account. It refuses to replace a different dataset. The showcase uses `showcase.db` by default, separately from the operator database.

On macOS or Linux, use `.venv/bin/python`, `npm`, `cd` and `cp` in place of their Windows equivalents. For frontend development, run `npm --prefix web run dev` alongside FastAPI. Vite proxies the API to port 8000.

## Architecture

```mermaid
flowchart LR
    SRC["Private v4 export"] --> V["Schema and financial validation"]
    DEMO["Deterministic generator"] --> V
    V --> ETL["Transform and load in one transaction"]
    ETL --> PG[("PostgreSQL or local SQLite")]
    PG --> READ["SQLAlchemy snapshot"]
    READ --> API["FastAPI · authenticated requests"]
    API --> KPI["Reporting period and KPIs"]
    KPI --> SEG["Customers, cohorts and ABC"]
    KPI --> FC["As-of replay and forecasting"]
    KPI --> AL["Review rules and outliers"]
    KPI --> R["JSON responses"]
    FC --> R
    AL --> R
    SEG --> R
    R --> UI["React dashboard · Arabic RTL"]
    SRC -.-> AUD["Independent source calculations"]
    DEMO -.-> AUD
    R -.-> AUD
```

The two data inputs are separate operating modes. The deployed showcase accepts only the generated snapshot. On Vercel, the CDN serves the Vite build and the FastAPI function handles authenticated reports at the same origin. The Docker image serves both from FastAPI. A process checks the active import generation on each report and reuses that generation in memory. The database retains session hashes and normalized facts.

| Layer | Implementation |
|---|---|
| Interface | React 19, TypeScript, Vite, React Router, TanStack Query, Radix UI, Tailwind CSS and Recharts |
| API and authentication | Python 3.12, FastAPI, Uvicorn, Argon2 and server-side sessions |
| Storage | PostgreSQL through psycopg 3, SQLAlchemy Core, Alembic and local SQLite |
| Analytics | Python Decimal, statistics, collections and date utilities with Africa/Cairo time handling |
| Delivery | Vercel, Neon PostgreSQL, multi-stage Docker image, Compose, Render Blueprint, GitHub Actions, pytest, Ruff, ESLint, Prettier and Playwright |

## Analytical methods

1. **Profile and reconcile.** Profile field types, duplicates, missing values, document relationships, date coverage and amount distributions. Check quantities, invoice arithmetic and payment identifiers. Store money as integer piastres and retain the import digest and transformation version.
2. **Define the population.** Filter both comparison periods consistently. Count eligible non-cancelled, non-draft invoices. Separate attached payments, dated receipts, returns and expenses. Missing denominators suppress ratios.
3. **Describe customer behavior.** RFM uses days since the last observed invoice through the reference date, invoice count and billed value in the window. Fixed thresholds avoid unstable quantile bins. Measure repeat days separately. A retention window contributes only after its follow-up period is complete.
4. **Measure concentration.** Rank normalized line names by pre-discount value. ABC bands use the cumulative share before each tied group, with boundaries at 80% and 95%. A label can have several spellings and does not guarantee a catalog match.
5. **Test forecasts.** Reconstruct invoice versions available at each forecast origin. Compare the last day, trailing 7- and 21-day means and simple exponential smoothing. Walk forward in seven-day blocks. Reserve the last week for testing and report MAE, RMSE and WAPE.
6. **Flag for review.** Screen large transactions above Q3 + 3 × IQR within sufficiently populated account groups. Keep data-quality and operational rules distinct from statistical screens. Each flag includes evidence, an action and a limitation.
7. **Verify independently.** Separate Python calculations reconstruct results directly from source records and compare them with authenticated API responses, including branch windows and time-based forecasts.

### A result worth keeping in the portfolio

In the original offline evaluation, the 21-day mean won on four earlier weekly windows. On the final seven days its **WAPE was 65.49%**, while the simple last-day baseline achieved **49.61%**. Lower is better. WAPE divides the sum of absolute daily errors by total observed billed value. The single holdout provides weak evidence for future purchasing decisions. The original source and internal reports remain private. The included generator exercises the same methods with different figures.

See the [metric dictionary and validation rules](DATA.md) for assumptions, denominators and unavailable measures.

## Docker

Use Docker Desktop or Docker Engine with Compose. In a fresh checkout, supply a unique local database password through your shell. Retain that secret for future use with the same volume.

```powershell
$env:APP_MODE = "showcase"
$env:POSTGRES_PASSWORD = [guid]::NewGuid().ToString("N")
docker compose up --build -d
docker compose exec app python -m alembic check
docker compose exec app python -m server.cli showcase
```

Wait for Compose to finish starting the API before checking migrations. The first PostgreSQL showcase initializer prompts for a new operator password. Use 14–256 characters. Open [the Compose service](http://127.0.0.1:8080) as **admin**. Stop with `docker compose down`. Compose keeps PostgreSQL internal and uses development cookies on loopback. The production image expects a TLS PostgreSQL connection and HTTPS at the edge.

## Verification

Run these commands from the root in the showcase checkout. Keep the local service running for Playwright and install Google Chrome.

```powershell
.venv/Scripts/python -m pip check
.venv/Scripts/ruff check api server migrations tests audit
.venv/Scripts/ruff format --check api server migrations tests audit
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m audit.run --synthetic
npm.cmd --prefix web run lint
./web/node_modules/.bin/tsc.cmd --noEmit -p web
npm.cmd --prefix web run build
$env:ABO_TEST_MODE = "showcase"
npm.cmd --prefix web test
```

Release verification passed **29 pytest tests** and **12 Chrome tests**, covering viewports from 390 to 1440 pixels. The synthetic audit matched **415 aggregate comparisons** across six windows plus daily and product checks. Its three JSON outputs stay under `private/synthetic-audit/`. Agreement with an export establishes computational consistency. External evidence is still required for ledger completeness, physical stock and delivery status.

[Release verification](.github/workflows/ci.yml) runs on pushes and pull requests to main with read-only repository permissions. Check the [actual runs](https://github.com/morad-elnahla/HVIA-abosetta/actions) for remote results.

## Project structure

```text
server/         FastAPI, authentication, ETL, warehouse and analytical services
audit/          Source profiling and independent API and forecast verification
migrations/     Alembic revisions
tests/          Python unit and integration tests
web/src/        Arabic React application
web/tests/      Browser scenarios
docs/images/    Screenshots from the synthetic showcase
.github/        Release verification workflow
Dockerfile      Node build and non-root Python runtime
compose.yaml    Local PostgreSQL and application
api/index.py    Production entry point for synthetic reports on Vercel
vercel.json     Regional function, security headers and browser routes
render.yaml     Alternative single-service Docker configuration for Render
```

## Scope and deployment

- **Implemented and locally tested** — authenticated reports, synthetic initialization, ETL, analytics and the production container against TLS-enabled PostgreSQL 17.
- **[Live training showcase](https://hvia-abosetta.vercel.app/)** runs on Vercel Hobby with an isolated Neon Free database in Frankfurt. The sign-in page is public. The operator signs in privately to demonstrate the generated data.
- **[Container option](DEPLOY_RENDER_NEON.md)** documents the Docker setup for Render. The live instance uses Vercel.

### Vercel setup

1. Prepare a dedicated database and initialize it once using [the Neon setup and migration steps](DEPLOY_RENDER_NEON.md#1-prepare-an-isolated-database). Keep migration credentials outside Vercel.
2. In the intended personal Hobby team, connect the private GitHub repository at its root. Use the Other preset. The production branch is `main`. GitHub Actions runs the verification suite independently of Vercel.
3. In **Production** set `APP_ENV=production` and `APP_MODE=showcase`. Store `DATABASE_URL` as a sensitive variable using the pooled Neon connection for a restricted role, with `sslmode=verify-full`. The role needs SELECT on the warehouse and accounts, with SELECT, INSERT and DELETE on sessions. Never use a browser-facing variable for this value. Preview deployments have no production database access.
4. Deploy after setting the variables. [vercel.json](vercel.json) runs the locked frontend install and Vite build, publishes only `web/dist` as static assets, and routes `/api/*` and `/health` to [the Python entry point](api/index.py). A deployment does not migrate or seed the database.
5. Verify [health](https://hvia-abosetta.vercel.app/health), unauthenticated denial on `/api/report`, sign-in, `synthetic: true` in the quality response, a refreshed deep link and session revocation after logout. Use the project's own origin for a separate deployment.

The system reads snapshots without live POS synchronization. Incomplete delivery status, missing sales costs and weak product links limit completed-order, margin, turnover and replenishment calculations. Small cohorts limit retention estimates. The showcase is for exploring the implementation. Keep it isolated from private operational stores.

[Design notes](DESIGN.md) · [Data definitions](DATA.md) · [Vercel setup](#vercel-setup) · [Render guide](DEPLOY_RENDER_NEON.md)
