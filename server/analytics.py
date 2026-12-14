from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException

from .alerts import build_alerts
from .intelligence import pct, product_performance
from .repository import grouped


def money(cents):
    return cents / 100


class Period:
    def __init__(self, snap, start, end, branch):
        self.snap = snap
        self.end = end or snap.last
        self.start = start or max(snap.first, self.end - timedelta(days=29))
        self.length = (self.end - self.start).days + 1
        if (
            not 1 <= self.length <= 366
            or self.start < snap.first
            or self.end > snap.last
            or (branch and branch not in snap.branches)
        ):
            raise HTTPException(422, "Invalid reporting window")
        self.branch = branch
        self.docs = self.filter(snap.sales)
        self.baseline = self.start - timedelta(days=self.length)
        self.compare = self.baseline >= snap.sales_first
        self.prev = (
            [d for d in snap.sales if self.matches(d) and self.baseline <= d.day < self.start]
            if self.compare
            else []
        )

    def matches(self, d):
        return not self.branch or (d.branch or "unknown") == self.branch

    def filter(self, rows):
        return [r for r in rows if self.matches(r) and self.start <= r.day <= self.end]

    def metrics(self, docs):
        total = sum(d.total for d in docs)
        return dict(
            sales=money(total),
            count=len(docs),
            avg=money(
                int((Decimal(total) / len(docs)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            )
            if docs
            else None,
            paid=money(sum(self.snap.paid(d) for d in docs)),
        )

    def series(self, docs, start):
        days = grouped(docs, "day")
        return [
            dict(day=(day := start + timedelta(days=i)), **self.metrics(days[day]))
            for i in range(self.length)
        ]

    def products(self):
        return product_performance(self)[0]

    def alerts(self):
        return build_alerts(self)

    def overview(self):
        s = self.snap
        dist = []
        for key, label in s.branches.items():
            docs = [d for d in self.docs if (d.branch or "unknown") == key]
            if docs:
                dist.append(dict(id=key, name=label, **self.metrics(docs)))
        return dict(
            start=self.start,
            end=self.end,
            first=s.first,
            last=s.last,
            asOf=s.run.source_time,
            branch=self.branch,
            branches=s.branches,
            totals=self.metrics(self.docs),
            growth=pct(
                sum(d.total for d in self.docs) - sum(d.total for d in self.prev),
                sum(d.total for d in self.prev),
            ),
            recordedDays=len({d.day for d in self.docs}),
            priorRecordedDays=len({d.day for d in self.prev}) if self.compare else None,
            previous=self.metrics(self.prev) if self.compare else None,
            days=self.series(self.docs, self.start),
            prior=self.series(self.prev, self.baseline) if self.compare else [],
            split=dist,
            products=self.products()[:5],
            alerts=self.alerts(),
            customers=len({d.party for d in self.docs if d.party_type == "customer" and d.party}),
            zeroStock=sum(
                bool(s.balances[p.id]) and sum(b.qty for b in s.balances[p.id]) <= 0
                for p in s.products
                if p.tracked
            ),
        )
