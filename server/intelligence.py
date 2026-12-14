"""Exposure-aware account and item analysis. No estimates of unobserved demand."""

from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from statistics import mean, median

from .forecast import egp
from .repository import grouped


def pct(n, d):
    return round(100 * n / d, 2) if d else None


def classify(recency, visits, spend, age):
    # Daily activity and value bands are policy cutoffs, not fitted quantile ranks.
    if recency is None:
        return "unobserved"
    if recency >= 30:
        return "inactive"
    if recency >= 14:
        return "review"
    if visits >= 2 and spend >= 500000:
        return "high_value"
    if visits >= 3:
        return "frequent"
    if age < 7 and visits == 1:
        return "first_seen"
    if visits < 2:
        return "insufficient"
    return "repeat"


def retention(dates, end, start):
    cohorts = defaultdict(list)
    for visits in dates.values():
        if not visits or visits[0] < start:
            continue
        first = visits[0]
        monday = first - timedelta(days=first.weekday())
        cohorts[monday].append((first, [(day - first).days for day in visits]))
    results = []
    for week, ages in sorted(cohorts.items()):
        windows = []
        for k in range(1, min(8, (end - week).days // 7 + 1) + 1):
            eligible = [v for first, v in ages if (end - first).days >= 7 * k + 6]
            buyers = sum(any(7 * k <= day < 7 * k + 7 for day in v) for v in eligible)
            windows.append(
                dict(week=k, eligible=len(eligible), buyers=buyers, rate=pct(buyers, len(eligible)))
            )
        results.append(dict(monday=week, size=len(ages), windows=windows))
    return results


def customer_signals(p):
    # Cohorts use the first observed date in the same branch universe.
    docs = [
        d
        for d in p.snap.sales
        if d.party and d.party_type == "customer" and p.matches(d) and d.day <= p.end
    ]
    full = grouped(docs, "party")
    dates = {k: sorted({d.day for d in rows}) for k, rows in full.items()}
    window = grouped([d for d in docs if p.start <= d.day], "party")
    counts = Counter()
    output = {}
    all_gaps = []
    for key, person in p.snap.parties.items():
        if person.kind != "customer":
            continue
        history = dates.get(key, [])
        visits = [d for d in history if d >= p.start]
        intervals = [(right - left).days for left, right in zip(visits, visits[1:], strict=False)]
        all_gaps.extend(intervals)
        money = sum(d.total for d in window[key])
        recency = (p.end - history[-1]).days if history else None
        tag = classify(recency, len(visits), money, (p.end - history[0]).days if history else 0)
        counts[tag] += 1
        output[key] = dict(
            recency=recency,
            frequency=len(window[key]),
            monetary=egp(money),
            visits=len(visits),
            firstObserved=history[0] if history else None,
            segment=tag,
            interval=median(intervals) if intervals else None,
        )
    active = [r for r in output.values() if r["frequency"]]
    n = len(active)
    amounts = sorted([sum(d.total for d in v) for v in window.values() if v], reverse=True)
    total = sum(amounts)
    summary = dict(
        asOf=p.end,
        segments=dict(counts),
        linkedSales=egp(total),
        unlinked=sum(d.party is None and d.party_type == "customer" for d in p.docs),
        repeatRate=pct(sum(r["frequency"] >= 2 for r in active), n),
        repeatDayRate=pct(sum(r["visits"] >= 2 for r in active), n),
        frequency=round(mean(r["frequency"] for r in active), 2) if n else None,
        meanSpend=egp(Decimal(total) / n) if n else None,
        medianGap=median(all_gaps) if all_gaps else None,
        topShare=pct(sum(amounts[:1]), total),
        topFiveShare=pct(sum(amounts[:5]), total),
        cohorts=retention(dates, p.end, p.start),
        lifetimeValue=None,
        churn=None,
    )
    return output, summary


def abc(totals):
    """Classify equal amounts together, including a crossing group in the earlier band."""
    total = sum(totals.values())
    result = {}
    before = 0
    groups = defaultdict(list)
    for key, value in totals.items():
        groups[value].append(key)
    for value, keys in sorted(groups.items(), reverse=True):
        band = (
            None
            if value <= 0
            else "A"
            if before * 100 < 80 * total
            else "B"
            if before * 100 < 95 * total
            else "C"
        )
        before += value * len(keys)
        for key in keys:
            result[key] = (band, pct(before, total))
    return result


def product_performance(p):
    def items(docs):
        groups = defaultdict(list)
        for d in docs:
            for line in p.snap.lines[d.id]:
                groups[line.name].append((d, line))
        return groups

    current = items(p.docs)
    previous = items(p.prev)
    totals = {key: sum(item.amount for _, item in rows) for key, rows in current.items()}
    bands = abc(totals)
    all_value = sum(totals.values())
    rows = []
    for name in sorted(totals, key=lambda x: (-totals[x], x)):
        group = current[name]
        days = sorted({d.day for d, _ in group})
        old = previous.get(name)
        prev = sum(line.amount for _, line in old) if old else None
        value = totals[name]
        band, cumulative = bands[name]
        rows.append(
            dict(
                name=name,
                value=egp(value),
                qty=float(sum(line.qty for _, line in group)),
                orders=len({d.id for d, _ in group}),
                activeDays=len(days),
                last=days[-1],
                interval=median((b - a).days for a, b in zip(days, days[1:], strict=False))
                if len(days) > 1
                else None,
                abc=band,
                share=pct(value, all_value),
                cumulative=cumulative,
                prior=egp(prev) if prev is not None else None,
                change=pct(value - prev, prev) if prev else None,
                priorQty=float(sum(line.qty for _, line in old)) if old else None,
            )
        )
    top_count = sum(v[0] == "A" for v in bands.values())
    return rows, dict(
        namedValue=egp(all_value),
        labels=len(rows),
        topCount=top_count,
        topShare=pct(sum(totals[r["name"]] for r in rows[:top_count]), all_value),
        topTenShare=pct(sum(totals[r["name"]] for r in rows[:10]), all_value),
        singleDay=sum(r["activeDays"] == 1 for r in rows),
        lowest=rows[-5:][::-1],
        unseenSincePrevious=len(previous.keys() - current.keys()) if p.compare else None,
        demandForecast=None,
        turnover=None,
    )


def sourcing(p, purchases):
    spend = Counter()
    for d in purchases:
        spend[d.party] += d.total
    total = spend.total()
    values = sorted((v for k, v in spend.items() if k), reverse=True)
    prior = [
        d
        for d in p.snap.active
        if d.kind == "purchase" and p.matches(d) and p.baseline <= d.day < p.start
    ]
    first_purchase = min((d.day for d in p.snap.active if d.kind == "purchase"), default=None)
    previous = (
        sum(d.total for d in prior) if first_purchase and p.baseline >= first_purchase else None
    )
    by_day = Counter()
    for d in purchases:
        by_day[d.day] += d.total
    return dict(
        topShare=pct(sum(values[:1]), total),
        topThreeShare=pct(sum(values[:3]), total),
        unlinked=egp(spend[None]),
        prior=egp(previous) if previous is not None else None,
        growth=pct(total - previous, previous) if previous else None,
        leadTime=None,
        observations=[dict(day=k, value=egp(v)) for k, v in sorted(by_day.items())],
    )
