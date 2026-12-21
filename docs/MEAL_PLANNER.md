# Week planner: diet optimization with nutrition, cost, acceptability and uncertainty

The breakfast demo and the any-basket optimizer swap packaged products one for one.
The week planner changes the unit of decision from a product to a **week of meals**.
It answers a question the basket cannot: *what is the smallest change to the way a
person eats that meets every nutrient target and cuts the most emissions, what does
it cost, and how sure are we of the saving?*

It adds no step to `docs/PIPELINE.md` and changes none of the pinned step 2–6
artifacts. Page: **Week planner** in the app's top bar. API: `GET /foods`,
`GET /personas`, `POST /plans/optimize`.

## What is new compared with the basket optimizers

| | Basket optimizers | Week planner |
|---|---|---|
| Unit | packaged products (barcodes) | generic foods in meal slots, 7 days × 4 meals |
| Nutrition | protein, sugar and salt of the basket | energy and protein every day; 15 micronutrient minima and 3 limits on the weekly average (EFSA, WHO, ANSES) |
| Decision | swap a product for a retrieved neighbour | choose foods *and portions*; a meal can switch between composed and a complete dish |
| Acceptability | a change budget | a change budget, the deviation from usual food-group amounts, and the **adequacy floor** (fewest changes to meet every target) |
| Objectives | score or kg CO2e | kg CO2e, EF single score (16 indicators), cost, or closest to usual |
| Analyses | climate receipt | effort ladder, cost–CO2 Pareto frontier, marginal abatement cost curve, Monte Carlo uncertainty with variance attribution, burden shifting across 9 indicators |
| Data | OFF, Agribalyse block, ADEME synthesis, Open Prices (317 priced groups) | + CIQUAL 2020, Poore & Nemecek 2018, the OFF category taxonomy (992 foods with observed prices) |

## Data

All extracts are committed with a manifest (source URL, revision or retrieval date,
licence, SHA-256) and are verified in CI by `--verify` without network access.

| Source | File | Use | Licence |
|---|---|---|---|
| ADEME Agribalyse 3.1 synthesis | `data/agribalyse_synthese.csv` | 16 indicators per kg of food as eaten; data-quality rating (DQR) | Licence Ouverte 2.0 |
| ANSES-CIQUAL 2020 (Zenodo 4770202) | `data/ciqual_2020.csv` | 30 nutrients per 100 g | CC-BY 4.0 |
| Open Prices, pinned revision `ce52f76` | `data/food_prices.json` | EUR per kg per food, France and Spain medians | ODbL |
| Open Food Facts category taxonomy | `data/off_category_agribalyse.json` | links any priced product or category to an Agribalyse food | ODbL |
| Poore & Nemecek (2018), via Our World in Data | `data/poore_nemecek_ghg.csv` | second, independent footprint per commodity | CC-BY 4.0 |

`scripts/fetch_diet_data.py` downloads and reduces the sources; `scripts/build_food_table.py`
joins them into `data/foods.parquet` (1,490 foods) and `data/foods_report.json`.

**Joins.** Agribalyse and CIQUAL share the CIQUAL code: 2,447 of 2,451 Agribalyse
foods match. CIQUAL cells are parsed as published (`traces` = 0, `< x` = x/2, `-` =
missing). Missing energy is computed from the macronutrients with the EU 1169/2011
factors (620 foods). A missing micronutrient takes the median of the food's CIQUAL
sub-sub-group, then sub-group, then group; `foods_report.json` lists how many values
were imputed per nutrient (0 for protein, 2 for energy, 260–500 for most
micronutrients), and every food records which of its values are imputed.

**Variants.** 23 CIQUAL foods have several Agribalyse variants (49 rows) that share
nutrients but not impacts: tomato in season 0.63 vs off season 2.11 kg CO2e/kg, mango
0.73 vs flown from Brazil 11.6, strawberry in and off season. Each variant is its own
food, keyed by its Agribalyse code and named by its Agribalyse name, so seasonality
and air freight reach the optimizer.

**Prices.** 171,061 Open Prices rows in EUR (165,629 priced products with a recorded
quantity and 5,432 priced fresh-produce categories sold per kg) are linked to an
Agribalyse food through the most specific Open Food Facts category that carries an
Agribalyse code. The median per food covers 992 of the 1,490 foods. A cooked food
without a price takes its raw counterpart's price times a cooking yield (0.4 kg dry
pasta, rice or legumes per kg cooked; 1.33 kg raw meat per kg cooked): 13 foods.
Brewed drinks take the dry product's price times a brewing ratio. The remaining 485
take the median of their CIQUAL group and are flagged. Spanish medians exist for few
foods; the app uses them where available.

