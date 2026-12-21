"use strict";
const $ = (id) => document.getElementById(id),
  root = $("root"),
  days = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ],
  slots = ["Breakfast", "Lunch", "Dinner"],
  colors = ["#bc5a2a", "#387bb4", "#9d4baa", "#22846a", "#a57a05", "#c63668"];
const esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;"),
  money = (c) => "€" + (c / 100).toFixed(2),
  sum = (a) => a.reduce((x, y) => x + y, 0),
  map = (a, fn) => a.map(fn).join(""),
  keys = Object.keys;
let C,
  R,
  I,
  F,
  version,
  code = sessionStorage.flatCode || "",
  page = "Welcome",
  who = 0,
  day = (new Date().getDay() + 6) % 7,
  quiz = 0,
  filter = -1,
  handlers = [],
  pending = false;
const person = (name) => ({
  name,
  diet: "Any",
  mode: "Just eat well",
  avoid: [],
  dislikes: [],
  limits: {},
  ratings: {},
  away: [],
  off: [],
  minutes: 30,
  budget: null,
});
const fresh = () => ({
  name: "",
  members: [person(""), person("")],
  pantry: {},
  lots: {},
  locks: {},
  prices: {},
  store: "DIA",
  green: 1,
  cap: 27,
  budget: null,
  history: [],
  checked: [],
  votes: {},
  shop: "Sunday",
});
function btn(label, fn, cls = "") {
  return (
    '<button class="' +
    cls +
    '" data-act="' +
    (handlers.push(fn) - 1) +
    '">' +
    esc(label) +
    "</button>"
  );
}
const main = (label, fn) => btn(label, fn, "primary"),
  card = (s, cls = "") => '<section class="' + cls + '">' + s + "</section>",
  row = (...s) => '<div class="row">' + s.join("") + "</div>",
  grid = (s) => '<div class="grid">' + s + "</div>",
  line = (a, b) =>
    '<div class="line"><div>' + a + "</div><div>" + b + "</div></div>",
  tag = (s) => '<div class="tag">' + esc(s) + "</div>",
  hint = (s) => "<small>" + esc(s) + "</small>",
  title = (s) => "<h1>" + esc(s) + "</h1>",
  sub = (s) => "<h3>" + esc(s) + "</h3>",
  fold = (label, s) =>
    "<details><summary>" + esc(label) + "</summary>" + s + "</details>";
const input = (id, label, v = "", type = "number", attrs = "") =>
  "<label>" +
  esc(label) +
  '<input id="' +
  id +
  '" type="' +
  type +
  '" value="' +
  esc(v ?? "") +
  '" ' +
  (type == "number" ? 'min="0" step="any" ' : "") +
  attrs +
  "></label>";
const pick = (id, label, a, v) =>
  "<label>" +
  esc(label) +
  '<select id="' +
  id +
  '">' +
  map(
    a,
    (x, i) =>
      '<option value="' +
      i +
      '" ' +
      (x === v ? "selected" : "") +
      ">" +
      esc(x) +
      "</option>",
  ) +
  "</select></label>";
const check = (id, label, on) =>
  '<label><input type="checkbox" id="' +
  id +
  '" ' +
  (on ? "checked" : "") +
  "> " +
  esc(label) +
  "</label>";
const badge = (i) =>
  '<span class="pill"><span class="dot" style="background:' +
  colors[i] +
  '"></span>' +
  esc(F.members[i].name) +
  "</span>";
const val = (id) => $(id).value.trim(),
  euros = (id) => (val(id) === "" ? null : Math.round(Number(val(id)) * 100)),
  selected = (id) => $(id).selectedOptions[0].textContent;
function error(e) {
  $("error").textContent = e.message || String(e);
  $("error").hidden = false;
}
$("error").onclick = () => ($("error").hidden = true);
async function run(fn) {
  if (pending) return;
  pending = true;
  $("error").hidden = true;
  $("busy").hidden = false;
  root.inert = true;
  try {
    await fn();
  } catch (e) {
    error(e);
  } finally {
    $("busy").textContent = "Working on your flat…";
    pending = false;
    $("busy").hidden = true;
    root.inert = false;
  }
}
root.onclick = (e) => {
  const b = e.target.closest("button");
  if (b) run(handlers[b.dataset.act]);
};
async function api(path, data, method = data ? "POST" : "GET") {
  const res = await fetch(path, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + code,
    },
    body: data ? JSON.stringify(data) : undefined,
    cache: "no-store",
  });
  const r = await res.json();
  if (!res.ok)
    throw Error(
      Array.isArray(r.detail)
        ? r.detail
            .map((e) => e.loc.slice(1).join(" ") + ": " + e.msg)
            .join(" · ")
        : r.detail,
    );
  return r;
}
async function save(next = F) {
  if (code) {
    version = (await api("state", { version, state: next }, "PUT")).version;
  }
  F = next;
}
async function openFlat(key) {
  code = key;
  try {
    const r = await api("state");
    version = r.version;
    F = r.state;
    sessionStorage.flatCode = code;
    who = 0;
    filter = -1;
    go("Home");
  } catch (e) {
    code = "";
    sessionStorage.removeItem("flatCode");
    go("Welcome");
    throw e;
  }
}
function go(next, scroll = true) {
  outlookPlan = null;
  fairPreview = null;
  rehearsal = null;
  absence = 0;
  alternatives = [];
  preview = null;
  priority = {};
  marketLimit = 3;
  page = next;
  render();
  if (scroll) window.scrollTo(0, 0);
}
function people() {
  return row(
    map(F.members, (m, i) =>
      btn(
        m.name,
        () => {
          who = i;
          quiz = 0;
          render();
        },
        who === i ? "active" : "",
      ),
    ),
  );
}
let series = null,
  replay = "next",
  outlookPlan = null,
  outlookLimit = 2,
  focusGroup = 0;
const percent = (n) => (n > 0 ? "+" : "") + n.toFixed(2) + "%";
async function openPrices() {
  series ??= await api("outlook");
  go("Prices");
}
function priceAt(p, rates) {
  return sum(
    p.lines.map(
      (l) =>
        l.packs *
        Math.max(
          1,
          Math.floor(l.price * (1 + rates[series.mapping[l.name]] / 100) + 0.5),
        ),
    ),
  );
}
function trend(observed, forecast) {
  const all = observed.concat(forecast),
    low = Math.min(0, ...all),
    high = Math.max(0, ...all);
  const y = (v) => 137 - (120 * (v - low)) / (high - low || 1);
  const curve = (a, color) =>
    '<polyline points="' +
    a.map((v, i) => 6 + (588 * i) / (a.length - 1) + "," + y(v)).join(" ") +
    '" fill="none" stroke="' +
    color +
    '" stroke-width="3" stroke-linejoin="round"/>';
  return (
    '<svg class="trend" viewBox="0 0 600 150" role="img" aria-label="Monthly changes. Values in the table below."><path stroke="#b6c4b8" stroke-dasharray="5 6" d="M6 ' +
    y(0) +
    'H594"/>' +
    curve(observed, "#9befcc") +
    curve(forecast, "#ffab71") +
    "</svg>"
  );
}
function accuracyPanel() {
  const d = series,
    g = focusGroup,
    h = d.actual.map((row) => row[g]),
    f = d.model.map((row) => row[g]);
  return card(
    tag("Forecast check · " + d.dates.length + " months") +
      sub("Could we have predicted it?") +
      pick("focusGroup", "Food category", d.labels, d.labels[g]) +
      '<div class="chartbox">' +
      line(
        '<span class="mint">● Observed</span>',
        '<span class="apricot">● Ridge model</span>',
      ) +
      trend(h, f) +
      line(d.dates[0], d.dates.at(-1)) +
      "</div>" +
      hint(
        "Monthly change · observed range " +
          percent(Math.min(...h)) +
          " to " +
          percent(Math.max(...h)),
      ) +
      map(
        ["Ridge regression", "No price change", "Last year’s monthly change"],
        (label, i) => line(label, d.mae[i][g].toFixed(2) + " pp"),
      ) +
      hint(
        "Mean absolute error in percentage points. Lower is better. Each prediction uses only earlier months of this data snapshot.",
      ) +
      fold(
        "Inspect all 60 predictions",
        map(d.dates, (date, i) =>
          line(date, percent(h[i]) + " observed · " + percent(f[i]) + " model"),
        ),
      ) +
      btn("Export 480 predictions", () => {
        const rows = [
          "month,series,actual_pct,ridge_pct,unchanged_pct,prior_year_pct,absolute_error_pp",
        ];
        d.dates.forEach((date, i) =>
          d.labels.forEach((_, j) =>
            rows.push(
              [
                date,
                "CP011" + j + "ESM086NEST",
                d.actual[i][j],
                d.model[i][j],
                0,
                d.seasonal[i][j],
                Math.abs(d.actual[i][j] - d.model[i][j]),
              ].join(","),
            ),
          ),
        );
        const link = document.createElement("a");
        link.href = URL.createObjectURL(
          new Blob([rows.join("\r\n")], { type: "text/csv;charset=utf-8" }),
        );
        link.download = "spain-hicp-backtest.csv";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      }) +
      fold(
        "Data and method",
        hint(
          "Eight Spanish food indices · January 1996 to November 2026 · 2025 = 100. Separate ridge models use calendar month and 1, 2, 3 and 12 month lags. The last 60 months are evaluated one step at a time. National categories are broad proxies. Errors on indices do not measure supermarket accuracy.",
        ) +
          map(d.labels, (label, i) =>
            line(
              '<a target="_blank" rel="noopener" href="https://fred.stlouisfed.org/data/CP011' +
                i +
                'ESM086NEST">' +
                esc(label) +
                "</a>",
              hint(
                keys(d.mapping)
                  .filter((n) => d.mapping[n] === i)
                  .join(", "),
              ),
            ),
          ),
      ),
  );
}
async function priceSearch() {
  const { members, pantry, prices, cap, budget, green, locks } = F;
  outlookPlan = await api("plan", {
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks,
    store: actualStore(),
    strategy: "outlook",
    replay,
    reference: Object.fromEntries(F.plan.meals.map((m) => [m.slot, m.key])),
    max_changes: +val("priceLimit"),
  });
  render();
  $("pricePreview").scrollIntoView({ block: "start" });
}
function pricePanel() {
  const p = F.plan,
    d = series,
    future = replay === "next",
    rates = future ? d.next : d.annual[d.dates.indexOf(replay)],
    cost = priceAt(p, rates),
    q = outlookPlan;
  const worst = d.annual
    .map((r, i) => ({ cost: priceAt(p, r), date: d.dates[i] }))
    .sort((a, b) => b.cost - a.cost)[0];
  const changeTo = (value) => {
    replay = value;
    outlookPlan = null;
    render();
  };
  const parts = d.labels
    .map((label, i) => {
      const lines = p.lines.filter((l) => l.packs && d.mapping[l.name] === i);
      const delta = priceAt({ lines }, rates) - sum(lines.map((l) => l.cents));
      return { label, delta, lines, rate: rates[i] };
    })
    .filter((x) => x.lines.length)
    .sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));
  const max = Math.max(1, ...parts.map((x) => Math.abs(x.delta)));
  const free = p.meals.filter((m) => !F.locks[m.slot]).length;
  return (
    tag("Spain · Eurostat HICP via FRED") +
    title("Your basket through time") +
    card(
      tag(
        future
          ? "One-month scenario · " + d.target
          : "12-month change ending " + replay,
      ) +
        '<div class="forecastTotal">' +
        money(cost) +
        "</div>" +
        line("Current shop " + money(p.total), signed(cost - p.total, money)) +
        hint(
          future
            ? "December 2026 model movement applied once to your listed pack prices. This is a scenario, not a local quote."
            : "Historical annual changes applied to the same packs at current prices. This does not reconstruct past receipts.",
        ) +
        row(
          btn("Model month", () => changeTo("next")),
          btn("Highest annual replay · " + worst.date, () =>
            changeTo(worst.date),
          ),
        ) +
        pick(
          "replay",
          "Select a scenario",
          ["Model · " + d.target, ...d.dates.map((x) => "Year to " + x)],
          future ? "Model · " + d.target : "Year to " + replay,
        ),
      "pricehero",
    ) +
    '<div class="priceColumns"><div>' +
    card(
      sub("What moves the bill?") +
        (map(parts, (x) =>
          line(
            esc(x.label) +
              " · " +
              percent(x.rate) +
              '<div class="slope"><i style="width:' +
              (Math.abs(x.delta) * 100) / max +
              "%;background:" +
              (x.delta > 0 ? "#cc6641" : "#27866a") +
              '"></i></div>' +
              hint(x.lines.map((l) => l.name).join(" ")),
            signed(x.delta, money),
          ),
        ) || hint("No packs to buy.")) +
        hint(
          "Bars show the absolute change in euros. Each pack is rounded to cents. Your saved prices stay unchanged.",
        ),
    ) +
    card(
      sub("Adapt the menu") +
        hint(
          "Keep the normal checkout at or below your current total. Locks, personal limits and attendance stay in place. Taste and emissions may change.",
        ) +
        pick(
          "priceLimit",
          "Maximum recipe swaps",
          Array.from({ length: free + 1 }, (_, i) => i),
          Math.min(free, outlookLimit),
        ) +
        main("Find a cheaper basket", priceSearch) +
        (q
          ? '<div id="pricePreview">' +
            line("Scenario", money(cost) + " → " + money(q.projected)) +
            line("Normal checkout", money(p.total) + " → " + money(q.total)) +
            line(
              "Food footprint",
              signed(carbon(q) - carbon(p), (v) => v.toFixed(2) + " kg CO₂e"),
            ) +
            hint(
              q.optimal
                ? "Proven minimum for this scenario."
                : "Time limit reached. Lower bound " + money(q.lower_bound),
            ) +
            (q.projected < cost
              ? differences(q) +
                fold("Pack changes", packDiff(q)) +
                main("Use these meals", async () => {
                  if (
                    !confirm(
                      "Replace meals and clear checks and draft split? Your original prices stay in place.",
                    )
                  )
                    return;
                  const next = structuredClone(F);
                  next.plan = q;
                  next.checked = [];
                  delete next.bill;
                  await save(next);
                  go("Shop");
                })
              : hint("No cheaper basket found under these limits.")) +
            "</div>"
          : ""),
    ) +
    "</div><div>" +
    accuracyPanel() +
    "</div></div>"
  );
}
function bindPrices() {
  $("replay").onchange = () => {
    replay = series.dates[+val("replay") - 1] || "next";
    outlookPlan = null;
    render();
  };
  $("priceLimit").onchange = () => {
    outlookLimit = +val("priceLimit");
    outlookPlan = null;
    render();
  };
  $("focusGroup").onchange = () => {
    focusGroup = +val("focusGroup");
    render();
  };
}

