# Development and testing

[Overview](../README.md) · [Data definitions](DATA.md) · [Deployment](DEPLOYMENT.md)

## Local setup

Use Python 3.12, Node.js 24 and a fresh project directory. Open PowerShell in the directory that contains `server` and `web`. Start with a clean environment, free of production database variables. The commands below use [uv](https://docs.astral.sh/uv/) for Python. You can also use `py -3.12 -m venv .venv` for the first command.

```powershell
uv venv --python 3.12 --seed .venv
.venv/Scripts/python -m pip install -r requirements-dev.lock
npm.cmd --prefix web ci
npm.cmd --prefix web run build
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:APP_ENV = "development"
$env:APP_MODE = "showcase"
$env:DATABASE_URL = "sqlite:///showcase.db"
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
| Delivery | Vercel, Neon PostgreSQL, multi-stage Docker image, Compose, GitHub Actions, pytest, Ruff, ESLint, Prettier and Playwright |

## Verification

Run these checks in another terminal with Chrome installed. The commands assume the local server is on port 8000. Set `$env:ABO_TEST_PORT` to your port if it differs. When uv created the environment without pip, use `uv pip check` for the first check.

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

The synthetic audit compares independently computed totals with authenticated API responses over six windows. It also checks daily series, product values and forecasts. The results are written to `private/synthetic-audit/`. Consistency within a snapshot cannot establish ledger completeness, physical stock or delivery status.

The [CI workflow](../.github/workflows/ci.yml) runs on pushes and pull requests to main.

## Interface

The gold 6 curves around a rising star, echoing the seal on the supplied brief. Use the standalone mark for the browser icon, the bilingual lockup in navigation and sign-in. The fine gold arcs repeat the sweep of the mark. Do not stretch the mark or recolor status indicators for decoration.

IBM Plex Sans Arabic for interface text and Inter for aligned Latin digits. Right-aligned reading order. Isolate numeric runs, identifiers and dates. Use white paper panels on a pale neutral canvas, with a dark navy navigation rail. Teal means current series, dashed gold means comparison. Patterns, labels, signs and icons accompany colors. Use restrained tints behind line icons, one navy primary action, subtle borders and small elevation. CSS variables in tokens.css own the palette and rhythm.

The right rail groups overview, sales, inventory, customers and suppliers above reports, planning and oversight. A persistent search, account menu and notification shortcut sit above the page title and local filters. The executive view leads with four comparable metrics, then trend and composition, then detail and actions. Chronological axes advance left to right. Navigation condenses on tablets, then becomes a modal drawer. Mobile uses paired metrics, full-width charts and reflowing records. Respect reduced motion and visible keyboard focus.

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
```

## Original offline evaluation

In the original offline evaluation, the 21-day mean won on four earlier weekly windows. On the final seven days its **WAPE was 65.49%**, while the simple last-day baseline achieved **49.61%**. Lower is better. WAPE divides the sum of absolute daily errors by total observed billed value. The single holdout provides weak evidence for future purchasing decisions. The original source and internal reports remain private. The included generator exercises the same methods with different figures.
