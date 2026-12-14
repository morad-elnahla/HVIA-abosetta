<div align="center">
  <img src="docs/images/abo-setta.svg" width="100%" alt="Abo Setta · أبو ستة — Business Intelligence">

  <p><strong>Which branches drove sales this month? Which customers came back?</strong></p>
  <p>Abo Setta is an Arabic dashboard for tracking sales, repeat purchases and inventory across branches.</p>
  <p dir="rtl" lang="ar">قارن أداء الفروع، وتابع العملاء العائدين، وراجع الأرقام من إجمالي المبيعات حتى تفاصيل الفاتورة.</p>

  <p><img src="docs/images/stack.svg" width="568" alt="React · TypeScript · Python · FastAPI · PostgreSQL"></p>

  <p><img src="docs/images/showcase-dashboard.png" width="100%" alt="June sales, invoice volume, branch distribution, top products and stock alerts"></p>

  <a href="https://hvia-abosetta.vercel.app/"><img src="docs/images/live-demo.svg" width="232" alt="Live Demo"></a>
  <p><sub>Sign in to explore the dashboard with synthetic data.</sub></p>
</div>

## Project highlights

The demo spans **84 days** and three branches. Invoices without a branch stay visible. In June 2025, **202 sales invoices** totaled **EGP 176,438**. Select a branch in the chart, then open **تحليل المبيعات** to inspect its invoices.

| June 2025 | What the records show |
| --- | --- |
| **Customers** | 40 of 47 active customers bought on more than one day. |
| **Products** | 21 of 36 product names accounted for 80.01% of sales line value. |
| **Suppliers** | The three largest vendors supplied 43.77% of purchase value. |
| **Inventory** | The latest snapshot flagged four depleted items and one low-stock item. |

<details>
<summary><strong>Why do two June payment totals differ by EGP 298?</strong></summary>

June invoices carry **EGP 151,260** in payments. Receipts dated in June total **EGP 151,558**. One view groups payments by invoice date and the other by payment date. A payment made in June against a May invoice appears only in the second view.

