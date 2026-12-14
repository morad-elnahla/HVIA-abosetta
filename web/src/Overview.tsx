import { useId, useState, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Pie,
  PieChart,
  Cell,
} from "recharts";
import {
  ArrowUpRight,
  ArrowDownRight,
  ArrowLeft,
  Box,
  Boxes,
  ChartNoAxesCombined,
  Wallet,
  ReceiptText,
  Coins,
  CreditCard,
  Store,
  Database,
  TriangleAlert,
  ChevronLeft,
  Users,
  Info,
  PackageOpen,
} from "lucide-react";
import {
  amount,
  date,
  num,
  type Report,
  type Totals,
  type Day,
  type Alert,
} from "./api";
import { Button, Empty, Modal, Select } from "./ui";

export const metrics = [
  {
    key: "sales",
    label: "إجمالي المبيعات",
    icon: Wallet,
    color: "teal",
    note: "قيمة فواتير البيع بعد الخصم وقبل المرتجعات، وتشمل فواتير العملاء والمستوردين والموردين غير الملغاة وغير المسودات. لا تعني اكتمال التسليم أو السداد.",
  },
  {
    key: "count",
    label: "عدد الفواتير",
    icon: ReceiptText,
    color: "blue",
    note: "كل فواتير البيع الصادرة في الفترة، بما فيها فواتير المبلغ فقط، باستثناء الملغاة والمسودات.",
  },
  {
    key: "avg",
    label: "متوسط قيمة الفاتورة",
    icon: Coins,
    color: "amber",
    note: "إجمالي المبيعات المفوترة مقسومًا على عدد الفواتير في الفترة.",
  },
  {
    key: "paid",
    label: "المدفوعات المسجلة",
    icon: CreditCard,
    color: "violet",
    note: "مجموع الدفعات المرفقة بفواتير الفترة، حسب تاريخ الفاتورة. قد تشمل دفعات زائدة ولا تمثّل حركة الخزينة.",
  },
] as const;
type Key = keyof Totals;
export const format = (k: Key, v: number | null) =>
  k === "count" ? num(v) : amount(v);

function Spark({ data, field }: { data: Day[]; field: Key }) {
  const id = useId();
  return (
    <div className="spark" dir="ltr">
      <AreaChart
        width={100}
        height={44}
        data={data}
        margin={{ top: 3, left: 1, right: 1, bottom: 0 }}
        accessibilityLayer={false}
      >
        <defs>
          <linearGradient id={id} x1="0" x2="0" y1="0" y2="1">
            <stop stopColor="currentColor" stopOpacity={0.22} />
            <stop offset="100%" stopColor="currentColor" stopOpacity={0.01} />
          </linearGradient>
        </defs>
        <Area
          dataKey={field}
          type="monotone"
          dot={false}
          isAnimationActive={false}
          stroke="currentColor"
          strokeWidth={2}
          fill={"url(#" + id + ")"}
          connectNulls
        />
      </AreaChart>
    </div>
  );
}
export function Delta({
  value,
  prev,
}: {
  value: number | null;
  prev?: number | null;
}) {
  if (!prev || value == null)
    return <span className="muted text-xs">لا مقارنة</span>;
  const change = (100 * (value - prev)) / prev;
  const Icon = change >= 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span
      aria-label={
        (change < 0 ? "انخفاض " : "ارتفاع ") +
        Math.abs(change).toFixed(1) +
        "% مقارنة بالفترة السابقة"
      }
      title={"مقارنة بالفترة السابقة"}
      dir="ltr"
      className={"delta " + (change < 0 ? "minus" : "")}
    >
      <Icon />
      {Math.abs(change).toFixed(1)}%
    </span>
  );
}
function Metrics({ r }: { r: Report }) {
  const [active, set] = useState<(typeof metrics)[number]>();
  return (
    <div className="metrics">
      {metrics.map((m) => (
        <button
          key={m.key}
          className={"panel metric " + m.color}
          onClick={() => set(m)}
        >
          <span className="row metricTitle">
            <i className="tile">
              <m.icon />
            </i>
            {m.label}
          </span>
          <strong className="value">
            <bdi dir="ltr">{num(r.totals[m.key])}</bdi>
            {m.key !== "count" && r.totals[m.key] != null && <small>ج.م</small>}
          </strong>
          <span className="row change">
            <Delta value={r.totals[m.key]} prev={r.previous?.[m.key]} />
          </span>
          {r.totals.count > 0 && <Spark data={r.days} field={m.key} />}
        </button>
      ))}
      {active && (
        <Modal title={active.label} close={() => set(undefined)}>
          <p>{active.note}</p>
          <small>
            أيام بها فواتير مسجلة خلال الفترة {r.recordedDays} من{" "}
            {r.days.length}
            {r.priorRecordedDays != null
              ? "، وفي الفترة السابقة " + r.priorRecordedDays
              : ""}
            . غياب التسجيل لا يثبت انعدام الطلب.
          </small>
          <div className="detailRows">
            {[
              [r.days, r.totals],
              [r.prior, r.previous],
            ].map(([series, data], i) => {
              const days = series as Day[];
              return (
                data && (
                  <div key={i}>
                    <span>
                      {date(days[0].day)} – {date(days.at(-1)!.day, true)}
                    </span>
                    <b>{format(active.key, (data as Totals)[active.key])}</b>
                  </div>
                )
              );
            })}
            {r.split.map((b) => (
              <div key={b.id}>
                <span>{b.name}</span>
                <strong>{format(active.key, b[active.key])}</strong>
              </div>
            ))}
          </div>
        </Modal>
      )}
    </div>
  );
}

