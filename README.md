<div align="center">
  <img src="docs/images/abo-setta.svg" width="100%" alt="Abo Setta · أبو ستة — Business Intelligence">

  <p><strong>Which branches drove sales this month? Which customers came back?</strong></p>
  <p>Abo Setta turns invoices, payments and inventory records into an Arabic dashboard. Follow a monthly total down to individual invoices, compare branches and check how well a sales forecast held up.</p>
  <p lang="ar" dir="rtl">قارن أداء الفروع، وتابع العملاء العائدين والأصناف التي نفدت. افتح أي مؤشر لمراجعة الأرقام وطريقة حسابه.</p>

  <img src="docs/images/showcase-dashboard.png" width="100%" alt="June sales, invoice volume, branch distribution, top products and alerts">

  <h2><a href="https://hvia-abosetta.vercel.app/">Live Demo</a></h2>
</div>

## Explore the dashboard

Sign in to follow the June 2025 sales cycle using synthetic data. Start with the branch chart and select a branch to filter the dashboard.

| Area | What you can do |
| --- | --- |
| **Sales & payments** | Compare two periods, open invoices and see how billed value differs from receipts. |
| **Customers** | Group accounts by how recently they bought, how often they ordered and how much they spent. |
| **Products & inventory** | Rank products by sales value and filter the latest stock balances for low or depleted items. |
| **Suppliers** | Inspect purchase volume and see how much spending goes to the largest vendors. |
| **Planning** | Compare the seven-day forecast with a simple baseline and inspect its error on a held-out week. |
| **Data quality** | Review missing branch assignments, incomplete costs and the records behind each alert. |

<details>
<summary><strong>Mobile preview</strong></summary>
<br>
<p align="center"><img src="docs/images/showcase-mobile.png" width="310" alt="Arabic dashboard on mobile"></p>
</details>

## From source data to a report

Python validates each import and stores monetary values in integer piastres. FastAPI calculates the reports for the selected dates and branch. React and TypeScript display them in a right-to-left interface with interactive charts.

<p align="center">
  <code>React 19</code> <code>TypeScript</code> <code>Python 3.12</code> <code>FastAPI</code> <code>PostgreSQL</code> <code>SQLite</code> <code>pytest</code> <code>Playwright</code>
</p>

The audit compares **415 aggregate results** across six reporting windows with independent calculations. Forecast evaluation uses earlier weeks to select a method and reserves the final week for testing. The forecast is exploratory.

## Run locally

Use **Python 3.12** and **Node.js 24**. Open Windows PowerShell in a fresh project folder.

```powershell
$env:APP_ENV = "development"
$env:APP_MODE = "showcase"
$env:DATABASE_URL = "sqlite:///showcase.db"
.\start.ps1
```

Open `http://127.0.0.1:8000` and sign in as `admin`. The first run creates your local password in `private/showcase-password.txt`. Press **Ctrl+C** to stop the server.

[Setup for other platforms](docs/DEVELOPMENT.md#local-setup) · [Metric definitions](docs/DATA.md) · [Tests](docs/DEVELOPMENT.md#verification) · [Deployment](docs/DEPLOYMENT.md)
