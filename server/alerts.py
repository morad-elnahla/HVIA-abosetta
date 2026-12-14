from collections import Counter
from statistics import quantiles

from .intelligence import customer_signals
from .repository import grouped


def upper_fence(values):
    if len(values) < 20:
        return None
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    if q3 <= q1:
        return None
    return q3 + 3 * (q3 - q1)


def build_alerts(p):
    alerts = []

    def add(
        kind, title, evidence, action, target, rule, limit, severity="review", basis="observed"
    ):
        alerts.append(
            dict(
                kind=kind,
                title=title,
                body=evidence + " " + action,
                target=target,
                rule=rule,
                severity=severity,
                evidence=evidence,
                action=action,
                limitation=limit,
                basis=basis,
            )
        )

    empty = sum(
        bool(p.snap.balances[s.id]) and sum(b.qty for b in p.snap.balances[s.id]) <= 0
        for s in p.snap.products
        if s.tracked
    )
    if empty:
        add(
            "stock",
            f"نفاد مخزون {empty} أصناف",
            "الرصيد المسجّل غير موجب.",
            "تحقق من الرصيد الفعلي قبل طلب التوريد.",
            "inventory?status=نفد",
            "رصيد الصنف المتتبّع ≤ صفر",
            "آخر نسخة لكل المخازن، بلا بيانات عن مهلة التوريد.",
            "high",
        )
    missing = [d for d in p.docs if not d.branch]
    if missing:
        add(
            "branch",
            f"{len(missing)} فاتورة بدون فرع",
            f"قيمتها {sum(d.total for d in missing) / 100:,.2f} ج.م غير موزعة.",
            "استكمل الفرع في المصدر قبل ترتيب الفروع.",
            "sales?missing=1",
            "غياب كود الفرع من فاتورة نشطة",
            "لا يمكن استنتاج الفرع من اسم العميل.",
        )
    excess = [p.snap.paid(d) - d.total for d in p.docs if p.snap.paid(d) > d.total]
    if excess:
        add(
            "payment",
            f"مدفوعات تتجاوز قيمة الفاتورة ({len(excess)})",
            f"إجمالي الزيادة {sum(excess) / 100:,.2f} ج.م.",
            "طابق الإيصالات مع التسويات قبل رد أي مبلغ.",
            "sales?status=دفع+زائد",
            "دفعات مرفقة أكبر من قيمة الفاتورة",
            "قد تشمل الدفعات مقدمات أو تسويات.",
            "high",
        )
    unlinked = sum(
        i.product is None or i.unit_cost is None for d in p.docs for i in p.snap.lines[d.id]
    )
    if unlinked:
        add(
            "quality",
            "بنود غير مكتملة للمخزون أو التكلفة",
            f"{unlinked} بندًا بلا كود صالح أو تكلفة موجبة.",
            "راجع الترميز وتكلفة البيع قبل تقدير الربح.",
            "quality",
            "غياب الكود أو التكلفة",
            "لا يصح الربط التقريبي بالأسماء.",
        )
    purchases = p.filter([d for d in p.snap.active if d.kind == "purchase"])
    if len(purchases) >= 5:
        spend = Counter()
        for d in purchases:
            spend[d.party] += d.total
        total = spend.total()
        largest = max((v for k, v in spend.items() if k), default=0)
        if total and largest / total >= 0.40:
            add(
                "supplier",
                "تركّز المشتريات",
                f"جهة واحدة تستحوذ على {largest / total:.1%} من قيمة {len(purchases)} فاتورة.",
                "راجع بدائل التوريد والتعاقد.",
                "suppliers",
                "حصة ≥ 40% مع خمس فواتير على الأقل",
                "حد إداري، وقد يتأثر بتوقيت دفعة كبيرة.",
                basis="calculated",
            )
    if p.length >= 7 and len(p.prev) >= 10:
        before = sum(d.total for d in p.prev)
        now = sum(d.total for d in p.docs)
        if before and now < before * 0.70:
            add(
                "decline",
                "تراجع المبيعات المفوترة",
                f"انخفاض {1 - now / before:.1%} عن الفترة السابقة.",
                "راجع اكتمال التسجيل ثم افحص قيم الفواتير.",
                "sales",
                "انخفاض أكبر من 30% في سبعة أيام على الأقل مع عشر فواتير سابقة",
                "مقارنة وصفية تتأثر بفجوات التسجيل.",
                basis="calculated",
            )
    for kind, docs, title, page in [
        ("unusual_sale", p.docs, "فواتير بيع كبيرة استثنائيًا", "sales"),
        ("unusual_purchase", purchases, "مشتريات كبيرة استثنائيًا", "suppliers"),
    ]:
        groups = grouped(docs, "party_type")
        findings = []
        for party_type, rows in groups.items():
            fence = upper_fence([d.total for d in rows])
            if fence is None:
                continue
            high = [d for d in rows if d.total > fence]
            if high:
                label = {"customer": "العملاء", "importer": "المستوردين", "supplier": "الموردين"}[
                    party_type
                ]
                findings.append(f"{label} ({len(high)} من {len(rows)}) فوق {fence / 100:,.2f} ج.م")
        if findings:
            add(
                kind,
                title,
                "، ".join(findings) + ".",
                "راجع أكبر الفواتير وكمياتها قبل اعتماد الاتجاه.",
                page,
                "أعلى من الربع الثالث بثلاثة أمثال المدى الربيعي داخل فئة حساب من 20 فاتورة على الأقل",
                "فحص وصفي داخل الفترة، وقد تكون صفقات جملة سليمة.",
                basis="screen",
            )
    rfm, summary = customer_signals(p)
    late = sum(x["segment"] in ("review", "inactive") for x in rfm.values())
    if late:
        add(
            "inactivity",
            "تباعد زيارات العملاء",
            f"{late} حسابًا لم يسجّل فاتورة منذ 14 يومًا على الأقل.",
            "راجع آخر زيارة وتواريخ الفواتير قبل المتابعة.",
            "customers",
            "انقضاء 14 يومًا منذ آخر فاتورة حتى نهاية الفترة",
            "لا يثبت توقف العميل عن الشراء.",
            basis="calculated",
        )
    if (summary["topShare"] or 0) >= 40 and sum(v["frequency"] for v in rfm.values()) >= 10:
        add(
            "concentration",
            "تركّز مبيعات العملاء",
            f"حساب واحد يمثل {summary['topShare']}% من قيمة فواتير العملاء المرتبطة.",
            "تحقق من أن الحساب لا يجمع عدة مشترين.",
            "customers",
            "حصة ≥ 40% مع عشر فواتير عملاء مرتبطة على الأقل",
            "قد تمثل الفواتير المجمعة حسابًا وسيطًا.",
            basis="calculated",
        )
    return alerts
