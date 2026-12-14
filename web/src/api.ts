export type Totals = {
  sales: number;
  avg: number | null;
  count: number;
  paid: number;
};
export type Day = Totals & { day: string };
export type Alert = {
  rule: string;
  limitation: string;
  severity: string;
  basis: string;
  kind: string;
  title: string;
  body: string;
  target: string;
};
export type Product = {
  name: string;
  qty: number;
  value: number;
  orders: number;
};
export type Report = {
  recordedDays: number;
  priorRecordedDays: number | null;
  start: string;
  end: string;
  first: string;
  last: string;
  asOf: string;
  branch: string;
  branches: Record<string, string>;
  totals: Totals;
  previous: Totals | null;
  days: Day[];
  prior: Day[];
  split: (Totals & { name: string; id: string })[];
  products: Product[];
  alerts: Alert[];
  customers: number;
  zeroStock: number;
};
export class Status extends Error {
  constructor(public status: number) {
    super(String(status));
  }
}
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Abo-Setta": "1" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.ok) {
    if (response.status === 401 && !["session", "login"].includes(path))
      window.dispatchEvent(new Event("expired"));
    throw new Status(response.status);
  }
  return response.json();
}
const digits = new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 });
export const num = (n: number | null) => (n == null ? "—" : digits.format(n));
export const amount = (n: number | null) => num(n) + " ج.م";
const dateFormat = new Intl.DateTimeFormat("ar-EG-u-nu-latn", {
  month: "long",
  day: "numeric",
  timeZone: "UTC",
});
export const date = (day: string, year = false) =>
  dateFormat.format(new Date(day.slice(0, 10))) +
  (year ? " " + day.slice(0, 4) : "");
export const shift = (iso: string, n: number) =>
  new Date(Date.parse(iso) + n * 86400000).toISOString().slice(0, 10);
export function csv(name: string, rows: (string | number | null)[][]) {
  const escape = (v: string | number | null) =>
    '"' +
    (typeof v === "string" && /^[\s]*[=+@-]/.test(v) ? "'" : "") +
    String(v ?? "").replace(/"/g, '""') +
    '"';
  const url = URL.createObjectURL(
    new Blob(
      ["\ufeff" + rows.map((row) => row.map(escape).join(",")).join("\r\n")],
      { type: "text/csv;charset=utf-8" },
    ),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
