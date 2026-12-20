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
function welcome() {
  return (
    card(
      '<div class="art">🥗</div>' +
        tag("Group 6 · Barcelona") +
        title("One kitchen. One weekly shop.") +
        "<p>Share a menu, buy whole packs and settle the bill down to the cent.</p>" +
        row(
          main("Create your flat", () => {
            F = fresh();
            go("Name");
          }) +
            btn("Try a sample week", async () => {
              F = fresh();
              F.name = "Casa Gràcia";
              F.members = [person("Laia"), person("Alex"), person("Sam")];
              F.members[0].diet = "Vegetarian";
              F.members[1].away = [14];
              F.members[2].mode = "I track";
              F.members[2].limits = { kcal: 2300, protein: 55 };
              F.members[0].ratings = { pulse: 1 };
              await generate();
            }),
        ),
      "hero",
    ) +
    card(
      sub("Open your flat") +
        input("key", "Private flat code", "", "password") +
        main("Open flat", () => openFlat(val("key"))) +
        hint(
          "Anyone with the code can see and edit all profiles. Use fictional data for the demo.",
        ),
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
            "Add free stock in edible grams. A lower amount discards oldest stock at its owner's expense. Check freshness first. Blank prices use the research table.",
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
function home() {
  const p = F.plan,
    today = (new Date().getDay() + 6) % 7,
    meal = p?.meals.find((m) => m.slot === today * 3 + 2);
  return (
    card(
      '<div class="art">🍅</div>' +
        tag("Week " + (F.history.length + 1) + " · Shop on " + F.shop) +
        title(F.name) +
        (p
          ? "<p>" +
            p.meals.length +
            " meals · " +
            p.lines.filter((l) => l.packs).length +
            " products · " +
            money(p.total) +
            " estimated</p>" +
            main("View meal plan", () => {
              day = today;
              go("Menu");
            })
          : main("Plan together", () => go("Week"))),
      "hero",
    ) +
    (p
      ? grid(
          card(
            tag("Tonight") +
              sub(meal ? R[meal.key].title : "Dinner out") +
              btn("See today", () => {
                day = today;
                go("Menu");
              }),
          ) +
            card(
              tag("At the shop") +
                sub(F.checked.length + " items checked") +
                main("Open checklist", () => go("Shop")),
              "accent",
            ) +
            card(
              tag("Pack comparison") +
                sub(money(p.separate - p.total) + " less together") +
                btn("View insights", () => go("Insights")),
            ),
        )
      : "") +
    grid(
      map(F.members, (m, i) =>
        card(
          badge(i) +
            (p
              ? '<div class="big">' +
                money(
                  sum(
                    p.lines.map((l) => (l.price * l.grams[i]) / I[l.name].pack),
                  ),
                ) +
                "</div>" +
                hint("Food used at estimated prices")
              : "") +
            hint(
              m.away.length
                ? m.away
                    .map(
                      (s) =>
                        days[Math.floor(s / 3)].slice(0, 3) +
                        " " +
                        slots[s % 3],
                    )
                    .join(", ") + " away"
                : "Home for all meals",
            ),
        ),
      ),
    ) +
    card(
      sub("Already at home") +
        hint(
          keys(F.pantry)
            .filter((n) => F.pantry[n])
            .map((n) => n + " " + F.pantry[n] + " g")
            .join(" · ") || "Pantry empty",
        ) +
        btn("Edit week & pantry", () => go("Week")),
    )
  );
}
function menu() {
  return (
    title("At the table") +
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
    row(
      map(days, (d, j) =>
        btn(
          d.slice(0, 3),
          () => {
            day = j;
            render();
          },
          day === j ? "active" : "",
        ),
      ),
    ) +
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
                  esc(n),
                  map(
                    diners,
                    (i) => badge(i) + esc(m.plates[i].grams[n]) + " g ",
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
    title("Shopping list") +
    card(
      tag(F.shop + " · Estimated packs") +
        '<div class="big">' +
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
              (F.prices[n] ? "Your pack price" : item.source) +
                " · " +
                item.label,
            ) +
            map(l.grams, (g, i) => (g ? badge(i) : "")),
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
            main("Calculate split", async () => {
              const data = {
                receipt: euros("receipt"),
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
              next.history.push({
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
    card(
      sub("Cooking rota") +
        map(F.members, (_, i) =>
          line(
            badge(i),
            F.plan.meals.filter((m) => m.cook === i).length + " meals",
          ),
        ),
    )
  );
}
function method() {
  return (
    title("How it works") +
    card(
      sub("Why a solver?") +
        "One binary choice per recipe and slot links all diners to the same dish. OR-Tools CP-SAT buys whole packs across the week, with pantry credits, budgets, exclusions and weekday time limits. It trades checkout cost against repeats, product count, ingredient similarity and optional emissions. A feasible time-limited result may have cheaper alternatives.",
    ) +
    card(
      sub("What the numbers mean") +
        "Original recipes map to CIQUAL nutrients, Agribalyse impacts and Open Prices via the team’s food table. Spanish observations take priority over other prices and imputations. Pack sizes are assumptions. No live store feed. Portions use a 2,000 kcal example unless changed, split 26/37/37%. This does not certify dietary adequacy. No personalised medical advice or trace screening.",
    ) +
    card(
      sub("Feedback and accountability") +
        "Ratings add or subtract ingredient cosine similarity. A swap seeds missing votes for the diners. Explicit exclusions are checked first. No external ratings model has been trained. The receipt is allocated proportionally and older stock is used first. See docs/FLAT.md for assumptions, tests and AI assistance.",
    ) +
    '<a href="/docs">Explore the API</a>' +
    (F ? "" : btn("Back", () => go("Welcome")))
  );
}
function render() {
  handlers = [];
  const setup =
    ["Name", "Names", "Setup", "Quiz", "Welcome"].includes(page) || !F;
  const tabs = [
    "Home",
    "Week",
    "Menu",
    "Shop",
    "Split",
    "Tastes",
    "Profiles",
    "Insights",
    "Method",
  ];
  const layout = {
    Welcome: welcome,
    Name: nameStep,
    Names: names,
    Setup: profile,
    Quiz: tastes,
    Home: home,
    Week: week,
    Menu: menu,
    Shop: shop,
    Split: split,
    Tastes: tastes,
    Profiles: profile,
    Insights: insights,
    Method: method,
    Access: access,
  };
  const header =
    "<header><b>🌱 Flat Table</b>" +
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
      map(tabs, (t) => btn(t, () => go(t), page === t ? "active" : "")) +
      "</nav>";
  const blocked = !F?.plan && ["Menu", "Shop", "Insights"].includes(page);
  root.innerHTML =
    header +
    nav +
    (!setup && F.members.some((m) => m.avoid.length)
      ? '<div class="warn">Check labels, traces and cross-contact before eating. Recipe exclusions alone cannot confirm safety.</div>'
      : "") +
    (blocked
      ? card(sub("No menu yet") + main("Plan a week", () => go("Week")))
      : layout[page]());
  if ($("mode"))
    $("mode").onchange = () => {
      $("targets").hidden = val("mode") === "0";
      $("preset").hidden = val("mode") !== "2";
    };
  if ($("receipt"))
    root.oninput = () => {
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
