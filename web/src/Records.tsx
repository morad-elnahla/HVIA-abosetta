import { useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Download,
  Filter,
  Info,
  Search,
  Package,
  UserRound,
  Truck,
  Receipt,
  Box,
} from "lucide-react";
import { amount, csv, date, num, type Report } from "./api";
import { Button, Empty, Modal, Select } from "./ui";
import { Trend, Branches } from "./Overview";

type Kind = "customers" | "sales" | "suppliers" | "inventory" | "items";
type Column =
  | "name"
  | "day"
  | "value"
  | "qty"
  | "status"
  | "branch"
  | "count"
  | "paid"
  | "sku"
  | "party"
  | "sales"
  | "orders"
  | "recency"
  | "threshold"
  | "discount";
type Value = string | number | null;
const segments: Record<string, string> = {
  unobserved: "دون فواتير مرصودة",
  inactive: "غير نشط منذ 30 يومًا",
  review: "تستحق المتابعة",
  high_value: "قيمة مرتفعة",
  frequent: "متكرر الزيارة",
  first_seen: "ظهور أول حديث",
  insufficient: "تاريخ غير كافٍ",
  repeat: "زيارة متكررة",
};
const rate = (value: number | null) =>
  value == null ? "غير متاح" : num(value) + "%";
type Row = Partial<Record<Column, Value>> & {
  name: string;
  status?: string;
  day?: string;
  kind?: string;
  rfm?: {
    recency: number | null;
    visits: number;
    segment: string;
    interval: number | null;
  };
  representative?: string;
  catalogValue?: number | null;
  abc?: string;
  share?: number;
  change?: number | null;
  activeDays?: number;
  history?: Row[];
  items?: Row[];
  payments?: Row[];
  locations?: Row[];
};
export type RecordsData = {
  catalogValue: number | null;
  pareto: { topCount: number; topShare: number | null; singleDay: number };
  behavior?: {
    repeatRate: number | null;
    repeatDayRate: number | null;
    meanSpend: number | null;
    topShare: number | null;
    frequency: number | null;
    cohorts: {
      monday: string;
      size: number;
      windows: { eligible: number; buyers: number }[];
    }[];
  };
  sourcing?: { growth: number | null; topThreeShare: number | null };
  rows: Row[];
  products: Row[];
  methods: Record<string, number>;
  active: number;
  repeat: number;
  unassigned: number;
  total: number;
  zero: number;
  low: number;
  thresholds: number;
};
const common: Partial<Record<Column, string>> = {
  value: "القيمة",
  qty: "الكمية",
  status: "الحالة",
  day: "التاريخ",
  count: "عدد الفواتير",
  paid: "المدفوعات",
  sales: "المبيعات",
  party: "الحساب",
  branch: "الفرع",
  orders: "عدد الفواتير",
  recency: "أيام منذ آخر شراء",
  threshold: "حد التنبيه",
  discount: "الخصم",
  sku: "كود الصنف",
};
type Spec = {
  title: string;
  icon: typeof Box;
  columns: Column[];
  more: Column[];
  labels: Partial<Record<Column, string>>;
};
const specs: Record<Kind, Spec> = {
  sales: {
    title: "سجل الفواتير",
    icon: Receipt,
    columns: ["name", "party", "day", "value", "status"],
    more: ["branch", "paid", "discount"],
    labels: { name: "رقم الفاتورة", value: "إجمالي الفاتورة" },
  },
  items: {
    title: "مبيعات المنتجات",
    icon: Box,
    columns: ["name", "qty", "orders", "value"],
    more: [],
    labels: { name: "اسم المنتج", value: "قيمة البنود" },
  },
  customers: {
    title: "سجل العملاء",
    icon: UserRound,
    columns: ["name", "status", "count", "day", "value"],
    more: ["paid"],
    labels: {
      name: "العميل",
      day: "آخر شراء",
      value: "قيمة المبيعات",
      status: "نمط الشراء",
    },
  },
  suppliers: {
    title: "الموردون والمستوردون",
    icon: Truck,
    columns: ["name", "status", "count", "day", "value"],
    more: ["paid", "sales"],
    labels: {
      name: "الجهة",
      day: "آخر توريد",
      value: "قيمة المشتريات",
      status: "النوع",
      sales: "مبيعات لهذه الجهة",
    },
  },
  inventory: {
    title: "أرصدة الأصناف",
    icon: Package,
    columns: ["name", "sku", "qty", "value", "status"],
    more: ["threshold"],
    labels: { name: "الصنف", value: "إجمالي المشتريات", qty: "الرصيد" },
  },
};

