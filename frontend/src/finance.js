export const today = () =>
  new Date(Date.now() + 19800000).toISOString().slice(0, 10);
export function shift(d, n) {
  return new Date(Date.parse(d) + 86400000 * n).toISOString().slice(0, 10);
}
export function month(d, n = 0) {
  let t = new Date(d.slice(0, 7) + "-01");
  t.setUTCMonth(t.getUTCMonth() + n);
  return t.toISOString().slice(0, 7);
}
export function period(d, f) {
  if (f === "Monthly") return d.slice(0, 7) + "-01";
  if (f === "Weekly") return shift(d, -((new Date(d).getUTCDay() + 6) % 7));
  return d;
}
export function history(h, d) {
  const dates = [],
    hits = new Set(h.log.map((x) => period(x, h.freq)));
  let end = period(d, h.freq),
    start = period(h.start, h.freq);
  while (end >= start) {
    dates.unshift({ day: end, done: hits.has(end) });
    end =
      h.freq === "Monthly"
        ? month(end, -1) + "-01"
        : shift(end, h.freq === "Weekly" ? -7 : -1);
  }
  let streak = 0;
  for (
    let i = dates.length - 1 - Number(!dates.at(-1)?.done);
    i >= 0 && dates[i].done;
    i--
  )
    streak++;
  return {
    dates,
    streak,
    done: !!dates.at(-1)?.done,
    count: dates.filter((i) => i.done).length,
  };
}
export function snapshot(data, d) {
  let cash = data.opening,
    income = 0,
    expense = 0,
    invested = 0;
  for (let t of data.tx) {
    if (t.date > d) continue;
    let a = t.amount;
    cash += t.type === "Income" ? a : -a;
    if (t.type === "Investment") invested += a;
    if (t.date.slice(0, 7) === d.slice(0, 7)) {
      if (t.type === "Income") income += a;
      if (t.type === "Expense") expense += a;
    }
  }
  const current = new Map();
  for (let a of data.assets
    .filter((a) => a.date <= d)
    .sort((a, b) => a.date.localeCompare(b.date)))
    current.set(a.type + a.name.trim().toLowerCase(), a);
  let assets = 0,
    debt = 0;
  for (let a of current.values()) {
    if (a.type === "Debt") debt += a.amount;
    else assets += a.amount;
  }
  return {
    cash,
    income,
    expense,
    invested,
    assets,
    debt,
    net: cash + invested + assets - debt,
  };
}
export function stats(data, d) {
  let done = 0,
    total = 0;
  for (let h of data.habits) {
    let p = history(h, d);
    done += p.count;
    total += p.dates.length;
  }
  return {
    done,
    total,
    goals: data.goals.length,
    progress: data.goals.reduce(
      (s, g) => s + Math.min(1, g.saved / g.target),
      0,
    ),
    entries: data.tx.filter((t) => t.date.startsWith(month(d))).length,
    month: month(d),
  };
}
export const empty = (name) => ({
  name,
  opening: 0,
  tx: [],
  assets: [],
  habits: [],
  goals: [],
});
export const cats = {
  Income: ["Salary", "Freelance", "Interest", "Gift", "Other"],
  Expense: [
    "Food",
    "Housing",
    "Travel",
    "Shopping",
    "Health",
    "Bills",
    "Education",
    "Leisure",
    "Other",
  ],
  Investment: ["Mutual funds", "Stocks", "Deposit", "Other"],
};
export function sample(d) {
  let data = empty("Ananya Rao"),
    i = 0;
  data.opening = 9700000;
  const add = (date, name, category, type, value) =>
    data.tx.unshift({
      id: "t" + i++,
      date,
      name,
      category,
      type,
      amount: value * 100,
    });
  for (let j = -6; j <= 0; j++) {
    let m = month(d, j);
    for (let [day, name, cat, type, a] of [
      [1, "Monthly salary", "Salary", "Income", 62000],
      [2, "Indiranagar rent", "Housing", "Expense", 16500],
      [4, "Index fund SIP", "Mutual funds", "Investment", 6000],
      [6, "Electricity bill", "Bills", "Expense", 1420 + j * 45],
      [8, "Weekend groceries", "Food", "Expense", 2450 - j * 51],
      [10, "Metro card recharge", "Travel", "Expense", 1200],
      [
        12,
        "Home essentials",
        "Shopping",
        "Expense",
        [8500, 2900, 32600, 1800, 13900, 2200, 3180][j + 6],
      ],
      [15, "Health insurance", "Health", "Expense", 2140],
      [18, "Phone and Wi-Fi", "Bills", "Expense", 1199],
      [20, "Website design", "Freelance", "Income", j % 2 ? 11500 : 5900],
      [22, "Family dinner", "Food", "Expense", 2130],
      [24, "Monthly groceries", "Food", "Expense", 3240],
      [26, "Bengaluru Metro", "Travel", "Expense", 500],
      [28, "Blue Tokai Coffee", "Food", "Expense", 265],
    ]) {
      let date = m + "-" + String(day).padStart(2, "0");
      if (date <= d) add(date, name, cat, type, a);
    }
  }
  data.assets = [
    {
      id: "v",
      date: month(d, -6) + "-01",
      type: "Asset",
      name: "Gold",
      amount: 4250000,
    },
  ];
  data.goals = [
    ["Emergency fund", 72000, 100000],
    ["Goa getaway", 18750, 30000],
    ["New laptop", 27000, 90000],
  ].map(([name, s, t], i) => ({
    id: "g" + i,
    name,
    saved: s * 100,
    target: t * 100,
    due: shift(d, 90 + i * 60),
  }));
  data.habits = [
    "Log daily expenses",
    "Save ₹200",
    "Avoid impulse buys",
    "Review weekly budget",
  ].map((name, i) => {
    let freq = i === 3 ? "Weekly" : "Daily",
      start = shift(d, -20);
    return {
      id: "h" + i,
      name,
      freq,
      start,
      remind: true,
      log: history({ start, freq, log: [] }, d)
        .dates.filter(
          (_, k, a) =>
            k > 0 && !(k === a.length - 1 && i % 2) && k !== [8, 13, 17, -1][i],
        )
        .map((x) => x.day),
    };
  });
  return data;
}