let tourStep = 0,
  tour = null;
async function startTour() {
  series ??= await api("outlook");
  const members = [person("Laia"), person("Alex")];
  members[0].ratings = { pulse: 1 };
  members[1].ratings = { toast: 1 };
  for (const m of members) m.away = Array.from({ length: 18 }, (_, i) => i + 3);
  const reference = { 0: "sunrise", 1: "pulse", 2: "chilli" };
  const base = await api("plan", { members, locks: reference });
  const fair = await api("plan", {
    members,
    reference,
    max_changes: 1,
    strategy: "fair",
  });
  const bill = await api("settle", {
    receipt: fair.total,
    payer: 0,
    lines: fair.lines.map(({ name, grams, packs, cents }) => ({
      name,
      grams,
      packs,
      cents,
    })),
  });
  tour = { base, fair, bill };
  tourStep = 0;
  go("Tour");
}
function guided() {
  const { base, fair, bill } = tour,
    d = series;
  const next = (n) => {
    tourStep = n;
    render();
    window.scrollTo(0, 0);
  };
  const step = (title, value, detail) =>
    card(
      tag("Live demo · " + (tourStep + 1) + " / 4") +
        "<h1>" +
        esc(title) +
        '</h1><div class="forecastTotal">' +
        esc(value) +
        "</div><p>" +
        esc(detail) +
        "</p>",
      "showcase",
    );
  const panels = [
    () =>
      step(
        "One trip or two?",
        money(base.separate - base.total),
        "Difference from buying the same portions separately. Two diners, three shared meals and an empty pantry.",
      ) +
      grid(
        metric("Together", money(base.total), "One shared checkout") +
          metric("Apart", money(base.separate), "Each buys whole packs") +
          metric("Meals", base.meals.length, "Monday for two"),
      ) +
      fold(
        "Inspect the shared shop",
        map(base.lines, (l) =>
          line(esc(l.name) + " × " + l.packs, money(l.cents)),
        ),
      ),
    () =>
      step(
        "Whose favourite wins?",
        [base, fair]
          .map(
            (p) =>
              Number(p.meals.some((m) => m.key === "pulse")) +
              Number(p.meals.some((m) => m.key === "toast")),
          )
          .join(" → ") + " diners",
        "Laia wants lentil pilaf. Alex wants avocado toast. The solver can swap one dish without raising the bill or taking a favourite away.",
      ) +
      card(
        map(fair.meals, (m, i) =>
          line(
            slots[i % 3],
            (base.meals[i].key !== m.key
              ? "<s>" + esc(R[base.meals[i].key].title) + "</s> → "
              : "") + esc(R[m.key].title),
          ),
        ) +
          line("Checkout", money(base.total) + " → " + money(fair.total)) +
          line(
            "Busiest cook on revised menu",
            Math.max(...fair.rota.before) +
              " → " +
              Math.max(...fair.rota.after) +
              " min",
          ),
      ),
    () =>
      step(
        "What if prices move?",
        money(priceAt(fair, d.next)),
        "December 2026 scenario for the revised basket. National category changes are applied once to each pack. Actual shop prices can differ.",
      ) +
      grid(
        map(
          ["Ridge regression", "No change", "Last year’s change"],
          (label, i) =>
            metric(
              label,
              d.pooled[i].toFixed(2) + " pp",
              "Mean absolute error",
            ),
        ),
      ) +
      hint(
        "Eurostat via FRED · 60 months × 8 overlapping series. Lower error is better. These scores evaluate national indices, not individual products.",
      ),
    () =>
      step(
        "Who pays for leftovers?",
        money(fair.total - sum(bill.due)),
        "Laia pays at checkout. The unconsumed balance stays with the buyer until someone uses that stock.",
      ) +
      card(
        line("Laia’s food", money(bill.due[0])) +
          line("Alex’s food", money(bill.due[1])) +
          line("Alex pays Laia", money(bill.transfers[0]?.cents || 0)) +
          line("Full receipt", money(fair.total)),
      ),
  ];
  return (
    row(
      btn("Exit demo", () => {
        tour = null;
        go("Welcome");
      }),
      hint("Fictional household · Research prices · no saved changes"),
    ) +
    panels[tourStep]() +
    row(
      tourStep ? btn("Previous", () => next(tourStep - 1)) : "",
      tourStep < 3
        ? main(
            ["Balance the menu", "Test price changes", "Settle the bill"][
              tourStep
            ],
            () => next(tourStep + 1),
          )
        : main("Explore this menu", () => {
            F = fresh();
            F.name = "Monday for two";
            F.store = "Research";
            F.members = [person("Laia"), person("Alex")];
            F.members[0].ratings = { pulse: 1 };
            F.members[1].ratings = { toast: 1 };
            for (const m of F.members)
              m.away = Array.from({ length: 18 }, (_, i) => i + 3);
            F.plan = fair;
            code = "";
            who = 0;
            filter = -1;
            tour = null;
            replay = "next";
            go("Prices");
          }),
    )
  );
}

