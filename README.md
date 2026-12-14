<div align="center">
  <img src="web/public/mark.svg" width="72" alt="">
  <h1>أبو ستة &nbsp;·&nbsp; Abo Setta</h1>
  <p><b>HVIA &nbsp; / &nbsp; Business Intelligence</b></p>
  <p dir="rtl" lang="ar">تابع المبيعات والمخزون وسلوك العملاء. اختَر فرعًا وفترة، وافتح أي مؤشر لفهم طريقة حسابه.</p>
  <p>
    <a href="https://hvia-abosetta.vercel.app/"><strong>Open live dashboard &nbsp; ↗ &nbsp; افتح لوحة التحكم</strong></a>
  </p>
  <p><a href="https://hvia-abosetta.vercel.app/">hvia-abosetta.vercel.app</a> &nbsp; · &nbsp; <a href="#run-locally">Run locally</a> &nbsp; · &nbsp; <a href="docs/DATA.md">Metric guide</a></p>
  <a href="https://hvia-abosetta.vercel.app/"><img src="docs/images/showcase-dashboard.png" width="100%" alt="Arabic executive dashboard comparing billed sales and invoice counts across branches"></a>
</div>

The live demo requires sign-in and uses generated transactions. You can also run the same dataset locally with your own login.

## A quick tour

| Start here | Try this |
| --- | --- |
| **Sales** | Select a branch on the chart. Compare the last seven days with the previous week. |
| **Customers** | Open an account to see repeat purchases and the customer’s segment. |
| **Inventory** | Filter for items with no stock and inspect the latest recorded balance. |
| **Forecast** | Compare prediction errors with the last-day baseline before using an estimate. |

<details>
<summary>See the mobile dashboard</summary>
<br>
<img src="docs/images/showcase-mobile.png" width="320" alt="Dashboard and daily sales on mobile">
</details>

## Run locally

Use **Python 3.12** and **Node.js 24**. From a fresh project folder, run these commands in Windows PowerShell.

```powershell
$env:APP_ENV = "development"
$env:APP_MODE = "showcase"
$env:DATABASE_URL = "sqlite:///showcase.db"
.\start.ps1
```

Open [localhost:8000](http://127.0.0.1:8000). The local username is `admin`. The first run generates a password in `private/showcase-password.txt`. Press **Ctrl+C** to stop the server.

[Manual setup for Windows, macOS and Linux](docs/DEVELOPMENT.md#local-setup) · [Run the tests](docs/DEVELOPMENT.md#verification)

## How it works

FastAPI validates the data and calculates the metrics. React and TypeScript render the Arabic interface. The local demo uses SQLite. The hosted version runs on Vercel with Neon PostgreSQL.

[Architecture](docs/DEVELOPMENT.md#architecture) · [Data and forecasts](docs/DATA.md) · [Deployment](docs/DEPLOYMENT.md) · [CI results](https://github.com/morad-elnahla/HVIA-abosetta/actions)
