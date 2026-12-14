from .analytics import money
from .forecast import available_sales, egp, project
from .intelligence import customer_signals, pct, product_performance, sourcing
from .repository import grouped


def payment_status(d, paid):
    if d.status == "cancelled":
        return "ملغاة"
    if d.status == "draft":
        return "مسودة"
    if paid > d.total:
        return "دفع زائد"
    if paid == d.total:
        return "مسددة"
    return "سداد جزئي" if paid else "دون دفعة"


def sales(p):
    s = p.snap
    result = []
    for d in p.filter([r for r in s.documents if r.kind == "sale"]):
        party = s.parties.get(d.party)
        paid = s.paid(d)
        result.append(
            dict(
                name=d.number,
                day=d.day,
                party=party.name if party else "غير مرتبط",
                branch=s.branches[d.branch or "unknown"],
                kind=d.party_type,
                representative=s.reps.get(d.representative),
                shipping=money(d.shipping or 0),
                value=money(d.total),
                discount=money(d.discount),
                paid=money(paid),
                status=payment_status(d, paid),
                items=[
                    dict(name=i.name, qty=float(i.qty), value=money(i.amount))
                    for i in s.lines[d.id]
                ],
                payments=[
                    dict(name=i.method, value=money(i.amount), day=i.paid_on)
                    for i in s.payments[d.id]
                ],
            )
        )
    products, pareto = product_performance(p)
    methods = grouped((i for d in p.docs for i in s.payments[d.id]), "method")
    return dict(
        rows=sorted(result, key=lambda d: d["day"], reverse=True),
        products=products,
        pareto=pareto,
        methods={k: money(sum(i.amount for i in v)) for k, v in methods.items()},
    )


def people(p, supply=False):
    s = p.snap
    purchases = p.filter([d for d in s.active if d.kind == "purchase"])
    docs = grouped(
        purchases if supply else [d for d in p.docs if d.party_type == "customer"], "party"
    )
    outgoing = grouped([d for d in p.docs if d.party_type != "customer"], "party")
    result = []
    signals, behavior = ({}, None) if supply else customer_signals(p)
    for person in s.parties.values():
        if (person.kind == "customer") == supply:
            continue
        history = sorted(docs[person.id], key=lambda x: x.day, reverse=True)
        last = history[0].day if history else None
        kind = "مستورد" if person.kind == "importer" else "مورد"
        segment = "دون نشاط" if not history else "متكرر" if len(history) > 1 else "شراء واحد"
        result.append(
            dict(
                name=person.name,
                rfm=signals.get(person.id),
                status=kind if supply else segment,
                day=last,
                recency=(p.end - last).days if last else None,
                count=len(history),
                paid=money(sum(s.paid(d) for d in history)),
                value=money(sum(d.total for d in history)),
                sales=money(sum(d.total for d in outgoing[person.id])) if supply else None,
                history=[dict(name=d.number, day=d.day, value=money(d.total)) for d in history],
            )
        )
    return dict(
        rows=sorted(result, key=lambda r: -r["value"]),
        behavior=behavior,
        sourcing=sourcing(p, purchases) if supply else None,
        active=sum(r["count"] > 0 for r in result),
        repeat=sum(r["count"] > 1 for r in result),
        unassigned=sum(not d.branch for d in purchases),
        total=money(
            sum(d.total for d in purchases)
            if supply
            else sum(d.total for d in p.docs if d.party_type == "customer")
        ),
    )


def stock(p):
    s = p.snap
    lots = grouped(
        (line for d in s.active if d.kind == "purchase" for line in s.lines[d.id]), "product"
    )
    rows = []
    for item in s.products:
        values = s.balances[item.id]
        qty = float(sum(b.qty for b in values)) if values else None
        state = (
            "غير متاح"
            if qty is None or not item.tracked
            else "نفد"
            if qty <= 0
            else "منخفض"
            if qty <= item.threshold
            else "متاح"
        )
        rows.append(
            dict(
                name=item.name,
                sku=item.sku,
                qty=qty,
                status=state,
                threshold=float(item.threshold),
                catalogValue=egp(sum(b.qty for b in values) * item.unit_cost)
                if item.tracked and values and item.unit_cost
                else None,
                value=money(sum(line.amount for line in lots[item.id])),
                locations=[dict(name=b.location, qty=float(b.qty)) for b in values],
            )
        )
    return dict(
        rows=sorted(rows, key=lambda r: r["qty"] if r["qty"] is not None else float("inf")),
        catalogValue=egp(
            sum(b.qty * item.unit_cost for item in s.products for b in s.balances[item.id])
        )
        if rows and all(r["catalogValue"] is not None for r in rows)
        else None,
        turnover=None,
        slowMoving=None,
        reorder=None,
        zero=sum(r["status"] == "نفد" for r in rows),
        low=sum(r["status"] == "منخفض" for r in rows),
        thresholds=sum(r["threshold"] > 0 for r in rows),
    )


def indicators(p):
    s = p.snap
    docs = p.filter(s.documents)
    spend = p.filter([d for d in s.active if d.kind == "purchase"])
    events = p.filter(s.events)
    refunds = sum(e.amount for e in events if e.kind == "refund")
    total = sum(d.total for d in p.docs)
    gap = sum(max(0, d.total - s.paid(d)) for d in p.docs)
    credit = sum(max(0, s.paid(d) - d.total) for d in p.docs)
    grouped_reps = grouped(p.docs, "representative")
    dated = [
        payment
        for d in s.sales
        if p.matches(d)
        for payment in s.payments[d.id]
        if payment.paid_on and p.start <= payment.paid_on <= p.end
    ]
    covered = [d for d in p.docs if d.representative]
    completed = sum(d.status == "completed" for d in p.docs)
    amount_only = [d for d in p.docs if not s.lines[d.id]]
    return dict(
        discount=money(sum(d.discount for d in p.docs)),
        shipping=money(sum(d.shipping or 0 for d in p.docs)),
        amountOnly=len(amount_only),
        amountOnlyValue=money(sum(d.total for d in amount_only)),
        billedGap=money(gap),
        overpaymentValue=money(credit),
        outstanding=None,
        receiptsByDate=money(sum(x.amount for x in dated)),
        completed=completed if p.docs and all(d.status == "completed" for d in p.docs) else None,
        explicitCompleted=completed,
        profit=None,
        margin=None,
        costOfSales=None,
        repCoverage=pct(len(covered), len(p.docs)),
        reps=[
            dict(name=s.reps.get(key), count=len(rows), sales=money(sum(d.total for d in rows)))
            for key, rows in grouped_reps.items()
        ],
        returns=money(refunds),
        net=money(total - refunds),
        expenses=money(sum(e.amount for e in events if e.kind == "expense"))
        if not p.branch
        else None,
        purchases=money(sum(d.total for d in spend)),
        purchasePaid=money(sum(s.paid(d) for d in spend)),
        void=sum(d.status == "cancelled" and d.kind == "sale" for d in docs),
        voidPurchase=sum(d.status == "cancelled" and d.kind == "purchase" for d in docs),
        fullyPaid=sum(s.paid(d) >= d.total for d in p.docs),
        overpaid=sum(s.paid(d) > d.total for d in p.docs),
        parties={
            k: money(sum(d.total for d in p.docs if d.party_type == k))
            for k in ["customer", "supplier", "importer"]
        },
    )


def quality(p):
    run = p.snap.run
    return dict(imported=run.imported_at, source=run.source_time, **run.audit)


def forecast(p):
    return {"forecast": project(p.series(p.docs, p.start), lambda until: available_sales(p, until))}