function welcome() {
  return (
    card(
      plate() +
        tag("Plan together  /  Cook once") +
        "<h1>One kitchen.<br><em>One weekly shop.</em></h1>" +
        "<p>Plan a week for two to six people. Choose dishes everyone can eat, share the shop and settle the bill.</p>" +
        row(
          main("Create your flat", () => {
            F = fresh();
            go("Name");
          }) +
            btn("Guided demo", startTour) +
            btn("Try a sample week", async () => {
              F = fresh();
              F.name = "Casa Gràcia";
              F.pantry = { chickpeas: 240, spinach: 200, apple: 300 };
              for (const [name, grams] of Object.entries(F.pantry))
                F.lots[name] = [{ grams, cents: 0, owner: 0 }];
              F.members = [person("Laia"), person("Alex"), person("Sam")];
              F.members[0].diet = "Vegetarian";
              F.members[1].away = [14];
              F.members[2].mode = "I track";
              F.members[2].limits = { kcal: 2300, protein: 55 };
              F.members[0].ratings = { pulse: 1, salad: 1, gold: 1, toast: 1 };
              F.members[1].ratings = {
                chilli: 1,
                sunrise: 1,
                bean: 1,
                gold: -1,
              };
              F.members[2].ratings = {
                mezze: 1,
                lime: 1,
                bircher: 1,
                pulse: -1,
              };
              await generate();
            }),
        ),
      "feature intro",
    ) +
    grid(
      card(
        tag("01 / Plan") +
          sub("A menu that fits") +
          hint("Set who’s home, eating preferences and time limits."),
      ) +
        card(
          tag("02 / Compare") +
            sub("Try a different week") +
            hint(
              "Compare cost, prep time and emissions without losing favourite meals.",
            ),
        ) +
        card(
          tag("03 / Share") +
            sub("Split each pack") +
            hint(
              "Pay for the portions you use. Carry the rest into next week.",
            ),
        ),
    ) +
    card(
      sub("Open your flat") +
        input("key", "Private flat code", "", "password") +
        main("Open flat", () => openFlat(val("key"))) +
        hint(
          "Anyone with the code can see and edit all profiles. Use fictional data for the demo.",
        ),
    ) +
    card(
      tag("Interactive example · Monday") +
        sub("Can both diners get a favourite?") +
        hint(
          "Laia likes lentil pilaf. Alex likes avocado toast. Try one swap without increasing a €25.59 shop. This disposable example uses Research prices.",
        ) +
        main("Try the fairness demo", async () => {
          const demo = fresh();
          demo.name = "Monday for two";
          demo.store = "Research";
          demo.members = [person("Laia"), person("Alex")];
          demo.members[0].ratings = { pulse: 1 };
          demo.members[1].ratings = { toast: 1 };
          for (const m of demo.members)
            m.away = Array.from({ length: 18 }, (_, i) => i + 3);
          demo.plan = await api("plan", {
            members: demo.members,
            store: demo.store,
            locks: { 0: "sunrise", 1: "pulse", 2: "chilli" },
          });
          demo.plan.optimal = false;
          F = demo;
          code = "";
          filter = -1;
          who = 0;
          changeLimit = 1;
          go("Compare");
          $("fairResult").closest("section").scrollIntoView();
        }),
    ) +
    btn("How it works", () => go("Method"))
  );
}
function nameStep() {
  return (
    tag("01 / 04 · Welcome") +
    title("What do you call home?") +
    card(
      input("name", "Flat name", F.name, "text", "maxlength=40") +
        pick("count", "How many people?", [2, 3, 4, 5, 6], F.members.length) +
        main("Add flatmates", () => {
          F.name = val("name");
          if (!F.name) throw Error("Give your flat a name");
          F.members = Array.from(
            { length: +selected("count") },
            (_, i) => F.members[i] || person(""),
          );
          go("Names");
        }),
    )
  );
}
function names() {
  return (
    tag("02 / 04 · Housemates") +
    title("Meet the table") +
    card(
      map(F.members, (m, i) =>
        input("n" + i, "Flatmate " + (i + 1), m.name, "text", "maxlength=32"),
      ) +
        row(
          btn("Back", () => go("Name")) +
            main("Set preferences", () => {
              let names = F.members.map((_, i) => val("n" + i));
              if (
                names.includes("") ||
                new Set(names.map((n) => n.toLowerCase())).size !== names.length
              )
                throw Error("Use different, non-empty names");
              F.members.forEach((m, i) => (m.name = names[i]));
              who = 0;
              go("Setup");
            }),
        ),
    )
  );
}
const labels = [
  "Energy · kcal ±2%",
  "Protein · g min",
  "Carbs · g ±10%",
  "Fat · g ±10%",
  "Fibre · g min",
  "Sugar · g max",
  "Salt · g max",
];
function profile() {
  const m = F.members[who],
    setup = page === "Setup";
  const checks = (a, kind) =>
    grid(map(a, (x, i) => check(kind + i, x, m[kind].includes(x))));
  return (
    (setup
      ? tag("03 / 04 · Profile " + (who + 1) + " of " + F.members.length)
      : people()) +
    title(m.name) +
    card(
      row(
        pick(
          "mode",
          "Planning mode",
          ["Just eat well", "I track", "Specific needs"],
          m.mode,
        ) +
          pick(
            "diet",
            "Diet",
            ["Any", "Vegan", "Vegetarian", "Pescatarian", "No pork", "Halal*"],
            m.diet,
          ),
      ) +
        hint(
          "* Excludes meat. No certification or trace data. Check every label and kitchen for cross-contact.",
        ) +
        row(
          input("minutes", "Weekdays · max minutes", m.minutes) +
            input(
              "budget",
              "Food used · weekly € cap",
              m.budget === null ? "" : m.budget / 100,
            ),
        ) +
        '<div id="targets" ' +
        (m.mode === "Just eat well" ? "hidden" : "") +
        ">" +
        hint(
          "Optional daily targets, prorated for meals at home. Ask a clinician about specific needs. No pregnancy or medical prescription.",
        ) +
        '<div id="preset" ' +
        (m.mode === "Specific needs" ? "" : "hidden") +
        ">" +
        btn("Set your own salt ceiling", () => {
          $("salt").focus();
        }) +
        "</div>" +
        grid(map(C.fields, (f, i) => input(f, labels[i], m.limits[f]))) +
        "</div>" +
        fold(
          "Exclude allergens · " + m.avoid.length,
          checks(C.allergens, "avoid"),
        ) +
        fold(
          "Never use these ingredients · " + m.dislikes.length,
          checks(keys(I), "dislikes"),
        ) +
        main(
          setup
            ? who === F.members.length - 1
              ? "Start taste quiz"
              : "Next flatmate"
            : "Save & clear old plan",
          async () => {
            const next = structuredClone(F),
              p = next.members[who];
            p.mode = selected("mode");
            p.diet = selected("diet");
            p.minutes = +val("minutes");
            p.budget = euros("budget");
            p.limits = {};
            if (
              p.minutes < 1 ||
              p.minutes > 180 ||
              !Number.isInteger(p.minutes) ||
              p.budget < 0
            )
              throw Error("Use 1–180 minutes and a non-negative budget");
            if (p.mode !== "Just eat well")
              for (const f of C.fields)
                if (val(f)) {
                  if (+val(f) <= 0) throw Error("Targets must be positive");
                  p.limits[f] = +val(f);
                }
            p.avoid = C.allergens.filter((_, i) => $("avoid" + i).checked);
            p.dislikes = keys(I).filter((_, i) => $("dislikes" + i).checked);
            next.plan = null;
            delete next.bill;
            next.checked = [];
            await save(next);
            if (setup && ++who < F.members.length) go("Setup");
            else {
              if (setup) who = 0;
              quiz = 0;
              go(setup ? "Quiz" : "Week");
            }
          },
        ),
    )
  );
}
function voteButtons(i, k, advance = false) {
  const m = F.members[i];
  return row(
    map([-1, 1], (v) =>
      btn(
        v > 0 ? "👍 Like" : "👎 Pass",
        async () => {
          const next = structuredClone(F),
            ratings = next.members[i].ratings;
          if (!advance && ratings[k] === v) {
            delete ratings[k];
            delete next.votes[i + "_" + k];
          } else {
            ratings[k] = v;
            if (!advance) next.votes[i + "_" + k] = v;
          }
          await save(next);
          if (advance) quiz++;
          render();
        },
        m.ratings[k] === v ? "active" : "",
      ),
    ),
  );
}
const stores = ["DIA", "Carrefour", "Research"];
const actualStore = () => F?.store || "Research";
function itemsFor(store) {
  return Object.fromEntries(
    keys(C.items).map((n) => [n, { ...C.items[n], ...C.offers[store]?.[n] }]),
  );
}
function overrides(store) {
  return store === actualStore() ? F.prices : F.storePrices?.[store] || {};
}
function chooseStore(next, store) {
  next.storePrices ??= {};
  next.storePrices[actualStore()] = { ...F.prices };
  next.prices = { ...overrides(store) };
  next.store = store;
}
function bindStore() {
  let current = actualStore();
  const edits = {};
  $("store").onchange = () => {
    edits[current] = Object.fromEntries(keys(I).map((n) => [n, val("p" + n)]));
    current = selected("store");
    const items = itemsFor(current);
    for (const n of keys(items)) {
      const box = $("p" + n),
        item = items[n];
      box.parentNode.firstChild.textContent = "€ / " + item.pack + " g";
      box.placeholder = (item.cents / 100).toFixed(2);
      box.value =
        edits[current]?.[n] ??
        (overrides(current)[n] ? overrides(current)[n] / 100 : "");
    }
  };
}
async function reprice(store) {
  if (
    (F.checked.length || F.bill) &&
    !confirm(
      "Changing stores resets the checklist and draft receipt. Continue?",
    )
  )
    return;
  const next = structuredClone(F);
  chooseStore(next, store);
  const { members, pantry, prices, cap, budget, green } = next;
  const locks = Object.fromEntries(F.plan.meals.map((m) => [m.slot, m.key]));
  const result = await api("plan", {
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks,
    store,
  });
  // A fixed-menu reprice makes no claim of optimality for the new store.
  result.optimal = false;
  next.plan = result;
  next.checked = [];
  delete next.bill;
  await save(next);
  go("Shop");
}
function compareStores(lines) {
  const matched = lines.filter(
    (l) =>
      C.offers.DIA[l.name] &&
      C.offers.Carrefour[l.name] &&
      !overrides("DIA")[l.name] &&
      !overrides("Carrefour")[l.name],
  );
  return card(
    tag("Spain · " + C.price_date) +
      sub("Same menu, different packs") +
      hint(
        "Retailer prices are snapshots. Missing products use the research table. Matching ingredients may differ by brand or preparation. Check labels, drained weights and actual local prices.",
      ) +
      grid(
        map(stores, (store) => {
          const selected = store === actualStore(),
            items = itemsFor(store),
            manual = overrides(store);
          const cost = (l) =>
            Math.ceil(
              Math.max(0, sum(l.grams) - (F.pantry[l.name] || 0)) /
                items[l.name].pack,
            ) * (manual[l.name] || items[l.name].cents);
          const count = lines.filter(
            (l) => items[l.name].url && !manual[l.name],
          ).length;
          return card(
            tag(store) +
              (selected ? '<span class="pill">Selected</span>' : "") +
              '<div class="big">' +
              money(sum(lines.map(cost))) +
              "</div>" +
              hint(
                count + " / " + lines.length + " products with retailer prices",
              ) +
              (store !== "Research"
                ? hint(
                    "Shared " +
                      matched.length +
                      "-product subtotal · " +
                      money(sum(matched.map(cost))),
                  )
                : "") +
              (selected ? "" : btn("Use " + store, () => reprice(store))),
          );
        }),
      ) +
      fold(
        "Compare matched packs",
        map(matched, (l) =>
          line(
            esc(l.name),
            map(stores.slice(0, 2), (s) => offerLink(s, l.name)),
          ),
        ) || hint("No shared listings in this shop."),
      ) +
      hint(
        "Switching checks the exact menu against your limits. Use Week to optimise a new menu for that store.",
      ),
    "accent",
  );
}
function offerLink(store, n) {
  const offer = C.offers[store]?.[n];
  if (!offer) return "";
  return (
    '<small><a target="_blank" rel="noopener noreferrer" href="' +
    esc(offer.url) +
    '">' +
    esc(
      store +
        " · " +
        offer.label +
        " · " +
        offer.pack +
        " g · " +
        money(offer.cents),
    ) +
    "</a></small>"
  );
}
let tasteReport = null;
function modelPanel(m) {
  const signature = JSON.stringify(m);
  const result =
    tasteReport?.signature === signature ? tasteReport.value : null;
  return card(
    tag("Taste lab · " + keys(m.ratings).length + " signals") +
      sub("What would you try next?") +
      hint(
        "From four ratings, a personal kernel ridge model learns from protein, carbs and fat per 100 g. Earlier suggestions use ingredient overlap. Swaps may seed votes. Review them below.",
      ) +
      main("Test my recommendations", async () => {
        tasteReport = { signature, value: await api("recommend", m) };
        render();
      }) +
      (result
        ? "<p></p>" +
          sub(result.method) +
          hint(
            "Solo suggestions within your exclusions and weekday time. Shared planning checks the whole flat.",
          ) +
          (map(result.picks, (p) =>
            line(
              esc(R[p.key].title) + hint(keys(R[p.key].parts).join(" · ")),
              voteButtons(who, p.key),
            ),
          ) || hint("No new compatible dishes left.")) +
          (result.audit
            ? grid(
                metric(
                  "Personal model",
                  Math.round(result.audit.learned * 100) + "%",
                  "Pairs ranked correctly",
                ),
                metric(
                  "Ingredient similarity",
                  Math.round(result.audit.ingredient * 100) + "%",
                  result.audit.pairs + " held-out pairs",
                ),
              ) +
              hint(
                "Each trial hides one like and one pass before fitting. Ties count half. These pairs overlap, so treat this as a personal check.",
              )
            : hint(
                "Rate at least six dishes including a like and a pass to compare models.",
              ))
        : "") +
      fold(
        "External benchmark",
        hint(
          "OpenNeuro ds007267 · 16 held-out people · 2,657 test ratings. NDCG@10 measures whether liked foods rank near the top. Higher is better.",
        ) +
          map(
            [
              ["Photo popularity", 0.771],
              ["Kernel ridge", 0.736],
              ["Random", 0.518],
              ["Nutrient cosine", 0.508],
            ],
            ([name, v]) => line(name + progress(1000 * v, 1000), v.toFixed(3)),
          ) +
          hint(
            "Popularity performed best numerically, but requires other people’s ratings of the same photos. Flat Table has new recipes. Photo choices may not predict cooked-meal satisfaction.",
          ) +
          '<a href="https://doi.org/10.18112/openneuro.ds007267.v1.1.1" target="_blank" rel="noopener">View dataset</a>',
      ),
  );
}
function tastes() {
  const setup = page === "Quiz",
    m = F.members[who],
    a = keys(R)
      .filter((k, i) => i % 2 === 0 || i === 1)
      .slice(0, 15),
    k = a[quiz],
    r = R[k];
  return (
    (setup ? tag("04 / 04 · Optional") : title("Taste profiles")) +
    people() +
    (!setup ? modelPanel(m) : "") +
    card(
      sub(
        m.name + " · " + (r ? quiz + 1 + " / " + a.length : "Quiz complete"),
      ) +
        (r
          ? "<h2>" +
            esc(r.title) +
            "</h2><p>" +
            keys(r.parts).join(" · ") +
            "</p>" +
            voteButtons(who, k, true) +
            btn("Skip dish", () => {
              quiz++;
              render();
            })
          : btn("Start over", () => {
              quiz = 0;
              render();
            })),
      "hero",
    ) +
    (setup
      ? row(
          btn("Next person", () => {
            who = (who + 1) % F.members.length;
            quiz = 0;
            render();
          }) +
            main("Finish & create flat", async () => {
              const r = await api("create", F);
              version = r.version;
              code = r.code;
              sessionStorage.flatCode = code;
              go("Access");
            }),
        )
      : "") +
    card(
      sub("Your signals") +
        hint(
          "Ratings influence future menus. Set absolute exclusions in Profiles.",
        ) +
        map(keys(m.ratings), (key) =>
          line(esc(R[key].title), voteButtons(who, key)),
        ) +
        btn("Reset ratings", async () => {
          m.ratings = {};
          for (const k of keys(F.votes))
            if (k.startsWith(who + "_")) delete F.votes[k];
          await save();
          quiz = 0;
          render();
        }),
    )
  );
}
function access() {
  return (
    title("Your flat key") +
    card(
      code
        ? "<p>Save this private code to reopen your flat. Only share it with your flatmates.</p><code>" +
            esc(code) +
            "</code>"
        : "Sample mode · Changes last until reload.",
    ) +
    row(
      main("Set up this week", () => go("Week")) +
        btn("Sign out", () => {
          sessionStorage.removeItem("flatCode");
          code = "";
          F = null;
          who = 0;
          filter = -1;
          go("Welcome");
        }),
    )
  );
}
function week() {
  return (
    title("Who’s home?") +
    pick("store", "Pack prices · Spain", stores, actualStore()) +
    hint(
      "DIA and Carrefour use dated Spanish product listings where matched, then research estimates. Overrides apply to the selected store only.",
    ) +
    hint(
      "Open each day to mark meals out and cooking availability. Everyone is home by default.",
    ) +
    grid(
      map(days, (d, j) =>
        fold(
          d +
            " · " +
            sum(
              F.members.map(
                (m) => m.away.filter((s) => Math.floor(s / 3) === j).length,
              ),
            ) +
            " away",
          map(
            slots,
            (t, l) =>
              sub(t) +
              map(F.members, (m, i) => {
                const s = 3 * j + l;
                return (
                  badge(i) +
                  row(
                    check("a" + i + "_" + s, "Eating out", m.away.includes(s)) +
                      check("o" + i + "_" + s, "Can’t cook", m.off.includes(s)),
                  )
                );
              }),
          ),
        ),
      ),
    ) +
    card(
      row(
        pick("shop", "Shop day", days, F.shop) +
          input("cap", "Max products", F.cap) +
          input(
            "max",
            "Checkout limit €",
            F.budget === null ? "" : F.budget / 100,
          ) +
          input("green", "Greener weight · 0–5", F.green),
      ) +
        fold(
          "Pantry & pack prices",
          hint(
            "Add free stock in edible grams. A lower amount discards oldest stock at its owner's expense. Check freshness first. Blank prices use the selected price source.",
          ) +
            map(keys(I), (n) =>
              row(
                input("g" + n, n + " · g", F.pantry[n] || 0) +
                  input(
                    "p" + n,
                    "€ / " + I[n].pack + " g",
                    F.prices[n] ? F.prices[n] / 100 : "",
                    "number",
                    'placeholder="' + (I[n].cents / 100).toFixed(2) + '"',
                  ),
              ),
            ),
        ) +
        check("reset", "Release all meal locks", false) +
        row(
          main("Build my week", () => collect(true)) +
            btn("Save without planning", () => collect(false)),
        ),
    )
  );
}
async function collect(build) {
  const next = structuredClone(F);
  next.members.forEach((m, i) => {
    m.away = [];
    m.off = [];
    for (let s = 0; s < 21; s++) {
      if ($("a" + i + "_" + s).checked) m.away.push(s);
      if ($("o" + i + "_" + s).checked) m.off.push(s);
    }
  });
  chooseStore(next, selected("store"));
  next.shop = selected("shop");
  next.cap = +val("cap");
  next.green = +val("green");
  next.budget = euros("max");
  if ($("reset").checked) next.locks = {};
  if (
    !Number.isInteger(next.cap) ||
    next.cap < 1 ||
    next.cap > 27 ||
    !Number.isInteger(next.green) ||
    next.green < 0 ||
    next.green > 5 ||
    next.budget < 0
  )
    throw Error(
      "Use 1–27 products, a weight of 0–5 and a non-negative budget.",
    );
  for (const n of keys(I)) {
    const qty = +val("g" + n),
      price = euros("p" + n);
    if (
      !Number.isInteger(qty) ||
      qty < 0 ||
      qty > 1000000 ||
      (price !== null && price <= 0)
    )
      throw Error("Check grams and price for " + n);
    const lots = (next.lots[n] ??= []),
      delta = qty - (next.pantry[n] || 0);
    if (delta > 0) lots.push({ owner: 0, cents: 0, grams: delta });
    let cut = -delta;
    while (cut > 0) {
      const lot = lots[0],
        take = Math.min(lot.grams, cut);
      lot.cents = Math.round(lot.cents * (1 - take / lot.grams));
      lot.grams -= take;
      cut -= take;
      if (!lot.grams) lots.shift();
    }
    next.pantry[n] = qty;
    if (price === null) delete next.prices[n];
    else next.prices[n] = price;
  }
  next.plan = null;
  delete next.bill;
  next.checked = [];
  if (build) await generate(next);
  else {
    await save(next);
    go("Home");
  }
}
async function generate(next = structuredClone(F), swap = null) {
  const { members, pantry, prices, cap, budget, green, locks } = next;
  const fixed = { ...locks };
  if (swap) {
    for (const m of next.plan.meals) fixed[m.slot] = m.key;
    fixed[swap.slot] = swap.key;
  }
  const plan = await api("plan", {
    store: next.store || "Research",
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks: fixed,
  });
  if (swap) {
    const old = next.plan.meals.find((m) => m.slot === swap.slot);
    for (const i of keys(old.plates)) {
      const votes = next.members[i].ratings;
      votes[old.key] ??= -1;
      votes[swap.key] ??= 1;
    }
    if (locks[swap.slot]) locks[swap.slot] = swap.key;
  }
  next.plan = plan;
  next.checked = [];
  delete next.bill;
  await save(next);
  go(swap ? "Menu" : "Home");
}
// The place setting is decorative. All quantities below come from the selected week.
function plate() {
  return (
    '<div class="setting" aria-hidden="true"><div class="napkin"></div><div class="dish">' +
    map(
      Array.from({ length: 9 }),
      (_, j) =>
        '<i class="leaf" style="transform:rotate(' +
        40 * j +
        'deg) translateY(-62%)"></i>',
    ) +
    map(
      [0, 72, 144, 216, 288],
      (a) =>
        '<i class="slice" style="transform:rotate(' +
        a +
        'deg) translateY(-95%)"></i>',
    ) +
    '<i class="yolk"></i></div><i class="sprig">✳</i></div>'
  );
}
const carbon = (p) => sum(p.lines.map((l) => l.co2)),
  minutes = (p) => sum(p.meals.map((m) => R[m.key].minutes)),
  variety = (p) => new Set(p.meals.map((m) => m.key)).size;
