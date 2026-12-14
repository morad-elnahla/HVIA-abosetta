"""Seven-day billed-value forecasts. Reconstruct availability at each origin."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import ceil, sqrt
from statistics import mean

from .validation import cents

HORIZON = 7
MIN_PREFIX = 21


def egp(piastres):
    return float((Decimal(str(piastres)) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def available_sales(p, until):
    """Sale versions in effect at Cairo end of day. No use of subsequent revisions."""
    totals = {}
    for row in p.snap.documents:
        if row.kind != "sale" or not row.entered or row.entered > until:
            continue
        if row.status == "cancelled" and (not row.voided or row.voided <= until):
            continue
        old = next((v for v in (row.revisions or []) if v["until"] > until.isoformat()), None)
        if old:
            if not old["active"]:
                continue
            day, branch, value = date.fromisoformat(old["day"]), old["branch"], old["amount"]
        else:
            if row.status == "draft":
                continue
            day, branch, value = row.day, row.branch, row.total
        if p.start <= day <= until and (not p.branch or (branch or "unknown") == p.branch):
            totals[day] = totals.get(day, 0) + value
    return totals


def candidates(train):
    level = train[0]
    for x in train[1:]:
        level = 0.25 * x + 0.75 * level
    return {"naive": train[-1], "ma7": mean(train[-7:]), "ma21": mean(train[-21:]), "ses": level}


def errors(pairs):
    if not pairs:
        return None
    residual = [abs(y - yhat) for y, yhat in pairs]
    denom = sum(y for y, _ in pairs)
    return dict(
        mae=egp(mean(residual)),
        rmse=egp(sqrt(mean(x * x for x in residual))),
        wape=round(100 * sum(residual) / denom, 2) if denom else None,
        days=len(pairs),
    )


def project(days, asof=None):
    if len(days) < 28:
        return None
    calendar = [d["day"] for d in days]
    if any(b - a != timedelta(days=1) for a, b in zip(calendar, calendar[1:], strict=False)):
        raise ValueError("Calendar must be contiguous and ordered")

    def history(n):
        if asof is None:
            return [cents(d["sales"]) for d in days[:n]]
        observed = asof(calendar[n - 1])
        return [observed.get(day, 0) for day in calendar[:n]]

    now = history(len(days))
    if sum(x > 0 for x in now[-28:]) < 14 or sum(x > 0 for x in now[-7:]) < 3:
        return None
    folds = []
    for n in reversed(list(range(len(days) - HORIZON, MIN_PREFIX - 1, -HORIZON))[:8]):
        train = history(n)
        # An extremely sparse window cannot anchor a business forecast.
        if sum(v > 0 for v in train[-21:]) < 7:
            continue
        actual = history(n + HORIZON)[n:]
        folds.append((n, actual, candidates(train)))
    if not folds or folds[-1][0] != len(days) - HORIZON:
        return None
    models = candidates(now)

    def pairs(name, splits):
        return [(v, pred[name]) for _, actual, pred in splits for v in actual]

    # Reserve the final block, select on earlier blocks only. Keep established
    # 21-day mean for windows without two separate tuning blocks.
    tuning = folds[:-1]
    selected = "ma21"
    if len(tuning) >= 2:
        loss = {k: mean(abs(x - y) for x, y in pairs(k, tuning)) for k in models}
        best = min(loss, key=loss.get)
        selected = best if loss[best] < loss["naive"] * 0.95 else "naive"
    comparison = {
        name: dict(
            tuning=errors(pairs(name, tuning)),
            holdout=errors(pairs(name, folds[-1:])),
            all=errors(pairs(name, folds)),
        )
        for name in models
    }
    holdout = comparison[selected]["holdout"]
    spread = sorted(abs(x - y) for x, y in pairs(selected, folds))
    radius = spread[ceil(0.90 * len(spread)) - 1]
    level = models[selected]
    return dict(
        model=selected,
        comparison=comparison,
        validationBlocks=len(folds),
        selection="earlier_blocks" if len(tuning) >= 2 else "fixed_ma21",
        provisional=True,
        historyDays=len(days),
        positiveDays=sum(v > 0 for v in now),
        history=[dict(day=d, sales=egp(x)) for d, x in zip(calendar, now, strict=True)],
        folds=[
            dict(
                origin=calendar[n - 1],
                end=calendar[n + 6],
                role="holdout" if n == len(days) - 7 else "tuning",
                total=egp(sum(a)),
                predictions={k: egp(v) for k, v in predicted.items()},
            )
            for n, a, predicted in folds
        ],
        daily=egp(level),
        week=egp(level * 7),
        mae=holdout["mae"],
        rmse=holdout["rmse"],
        wape=holdout["wape"],
        low=egp(max(0, level - radius)),
        high=egp(level + radius),
        points=[dict(day=calendar[-1] + timedelta(days=i), value=egp(level)) for i in range(1, 8)],
    )
