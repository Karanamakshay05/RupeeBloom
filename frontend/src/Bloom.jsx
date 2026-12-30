import {send as request} from "./main";
import { useEffect, useState, useRef } from "react";
import {
  LayoutDashboard,
  ArrowLeftRight,
  CalendarCheck,
  Goal,
  ChartNoAxesCombined,
  ShieldCheck,
  Bell,
  Plus,
  Check,
  Flame,
  Wallet,
  TrendingUp,
  TrendingDown,
  CalendarDays,
  Settings2,
  MessageCircle,
  LogOut,
  Menu,
  X,
  Pencil,
  Trash2,
  Download,
  Coffee,
  ShoppingBag,
  Car,
  Home,
  BriefcaseBusiness,
  Coins,
  Palmtree,
  Laptop,
  HeartPulse,
  BookOpen,
  Receipt,
  Utensils,
  Landmark,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  ChartPie,
  UserRound,
  PiggyBank,
  CircleDollarSign,
  Clock,
  Ticket,
  Ellipsis,
  Undo2,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";
import {
  today,
  month,
  shift,
  period,
  snapshot,
  history,
  empty,
  sample,
  stats,
  cats,
} from "./finance";
import { schema } from "./validation";
const pages = [
  "Overview",
  "Transactions",
  "Habits",
  "Savings goals",
  "Wealth",
  "Admin",
  "Account",
];
const nav = [
  LayoutDashboard,
  ArrowLeftRight,
  CalendarCheck,
  Goal,
  ChartNoAxesCombined,
  ShieldCheck,
  UserRound,
];
const types = {
  Food: Utensils,
  Shopping: ShoppingBag,
  Travel: Car,
  Housing: Home,
  Salary: BriefcaseBusiness,
  Freelance: Laptop,
  Health: HeartPulse,
  Education: BookOpen,
  Bills: Receipt,
  Leisure: Ticket,
};
const colors = ["violet", "mint", "peach", "sky"];
const format = (d, options) =>
  new Date(d.length === 7 ? d + "-01" : d).toLocaleDateString("en-IN", {
    timeZone: "UTC",
    ...options,
  });
const monthName = (d) => format(d, { month: "long", year: "numeric" });
const short = (d) => format(d, { day: "numeric", month: "short" });
const cash = (n) =>
  (n < 0 ? "−" : "") +
  "₹" +
  (Math.abs(n) / 100).toLocaleString("en-IN", {
    minimumFractionDigits: n % 100 ? 2 : 0,
    maximumFractionDigits: 2,
  });
const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);
const amount = (n) => Math.round(Number(n) * 100);
const total = (xs, fn) => xs.reduce((n, x) => n + fn(x), 0);
function Icon({ i: Icon, tone = "violet" }) {
  return (
    <span className={"icon " + tone}>
      <Icon size={20} />
    </span>
  );
}
function csv(title, rows) {
  const content = rows
    .map((row) =>
      row
        .map(
          (x) =>
            '"' +
            String(x)
              .replace(/^([=+@\-\s])/, "'$1")
              .replaceAll('"', '""') +
            '"',
        )
        .join(","),
    )
    .join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\ufeff" + content], { type: "text/csv;charset=utf-8" }),
  );
  a.download = title + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function Metric({ title, n, i, tone }) {
  return (
    <div className="metric panel">
      <Icon i={i} tone={tone} />
      <div>
        <small>{title}</small>
        <strong>{n}</strong>
      </div>
    </div>
  );
}
function Chart({ data, d, hide }) {
  const [range, setRange] = useState(6);
  const series = Array.from({ length: range }, (_, i) => {
    const m = month(d, i + 1 - range),
      end = m === month(d) ? d : shift(month(m, 1) + "-01", -1);
    return {
      m,
      label: format(m, { month: "short" }),
      n: snapshot(data, end).net,
    };
  });
  const diff = series.at(-1).n - series.at(-2).n,
    prev = series.at(-2).n;
  return (
    <section className="hero">
      <div className="row">
        <span className="flex">
          Total net worth{" "}
          <button aria-label="Toggle visibility" onClick={hide.toggle}>
            {hide.on ? <EyeOff /> : <Eye />}
          </button>
        </span>
        <select
          aria-label="Chart range"
          value={range}
          onChange={(e) => setRange(+e.target.value)}
        >
          {[3, 6, 12].map((n) => (
            <option key={n} value={n}>
              Last {n} months
            </option>
          ))}
        </select>
      </div>
      <h1>{hide.on ? "••••••" : cash(series.at(-1).n)}</h1>
      <div className="change">
        {!hide.on && (
          <>
            <b>
              {diff >= 0 ? <TrendingUp /> : <TrendingDown />}
              {prev
                ? (diff > 0 ? "+" : "") +
                  ((100 * diff) / Math.abs(prev)).toFixed(1) +
                  "%"
                : cash(diff)}
            </b>{" "}
            vs last month
          </>
        )}
      </div>
      <div className="curve">
        {!hide.on && (
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <AreaChart
              data={series}
              margin={{ top: 12, right: 20, left: 20, bottom: 0 }}
            >
              <defs>
                <linearGradient id="glow" x1="0" x2="0" y1="0" y2="1">
                  <stop offset="0%" stopColor="#dedaff" stopOpacity=".48" />
                  <stop offset="100%" stopColor="#b3aaff" stopOpacity="0" />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                stroke="#ffffff30"
                strokeDasharray="4 5"
              />
              <YAxis hide domain={["dataMin - 200000", "dataMax + 200000"]} />
              <XAxis
                dataKey="label"
                axisLine={false}
                tickLine={false}
                tick={{ fontSize: 13, fill: "#f1edff" }}
                dy={6}
                interval="preserveStartEnd"
              />
              <Tooltip
                cursor={{ stroke: "#ffffff66" }}
                content={({ active, payload }) =>
                  active && payload?.length ? (
                    <div className="tip">
                      {monthName(payload[0].payload.m)} ·{" "}
                      {cash(payload[0].value)}
                    </div>
                  ) : null
                }
              />
              <Area
                dataKey="n"
                type="monotone"
                stroke="white"
                strokeWidth={3}
                fill="url(#glow)"
                isAnimationActive={false}
                dot={(p) => (
                  <circle
                    key={p.index}
                    cx={p.cx}
                    cy={p.cy}
                    r={p.index === range - 1 ? 5 : 3.4}
                    stroke="#fff"
                    strokeWidth="2"
                    fill={p.index === range - 1 ? "white" : "#7957ed"}
                  />
                )}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </section>
  );
}
function Modal({ title, close, children }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <div className="row">
        <h2>{title}</h2>
        <button onClick={close} aria-label="Close">
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function Field({ label, k, value, options, type = "text", ...attrs }) {
  return (
    <label>
      {label}
      {options ? (
        <select name={k} defaultValue={value} {...attrs}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : (
        <input
          required
          name={k}
          type={type}
          defaultValue={value}
          maxLength={64}
          {...attrs}
        />
      )}
    </label>
  );
}
function Money({ label, k, value, min = 0 }) {
  return (
    <Field
      label={label + " (₹)"}
      k={k}
      value={value == null ? "" : value / 100}
      type="number"
      min={min}
      max={999999999.99}
      step=".01"
      placeholder="0.00"
    />
  );
}
function Editor({ kind, item, d, save, busy }) {
  const [type, set] = useState(item.type || "Expense");
  const dated = (
    <Field
      label="Date"
      k="date"
      value={item.date || d}
      type="date"
      min="2000-01-01"
      max={d}
    />
  );
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save(Object.fromEntries(new FormData(e.target)));
      }}
    >
      {kind === "tx" && (
        <>
          <Field
            label="Type"
            k="type"
            value={type}
            options={Object.keys(cats)}
            onChange={(e) => set(e.target.value)}
          />
          <Field
            label="Description"
            k="name"
            value={item.name}
            placeholder={
              type === "Expense" ? "e.g. Weekly groceries" : "Source or fund"
            }
          />
          <Field
            key={type}
            label="Category"
            k="category"
            value={item.category}
            options={cats[type]}
          />
          <Money label="Amount" k="amount" value={item.amount} min={0.01} />
          {dated}
        </>
      )}
      {kind === "habits" && (
        <>
          <Field
            label="Habit"
            k="name"
            value={item.name}
            placeholder="e.g. Save ₹100"
          />
          {!item.id && (
            <Field
              label="Repeat"
              k="freq"
              options={["Daily", "Weekly", "Monthly"]}
            />
          )}
          <label className="flex">
            <input
              type="checkbox"
              name="remind"
              defaultChecked={item.remind ?? true}
            />{" "}
            Remind me in the app when due
          </label>
        </>
      )}
      {kind === "goals" && (
        <>
          <Field
            label="Goal name"
            k="name"
            value={item.name}
            placeholder="e.g. Emergency fund"
          />
          <Money label="Target" k="target" value={item.target} min={0.01} />
          <Money label="Already saved" k="saved" value={item.saved || 0} />
          <Field
            label="Target date"
            k="due"
            type="date"
            value={item.due || shift(d, 180)}
            min={item.due < d ? item.due : d}
          />
          <p>Goals earmark your money. They don’t change your balance.</p>
        </>
      )}
      {kind === "assets" && (
        <>
          <Field
            label="Type"
            k="type"
            value={item.type}
            options={["Asset", "Debt"]}
          />
          <Field
            label="Item name"
            k="name"
            value={item.name}
            placeholder="e.g. Gold or student loan"
          />
          <Money label="Current value" k="amount" value={item.amount} />
          {dated}
          <p>
            Use the same name for later valuations. Only add items outside cash
            and recorded investment transfers.
          </p>
        </>
      )}
      {kind === "profile" && (
        <>
          <Field label="Your name" k="name" value={item.name} />
          <Money
            label="Opening cash balance"
            k="opening"
            value={item.opening || 0}
          />
          <p>
            Enter cash held before your first transaction. All amounts are in
            INR. Dates follow India time.
          </p>
        </>
      )}
      {kind === "feedback" && (
        <label>
          Feedback or issue
          <textarea
            required
            name="message"
            maxLength={600}
            placeholder="Describe the issue without including financial details."
          />
        </label>
      )}
      <button className="primary" disabled={busy}>
        {busy
          ? "Saving…"
          : kind === "feedback"
            ? "Send feedback"
            : kind === "profile" && !item.tx
              ? "Create profile"
              : "Save changes"}
      </button>
    </form>
  );
}
export default function Bloom() {
  const [user, U] = useState(null),
    [data, D] = useState(null),
    [demo, B] = useState(true),
    [d, T] = useState(""),
    [page, P] = useState(0),
    [menu, M] = useState(false);
  const [modal, L] = useState(null),
    [err, E] = useState(""),
    [busy, S] = useState(false),
    [notice, N] = useState(""),
    [hidden, H] = useState(false),
    [m, Y] = useState(""),
    [filter, F] = useState("All"),
    [search, Q] = useState(""),
    [report, R] = useState(null);
  const timer = useRef(),
    saving = useRef(false);
  function toast(s) {
    N(s);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => N(""), 3200);
  }
  function open(kind, item = {}, group) {
    L({ kind, item, group });
    E("");
    M(false);
  }
  function go(i) {
    location.hash = pages[i].toLowerCase().replace(" ", "-");
    P(i);
    M(false);
    L(null);
    E("");
  }
  useEffect(() => {
    const t = today();
    T(t);
    Y(month(t));
    request("load")
      .then((u) => {
        U(u);
        B(!u.data);
        D(u.data || sample(t));
      })
      .catch((e) => E(e.message));
    const change = () => {
      P(
        Math.max(
          0,
          pages.findIndex(
            (n) => n.toLowerCase().replace(" ", "-") === location.hash.slice(1),
          ),
        ),
      );
      M(false);
      L(null);
    };
    change();
    addEventListener("hashchange", change);
    const ticker = setInterval(() => T(today()), 30000);
    return () => {
      removeEventListener("hashchange", change);
      clearInterval(ticker);
    };
  }, []);
  useEffect(() => {
    if (page === 5 && data && (demo || user.admin)) adminAction("report");
  }, [page, demo, !!data]);
  if (!data)
    return (
      <div className="loading">
        <img src="./favicon.svg" width="44" alt="" />
        RupeeBloom
        {err ? (
          <>
            <p>{err}</p>
            <button onClick={() => location.reload()}>Retry</button>
          </>
        ) : (
          <small>Opening your dashboard…</small>
        )}
      </div>
    );
  const showAdmin = demo || user.admin;
  const visible = page === 5 && !showAdmin ? 0 : page;
  const current = month(d),
    end = m === current ? d : shift(month(m, 1) + "-01", -1);
  const now = snapshot(data, d),
    monthly = snapshot(data, end);
  const allTx = data.tx.slice().sort((a, b) => b.date.localeCompare(a.date));
  const entries = allTx.filter((t) => t.date.startsWith(m));
  const histories = data.habits.map((h) => ({ ...h, ...history(h, d) })),
    due = histories.filter((h) => !h.done && h.remind),
    completed = histories.filter((h) => h.done).length;
  const field = modal?.kind,
    item = modal?.item;
  const names = {
    tx: "transaction",
    habits: "habit",
    goals: "goal",
    assets: "valuation",
  };
  const addKind = [null, "tx", "habits", "goals", "assets"][visible];
  const money = (n) => (hidden ? "••••" : cash(n));
  async function attempt(fn) {
    if (saving.current) return;
    saving.current = true;
    S(true);
    E("");
    try {
      await fn();
    } catch (e) {
      E(e.message);
    } finally {
      S(false);
      saving.current = false;
    }
  }
  function persist(next, msg = "Changes saved", register = false) {
    attempt(async () => {
      const checked = schema.safeParse(next);
      if (!checked.success)
        throw Error(
          "Check names, dates and amounts. Use one valuation per item per day.",
        );
      const clean = checked.data;
      if (!demo || register) {
        const res = await request("save", { data: clean, rev: user.rev });
        U({ ...user, data: clean, rev: res.rev });
      }
      D(clean);
      L(null);
      toast(msg);
      if (field === "tx") {
        Y(
          clean.tx.find((t) => t.id === item.id)?.date.slice(0, 7) ||
            clean.tx[0]?.date.slice(0, 7) ||
            current,
        );
        Q("");
        F("All");
      }
      if (register) {
        B(false);
        R(null);
        go(0);
      }
    });
  }
  function submit(form) {
    if (field === "feedback")
      return attempt(async () => {
        if (!form.message.trim()) throw Error("Enter a message.");
        if (!demo) await request("feedback", form);
        else
          R((r) => ({
            ...demoReport(),
            ...r,
            feedback: [
              {
                id: crypto.randomUUID(),
                uid: "me",
                created: d,
                message: form.message,
              },
              ...(r || demoReport()).feedback,
            ],
          }));
        L(null);
        toast(demo ? "Added to demo inbox" : "Feedback sent");
        if (!demo && page === 5)
          request("report")
            .then(R)
            .catch((e) => E(e.message));
      });
    if (field === "profile") {
      const register = demo && !user.data;
      return persist(
        {
          ...(register ? empty("") : data),
          name: form.name,
          opening: amount(form.opening),
        },
        register ? "Your profile is ready" : "Profile updated",
        register,
      );
    }
    for (let k of ["target", "saved", "amount"])
      if (k in form) form[k] = amount(form[k]);
    if (field === "habits") {
      form.remind = !!form.remind;
      if (!item.id) Object.assign(form, { start: d, log: [] });
    }
    let value = { ...item, ...form, id: item.id || crypto.randomUUID() };
    persist({
      ...data,
      [field]: item.id
        ? data[field].map((x) => (x.id === item.id ? value : x))
        : [value, ...data[field]],
    });
  }
  function toggle(h) {
    let log = h.done
      ? h.log.filter((t) => period(t, h.freq) !== period(d, h.freq))
      : [...h.log, d];
    persist(
      {
        ...data,
        habits: data.habits.map((x) => (x.id === h.id ? { ...x, log } : x)),
      },
      h.done ? "Check-in removed" : "Habit completed",
    );
  }
  function demoReport() {
    return {
      users: [
        {
          uid: "me",
          self: true,
          name: data.name,
          seen: d,
          stats: stats(data, d),
        },
        ...["Vikram Shah", "Diya Roy", "Rohan Rao"].map((name, i) => ({
          name,
          uid: "" + i,
          seen: shift(d, -3 - i * 16),
          stats: {
            done: 9 + i,
            total: 20,
            goals: 2,
            progress: 0.7 + i * 0.1,
            entries: 14 - i,
            month: current,
          },
        })),
      ],
      feedback: [
        {
          id: "f",
          uid: "0",
          message: "Could we add a yearly spending report?",
          created: d,
        },
      ],
    };
  }
  async function adminAction(action, id) {
    await attempt(async () => {
      if (!demo) return R(await request(action, { id }));
      let r = report || demoReport();
      r = {
        ...r,
        users: r.users.map((u) =>
          u.self ? { ...u, stats: stats(data, d) } : u,
        ),
      };
      if (action === "toggle")
        r = {
          ...r,
          users: r.users.map((x) =>
            x.uid === id ? { ...x, locked: !x.locked } : x,
          ),
        };
      if (action === "resolve")
        r = {
          ...r,
          feedback: r.feedback.map((x) =>
            x.id === id ? { ...x, resolved: !x.resolved } : x,
          ),
        };
      R(r);
    });
  }
  function switchMode() {
    B(!demo);
    D(demo ? user.data : sample(d));
    R(null);
    H(false);
    Y(current);
    go(0);
  }
  const accountAction =
    demo && !user.data ? (
      user.anonymous ? (
        <button className="primary" onClick={()=>request("logout")}>Back to sign in</button>
      ) : (
        <button
          className="primary"
          onClick={() => open("profile", { name: user.name })}
        >
          Create my profile
        </button>
      )
    ) : (
      <button className="secondary" onClick={switchMode}>
        {demo ? "Back to my account" : "Explore demo"}
      </button>
    );
  function controls(k, x) {
    return (
      <div className="flex controls">
        <button aria-label={"Edit " + x.name} onClick={() => open(k, x)}>
          <Pencil />
        </button>
        <button
          aria-label={"Delete " + x.name}
          onClick={() => open("delete", x, k)}
        >
          <Trash2 />
        </button>
      </div>
    );
  }
  function link(text, p) {
    return (
      <button className="link" onClick={() => go(p)}>
        {text}
      </button>
    );
  }
  function list(xs, full = false) {
    return xs.length ? (
      xs.map((t) => (
        <div className="line" key={t.id}>
          <Icon
            i={types[t.category] || Coins}
            tone={
              t.type === "Income"
                ? "mint"
                : t.type === "Investment"
                  ? "sky"
                  : t.category === "Food"
                    ? "peach"
                    : "violet"
            }
          />
          <div className="grow">
            <b>{t.name}</b>
            <small>
              {t.category} · {short(t.date)}
            </small>
          </div>
          <b className={t.type === "Income" ? "green" : ""}>
            {t.type === "Income" ? "+" : "−"}
            {money(t.amount)}
          </b>
          {full && controls("tx", t)}
        </div>
      ))
    ) : (
      <p>No transactions here yet. Add a transaction to start tracking.</p>
    );
  }
  function habits(full = false) {
    return histories.length ? (
      histories.slice(0, full ? 40 : 4).map((h, i) => (
        <div key={h.id} className="habit">
          <div className="line">
            <Icon
              i={[BookOpen, PiggyBank, ShoppingBag, ChartPie][i % 4]}
              tone={colors[i % 4]}
            />
            <div className="grow">
              <b>{h.name}</b>
              <small>
                <Flame size={14} fill="#ff984f" color="#ff984f" />
                {h.streak}{" "}
                {h.freq === "Daily"
                  ? "day"
                  : h.freq === "Weekly"
                    ? "week"
                    : "month"}
                {h.streak === 1 ? "" : "s"} · {h.freq}
                {full && h.remind && <Bell size={13} />}
              </small>
            </div>
            {full && controls("habits", data.habits[i])}
            <button
              className={"tick " + (h.done ? "checked" : "")}
              aria-label={(h.done ? "Undo " : "Complete ") + h.name}
              aria-pressed={h.done}
              disabled={busy}
              onClick={() => toggle(h)}
            >
              {h.done && <Check size={17} strokeWidth={3} />}
            </button>
          </div>
          {full && (
            <>
              <div className="row">
                <small>Last {Math.min(h.dates.length, 12)} periods</small>
                <small>
                  {h.count} of {h.dates.length} overall ·{" "}
                  {pct(h.count, h.dates.length)}%
                </small>
              </div>
              <div className="checks">
                {h.dates.slice(-12).map((x) => (
                  <span
                    key={x.day}
                    className={x.done ? "yes" : ""}
                    title={x.day + (x.done ? " completed" : " incomplete")}
                  />
                ))}
              </div>
            </>
          )}
        </div>
      ))
    ) : (
      <p>Add a habit to start your first streak.</p>
    );
  }
  function goals(full = false) {
    return data.goals.length ? (
      data.goals.slice(0, full ? 100 : 3).map((g, i) => {
        let p = Math.min(100, Math.floor((g.saved * 100) / g.target));
        return (
          <div className="goal" key={g.id}>
            <div className="row">
              <div className="flex">
                <Icon
                  i={
                    /trip|travel|getaway/i.test(g.name)
                      ? Palmtree
                      : /laptop/i.test(g.name)
                        ? Laptop
                        : ShieldCheck
                  }
                  tone={colors[i % 4]}
                />
                <div>
                  <b>{g.name}</b>
                  <small>
                    {money(g.saved)} of {money(g.target)}
                  </small>
                </div>
              </div>
              <b>{p}%</b>
              {full && controls("goals", g)}
            </div>
            <div className="bar">
              <div className={colors[i % 4]} style={{ width: p + "%" }} />
            </div>
            {full && (
              <div className="row">
                <small>
                  {p === 100
                    ? "Goal reached"
                    : (g.due < d ? "Overdue · " : "Due ") +
                      format(g.due, { dateStyle: "medium" })}
                </small>
                <button className="link" onClick={() => open("goals", g)}>
                  Update savings
                </button>
              </div>
            )}
          </div>
        );
      })
    ) : (
      <p>Choose a savings target and track your progress here.</p>
    );
  }
  const chart = (
    <Chart d={d} data={data} hide={{ on: hidden, toggle: () => H(!hidden) }} />
  );
  const metrics = (s) => (
    <div className="metrics">
      <Metric title="Income" n={money(s.income)} i={TrendingUp} tone="mint" />
      <Metric
        title="Expenses"
        n={money(s.expense)}
        i={TrendingDown}
        tone="peach"
      />
      <Metric
        title="Net savings"
        n={money(s.income - s.expense)}
        i={Wallet}
        tone="violet"
      />
    </div>
  );
  const byCat = cats.Expense.map((c) => [
    c,
    total(entries, (x) =>
      x.category === c && x.type === "Expense" ? x.amount : 0,
    ),
  ])
    .filter((x) => x[1])
    .sort((a, b) => b[1] - a[1]);
  const brand = (
    <div className="brand">
      <img src="./favicon.svg" width="37" height="37" alt="" />
      RupeeBloom
    </div>
  );
  return (
    <>
      <div className={"shell " + (menu ? "expanded" : "")}>
        {menu && (
          <button
            className="shade"
            aria-label="Close menu"
            onClick={() => M(false)}
          />
        )}
        <aside>
          {brand}
          <nav>
            {pages.map((name, i) => {
              let I = nav[i];
              return i === 5 && !showAdmin ? null : (
                <button
                  key={name}
                  className={visible === i ? "active" : ""}
                  onClick={() => go(i)}
                >
                  <I />
                  {name}
                </button>
              );
            })}
          </nav>
          <div className="bottom">
            {demo && (
              <div className="demo">
                <b>Demo workspace</b>
                <p>Explore sample finances. Changes reset on reload.</p>
                {accountAction}
              </div>
            )}
            <button className="feedback" onClick={() => open("feedback")}>
              <MessageCircle />
              Feedback
            </button>
            <button className="person" onClick={() => go(6)}>
              <span className="avatar">
                {data.name
                  .split(/\s+/)
                  .slice(0, 2)
                  .map((x) => x[0])
                  .join("")
                  .toUpperCase()}
              </span>
              <div className="grow">
                <b>{data.name}</b>
                <small>
                  {demo
                    ? "Sample profile"
                    : user.admin
                      ? "Administrator"
                      : "Personal account"}
                </small>
              </div>
              <Settings2 />
            </button>
          </div>
        </aside>
        <main>
          <header>
            <button
              className="mobile"
              aria-label="Menu"
              onClick={() => M(true)}
            >
              <Menu />
            </button>
            <div className="grow">
              <h1>{pages[visible]}</h1>
              <small>
                {visible === 0
                  ? "Welcome back, " + data.name.split(" ")[0] + "!"
                  : [
                      "",
                      "Review income, spending and investments.",
                      "Build consistency, one check-in at a time.",
                      "Track money set aside for each target.",
                      "Monitor assets, debts and net worth.",
                      demo
                        ? "Simulated users and feedback."
                        : "Usage and support requests.",
                      "Profile and sign-in settings.",
                    ][visible]}
              </small>
            </div>
            <span className="date">
              <CalendarDays />
              {format(d, { day: "numeric", month: "short", year: "numeric" })}
            </span>
            <button
              className="bell"
              aria-label="Reminders"
              onClick={() => open("reminders")}
            >
              <Bell />
              {due.length > 0 && <i />}
            </button>
            {visible < 5 && (
              <button
                aria-label={"Add " + names[addKind || "tx"]}
                className="primary add"
                onClick={() => open(addKind || "tx")}
              >
                <Plus />
                Add {names[addKind || "tx"]}
              </button>
            )}
          </header>
          {demo && (
            <button className="mobile demoTag" onClick={() => go(6)}>
              Demo · Changes reset on reload
            </button>
          )}
          {err && !field && <p role="alert">{err}</p>}
          {visible === 0 && (
            <div className="columns">
              <div className="stack">
                {chart}
                {metrics(now)}
                <section className="panel">
                  <div className="row">
                    <h2>Recent transactions</h2>
                    {link("View all", 1)}
                  </div>
                  {list(allTx.slice(0, 5))}
                </section>
              </div>
              <div className="stack">
                <section className="panel">
                  <div className="row">
                    <h2>Today’s habits</h2>
                    {link("View all", 2)}
                  </div>
                  <div className="progress">
                    <div className="row">
                      <span>
                        {completed} of {histories.length} complete
                      </span>
                      <b>{pct(completed, histories.length)}%</b>
                    </div>
                    <div className="bar">
                      <div
                        style={{
                          width: pct(completed, histories.length) + "%",
                        }}
                      />
                    </div>
                  </div>
                  {habits()}
                </section>
                <section className="panel">
                  <div className="row">
                    <h2>Savings goals</h2>
                    {link("View all", 3)}
                  </div>
                  {goals()}
                </section>
              </div>
            </div>
          )}
          {visible === 1 && (
            <div className="stack">
              <div className="row wrap">
                <div className="flex">
                  <button
                    aria-label="Previous month"
                    disabled={m === "2000-01"}
                    onClick={() => Y(month(m, -1))}
                  >
                    <ChevronLeft />
                  </button>
                  <b>{monthName(m)}</b>
                  <button
                    aria-label="Next month"
                    disabled={m >= current}
                    onClick={() => Y(month(m, 1))}
                  >
                    <ChevronRight />
                  </button>
                </div>
                <button
                  className="secondary"
                  onClick={() =>
                    csv("Monthly-" + m, [
                      ["Date", "Description", "Type", "Category", "Amount INR"],
                      ...entries.map((t) => [
                        t.date,
                        t.name,
                        t.type,
                        t.category,
                        t.amount / 100,
                      ]),
                      [],
                      ["Income", monthly.income / 100],
                      ["Expenses", monthly.expense / 100],
                      ["Net savings", (monthly.income - monthly.expense) / 100],
                      ...byCat.map(([c, v]) => [c, v / 100]),
                    ])
                  }
                >
                  <Download />
                  Monthly CSV
                </button>
              </div>
              {metrics(monthly)}
              <div className="columns">
                <section className="panel">
                  <div className="filters">
                    <input
                      type="search"
                      value={search}
                      onChange={(e) => Q(e.target.value)}
                      aria-label="Search"
                      placeholder="Search transactions"
                    />
                    <select
                      aria-label="Type filter"
                      value={filter}
                      onChange={(e) => F(e.target.value)}
                    >
                      {["All", ...Object.keys(cats)].map((k) => (
                        <option key={k}>{k}</option>
                      ))}
                    </select>
                  </div>
                  {list(
                    entries.filter(
                      (t) =>
                        (filter === "All" || t.type === filter) &&
                        (t.name + " " + t.category)
                          .toLowerCase()
                          .includes(search.toLowerCase()),
                    ),
                    true,
                  )}
                </section>
                <section className="panel">
                  <h2>Spending by category</h2>
                  {byCat.length ? (
                    byCat.map(([c, v], i) => (
                      <div className="goal" key={c}>
                        <div className="row">
                          <b>{c}</b>
                          {money(v)}
                        </div>
                        <div className="bar">
                          <div
                            className={colors[i % 4]}
                            style={{ width: (100 * v) / monthly.expense + "%" }}
                          />
                        </div>
                      </div>
                    ))
                  ) : (
                    <p>No expenses recorded this month.</p>
                  )}
                </section>
              </div>
            </div>
          )}
          {visible === 2 && (
            <div className="columns">
              <section className="panel">
                <h2>Habit check-ins</h2>
                {habits(true)}
              </section>
              <section className="panel">
                <h2>Due now</h2>
                <p>
                  {completed} of {histories.length} checked in for the current
                  period.
                </p>
                {due.map((h) => (
                  <div className="line" key={h.id}>
                    <Bell />
                    {h.name}
                  </div>
                ))}
                <p>
                  Check in once per period. Weeks start on Monday. A missed
                  period breaks your streak. Reminders appear here and under the
                  bell.
                </p>
              </section>
            </div>
          )}
          {visible === 3 && (
            <div className="columns">
              <section className="panel">
                <h2>My goals</h2>
                {goals(true)}
              </section>
              <section className="panel">
                <h2>Allocated savings</h2>
                <h1>{money(total(data.goals, (g) => g.saved))}</h1>
                <p>
                  {data.goals.filter((g) => g.saved >= g.target).length} goals
                  reached. Update the amount saved when you set money aside.
                </p>
                {total(data.goals, (g) => g.saved) > now.cash && (
                  <p>Allocated savings exceed your tracked cash balance.</p>
                )}
              </section>
            </div>
          )}
          {visible === 4 && (
            <div className="columns">
              <div className="stack">
                {chart}
                <section className="panel">
                  <h2>Valuation history</h2>
                  <p>
                    Enter each separate asset or outstanding debt by name. The
                    latest value replaces earlier values from its date onward.
                  </p>
                  {data.assets
                    .slice()
                    .sort((a, b) => b.date.localeCompare(a.date))
                    .map((a) => (
                      <div className="line" key={a.id}>
                        <div className="grow">
                          <b>{a.name}</b>
                          <small>
                            {a.type} · {a.date}
                          </small>
                        </div>
                        {money(a.amount)}
                        {controls("assets", a)}
                      </div>
                    ))}
                </section>
              </div>
              <section className="panel">
                <h2>Net worth breakdown</h2>
                {[
                  "Cash balance",
                  "Investment transfers",
                  "Other assets",
                  "Outstanding debts",
                  "Net worth",
                ].map((k, i) => (
                  <div key={k} className="line row">
                    {k}
                    <b>
                      {money(
                        [
                          now.cash,
                          now.invested,
                          now.assets,
                          -now.debt,
                          now.net,
                        ][i],
                      )}
                    </b>
                  </div>
                ))}
                <p>
                  Investment transfers move cash into holdings at cost. Enter
                  only additional assets above that balance. Net worth equals
                  cash plus investments and other assets, less debts.
                </p>
                <h2>This month</h2>
                <p>
                  {now.income
                    ? "You saved " +
                      pct(now.income - now.expense, now.income) +
                      "% of income after expenses."
                    : "Record income to see your savings rate."}
                </p>
              </section>
            </div>
          )}
          {visible === 5 &&
            (report ? (
              <Admin r={report} d={d} act={adminAction} />
            ) : (
              <p>Loading usage…</p>
            ))}
          {visible === 6 && (
            <div className="columns">
              <section className="panel stack">
                <h2>{demo ? "Demo workspace" : data.name}</h2>
                <p>
                  {demo
                    ? "Try the tools with sample data. Changes here are temporary. Sign in and create a profile to save your own records."
                    : "Signed in to RupeeBloom. Your financial entries are private to this account."}
                </p>
                {!demo && (
                  <button
                    className="primary"
                    onClick={() => open("profile", data)}
                  >
                    Edit profile
                  </button>
                )}
                {accountAction}
                {!user.anonymous && (
                  <button className="secondary" onClick={()=>request("logout")}><LogOut/>Sign out</button>
                )}
              </section>
              <section className="panel">
                <h2>Support</h2>
                <p>
                  Have an idea or found a problem?{" "}
                  {demo
                    ? "Demo feedback stays in this tab."
                    : "Your feedback goes to the administrator."}
                </p>
                <button className="secondary" onClick={() => open("feedback")}>
                  Send feedback
                </button>
                <p>
                  <a className="link" href="./RupeeBloom-PRD.md" download>
                    <Download />
                    Download project requirements
                  </a>
                </p>
              </section>
            </div>
          )}
        </main>
      </div>
      {field && (
        <Modal
          key={field}
          close={() => {
            if (!busy) {
              L(null);
              E("");
            }
          }}
          title={
            names[field]
              ? (item.id ? "Edit " : "Add ") + names[field]
              : {
                  reminders: "Reminders",
                  feedback: "Feedback",
                  profile: demo ? "Create your profile" : "Edit profile",
                  delete: "Remove entry?",
                }[field]
          }
        >
          {field === "reminders" ? (
            <>
              <p>
                {due.length ? "Still due this period" : "You’re up to date."}
              </p>
              {due.map((h) => (
                <div className="line" key={h.id}>
                  <Bell />
                  {h.name}
                </div>
              ))}
              {link("Open habits", 2)}
            </>
          ) : field === "delete" ? (
            <>
              <p>Remove “{item.name}” and its history?</p>
              <button
                className="primary danger"
                disabled={busy}
                onClick={() =>
                  persist(
                    {
                      ...data,
                      [modal.group]: data[modal.group].filter(
                        (x) => x.id !== item.id,
                      ),
                    },
                    "Entry removed",
                  )
                }
              >
                Remove
              </button>
            </>
          ) : (
            <Editor kind={field} item={item} d={d} save={submit} busy={busy} />
          )}
          {err && <p role="alert">{err}</p>}
        </Modal>
      )}
      {notice && (
        <div className="toast" role="status">
          {notice}
        </div>
      )}
    </>
  );
}
function Admin({ r, d, act }) {
  const users = r.users,
    active = users.filter((x) => x.seen >= shift(d, -29) && !x.locked).length;
  const sum = (k) => total(users, (u) => u.stats[k]),
    count = total(users, (u) =>
      u.stats.month === month(d) ? u.stats.entries : 0,
    );
  const metrics = [
    ["Active · 30 days", active],
    ["Engagement", pct(active, users.length) + "%"],
    ["Monthly entries", count],
    ["Habit completion", pct(sum("done"), sum("total")) + "%"],
    ["Average goal progress", pct(sum("progress"), sum("goals")) + "%"],
    ["Profiles", users.length],
  ];
  return (
    <div className="stack">
      <div className="row">
        <h2>Usage summary</h2>
        <button
          className="secondary"
          onClick={() => csv("Usage-" + d, [["Metric", "Value"], ...metrics])}
        >
          <Download />
          Usage CSV
        </button>
      </div>
      <div className="metrics">
        {metrics.map(([k, v], i) => (
          <Metric key={k} title={k} n={v} tone={colors[i % 4]} i={nav[i]} />
        ))}
      </div>
      <div className="columns">
        <section className="panel">
          <h2>Users</h2>
          {users.map((u) => (
            <div className="line" key={u.uid}>
              <div className="grow">
                <b>{u.name}</b>
                <small>Last active {u.seen}</small>
              </div>
              {u.self ? (
                "You"
              ) : (
                <button
                  className="secondary"
                  onClick={() => act("toggle", u.uid)}
                >
                  {u.locked ? "Reactivate" : "Pause access"}
                </button>
              )}
            </div>
          ))}
        </section>
        <section className="panel">
          <h2>Feedback</h2>
          {!r.feedback.length && <p>No feedback yet.</p>}
          {r.feedback.map((f) => (
            <div className="goal" key={f.id}>
              <small>
                {users.find((u) => u.uid === f.uid)?.name} · {f.created}
              </small>
              <p>{f.message}</p>
              <button className="link" onClick={() => act("resolve", f.id)}>
                {f.resolved ? "Resolved · Reopen" : "Mark resolved"}
              </button>
            </div>
          ))}
        </section>
      </div>
      <small>
        Habit and goal metrics reflect each profile’s last save. Engagement is
        the share of profiles active in the last 30 days.
      </small>
    </div>
  );
}