const metric = (label, value, detail) =>
  card(
    tag(label) + '<div class="big">' + esc(value) + "</div>" + hint(detail),
    "metric",
  );
function openDay(i) {
  day = i;
  filter = -1;
  go("Menu");
}
function calendar(p, today) {
  return (
    '<div class="calendar">' +
    map(days, (d, j) => {
      const items = slots.map((t, i) =>
        p.meals.find((m) => m.slot === 3 * j + i),
      );
      return (
        '<button class="day ' +
        (j === today ? "today" : "") +
        '" data-act="' +
        (handlers.push(() => openDay(j)) - 1) +
        '"><b>' +
        d.slice(0, 3) +
        "</b>" +
        map(
          items,
          (m, i) =>
            "<span><small>" +
            slots[i] +
            "</small>" +
            esc(m ? R[m.key].title : "Out") +
            "</span>",
        ) +
        "</button>"
      );
    }) +
    "</div>"
  );
}
function home() {
  const p = F.plan,
    today = (new Date().getDay() + 6) % 7,
    meal = p?.meals.find((m) => m.slot === today * 3 + 2);
  const intro = tag(
    "Week " + (F.history.length + 1) + "  /  " + F.name + "  /  " + days[today],
  );
  if (!p)
    return card(
      plate() +
        intro +
        title("Ready for a new week?") +
        main("Plan together", () => go("Week")),
      "feature",
    );
  const bought = p.lines.filter((l) => l.packs);
  return (
    card(
      plate() +
        intro +
        title(meal ? R[meal.key].title : "Dinner out") +
        "<p>" +
        esc(
          meal
            ? "Tonight · " +
                R[meal.key].minutes +
                " min · " +
                (meal.cook === null
                  ? "Cook needed"
                  : F.members[meal.cook].name + " cooks")
            : "No shared dinner tonight.",
        ) +
        "</p>" +
        row(
          main("See today’s menu", () => openDay(today)),
          btn("Price outlook", openPrices),
          btn("Compare plans", () => go("Compare")),
          btn("Household vote", () => {
            go("Compare");
            $("fairResult").closest("section").scrollIntoView();
          }),
          btn("Cooking rota", () => {
            go("Insights");
            $("rotaPanel").scrollIntoView();
          }),
        ),
      "feature",
    ) +
    grid(
      metric(
        "Estimated shop",
        money(p.total),
        bought.length + " items · " + F.shop,
      ) +
        metric(
          "Pack savings",
          money(p.separate - p.total),
          "Compared with separate shops",
        ) +
        metric(
          "Cooking time",
          minutes(p) + " min",
          variety(p) + " different dishes",
        ) +
        metric(
          "Food footprint",
          carbon(p).toFixed(1) + " kg",
          "CO₂e for planned portions",
        ),
    ) +
    line(
      "<h2>Your week</h2>",
      btn("Edit week", () => go("Week")),
    ) +
    calendar(p, today) +
    grid(
      card(
        sub("Shopping progress") +
          progress(F.checked.length, bought.length) +
          hint(
            F.checked.length + " of " + bought.length + " products checked",
          ) +
          main("Open checklist", () => go("Shop")),
        "accent",
      ) +
        card(
          sub("Food by flatmate") +
            map(F.members, (m, i) =>
              line(
                badge(i),
                money(
                  sum(
                    p.lines.map((l) => (l.price * l.grams[i]) / I[l.name].pack),
                  ),
                ),
              ),
            ) +
            hint("Planned portions at current unit prices"),
        ) +
        card(
          sub("Already at home") +
            hint(
              keys(F.pantry)
                .filter((n) => F.pantry[n])
                .map((n) => n + " " + F.pantry[n] + " g")
                .join(" · ") || "Pantry empty",
            ) +
            btn("Market & fridge", () => go("Market")),
        ),
    )
  );
}
function progress(value, total) {
  return (
    '<progress aria-label="Share of total" max="' +
    Math.max(1, total) +
    '" value="' +
    Number(value) +
    '"></progress>'
  );
}
let alternatives = [],
  changeLimit = 3;
const goals = {
  cost: "Lower checkout",
  carbon: "Lower emissions",
  time: "Faster cooking",
};
function differences(p) {
  const before = new Map(F.plan.meals.map((m) => [m.slot, m.key]));
  return p.meals
    .filter((m) => before.get(m.slot) !== m.key)
    .map((m) =>
      line(
        tag(days[Math.floor(m.slot / 3)] + " · " + slots[m.slot % 3]) +
          hint(R[before.get(m.slot)].title),
        "→ " + esc(R[m.key].title),
      ),
    )
    .join("");
}
function packDiff(p) {
  const count = (plan, n) => plan.lines.find((l) => l.name === n)?.packs || 0;
  return (
    map(keys(I), (n) => {
      const a = count(F.plan, n),
        b = count(p, n);
      return a === b
        ? ""
        : line(esc(n) + " · " + I[n].pack + " g", a + " → " + b + " packs");
    }) || hint("Same packs as before.")
  );
}
async function explore() {
  const { members, pantry, prices, cap, budget, green, locks } = F;
  const reference = Object.fromEntries(
    F.plan.meals.map((m) => [m.slot, m.key]),
  );
  changeLimit = +val("changes");
  const results = [];
  for (const strategy of keys(goals)) {
    $("busy").textContent =
      "Comparing " + (results.length + 1) + " of 3 · " + goals[strategy];
    try {
      const candidate = await api("plan", {
        store: actualStore(),
        members,
        pantry,
        prices,
        cap,
        budget,
        green,
        locks,
        reference,
        strategy,
        max_changes: changeLimit,
      });
      results.push({ strategy, candidate });
    } catch (e) {
      results.push({ strategy, error: e.message });
    }
  }
  alternatives = results;
  render();
}
const signed = (n, fmt) =>
  Math.abs(n) < 0.00001 ? "Unchanged" : (n > 0 ? "+" : "−") + fmt(Math.abs(n));
// Market previews are ephemeral. Saving a new menu is always an explicit action.
const months =
  "January February March April May June July August September October November December".split(
    " ",
  );
let marketMonth = new Date().getMonth(),
  priority = {},
  marketLimit = 3,
  preview = null;
