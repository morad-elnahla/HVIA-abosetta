import { lazy, Suspense, useEffect, useState, type FormEvent } from "react";
import { Tour } from "./Tour";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
  keepPreviousData,
} from "@tanstack/react-query";
import {
  House,
  CircleHelp,
  ChartNoAxesCombined,
  Boxes,
  Users,
  Truck,
  ChartColumnBig,
  ChartSpline,
  Bell,
  Database,
  Settings,
  PanelRightClose,
  Menu,
  Search,
  ChevronDown,
  CalendarDays,
  Store,
  Download,
  LogOut,
  UserRound,
  LockKeyhole,
  Eye,
  EyeOff,
  ArrowLeft,
  Check,
  ShieldCheck,
  FileSpreadsheet,
  Printer,
  X,
  SlidersHorizontal,
  RefreshCcw,
} from "lucide-react";
import { api, Status, date, csv, shift, type Report } from "./api";
import { Logo, Button, Pop, Modal, Waves, Empty, Loading, Select } from "./ui";
import { Overview, metrics } from "./Overview";
import "./tokens.css";
import "./app.css";
import "./dashboard.css";
import "./responsive.css";
import "./motion.css";

const Views = lazy(() => import("./Views"));
const routes = [
  ["", "الصفحة الرئيسية", House],
  ["sales", "تحليل المبيعات", ChartNoAxesCombined],
  ["inventory", "إدارة المخزون", Boxes],
  ["customers", "العملاء", Users],
  ["suppliers", "الموردون", Truck],
  ["kpis", "مؤشرات الأداء", ChartColumnBig],
  ["forecast", "توقعات المبيعات", ChartSpline],
  ["alerts", "التنبيهات الذكية", Bell],
  ["quality", "جودة البيانات", Database],
  ["settings", "الإعدادات", Settings],
] as const;
type Session = { user: string };
const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false, staleTime: 60000 },
  },
});
function Login() {
  const [show, set] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    fail("");
    try {
      const user = await api<Session>(
        "login",
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      client.setQueryData(["auth"], user);
    } catch (err) {
      fail(
        err instanceof Status && err.status === 401
          ? "اسم المستخدم أو كلمة المرور غير صحيحة"
          : err instanceof Status && err.status === 429
            ? "محاولات كثيرة. أعد المحاولة بعد خمس دقائق."
            : "تعذر الاتصال بالخدمة، حاول مرة أخرى.",
      );
    } finally {
      wait(false);
    }
  }
  return (
    <main className="access">
      <div className="accessBrand">
        <Logo />
        <Waves />
        <h1>أعمالك في نظرة واحدة</h1>
        <p>المبيعات والمخزون وأداء الفروع في مكان واحد</p>
      </div>
      <div className="accessForm">
        <form onSubmit={submit}>
          <Logo />
          <h1>تسجيل الدخول</h1>
          <p>مرحبًا بك في منصة أبو ستة لذكاء الأعمال</p>
          <label>
            اسم المستخدم
            <span className="input">
              <UserRound />
              <input
                required
                name="username"
                dir="auto"
                autoComplete="username"
                placeholder="أدخل اسم المستخدم"
              />
            </span>
          </label>
          <label>
            كلمة المرور
            <span className="input">
              <LockKeyhole />
              <input
                required
                name="password"
                dir="auto"
                autoComplete="current-password"
                type={show ? "text" : "password"}
                placeholder="أدخل كلمة المرور"
              />
              <button
                type="button"
                aria-label={show ? "إخفاء كلمة المرور" : "إظهار كلمة المرور"}
                onClick={() => set(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </span>
          </label>
          {error && <p role="alert">{error}</p>}
          <Button variant="default" disabled={busy}>
            {busy ? "جارٍ التحقق…" : "تسجيل الدخول"}
            <ArrowLeft />
          </Button>
          <small className="row">
            <ShieldCheck />
            الدخول مخصّص للمستخدمين المصرّح لهم فقط
          </small>
        </form>
      </div>
    </main>
  );
}
function Dates({
  r,
  change,
  close,
}: {
  r: Report;
  change: (a: string, b: string) => void;
  close: () => void;
}) {
  const [start, a] = useState(r.start),
    [end, b] = useState(r.end);
  const valid =
    start >= r.first &&
    end <= r.last &&
    start <= end &&
    Date.parse(end) - Date.parse(start) < 366 * 86400000;
  function apply(s: string, e: string) {
    change(s, e);
    close();
  }
  return (
    <div className="datePop">
      <h3>فترة التقرير</h3>
      <div className="options">
        {[7, 14, 30, 0].map((n) => {
          const s =
            n === 0 || shift(r.last, 1 - n) < r.first
              ? r.first
              : shift(r.last, 1 - n);
          return (
            <button
              key={n}
              disabled={Date.parse(r.last) - Date.parse(s) >= 366 * 86400000}
              onClick={() => apply(s, r.last)}
            >
              {n === 7
                ? "آخر 7 أيام"
                : n
                  ? "آخر " + n + " يومًا"
                  : "كامل الفترة"}
              {s === r.start && r.last === r.end && <Check />}
            </button>
          );
        })}
      </div>
      <div className="between">
        <label>
          من
          <input
            type="date"
            value={start}
            min={r.first}
            max={r.last}
            onChange={(e) => a(e.target.value)}
          />
        </label>
        <label>
          إلى
          <input
            type="date"
            value={end}
            min={r.first}
            max={r.last}
            onChange={(e) => b(e.target.value)}
          />
        </label>
      </div>
      <small>
        {valid
          ? "الفترة المتاحة من " + date(r.first) + " إلى " + date(r.last, true)
          : "اختر فترة ضمن البيانات المتاحة، بحد أقصى 366 يومًا"}
      </small>
      <Button
        variant="default"
        disabled={!valid}
        onClick={() => apply(start, end)}
      >
        تطبيق الفترة
      </Button>
    </div>
  );
}
function Filters({
  r,
  update,
}: {
  r: Report;
  update: (values: Record<string, string>) => void;
}) {
  const [saved, set] = useState(false);
  function download() {
    csv("Abo-Setta-" + r.start + "-" + r.end, [
      [r.branches[r.branch] || "كل الفروع", r.start, r.end],
      ["التاريخ", ...metrics.map((m) => m.label)],
      ...r.days.map((d) => [d.day, ...metrics.map((m) => d[m.key])]),
      ["الإجمالي", ...metrics.map((m) => r.totals[m.key])],
    ]);
    set(true);
    setTimeout(() => set(false), 2000);
  }
  return (
    <div className="filters">
      <Pop
        trigger={
          <Button className="dateBtn">
            <CalendarDays />
            {date(r.start, r.start.slice(0, 4) !== r.end.slice(0, 4))} –{" "}
            {date(r.end, true)}
            <ChevronDown className="chev" />
          </Button>
        }
      >
        {(close) => (
          <Dates
            r={r}
            close={close}
            change={(start, end) => update({ start, end })}
          />
        )}
      </Pop>
      <Select
        label="الفرع"
        choices={{ "": "كل الفروع", ...r.branches }}
        change={(branch) => update({ branch })}
        value={r.branch}
        icon={<Store />}
      />
      <Pop
        trigger={
          <Button
            className="export"
            variant="default"
            aria-label="تصدير التقرير"
          >
            {saved ? <Check /> : <Download />}
            <span>{saved ? "تم التنزيل" : "تصدير التقرير"}</span>
          </Button>
        }
      >
        {(close) => (
          <div className="options">
            <button
              onClick={() => {
                download();
                close();
              }}
            >
              <FileSpreadsheet />
              ملخص المبيعات CSV
            </button>
            <button
              onClick={() => {
                close();
                setTimeout(() => window.print(), 100);
              }}
            >
              <Printer />
              طباعة الصفحة
            </button>
          </div>
        )}
      </Pop>
    </div>
  );
}
function Shell({ user }: { user: string }) {
  const [params, setParams] = useSearchParams();
  const route = useLocation().pathname.slice(1);
  const navigate = useNavigate();
  const globalPage = ["settings", "inventory", "quality"].includes(route);
  const current = routes.find((t) => t[0] === route) ?? routes[0];
  const [mini, collapse] = useState(() => localStorage.rail === "mini"),
    [mobile, open] = useState(false),
    [search, find] = useState(false),
    [help, setHelp] = useState(false),
    [text, type] = useState("");
  const [loggingOut, failure] = useState(false);
  const q = new URLSearchParams();
  for (const k of ["start", "end", "branch"])
    if (params.get(k)) q.set(k, params.get(k)!);
  const query = q.toString();
  const {
    data: r,
    isFetching,
    error,
    refetch,
  } = useQuery({
    queryKey: ["report", query],
    enabled: user !== "demo",
    queryFn: () => api<Report>("report?" + query),
    placeholderData: keepPreviousData,
  });
  const url = (s: string) =>
    "/" + s + (query ? (s.includes("?") ? "&" : "?") + query : "");
  function go(s: string) {
    open(false);
    find(false);
    navigate(url(s));
    window.scrollTo(0, 0);
  }
  function update(values: Record<string, string>) {
    if (params.has("items")) q.set("items", "1");
    if (params.has("trends")) q.set("trends", "1");
    for (const [k, v] of Object.entries(values)) {
      if (v) q.set(k, v);
      else q.delete(k);
    }
    setParams(q);
  }
  async function logout() {
    try {
      await api("logout", {});
      window.location.replace("/");
    } catch {
      failure(true);
    }
  }
  function startSearch() {
    type("");
    find(true);
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        startSearch();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  useEffect(() => {
    document.title = current[1] + " | أبو ستة";
    window.scrollTo(0, 0);
  }, [current]);
  const side = (
    <>
      <Logo />
      <nav>
        {routes.map(([path, label, Icon], i) => (
          <div className={"navItem nav" + i} key={path}>
            {i === 5 && <small>التقارير والتحليلات</small>}
            <NavLink
              end
              title={label}
              aria-label={label}
              to={url(path)}
              onClick={() => open(false)}
            >
              <Icon />
              <span>{label}</span>
              {path === "alerts" && !!r?.alerts.length && (
                <b>{r.alerts.length}</b>
              )}
            </NavLink>
          </div>
        ))}
      </nav>
      <Waves />
    </>
  );
  const results = routes.filter(([path, label]) =>
    (path ? label : label + " نظرة عامة").includes(text.trim()),
  );
  return (
    <div className={mini ? "shell mini" : "shell"}>
      <aside>{side}</aside>
      <Modal drawer open={mobile} title="التنقل" close={() => open(false)}>
        {side}
      </Modal>
      <div className="work">
        <svg
          className="canopy"
          viewBox="0 0 1400 140"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="satin" x1="0" y1="0" x2=".6" y2="1">
              <stop stopColor="#eee2d8" stopOpacity=".12" />
              <stop offset="1" stopColor="#fffdfb" stopOpacity=".96" />
            </linearGradient>
          </defs>
          <path
            d="M-10 0H505 C715 39 797 126 1105 104 C859 127 785 131 556 59 C405 13 240 28 -10 74Z"
            fill="url(#satin)"
          />
          <path
            d="M474 -8 C692 20 814 125 1079 105 C893 115 823 53 680 -8Z"
            fill="url(#satin)"
            stroke="#fff"
            strokeOpacity=".74"
            strokeWidth="1.4"
          />
        </svg>
        <header>
          <div className="row">
            <Button
              size="icon"
              variant="ghost"
              className="railSwitch"
              aria-label={mini ? "توسيع القائمة" : "طي القائمة"}
              onClick={() => {
                localStorage.rail = mini ? "full" : "mini";
                collapse(!mini);
              }}
            >
              <PanelRightClose />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              className="hamburger"
              aria-label="فتح القائمة"
              onClick={() => open(true)}
            >
              <Menu />
            </Button>
            <div className="mobileLogo">
              <Logo />
            </div>
            <span className="divider" />
            <button onClick={startSearch} className="search" aria-label="بحث">
              <Search />
              <span>ابحث في النظام...</span>
              <kbd dir="ltr">Ctrl K</kbd>
            </button>
          </div>
          <div className="row account">
            <Button
              variant="ghost"
              size="icon"
              className="guideBtn"
              aria-label="دليل الاستخدام"
              title="دليل الاستخدام"
              onClick={() => setHelp(true)}
            >
              <CircleHelp />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              aria-label="التنبيهات"
              className="bell"
              onClick={() => go("alerts")}
            >
              <Bell />
              {!!r?.alerts.length && <i />}
            </Button>
            <span className="divider" />
            <Pop
              trigger={
                <button className="profile" aria-label="قائمة الحساب">
                  <i>م</i>
                  <span>
                    {user === "demo" ? "عرض تجريبي" : "مدير النظام"}
                    {r && <small>تحديث {date(r.asOf, true)}</small>}
                  </span>
                  <ChevronDown />
                </button>
              }
              align="end"
            >
              {(close) => (
                <div className="options">
                  <button
                    onClick={() => {
                      close();
                      go("settings");
                    }}
                  >
                    <SlidersHorizontal />
                    الإعدادات
                  </button>
                  {user !== "demo" && (
                    <button
                      onClick={() => {
                        close();
                        logout();
                      }}
                    >
                      <LogOut />
                      تسجيل الخروج
                    </button>
                  )}
                </div>
              )}
            </Pop>
          </div>
        </header>
        <main
          key={route}
          className={
            "page " + (isFetching ? "updating" : "") + (!route ? " home" : "")
          }
          aria-busy={isFetching}
        >
          {loggingOut && <p role="alert">تعذر تسجيل الخروج. حاول مرة أخرى.</p>}
          <div className="pageTitle">
            <div>
              <h1>{!route && r ? "مرحبًا بك في نظام أبو ستة" : current[1]}</h1>
              {r && !route && (
                <p className="context">
                  نظرة شاملة على أداء المبيعات والفواتير والعمليات.
                </p>
              )}
              {r && (
                <p className="mobileFresh">
                  آخر تحديث للبيانات · {date(r.asOf, true)}
                </p>
              )}
            </div>
            {r && !globalPage && <Filters r={r} update={update} />}
          </div>
          {user === "demo" ? (
            <Tour route={route} go={go} />
          ) : error ? (
            <div className="panel">
              {error instanceof Status && error.status === 404 ? (
                <Empty
                  text={
                    user === "demo"
                      ? "نسخة تجريبية معزولة بلا بيانات أعمال"
                      : "لم تُستورد بيانات بعد"
                  }
                />
              ) : (
                <Empty text="تعذر عرض التقرير" error>
                  <Button
                    onClick={() => {
                      setParams({});
                      refetch();
                    }}
                  >
                    <RefreshCcw />
                    إعادة المحاولة
                  </Button>
                </Empty>
              )}
            </div>
          ) : !r ? (
            <Loading />
          ) : (
            <>
              {r.branch && !globalPage && (
                <button
                  className="filterChip"
                  onClick={() => update({ branch: "" })}
                >
                  <X />
                  {r.branches[r.branch]}
                </button>
              )}
              {current[0] === "" ? (
                <Overview
                  key={r.start + r.end + r.branch}
                  r={r}
                  go={go}
                  choose={(branch) => update({ branch })}
                />
              ) : (
                <Suspense fallback={<Loading />}>
                  <Views
                    key={route + query}
                    name={route}
                    r={r}
                    query={query}
                    go={go}
                  />
                </Suspense>
              )}
            </>
          )}
        </main>
      </div>
      <Modal open={help} title="دليل الاستخدام" close={() => setHelp(false)}>
        <div className="helpList">
          <div>
            <Search />
            <p>
              <b>الوصول السريع</b>اضغط على البحث أو استخدم{" "}
              <bdi dir="ltr">Ctrl K</bdi> للانتقال إلى أي صفحة.
            </p>
          </div>
          <div>
            <CalendarDays />
            <p>
              <b>تخصيص التقرير</b>اختر الفترة والفرع. اضغط على اسم فرع أو قطاع
              من الدائرة لتصفية النتائج.
            </p>
          </div>
          <div>
            <ChartNoAxesCombined />
            <p>
              <b>قراءة المؤشرات</b>اضغط على أي بطاقة لمعرفة طريقة الحساب. تُعرض
              المبيعات حسب تاريخ الفاتورة قبل خصم المرتجعات.
            </p>
          </div>
          <div>
            <Download />
            <p>
              <b>تصدير البيانات</b>استخدم زر التصدير لتنزيل الملخص أو طباعة
              الصفحة.
            </p>
          </div>
        </div>
      </Modal>
      <Modal open={search} title="البحث في المنصة" close={() => find(false)}>
        <span className="input">
          <Search />
          <input
            autoFocus
            placeholder="ابحث عن صفحة..."
            value={text}
            onChange={(e) => type(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && results[0]) go(results[0][0]);
            }}
          />
        </span>
        <div className="options">
          {results.map(([s, l, I]) => (
            <button key={s} onClick={() => go(s)}>
              <I />
              {l}
            </button>
          ))}
          {!results.length && <Empty text="لم نعثر على صفحة بهذا الاسم" />}
        </div>
      </Modal>
    </div>
  );
}
function App() {
  const { data, isPending, error, refetch } = useQuery<Session | null>({
    queryKey: ["auth"],
    queryFn: async () => {
      try {
        return await api<Session>("session");
      } catch (e) {
        if (e instanceof Status && e.status === 401) return null;
        throw e;
      }
    },
  });
  useEffect(() => {
    const expire = () => {
      window.location.reload();
    };
    window.addEventListener("expired", expire);
    return () => window.removeEventListener("expired", expire);
  }, []);
  if (error)
    return (
      <Empty text="تعذر الاتصال بالخدمة" error>
        <Button onClick={() => refetch()}>إعادة المحاولة</Button>
      </Empty>
    );
  if (isPending)
    return (
      <div className="page">
        <Loading />
      </div>
    );
  return data ? <Shell user={data.user} /> : <Login />;
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
