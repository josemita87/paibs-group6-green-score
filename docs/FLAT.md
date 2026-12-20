# Flat Table | Group 6

## Run the demo

From the repository root, install both requirements-app.txt and requirements-api.txt in the same environment. Run `python -m uvicorn api.main:app` and open [Flat Table](http://127.0.0.1:8000/flat/). The existing Streamlit and API flows remain available. No key, build step or external inference service is required.

Choose **Try a sample week** for a disposable three-person household. Alex is away on Friday evening, Laia is vegetarian and Sam has explicit targets. Check the portions on one dish, swap it and check the new pack totals. Mark the shopping list, enter a different receipt, inspect the transfers and close the week. Build again to see pantry deductions. Try setting a zero checkout budget with an empty pantry. The app should refuse that request.

For a persistent flat, **Create your flat** and save the private code. Share it only within the household on the same server. Use Sync to reload another device's changes before editing. A stale write returns HTTP 409. A code is a shared bearer credential with full edit access. The browser keeps it in session storage. The server stores its digest and unencrypted household JSON in ~/.green-flat/flats.sqlite (override with FLAT_DB). Use fictional data on a trusted local server. Public deployment would require HTTPS, rate limits, revocation, retention controls, stronger state validation and individual access controls. Sign-out clears the local key only.

## Market & fridge

Try the sample, then open Market. The sample starts with 240 g of chickpeas, 200 g of spinach and 300 g of apple at zero historical cost. Click any month to see the same menu against that month's harvest calendar. Preview a different menu or set a priority day for one or more pantry ingredients. Expand the dish and pack changes before accepting. A preview never closes a week.

**Calendar attribution.** The SEASONS data block in flat/catalog.py is adapted from [Soy de Temporada, calendario.csv](https://github.com/soydetemporada/website/blob/5d2d05782342f2d6117785295095bd8c4d946bb0/data/seasons/calendario.csv), [data page](https://soydetemporada.es/data/data/), [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The excerpt is for noncommercial use. Replace it or obtain permission before commercial reuse. The eight matching fresh ingredients have English lookup keys, original Spanish identifiers, January–December flags (X in season, Y transition, dash for a blank) and the original COUNT. The all-blank banana row and processed products are excluded. The [survey limitations](https://soydetemporada.es/faq/) matter, especially for avocado with one response. This Spanish guide cannot verify local origin or store availability. Emissions continue to come from Agribalyse.

**Search design.** POST /flat/plan accepts strategy season with month 1–12, or rescue with use_by mapping pantry ingredients to inclusive day numbers from Monday 0 through Sunday 6. Both require the original recipe IDs in reference. The server recomputes whole-pack spending from those portions and imposes it as a ceiling alongside the user's constraints. Each recipe can appear at most twice or its previous count, whichever is greater. Season maximises grams flagged X and maintains at least the previous total mapped produce weight. The chart shows a proportion, so maximising grams can have a different effect from maximising the percentage. Rescue maximises the sum, over selected items, of the smaller of opening stock and planned consumption through the target day. One gram outweighs up to 21 changed dishes, with ties favouring fewer changes. Targets are soft priorities and do not enforce safe storage or remove expired stock. Grams scheduled by a deadline cannot establish prevented waste.

**Reproducible example.** Run test_december_no_extra_spend in tests/test_flat.py. Two diners have banana crunch oats, lentil pilaf and bean stew on Monday with 240 g of chickpeas already at home. In December, allowing one change selects chickpea breakfast smash. The in-season portion rises from 372 g to 554 g and the estimated shop falls from €25.59 to €20.09. This case uses assumed pack sizes and illustrative pantry stock. It gives no general savings guarantee.

## Compare alternative weeks

From Home open Compare, set a maximum number of dishes to change and run the three searches. Expand each preview to see exactly which meals and packs change. Applying a result clears shopping ticks and the draft bill after confirmation. The weekly calendar opens each day's recipes. Shop shows the checked subtotal, ingredient quantities by recipe and a downloadable text checklist. Insights ranks the largest emissions contributors.

The existing POST /flat/plan endpoint now accepts a strategy (balanced, cost, carbon or time), a reference mapping occupied slot numbers to recipe IDs and max_changes (0–21). Slot 0 is Monday breakfast. With a change limit below 21, supply all occupied slots. Recipe locks and every hard constraint still apply. The reference seeds the search. One change counts once regardless of diners. For the three comparison runs, minimise 22 times the primary quantity plus changed dishes. Since a week contains at most 21 dishes, fewer changes break ties without overriding one cent, one milligram CO₂e or one recipe minute. The lower_bound field is in those primary units. A time-limited feasible result does not prove optimality. Independent objectives can sacrifice taste or variety. Cooking time sums recipe durations, assuming one batch per dish.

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

The minimized score combines checkout cents, 10 points per purchased product, repeat penalties of 100 after the first use and a further 350 after the second, minus 100 times each diner's taste score, plus roughly 25 points per kg CO₂e per green weight unit. These are editable design choices in flat/engine.py. CP-SAT has four workers and a 2.5-second limit, so unlocked menus can vary. The response distinguishes proven optimality from a feasible incumbent. The rota assigns each meal to the least assigned available diner, with ties in profile order. It may leave an uncovered slot.

## Evidence and data limits

The team’s [food table](MEAL_PLANNER.md) supplies CIQUAL nutrients, Agribalyse emissions and Open Prices estimates. See [data terms](../DATA_LICENSE.md). The 28 original recipes map to 27 food codes. Six use Spanish observations (chickpeas, tomato, olive oil, walnuts, yogurt and tofu). Other estimates include international medians and imputed prices. Pack sizes are assumptions in edible grams. The user can override prices. No verified store feed or barcode match is claimed.

The fixed test locks banana crunch oats, lemon lentil pilaf and red bean stew for two diners on Monday with no pantry. Joint checkout is €25.59 across 11 products. Buying the same portions separately costs €42.48. The €16.89 gap comes from rounding packs once instead of twice. The estimated consumed footprint is identical at 3.064326 kg CO₂e. This one-day case exaggerates the importance of indivisible packs. It cannot establish sustained savings, avoided waste or emissions reductions. With stock, the separate baseline allocates existing grams in member order.

Taste uses binary ingredient vectors. Sum signed cosine similarities to rated dishes and divide by the square root of the number rated. Empty profiles score zero. Swaps seed missing votes for all diners and never overwrite explicit ratings. The reason is the closest positive example when available. Alternatives pass local filters, then a swap fixes every other dish and rechecks the week. The quiz and editable ratings supply signals without needing cross-household data. The weekly like fraction counts distinct person–recipe votes made in the menu. A Food.com model, embedding comparison and held-out ranking evaluation remain untested. Do not claim measured recommendation accuracy.

## Settlement and tests

The app distributes the actual receipt across estimated line prices using largest remainders. Each pantry lot retains its buyer and residual cents. Consumption draws oldest stock first and credits the original funder. New leftovers stay financed by the buyer. Billing supports proportional usage, equal shares and their 50/50 blend, followed by balanced manual adjustments. The transfer search tries opposite balances recursively, keeping the shortest result. Closing assumes every planned meal was eaten. Discarding pantry stock writes off its remaining value to the funder.

Run `python -m unittest discover -s tests -p 'test_flat.py'` and `python -m unittest discover -s tests -p 'test_api.py'`. Interactive API examples are at [/docs](http://127.0.0.1:8000/docs). For a minimal request:

```sh
curl -X POST http://127.0.0.1:8000/flat/plan -H 'Content-Type: application/json' \
  -d '{"members":[{"name":"Laia","diet":"Vegan"},{"name":"Sam","away":[14]}],"locks":{"0":"sunrise"}}'
```

## AI disclosure and next experiment

The shared-flat concept came from the team's proposal. Codex generated this extension, its recipes, objective choices, implementation, tests and documentation using the existing project data. The fixed comparison demonstrates an accounting property. It is not independent user validation. Before presenting, have the team verify ingredient mappings against actual packs, record a real receipt with consent, compare against individual shopping over multiple weeks with closing inventory valued, and ask diners to rate suggestions before and after the quiz. Keep those observations separate from generated examples.