function seasonal(p, month) {
  let covered = 0,
    peak = 0,
    transition = 0;
  for (const line of p.lines) {
    const row = C.seasons[line.name];
    if (!row) continue;
    const grams = sum(line.grams);
    covered += grams;
    if (row[1][month] === "X") peak += grams;
    if (row[1][month] === "Y") transition += grams;
  }
  return { covered, peak, transition };
}
function pantryUse(p, n, d) {
  return Math.min(
    F.pantry[n],
    sum(
      p.meals
        .filter((m) => Math.floor(m.slot / 3) <= d)
        .map((m) => sum(Object.values(m.plates).map((x) => x.grams[n] || 0))),
    ),
  );
}
function marketPreview() {
  if (!preview) return "";
  const p = preview,
    season = p.strategy === "season",
    base = F.plan,
    before = season
      ? seasonal(base, marketMonth).peak
      : sum(keys(priority).map((n) => pantryUse(base, n, priority[n]))),
    after = p.market.grams,
    delta = after - before;
  const changes = season
    ? map(keys(C.seasons), (n) => {
        const grams = (q) =>
          sum(q.lines.find((l) => l.name === n)?.grams || []);
        const a = grams(base),
          b = grams(p);
        return a === b
          ? ""
          : line(
              esc(n) +
                hint(
                  { X: "In season", Y: "Transition", "-": "Outside calendar" }[
                    C.seasons[n][1][marketMonth]
                  ],
                ),
              a + " → " + b + " g",
            );
      })
    : map(keys(priority), (n) =>
        line(
          esc(n) +
            hint(
              "By " + days[priority[n]] + " · " + F.pantry[n] + " g in stock",
            ),
          pantryUse(base, n, priority[n]) +
            " → " +
            pantryUse(p, n, priority[n]) +
            " g",
        ),
      );
  return card(
    tag(
      "Preview · " +
        (season
          ? months[marketMonth] + " in season"
          : "Pantry use by target day"),
    ) +
      "<h2>" +
      before +
      " g → " +
      after +
      " g</h2>" +
      hint(
        p.optimal
          ? "Solver verified the best score under these limits."
          : "Time-limited result · upper bound " + p.market.upper_grams + " g.",
      ) +
      grid(
        metric(
          "Checkout",
          money(p.total),
          money(base.total - p.total) + " below the current estimate",
        ) +
          metric(
            "Changes",
            p.changed + " meals",
            variety(p) + " distinct recipes",
          ) +
          metric(
            "Cooking",
            minutes(p) + " min",
            signed(minutes(p) - minutes(base), (v) => v + " min"),
          ) +
          metric(
            "Food footprint",
            carbon(p).toFixed(2) + " kg",
            signed(carbon(p) - carbon(base), (v) => v.toFixed(2) + " kg CO₂e"),
          ),
      ) +
      (changes ? fold("Ingredient breakdown", changes) : "") +
      (delta > 0
        ? fold("Review meal changes", differences(p)) +
          fold("Review pack changes", packDiff(p)) +
          row(
            main("Use this menu", async () => {
              if (
                !confirm(
                  "Replace this week and clear shopping checks and any draft split?",
                )
              )
                return;
              const next = structuredClone(F);
              next.plan = p;
              next.checked = [];
              delete next.bill;
              await save(next);
              go("Home");
            }),
            btn("Keep current plan", () => {
              preview = null;
              render();
            }),
          )
        : sub(
            !season && before === sum(keys(priority).map((n) => F.pantry[n]))
              ? "Your current menu already uses all priority stock on time."
              : "No improvement found. Try allowing more changes or reviewing locks.",
          )),
    "marketpreview",
  );
}
async function replanMarket(strategy) {
  const { members, pantry, prices, cap, budget, green, locks } = F;
  const reference = Object.fromEntries(
    F.plan.meals.map((m) => [m.slot, m.key]),
  );
  const result = await api("plan", {
    store: actualStore(),
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks,
    reference,
    strategy,
    max_changes: marketLimit,
    month: strategy === "season" ? marketMonth + 1 : null,
    use_by: strategy === "rescue" ? priority : {},
  });
  if (
    result.market.original_cents !== F.plan.total ||
    result.total > F.plan.total
  )
    throw Error("Prices have changed. Rebuild the week before comparing.");
  preview = result;
  render();
  document.querySelector(".marketpreview").scrollIntoView({ block: "start" });
}
function market() {
  const p = F.plan,
    current = seasonal(p, marketMonth),
    stock = keys(I).filter((n) => F.pantry[n] > 0),
    free = p.meals.filter((m) => !F.locks[m.slot]).length;
  marketLimit = Math.min(marketLimit, free);
  const key = months[marketMonth];
  const bars = map(months, (m, j) => {
    const s = seasonal(p, j),
      pct = Math.round((100 * s.peak) / (s.covered || 1));
    return (
      '<button class="month ' +
      (marketMonth === j ? "chosen" : "") +
      '" aria-label="' +
      m +
      " · " +
      s.peak +
      ' grams in season" data-act="' +
      (handlers.push(() => {
        marketMonth = j;
        preview = null;
        render();
      }) -
        1) +
      '"><b>' +
      pct +
      '%</b><span><i style="height:' +
      pct +
      '%"></i></span>' +
      m.slice(0, 3) +
      "</button>"
    );
  });
  const labels = { X: "In season", Y: "Transition", "-": "Outside calendar" };
  const rows = map(keys(C.seasons), (n) => {
    const [source, months, count] = C.seasons[n],
      kind = months[marketMonth],
      grams = sum(p.lines.find((l) => l.name === n)?.grams || []);
    return line(
      "<b>" +
        esc(n) +
        "</b>" +
        hint(
          grams +
            " g planned · " +
            count +
            " source response" +
            (count === 1 ? "" : "s"),
        ),
      '<span class="pill flag' + kind + '">' + labels[kind] + "</span>",
    );
  });
  return (
    tag("Spanish produce · Pantry planning") +
    title("Market & fridge") +
    card(
      sub("Keep the shop at " + money(p.total) + " or less") +
        hint(
          "Both searches preserve locks and personal constraints. Your plan stays unchanged until you accept a preview.",
        ) +
        pick(
          "marketLimit",
          "Maximum meals to change",
          Array.from({ length: free + 1 }, (_, i) => i),
          marketLimit,
        ),
      "accent",
    ) +
    marketPreview() +
    card(
      tag("01 / Seasonal calendar") +
        "<h2>" +
        key +
        " at your table</h2>" +
        hint(
          "Choose a month to see the in-season share of the same menu, measured by edible weight across eight matched ingredients.",
        ) +
        '<div class="months">' +
        bars +
        "</div>" +
        (current.covered
          ? sub(
              current.peak +
                " g in season out of " +
                current.covered +
                " g mapped",
            ) +
            hint(
              current.transition +
                " g entering or leaving season. Unmapped ingredients are excluded.",
            )
          : hint(
              "No matched produce in this plan. Try searching for a seasonal menu.",
            )) +
        main("Find a seasonal menu", () => replanMarket("season")) +
        fold(
          "Which ingredients count?",
          rows +
            hint(
              "This search maximises in-season grams and keeps at least as much mapped produce. A single response supports avocado. Dates vary by region and harvest.",
            ),
        ) +
        '<small>Adapted from <a href="' +
        esc(C.calendar_url) +
        '" target="_blank" rel="noopener">Soy de Temporada</a> · <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>. Spanish calendar only. Origin, store availability and emissions are separate questions.</small>',
    ) +
    card(
      tag("02 / Use what you have") +
        "<h2>Fridge rescue</h2>" +
        hint(
          "Choose a target day for each priority item. The solver tries to use those grams first. These are planning preferences. Check actual food dates and condition separately.",
        ) +
        (stock.length
          ? map(stock, (n, i) =>
              line(
                esc(n) +
                  hint(
                    F.pantry[n] +
                      " g available" +
                      (priority[n] !== undefined
                        ? " · " +
                          pantryUse(p, n, priority[n]) +
                          " g already planned by then"
                        : ""),
                  ),
                pick(
                  "target" + i,
                  "Use " + n + " by",
                  ["No priority", ...days],
                  days[priority[n]] || "No priority",
                ),
              ),
            ) +
            (keys(priority).length
              ? main("Rescue pantry stock", () => replanMarket("rescue"))
              : hint(
                  "Pick at least one target day to preview a different menu.",
                ))
          : hint("Your pantry is empty. Add ingredients in Week.")) +
        btn("Manage pantry", () => go("Week")),
    )
  );
}
function bindMarket() {
  $("marketLimit").onchange = () => {
    marketLimit = +val("marketLimit");
    preview = null;
    render();
  };
  keys(I)
    .filter((n) => F.pantry[n] > 0)
    .forEach((n, i) => {
      $("target" + i).onchange = () => {
        const d = +val("target" + i) - 1;
        if (d < 0) delete priority[n];
        else priority[n] = d;
        preview = null;
        render();
      };
    });
}

// A preview is scoped to the current flat and never changes attendance on its own.
let rehearsal = null,
  absence = 0,
  shockSize = 30,
  shockCount = 2;
function absences() {
  const choices = [{ label: "Everyone as planned" }];
  for (const { slot, plates } of F.plan.meals) {
    for (const i of keys(plates)) {
      choices.push({
        label:
          F.members[i].name +
          " away · " +
          days[Math.floor(slot / 3)] +
          " " +
          slots[slot % 3],
        slot,
        i,
        empty: keys(plates).length === 1,
      });
    }
  }
  return choices;
}
async function rehearse() {
  const a = absences()[absence];
  const next = structuredClone(F);
  const reference = Object.fromEntries(
    next.plan.meals.map((m) => [m.slot, m.key]),
  );
  if (absence) {
    next.members[a.i].away.push(a.slot);
    if (a.empty) {
      if (next.locks[a.slot])
        throw Error("Unlock this meal in Menu before removing its last diner.");
      delete reference[a.slot];
      if (!keys(reference).length)
        throw Error("Keep at least one meal at home.");
    }
  }
  const { members, pantry, prices, cap, budget, green, locks } = next;
  next.plan = await api("plan", {
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks,
    reference,
    store: actualStore(),
    strategy: "robust",
    max_changes: +val("changes"),
    shock_count: shockCount,
    shock_pct: shockSize,
  });
  rehearsal = next;
  render();
  $("riskResult").scrollIntoView({ block: "start" });
}
function riskPanel() {
  const options = absences(),
    selectedAbsence = options[absence];
  let result = "";
  if (rehearsal) {
    const p = rehearsal.plan,
      r = p.risk;
    const impacts = (data) =>
      map(keys(data), (n) => line(esc(n), "+" + money(data[n]))) ||
      hint("No additional cost.");
    result =
      '<div id="riskResult">' +
      sub(selectedAbsence.label) +
      (selectedAbsence.empty
        ? hint("The empty meal is removed before counting recipe changes.")
        : "") +
      (absence
        ? line("Attendance alone", signed(r.original - F.plan.total, money))
        : "") +
      grid(
        metric(
          "Same dishes",
          money(r.original_worst),
          "Worst case · normally " + money(r.original),
        ) +
          metric(
            "Replanned",
            money(r.worst),
            "Worst case · normally " + money(p.total),
          ),
      ) +
      line("Worst-case change", signed(r.worst - r.original_worst, money)) +
      line("New checkout at listed prices", money(p.total)) +
      (F.budget === null
        ? ""
        : line(
            "Worst case vs flat budget",
            signed(r.worst - F.budget, money),
          )) +
      hint(
        p.optimal
          ? "Proven minimum worst-case checkout within your limits."
          : "Best found before timeout. Lower bound " +
              money(p.lower_bound) +
              ".",
      ) +
      fold(
        "Which prices matter most?",
        sub("Same dishes") +
          impacts(r.before) +
          sub("Replanned") +
          impacts(r.impacts),
      ) +
      (p.changed
        ? fold(
            p.changed +
              (p.changed === 1 ? " recipe change" : " recipe changes"),
            differences(p),
          )
        : hint("No recipe swaps.")) +
      fold("Shopping changes vs saved week", packDiff(p)) +
      ((absence || p.changed) && r.worst <= r.original_worst
        ? main("Apply this scenario", async () => {
            if (
              !confirm(
                "Save these meals and attendance, clear shopping checks and reset any draft split? Prices stay unchanged.",
              )
            )
              return;
            const next = structuredClone(rehearsal);
            next.checked = [];
            delete next.bill;
            await save(next);
            go("Shop");
          })
        : hint("Your saved week is unchanged.")) +
      "</div>";
  }
  return card(
    tag("Before you shop") +
      sub("What if plans change?") +
      hint(
        "Try one cancellation and a price spike. We look for the lowest worst-case bill without increasing the normal shop for the remaining diners. The dish limit above applies.",
      ) +
      pick(
        "absence",
        "Attendance",
        options.map((x) => x.label),
        selectedAbsence.label,
      ) +
      row(
        pick(
          "shockCount",
          "Products affected",
          [1, 2, 3, 5, 10, 27],
          shockCount,
        ),
        pick(
          "shockSize",
          "Maximum rise",
          ["10%", "20%", "30%", "50%", "100%"],
          shockSize + "%",
        ),
      ) +
      main("Stress-test my week", rehearse) +
      hint(
        "Any product can rise, including overrides. All packs of that product rise together. Budgets apply at normal prices. This scenario is not a forecast.",
      ) +
      fold(
        "Is the cheapest shop always the safest?",
        hint(
          "In a two-person Monday test, spending €19.99 instead of €19.94 cut the worst bill from €22.81 to €22.50. We checked 44 possible menus and every pair of 30% price rises. This example uses Research prices and one allowed swap.",
        ),
      ) +
      result,
  );
}
function bindRisk() {
  for (const id of ["absence", "shockCount", "shockSize"]) {
    $(id).onchange = () => {
      absence = +val("absence");
      shockSize = parseInt(selected("shockSize"), 10);
      shockCount = +selected("shockCount");
      rehearsal = null;
      render();
    };
  }
}