Billed sales exclude drafts and cancellations. They include eligible invoices even when delivery or payment remains unconfirmed. [See the KPI definitions](docs/DATA.md#kpi-dictionary).

</details>

<details>
<summary><strong>Project gallery</strong> · Customer analysis, sales forecast and mobile dashboard</summary>

### Customer analysis

The first chart counts all 48 registered customers. The repeat-day rate uses the 47 customers who bought during the month.

![Purchase frequency and repeat-day rates in the June demo](docs/images/showcase-customers.png)

### Seven-day sales forecast

Hover over the chart to inspect a date. The panels underneath explain how the model was selected and how much its daily estimates missed by.

![Sales history, seven-day forecast and daily error](docs/images/showcase-forecast.png)

### Mobile dashboard

<p align="center"><img src="docs/images/showcase-mobile.png" width="310" alt="Right-to-left mobile dashboard with branch filters and sales comparison"></p>

</details>

## System architecture

Python validates each snapshot before loading it into PostgreSQL or local SQLite. FastAPI calculates reports for the selected branch and dates. React displays the results from right to left.

![A JSON snapshot flows through Python ETL into PostgreSQL or SQLite. FastAPI serves the React dashboard. An independent audit checks API responses against the source.](docs/images/architecture.svg)

<details>
<summary><strong>Data engineering pipeline</strong> · From raw records to a verified report</summary>

1. **Profile** the source for duplicates, missing fields, relationships and calendar coverage.
2. **Validate** document references, quantities, line totals, discounts and shipping. Convert money to integer piastres to preserve precision.
3. **Load** the snapshot in one transaction. Record the source digest, pipeline version and row counts. Repeating the same import leaves the snapshot unchanged.
4. **Serve** authenticated reports from PostgreSQL in the hosted demo or SQLite locally. Keep invoices with missing branch assignments visible in a separate category.
5. **Reconcile** totals through a separate implementation that reads the source and compares its results with API responses.

[Validation](server/validation.py) · [ETL](server/etl.py) · [Schema](server/db.py) · [API](server/main.py) · [Audit](audit/reference.py)

</details>

## Data science & analytics

<details>
<summary><strong>Customer segmentation</strong> · RFM, repeat purchases and retention</summary>

Recency measures days since the last observed invoice. Frequency counts invoices in the selected period. Monetary value sums billed amounts. The segmentation rules also count distinct purchase days, so two bills on one day represent one visit.

Weekly cohorts include customers only after the full follow-up window has elapsed. This keeps recent buyers from appearing to have dropped out prematurely.

</details>

<details>
<summary><strong>Product concentration</strong> · ABC and Pareto analysis</summary>

Rank product names by line value before invoice discounts. Assign each group using the cumulative share **before** that group. A covers shares below 80%, B covers 80% to under 95%, and C covers the remainder. Equal values stay together.

The June results show why the 80/20 rule needs checking. Reaching 80% of line value took **21 of 36** names. A name can cover multiple catalog items, which limits SKU-level conclusions.

</details>

<details>
<summary><strong>Anomaly detection</strong> · Unusual amounts and operational alerts</summary>

For groups of at least 20 documents with a positive interquartile range, the system flags amounts above **Q3 + 3 × IQR**. It compares sales and purchases separately by account type. A large order can be legitimate and merits review.

Separate rules flag stock shortages, overpayments and missing data. Each alert links to supporting records and explains the suggested action.

</details>

### How well did the forecast perform?

The demo compares four methods using **walk-forward validation**. It reconstructs the invoices visible at each cutoff and uses seven earlier weeks to select a model. June 24–30 is the final test week.

The table shows weighted absolute percentage error (WAPE). Lower is better.

| Method | Earlier WAPE | Final WAPE |
| --- | ---: | ---: |
| Last day · baseline | 38.37% | **19.17%** |
| 7-day mean | 33.62% | 35.36% |
| 21-day mean | **30.44%** | 37.29% |
| Exponential smoothing | 32.68% | 28.35% |

The **21-day mean** won during selection. The **last-day baseline** was more accurate in the final week. One week of synthetic results offers too little evidence to guide purchasing.

<details>
<summary><strong>Model selection</strong> · Daily errors in Egyptian pounds and backtest code</summary>

The selection metric is **mean absolute error (MAE)** in Egyptian pounds per day. WAPE divides the sum of absolute errors by the total billed value over the same days.

| Method | Earlier MAE | Final MAE |
| --- | ---: | ---: |
| Last day · baseline | 1,815.18 | **1,555.43** |
| 7-day mean | 1,590.51 | 2,868.57 |
| 21-day mean | **1,439.68** | 3,025.05 |
| Exponential smoothing | 1,545.85 | 2,300.35 |

With at least two earlier weeks available, a candidate must reduce selection MAE by more than 5% to replace the baseline. The final week stays outside that decision. The smoothing method uses a fixed weight of 0.25 for the latest observation.

[Forecast implementation](server/forecast.py) · [Independent backtest](audit/backtest.py) · [Separate offline evaluation](docs/DEVELOPMENT.md#original-offline-evaluation)

</details>

## Testing & validation

**43 automated tests passed.** An independent audit matched all **415 aggregate comparisons** across six reporting windows. It also checked daily series and product values.

| Suite | Scope |
| --- | --- |
| [29 Python tests](tests/) | Import integrity, authentication, financial calculations and analytics |
| [14 Chrome tests](web/tests/platform.spec.ts) | RTL layouts, touch navigation, drilldowns, filters and CSV exports |
| [Independent audit](audit/run.py) | Full history, the default month, three branches and unassigned invoices |

The audit checks consistency with the supplied records. Confirming ledger completeness, physical stock and delivery status requires separate evidence.

<details>
<summary><strong>Run locally</strong> · Windows, macOS and Linux</summary>

Use **Python 3.12** and **Node.js 24**. Open PowerShell in a fresh project folder on Windows.

```powershell
$env:APP_ENV = "development"
$env:APP_MODE = "showcase"
$db = "sqlite:///showcase.db"
$env:DATABASE_URL = $db
.\start.ps1
```

Open `http://127.0.0.1:8000` and sign in as `admin`. The first run creates a local password in `private/showcase-password.txt`. Press **Ctrl+C** to stop the server.

[Manual setup and other platforms](docs/DEVELOPMENT.md#local-setup) · [Run the tests and audit](docs/DEVELOPMENT.md#verification) · [Deployment](docs/DEPLOYMENT.md)

</details>

---

<div dir="rtl" lang="ar">

### عن مشروع أبو ستة

يجمع المشروع بين هندسة البيانات وتحليل المبيعات في لوحة عربية. اختر فرعًا، وقارن المبيعات بالفترة السابقة، ثم افتح الفواتير أو راجع تنبيهات المخزون. وتوضح شاشة العملاء مَن عاد للشراء في يوم آخر.

تستخدم النسخة التجريبية بيانات اصطناعية. في أسبوع الاختبار الأخير، كان تقدير المبيعات بقيمة آخر يوم أدق من متوسط 21 يومًا. لذلك يظل التوقع استرشاديًا، ولا يكفي وحده لاتخاذ قرار شراء.

</div>
