"""Contracts for the v4 analytical stores. All money leaves this boundary in piastres."""

import json
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")


def clean(value):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError("Non-empty text required")
    return " ".join(value.split())


def boolean(x):
    if type(x) is not bool:
        raise ValueError("Boolean required")
    return x


def number(x):
    if type(x) not in (int, float, Decimal):
        raise ValueError("JSON number required")
    try:
        value = Decimal(str(x))
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal") from exc
    if not value.is_finite() or abs(value) >= 10**13:
        raise ValueError("Invalid numeric range")
    return value


def quantity(x):
    value = number(x)
    if value != value.quantize(Decimal(".0001")):
        raise ValueError("More than four quantity decimals")
    return value


def cents(x):
    if isinstance(x, str):
        try:
            x = Decimal(x)
        except InvalidOperation as exc:
            raise ValueError("Invalid money") from exc
    value = number(x)
    if value < 0:
        raise ValueError("Negative amount")
    return int((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def amount(x):
    v = cents(x)
    if abs(number(x) * 100 - v) > Decimal("0.00001"):
        raise ValueError("Unsupported fraction of piastre")
    return v


def cost(x):
    return None if x is None or number(x) == 0 else amount(x)


def timestamp(x):
    ts = datetime.fromisoformat(clean(x))
    if ts.tzinfo is None:
        raise ValueError("Missing timestamp timezone")
    return ts


def calendar(x):
    d = date.fromisoformat(clean(x))
    if d.isoformat() != x:
        raise ValueError("Expected YYYY-MM-DD")
    return d


def local_day(x):
    return calendar(x) if len(clean(x)) == 10 else timestamp(x).astimezone(CAIRO).date()


def records(value):
    if not isinstance(value, list) or not all(isinstance(i, dict) for i in value):
        raise ValueError("Expected array of objects")
    return value


def unique(rows):
    known = {}
    for r in records(rows):
        key = clean(r["id"])
        if key != r["id"]:
            raise ValueError("ID contains noncanonical whitespace")
        if key in known and (
            known[key] != r
            or json.dumps(known[key], sort_keys=True, default=str)
            != json.dumps(r, sort_keys=True, default=str)
        ):
            raise ValueError("Conflicting duplicate ID")
        known[key] = r
    return known


def read_json(payload):
    def no_duplicates(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError("Repeated JSON key")
            obj[k] = v
        return obj

    def invalid(_):
        raise ValueError("Non-finite JSON number")

    return json.loads(
        payload.decode("utf-8-sig"),
        parse_float=Decimal,
        object_pairs_hook=no_duplicates,
        parse_constant=invalid,
    )


def invoice_day(r):
    value = calendar(r.get("invoiceDate") or r["date"])
    if r.get("date") and calendar(r["date"]) != value:
        raise ValueError("Conflicting document dates")
    return value


def revision_chain(r, entered, branch, source):
    chain = []
    prev = entered
    for revision in records(r.get("versions", [])):
        until = timestamp(revision["at"])
        old = revision["snapshot"]
        if (
            until < prev
            or until > source
            or old.get("id") != r["id"]
            or old.get("status") not in ("new", "posted", "completed", "draft", "cancelled")
        ):
            raise ValueError("Inconsistent version sequence")
        chain.append(
            dict(
                until=local_day(revision["at"]).isoformat(),
                day=invoice_day(old).isoformat(),
                branch=branch(old),
                amount=amount(old["total"]),
                active=old.get("status") in ("new", "posted", "completed")
                and not boolean(old["isDraft"]),
            )
        )
        prev = until
    if type(r["version"]) is not int or r["version"] != len(chain) + 1:
        raise ValueError("Incomplete revision history")
    return chain