let fairPreview = null;
function tally(plan, i) {
  const dishes = plan.meals.filter((m) => Object.hasOwn(m.plates, i));
  const votes = dishes.map((m) => F.members[i].ratings[m.key]);
  return {
    total: dishes.length,
    likes: votes.filter((v) => v === 1).length,
    passes: votes.filter((v) => v === -1).length,
  };
}
async function balanceVotes() {
  const { members, pantry, prices, cap, budget, green, locks } = F;
  fairPreview = await api("plan", {
    members,
    pantry,
    prices,
    cap,
    budget,
    green,
    locks,
    store: actualStore(),
    strategy: "fair",
    max_changes: +val("changes"),
    reference: Object.fromEntries(F.plan.meals.map((m) => [m.slot, m.key])),
  });
  render();
  $("fairResult").scrollIntoView({ block: "start" });
}
function fairPanel() {
  const p = fairPreview,
    rated = F.members.filter(
      (m, i) => Object.values(m.ratings).includes(1) && tally(F.plan, i).total,
    );
  const bars = map(F.members, (m, i) => {
    const a = tally(F.plan, i),
      b = p ? tally(p, i) : a;
    const distribution = (x) =>
      '<div aria-hidden="true" style="display:flex;gap:2px;height:12px;margin:10px 0">' +
      Array.from(
        { length: x.total },
        (_, j) =>
          '<span style="flex:1;border-radius:4px;background:' +
          (j < x.likes
            ? "#22846a"
            : j < x.likes + x.passes
              ? "#bc5a2a"
              : "#deded5") +
          '"></span>',
      ).join("") +
      "</div>";
    const counts = (x) =>
      x.likes +
      " liked · " +
      x.passes +
      " passed · " +
      (x.total - x.likes - x.passes) +
      " unrated";
    return card(
      line(badge(i), a.total + (a.total === 1 ? " meal" : " meals")) +
        (a.total
          ? distribution(a) +
            hint((p ? "Before · " : "") + counts(a)) +
            (p ? distribution(b) + hint("After · " + counts(b)) : "") +
            (!Object.values(m.ratings).includes(1)
              ? "<br>" + hint("No likes yet · excluded from the minimum")
              : "")
          : hint("Away this week")) +
        btn("Rate as " + m.name, () => {
          who = i;
          quiz = 0;
          go("Tastes");
        }),
    );
  });
  return card(
    tag("Household vote") +
      sub("Who gets their favourites?") +
      hint(
        "We maximise the lowest share of liked meals among diners with likes. Each person keeps at least as many liked meals and gets no more passes. The shop cannot cost more. The swap limit above applies.",
      ) +
      '<div id="fairResult" style="scroll-margin-top:72px">' +
      grid(bars) +
      "</div>" +
      hint(
        "Votes include quiz answers and swaps. Unrated meals are neutral. Each segment is a meal at home. Green means liked, orange means passed and grey means unrated.",
      ) +
      (rated.length < 2
        ? hint(
            "Add likes for at least two diners to compare their preferences.",
          )
        : main("Balance our favourites", balanceVotes)) +
      (p
        ? line("Checkout", money(F.plan.total) + " → " + money(p.total)) +
          hint(
            p.optimal
              ? "Proven best under these limits."
              : "Time limit reached. A better balance may exist.",
          ) +
          (p.changed
            ? fold("See meal changes", differences(p)) +
              fold("Check pack changes", packDiff(p)) +
              main("Use balanced menu", async () => {
                if (
                  !confirm(
                    "Replace meals and clear shopping checks and the draft split?",
                  )
                )
                  return;
                const next = structuredClone(F);
                next.plan = p;
                next.checked = [];
                delete next.bill;
                await save(next);
                go("Menu");
              })
            : hint("No improved menu found. Check locks or allow more swaps."))
        : ""),
  );
}
function rotaPanel() {
  const p = F.plan,
    rota = p.rota;
  const minutes =
    rota?.after ||
    F.members.map((_, i) =>
      sum(p.meals.filter((m) => m.cook === i).map((m) => R[m.key].minutes)),
    );
  const peak = Math.max(...minutes),
    unfilled = p.meals.filter((m) => m.cook === null);
  const when = (m) => days[Math.floor(m.slot / 3)] + " · " + slots[m.slot % 3];
  return card(
    tag("Kitchen shifts") +
      sub("Who’s cooking?") +
      (rota
        ? line(
            "Most minutes per cook",
            Math.max(...rota.before) + " → " + peak + " min",
          ) +
          hint(
            "Balancing turns vs balancing recipe minutes. " +
              (rota.optimal
                ? "Minimum peak proven for assigned meals."
                : "Best available schedule."),
          )
        : hint("Rebuild to balance cooking minutes.")) +
      map(F.members, (m, i) => {
        const meals = p.meals.filter((x) => x.cook === i);
        return (
          line(badge(i), minutes[i] + " min") +
          progress(minutes[i], peak) +
          (meals.length
            ? fold(
                m.name +
                  " · " +
                  meals.length +
                  (meals.length === 1 ? " shift" : " shifts"),
                map(meals, (x) =>
                  line(
                    when(x) + hint(R[x.key].title),
                    R[x.key].minutes + " min",
                  ),
                ),
              )
            : hint("No shifts"))
        );
      }) +
      (unfilled.length
        ? '<div class="warn">' +
          sub("No available cook") +
          map(unfilled, (m) =>
            line(
              when(m),
              btn("Review availability", () => go("Week")),
            ),
          ) +
          "</div>"
        : hint("Every meal has a cook.")),
  );
}