function groupDays(rows: Day[], size: number) {
  const data = [];
  for (let i = 0; i < rows.length; i += size) {
    const sliced = rows.slice(i, i + size);
    data.push({
      day: rows[i].day,
      end: sliced.at(-1)!.day,
      value:
        Math.round(sliced.reduce((acc, d) => acc + d.sales, 0) * 100) / 100,
    });
  }
  return data;
}
export function Trend({ r }: { r: Report }) {
  const [interval, set] = useState(r.days.length > 60 ? "7" : "1");
  const [compare, toggle] = useState(true);
  const prior = groupDays(r.prior, Number(interval));
  const data = groupDays(r.days, Number(interval)).map((d, i) => ({
    ...d,
    prev: prior[i]?.value,
  }));
  return (
    <section className="panel chartPanel">
      <div className="between">
        <h2>حركة المبيعات</h2>
        <Select
          label="التجميع"
          value={interval}
          choices={{
            1: "يومي",
            ...(r.days.length > 7 ? { 7: "أسبوعي" } : {}),
            ...(r.days.length > 30 ? { 30: "كل 30 يومًا" } : {}),
          }}
          change={set}
          small
        />
      </div>
      <div className="row legend">
        <span>
          <i />
          الفترة الحالية
        </span>
        {r.previous ? (
          <button
            aria-pressed={compare}
            onClick={() => toggle(!compare)}
            title="إظهار أو إخفاء المقارنة"
          >
            <i />
            الفترة السابقة
          </button>
        ) : (
          <span>لا تتوفر فترة سابقة كاملة</span>
        )}
      </div>
      {r.totals.count === 0 ? (
        <Empty />
      ) : (
        <div className="plot" dir="ltr">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <AreaChart
              data={data}
              margin={{ top: 16, right: 24, left: 0, bottom: 4 }}
              accessibilityLayer
            >
              <defs>
                <linearGradient id="sales" x1="0" y1="0" x2="0" y2="1">
                  <stop stopColor="var(--chart-a)" stopOpacity={0.23} />
                  <stop
                    offset="100%"
                    stopColor="var(--chart-a)"
                    stopOpacity=".015"
                  />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                stroke="var(--color-border)"
                strokeDasharray="4 5"
              />
              <XAxis
                dataKey="day"
                minTickGap={20}
                tickMargin={13}
                tickFormatter={(s) => date(s)}
                tickLine={false}
                axisLine={false}
                interval="preserveStartEnd"
                height={38}
              />
              <YAxis
                domain={[0, "auto"]}
                tickCount={6}
                tickFormatter={(v) =>
                  v >= 1000 ? num(v / 1000) + " ألف" : num(v)
                }
                tickLine={false}
                axisLine={false}
                width={74}
                tickMargin={8}
              />
              <Tooltip
                cursor={{ stroke: "var(--color-teal)", strokeDasharray: "4" }}
                content={({ active, label }) => {
                  const i = data.findIndex((d) => d.day === label);
                  if (!active || i < 0) return null;
                  return (
                    <div dir="rtl" className="tip">
                      {[data[i], compare && prior[i]].map(
                        (d, j) =>
                          d && (
                            <div key={j}>
                              <span>
                                {date(d.day)}
                                {d.end !== d.day ? " – " + date(d.end) : ""}
                              </span>
                              <b>{amount(d.value)}</b>
                            </div>
                          ),
                      )}
                    </div>
                  );
                }}
              />
              {r.previous && compare && (
                <Area
                  type="monotone"
                  stroke="var(--chart-b)"
                  dataKey="prev"
                  strokeDasharray="6 5"
                  strokeWidth={2.25}
                  fill="none"
                  dot={data.length === 1}
                  isAnimationActive={false}
                />
              )}
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--chart-a)"
                fill="url(#sales)"
                strokeWidth={3}
                dot={data.length === 1}
                activeDot={{ r: 5, strokeWidth: 3 }}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
export function Branches({
  r,
  choose,
}: {
  r: Report;
  choose: (id: string) => void;
}) {
  const [key, set] = useState<"count" | "sales">("count");
  const [hover, focus] = useState(-1);
  const rows = r.split;
  const colors = rows.map(
    (d) =>
      "var(--slice-" +
      ["a", "b", "c", "d"][Object.keys(r.branches).indexOf(d.id) % 4] +
      ")",
  );
  const total = r.totals[key];
  return (
    <section className="panel donutPanel">
      <div className="between">
        <h2>أداء الفروع</h2>
        <Select
          label="توزيع الفروع"
          small
          choices={{ count: "الفواتير", sales: "المبيعات" }}
          value={key}
          change={(v) => set(v as typeof key)}
        />
      </div>
      {!total ? (
        <Empty />
      ) : (
        <>
          <div className="donut" dir="ltr">
            <PieChart width={186} height={186}>
              <Pie
                data={rows}
                dataKey={key}
                nameKey="name"
                innerRadius={65}
                outerRadius={86}
                paddingAngle={rows.length > 1 ? 2 : 0}
                cornerRadius={4}
                stroke="none"
                startAngle={90}
                endAngle={-270}
                isAnimationActive={false}
                onMouseEnter={(_, i) => focus(i)}
                onMouseLeave={() => focus(-1)}
                onClick={(_, i) => choose(rows[i].id)}
              >
                {rows.map((d, i) => (
                  <Cell
                    key={d.id}
                    fill={colors[i]}
                    opacity={hover === -1 || hover === i ? 1 : 0.5}
                  />
                ))}
              </Pie>
            </PieChart>
            <div dir="rtl">
              <strong className={key === "sales" ? "compact" : ""}>
                {num((rows[hover] || r.totals)[key])}
              </strong>
              <small>
                {rows[hover]?.name ??
                  (key === "sales" ? "جنيه مصري" : "إجمالي الفواتير")}
              </small>
            </div>
          </div>
          <div className="breakdown">
            {rows.map((b, i) => (
              <button
                key={b.id}
                onMouseEnter={() => focus(i)}
                onMouseLeave={() => focus(-1)}
                onClick={() => choose(b.id)}
                title={"تصفية حسب الفرع · " + amount(b.sales)}
              >
                <i style={{ background: colors[i] }} />
                {b.name}
                <b>{num(b[key])}</b>
                <span dir="ltr">{((b[key] * 100) / total).toFixed(1)}%</span>
              </button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export function PanelTitle({
  title,
  go,
  label = "عرض الكل",
}: {
  title: string;
  go?: () => void;
  label?: string;
}) {
  return (
    <div className="between panelTitle">
      <h2>{title}</h2>
      {go && (
        <button className="link" onClick={go}>
          {label}
          <ArrowLeft />
        </button>
      )}
    </div>
  );
}
const iconMap: Record<string, ReactNode> = {
  stock: <PackageOpen />,
  branch: <Store />,
  quality: <Database />,
  payment: <TriangleAlert />,
};
export function AlertItem({
  a,
  go,
  explain = false,
}: {
  a: Alert;
  go: () => void;
  explain?: boolean;
}) {
  return (
    <button className="alertItem" onClick={go}>
      <i
        className={
          "tile " +
          (a.kind === "stock" ? "red" : a.kind === "quality" ? "blue" : "amber")
        }
      >
        {iconMap[a.kind] || <Info />}
      </i>
      <span>
        {a.title}
        <small>{a.body}</small>
        {explain && (
          <small>
            {a.severity === "high"
              ? "أولوية عالية"
              : a.basis === "screen"
                ? "إشارة إحصائية"
                : "للمراجعة"}{" "}
            · {a.rule}. {a.limitation}
          </small>
        )}
      </span>
      <ChevronLeft />
    </button>
  );
}

export function Overview({
  r,
  choose,
  go,
}: {
  r: Report;
  choose: (s: string) => void;
  go: (s: string) => void;
}) {
  const [detail, set] = useState<number>();
  const [alert, show] = useState<Alert>();
  const product = r.products[detail ?? -1];
  return (
    <>
      <Metrics r={r} />
      <div className="duo">
        <Trend r={r} />
        <Branches r={r} choose={choose} />
      </div>
      <div className="duo">
        <section className="panel flush">
          <PanelTitle
            title="المنتجات الأكثر مبيعًا"
            go={() => go("sales?items=1")}
          />
          <div className="productGrid tableHead">
            <span>المنتج</span>
            <span>الكمية</span>
            <span>المبيعات</span>
            <span>مقارنة بالأول</span>
          </div>
          {r.products.map((p, i) => (
            <button className="productGrid" key={p.name} onClick={() => set(i)}>
              <span>
                <i className="tile">
                  <Box />
                </i>
                <bdi>{p.name}</bdi>
              </span>
              <span>{num(p.qty)}</span>
              <b>{amount(p.value)}</b>
              <span className="meter">
                <i
                  style={{ width: (100 * p.value) / r.products[0].value + "%" }}
                />
              </span>
            </button>
          ))}
          {!r.products.length && (
            <Empty text="لا توجد بنود منتجات لهذه الفترة" />
          )}
        </section>
        <section className="panel flush">
          <PanelTitle title="التنبيهات الذكية" go={() => go("alerts")} />
          {r.alerts.slice(0, 3).map((a) => (
            <AlertItem key={a.kind} a={a} go={() => show(a)} />
          ))}
          {!r.alerts.length && <Empty text="لا توجد تنبيهات" />}
        </section>
      </div>
      <div className="insights">
        {[
          [Users, "العملاء النشطون", r.customers, "customers"],
          [Boxes, "أصناف نفدت في آخر جرد", r.zeroStock, "inventory?status=نفد"],
          [ChartNoAxesCombined, "مؤشرات الأداء", null, "kpis"],
        ].map(([Icon, label, value, page]) => {
          const I = Icon as typeof Users;
          return (
            <button
              key={String(page)}
              className="panel row"
              onClick={() => go(String(page))}
            >
              <I />
              {String(label)} <b>{value as number}</b>
              <ChevronLeft />
            </button>
          );
        })}
      </div>
      {product && (
        <Modal title={product.name} close={() => set(undefined)}>
          <p>
            جُمعت البنود بالاسم المسجّل قبل خصم الفاتورة. لا تتوفر أكواد تربطها
            بالمخزون.
          </p>
          <div className="detailRows">
            <div>
              قيمة البنود<b>{amount(product.value)}</b>
            </div>
            <div>
              الكمية<b>{num(product.qty)}</b>
            </div>
            <div>
              عدد الفواتير<b>{product.orders}</b>
            </div>
          </div>
        </Modal>
      )}
      {alert && (
        <Modal title={alert.title} close={() => show(undefined)}>
          <p>{alert.body}</p>
          <small>
            {alert.rule}. {alert.limitation}
          </small>
          <Button variant="default" onClick={() => go(alert.target)}>
            عرض التفاصيل
            <ArrowLeft />
          </Button>
        </Modal>
      )}
    </>
  );
}