function show(row: Row, c: Column) {
  const v = row[c];
  if (v == null) return "—";
  if (c === "day") return date(v as string, true);
  if (typeof v === "number")
    return ["value", "paid", "discount", "sales"].includes(c)
      ? amount(v)
      : num(v);
  return v;
}
const partyTypes: Record<string, string> = {
  customer: "عميل",
  importer: "مستورد",
  supplier: "مورد",
};
function Detail({
  kind,
  row,
  close,
}: {
  kind: Kind;
  row: Row;
  close: () => void;
}) {
  const spec = specs[kind];
  return (
    <Modal title={row.name} close={close}>
      <div className="detailRows">
        {kind === "sales" && (
          <div>
            مندوب المبيعات<b>{row.representative ?? "غير مرتبط"}</b>
          </div>
        )}
        {row.rfm && (
          <>
            <div>
              شريحة العميل<b>{segments[row.rfm.segment]}</b>
            </div>
            <div>
              أيام الشراء في الفترة<b>{row.rfm.visits}</b>
            </div>
            <div>
              الأيام منذ آخر فاتورة مرصودة<b>{num(row.rfm.recency)}</b>
            </div>
            <div>
              وسيط الفاصل بين أيام الشراء
              <b>
                {row.rfm.interval == null
                  ? "غير كافٍ"
                  : num(row.rfm.interval) + " يوم"}
              </b>
            </div>
          </>
        )}
        {kind === "items" && (
          <>
            <div>
              فئة القيمة ونسبة البنود
              <bdi>
                {row.abc ?? "—"} · {rate(row.share ?? null)}
              </bdi>
            </div>
            <div>
              أيام بها بنود مسجّلة<b>{row.activeDays}</b>
            </div>
            <div>
              تغير القيمة عن الفترة السابقة<bdi>{rate(row.change ?? null)}</bdi>
            </div>
          </>
        )}
        {kind === "inventory" && (
          <div>
            تقدير الرصيد بتكلفة الدليل
            <b>
              {row.catalogValue == null ? "غير متاح" : amount(row.catalogValue)}
            </b>
          </div>
        )}
        {row.kind && (
          <div>
            نوع الحساب<b>{partyTypes[row.kind]}</b>
          </div>
        )}
        {[...spec.columns.slice(1), ...spec.more].map((c) => (
          <div key={c}>
            {spec.labels[c] || common[c]}
            <bdi>{show(row, c)}</bdi>
          </div>
        ))}
      </div>
      {(
        [
          ["history", "الفواتير حسب التاريخ"],
          ["items", "بنود الفاتورة"],
          ["payments", "الدفعات المسجلة"],
          ["locations", "المخازن"],
        ] as const
      ).map(([key, label]) => {
        const list = row[key];
        if (!list) return null;
        if (!list.length)
          return (
            <p key={key}>
              {
                {
                  history: "لا توجد فواتير لهذه الجهة خلال الفترة.",
                  items: "فاتورة بمبلغ فقط، دون بنود.",
                  payments: "لا توجد دفعات مسجلة.",
                  locations: "لم يسجّل رصيد.",
                }[key]
              }
            </p>
          );
        return (
          <section className="detailRows" key={key}>
            <h3>{label}</h3>
            {list.map((d, i) => (
              <div key={i}>
                <span>
                  <bdi>{d.name === "MAIN" ? "المخزن الرئيسي" : d.name}</bdi>
                  {d.day && <small> · {date(d.day, true)}</small>}
                  {d.qty != null && <small> · الكمية {show(d, "qty")}</small>}
                </span>
                {d.value != null && <b>{show(d, "value")}</b>}
              </div>
            ))}
          </section>
        );
      })}
      {kind === "items" && (
        <p>القيمة قبل خصم الفاتورة، والتجميع بالاسم المسجّل.</p>
      )}
    </Modal>
  );
}
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="notice">
      <Info />
      <div>{children}</div>
    </div>
  );
}
export function Stats({ items }: { items: [string, ReactNode][] }) {
  return (
    <div className={"panel stats " + (items.length === 3 ? "triple" : "")}>
      {items.map(([k, v]) => (
        <div key={k}>
          <span>{k}</span>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}

function Table({
  rows,
  kind,
  initial = "",
}: {
  rows: Row[];
  kind: Kind;
  initial?: string;
}) {
  const [search, set] = useState(""),
    [page, move] = useState(0),
    [selected, open] = useState<Row>();
  const [status, filter] = useState(initial);
  const [sort, order] = useState<{ key: Column; dir: number }>();
  const spec = specs[kind],
    Icon = spec.icon;
  const columns = spec.columns;
  const title = (c: Column) => spec.labels[c] || common[c] || c;
  const states = Array.from(new Set(rows.map((d) => d.status))).filter(
    (v): v is string => !!v,
  );
  const results = rows.filter(
    (row) =>
      (!status || row.status === status) &&
      [...columns, ...spec.more].some((c) =>
        show(row, c)
          .toLocaleLowerCase()
          .includes(search.trim().toLocaleLowerCase()),
      ),
  );
  if (sort)
    results.sort((a, b) => {
      const x = a[sort.key],
        y = b[sort.key];
      if (x == null || y == null) return x == null ? 1 : -1;
      return (
        sort.dir *
        (typeof x === "number" && typeof y === "number"
          ? x - y
          : String(x).localeCompare(String(y), "ar", { numeric: true }))
      );
    });
  const count = 8,
    total = Math.ceil(results.length / count);
  function download() {
    const fields = columns.concat(spec.more);
    csv("ABO-" + kind, [
      fields.map(title),
      ...results.map((d) => fields.map((c) => d[c] ?? null)),
    ]);
  }
  return (
    <section className="panel flush records">
      <div className="toolbar">
        <h2>
          {spec.title}
          <span>{results.length}</span>
        </h2>
        <div className="tools">
          <span className="input">
            <Search />
            <input
              aria-label="بحث في الجدول"
              placeholder="بحث في السجل..."
              value={search}
              onChange={(e) => {
                set(e.target.value);
                move(0);
              }}
            />
          </span>
          {(states.length > 0 || status) && (
            <Select
              label="تصفية"
              icon={<Filter />}
              value={status}
              choices={{
                "": "الكل",
                ...Object.fromEntries(states.map((k) => [k, k])),
                ...(status ? { [status]: status } : {}),
              }}
              change={(s) => {
                filter(s);
                move(0);
              }}
            />
          )}
          <Button
            size="icon"
            aria-label="تنزيل نتائج الجدول"
            disabled={!results.length}
            onClick={download}
          >
            <Download />
          </Button>
        </div>
      </div>
      <div className="sortMobile">
        <Select
          small
          label="ترتيب"
          value={sort?.key || ""}
          choices={{
            "": "الترتيب الأصلي",
            ...Object.fromEntries(columns.map((c) => [c, title(c)])),
          }}
          change={(v) => {
            order(v ? { key: v as Column, dir: 1 } : undefined);
            move(0);
          }}
        />
        {sort && (
          <Button size="sm" onClick={() => order({ ...sort, dir: -sort.dir })}>
            {sort.dir === 1 ? "تصاعدي" : "تنازلي"}
          </Button>
        )}
      </div>
      <table>
        <thead>
          <tr>
            {columns.map((c) => {
              const Arrow =
                sort?.key === c
                  ? sort.dir === 1
                    ? ArrowUp
                    : ArrowDown
                  : ArrowUpDown;
              return (
                <th
                  key={c}
                  aria-sort={
                    sort?.key === c
                      ? sort.dir === 1
                        ? "ascending"
                        : "descending"
                      : "none"
                  }
                >
                  <button
                    onClick={() => {
                      move(0);
                      order({ key: c, dir: sort?.key === c ? -sort.dir : 1 });
                    }}
                  >
                    {title(c)}
                    <Arrow />
                  </button>
                </th>
              );
            })}
            <th aria-label="التفاصيل" />
          </tr>
        </thead>
        <tbody>
          {results.slice(count * page, count * (page + 1)).map((row, i) => (
            <tr key={i} onClick={() => open(row)}>
              {columns.map((c, j) => (
                <td key={c} data-label={title(c)}>
                  {j === 0 ? (
                    <button className="row" aria-label={"تفاصيل " + row.name}>
                      <i className="tile">
                        <Icon />
                      </i>
                      <bdi>{row.name}</bdi>
                    </button>
                  ) : c === "status" ? (
                    <span className="tag" data-state={row.status}>
                      {row.status}
                    </span>
                  ) : (
                    <bdi>{show(row, c)}</bdi>
                  )}
                </td>
              ))}
              <td>
                <ChevronLeft />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {!results.length ? (
        <Empty text="لا توجد سجلات مطابقة">
          {(search || status) && (
            <Button
              onClick={() => {
                set("");
                filter("");
                move(0);
              }}
            >
              مسح البحث والتصفية
            </Button>
          )}
        </Empty>
      ) : (
        <div className="between pagination">
          <small>
            عرض {page * count + 1} –{" "}
            {Math.min((page + 1) * count, results.length)} من {results.length}
          </small>
          <div className="row">
            <Button
              size="icon"
              aria-label="السابق"
              disabled={page === 0}
              onClick={() => move(page - 1)}
            >
              <ChevronRight />
            </Button>
            <span>
              {page + 1} من {total}
            </span>
            <Button
              size="icon"
              aria-label="التالي"
              disabled={page + 1 >= total}
              onClick={() => move(page + 1)}
            >
              <ChevronLeft />
            </Button>
          </div>
        </div>
      )}
      {selected && (
        <Detail kind={kind} row={selected} close={() => open(undefined)} />
      )}
    </section>
  );
}

export function Records({
  r,
  kind,
  data,
}: {
  r: Report;
  kind: Kind;
  data: RecordsData;
}) {
  const [params, setParams] = useSearchParams();
  const items = kind === "sales" && params.has("items");
  const trends = kind === "sales" && params.has("trends");
  const [analysis, expand] = useState(false);
  const tab = items ? "items" : kind;
  const missing = kind === "sales" && params.has("missing");
  function change(key: string) {
    const q = new URLSearchParams(params);
    q.delete("missing");
    if (key === "trends") q.set("trends", "1");
    else q.delete("trends");
    q.delete("status");
    if (key === "items") q.set("items", "1");
    else q.delete("items");
    setParams(q);
  }
  const stats: Record<string, [string, ReactNode][]> = {
    sales: [
      ["المبيعات المفوترة", amount(r.totals.sales)],
      ["عدد الفواتير", r.totals.count],
      ["متوسط الفاتورة", amount(r.totals.avg)],
      ["المدفوعات المسجلة", amount(r.totals.paid)],
    ],
    inventory: [
      ["أصناف مسجّلة", data.rows.length],
      ["أصناف نافدة", data.zero],
      ["تحت حد التنبيه", data.low],
      ["أصناف بحد تنبيه موجب", data.thresholds],
    ],
    suppliers: [
      ["الجهات المسجّلة", data.rows.length],
      ["جهات التوريد النشطة", data.active],
      ["فواتير بدون فرع", data.unassigned],
      ["إجمالي المشتريات", amount(data.total)],
    ],
    customers: [
      ["العملاء المسجّلون", data.rows.length],
      ["العملاء النشطون", data.active],
      ["عملاء متكررون", data.repeat],
      ["مبيعات العملاء", amount(data.total)],
    ],
  };
  return (
    <>
      <Stats items={stats[kind]} />
      {kind === "sales" && (
        <>
          <div className="salesTabs">
            <div className="tabs">
              {["sales", "items", "trends"].map((k, i) => (
                <button
                  key={k}
                  aria-pressed={(trends ? "trends" : tab) === k}
                  onClick={() => change(k)}
                >
                  {["الفواتير", "المنتجات", "الاتجاهات"][i]}
                </button>
              ))}
            </div>
            {!items && !trends && (
              <div className="methodList">
                {Object.entries(data.methods).map(([k, v]) => (
                  <span key={k}>
                    <bdi>{k}</bdi> <b>{amount(v)}</b>
                  </span>
                ))}
              </div>
            )}
          </div>
          {trends ? (
            <div className="duo">
              <Trend r={r} />
              <Branches
                r={r}
                choose={(branch) => {
                  const q = new URLSearchParams(params);
                  q.set("branch", branch);
                  setParams(q);
                }}
              />
            </div>
          ) : (
            <Notice>
              {items
                ? (data.pareto.topCount
                    ? "فئة A تضم " +
                      data.pareto.topCount +
                      " اسمًا وتمثل " +
                      rate(data.pareto.topShare) +
                      " من قيمة البنود. "
                    : "") +
                  "التجميع بالاسم قبل الخصم، دون فواتير المبلغ فقط. لا يثبت غياب الاسم انعدام الطلب."
                : "يضم السجل الفواتير الملغاة للمراجعة. تُستبعد الملغاة والمسودات من مؤشرات المبيعات والمدفوعات."}
            </Notice>
          )}
          {missing && (
            <Button className="self-start" onClick={() => change("sales")}>
              فواتير بدون فرع · عرض الكل
            </Button>
          )}
        </>
      )}
      {kind === "inventory" && (
        <Notice>
          {data.catalogValue !== null &&
            "تقدير الرصيد بتكلفة دليل الأصناف " +
              amount(data.catalogValue) +
              "، ويحتاج إلى مطابقة مع الجرد الفعلي. "}
          آخر أرصدة كل المواقع في {date(r.asOf, true)}. تشمل المشتريات جميع
          الفترات المتاحة.{" "}
          {!data.thresholds && "لم تُحدَّد حدود موجبة لإعادة الطلب في المصدر."}
        </Notice>
      )}
      {kind === "suppliers" && (
        <Notice>
          يعتمد الترتيب على مشتريات التوريد فقط. تظهر المبيعات لنفس الجهة منفصلة
          في تفاصيلها.{" "}
          {data.unassigned > 0 &&
            "يوجد شراء غير موزع على الفروع، فراجع التغطية قبل المقارنة."}
        </Notice>
      )}
      {kind === "customers" && (
        <Notice>
          يظهر جميع العملاء المسجّلين، ويُحتسب النشاط من فواتير العملاء فقط خلال
          الفترة. اختر عميلًا لعرض آخر شراء وتكرار الشراء وقيمته.
        </Notice>
      )}
      {(kind === "customers" || kind === "suppliers") && (
        <section className="panel mix">
          <button
            aria-expanded={analysis}
            className="between w-full"
            onClick={() => expand(!analysis)}
          >
            <h2>
              {kind === "customers"
                ? "توزيع العملاء حسب تكرار الشراء"
                : "تركّز المشتريات حسب الجهة"}
            </h2>
            <span className="link">
              {analysis ? "إخفاء التحليل" : "عرض التحليل"}
            </span>
          </button>
          {analysis && <Mix data={data} customers={kind === "customers"} />}
        </section>
      )}
      {!trends && (
        <Table
          key={tab + params.toString()}
          kind={tab}
          initial={params.get("status") || ""}
          rows={
            items
              ? data.products
              : missing
                ? data.rows.filter(
                    (d) =>
                      d.branch === "غير محدد" &&
                      d.status !== "ملغاة" &&
                      d.status !== "مسودة",
                  )
                : data.rows
          }
        />
      )}
    </>
  );
}
function Mix({ data, customers }: { data: RecordsData; customers: boolean }) {
  const total = customers ? data.rows.length : data.total;
  if (!total) return <Empty />;
  const entries: [string, number][] = customers
    ? [
        ["شراء متكرر", data.repeat],
        ["شراء واحد", data.active - data.repeat],
        ["دون نشاط", total - data.active],
      ]
    : data.rows
        .filter((d) => Number(d.value) > 0)
        .slice(0, 5)
        .map((d) => [d.name, Number(d.value)]);
  return (
    <div className="mixRows">
      {entries.map(([label, value], i) => (
        <div key={i}>
          <div className="between">
            <bdi>{label}</bdi>
            <strong>
              {customers ? num(value) : amount(value)} ·{" "}
              <bdi dir="ltr">{((value * 100) / total).toFixed(1)}%</bdi>
            </strong>
          </div>
          <div className="meter">
            <i style={{ width: (value * 100) / total + "%" }} />
          </div>
        </div>
      ))}
      {customers && data.behavior && (
        <div className="detailRows">
          <div>
            تكرار الفواتير بين النشطين
            <bdi>{rate(data.behavior.repeatRate)}</bdi>
          </div>
          <div>
            الشراء في أيام مختلفة<bdi>{rate(data.behavior.repeatDayRate)}</bdi>
          </div>
          <div>
            متوسط الفواتير لكل عميل نشط<b>{num(data.behavior.frequency)}</b>
          </div>
          <div>
            متوسط قيمة مشتريات العميل النشط
            <b>
              {data.behavior.meanSpend == null
                ? "—"
                : amount(data.behavior.meanSpend)}
            </b>
          </div>
          <div>
            حصة أكبر حساب مرتبط<bdi>{rate(data.behavior.topShare)}</bdi>
          </div>
          <small>
            العودة في الأيام 7–13 من أول شراء مرصود، حسب أسبوع الظهور الأول.
            نعرض العائدين من الحسابات التي اكتملت لها المتابعة فقط.
          </small>
          {data.behavior.cohorts.map((c) => (
            <div key={c.monday}>
              أسبوع {date(c.monday, true)}
              <b>
                {c.windows[0].eligible
                  ? c.windows[0].buyers + " من " + c.windows[0].eligible
                  : "لم تكتمل المتابعة"}
              </b>
            </div>
          ))}
        </div>
      )}
      {!customers && data.sourcing && (
        <div className="detailRows">
          <div>
            حصة أكبر ثلاث جهات<bdi>{rate(data.sourcing.topThreeShare)}</bdi>
          </div>
          <div>
            تغيّر قيمة المشتريات<bdi>{rate(data.sourcing.growth)}</bdi>
          </div>
        </div>
      )}
      <small>
        {customers
          ? "متكرر عند تسجيل فاتورتين على الأقل خلال الفترة. النسب في الأشرطة من كل الحسابات المسجلة. نسب التكرار التفصيلية تخص النشطين فقط."
          : "أكبر خمس جهات حسب قيمة مشتريات الفترة، كنسبة من إجمالي المشتريات."}
      </small>
    </div>
  );
}