function compare() {
  const base = F.plan,
    free = base.meals.filter((m) => !F.locks[m.slot]).length;
  const options = Array.from({ length: free + 1 }, (_, i) => i);
  return (
    tag("Decision lab") +
    title("What could we change?") +
    card(
      sub("Keep the meals you love.") +
        "Lock favourites in Menu. Each search keeps the same diners, exclusions, targets, pantry and budgets. It can change breakfast, lunch or dinner." +
        row(
          pick(
            "changes",
            "Maximum dishes to change",
            options,
            Math.min(changeLimit, free),
          ),
          main("Compare three plans", explore),
        ) +
        hint(
          "The search focuses on one goal at a time. Compare variety too. Your current plan stays in place until you choose.",
        ),
      "accent",
    ) +
    line(
      sub("Current week"),
      hint(
        money(base.total) +
          " · " +
          carbon(base).toFixed(2) +
          " kg CO₂e · " +
          minutes(base) +
          " min · " +
          variety(base) +
          " recipes",
      ),
    ) +
    '<div class="grid scenarios">' +
    map(alternatives, ({ strategy, candidate: p, error }) => {
      if (error) return card(sub(goals[strategy]) + hint(error));
      const delta = p.total - base.total,
        kg = carbon(p) - carbon(base),
        mins = minutes(p) - minutes(base);
      const diff = { cost: delta, carbon: kg, time: mins }[strategy];
      const bound =
        strategy === "cost"
          ? money(p.lower_bound)
          : strategy === "carbon"
            ? (p.lower_bound / 1e6).toFixed(3) + " kg CO₂e"
            : p.lower_bound + " min";
      return card(
        tag(goals[strategy]) +
          '<div class="big">' +
          (strategy === "cost"
            ? money(p.total)
            : strategy === "carbon"
              ? carbon(p).toFixed(2) + " kg"
              : mins + minutes(base) + " min") +
          "</div>" +
          hint(
            p.optimal
              ? "Proven optimum for this goal"
              : "Time limit · lower bound " + bound,
          ) +
          line("Checkout", signed(delta, money)) +
          line(
            "CO₂e",
            signed(kg, (x) => x.toFixed(2) + " kg"),
          ) +
          line(
            "Cooking",
            signed(mins, (x) => x + " min"),
          ) +
          (kg < -0.005
            ? hint(
                delta > 0
                  ? money(delta / -kg) + " extra per kg CO₂e avoided"
                  : delta < 0
                    ? money(-delta / -kg) + " saved per kg CO₂e avoided"
                    : "Lower footprint at the same cost",
              )
            : "") +
          line("Unique recipes", variety(p) + " / " + p.meals.length) +
          (p.changed
            ? fold(p.changed + " dish changes", differences(p)) +
              fold("Pack changes", packDiff(p))
            : "") +
          (diff < -0.00001
            ? main("Use this plan", async () => {
                if (
                  !confirm(
                    "Replace this week and clear shopping checks and any draft split?",
                  )
                )
                  return;
                const next = structuredClone(F);
                next.plan = p;
                next.checked = [];
                delete next.bill;
                await save(next);
                go("Home");
              })
            : hint("No improvement found within this change limit.")),
      );
    }) +
    "</div>" +
    fairPanel() +
    riskPanel() +
    sensitivity(base)
  );
}
function sensitivity(p) {
  const exposed = sum(
    p.lines
      .filter(
        (l) =>
          !F.prices[l.name] &&
          !I[l.name].url &&
          I[l.name].source.startsWith("imputed"),
      )
      .map((l) => l.cents),
  );
  return card(
    sub("How reliable is this price?") +
      line("Estimated from similar products", money(exposed)) +
      progress(exposed, p.total) +
      hint(
        "Move the slider to stress-test imputed pack prices. Observed prices and your overrides stay fixed. This is a scenario, not a forecast.",
      ) +
      '<label>Price increase · <output id="pct">20%</output><input id="shock" type="range" min="0" max="60" step="5" value="20"></label><div class="big" id="stress"></div><small id="room"></small>',
  );
}
function stress() {
  const pct = +val("shock"),
    total = sum(
      F.plan.lines.map((l) =>
        !F.prices[l.name] &&
        !I[l.name].url &&
        I[l.name].source.startsWith("imputed")
          ? Math.round((l.price * (100 + pct)) / 100) * l.packs
          : l.cents,
      ),
    );
  $("pct").textContent = pct + "%";
  $("stress").textContent = money(total);
  $("room").textContent =
    F.budget === null
      ? money(total - F.plan.total) + " extra"
      : money(Math.abs(F.budget - total)) +
        (total > F.budget ? " over budget" : " under budget");
}
function impactChart(p) {
  const sorted = [...p.lines].sort((a, b) => b.co2 - a.co2),
    total = carbon(p);
  return card(
    sub("Where the footprint comes from") +
      hint(
        "Top five ingredients by kg CO₂e consumed. Bars show their share of the entire menu.",
      ) +
      map(sorted.slice(0, 5), (l) =>
        line(
          esc(l.name) +
            progress(Math.round(l.co2 * 1000), Math.round(total * 1000)),
          l.co2.toFixed(2) + " kg",
        ),
      ) +
      btn("Try a lower footprint", () => go("Compare")),
  );
}
function downloadList(lines) {
  const contents = [
    "Flat Table · " +
      actualStore() +
      " · " +
      F.shop +
      " · " +
      money(F.plan.total),
    ...lines.map(
      (l) =>
        (F.checked.includes(l.name) ? "✓ " : "□ ") +
        I[l.name].aisle +
        " / " +
        l.name +
        " · " +
        l.packs +
        " × " +
        I[l.name].pack +
        " g · " +
        money(l.cents),
    ),
  ];
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([contents.join("\n")], { type: "text/plain;charset=utf-8" }),
  );
  a.download = "Flat-Table-shopping.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function menu() {
  return (
    title(days[day] + "’s menu") +
    row(
      btn(
        "Everyone",
        () => {
          filter = -1;
          render();
        },
        filter < 0 ? "active" : "",
      ) +
        map(F.members, (m, i) =>
          btn(
            m.name,
            () => {
              filter = i;
              render();
            },
            filter === i ? "active" : "",
          ),
        ),
    ) +
    "<p></p>" +
    '<div class="daypicker">' +
    map(days, (d, j) =>
      btn(
        d.slice(0, 3),
        () => {
          day = j;
          render();
        },
        day === j ? "active" : "",
      ),
    ) +
    "</div>" +
    map(slots, (t, j) => {
      const s = day * 3 + j,
        m = F.plan.meals.find((x) => x.slot === s);
      if (!m || (filter >= 0 && !m.plates[filter]))
        return card(tag(t) + sub("Eating out"));
      const r = R[m.key],
        locked = F.locks[s],
        diners = keys(m.plates);
      return card(
        tag(t + " · " + r.minutes + " min") +
          "<h2>" +
          esc(r.title) +
          "</h2>" +
          map(diners, badge) +
          hint(
            m.cook === null
              ? "No cook available"
              : F.members[m.cook].name + " cooks",
          ) +
          hint(
            "Batch · " +
              sum(
                Object.values(m.plates).flatMap((x) => Object.values(x.grams)),
              ) +
              " g · " +
              diners.length +
              " servings",
          ) +
          fold(
            "Recipe & portions",
            "<p>" +
              esc(r.steps) +
              "</p>" +
              hint(
                "Use ready-cooked grains, pulses, chicken, eggs and potatoes. Weights are edible grams. Check labels, traces and shared utensils.",
              ) +
              map(keys(r.parts), (n) =>
                line(
                  esc(n) +
                    " · " +
                    sum(diners.map((i) => m.plates[i].grams[n])) +
                    " g",
                  map(
                    diners,
                    (i) =>
                      '<span class="serving">' +
                      badge(i) +
                      esc(m.plates[i].grams[n]) +
                      " g</span> ",
                  ),
                ),
              ) +
              hint("Flags · " + (r.flags.join(", ") || "No listed exclusions")),
          ) +
          fold(
            "Rate this meal",
            map(diners, (i) => line(badge(i), voteButtons(i, m.key))),
          ) +
          row(
            btn(locked ? "Unlock" : "Lock dish", async () => {
              if (locked) delete F.locks[s];
              else F.locks[s] = m.key;
              await save();
              render();
            }),
          ) +
          (!locked && m.swaps.length
            ? fold(
                "Swap this dish",
                hint(
                  "Each choice rechecks the full week and clears shopping ticks.",
                ) +
                  map(m.swaps, (a) =>
                    line(
                      btn(R[a.key].title, () =>
                        generate(structuredClone(F), { slot: s, key: a.key }),
                      ),
                      hint(a.reason),
                    ),
                  ),
              )
            : ""),
      );
    }) +
    map(F.members, (m, i) =>
      m.mode === "I track" && (filter < 0 || filter === i)
        ? card(
            badge(i) +
              sub("Planned today") +
              map(C.fields, (f) => {
                let total = sum(
                  F.plan.meals
                    .filter((x) => Math.floor(x.slot / 3) === day)
                    .map((x) => x.plates[i]?.nutrients[f] || 0),
                );
                const goal = m.limits[f];
                return (
                  hint(
                    f +
                      " · " +
                      total.toFixed(1) +
                      (goal ? " / " + goal + " full day" : ""),
                  ) +
                  (goal
                    ? '<progress max="' +
                      Number(goal) +
                      '" value="' +
                      total +
                      '"></progress>'
                    : "")
                );
              }),
          )
        : "",
    ) +
    main("Take me shopping", () => go("Shop"))
  );
}
function shop() {
  const lines = F.plan.lines.filter((l) => l.packs);
  let aisle = "";
  return (
    line(
      "<h1>Shopping list</h1>",
      btn("Save offline list", () => downloadList(lines)),
    ) +
    card(
      tag(F.shop + " · " + actualStore() + " · Estimated packs") +
        '<div class="big">' +
        money(
          sum(
            lines.filter((l) => F.checked.includes(l.name)).map((l) => l.cents),
          ),
        ) +
        " / " +
        money(F.plan.total) +
        "</div>" +
        hint(
          F.checked.length +
            " / " +
            lines.length +
            " checked · Compare actual pack weights and labels.",
        ) +
        '<progress max="' +
        (lines.length || 1) +
        '" value="' +
        F.checked.length +
        '"></progress>',
      "hero",
    ) +
    compareStores(lines) +
    map(lines, (l) => {
      const n = l.name,
        item = I[n],
        on = F.checked.includes(n),
        head = aisle === item.aisle ? "" : sub(item.aisle);
      aisle = item.aisle;
      return (
        head +
        card(
          line(
            btn(
              (on ? "✓ " : "○ ") + l.packs + " × " + item.pack + " g " + n,
              async () => {
                F.checked = on
                  ? F.checked.filter((x) => x !== n)
                  : [...F.checked, n];
                await save();
                render();
              },
              on ? "active" : "",
            ),
            money(l.cents),
          ) +
            hint(
              (F.prices[n]
                ? "Your pack price"
                : item.url
                  ? actualStore() + " · " + C.price_date
                  : item.source.startsWith("imputed")
                    ? "Estimated from similar products"
                    : item.source === "ES observed"
                      ? "Spanish price observation"
                      : "International estimate") +
                " · " +
                item.label,
            ) +
            (!F.prices[n] ? offerLink(actualStore(), n) : "") +
            map(l.grams, (g, i) => (g ? badge(i) : "")) +
            fold(
              "Why this quantity?",
              hint(
                sum(l.grams) +
                  " g needed · " +
                  (F.pantry[n] || 0) +
                  " g in stock · " +
                  l.left +
                  " g left after use",
              ) +
                map(
                  F.plan.meals.filter((m) => R[m.key].parts[n]),
                  (m) =>
                    line(
                      days[Math.floor(m.slot / 3)].slice(0, 3) +
                        " · " +
                        esc(R[m.key].title),
                      sum(Object.values(m.plates).map((x) => x.grams[n])) +
                        " g",
                    ),
                ),
            ),
          "product",
        )
      );
    }) +
    main("Enter receipt", () => go("Split"))
  );
}
function transfers(b, h = null) {
  return (
    map(b.transfers, (t, j) =>
      line(
        badge(t.sender) + " → " + badge(t.to) + " " + money(t.cents),
        h === null
          ? ""
          : btn(t.paid ? "Paid ✓" : "Mark paid", async () => {
              t.paid = !t.paid;
              await save();
              render();
            }),
      ),
    ) || hint("All square.")
  );
}
function receiptEditor(p, b) {
  const purchased = p.lines.filter((l) => l.packs);
  if (!purchased.length) return "";
  return fold(
    "Check individual prices · optional",
    hint(
      "Enter the total paid for each product across all packs, including discounts. Use the same pack sizes and quantities as planned. Leave unknown amounts blank. Only the remaining balance is shared across blanks.",
    ) +
      map(purchased, (l, i) =>
        input(
          "paid" + i,
          l.name + " × " + l.packs + " · estimate " + money(l.cents),
          b?.paid_lines?.[l.name] === undefined
            ? ""
            : (b.paid_lines[l.name] / 100).toFixed(2),
          "number",
          'inputmode="decimal"',
        ),
      ) +
      '<p id="reconcile" role="status"></p>' +
      btn("Use item sum as receipt", () => {
        const paid = readLines();
        if (keys(paid).length !== purchased.length)
          throw Error("Fill every product before using the sum.");
        $("receipt").value = (sum(Object.values(paid)) / 100).toFixed(2);
        $("receipt").dispatchEvent(new Event("input", { bubbles: true }));
      }),
  );
}
function readLines() {
  const entries = {};
  F.plan.lines
    .filter((l) => l.packs)
    .forEach((l, i) => {
      const id = "paid" + i;
      if (
        !$(id).validity.valid ||
        Math.abs(Number(val(id)) * 100 - euros(id)) > 1e-6
      )
        throw Error(
          "Check " + l.name + " · enter euros with up to two decimals.",
        );
      if (val(id) !== "") entries[l.name] = euros(id);
    });
  return entries;
}
function reconcile() {
  if (!$("reconcile")) return;
  try {
    const paid = readLines(),
      balance = (euros("receipt") ?? 0) - sum(Object.values(paid)),
      unknown = F.plan.lines.filter((l) => l.packs).length - keys(paid).length;
    $("reconcile").textContent =
      balance < 0
        ? money(-balance) + " over the receipt total"
        : unknown
          ? money(balance) + " left to allocate across " + unknown + " products"
          : balance
            ? money(balance) + " still unmatched"
            : "Receipt matches all items.";
  } catch (e) {
    $("reconcile").textContent = e.message;
  }
}
function receiptReport(b) {
  if (!b.audit?.length) return "";
  const observed = b.audit
    .filter((l) => l.entered)
    .sort(
      (a, b) => Math.abs(b.paid - b.estimate) - Math.abs(a.paid - a.estimate),
    );
  const reusable = observed.filter((l) => l.unit > 0 && l.unit <= 100000);
  return (
    sub("Receipt check") +
    line(
      "Planned → paid",
      money(sum(b.audit.map((l) => l.estimate))) + " → " + money(b.receipt),
    ) +
    hint(
      observed.length +
        " / " +
        b.audit.length +
        " product totals entered. Other amounts are allocated estimates.",
    ) +
    map(observed, (l) =>
      line(
        esc(l.name) + hint(money(l.estimate) + " → " + money(l.paid)),
        signed(l.paid - l.estimate, money),
      ),
    ) +
    (reusable.length
      ? fold(
          "Remember prices for " + actualStore(),
          hint(
            "Select regular prices to reuse after closing the week. Skip promotions. Each selected price replaces the current override for that store. Edit or clear it in Week.",
          ) +
            map(reusable, (l) =>
              check(
                "reuse" + l.name,
                l.name + " · " + money(l.unit) + " / pack",
                false,
              ),
            ),
        )
      : "") +
    fold(
      "All allocated amounts",
      map(b.audit, (l) =>
        line(
          esc(l.name),
          money(l.paid) + hint(l.entered ? "Entered" : "Allocated"),
        ),
      ),
    )
  );
}
function receiptHistory() {
  const rows = F.history.flatMap((h, i) =>
    (h.audit || [])
      .filter((l) => l.entered)
      .map((l) => ({ ...l, week: i + 1, store: h.store })),
  );
  if (!rows.length) return "";
  const last = new Map(),
    repeated = [];
  for (const l of rows) {
    if (!l.pack_grams) continue;
    const k = JSON.stringify([l.store, l.name, l.pack_grams]);
    const prior = last.get(k);
    if (prior) {
      l.previous = Math.round((prior.paid * l.packs) / prior.packs);
      repeated.push(l);
    }
    last.set(k, l);
  }
  const miss = (field) =>
    money(
      Math.round(
        sum(repeated.map((l) => Math.abs(l.paid - l[field]))) / repeated.length,
      ),
    );
  const absolute = sum(rows.map((l) => Math.abs(l.paid - l.estimate))),
    paid = sum(rows.map((l) => l.paid));
  return card(
    tag("Price accuracy") +
      sub("How close were our estimates?") +
      grid(
        metric(
          "Average miss",
          money(Math.round(absolute / rows.length)),
          rows.length + " entered product totals",
        ) +
          metric(
            "Weighted error",
            paid ? ((100 * absolute) / paid).toFixed(1) + "%" : "—",
            "Absolute errors ÷ amount paid",
          ),
      ) +
      hint(
        "Closed weeks only. Blank prices and inferred allocations are excluded. Entering only surprising prices can bias the result.",
      ) +
      (repeated.length
        ? sub("Can we beat the last receipt?") +
          line("Plan · average miss", miss("estimate")) +
          line("Last paid · average miss", miss("previous")) +
          hint(
            repeated.length +
              " repeat purchases matched by store, product and pack size. Previous prices are scaled to today’s pack count.",
          )
        : hint(
            "Record a product again at the same store and pack size to compare with the last receipt.",
          )) +
      fold(
        "By week",
        map(F.history, (h, i) => {
          const observed = rows.filter((l) => l.week === i + 1);
          return observed.length
            ? line(
                "Week " + (i + 1) + " · " + esc(h.store),
                money(sum(observed.map((l) => Math.abs(l.paid - l.estimate)))) +
                  " absolute error",
              )
            : "";
        }),
      ) +
      btn("Download price evidence", () => {
        const csv = [
          "week,store,product,packs,estimated_cents,paid_cents,error_cents,pack_grams,last_receipt_prediction_cents",
          ...rows
            .filter(
              (l) =>
                Object.hasOwn(C.items, l.name) &&
                stores.includes(l.store) &&
                [l.packs, l.estimate, l.paid].every(Number.isSafeInteger),
            )
            .map((l) =>
              [
                l.week,
                l.store,
                l.name,
                l.packs,
                l.estimate,
                l.paid,
                l.paid - l.estimate,
                Number.isSafeInteger(l.pack_grams) ? l.pack_grams : "",
                Number.isSafeInteger(l.previous) ? l.previous : "",
              ].join(","),
            ),
        ].join("\r\n");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(
          new Blob([csv], { type: "text/csv;charset=utf-8" }),
        );
        link.download = "flat-table-prices.csv";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      }),
  );
}

