"""Source-only EDA. Never imports application code or emits names, contact values or IDs."""

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP
from decimal import Decimal as D
from statistics import mean, median, quantiles
from zoneinfo import ZoneInfo


def load(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"), parse_float=D)


def day(value):
    if len(value) == 10:
        return date.fromisoformat(value)
    return datetime.fromisoformat(value).astimezone(ZoneInfo("Africa/Cairo")).date()


def cash(v):
    return float(D(str(v)).quantize(D(".01"), rounding=ROUND_HALF_UP))


def distribution(nums):
    if not nums:
        return dict(n=0)
    nums = [float(x) for x in nums]
    lo, _, hi = quantiles(nums, n=4, method="inclusive") if len(nums) > 1 else [nums[0]] * 3
    return dict(
        n=len(nums),
        minimum=min(nums),
        q1=lo,
        median=median(nums),
        mean=round(mean(nums), 5),
        q3=hi,
        maximum=max(nums),
        zero=nums.count(0),
        negative=sum(v < 0 for v in nums),
        outside3IQR=sum(x > hi + 3 * (hi - lo) or x < lo - 3 * (hi - lo) for x in nums)
        if hi > lo
        else None,
    )


def fields(rows):
    result = {}
    for k in sorted({key for row in rows for key in row}):
        values = [r[k] for r in rows if k in r]
        result[k] = dict(
            absent=len(rows) - len(values),
            null=values.count(None),
            blank=sum(isinstance(v, str) and not v.strip() for v in values),
            types=dict(Counter(type(v).__name__ for v in values)),
        )
    return result


def active(r):
    return r.get("status") not in ("draft", "cancelled") and not r.get("isDraft")


def calendar(rows):
    counts = Counter(day(r["date"]) for r in rows)
    amount = Counter()
    for r in rows:
        amount[day(r["date"])] += r["total"]
    if not rows:
        return {}
    dates = [min(counts) + timedelta(days=i) for i in range((max(counts) - min(counts)).days + 1)]
    gaps = best = 0
    for d in dates:
        gaps = 0 if d in counts else gaps + 1
        best = max(gaps, best)
    return dict(
        first=min(counts),
        last=max(counts),
        days=len(dates),
        observed=len(counts),
        longestGap=best,
        positiveDayAmounts=distribution([x for x in amount.values() if x > 0]),
        calendarAmounts=distribution([amount[d] for d in dates]),
        daily=[
            dict(day=d, documents=counts[d], amount=cash(amount[d]), observed=d in counts)
            for d in dates
        ],
        enteredVsBilled=dict(
            Counter(
                "late"
                if day(r["createdAt"]) > day(r["date"])
                else "early"
                if day(r["createdAt"]) < day(r["date"])
                else "same"
                for r in rows
            )
        ),
    )


def profile(path):
    raw = load(path)
    t = raw["stores"]
    result = dict(
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        source=raw["createdAt"],
        version=raw["version"],
        stores={},
    )
    for k, rows in t.items():
        ids = [r["id"] for r in rows if r.get("id")]
        result["stores"][k] = dict(
            n=len(rows),
            duplicateIds=len(ids) - len(set(ids)),
            exactDuplicates=len(rows)
            - len({json.dumps(r, sort_keys=True, default=str) for r in rows}),
            fields=fields(rows),
        )
    known = {
        k: {r["id"] for r in t[k]}
        for k in ["customers", "products", "sales", "suppliers", "branches", "invoices"]
    }
    for k in ["invoices", "supplierPurchases"]:
        sale = k == "invoices"
        data = [r for r in t[k] if active(r)]
        products = [i for r in data for i in r["items"]]
        receipts = [i for r in data for i in r["payments"]]
        unassigned = [r for r in data if not r.get("branchId")]
        amount_only = [r for r in data if not r["items"]]
        price = "unitPrice" if sale else "unitCost"
        party = "accountPartyId" if sale else "supplierId"
        candidates = Counter(
            (r["date"], r[party], r["total"], json.dumps(r["items"], sort_keys=True, default=str))
            for r in data
        )
        result[k] = dict(
            calendar=calendar(data),
            status=dict(Counter(r.get("status", "absent") for r in t[k])),
            eligible=len(data),
            total=cash(sum(r["total"] for r in data)),
            partyTypes={
                pt: dict(
                    count=len(bucket := [r for r in data if r.get("accountPartyType") == pt]),
                    total=cash(sum(r["total"] for r in bucket)),
                    distribution=distribution([r["total"] for r in bucket]),
                )
                for pt in ["customer", "supplier", "importer"]
            }
            if sale
            else {},
            headerAmounts=distribution([r["total"] for r in data]),
            discounts=distribution([r.get("discount", 0) for r in data]),
            unassigned=len(unassigned),
            unassignedValue=cash(sum(r["total"] for r in unassigned)),
            amountOnly=len(amount_only),
            amountOnlyValue=cash(sum(r["total"] for r in amount_only)),
            duplicateNumbers=len(t[k]) - len({r["number"] for r in t[k]}),
            duplicateCandidates=sum(x - 1 for x in candidates.values() if x > 1),
            invalidBranch=sum(
                bool(r.get("branchId")) and r["branchId"] not in known["branches"] for r in data
            ),
            invalidParty=sum(
                r[party]
                not in known[
                    "customers" if r.get("accountPartyType") == "customer" else "suppliers"
                ]
                for r in data
            ),
            manualLines=sum(i.get("manual") is True for i in products),
            untrackedLines=sum(i.get("trackStock") is False for i in products),
            missingRep=sum(r.get("salesId") not in known["sales"] for r in data) if sale else None,
            revised=sum(bool(r.get("versions")) for r in data),
            invoiceDayConflict=sum(r.get("date") != r.get("invoiceDate") for r in data),
            headerMismatch=sum(
                cash(
                    sum(i["lineTotal"] for i in r["items"])
                    + r.get("shippingCost", 0)
                    - r.get("discount", 0)
                )
                != cash(r["total"])
                for r in data
                if r["items"]
            ),
            lineMismatch=sum(cash(i["qty"] * i[price]) != cash(i["lineTotal"]) for i in products),
            lines=dict(
                n=len(products),
                fields=fields(products),
                amount=distribution([i["lineTotal"] for i in products]),
                qty=distribution([i["qty"] for i in products]),
                missingProduct=sum(i.get("productId") not in known["products"] for i in products),
                missingCost=sum(not i.get("costPrice" if sale else "unitCost") for i in products),
            ),
            receipts=dict(
                n=len(receipts),
                fields=fields(receipts),
                amounts=distribution([i["amount"] for i in receipts]),
                total=cash(sum(i["amount"] for i in receipts)),
                duplicateIds=len(receipts) - len({i["id"] for i in receipts}),
                before=sum(day(i["date"]) < day(r["date"]) for r in data for i in r["payments"]),
                after=sum(day(i["date"]) > day(r["date"]) for r in data for i in r["payments"]),
                overpaid=sum(sum(i["amount"] for i in r["payments"]) > r["total"] for r in data),
            ),
        )
    accounts = {r["id"]: day(r["createdAt"]) for r in t["customers"]}
    customer_docs = [
        r
        for r in t["invoices"]
        if active(r) and r["accountPartyType"] == "customer" and r["accountPartyId"] in accounts
    ]
    visits = defaultdict(set)
    spend = Counter()
    for r in customer_docs:
        k = r["accountPartyId"]
        visits[k].add(day(r["date"]))
        spend[k] += r["total"]
    result["customerHistory"] = dict(
        invoicesBeforeAccount=sum(
            day(r["date"]) < accounts[r["accountPartyId"]] for r in customer_docs
        ),
        firstObservedMonth=dict(Counter(min(v).strftime("%Y-%m") for v in visits.values())),
        spend=distribution(spend.values()),
        bills=distribution(Counter(r["accountPartyId"] for r in customer_docs).values()),
        uniqueDays=distribution([len(v) for v in visits.values()]),
        gaps=distribution(
            [
                (b - a).days
                for v in visits.values()
                for a, b in zip(sorted(v), sorted(v)[1:], strict=False)
            ]
        ),
    )
    result["screens"] = {}
    vendors = {s["id"]: s["type"] for s in t["suppliers"]}
    for channel in ["invoices", "supplierPurchases"]:
        party_totals = defaultdict(list)
        for row in t[channel]:
            if active(row):
                party_totals[
                    row.get("accountPartyType")
                    if channel == "invoices"
                    else vendors.get(row["supplierId"])
                ].append(D(row["total"]))
        groups = {}
        for party, values in party_totals.items():
            if len(values) >= 20:
                q1, _, q3 = quantiles(values, n=4, method="inclusive")
                if q3 > q1:
                    high = q3 + 3 * (q3 - q1)
                    groups[party] = dict(
                        n=len(values), upper=cash(high), above=sum(x > high for x in values)
                    )
        result["screens"][channel] = groups
    deltas = defaultdict(D)
    for m in t["inventoryMovements"]:
        deltas[(m["locationId"], m["productId"])] += m["delta"]
    catalog = {p["id"]: p["costPrice"] for p in t["products"]}
    balances = t["inventoryBalances"]
    result["inventory"] = dict(
        stock=distribution([b["qty"] for b in balances]),
        cost=distribution(list(catalog.values())),
        noCost=sum(not c for c in catalog.values()),
        orphanBalances=sum(b["productId"] not in catalog for b in balances),
        salesFlagTrue=sum(r.get("stockApplied") is True and active(r) for r in t["invoices"]),
        movementPositionsWithoutBalance=len(
            set(deltas) - {(r["locationId"], r["productId"]) for r in balances}
        ),
        movementTypes=dict(Counter(m["type"] for m in t["inventoryMovements"])),
        movementMismatch=sum(
            abs(b["qty"] - deltas[b["locationId"], b["productId"]]) > D("0.0001") for b in balances
        ),
        catalogValue=cash(sum(catalog[b["productId"]] * b["qty"] for b in balances))
        if all(catalog.get(b["productId"]) for b in balances)
        else None,
    )
    result["other"] = dict(
        ledgerAmounts=distribution([x["amount"] for x in t["ledger"]]),
        ledgerSources=dict(Counter(x["source"] for x in t["ledger"])),
        expenses=distribution([r["amount"] for r in t["expenses"]]),
        unlinkedReturns=sum(r["invoiceId"] not in known["invoices"] for r in t["returns"]),
        refundValue=cash(sum(r["returnedValue"] for r in t["returns"])),
        cashEffect=cash(sum(r["cashEffect"] for r in t["returns"])),
    )
    return result