**Meal roles.** Each food gets the meal slots it can fill (breakfast base, protein,
starch, vegetables, complete dish, dessert, snack, ...) and a portion range per role,
from CIQUAL groups and keywords (`basket/foods.py:roles_of`). Raw meat, flour, spices,
alcohol and baby food have no role. Diet tags (meat, red meat, fish, egg, dairy,
honey) come from groups and whole-word keywords; bakery products are assumed to hold
dairy and egg unless declared vegan.

## The optimization model

A mixed-integer linear program, solved through OR-Tools (`basket/planner.py`): with
HiGHS when there is no change budget, with SCIP when there is one (see *Solvers* below).

**Sets.** Days *d* (7), meals *m* (breakfast, lunch, dinner, snack), slots *s* of each
meal, candidate foods *f* of the slot's role (the most-priced few per CIQUAL
sub-sub-group, plus every food of the usual week).

**Variables.** `z[d,m,s,f]` ∈ {0,1} (food chosen), `q[d,m,s,f]` ≥ 0 grams with
`lo_f·z ≤ q ≤ hi_f·z`; `w[d,m]` ∈ {0,1} for a complete dish at lunch or dinner.

**Structure.** One breakfast base; milk/yogurt or fruit at breakfast; lunch and dinner
either protein + starch + vegetables (`w = 0`) or one dish (`w = 1`, vegetables optional);
optional dessert, bread, cooking fat, drink, spread and snack.

**Nutrition** (`basket/nutrition.py`, female 2,000 kcal or male 2,500 kcal reference adult):
- every day: energy within ±10 %, protein ≥ max(0.83 g/kg, 10 % of energy);
- weekly average ≥ EFSA PRI/AI for fibre, calcium, iron, magnesium, potassium, zinc,
  vitamins A, E, C, B1, B2, B9, B12, ALA and EPA+DHA;
- weekly average ≤ 10 % of energy from saturated fat (WHO), 5 g salt (WHO), 100 g total
  sugars (ANSES 2016, stricter here because lactose is counted);
- vitamin D and iodine are reported, not constrained (sunlight and iodised salt).

**Habits and preferences.** A food at most twice a week as a main and never twice a day;
diet pattern (flexitarian: meat at most 4 meals and red meat at most 2 meals a week);
excluded foods; optional weekly budget; optional EAT-Lancet upper bounds per food group.

**Acceptability.** With a usual week *B*, the number of changes is
`|B| − Σ z[usual food of each usual slot] + Σ z[slots empty in B]` and can be capped.
The deviation is `Σ_g |Q_g − B_g| / max(B_g, 100 g)` over CIQUAL sub-groups *g*
(linearized with two non-negative variables per group), after Perignon et al. (2016).

**Objectives.** kg CO2e, EF single score, EUR, deviation, or number of changes; the
first three carry a 1 % weight on deviation so that ties go to the plan closest to
habits, and a 0.1 % weight on familiarity (fewer Open Prices observations cost more).

**Solvers.** Without a change budget HiGHS proves the optimum in about 3 s. A tight
budget (say 10 changes out of about 90 usual items) is a different problem: almost every
binary is pinned to the usual week and the hard part is choosing *which* few slots to
change while every nutrient target still holds. On those runs HiGHS often found no
feasible week within 30 s, while SCIP found one within seconds and kept improving it
(for the typical omnivore with 10 changes: no week from HiGHS in 30 s; 18.96 kg CO2e
from SCIP in 20 s, proven within 1.9 % of the best possible week). The planner
therefore sends every capped problem to SCIP and reports the proven gap when the time
limit stops it. Raising HiGHS's primal-heuristic effort did not help. Two guards remain.
SCIP occasionally stopped early with a poor week (a 22.9 % gap after 5 s in one full
evaluation run, never in isolation); such a result is solved again with another random
seed and the better week is kept. HiGHS occasionally failed to prove an uncapped cost
optimum in time (one persona out of three, not in every run); a timeout is solved again by SCIP
with three times the limit. If SCIP finds
nothing in time, a last-resort fallback drops the hard cap and charges each change in
the objective (a Lagrangian-style penalty of 0.25 to 16 times the average item's
contribution), raising the penalty until the plan fits the budget; such a plan meets
every constraint but carries no proven gap. (HiGHS's warm-start hint crashes through
OR-Tools, so an incumbent cannot be passed between solvers.)

