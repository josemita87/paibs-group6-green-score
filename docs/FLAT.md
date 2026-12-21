# Flat Table | Group 6

## Run the demo

From the repository root, install both requirements-app.txt and requirements-api.txt in the same environment. Run `python -m uvicorn api.main:app` and open [Flat Table](http://127.0.0.1:8000/flat/). The existing Streamlit and API flows remain available. No key, build step or external inference service is required.

Choose **Try a sample week** for a disposable three-person household. Alex is away on Friday evening, Laia is vegetarian and Sam has explicit targets. Check the portions on one dish, swap it and check the new pack totals. Mark the shopping list, enter a different receipt, inspect the transfers and close the week. Build again to see pantry deductions. Try setting a zero checkout budget with an empty pantry. The app should refuse that request.

For a persistent flat, **Create your flat** and save the private code. Share it only within the household on the same server. Use Sync to reload another device's changes before editing. A stale write returns HTTP 409. A code is a shared bearer credential with full edit access. The browser keeps it in session storage. The server stores its digest and unencrypted household JSON in ~/.green-flat/flats.sqlite (override with FLAT_DB). Use fictional data on a trusted local server. Public deployment would require HTTPS, rate limits, revocation, retention controls, stronger state validation and individual access controls. Sign-out clears the local key only.

## Spanish food price outlook

For a presentation, choose **Guided demo**. It calls the planner, fairness optimiser and settlement service on a disposable two-person Monday. Walk through pack sharing, the vote, the forecast and buyer credit. Choose **Explore this menu** to open Prices on the revised menu. Select **Highest annual replay** (February 2023 in this fixture) and allow one swap. The original annual scenario costs €24.13. Swapping the bean stew for chickpea toasts reduces this to €21.96, while the ordinary checkout falls from €19.99 to €18.18. This is a hypothetical comparison with Research prices. Applying the change keeps normal prices, resets checks and clears the draft split.

### Data and scope

Source Eurostat, Harmonised Index of Consumer Prices for Spain, via Federal Reserve Bank of St. Louis [FRED](https://fred.stlouisfed.org/data/CP0110ESM086NEST), retrieved 21 December 2026. [Eurostat reuse notice](https://ec.europa.eu/eurostat/help/copyright-notice). Our transformations, estimates and mappings have no official endorsement. [flat/outlook.py](../flat/outlook.py) stores 371 monthly observations per column from January 1996 to November 2026, index 2025 = 100, unadjusted, encoded in hundredths. The Prices page links the eight tables. Columns CP0110ESM086NEST through CP0117ESM086NEST correspond to all food, cereals, meat, fish, dairy and eggs, fats and oils, fruits and nuts, and vegetables.

All 27 products have explicit category proxies. Tofu and seeds use the broad food index. Pulses use vegetables and quinoa uses cereals. Imputed, retailer and manual pack prices all receive the corresponding percentage move. Differences in processing, product mix, retailer, locality and timing matter. The December 2026 scenario applies one modelled change to the user's listed prices, even if those already include December movements. Annual replay instead applies the observed change over the 12 months ending on the selected date. Neither mode estimates historical or future shelf prices directly.

### Evaluation

Use `python -m flat.outlook`, GET `/flat/outlook` or **Prices → Export 480 predictions**. For each category, ridge regression predicts the monthly log change in percent from calendar indicators and changes lagged 1, 2, 3 and 12 months. A fixed L2 penalty of 10 regularises all coefficients without a separate intercept. This small linear model can capture recurring seasonality and recent momentum with limited monthly data. Predictions are converted back to simple percentage changes before scoring.

For each month from December 2021 through November 2026, refit on the expanding history ending in the previous month. The snapshot may include subsequent revisions. This is a historical backtest, not a reconstruction of data releases in real time. Averaging absolute errors equally across 60 months and eight overlapping series gives the following results in percentage points.

| Method | Mean absolute error |
|---|---:|
| Ridge regression | 1.009 |
| No change | 1.380 |
| Same monthly change a year earlier | 1.580 |

The 480 predictions are correlated. The aggregate overlaps its components. Errors for fruit and nuts (2.158 pp) are much larger than for cereals (0.354 pp). Use the separate receipt evaluation for store accuracy. To update the snapshot, append complete aligned monthly rows for all series, verify the index base and mappings, then update the dates, benchmarks and fixtures together.

### Planning

POST `/flat/plan` with `strategy="outlook"`, the complete occupied-slot reference and a swap limit. Use `replay="next"` for the one-month prediction or a listed YYYY-MM for the annual replay. The solver rounds adjusted prices to cents per pack, floors them at one cent, minimises adjusted checkout and breaks ties by fewer swaps. Ordinary checkout may never exceed the original reference cost. Ordinary budgets, attendance, eligibility, nutrition, locks and repeat limits apply. Scenario cost can exceed a budget. A cheaper alternative can change preferences, time and emissions. Review before applying.

## Household vote and cooking rota

Choose **Try the fairness demo → Balance our favourites** on the welcome screen. Two fictional diners share three Monday meals at Research prices. Only Laia starts with a favourite. One breakfast swap to tomato avocado toast gives Alex a favourite too while keeping Laia’s lentil pilaf. The modelled basket falls from €25.59 to €19.99. Apply the preview, open Home and choose **Cooking rota**. The longest assignment total falls from 28 to 23 minutes for the same revised menu. These are deterministic examples, not measured outcomes.

In a regular flat, **Home → Household vote** shows each person's liked, passed and unrated servings. Set the change limit in Compare. POST /flat/plan with strategy `fair` and a complete reference to reproduce the search. Each person's liked count must stay level or rise and their pass count must stay level or fall. The search keeps checkout at or below the original total and caps repeats at two or their original count if higher. All profile limits and locks remain active.

The first objective maximises the lowest percentage of meals at home that a diner likes, rounded down to basis points. Diners without likes or meals at home do not define the minimum. The second objective maximises additional liked servings plus removed passes, then the third minimises swaps. At most 126 plates can change from pass to like and at most 21 dishes can change, so weights 253 and 22 preserve that order. We use recorded votes including swap signals. Sparse ratings, incompatible favourites and different voting habits limit interpretation. These shares do not measure satisfaction directly.

After selecting dishes, a second CP-SAT model allocates one available diner to each covered meal. It minimises the largest total of assigned recipe minutes and breaks ties by fewest changes from the previous count-based heuristic. The search retains that baseline if it finds no lower peak. Insights shows uncovered slots when everyone present is unavailable. The test checks all eight possible assignments in the demo. This measures planned preparation time only. Cleanup, skill and earlier weeks are outside the model.

## Shop in Spain

Choose DIA or Carrefour under **Week** before building a menu. **Shop** compares the same portions and pantry at both stores, rounding each ingredient up to whole packs. Switching stores here keeps meals fixed and rechecks constraints. Rebuild under Week to optimise again. Store-specific price edits override the snapshot. Settlement carries the purchased pack size through to remaining grams and credit.

The 20 December 2026 snapshot in [catalog.py](../flat/catalog.py) links 15 DIA España and 11 Carrefour España listings. Ten ingredients overlap. For example, 500 g oats cost €0.82 at DIA and €0.84 at Carrefour. Shop shows the common subset separately, excluding overrides. The full estimates include Research prices and assumed packs wherever coverage runs out. In the two-person Monday test these mixed estimates are €19.58 and €20.31 respectively. The other examples below use Research, the default for legacy flats and API calls. New flats start with DIA.

These are manually reviewed online listings. Local availability, discounts and Barcelona checkout prices may differ. Ingredient matches can differ in preparation, brand and edible yield. Generic nutrition and exclusions still apply. Verify actual labels and traces before buying. To refresh, review each linked pack, update grams, cents and date, and rerun the comparison tests.

## Taste lab

Open **Tastes → Test my recommendations** or POST a member to `/flat/recommend`. The top three unseen dishes pass individual exclusions and weekday time limits. Planning checks the entire household. Before four votes the app uses signed ingredient cosine similarity. At four votes it fits kernel ridge regression to that person's likes (+1) and passes (−1), preserving direct votes for known dishes. A Gaussian kernel on log-transformed protein, fat and carbs per 100 g allows similar compositions to share information. Regularisation limits the influence of a few ratings. This works without historical votes on the app's original recipes, though similar macros can hide very different flavours.

At six votes with both signs, each personal trial hides one like and one pass, refits and compares their predicted order with ingredient similarity. Ties count half. These pairs overlap. Swaps can seed missing votes for all diners, so review them before interpreting results. This check is exploratory.

### External evaluation

Run `python -m flat.learning` with internet access. It extracts session one valuations from 124 behavioural files in [OpenNeuro ds007267 v1.1.1](https://github.com/OpenNeuroDatasets/ds007267/tree/e44a0c6ad703a0e82e10c5c1a8dffaed854cbe28) (CC0, [Sugawara et al.](https://doi.org/10.1038/s41597-026-07323-y)), checks the digest and rejects duplicate participant–photo pairs. No images or brain data are needed.

The 5,613 ratings use 3–4 as positive. Each participant contributes their first 15 ratings for personalisation. Participants 1–15 select kernel width 0.5 and penalty 10 from 12 combinations by mean NDCG@10. Participants 16–31 contribute 2,657 remaining ratings for final evaluation. Each person has equal weight. Tied ranks use expected relevance. NDCG rewards positives near the top and precision counts the positive fraction in the first ten.

| Ranking method | NDCG@10 | Precision@10 |
|---|---:|---:|
| Expected random | 0.518 | 0.518 |
| Signed nutrient cosine | 0.508 | 0.525 |
| Photo popularity from development users | 0.771 | 0.752 |
| Personal kernel ridge | 0.736 | 0.750 |

Paired 95% bootstrap intervals for the model's NDCG difference (10,000 resamples of participants, seed 42) were [0.138, 0.292] against random, [0.086, 0.368] against cosine and [−0.147, 0.086] against popularity. Popularity uses signed development votes divided by count plus two for each photo. It scored highest, with no clear difference from the personal model. Flat Table lacks those shared item ratings. This is an internal evaluation on independent participants using photo valuations. The small test cohort and different dishes limit generalisation to cooked meals. The external cosine baseline uses nutrients because the ratings lack the app's ingredient keys.

## Market & fridge

Try the sample, then open Market. The sample starts with 240 g of chickpeas, 200 g of spinach and 300 g of apple at zero historical cost. Click any month to see the same menu against that month's harvest calendar. Preview a different menu or set a priority day for one or more pantry ingredients. Expand the dish and pack changes before accepting. A preview never closes a week.

**Calendar attribution.** The SEASONS data block in flat/catalog.py is adapted from [Soy de Temporada, calendario.csv](https://github.com/soydetemporada/website/blob/5d2d05782342f2d6117785295095bd8c4d946bb0/data/seasons/calendario.csv), [data page](https://soydetemporada.es/data/data/), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The excerpt is for noncommercial use. Replace it or obtain permission before commercial reuse. The eight matching fresh ingredients have English lookup keys, original Spanish identifiers, January–December flags (X in season, Y transition, dash for a blank) and the original COUNT. The all-blank banana row and processed products are excluded. The [survey limitations](https://soydetemporada.es/faq/) matter, especially for avocado with one response. This Spanish guide cannot verify local origin or store availability. Emissions continue to come from Agribalyse.

**Search design.** POST /flat/plan accepts strategy season with month 1–12, or rescue with use_by mapping pantry ingredients to inclusive day numbers from Monday 0 through Sunday 6. Both require the original recipe IDs in reference. The server recomputes whole-pack spending from those portions and imposes it as a ceiling alongside the user's constraints. Each recipe can appear at most twice or its previous count, whichever is greater. Season maximises grams flagged X and maintains at least the previous total mapped produce weight. The chart shows a proportion, so maximising grams can have a different effect from maximising the percentage. Rescue maximises the sum, over selected items, of the smaller of opening stock and planned consumption through the target day. One gram outweighs up to 21 changed dishes, with ties favouring fewer changes. Targets are soft priorities and do not enforce safe storage or remove expired stock. Grams scheduled by a deadline cannot establish prevented waste.

**Reproducible example.** Run test_december_no_extra_spend in tests/test_flat.py. Two diners have banana crunch oats, lentil pilaf and bean stew on Monday with 240 g of chickpeas already at home. In December, allowing one change selects chickpea breakfast smash. The in-season portion rises from 372 g to 554 g and the estimated shop falls from €25.59 to €20.09. This case uses assumed pack sizes and illustrative pantry stock. It gives no general savings guarantee.

## Compare alternative weeks

From Home open Compare, set a maximum number of dishes to change and run the three searches. Expand each preview to see exactly which meals and packs change. Applying a result clears shopping ticks and the draft bill after confirmation. The weekly calendar opens each day's recipes. Shop shows the checked subtotal, ingredient quantities by recipe and a downloadable text checklist. Insights ranks the largest emissions contributors.

The existing POST /flat/plan endpoint now accepts a strategy (balanced, cost, carbon, time, season, rescue, robust or fair), a reference mapping occupied slot numbers to recipe IDs and max_changes (0–21). Slot 0 is Monday breakfast. With a change limit below 21, supply all occupied slots. Recipe locks and every hard constraint still apply. The reference seeds the search. One change counts once regardless of diners. For the three comparison runs, minimise 22 times the primary quantity plus changed dishes. Since a week contains at most 21 dishes, fewer changes break ties without overriding one cent, one milligram CO₂e or one recipe minute. The lower_bound field is in those primary units. A time-limited feasible result does not prove optimality. Independent objectives can sacrifice taste or variety. Cooking time sums recipe durations, assuming one batch per dish.

### Stress-test my week

In **Compare**, choose a dish-change limit, optionally remove one diner from a meal, then choose the number of products and percentage rise. Run the stress test before buying. The preview separates the attendance effect on ordinary checkout from the effect of replacing dishes under the same revised attendance. A cancelled solo meal disappears before counting swaps and requires unlocking first. Applying changes attendance, meals, quantities and the cooking rota. Existing shopping checks and a draft split reset. Simulated prices never go on the receipt.

The existing sensitivity slider changes only imputed prices on a fixed menu. The new search considers any set of up to k purchased products, including retailer prices and overrides. Each affected pack costs up to the specified percentage more, rounded half up to cents. If a product requires three packs, all three rise together. An adversary chooses the largest combined increases **after** the menu is chosen.

For product i let d_i equal packs bought times the per-pack increase in cents. The sum of the k largest increases equals the minimum over nonnegative t of `k*t + sum(max(0, d_i - t))`. At the kth largest increase, each larger value contributes its excess over t and ties supply the remaining terms. CP-SAT uses one threshold and one excess variable per product. It minimises ordinary checkout plus this surcharge, breaking ties by fewer dish changes. The response independently sorts actual increases to report the worst basket even on a timeout.

Ordinary checkout cannot exceed the price of retaining the revised menu. The solver caps each recipe at two occurrences or its existing frequency if higher. Personal limits and the flat budget apply at ordinary prices. The stressed total can exceed the budget, which the preview shows. This is a bounded scenario with no probability attached. It cannot cover stockouts, larger increases or unexpected pack changes.

Reproduce with POST `/flat/plan` using `strategy="robust"`, a complete occupied-slot `reference`, `shock_count=2`, `shock_pct=30` and `max_changes=1`. The two-diner Research example below has a €19.94 cheapest basket with a €22.81 worst case. The robust basket costs €19.99 and peaks at €22.50. Five extra cents at listed prices reduce the modelled ceiling by 31 cents. The independent enumeration test tries every pair of purchased products for each menu and compares the optimal worst cost and change count. This small example isolates the trade-off and gives no guarantee of actual savings.

### A check independent of the solver

The test test_decisions_against_exhaustive_search enumerates 44 menus with zero or one change to the two-person Monday below. It independently recomputes portions, pack rounding and the three objectives. Each CP-SAT optimum and tie-break matched enumeration. These are outputs for the committed food table, not a household survey.

| Search | Estimated checkout | kg CO₂e consumed | Recipe minutes |
| --- | ---: | ---: | ---: |
| Fixed Monday | €25.59 | 3.064 | 43 |
| Minimum checkout | €19.94 | 3.226 | 45 |
| Minimum emissions | €26.49 | 2.165 | 33 |

Replacing the oats with banana rice pudding reduces checkout by €5.65 but adds 0.162 kg CO₂e. Replacing the stew with apple walnut lentil salad instead saves 10 minutes and 0.899 kg CO₂e for €0.90 extra. Other recipes may tie on time. Compare also stress-tests a 0–60% increase in imputed pack prices, holding purchases fixed and rounding each pack price to cents. It does not estimate price probabilities or re-optimise the menu.

## Why this problem needs a solver

Two people can like different meals and still use the same bag of rice. Ranking recipes independently cannot measure that saving. For each occupied slot the solver chooses one recipe compatible with everyone present. For each ingredient, a single pack count covers all selected portions after subtracting pantry stock. The inequalities enforce the smallest non-negative number of packs even if the solver stops early. Separate limits apply to checkout cost, number of products purchased and each person's estimated food use at current unit prices. A receipt change can move actual costs outside those planning limits.

Portions scale a recipe's ingredient ratios to each individual's energy allocation. The base example uses 2,000 kcal split 26%, 37%, 37%. The scale must be within 0.45–1.85 and ingredients round to edible grams. Intake constraints use thousandths of a unit. Daily minimum protein and fibre, maximum total sugar and salt, energy within 2% and carbohydrate and fat within 10% apply when entered. Eating out removes that slot's fraction from the targets. These are demo assumptions. The default does not establish micronutrient adequacy. Specific needs accepts personal limits without prescribing clinical targets. The original [week planner](MEAL_PLANNER.md) covers more nutrients.

Recipe exclusions cover the 14 selectable allergen categories using manually declared ingredient flags. Packaged ingredients, derivatives, traces and shared kitchens require independent label and cross-contact checks. There is no pork in the catalog. The halal filter excludes meat and cannot verify certification. The example recipes use ready-cooked and drained foods. Review freshness before carrying food forward.

The minimized score combines checkout cents, 10 points per purchased product, repeat penalties of 100 after the first use and a further 350 after the second, minus 100 times each diner's taste score, plus roughly 25 points per kg CO₂e per green weight unit. These are editable design choices in flat/engine.py. CP-SAT runs one worker under a deterministic search budget of 3.0 units, about two to three seconds, so the same request always gives the same menu. A wall-clock limit would cut the search wherever the load of the moment left it, and the same request would then give a different menu each time. The response distinguishes proven optimality from a feasible incumbent: most unlocked weeks are incumbents, and a larger budget can return a cheaper one. The cooking rota has its own budget of 0.4 units and its own optimality flag.

## Evidence and data limits

The team’s [food table](MEAL_PLANNER.md) supplies CIQUAL nutrients, Agribalyse emissions and Open Prices estimates. See [data terms](../DATA_LICENSE.md). The 28 original recipes map to 27 food codes. Six use Spanish observations (chickpeas, tomato, olive oil, walnuts, yogurt and tofu). Other estimates include international medians and imputed prices. Research pack sizes are assumptions in edible grams. The user can override prices. No verified store feed or barcode match is claimed.

The fixed test locks banana crunch oats, lemon lentil pilaf and red bean stew for two diners on Monday with no pantry. Joint checkout is €25.59 across 11 products. Buying the same portions separately costs €42.48. The €16.89 gap comes from rounding packs once instead of twice. The estimated consumed footprint is identical at 3.064326 kg CO₂e. This one-day case exaggerates the importance of indivisible packs. It cannot establish sustained savings, avoided waste or emissions reductions. With stock, the separate baseline allocates existing grams in member order.

## Settlement and tests

In **Split → Check individual prices**, enter the net total for each purchased product across all packs. Include discounts, use zero for free products and leave unknown amounts blank. Match the planned pack counts and sizes first. If every line is entered, use the sum button or enter an identical total. With a partial receipt, always update the total at the top. Unrelated purchases must be excluded.

POST /flat/settle accepts optional `paid_lines` keyed by ingredient with nonnegative integer cents. Entered amounts are fixed. The remaining receipt is allocated only to unknown lines in proportion to estimates using largest remainders. Excess amounts, unmatched full receipts and entries for unpurchased products fail validation. A €5.01 receipt with oats fixed at €1.01 leaves €4 for unknown lines weighted 1 to 2, yielding €1.33 and €2.67. With no entries the original proportional split applies.

Before closing, choose which prices to remember for this store. The next plan uses the selected paid total divided by packs, rounded half up to whole cents. Zero prices and prices exceeding the override limit are excluded. Avoid saving temporary promotions. These overrides can be cleared in Week. Closing archives the original line estimates separately.

**Price accuracy** in Split includes only explicitly entered product totals from closed weeks. Average miss is mean absolute error per product line. Weighted absolute percentage error divides total absolute error by total paid and is undefined when all paid totals are zero. The repeat-purchase comparison uses only identical store, ingredient and pack grams, predicting each line from the most recent earlier matching receipt scaled to the current pack count. For example, two packs for €1.81 predict €2.72 for three. This evaluates the plan as used, including overrides. It cannot isolate the effect of overrides. Matching ingredients may cover different brands.

**Download price evidence** exports entered rows, pack sizes, week numbers and signed errors (paid minus planned) in cents, without member names or flat codes. For a prospective test, record every line for several consecutive weeks with consent, keep demo records separate and compare both average misses on the same repeat rows. Selective price entry can bias results. No real household outcomes are claimed.

 Each pantry lot retains its buyer and residual cents. Consumption draws oldest stock first and credits the original funder. New leftovers stay financed by the buyer. Billing supports proportional usage, equal shares and their 50/50 blend, followed by balanced manual adjustments. The transfer search tries opposite balances recursively, keeping the shortest result. Closing assumes every planned meal was eaten. Discarding pantry stock writes off its remaining value to the funder.

Run `python -m unittest discover -s tests -p 'test_flat.py'` and `python -m unittest discover -s tests -p 'test_api.py'`. Interactive API examples are at [/docs](http://127.0.0.1:8000/docs). For a minimal request:

```sh
curl -X POST http://127.0.0.1:8000/flat/plan -H 'Content-Type: application/json' \
  -d '{"members":[{"name":"Laia","diet":"Vegan"},{"name":"Sam","away":[14]}],"locks":{"0":"sunrise"}}'
```

## AI disclosure and next experiment

The shared-flat concept came from the team's proposal. Codex generated this extension, its recipes, objective choices, implementation, tests and documentation using the existing project data. The fixed comparison demonstrates an accounting property. It is not independent user validation. Before presenting, have the team verify ingredient mappings against actual packs, record a real receipt with consent, compare against individual shopping over multiple weeks with closing inventory valued, and ask diners to rate suggestions before and after the quiz. Keep those observations separate from generated examples.