function split() {
  const b = F.bill,
    p = F.plan;
  return (
    title("Settle up") +
    (p
      ? card(
          row(
            input("receipt", "Receipt total €", (b?.receipt ?? p.total) / 100) +
              pick(
                "payer",
                "Paid by",
                F.members.map((m) => m.name),
                F.members[b?.payer || 0].name,
              ) +
              pick(
                "split",
                "Split food used",
                ["Usage", "Equal", "Half each"],
                b?.mode,
              ),
          ) +
            hint(
              "Half each blends 50% usage and 50% equal. Unused stock stays on the buyer’s account until eaten.",
            ) +
            fold(
              "Adjust charges · must sum to zero",
              row(
                map(
                  F.members,
                  (m, i) =>
                    "<label>" +
                    esc(m.name) +
                    ' · €<input type="number" step=".01" id="adj' +
                    i +
                    '" value="' +
                    Number(b?.adjustments[i] || 0) / 100 +
                    '"></label>',
                ),
              ),
            ) +
            receiptEditor(p, b) +
            main("Calculate split", async () => {
              if (
                euros("receipt") === null ||
                !$("receipt").validity.valid ||
                Math.abs(Number(val("receipt")) * 100 - euros("receipt")) > 1e-6
              )
                throw Error("Enter a receipt total with up to two decimals.");
              const data = {
                store: actualStore(),
                receipt: euros("receipt"),
                paid_lines: readLines(),
                payer: +val("payer"),
                mode: selected("split"),
                adjustments: F.members.map((_, i) => euros("adj" + i) || 0),
                lots: F.lots,
                lines: p.lines.map(({ name, grams, cents, packs }) => ({
                  name,
                  grams,
                  cents,
                  packs,
                })),
              };
              const result = await api("settle", data);
              F.bill = {
                ...result,
                receipt: data.receipt,
                paid_lines: data.paid_lines,
                payer: data.payer,
                mode: data.mode,
                adjustments: data.adjustments,
              };
              render();
            }),
        )
      : hint("Build a week to enter a receipt.")) +
    (p && b
      ? card(
          receiptReport(b) +
            sub("Food consumed · " + money(sum(b.due))) +
            map(b.due, (v, i) => line(badge(i), money(v))) +
            fold(
              "Usage before sharing or adjustments",
              map(b.breakdown, (l) =>
                line(
                  esc(l.name),
                  map(l.shares, (v, i) => badge(i) + money(v) + " "),
                ),
              ),
            ) +
            sub("Transfers") +
            transfers(b) +
            hint(
              "Finalise after the week. This assumes all planned meals were eaten and packs purchased.",
            ) +
            main("Close week & carry stock", async () => {
              if (
                !confirm(
                  "Archive this week and replace your pantry with the remaining stock?",
                )
              )
                return;
              const next = structuredClone(F);
              next.lots = b.lots;
              next.pantry = Object.fromEntries(
                keys(b.lots).map((n) => [
                  n,
                  sum(b.lots[n].map((l) => l.grams)),
                ]),
              );
              for (const l of b.audit || []) {
                if (
                  l.entered &&
                  l.unit > 0 &&
                  l.unit <= 100000 &&
                  $("reuse" + l.name)?.checked
                )
                  next.prices[l.name] = l.unit;
              }
              next.history.push({
                audit: b.audit || [],
                store: actualStore(),
                transfers: b.transfers,
                due: b.due,
                receipt: b.receipt,
                likes: Object.values(F.votes).filter((v) => v > 0).length,
                count: keys(F.votes).length,
              });
              next.members.forEach((m) => {
                m.away = [];
                m.off = [];
              });
              next.locks = {};
              next.checked = [];
              next.votes = {};
              delete next.plan;
              delete next.bill;
              await save(next);
              go("Split");
            }),
          "hero",
        )
      : "") +
    receiptHistory() +
    sub("Past weeks") +
    map(F.history, (h, j) =>
      card(
        sub("Week " + (j + 1) + " · " + money(h.receipt)) +
          transfers(h, j) +
          hint(
            h.count
              ? h.likes + " / " + h.count + " ratings positive"
              : "No ratings",
          ),
      ),
    )
  );
}
function insights() {
  const p = F.plan;
  return (
    title("The week in numbers") +
    impactChart(p) +
    grid(
      map(
        [
          ["One checkout", money(p.total)],
          ["Separate packs", money(p.separate)],
          ["Pack savings", money(p.separate - p.total)],
          [
            "Food footprint",
            sum(p.lines.map((l) => l.co2)).toFixed(1) + " kg CO₂e",
          ],
          [
            "Pantry used",
            sum(
              p.lines.map((l) => Math.min(F.pantry[l.name] || 0, sum(l.grams))),
            ) + " g",
          ],
          ["Stock left on used lines", sum(p.lines.map((l) => l.left)) + " g"],
        ],
        ([k, v]) => card(tag(k) + '<div class="big">' + v + "</div>"),
      ),
    ) +
    card(
      sub("What changed?") +
        hint(
          "Same dishes and portions, different pack rounding. Separate shoppers draw from shared stock in profile order. Pantry use does not measure waste prevented.",
        ) +
        (p.risk
          ? line(
              "Saved stress test",
              money(p.risk.worst) +
                hint(
                  "Up to " +
                    p.risk.count +
                    " products rising " +
                    p.risk.pct +
                    "%",
                ),
            )
          : "") +
        hint(
          p.optimal
            ? "Solver proved the objective optimal."
            : "Feasible plan · global optimum not proven.",
        ) +
        map(F.history, (h, i) =>
          line(
            "Week " + (i + 1),
            h.count
              ? Math.round((h.likes / h.count) * 100) + "% liked"
              : "No ratings",
          ),
        ),
    ) +
    '<div id="rotaPanel">' +
    rotaPanel() +
    "</div>"
  );
}
function method() {
  return (
    title("How it works") +
    card(
      sub("Price outlook") +
        hint(
          "Eurostat food indices for Spain via FRED, January 1996 to November 2026. Refit a ridge model at each monthly cutoff, then test one month ahead. Prices also lets you replay annual category movements on the same packs.",
        ) +
        '<a href="/flat/outlook">Inspect the model results</a>',
    ) +
    card(
      sub("Market and fridge") +
        "The Spanish calendar adds eight fresh produce rows. Seasonal planning maximises in-season grams while preserving mapped produce weight. Fridge rescue counts only stock used by your target day. Each search keeps the original checkout ceiling, limits repeats and favours fewer changes in a tie.",
    ) +
    card(
      sub("What can change?") +
        "Compare offers three standard searches. Each keeps locked meals and limits how many shared dishes may change. It minimises checkout cents, milligrams of CO₂e or recipe minutes, with fewer changes breaking ties. For these searches only, variety and taste are shown or reflected in your original week, not rewarded in the objective.",
    ) +
    card(
      sub("Why a solver?") +
        "One binary choice per recipe and slot links all diners to the same dish. OR-Tools CP-SAT buys whole packs across the week, with pantry credits, budgets, exclusions and weekday time limits. It trades checkout cost against repeats, product count, personal taste scores and optional emissions. A feasible time-limited result may have cheaper alternatives.",
    ) +
    card(
      sub("What the numbers mean") +
        "Original recipes map to CIQUAL nutrients, Agribalyse impacts and Open Prices via the team’s food table. Matched DIA and Carrefour snapshots override research estimates for prices and pack sizes only. Unmatched sizes are assumptions. No live inventory, store-specific nutrition or label screening. Portions use a 2,000 kcal example unless changed, split 26/37/37%. This does not certify dietary adequacy. No personalised medical advice or trace screening.",
    ) +
    card(
      sub("Feedback and accountability") +
        "From four votes, kernel ridge learns a personal ranking from macronutrients. Fewer votes use ingredient similarity. A swap seeds missing votes for the diners. Explicit exclusions are checked first. No external ratings model has been trained. Entered product totals are preserved. The remaining balance is allocated proportionally and older stock is used first. See docs/FLAT.md for assumptions, tests and AI assistance.",
    ) +
    '<a href="/docs">Explore the API</a>' +
    (F ? "" : btn("Back", () => go("Welcome")))
  );
}
function render() {
  I = itemsFor(actualStore());
  handlers = [];
  const setup =
    ["Tour", "Name", "Names", "Setup", "Quiz", "Welcome"].includes(page) || !F;
  const tabs = [
    "Home",
    "Week",
    "Menu",
    "Compare",
    "Market",
    "Prices",
    "Shop",
    "Split",
    "Tastes",
    "Profiles",
    "Insights",
    "Method",
  ];
  const layout = {
    Welcome: welcome,
    Prices: pricePanel,
    Tour: guided,
    Name: nameStep,
    Names: names,
    Setup: profile,
    Quiz: tastes,
    Home: home,
    Week: week,
    Menu: menu,
    Compare: compare,
    Market: market,
    Shop: shop,
    Split: split,
    Tastes: tastes,
    Profiles: profile,
    Insights: insights,
    Method: method,
    Access: access,
  };
  const header =
    '<header><b><i class="logo" aria-hidden="true">✳</i> Flat Table</b>' +
    (setup
      ? tag("Group 6")
      : row(
          code ? btn("Sync", () => openFlat(code)) : "",
          btn(code ? "Flat key" : "Sample · Exit", () => go("Access")),
        )) +
    "</header>";
  const nav = setup
    ? ""
    : "<nav>" +
      map(tabs, (t) =>
        btn(
          t,
          t === "Prices" ? openPrices : () => go(t),
          page === t ? "active" : "",
        ),
      ) +
      "</nav>";
  const blocked =
    !F?.plan &&
    ["Menu", "Shop", "Insights", "Compare", "Market", "Prices"].includes(page);
  root.innerHTML =
    header +
    nav +
    (!setup && F.members.some((m) => m.avoid.length)
      ? '<div class="warn">Check labels, traces and cross-contact before eating. Recipe exclusions alone cannot confirm safety.</div>'
      : "") +
    (blocked
      ? card(sub("No menu yet") + main("Plan a week", () => go("Week")))
      : layout[page]());
  if ($("replay")) bindPrices();
  if ($("store")) bindStore();
  if ($("marketLimit")) bindMarket();
  if ($("shock")) {
    bindRisk();
    $("shock").oninput = stress;
    stress();
    $("changes").onchange = () => {
      rehearsal = null;
      fairPreview = null;
      changeLimit = +val("changes");
      alternatives = [];
      render();
    };
  }
  if ($("mode"))
    $("mode").onchange = () => {
      $("targets").hidden = val("mode") === "0";
      $("preset").hidden = val("mode") !== "2";
    };
  reconcile();
  if ($("receipt"))
    root.oninput = (e) => {
      if (e.target.id.startsWith("reuse")) return;
      reconcile();
      if (F.bill) {
        delete F.bill;
        const result = root.querySelector("section.hero");
        if (result) result.hidden = true;
      }
    };
  else root.oninput = null;
  const navBar = root.querySelector("nav"),
    active = navBar?.querySelector(".active");
  if (active) navBar.scrollLeft = active.offsetLeft - navBar.offsetLeft - 80;
}
run(async () => {
  C = await api("catalog");
  R = C.recipes;
  I = C.items;
  if (code) await openFlat(code);
  else render();
});