**Size and speed.** About 9,500 variables (half binary) for a week. In the
evaluation a solve took 2 to 30 s on a laptop, except one uncapped cost problem that
needed the SCIP retry (121 s); the app stops at 20 s. The proven gap is reported with
every plan.

### Analyses built on the model

- **Adequacy floor.** Binary search on the change cap with pure feasibility problems.
  Infeasibility is usually proven in about a second; when a probe hits the time limit
  the floor is reported as an upper bound.
- **Effort ladder.** The best week for 0, 2, 4, ..., 30 changes from the floor. A step
  that times out keeps the previous step's week, which remains feasible.
- **Cost–CO2 frontier.** Epsilon-constraint: the cheapest week under a ladder of CO2
  caps between the cheapest and the lowest-CO2 week, all other constraints unchanged.
  Every point is an exactly solved plan.
- **Marginal abatement cost curve** (`basket/abatement.py`). Plan and usual week are
  compared slot by slot (a dish and a protein are the same "main"); identical
  replacements are pooled over the week. Width = kg CO2e avoided per year, height =
  EUR per kg avoided. The options add up exactly to the difference between the weeks;
  options that add CO2 are kept and are usually the price of nutritional adequacy.
- **Burden shifting.** Change of every indicator (climate, EF score, water, land,
  marine and freshwater eutrophication, acidification, particles, fossil resources).

## Uncertainty

`basket/uncertainty.py` draws each food's footprint as
`co2 × exp(σ_db · Z_commodity + σ_dqr · ε_food)`, with standard normal `Z` and `ε`.

- `σ_dqr = 0.1 × DQR` is an **assumed** mapping of Agribalyse's data-quality rating
  (DQR 1 → 95 % interval ×/÷ 1.2; median DQR 2.5 → ×/÷ 1.6). It is drawn independently
  per food.
- `σ_db` measures **database disagreement**. For each Poore & Nemecek commodity with
  like-for-like Agribalyse foods (raw products, milk, cheese, bread), the median log
  ratio Agribalyse/P&N is computed. The shift shared by all 27 commodities
  (median log ratio −0.52: Agribalyse France is about 0.6 times the P&N global mean)
  cancels in any comparison and is removed; `σ_db = max(0.1, |r_c − r̄| / √2)`.
  Largest remaining disagreements: citrus fruit, potatoes, brassicas and cheese; smallest:
  apples, bananas, other fruit and root vegetables.
  `Z_commodity` is shared by every food made from the commodity in both weeks.
- Common random numbers: the usual week and the plan use the same draws, so the
  output is the distribution of the *saving*.
- A first-order variance attribution says what drives the spread: one share per
  commodity, and one for the per-food DQR draws, each over the variance of the
  full saving. The shares sum to less than 1, since interactions are left out.

The two spreads are modelling assumptions; the result says how robust a saving is to
them, not the true error of Agribalyse.

## Results

`scripts/evaluate_planner.py` solves the three illustrative usual weeks (female reference
adult, 2,000 kcal, all prices) under three objectives and three change budgets, and
writes `output/planner/planner_results.json` and
[a full table](../output/planner/planner_results.md). The run of 2026-12-19 took 470 s
on a laptop. All 27 problems returned a week that meets every constraint: 23 proven
optimal (gap ≤ 0.5 %), 4 stopped by the time limit within a proven 0.6 to 2.1 %.

**None of the usual weeks is nutritionally adequate.** The omnivore and student weeks
miss 11 of the 15 nutrient minima each and exceed the saturated-fat and salt limits;
the Mediterranean week misses 9 minima (MAR 87 %). The adequacy floor (fewest
changes to meet every target) is 5 for the omnivore, 4 for the Mediterranean week
(both proven) and at most 7 for the student (a probe hit the time limit, so 7 is an upper
bound). Every optimized week below reaches MAR 100 %.

