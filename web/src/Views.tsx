import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowLeft,
  CheckCircle2,
  ShieldCheck,
  Database,
  Printer,
  RefreshCw,
} from "lucide-react";
import { api, amount, date, num, type Report } from "./api";
import { Button, Loading, Empty, Modal, Select } from "./ui";
import { AlertItem, Delta, format, metrics, PanelTitle } from "./Overview";
import { Notice, Stats, Records, type RecordsData } from "./Records";
import "./views.css";

const modelNames: Record<string, string> = {
  naive: "آخر يوم",
  ma7: "متوسط 7 أيام",
  ma21: "متوسط 21 يومًا",
  ses: "التمهيد الأسي",
};
type Forecast = {
  forecast: null | {
    model: string;
    validationBlocks: number;
    selection: string;
    wape: number | null;
    rmse: number;
    positiveDays: number;
    historyDays: number;
    history: { day: string; sales: number }[];
    comparison: Record<string, { holdout: { mae: number } }>;
    daily: number;
    week: number;
    mae: number;
    low: number;
    high: number;
    points: { day: string; value: number }[];
  };
};
type Quality = {
  imported: string;
  source: string;
  rows: Record<string, number>;
  counts: Record<string, number>;
  stores: Record<string, number>;
};
type Kpi = {
  receiptsByDate: number;
  billedGap: number;
  overpaymentValue: number;
  repCoverage: number | null;
  amountOnlyValue: number;
  discount: number;
  returns: number;
  net: number;
  expenses: number | null;
  purchases: number;
  purchasePaid: number;
  void: number;
  voidPurchase: number;
  fullyPaid: number;
  overpaid: number;
  parties: Record<string, number>;
};
function List({
  values,
  title,
}: {
  values: [string, ReactNode][];
  title: string;
}) {
  return (
    <section className="panel listPanel">
      <h2>{title}</h2>
      <div className="detailRows">
        {values.map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <b>{v}</b>
          </div>
        ))}
      </div>
    </section>
  );
}
function Indicators({ r, d }: { r: Report; d: Kpi }) {
  const [active, show] = useState<(typeof metrics)[number]>();
  return (
    <>
      <section className="panel flush kpis">
        <PanelTitle
          title="المقارنة بالفترة السابقة"
          go={() => window.print()}
          label="طباعة التقرير"
        />
        <div className="compareRow tableHead">
          <span>المؤشر</span>
          <span>الفترة الحالية</span>
          <span>الفترة السابقة</span>
          <span>التغيّر</span>
        </div>
        {metrics.map((m) => (
          <button key={m.key} onClick={() => show(m)} className="compareRow">
            <span className="row">
              <i className={"tile " + m.color}>
                <m.icon />
              </i>
              {m.label}
            </span>
            <b>{format(m.key, r.totals[m.key])}</b>
            <span>{r.previous ? format(m.key, r.previous[m.key]) : "—"}</span>
            <Delta value={r.totals[m.key]} prev={r.previous?.[m.key]} />
          </button>
        ))}
      </section>
      <div className="pair">
        <List
          title="المبيعات والمرتجعات"
          values={[
            ["خصومات ضمن الفواتير", amount(d.discount)],
            ["قيمة المرتجعات", amount(d.returns)],
            ["المبيعات بعد المرتجعات", amount(d.net)],
            ["فواتير بيع ملغاة", d.void],
            ["قيمة فواتير المبلغ فقط", amount(d.amountOnlyValue)],
            [
              "الربط بمندوب مبيعات",
              d.repCoverage == null ? "—" : num(d.repCoverage) + "%",
            ],
            ["فواتير مغطاة بالدفعات", d.fullyPaid],
            ["منها فواتير بدفع زائد", d.overpaid],
          ]}
        />
        <List
          title="المشتريات والمصروفات"
          values={[
            ["مشتريات التوريد", amount(d.purchases)],
            ["دفعات فواتير الشراء", amount(d.purchasePaid)],
            ["مشتريات ملغاة", d.voidPurchase],
            [
              "المصروفات المسجّلة",
              d.expenses === null ? "بلا توزيع على الفروع" : amount(d.expenses),
            ],
            ["تكلفة المبيعات", "غير متاحة"],
            ["الربح", "غير متاح"],
            ["دفعات البيع بتاريخ الدفع", amount(d.receiptsByDate)],
            ["دفعات زائدة", amount(d.overpaymentValue)],
          ]}
        />
      </div>
      <List
        title="المبيعات حسب نوع الحساب"
        values={Object.entries({
          customer: "العملاء",
          importer: "المستوردون",
          supplier: "الموردون",
        }).map(([k, label]) => [label, amount(d.parties[k])])}
      />
      <Notice>
        مجموع الفروق غير المغطاة على مستوى كل فاتورة {amount(d.billedGap)} قبل
        التسويات. لا تعبر عن رصيد مستحق مؤكد. يُحتسب المرتجع بتاريخ تسجيله. لا
        يتيح المصدر تأكيد اكتمال البيع أو حساب الربح لغياب حالة الإتمام وتكلفة
        البنود.
      </Notice>
      {active && (
        <Modal title={active.label} close={() => show(undefined)}>
          <p>{active.note}</p>
        </Modal>
      )}
    </>
  );
}
function Projection({ d }: { r: Report; d: Forecast["forecast"] }) {
  if (!d)
    return (
      <section className="panel">
        <Empty text="البيانات غير كافية للتوقع">
          <p>
            اختر 28 يومًا على الأقل، تشمل 14 يوم بيع في آخر 28 يومًا، وثلاثة أيام
            بيع في آخر أسبوع، وسبعة أيام بيع مرصودة في الأسابيع الثلاثة السابقة
            له.
          </p>
        </Empty>
      </section>
    );
  const history = d.history.slice(-21).map((v, i) => ({
    day: v.day,
    actual: v.sales,
    value: i === 20 ? v.sales : null,
  }));
  const data = [...history, ...d.points];
  return (
    <>
      <Stats
        items={[
          ["توقع الأيام السبعة التالية", amount(d.week)],
          ["المتوسط اليومي", amount(d.daily)],
          ["متوسط الخطأ اليومي", amount(d.mae)],
        ]}
      />
      <section className="panel chartPanel">
        <h2>
          التوقع من {date(d.points[0].day)} إلى {date(d.points[6].day, true)}
        </h2>
        <div className="row legend">
          <span>
            <i />
            الفواتير المعروفة بنهاية الفترة
          </span>
          <span>
            <i className="futureLine" />
            التقدير
          </span>
        </div>
        <div dir="ltr" className="plot">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart
              data={data}
              margin={{ top: 15, right: 25, left: 0, bottom: 8 }}
            >
              <CartesianGrid
                stroke="var(--color-border)"
                strokeDasharray="4 5"
                vertical={false}
              />
              <XAxis
                axisLine={false}
                tickLine={false}
                dataKey="day"
                minTickGap={22}
                tickMargin={12}
                tickFormatter={(v) => date(v)}
              />
              <YAxis
                width={74}
                axisLine={false}
                tickLine={false}
                tickFormatter={(v) => num(v / 1000) + " ألف"}
              />
              <Tooltip
                content={({ active, payload, label }) =>
                  active && payload?.length ? (
                    <div dir="rtl" className="tip">
                      {date(String(label))}
                      <b className="block">
                        {amount(Number(payload[0].value))}
                      </b>
                    </div>
                  ) : null
                }
              />
              <Area
                dataKey="actual"
                stroke="var(--chart-a)"
                fill="var(--chart-a)"
                fillOpacity={0.1}
                type="monotone"
                strokeWidth={2.6}
                isAnimationActive={false}
              />
              <Line
                dataKey="value"
                stroke="var(--chart-b)"
                strokeDasharray="6 4"
                strokeWidth={3}
                isAnimationActive={false}
                dot={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </section>
      <div className="pair">
        <List
          title="نطاق استرشادي لليوم الواحد"
          values={[
            ["الحد الأدنى", amount(d.low)],
            ["الحد الأعلى", amount(d.high)],
          ]}
        />
        <section className="panel listPanel">
          <h2>كيف حُسب التوقع؟</h2>
          <p>
            {modelNames[d.model]} ·{" "}
            {d.selection === "fixed_ma21"
              ? "اختيار مسبق لقصر الفترة"
              : "اختيار من اختبارات زمنية سابقة"}
            . عدد أسابيع التحقق {d.validationBlocks}. احتُفظ بالأسبوع الأخير
            للاختبار. الخطأ المرجح المطلق فيه{" "}
            {d.wape == null ? "غير متاح" : num(d.wape) + "%"}، وجذر متوسط مربعات
            الخطأ {amount(d.rmse)}.
            {d.comparison.naive.holdout.mae < d.mae &&
              " كان الاعتماد على آخر يوم أدق في هذا الأسبوع."}
          </p>
        </section>
      </div>
      <Notice>
        تقدير استرشادي للفواتير المسجّلة فقط. ظهرت قيم موجبة في {d.positiveDays}{" "}
        من {d.historyDays} يومًا. الأيام الخالية من التسجيل لا تثبت انعدام الطلب.
        النطاق مبني على المئين التسعين للأخطاء المطلقة، وليس فاصل ثقة. لا تعتمد
        عليه وحده للتوريد.
      </Notice>
    </>
  );
}
function Audit({ d }: { d: Quality }) {
  const [more, set] = useState(false);
  const issues: Record<string, string> = {
    missing_product: "بنود مبيعات دون كود صنف صالح",
    missing_cost: "بنود دون تكلفة مسجّلة",
    unassigned: "فواتير بيع بلا فرع",
    unassigned_purchases: "مشتريات بلا فرع",
    unmarked_purchases: "مشتريات بلا حقل حالة في المصدر",
    amount_only: "فواتير بمبلغ فقط",
    overpaid: "فواتير بدفعة زائدة",
    duplicates: "سجلات مكررة مستبعدة",
    orphan_party: "فواتير بلا حساب مرتبط",
    missing_rep: "فواتير بيع دون مندوب مرتبط",
    preinvoice_payments: "دفعات تسبق تاريخ الفاتورة",
    late_entry: "فواتير بيع أُدخلت بتاريخ لاحق",
  };
  const titles: Record<string, string> = {
    branches: "الفروع",
    representatives: "مندوبو المبيعات",
    parties: "العملاء وجهات التوريد",
    products: "الأصناف",
    balances: "أرصدة المخزون",
    documents: "البيع والشراء مع الملغى",
    lines: "بنود الفواتير",
    payments: "الدفعات",
    events: "المرتجعات والمصروفات",
  };
  return (
    <>
      <div className="panel pipeline">
        <i className="tile teal">
          <CheckCircle2 />
        </i>
        <div>
          <h2>اكتمل استيراد البيانات</h2>
          <p>
            وقت الاستيراد بتوقيت القاهرة ·{" "}
            {new Date(d.imported).toLocaleString("ar-EG-u-nu-latn", {
              timeZone: "Africa/Cairo",
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </p>
        </div>
        <Button onClick={() => set(true)}>
          <Database />
          المصدر
        </Button>
      </div>
      <Notice>
        تخص النتائج آخر نسخة كاملة. قد يجتمع أكثر من تنبيه في البند نفسه. لا
        يُحتسب ربح تقديري، ولا تُربط البنود بالمخزون على أساس تشابه الاسم.
      </Notice>
      <div className="pair">
        <List
          title="نتائج فحوص الجودة"
          values={Object.entries(issues).map(([k, v]) => [
            v,
            <span className={d.counts[k] ? "warning" : ""}>
              {num(d.counts[k] || 0)}
            </span>,
          ])}
        />
        <List
          title="السجلات المحمّلة"
          values={Object.entries(titles).map(([k, v]) => [v, num(d.rows[k])])}
        />
      </div>
      {more && (
        <Modal title="نسخة المصدر" close={() => set(false)}>
          <p>
            النسخة بتاريخ {date(d.source, true)}. لم تُستورد بيانات الدخول أو
            جهات الاتصال.
          </p>
          <div className="detailRows">
            {Object.entries({
              invoices: "فواتير البيع",
              supplierPurchases: "فواتير الشراء",
              customers: "العملاء",
              suppliers: "الموردون",
              returns: "المرتجعات",
              expenses: "المصروفات",
              inventoryBalances: "أرصدة المخزون",
            }).map(([k, v]) => (
              <div key={k}>
                {v}
                <b>{d.stores[k]}</b>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </>
  );
}
function Alerts({ r, go }: { r: Report; go: (path: string) => void }) {
  const [value, set] = useState("");
  const list = r.alerts.filter((a) => !value || a.kind === value);
  return (
    <>
      <section className="panel flush alerts">
        <div className="panelTitle between">
          <h2>تنبيهات تستحق المتابعة</h2>
          <Select
            label="نوع التنبيه"
            choices={{
              "": "كل الأنواع",
              stock: "المخزون",
              branch: "الفروع",
              quality: "الجودة",
              payment: "الدفعات",
              decline: "المبيعات",
              supplier: "المشتريات",
              unusual_sale: "قيم البيع الشاذة",
              unusual_purchase: "قيم الشراء الشاذة",
              concentration: "تركّز العملاء",
              inactivity: "تباعد الزيارات",
            }}
            value={value}
            change={set}
            small
          />
        </div>
        {list.map((a) => (
          <AlertItem explain key={a.kind} a={a} go={() => go(a.target)} />
        ))}
        {!list.length && <Empty text="لا توجد تنبيهات مطابقة" />}
      </section>
      <Notice>
        تعتمد التنبيهات على الفواتير خلال الفترة المحددة. يُفحص نفاد المخزون على
        مستوى المخزن الرئيسي في آخر نسخة.
      </Notice>
    </>
  );
}
function Settings({ go }: { go: (s: string) => void }) {
  const [confirm, set] = useState(false);
  return (
    <>
      <div className="pair">
        <List
          title="تفضيلات العرض"
          values={[
            ["اللغة", "العربية"],
            ["عملة التقارير", "الجنيه المصري"],
            ["المنطقة الزمنية", "القاهرة"],
            ["بداية التقرير", "آخر 30 يومًا من البيانات"],
          ]}
        />
        <section className="panel listPanel">
          <h2>الحساب والخصوصية</h2>
          <p className="row">
            <ShieldCheck />
            جلسة خاصة لمدة 8 ساعات
          </p>
          <p>
            تُحفظ حالة القائمة على هذا الجهاز. تعيد التهيئة فتح القائمة وإزالة
            عوامل تصفية التقرير.
          </p>
          <Button onClick={() => set(true)}>
            <RefreshCw />
            إعادة ضبط العرض
          </Button>
        </section>
      </div>
      <div className="panel row flex-wrap">
        <Button onClick={() => window.print()}>
          <Printer />
          طباعة الإعدادات
        </Button>
        <Button onClick={() => go("quality")}>
          مراجعة جودة البيانات
          <ArrowLeft />
        </Button>
      </div>
      {confirm && (
        <Modal title="إعادة ضبط العرض؟" close={() => set(false)}>
          <p>ستعود إلى النظرة العامة بكل الفروع والفترة الافتراضية.</p>
          <Button
            variant="default"
            onClick={() => {
              localStorage.removeItem("rail");
              window.location.assign("/");
            }}
          >
            تأكيد إعادة الضبط
          </Button>
        </Modal>
      )}
    </>
  );
}
export default function Views({
  name,
  r,
  go,
  query,
}: {
  name: string;
  r: Report;
  go: (s: string) => void;
  query: string;
}) {
  const local = ["alerts", "settings"].includes(name);
  const { data, error, refetch } = useQuery({
    queryKey: ["view", name, query],
    queryFn: () =>
      api<RecordsData | Kpi | Forecast | Quality>(
        "views/" + name + "?" + query,
      ),
    enabled: !local,
  });
  if (name === "settings") return <Settings go={go} />;
  if (name === "alerts") return <Alerts r={r} go={go} />;
  if (error)
    return (
      <section className="panel">
        <Empty text="تعذر تحميل البيانات" error>
          <Button onClick={() => refetch()}>إعادة المحاولة</Button>
        </Empty>
      </section>
    );
  if (!data) return <Loading />;
  if ("rows" in data && "counts" in data) return <Audit d={data} />;
  if ("rows" in data)
    return (
      <Records
        data={data}
        kind={name as "sales" | "customers" | "suppliers" | "inventory"}
        r={r}
      />
    );
  if ("forecast" in data) return <Projection d={data.forecast} r={r} />;
  return <Indicators d={data} r={r} />;
}
