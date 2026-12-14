"""Second implementation from raw dated events. No warehouse, models or shared calculations."""

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal as D
from statistics import mean

from .profile import cash, day


def validate_projection(raw, start, end, branch, result):
    last = (end - start).days

    def history(n):
        close = start + timedelta(days=n - 1)
        y = Counter()
        for current in raw:
            if day(current["createdAt"]) > close:
                continue
            if current.get("cancelledAt") and day(current["cancelledAt"]) <= close:
                continue
            prior = current
            for edit in reversed(current.get("versions", [])):
                if day(edit["at"]) > close:
                    prior = edit["snapshot"]
            if prior.get("isDraft") or prior["status"] == "draft":
                continue
            if branch and (prior.get("branchId") or "unknown") != branch:
                continue
            y[day(prior["date"])] += D(prior["total"])
        return [D(y[start + timedelta(days=k)]) for k in range(n)]

    def forecasts(y):
        # Closed form of the exponentially weighted sum (initial level has no alpha factor).
        decay = D("0.75")
        smooth = y[0] * decay ** (len(y) - 1) + sum(
            v * (1 - decay) * decay**j for j, v in enumerate(reversed(y[1:]))
        )
        return dict(naive=y[-1], ma7=mean(y[-7:]), ma21=mean(y[-21:]), ses=smooth)

    count = last + 1
    current = history(count)
    eligible = (
        count >= 28
        and sum(x > 0 for x in current[-28:]) >= 14
        and sum(x > 0 for x in current[-7:]) >= 3
    )
    splits = []
    if eligible:
        for lag in range(56, 0, -7):
            n = count - lag
            if n < 21:
                continue
            prefix = history(n)
            if sum(x > 0 for x in prefix[-21:]) >= 7:
                splits.append((n, forecasts(prefix), history(n + 7)[-7:]))
    if not splits or splits[-1][0] != count - 7:
        if result is not None:
            raise AssertionError("Expected withheld forecast")
        return "withheld"
    if result is None:
        raise AssertionError("Missing forecast")
    for actual, (n, estimate, y) in zip(result["folds"], splits, strict=True):
        if (
            date.fromisoformat(actual["origin"]) != start + timedelta(days=n - 1)
            or actual["predictions"] != {k: cash(v) for k, v in estimate.items()}
            or actual["total"] != cash(sum(y))
        ):
            raise AssertionError("Historical forecast mismatch")

    def score(name, blocks):
        if not blocks:
            return None
        residuals = [abs(v - pred[name]) for _, pred, values in blocks for v in values]
        exposure = sum(sum(values) for _, _, values in blocks)
        return dict(
            days=len(residuals),
            mae=cash(mean(residuals)),
            rmse=cash(mean(e**2 for e in residuals).sqrt()),
            wape=round(float(100 * sum(residuals) / exposure), 2) if exposure else None,
        )

    final = forecasts(current)
    loss = {}
    for k in final:
        for role, blocks in [("tuning", splits[:-1]), ("holdout", splits[-1:]), ("all", splits)]:
            if result["comparison"][k][role] != score(k, blocks):
                raise AssertionError(f"Forecast error mismatch for {k} / {role}")
        loss[k] = sum(abs(v - pred[k]) for _, pred, values in splits[:-1] for v in values)
    winner = "ma21"
    if len(splits) >= 3:
        best = min(loss, key=loss.get)
        winner = best if loss[best] * 100 < loss["naive"] * 95 else "naive"
    if (
        result["model"] != winner
        or result["week"] != cash(7 * final[winner])
        or result["daily"] != cash(final[winner])
    ):
        raise AssertionError("Model selection mismatch")
    return "matched"