| Usual week | kg CO2e/week | 10 changes | 20 changes | no limit | EUR/week: usual → 10 → 20 changes |
|---|---|---|---|---|---|
| Typical omnivore | 43.5 | 18.9 (−57 %) | 11.1 (−74 %) | 7.1 | 68 → 82 → 67 |
| Mediterranean | 19.4 | 11.8 (−39 %) | 9.1 (−53 %) | 6.4 | 75 → 73 → 72 |
| Student on a budget | 29.4 | 15.0 (−49 %) | 10.3 (−65 %) | 6.9 | 55 → 68 → 73 |

(Lowest-CO2 objective.) What the runs show:

- **Most of the saving comes from a few changes.** For the omnivore, 10 changes out of
  88 usual items remove 57 % of the week's emissions; going to 113 changes adds only
  another 27 points.
- **Nutrition is paid for first.** Below the floor no plan exists, and just above it the
  budget goes to closing nutrient gaps: with 10 changes the omnivore week costs 14 EUR
  more than usual, with 20 changes it costs 1 EUR less and emits 7.8 kg less again.
- **Cost and climate conflict where emissions are already low.** The cheapest adequate
  week costs 27 to 28 EUR for every persona. For the omnivore it also cuts CO2 (43.5 →
  29.6 kg); for the Mediterranean week it raises CO2 from 19.4 to 26.0 kg (90 %
  interval of the saving −17.1 to 0.3 kg).
- **Climate and the EF single score mostly agree.** Minimizing the EF score gives weeks
  within 0.2 to 1.1 kg CO2e of the CO2 optimum and use far less water: for the omnivore
  without a limit, 6.1 m³ against 22.2 m³ for the CO2 optimum and 13.5 m³ for the usual week.
- **The savings are robust to the database spread.** For every lowest-CO2 plan, all
  Monte Carlo draws save CO2 (omnivore, 10 changes: 90 % interval 18.4 to 35.4 kg per
  week). The cost plans are the fragile ones: four of their nine intervals include zero.
- **Changing diet pattern forces many changes.** Meeting every target as a vegetarian
  takes at least 26 changes from the student week and 30 from the omnivore week, as
  a flexitarian 10 from the omnivore week. Without a change limit the vegetarian week
  emits 11.3 to 11.8 kg CO2e, more than the flexitarian 6.4 to 7.1 kg; in the omnivore's
  vegetarian week the largest contributors are eggs (15 %), fruit (15 %) and complete
  dishes (14 %).
- **The abatement curve finds win–wins.** In each lowest-CO2 plan with 10 changes, 2 to
  4 of the 9 to 11 options save both CO2 and money.

These are illustrative weeks, not survey data; the numbers show what the model does,
not what a population would save.

## What it cannot tell you

- **Category averages.** Agribalyse describes a food type in France, not a brand,
  farm or season. The planner works on generic foods for that reason; the shopping
  list shows packaged products of the catalog that Open Food Facts maps to each food.
- **Usual weeks are illustrations** written by the team. A survey such as INCA3 (France)
  or ENALIA (Spain) would give observed diets; the project does not have one.
- **Acceptability is a proxy.** The number of changes and the food-group deviation are
  the standard proxies in diet optimization (Perignon 2016), not measured on people.
  The breakfast benchmark is where this project evaluates substitution acceptability
  with reviewers, and a model of it (step 7) is in progress on another branch.
- **Prices** are medians of mostly French shops, 2024–2026; 485 foods carry a group median.
- **Nutrient targets** are population references for healthy adults, not individual advice.
- **Cooked weights.** Foods are weighed as eaten; EAT-Lancet groups are converted to raw
  or dry weight with simple factors, and complete dishes are not split into groups.

## References

- Perignon M. et al. (2016). How low can dietary greenhouse gas emissions be reduced
  without impairing nutritional adequacy, affordability and acceptability of the diet?
  *Public Health Nutrition* 19(14).
- Vieux F. et al. (2013). High nutritional quality is not associated with low greenhouse
  gas emissions in self-selected diets of French adults. *Am J Clin Nutr* 97(3).
- Poore J., Nemecek T. (2018). Reducing food's environmental impacts through producers
  and consumers. *Science* 360(6392).
- Willett W. et al. (2019). Food in the Anthropocene: the EAT–Lancet Commission. *Lancet* 393.
- EFSA (2017). Dietary Reference Values for nutrients: summary report.
- ANSES (2016). Actualisation des repères du PNNS: élaboration des références nutritionnelles.
- ADEME (2020). Agribalyse 3.0 methodology report; ANSES-CIQUAL (2020) food composition table.
