"""Independent raw JSON oracle, compared with authenticated HTTP responses."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal as D
from statistics import median

from .backtest import validate_projection
from .profile import active, cash, day


def validate(client, t):
    def get(path, params):
        response = client.get("/api/" + path, params=params)
        if response.status_code != 200:
            raise AssertionError((path, response.status_code))
        return response.json()

    report = get("report", {})
    results = {}
    full = dict(start=report["first"], end=report["last"])
    for name, filters in [
        ("full", full),
        ("default", {}),
        *((f"branch-{i}", dict(**full, branch=k)) for i, k in enumerate(report["branches"], 1)),
    ]:
        summary = get("report", filters)
        views = {
            k: get("views/" + k, filters)
            for k in ["sales", "kpis", "customers", "suppliers", "inventory", "quality", "forecast"]
        }
        records = views["sales"]
        kpi = views["kpis"]
        first, last = map(date.fromisoformat, (summary["start"], summary["end"]))

        def match(r, filters=filters):
            return "branch" not in filters or (r.get("branchId") or "unknown") == filters["branch"]

        def selected(r, first=first, last=last, match=match):
            return match(r) and first <= day(r["date"]) <= last

        sales = [i for i in t["invoices"] if selected(i) and active(i)]
        po = [i for i in t["supplierPurchases"] if selected(i) and active(i)]
        previous = [
            i
            for i in t["invoices"]
            if active(i)
            and match(i)
            and first - (last - first) - timedelta(days=1) <= day(i["date"]) < first
        ]

        def paid(i):
            return sum(x["amount"] for x in i["payments"])

        total = sum(i["total"] for i in sales)
        old = sum(i["total"] for i in previous)
        refunds = sum(r["returnedValue"] for r in t["returns"] if selected(r))
        cust = [r for r in sales if r["accountPartyType"] == "customer"]
        freq = Counter(r["accountPartyId"] for r in cust)
        repeat = sum(cnt > 1 for cnt in freq.values())
        amounts = Counter()
        quantity = Counter()
        orders = defaultdict(set)
        for i in sales:
            for item in i["items"]:
                key = " ".join(item["name"].split())
                amounts[key] += item["lineTotal"]
                quantity[key] += item["qty"]
                orders[key].add(i["id"])
        checks = {}

        def check(key, actual, expected, name=name, checks=checks):
            if actual != expected:
                raise AssertionError(f"Reconciliation mismatch for {name} / {key}")
            checks[key] = expected

        for key, expected in [
            ("count", len(sales)),
            ("sales", cash(total)),
            ("avg", cash(D(total) / len(sales)) if sales else None),
            ("paid", cash(sum(paid(d) for d in sales))),
        ]:
            check(key, summary["totals"][key], expected)
        check(
            "growth", summary["growth"], round(float((total - old) * 100 / old), 2) if old else None
        )
        for key, expected in dict(
            discount=cash(sum(i["discount"] for i in sales)),
            shipping=cash(sum(i["shippingCost"] for i in sales)),
            void=sum(selected(i) and i["status"] == "cancelled" for i in t["invoices"]),
            voidPurchase=sum(
                selected(i) and i.get("status") == "cancelled" for i in t["supplierPurchases"]
            ),
            returns=cash(refunds),
            net=cash(total - refunds),
            purchases=cash(sum(i["total"] for i in po)),
            purchasePaid=cash(sum(paid(i) for i in po)),
            fullyPaid=sum(paid(i) >= i["total"] for i in sales),
            overpaid=sum(paid(i) > i["total"] for i in sales),
            billedGap=cash(sum(max(i["total"] - paid(i), 0) for i in sales)),
            overpaymentValue=cash(sum(max(paid(i) - i["total"], 0) for i in sales)),
            receiptsByDate=cash(
                sum(
                    p["amount"]
                    for i in t["invoices"]
                    if match(i) and active(i)
                    for p in i["payments"]
                    if first <= day(p["date"]) <= last
                )
            ),
            amountOnlyValue=cash(sum(i["total"] for i in sales if not i["items"])),
            expenses=None
            if filters.get("branch")
            else cash(
                sum(r["amount"] for r in t["expenses"] if first <= day(r["createdAt"]) <= last)
            ),
            completed=len(sales)
            if sales and all(i["status"] == "completed" for i in sales)
            else None,
            profit=None,
            margin=None,
            outstanding=None,
        ).items():
            check(key, kpi[key], expected)
        for kind in ["customer", "supplier", "importer"]:
            check(
                kind,
                kpi["parties"][kind],
                cash(sum(i["total"] for i in sales if i["accountPartyType"] == kind)),
            )
        check(
            "salesByRep",
            sorted((v["count"], v["sales"]) for v in kpi["reps"]),
            sorted(
                (
                    len(z := [i for i in sales if i["salesId"] == rep]),
                    cash(sum(d["total"] for d in z)),
                )
                for rep in {i["salesId"] for i in sales}
            ),
        )
        check("activeCustomers", views["customers"]["active"], len(freq))
        check("repeat", views["customers"]["repeat"], repeat)
        check(
            "repeatRate",
            views["customers"]["behavior"]["repeatRate"],
            round(100 * repeat / len(freq), 2) if freq else None,
        )
        check("customersOverview", summary["customers"], len(freq))
        check("supplierVolume", views["suppliers"]["total"], cash(sum(i["total"] for i in po)))
        check("activeVendors", views["suppliers"]["active"], len({i["supplierId"] for i in po}))
        check("productNames", len(records["products"]), len(amounts))
        check("productValues", records["pareto"]["namedValue"], cash(sum(amounts.values())))
        for row in records["products"]:
            name_key = row["name"]
            if (row["value"], row["qty"], row["orders"]) != (
                cash(amounts[name_key]),
                float(quantity[name_key]),
                len(orders[name_key]),
            ):
                raise AssertionError("Product mismatch")
            before = sum(a for a in amounts.values() if a > amounts[name_key])
            share = before / sum(amounts.values())
            if row["abc"] != ("A" if share < D(".8") else "B" if share < D(".95") else "C"):
                raise AssertionError("Class mismatch")
        check(
            "ranking",
            [row["value"] for row in summary["products"]],
            [cash(x) for x in sorted(amounts.values(), reverse=True)[:5]],
        )
        for i, br in enumerate(summary["split"]):
            data = [j for j in sales if (j["branchId"] or "unknown") == br["id"]]
            check(
                f"split-{i}",
                (br["count"], br["sales"]),
                (len(data), cash(sum(j["total"] for j in data))),
            )
        for d in summary["days"]:
            data = [i for i in sales if i["date"] == d["day"]]
            if d["sales"] != cash(sum(i["total"] for i in data)) or d["count"] != len(data):
                raise AssertionError("Daily series mismatch")
        if sum(x["count"] for x in summary["split"]) != len(sales):
            raise AssertionError("Branch sum")
        check(
            "depleted",
            views["inventory"]["zero"],
            sum(b["qty"] <= 0 for b in t["inventoryBalances"]),
        )
        catalog = {p["id"]: p["costPrice"] for p in t["products"]}
        check(
            "stockAtCatalogCost",
            views["inventory"]["catalogValue"],
            cash(sum(b["qty"] * catalog[b["productId"]] for b in t["inventoryBalances"])),
        )
        check(
            "allCustomerAmounts",
            sorted((r["count"], r["value"]) for r in views["customers"]["rows"] if r["count"]),
            sorted(
                (v, cash(sum(i["total"] for i in cust if i["accountPartyId"] == k)))
                for k, v in freq.items()
            ),
        )
        check(
            "allSupplierAmounts",
            sorted((r["count"], r["value"]) for r in views["suppliers"]["rows"] if r["count"]),
            sorted(
                (v, cash(sum(i["total"] for i in po if i["supplierId"] == k)))
                for k, v in Counter(i["supplierId"] for i in po).items()
            ),
        )
        check("recordedDays", summary["recordedDays"], len({r["date"] for r in sales}))
        check(
            "priorRecordedDays",
            summary["priorRecordedDays"],
            len({r["date"] for r in previous}) if summary["previous"] else None,
        )
        if summary["previous"]:
            check(
                "priorTotals",
                summary["previous"],
                dict(
                    count=len(previous),
                    sales=cash(old),
                    avg=cash(D(old) / len(previous)) if previous else None,
                    paid=cash(sum(paid(i) for i in previous)),
                ),
            )
        check("costOfSales", kpi["costOfSales"], None)
        check(
            "explicitCompleted",
            kpi["explicitCompleted"],
            sum(r["status"] == "completed" for r in sales),
        )
        check("amountOnlyCount", kpi["amountOnly"], sum(not r["items"] for r in sales))
        check(
            "repCoverage",
            kpi["repCoverage"],
            round(100 * sum(bool(i.get("salesId")) for i in sales) / len(sales), 2)
            if sales
            else None,
        )
        check(
            "paymentMethods",
            records["methods"],
            {
                method: cash(
                    sum(p["amount"] for i in sales for p in i["payments"] if p["method"] == method)
                )
                for method in {p["method"] for i in sales for p in i["payments"]}
            },
        )
        check(
            "vendorMissingBranch",
            views["suppliers"]["unassigned"],
            sum(not r.get("branchId") for r in po),
        )
        check("zeroStockSummary", summary["zeroStock"], views["inventory"]["zero"])
        stock = Counter()
        for item in t["inventoryBalances"]:
            stock[item["productId"]] += item["qty"]
        check(
            "lowStock",
            views["inventory"]["low"],
            sum(p["trackStock"] and 0 < stock[p["id"]] <= p["lowStock"] for p in t["products"]),
        )
        check(
            "thresholds",
            views["inventory"]["thresholds"],
            sum(i["lowStock"] > 0 for i in t["products"]),
        )
        check("registeredVendors", len(views["suppliers"]["rows"]), len(t["suppliers"]))
        check("registeredAccounts", len(views["customers"]["rows"]), len(t["customers"]))

        def ratio(a, b):
            return round(float(100 * a / b), 2) if b else None

        values = sorted(
            (sum(i["total"] for i in cust if i["accountPartyId"] == k) for k in freq), reverse=True
        )
        visits = {
            k: sorted({day(i["date"]) for i in cust if i["accountPartyId"] == k}) for k in freq
        }
        intervals = [
            (z - y).days for days in visits.values() for y, z in zip(days, days[1:], strict=False)
        ]
        for key, expected in dict(
            frequency=round(len(cust) / len(freq), 2) if freq else None,
            repeatDayRate=ratio(sum(len(v) > 1 for v in visits.values()), len(freq)),
            meanSpend=cash(D(sum(values)) / len(freq)) if freq else None,
            linkedSales=cash(sum(values)),
            topShare=ratio(sum(values[:1]), sum(values)),
            topFiveShare=ratio(sum(values[:5]), sum(values)),
            medianGap=median(intervals) if intervals else None,
        ).items():
            check(key, views["customers"]["behavior"][key], expected)
        for person in views["customers"]["rows"]:
            history = person["history"]
            if not history:
                continue
            rf = person["rfm"]
            raw_history = [i for i in cust if i["number"] in {r["name"] for r in history}]
            if (rf["frequency"], rf["monetary"], rf["visits"], rf["recency"]) != (
                len(raw_history),
                cash(sum(r["total"] for r in raw_history)),
                len({r["date"] for r in raw_history}),
                (last - max(day(r["date"]) for r in raw_history)).days,
            ):
                raise AssertionError("RFM mismatch")
        purchasing = sorted(
            (
                sum(i["total"] for i in po if i["supplierId"] == k)
                for k in {i["supplierId"] for i in po}
            ),
            reverse=True,
        )
        check(
            "topThreeVendors",
            views["suppliers"]["sourcing"]["topThreeShare"],
            ratio(sum(purchasing[:3]), sum(purchasing)),
        )
        check(
            "topVendor",
            views["suppliers"]["sourcing"]["topShare"],
            ratio(sum(purchasing[:1]), sum(purchasing)),
        )
        before_po = sum(
            i["total"]
            for i in t["supplierPurchases"]
            if match(i)
            and active(i)
            and first - (last - first) - timedelta(days=1) <= day(i["date"]) < first
        )
        check(
            "purchasingGrowth",
            views["suppliers"]["sourcing"]["growth"],
            ratio(sum(purchasing) - before_po, before_po),
        )
        check(
            "topTenLabels",
            records["pareto"]["topTenShare"],
            ratio(sum(sorted(amounts.values(), reverse=True)[:10]), sum(amounts.values())),
        )
        check(
            "bottomLabels",
            [r["value"] for r in records["pareto"]["lowest"]],
            [cash(a) for a in sorted(amounts.values())[:5]],
        )
        check(
            "beforeDiscountBridge",
            cash(
                sum(amounts.values())
                + sum(i["subtotal"] for i in sales if not i["items"])
                + sum(i["shippingCost"] - i["discount"] for i in sales)
            ),
            cash(total),
        )
        forecast_check = validate_projection(
            t["invoices"], first, last, filters.get("branch"), views["forecast"]["forecast"]
        )
        checks["paymentMethods"] = "matched"
        n = len(checks)
        # Keep per-account detail out of written evidence.
        for k in ["allCustomerAmounts", "allSupplierAmounts", "salesByRep"]:
            checks[k] = "matched"
        results[name] = dict(
            checks=n,
            forecastVerification=forecast_check,
            productRows=len(amounts),
            dailyRows=len(summary["days"]),
            values=checks,
            fromDay=first,
            toDay=last,
            behavior=views["customers"]["behavior"],
            sourcing=views["suppliers"]["sourcing"],
            products={k: v for k, v in records["pareto"].items() if k != "lowest"},
            model=views["forecast"]["forecast"],
            alerts=[a["kind"] for a in summary["alerts"]],
        )
    return results
