# Project status

Last updated: 2026-12-21

This is the shared handoff for contributors and AI assistants. Read
[AGENTS.md](AGENTS.md) before editing and update this file in every commit.
The numbered roadmap is [docs/PIPELINE.md](docs/PIPELINE.md). Git is the authoritative
version history; this file explains what is ready and what to do next.

## Current focus

[Flat Table](docs/FLAT.md) now extends the week planner data to a recipe-based
shared household, available at /flat/ in FastAPI. Compare explores the cost,
carbon and cooking time of changing a limited number of meals. Market adds seasonal planning and pantry priorities. Compare now handles a cancelled plate and bounded price spikes. Shop compares Spanish packs and Tastes tests personal rankings. Household vote protects individual preferences and the rota balances cooking minutes. Split now reconciles product receipts and tracks forecast errors. Prices replays Spanish food indices and a guided demo uses the live solver. These extensions are outside steps 1–13.

Steps 1–3 are implemented. Step 4 has a reproducible calibration pilot of 36 pairs
with model-drafted labels; a human review agreeing with them is reported but no
reviewer export is in the repository. Step 4 also has two pair sets sampled
inside the frozen partitions: 300 pairs (`pairs-v1`) and 364 pairs around 96
anchor products (`anchored-pairs-v1`). The 300 pairs have model-drafted labels
that one person reports having checked; they are not independent human labels
and allow one triplet. The 364 anchored pairs have provisional model-drafted
labels that no person has reviewed; they would allow 264 triplets.
Step 5 has frozen product partitions (`partitions-v1`); no triplet exists yet.
Step 6 has the three planned baselines ranked over those pairs (`baselines-v2`):
rules, TF-IDF and a frozen pretrained encoder. None was trained here and none is
evaluated against a human label. The expo now has a restricted three-slot retrieval, selection and comparison UI.
The shop can now pass an eligible breakfast basket into the demo, including its portions, locks and nutrient limits. A general optimizer for baskets from 26 aisles, with a climate receipt and an HTTP API, now exists outside the breakfast pipeline (see `docs/GENERAL.md`); its retrieval is not evaluated against any label. The fine-tuned substitution model is pending (a triplet-loss run is on the unmerged branch `feature/finetuned-encoder`). A **week planner** now extends the project from one basket to a week of meals (see `docs/MEAL_PLANNER.md`): 1,490 generic foods joining Agribalyse, CIQUAL 2020 and Open Prices, an exact MILP that meets EFSA nutrient targets under a change budget, and analyses of effort, cost, abatement, uncertainty and burden shifting. It sits outside the numbered pipeline and changes none of its artifacts.

Earlier conversation called raw acquisition “step 1.” In the canonical pipeline
it is **step 2**. Use the document's 1–13 numbering from now on; do not rename steps.

## Roadmap

| Step | Deliverable | Status | Evidence or remaining work |
|---|---|---|---|
| 1 | User input | Done — minimal flow | `basket/` Pydantic models and catalog lookup, `app/streamlit_app.py`, `tests/test_basket.py`. Preferences and nutritional constraints are declared fields only (`declared_not_checked`); enforcement belongs to steps 9–10. |
| 2 | Acquire and version the product catalog | Done — raw sample + family expansion | `scripts/fetch_data.py --catalog` (base snapshot) and `scripts/expand_catalog.py` (1,678 candidate rows of the three families from the same revision), each with a manifest and audit/tests. |
| 3 | Build a comparable, usable catalog | Done — rebuilt with expansion | `basket/comparable.py`, `scripts/build_catalog.py`, `data/catalog.parquet` + report + manifest, `tests/test_comparable.py`. 1,684 eligible products in 1,556 groups across three families; CI verifies the committed outputs against a rebuild. |
| 4 | Create the substitution dataset | In progress — model-drafted labels on both pair sets, independent human labels pending | 36 calibration pairs, guidelines, Label Studio form and `scripts/review_agreement.py` to validate two exports and report agreement. Model-drafted labels for the 36 pairs are in `data/pilot_review_model.json`; a human review agreeing with them is reported but no reviewer export is in the repository. `scripts/build_pairs.py` and `data/pairs.json` add 300 unlabeled pairs inside the train, validation and test partitions, in three sampling strategies, verified in CI. `data/pairs_review_model.json` holds a model's draft label for each of the 300 pairs and `data/pairs_review_record.json` the reported review by one person. `scripts/build_anchored_pairs.py` and `data/anchored_pairs.json` add 364 unlabeled pairs around 96 anchors so that labels can form triplets; `data/anchored_review_model.json` holds a provisional model draft of their labels, not reviewed by a person. No pair has labels from two independent people. |
| 5 | Split the data before training | In progress — product partitions frozen | `scripts/freeze_partitions.py`, `data/partitions.json` (`partitions-v1`), `tests/test_partitions.py`: 72 calibration, 936 train, 200 validation and 200 test units from 1,556 eligible groups. The alias links behind the units are unreviewed. Within-partition pairs exist in `data/pairs.json`; triplets need step-4 labels. |
| 6 | Establish the baselines | In progress — three baselines ranked, evaluation needs labels | `basket/baselines.py`, `scripts/run_baselines.py`, `data/baseline_report.json` (`baselines-v2`), `tests/test_baselines.py`: `category_rules`, `tfidf_char`, `frozen_encoder` and a seeded `random_control` rank the recorded candidate of all 336 pairs inside its family and partition pool. `scripts/encode_frozen.py`, `basket/embeddings.py`, `data/frozen_embeddings.npy` + manifest and `tests/test_frozen_encoder.py` hold the frozen encoder. Without labels these are rank statistics against the sampling strategy, not accuracy. |
| 7 | Fine-tune the substitution encoder | Not started | Training and comparison with frozen embeddings. |
| 8 | Encode and index the catalog | Partial — expo | Exact frozen-cosine search across eligible training representatives. |
| 9 | Filter and accept candidates | Partial — expo | Format, family, basis, version and strict score improvement; dietary suitability pending. |
| 10 | Optimize the complete basket | Partial — expo | Three slots, exhaustive shortlist search, change limit, locks and nutrient bounds. |
| 11 | Present the recommendation | Partial — expo | Interactive before/after comparison, source flags and infeasible outcome. |
| 12 | Evaluate model and optimizer | Partial — expo | 30 held-out requests; two methods, independent reviewer scores pending. |
| 13 | Reproducibility and delivery | Partial — ongoing | Snapshot manifests and data CI exist; model artifacts and final delivery remain pending. |

Follow the steps in order, skipping completed work. Reproducibility applies to
every step, even though final delivery is step 13. Product grouping must happen
before annotation pairs are built; do not postpone leakage prevention until step 5.
Order exception (2026-11-27): the product partitions of step 5 were frozen while
step 4 is still in progress, because every further annotation pair must be built
inside one partition and the remaining step-4 work depends on human reviewers.
Record any other dependency-driven change of order here before proceeding.

Order exception (2026-12-01): the expo requires a usable demonstration while independent labels are pending. Steps 8–12 use the frozen baseline and restricted search. Step 7 remains open.

## Available evidence and limitations

- Pinned OFF revision: `89cfb571db20b1f1b246f27cab71837fc96225b1`.
- 12,288 raw products; 10,751 have nutrient records.
- 9,349 have nonnegative numeric source values for protein, sugars and salt under
  the source `100g` key; 3,291 also have a numeric exported environmental score.
- These counts are coverage, not validated compatibility or nutritional eligibility.
  Units, mass/volume basis, prepared values and environmental score context still
  need normalization. Prices and stock are absent.
- Raw `product_quantity_unit` is only ever `g` (3,653) or `ml` (658); 7,977 products
  record none. The input flow therefore accepts `g`, `kg`, `ml`, `l` only, rejects a
  unit that conflicts with a recorded basis and marks items `unverified` when the
  source records no unit. Counts, pieces and ounces in the free-text `quantity`
  field are not parsed.
- A `Basket` records inputs only: it carries no nutrient values, no eligibility
  judgement and no recommendation. Availability flags on `ProductRef` report
  whether a raw value exists, not whether it is comparable. The step-1 app and
  `basket/catalog.py` still read the raw snapshot, not `catalog.parquet`.
- Comparable catalog (`data/catalog.parquet`, 13,966 rows = 12,288 base + 1,678
  expansion, same revision): 1,684 eligible products in 1,556 distinct groups.
  Per family (products / distinct groups): yogurts 853 / 782 (847 `g`, 6 `ml`),
  breakfast cereals 479 / 430 (all `g`), plant-based milk alternatives 352 / 344
  (342 `ml`, 10 `g`). Before the expansion: 93 / 92, 29 / 29, 20 / 20. Agribalyse
  versions among eligible: 3.2 for 1,672, 3.1.1 for 12. Score context is `fr`
  (equals the exported score; `world` differs for 1,203 of 5,717 known scores);
  the source flags `missing_key_data` for 3,130 known scores. These are index
  comparisons, not emissions.
- Exclusions among the 1,678 expansion rows: missing ingredients 119, missing salt
  36, sugars 35, proteins 30, missing name 2. Remaining exclusions in the base
  snapshot are unchanged (no recorded g/ml unit 7,977; no known score 8,249).
- Diversity limits: eligible products are 1,304 French-language, 139 English,
  77 Spanish, 74 German, 54 Italian. Yogurts are dominated by Yoplait/Danone/
  Nestlé ranges, cereals by Kellogg's, plant-based milks by Alpro/Bjorg/Lima.
  Eligibility does not establish substitution compatibility; that is what step 4
  annotates.
- Alias proposal (`data/alias_report.json`, not reviewed): 81 clusters join 219 of
  the 1,556 eligible groups, leaving 1,418 split units (yogurts 673, breakfast
  cereals 411, plant-based milk alternatives 334). Sixty clusters hold two groups;
  the largest hold 14 (Nestlé Greek and vanilla yogurts) and 13 (Yoplait Yop
  drinks). Five of the 72 calibration groups have one alias each outside the
  reservation (alias group IDs 11965, 12838, 12849, 13250, 13320).
- Partitions (`data/partitions.json`): units / groups / products are 72 / 77 / 78
  calibration, 936 / 1,045 / 1,131 train, 200 / 219 / 239 validation and
  200 / 215 / 236 test. Test units per family: yogurts 96, breakfast cereals 58,
  plant-based milk alternatives 46. Of 542 same-brand group pairs with a name-token
  Jaccard of at least 0.6 that no alias link joins, 107 sit across train and test,
  116 across train and validation and 22 across validation and test.
- Annotation pairs (`data/pairs.json`, `pairs-v1`, unlabeled): 300 pairs, 60 per
  family in train and 20 per family in validation and test. By strategy: 108
  `lookalike`, 96 `brand_variant` and 96 `family_random`. Every quota was filled;
  the file reports any shortfall. Both sides of a pair are eligible groups of one
  family in one partition and in different split units. No calibration group is
  used. The sampled pools hold 540, 283 and 222 train groups and about 50 to 110
  groups per family in validation and test.
- Label draft for `pairs-v1` (`data/pairs_review_model.json`, drafted by OpenAI
  Codex, checked by Joan as reported on 2026-11-28 with no label changed): 218
  acceptable, 64 ambiguous, 18 unacceptable. Train 131 / 32 / 17, validation
  39 / 21 / 0, test 48 / 11 / 1. By family: cereals 86 / 10 / 4, plant-based
  milks 58 / 37 / 5, yogurts 74 / 17 / 9. By strategy: `lookalike` 79 / 29 / 0,
  `brand_variant` 69 / 18 / 9, `family_random` 70 / 17 / 9. One original has both
  an acceptable and an unacceptable candidate, so one triplet exists, in train.
  Ten reasons flag a possible duplicate.
- The draft against the format evidence of `basket/formats.py`: 16 of the 18
  unacceptable pairs have a flagged candidate and an unflagged original; 41 of
  the 42 pairs with a flagged original are ambiguous; 217 of the 235 pairs with
  no flag on either side are acceptable. This compares a keyword rule with a
  model's draft and validates neither.
- Anchored pairs (`data/anchored_pairs.json`, `anchored-pairs-v1`, unlabeled): 364
  pairs around 96 anchors (16 per family in train, 8 in validation, 8 in test); 192
  `same_format` and 172 `other_format`; 192 train, 86 validation and 86 test pairs.
  Ceiling of 348 triplets (192 / 78 / 78) if labels fell evenly, against 45 for
  `pairs-v1`. Format evidence flags 156 of the 1,463 non-calibration groups in
  their family's comparison unit: yogurts 92 of 751, plant-based milks 48 of 308, cereals 16 of 404. Cereals have
  two flagged groups in validation and two in test, so each of those cells holds
  6 `other_format` pairs instead of 16. 143 of the 364 pairs join two languages.
- Provisional label draft for the anchored pairs (`data/anchored_review_model.json`,
  drafted by Claude Fable 5.2 through the Cursor agent, no human review): 174
  acceptable, 139 unacceptable, 51 ambiguous. Acceptable / unacceptable /
  ambiguous: train 92 / 75 / 25, validation 39 / 29 / 18, test 43 / 35 / 8;
  yogurts 56 / 52 / 20, cereals 54 / 35 / 19, plant-based milks 64 / 52 / 12.
  They would allow 264 triplets (150 train, 52 validation, 62 test) from 82 of
  the 96 anchors, against the ceiling of 348. No triplet has been built.
- That draft against the sampling strategy, which was hidden while labeling: 171
  of 192 `same_format` pairs are acceptable (20 ambiguous, 1 unacceptable) and
  138 of 172 `other_format` pairs are unacceptable (31 ambiguous, 3 acceptable).
  The same model wrote the format rules, so the agreement does not validate them.
- The draft marks all four pairs of five anchors ambiguous because the anchor
  itself does not fit its use: Petits Filous Tub's (squeeze tubes), Rice Krispies
  Squares and Trésor Break (bars), precooked quinoa flakes and a soy fruit shake.
  The format rules did not flag them.
- Known issue in `pairs-v1`: 7 of its plant-based pairs hold a product recorded in
  `g` although the pair states `ml`, because that sampler does not filter on the
  comparison unit. The anchored set filters on it. `pairs-v1` is unchanged.
- Baselines (`data/baseline_report.json`, no training, no label): mean percentile
  of the recorded candidate over the 300 sampled pairs is 0.709 for `tfidf_char`,
  0.628 for `category_rules` and 0.484 for `random_control`; median ranks 26, 46
  and 76; recall@10 0.397, 0.200 and 0.060. On the 108 `lookalike` pairs
  `tfidf_char` reaches 0.962 mean percentile and 0.815 recall@10; on the 96
  `family_random` pairs it falls to 0.433, below `category_rules` at 0.490. The
  rule and TF-IDF baselines share 0.284 of their top 10 on average. Pools hold 540
  (yogurts), 283 (cereals) and 222 (plant-based) train groups and 25 to 26 groups
  per family in calibration.
- Frozen encoder (`paraphrase-multilingual-MiniLM-L12-v2`, revision `e8f8c21`, no
  weight updated; 1,556 groups in 384 dimensions): mean percentile 0.657, median
  rank 30, recall@10 0.297 over the 300 sampled pairs, between `tfidf_char` and
  `category_rules`. By strategy: 0.901 on `lookalike`, 0.590 on `brand_variant`,
  0.451 on `family_random`. It shares 0.423 of its top 10 with `tfidf_char` and
  0.249 with `category_rules`. The `lookalike` pairs were chosen by name overlap,
  so this order favors TF-IDF by construction and is not a quality ranking.
- Same language against different languages (217 and 83 sampled pairs): mean
  percentile falls from 0.797 to 0.478 for `tfidf_char`, from 0.713 to 0.512 for
  `frozen_encoder` and from 0.668 to 0.526 for `category_rules`. The split is
  confounded with strategy: 43 of the 83 cross-language pairs are `family_random`.
- On the 36 model-drafted pilot labels (25 acceptable, 9 ambiguous, 2
  unacceptable) `category_rules` scores 0.614 mean on acceptable against 0.286 on
  unacceptable, `tfidf_char` 0.051 against 0.010 and `frozen_encoder` 0.552
  against 0.491. Two negative examples cannot establish baseline quality; the
  report states this.
- Families not selected (dairy desserts, cheeses, biscuits, breads, sweet
  spreads, plant-based beverages, fruit juices) are still reported with base-sample
  counts only; they were not expanded.
- No substitution pair has labels from two independent people and no new model
  has been trained.
- Local data checks and remote CI passed for acquisition commit `2ecf444`.
- Historical experiments remain available under `archive/claim-audit-v1` and
  `archive/embeddings-v1`; their metrics are not Basket Optimizer results.

## Next action

Flat Table: score December when the new indices are available, then collect consented full receipts across consecutive weeks to evaluate the repeat-price baseline, ask diners whether the vote and assigned minutes feel fair, compare stress scenarios with observed price changes over multiple weeks, check pack mappings and prices against a real receipt and gather
prospective recipe ratings from actual diners before making savings or recommendation claims.

Week planner (outside the pipeline): review the three illustrative usual weeks in
`basket/personas.py` as a team, since every reported saving is relative to them, and
decide whether to replace them with weeks from a public consumption survey (for
example INCA3) before presenting figures as typical. Then observe remote CI on the
branch.

Label `data/anchored_pairs.json` first: two people, independently, with the step-4
form and without opening `data/anchored_review_model.json`. It is the set that can
yield triplets (ceiling 348, against 45 for `pairs-v1`, where 216 of 255
originals have one pair). Import its `tasks` list into Label Studio and compare
the exports with
`python scripts/review_agreement.py <first>.json <second>.json --tasks data/anchored_pairs.json`.
No human export of that set is in the repository. Each human export can also be
compared with the model draft by passing `data/anchored_review_model.json` as the
second file. The 86 test pairs need human labels before any evaluation; the
model draft cannot stand in for them.

Decide as a team the cases the guideline leaves open, which the draft marked
ambiguous: squeeze pouches, Danacol entries without a stated format, spoonable
desserts without cultures, plain barley, quinoa, buckwheat and wheat flakes, and
coconut milk without a stated proportion. Add rules to `basket/formats.py` for
tubes, “Squares” and “Break” bars under a new pair version if the anchored set is
rebuilt.

`data/pairs.json` has a model draft checked by one person
(`data/pairs_review_model.json`, `data/pairs_review_record.json`). Decide as a
team whether that is enough for the train pairs. It is not a held-out
human-labeled set: validation has no unacceptable pair and test has one. A second
person who labels the 300 pairs without opening the draft gives a measurable
agreement figure with
`python scripts/review_agreement.py <second>.json data/pairs_review_model.json --tasks data/pairs.json`.
Inspect the ten pairs whose reason says “possible duplicate” against the grouping.

With labels: build triplets inside each partition (rest of step 5), rank the
anchored pairs with the baselines and add label-based metrics for the validation
and test pairs (rest of step 6). Decide whether the 7 `pairs-v1` pairs with a
mismatched unit are dropped or the set is rebuilt as a new version.

Make the reported pilot review verifiable: add each reviewer's own export (or a
record naming them and saying whether they labeled before seeing the model's
labels) and run `python scripts/review_agreement.py <first>.json <second>.json`.
Decide how drinkable yogurts and cooking coconut milk are kept out of sampled
originals, since they caused six of the nine ambiguous pilot pairs.
Test pairs need human labels only.
Before any further pair is labeled, a person should review the alias clusters
and decide whether flavor variants of one brand line may sit in different
partitions (107 such group pairs cross train and test). A change of rule means a
new partition version, which is cheap now and costly once labels exist.

## Change log

### 2026-12-21 — A reproducible week plan, and variance shares that match the spread

- `flat/engine.py`: the week search ran four CP-SAT workers under a 2.5-second
  wall-clock limit, so the same request gave a different menu every time. Six
  identical two-person requests returned six menus costing 96.92 to 100.65 EUR,
  none proven optimal. One worker alone does not fix it, because a wall-clock
  limit cuts the search wherever the load of the moment leaves it: five runs at
  one worker still gave four menus. Both searches now use a deterministic budget
  (`max_deterministic_time`, 3.0 units for the week and 0.4 for the rota) on one
  worker. Repeated requests are now identical, menu, cook and rota alike, and a
  six-person week solves in about 2.1 s, inside the old 2.5 s. The single-worker
  search returns a slightly worse incumbent on the two-person case, 102.23 EUR
  against 96.92 at best with four workers; the page already shows the lower bound
  beside it.
- `basket/uncertainty.py`: `contributions` divided each share by the variance of
  the commodity-only saving, which is 38 % of the variance of the saving that
  `compare` reports and the planner charts. The bars summed to 97 % under the
  heading "share of the variance of the saving", while the per-food DQR draws,
  62 % of that spread, had no bar at all. Shares are now divided by the full
  variance and DQR has its own share. For the omnivore persona the DQR bar is the
  largest at 50 %, and the bars sum to 0.88; the rest is interaction between the
  sources, which a first-order attribution leaves out.
- `docs/FLAT.md` said both "These are deterministic examples" and "CP-SAT has four
  workers and a 2.5-second limit, so unlocked menus can vary". The first is now
  true and the second is replaced.
- Validation: 272 tests pass on Python 3.12, including two new ones pinning that a
  repeated plan is identical and that the shares measure the reported spread. All
  15 `--verify` rebuild checks and both CI diff steps pass, so no committed data
  file changes. Every documented demo figure still holds.

### 2026-12-21 — Food price scenarios and guided presentation

User-requested Flat Table extension outside steps 1–13. Added eight Eurostat
Spain food series via FRED, expanding-window ridge forecasts, a downloadable
480-row evaluation, historical replay and constrained menu search. See
[methods](docs/FLAT.md#spanish-food-price-outlook). Mean absolute error was
1.009 pp versus 1.380 pp for no change. National indices cannot validate
store prices. The four-stage guided demo uses fictional diners. All 36 local
tests passed. Chromium checked 390 and 1280 px screens, the CSV, swaps and
settlement. Ruff and JavaScript syntax passed. CI pending.

### 2026-12-21 — Reconcile receipts and measure price errors

User-requested Flat Table extension outside steps 1–13. Added exact line totals,
partial allocation, optional store-specific price reuse, history and CSV export.
See [methods](docs/FLAT.md). Only entered totals contribute to accuracy.
All 33 tests passed locally. Chromium checked item entry, closing, overrides,
the next plan and a four-week synthetic comparison across stores and sizes.
CI pending. Real household evidence still needs collection.

### 2026-12-20 — Household votes and time-balanced cooking

User-requested Flat Table extension outside steps 1–13. Added a max-min menu
search using recorded preferences and a second solver for available cooks.
The [interactive example](docs/FLAT.md) uses fictional ratings and Research
prices. It lowers peak scheduled minutes from 28 to 23 on the revised menu.
Checked against all eight assignments. All 32 local tests passed. Mobile
Chromium covered the demo, applying a swap, rota, shop and split. CI pending.
Collect prospective ratings and actual cooking times before claiming impact.

### 2026-12-20 — Replan under price spikes and cancellations

User-requested Flat Table extension outside steps 1–13. Compare minimises the
worst checkout after up to k product increases and previews one absence.
The test enumerates 44 menus and price pairs independently. At two 30% rises,
the robust ceiling is €22.50 versus €22.81 for the cheapest Monday basket.
See [method](docs/FLAT.md). This compares scenarios using Research prices.
No probabilities or realised savings are inferred. All 30 local tests passed.
Checked mobile cancellation, preview invalidation, apply and settlement in
Chromium. CI pending.

### 2026-12-20 — Spanish shopping and personal recommendations

User-requested extension outside steps 1–13. Added 26 linked DIA and Carrefour
listings, store-specific whole packs, fixed-menu comparisons and pantry credit.
Implemented personal kernel ridge ranking and pair holdouts. The external
OpenNeuro photo benchmark scored 0.736 NDCG@10 versus 0.771 for popularity.
See [methods and limits](docs/FLAT.md) for reproduction and coverage.
All 29 local tests passed. Checked store changes, ratings, comparisons,
settlement and rollover in Chromium. CI pending. No live feed or independent
audit of household outcomes. Validate with local receipts and prospective votes.

### 2026-12-20 — Seasonal menus and pantry priorities

User-assigned household extension outside the substitution roadmap. Added an
eight-ingredient Soy de Temporada calendar excerpt (CC BY-NC 4.0), Market UI,
two CP-SAT objectives with a reference spending ceiling and five tests. No
numbered step or historical data changed. Codex assisted throughout. Local
checks passed for 17 flat tests and 7 API tests, lint, and desktop/mobile
Chromium previews, adoption, settlement and rollover. Remote CI pending at
commit time. Next, compare forecast stock use to actual discarded grams over
several weeks and verify seasonal origins with local shops.

### 2026-12-20 — Compare household menus under a change limit

User-requested Flat Table extension outside steps 1–13. Added three constrained
search objectives, a weekly dashboard, meal and pack previews, price sensitivity,
emissions breakdown and an offline checklist. No pinned data changed. Local checks
passed for 12 household and 7 API tests. All three optima agreed with exhaustive
enumeration of 44 menus. Chromium checks covered desktop and 390 px mobile,
including adoption, zero changes, export and rollover. Remote CI pending at
commit time. Next, measure how real households value variety and saved time.

### 2026-12-20 — Flat Table household extension

User-assigned parallel scope using the committed food table. No numbered step
advanced. Added 28 recipes, CP-SAT household planning, feedback, shared stock,
receipt settlement, a mobile web UI, API routes and method notes. Codex assisted
throughout. Local checks passed for 9 flat tests and 7 existing API tests, plus a
390 px Chromium walkthrough of onboarding, planning, swap, shopping, settlement,
rollover and reopening. Remote CI unverified. Store prices, medical suitability
and recommendation quality remain unvalidated. Next, run the receipt comparison
and diner review in docs/FLAT.md.

### 2026-12-19 — Week planner: a week of meals with nutrition, cost, acceptability and uncertainty (outside the pipeline)

Extends the project from one basket to a week of meals. No numbered step advances and
no pinned step 2–6 artifact changed; the planner reads its own files.

- **Datasets.** `scripts/fetch_diet_data.py` pins and verifies ANSES CIQUAL 2020
  (Zenodo 4770202, CC-BY; 30 nutrients), Poore & Nemecek (2018) via OWID, the OFF
  category taxonomy (2,987 categories linked to Agribalyse codes) and food prices
  from the existing Open Prices revision `ce52f76` (165,629 product and 5,432 category
  rows; FR/ES medians). `xlrd==2.0.2` added to `requirements-data.txt`;
  `DATA_LICENSE.md` attributes the new sources.
- **Food table.** `basket/foods.py` and `scripts/build_food_table.py` write
  `data/foods.parquet` (`foods-v1`, 1,490 generic foods keyed by Agribalyse code):
  12 impact columns, 24 nutrients, 13 meal roles with portion ranges, diet tags,
  EAT-Lancet groups, prices (992 observed, 456 and 29 from CIQUAL group medians, 13
  from a raw counterpart and a cooking yield) and a per-food uncertainty from the
  Agribalyse DQR and the Agribalyse/Poore & Nemecek disagreement of its commodity
  (common log offset −0.515 removed).
- **Model.** `basket/planner.py`: a MILP over 7 days × 4 meals (about 9,500 variables)
  with EFSA minima, WHO and ANSES limits, variety, diet patterns, exclusions, budget,
  EAT-Lancet bounds and a cap on changes from a usual week (`basket/nutrition.py`,
  `basket/personas.py` with three illustrative weeks). HiGHS solves weeks without a
  change cap; SCIP solves capped ones, where HiGHS often found no week within 30 s.
  Guards: an early SCIP stop is solved again with another seed, an uncapped HiGHS
  timeout is solved again by SCIP, and a penalty fallback remains as last resort.
  Analyses: adequacy floor, effort ladder, cost–CO2 frontier, marginal abatement
  cost curve (`basket/abatement.py`), Monte Carlo uncertainty with common random
  numbers and variance attribution (`basket/uncertainty.py`), burden shifting.
- **App and API.** `app/pages/3_Week_planner.py` (top bar: Planner) with eight tabs
  and CSV/JSON export; `GET /foods`, `GET /personas`, `POST /plans/optimize`.
- **Evaluation.** `scripts/evaluate_planner.py` writes `output/planner/`. Run of
  2026-12-19 (470 s): 27 of 27 problems return a week meeting every constraint, 23
  proven optimal, 4 within a proven 0.6–2.1 %. The usual weeks miss 9 to 11 of 15
  nutrient minima; adequacy floors 5 and 4 changes (proven) and at most 7 (student).
  Lowest CO2 with 10 changes: omnivore 43.5 → 18.9 kg CO2e/week, Mediterranean
  19.4 → 11.8, student 29.4 → 15.0, every Monte Carlo draw a saving. Details and
  further findings in `docs/MEAL_PLANNER.md`.
- **CI.** Verifies the four new extracts and the food table against a rebuild.
- Validation: the local suite passes 241 tests (12 in `tests/test_planner.py`, API
  checks added to `tests/test_api.py`); every `--verify` step in the workflow and
  `scripts/audit_data.py` pass locally. Drove the running app: the default week (omnivore,
  10 changes) solves in 20 s, SCIP within 2.5 % of optimal, 19.0 kg CO2e, MAR 100 %.
  Remote CI not yet observed.
- Limitations: the usual weeks are illustrations, not survey data; Agribalyse values
  are French category averages and 498 prices are imputed; acceptability is proxied
  by changes and food-group deviation, not measured on people; the uncertainty
  spreads are modelling assumptions; capped solves can stop at the time limit with
  a gap of a few percent; SCIP's early stop was seen in full runs and not reproduced
  in isolation.

### 2026-12-19 — Review fixes: reviewer provenance, cost limit, missing figures

- `scripts/evaluate_showcase.py`: draft marks now match whole words. The old
  substring test read `ai` inside ordinary names, so reviewers called Raissa,
  Zaid, Claire or Mikail made a genuine human sheet report
  `independent_human_review: false`. `validate` and `score` now raise `ValueError`
  on a malformed sheet instead of a bare `KeyError`. The published AI draft is
  still flagged as a draft and its CI score file is unchanged.
- `basket/optimizer.py`: `max_extra_cost_eur` now holds over the whole basket. A
  position keeps its original product whenever the cost change cannot be computed,
  so every change the solver makes is inside the limit. Before, positions with an
  unpriced original were unconstrained, and the basket could cost more than the
  stated budget. Prices cover 317 of 2,179 groups, so the limit now allows few
  swaps; the page says so when it returns none.
- `basket/receipt.py`: the life-cycle stage totals used `or 0`, while water and
  land use returned `None` on a gap. All totals are now `None` when a line lacks
  the figure, so a missing number never reads as a zero. The page notes that the
  stages and the basket total are separate category averages and do not add up
  exactly.
- `basket/formats.py`: the bran rule needed its grain. Bare `son` is a common
  word in Spanish and French. No row of the current catalog changes.
- `api/main.py`: `clean` rejects infinities as well as NaN, so a response is
  always valid strict JSON.
- `docs/GENERAL.md`: states that the hold-out covers the breakfast aisle only —
  the other 23 aisles have no partition — and that the catalog is cached per
  process, so a rebuild needs a restart.
- Validation: 231 tests pass on Python 3.12; all 13 `--verify` rebuild checks and
  both CI diff steps pass, so no committed data file changes.
- Not done: the repository still commits ~175k lines of generated JSON, a 7 MB
  `.docx` and an 836 KB `.mp4`. Compressing them would touch every reproducibility
  check and is left for a separate change.

### 2026-12-16 — Any basket: general catalog, two more datasets, climate receipt and API (steps 9–12)

Takes the optimizer beyond the three breakfast families. No pinned step 3–6
artifact changed; the extension reads them and writes its own files.

- **General catalog.** `basket/general.py` and `scripts/build_general_catalog.py`
  build `data/general_catalog.parquet`: 2,179 product groups in 26 aisles assigned
  from category tags, 1,139 outside the breakfast families. Usable rows need name,
  ingredients, protein/sugars/salt, a France-context score, a g/ml unit and an
  Agribalyse match. The 553 rows of held-out partition groups (calibration,
  validation, test) are excluded. Aisle/unit cells under 10 groups are dropped and
  listed in `data/general_catalog_report.json`.
- **Datasets.** `scripts/fetch_impact_data.py` pins the ADEME Agribalyse 3.1
  synthesis table (2,451 foods, Licence Ouverte) and an Open Prices extract
  (Hugging Face revision `ce52f76`, ODbL): 569 barcodes priced from 2,228 EUR
  observations, 317 catalog groups. kg CO2e per kg and its six life-cycle stages
  come from the Agribalyse block already inside the OFF snapshot; ADEME water,
  land use and EF score are joined on the CIQUAL code (2,178 of 2,179 matched).
  Cross-check: for Agribalyse 3.2 products, 1,853 of 2,127 OFF CO2 values agree
  with ADEME within 0.005 kg/kg; 3.1.1 products differ (median 0.13).
  `DATA_LICENSE.md` attributes both.
- **Retrieval.** `scripts/encode_general.py` encodes the 2,179 groups with the
  step-6 frozen encoder and revision (int16, manifest, 398 texts truncated at
  128 tokens). Alternatives: top 5 cosine neighbours in the same aisle and unit
  that strictly improve the chosen objective.
- **Optimizer (step 10).** `basket/optimizer.py` solves any basket exactly with
  OR-Tools CP-SAT (`ortools==9.15.6755` added to `requirements-app.txt`): locks,
  swap budget, sugar/salt maxima, protein floor, a cost limit over priced
  positions and rejected swaps. Objectives: highest summed score or lowest kg
  CO2e; ties go to fewer swaps, then higher similarity.
- **Climate receipt (step 11–12).** `basket/receipt.py` and
  `app/pages/2_Any_basket.py`: kg CO2e before/after by life-cycle stage, a yearly
  figure for a weekly shop, water, land use, cost where known, nutrients, and
  per-line reasons, including whether the Agribalyse category changed. "Not for me"
  removes a swap for the session. The shop's "Optimize my basket" now sends
  non-breakfast baskets to this page; the top bar links it.
- **API.** `api/main.py` (FastAPI, `requirements-api.txt`): `/health`, `/aisles`,
  `/products`, `/products/{code}`, `/products/{code}/alternatives`,
  `POST /baskets/optimize`. No external call and no language model.
- **CI.** Installs `requirements-api.txt` and verifies the two extracts, the
  general catalog against a rebuild and the stored embeddings against their
  manifest.
- Validation: the local suite passes 227 tests, 20 new in `tests/test_general.py`
  and `tests/test_api.py` (aisle order, held-out exclusion, alternatives stay in
  aisle and improve, CP-SAT optimum equals the per-position maximum when the
  budget allows, locks, budget, protein floor, infeasible limits, zero extra
  cost, rejected swaps, receipt sums, API status codes). Every existing
  `--verify` step and both CI diffs reproduce locally. Drove the running app:
  example basket saves 0.49 kg CO2e (11.4%) with three swaps; "no extra cost"
  keeps only the unpriced cheese swap; "Not for me" brings the next cheese; a
  shop basket holding only ham opens the new page with its 315 g portion.
  Remote CI not yet observed.
- Limitations: Agribalyse values are category averages, so most CO2 savings come
  from changing product type; similarity in the new aisles is unreviewed and the
  frozen encoder did not beat TF-IDF on the breakfast benchmark; a retrieved
  alternative can be a poor substitute for its use (sausage meat for sliced ham);
  prices cover a minority of products; lowering CO2 can raise water use, which
  the receipt shows; ml is counted as g. See `docs/GENERAL.md`.

### 2026-12-02 — A catalog map, a world map and a code per product (step 12)

Three additions to the expo demo, each reading committed data.

- Added `galaxy` and `family_neighbour_rate` to `basket/neighbourhood.py`, and
  `app/galaxy_view.py` to draw them. Section 5 places all 924 displayed products
  on the plane through the three family averages, one dot each, and draws an
  arrow from the original product to the suggested one. 96.32% of products have
  their nearest neighbour in the same family. The encoder read the product name
  and the ingredient text only; it was never given the family, and the figure is
  what that text alone carries. It is a projection of 384 dimensions onto two,
  so two dots close together may still be far apart along the directions it drops.
- Added `scripts/build_places.py`, `data/product_places.json` and
  `basket/places.py`. The file copies the `countries_tags` and `origins_tags` of
  every product in the pinned snapshot, unchanged; `--verify` rebuilds it and CI
  runs that. `app/world_view.py` draws the countries on an equirectangular map in
  section 6 and highlights the basket's own. Coverage, stated on the map: 923 of
  924 displayed products carry a selling-country tag across 58 countries, led by
  France with 793. Only 310 carry an origin tag, and 83 of those name a region or
  free text rather than a country, so origins stay too sparse to map.
- Added `app/qr_view.py` and `segno==1.6.6`. Section 6 prints one QR code per
  product in the basket. `app/streamlit_app.py` now reads `?barcode=<code>` once
  per session and opens that product, so a visitor's phone reaches it from the
  screen. The app had no deep link before; the barcode only ever arrived through
  the header field.
- Validation: the local suite passes 207 tests, 13 of them new in
  `tests/test_places.py` for tag resolution, the committed file against a
  rebuild, the markers and the galaxy layout. Drove the running app and confirmed
  section 5 redraws its arrow when the swap changes, that France is highlighted
  on the map for this basket, and that opening `/?barcode=20979485` selects
  Muesli bio nature with no error. Remote CI not yet observed.

### 2026-12-02 — Showing the retrieval and the basket result on screen (step 12)

The expo demo stated its result as five numbers and a list of swaps. Two additions
show the same values as a picture, so that a visitor reads the result in a glance
and can see that a model, not a rule, chose the candidates.

- Added `basket/neighbourhood.py`. `disc` places every product of one family
  around the product in a slot: the radius is the cosine distance to it, divided
  by the largest distance in that family, and the angle comes from a sign-fixed
  two-component principal projection. The radius is the quantity the ranking uses;
  the angle only separates the dots and the caption says so. `better_than` and
  `score_band` rank a basket against the displayed catalog.
- Added `ui.neighbourhood_svg` and `ui.neighbourhood_card`. Section 4 of the
  breakfast page draws one map per slot and numbers the shortlisted products, with
  each cosine and point gain listed below the map. The shortlist is read back out
  of the options `enumerate_options` produced, so the map marks what the search
  considered: a locked slot, a zero change budget and a declined swap each change
  the map and say why.
- Added `ui.impact_banner`. Section 3 opens with the points gained, the histogram
  of every displayed product and the basket before and after, so the gain is read
  against the whole catalog rather than alone. The banner states "No swap was
  allowed" when every slot is locked or the budget is zero, rather than reporting
  a search that never ran.
- Streamlit removes an inline `<svg>` from `st.html`, so each map is a standalone
  SVG document served as a `data:` image with its own style block.
- Validation: the local suite passes 194 tests, 23 of them new in
  `tests/test_neighbourhood.py`, covering the layout, the score statistics, the
  markup and the banner. Drove the running app and confirmed the swap budget,
  locks, the protein floor, an infeasible limit, the type-ahead and the decline
  button each change the maps and the banner as expected. Remote CI not yet
  observed.

### 2026-12-02 — Shop basket handoff and swap decisions (steps 10–11)

The breakfast demo compares zero to three swaps, lets visitors decline and restore
specific replacements, and offers reachable nutrient thresholds when one change
can recover a feasible basket. The shop handoff requires one exact catalog match
per breakfast slot and explains unsupported inputs. Selection still uses the
existing frozen shortlist. Local checks passed all 171 tests, including the
shop-to-demo flow, plus the single-swap smoke check. Remote CI is pending.

### 2026-12-02 — Recording expo visits, and reconciling with the benchmark tools (steps 12 and 13)

- Added `scripts/log_feedback.py`, which appends one expo visit to `output/Session2/showcase/peer-feedback.csv` question by question and stores no name. `--list` prints what has been recorded. Session 2 slide 4 puts level 4 at "Someone outside the team used it, feedback is logged", and the file held only its header.
- A separate scorer written here was dropped before pushing, because `scripts/evaluate_showcase.py` and `scripts/compare_benchmark_reviews.py` already cover that workflow and check more: they reject a sheet whose source fields were altered. Two overlapping tools would have been worse than one.
- Added Cohen's kappa to `compare_benchmark_reviews.py`, which reported raw agreement only. Kappa discounts the agreement expected from the label mix, and 47 of the 54 draft labels are `acceptable`, so raw agreement alone will read high whatever the reviewers do.
- Added reviewer provenance to `evaluate_showcase.py`. The output now carries `independent_human_review`, which is false when any `reviewer` value names an AI draft. Scoring `Group6-Final-AI-Review.csv` prints 26/30 and 25/30 with that flag false, so the number cannot be quoted as a human result by accident.
- Regenerated `ai-draft-score.json`, which the CI snapshot step compares against the script output. The first push failed that check because the two new fields were not in the committed snapshot; the check behaved as intended.
- Validation: the local suite passes 168 tests, 16 of them new (`tests/test_log_feedback.py`, and the provenance and kappa checks added to `tests/test_showcase_evaluation.py`). Ran the recorder end to end against a temporary file and confirmed the committed feedback file is unchanged. Remote CI not yet observed.
- No human success rate exists yet. Two people must still judge the 54 pairs.

### 2026-12-02 — Reproduce the published pilot dry run in CI (step 12)

Verified the committed JSON matches the scorer output byte for byte and documented the coordinator workflow. The 26/30 and 25/30 results use model-drafted labels. Remote CI has not yet run on this branch.

### 2026-12-02 — Compare independent reviewer decisions before adjudication (step 12)

Added an ID-matched confusion matrix and disagreement list. A synthetic reordered two-row fixture verified agreement and disagreement handling; all four evaluation tests passed. Real two-reviewer evidence remains pending.

### 2026-12-02 — Score first suggestions with abstentions in the denominator (step 12)

Verified both methods on 30 requests each and tested the numeric gates, duplicate requests and shared suggestions. Three regression tests passed. Scores from the committed sheet use AI judgments.

### 2026-12-02 — Validate completed benchmark review sheets (step 12)

Checked all 54 frozen review IDs and source fields against the published draft. One regression test passed, including incomplete, duplicated and altered input cases. Human labels remain pending.

### 2026-12-02 — Add AI-drafted benchmark review (step 12)

Added `Group6-Final-AI-Review.csv` to the showcase benchmark folder.
The draft labels 47 of 54 product pairs acceptable and 7 ambiguous,
with a reason for each decision. Independent human review is pending.### 2026-12-02 — Add AI-drafted benchmark review (step 12)

Added `Group6-Final-AI-Review.csv` to the showcase benchmark folder.
The draft labels 47 of 54 product pairs acceptable and 7 ambiguous,
with a reason for each decision. Independent human review is pending.

- Added `output/Session2/showcase/log-slide.md`. Session 3 slide 24 asks for one slide guiding the spoken log: scope, real and faked, decisions, bottleneck, risks, milestones and the smoke test. Every number in it is copied from this repository.
- Added `output/Session2/rubric_audit.md`: each stated requirement from the syllabus and the Session 1, 2 and 3 slides, the evidence in this repository, and the verdict. Three requirements are not met today: no model has been trained or fine-tuned on the challenge data, Natan has no commit, and no visitor has used the tool.
- Recorded the exposure to state openly rather than hide: character TF-IDF reaches 0.3967 recall at ten against the frozen encoder's 0.2967 on the same 300 pairs, so the simplest text method currently ranks best. Numbers read from `data/baseline_report.json`.
- Documentation only; no step advances. The unit suite was run before this change and passes 148 tests. No runtime test was needed for these two files.

- Added a checkbox, off by default, under the whole-basket nutrient limits that uses the current basket protein as the minimum when no minimum is entered. Default expo behavior and the walkthrough are unchanged.
- Reason: the stated use is to maintain protein, but with the rice drink locked the unconstrained search swaps the cereal and protein falls from 7.00 g to 5.97 g. With the floor, the yogurt is swapped instead and protein rises to 13.88 g, but sugars rise from 19.59 g to 28.96 g; a sugar maximum can be added in the same panel.
- Added a showcase test for this case. Merged into the redesigned interface: the checkbox now sits inside the `Whole-basket nutrient limits` expander of the new limits panel. Re-ran after the merge: the local unit suite passes 148 tests and the one-product smoke check passes. Measured again on the merged code with the drink locked, portions 40 g / 200 ml / 125 g: protein 7.00 g originally, 5.97 g unconstrained, 13.88 g with the floor; sugars 19.59 g, 25.95 g and 28.96 g. Remote CI not yet observed. Whether the floor should become the default is a team decision after the expo.

- Replaced the middle-dot separators in UI text with ordinary punctuation. No behavior change; local suite run.
- Fixed: the selected department pill showed green text on the dark band while it kept focus after a click; it now stays white in every state. Checked in headless Chromium.
- Both pages now draw the same header (`ui.header`): top bar with search, links and basket count, and the department band. On the breakfast page the search, departments and barcode box open the shop with that request. New app test for the barcode path; local suite run and both headers checked in headless Chromium.
- Fixed: changing department, "See all" or "Clear search" now closes an open product panel, which previously stayed on top of the new list. Covered by a new app test; local suite run.
- Hid the banner illustration below 900 px, where it overlapped the banner text. No behavior change; local suite run.
- Right-aligned the top-bar navigation on the breakfast page, which has no search box. No behavior change; local suite run.
- Styled the "Open breakfast comparison" link below the shop banner as an amber button. No behavior change; local suite run.
- Moved the nutrition grid styles from the product panel into the shared stylesheet. No behavior change; local suite run.
- Removed an empty CSS rule from `app/ui.py`. No behavior change; local suite run.

- Restyled both Streamlit pages around a shared `app/ui.py`: top bar with logo, search and navigation; department band; product cards with photos and eco-grade badges; a sticky basket panel; and numbered slot, limit and result sections on the breakfast page. `.streamlit/config.toml` sets the theme, hides the default sidebar and enables static serving for the search index (`app/static/`, generated at run time, git-ignored). Layout takes cues from a supermarket home page; no retailer name or branding is used.
- Added a type-ahead search (`st.components.v2`). It filters as the user types: name prefix first, then a word in the name, the brand, a barcode prefix, then any substring; matching ignores case and accents. `basket/storefront.py` applies the same ranking in Python for the full results grid.
- Added `scripts/fetch_images.py` and `data/product_images.json`: one image reference per barcode, read from the `images` column of the same pinned OFF revision and row groups as the catalog. 12,286 of 13,966 products have one (11,943 selected front images, 343 earliest raw uploads used as a heuristic front); 919 of the 924 breakfast-demo products do. Photos load from images.openfoodfacts.org at view time, so the browser needs internet; products without a reference, or whose photo fails to load, show a generated family illustration.
- Basket validation, `compare()` and the selection rules are unchanged. The barcode flow, quantity and unit validation and the JSON export behave as before; the three app tests now address widgets by key. The step-1 sidebar settings moved into the basket panel.
- Validation: the local suite passed 145 tests, 6 of them new (`tests/test_storefront.py`). Ran the live app in headless Chromium: typed “yo” and saw ranked Yop/Yopa/Yoplait suggestions with photos, opened the results grid, picked a product, added it, and on the breakfast page reproduced the +9.3 point one-swap preset and a slot search. Headless AppTest reproduced the lock and zero-swap cases. 25 sampled photo URLs returned HTTP 200. Remote CI not run.
- Limitation: the expo machine needs internet for photos and the Inter web font, and must start Streamlit from the repository root so the config is read. Without it the app still works but shows the default sidebar and sends the search index inline.

### 2026-12-01 — Official report template and one-product smoke test (step 13)

- Filled the instructor’s nine numbered sections and seven tables, including the current five-member roster, architecture sketch, benchmark coverage, contributors graph and two screenshots. Peer experiences, team reflections and the outside-team launch are explicitly pending.
- Added and ran the one-product smoke check. Rendered and inspected the completed Word draft. The local suite passed 139 tests on the underlying showcase. GitHub publishing was blocked by connector write access at packaging time.

### 2026-12-01 — Cycle 1 expo and pilot (steps 8–13, partial)

- Added the three-slot comparison page, a narrated walkthrough, host and feedback materials, a pre-expo report draft and blinded pilot files. The six source course PDFs remain outside the public repository.
- Froze 30 test requests; each method suggests 29 changes and abstains once. The 54 distinct proposed pairs await two independent reviews. No success rate claimed.
- Checked the live app in Chromium for a swap, a lock, zero swaps and infeasibility. Rendered the three-page Word draft and checked the MP4 streams. Ran the unit suite locally. Remote CI is separate.
- Next: collect expo observations and independent judgments; complete the firsthand sections before submission. The general system, model training and personalized dietary screening remain unfinished.

### 2026-11-28 — Provisional model-drafted labels for the anchored pairs (step 4)

- Added `data/anchored_review_model.json`: one label and reason for each of the
  364 pairs of `anchored-pairs-v1`, written by an AI model (Claude Fable 5.2
  through the Cursor agent) at Joan's request. Each annotation records that
  provenance, `is_human_review: false` and `review_status: provisional`.
- Method: the model read the context, names, brand entries and ingredient texts
  (the first 300 characters of each, and the full text for 17 products) with
  the `strategy` and `candidate_format_evidence` fields hidden.
- Conventions applied: drinking yogurts, Actimel and “à boire” products are
  unacceptable for spooning; pouches, Danacol without a stated format and
  desserts without cultures are ambiguous. Porridge, instant oats, a patty mix,
  bars and crispbread are unacceptable for a bowl with cold milk; plain oat
  flakes are acceptable; plain barley, quinoa, buckwheat and wheat flakes are
  ambiguous. Coconut milk with 50 % coconut or more, coconut cream and cooking
  creams are unacceptable for pouring over cereal; coconut milk without a stated
  proportion is ambiguous.
- Result: 174 acceptable, 139 unacceptable, 51 ambiguous; 264 possible triplets
  (150 train, 52 validation, 62 test). Details under “Available evidence and
  limitations”.
- Validation: 3 new tests (the file parses against `data/anchored_pairs.json`
  with one label and reason per pair; every annotation declares the model, no
  human review and provisional status; label counts per partition and the
  possible triplets equal a recount) pass with the other 133. Every `--verify`
  command and both raw audits pass locally. Remote CI was observed passing for
  the earlier commit `f251ebc` (run 46140552249); the result for this commit is
  not known at commit time.
- Limitations: no person has reviewed these labels and no agreement figure
  exists. The model that drafted them also wrote the format rules that sampled
  the candidates, and the labels follow the strategy on 309 of 364 pairs, so a
  model trained on them would mostly learn those keyword rules. Ingredient
  texts longer than 300 characters were read in part. The test labels are a
  model's and cannot serve as the held-out human-labeled set. Publishing the
  draft means later reviewers can see it; they should label before opening it.
  No triplet was built, no baseline was scored and no model was trained. Step 4
  stays in progress; no runtime code changed.

### 2026-11-28 — Model-drafted labels for the 300 sampled pairs and reported review (step 4)

- Added `data/pairs_review_model.json`: one label and reason for each of the 300
  pairs of `pairs-v1`, in the full-JSON export structure. Every task declares
  OpenAI Codex as annotator, type AI, `human_reviewed: false`; the file is kept
  as received (sha256 `944e3ec2…`, recorded in full in the review record).
- Added `data/pairs_review_record.json`. Reported by Joan on 2026-11-28: he
  reviewed the 300 drafted labels himself. The 300 tasks he sent after the review
  equal the draft file dated 2026-11-27 task by task, so no label and no reason
  changed. The record states that the reviewer saw the draft.
- Result: 218 acceptable, 64 ambiguous, 18 unacceptable; counts per partition,
  family and strategy are under “Available evidence and limitations”.
- Validation: 4 new tests (the file parses against `data/pairs.json` with no
  error and one label and reason per pair; every task still declares the model;
  the record holds the file's sha256 and the task version; the recorded counts
  and triplet count equal a recount) pass with the other 129. Every `--verify`
  command and both raw audits pass locally. Remote CI was observed passing for
  the earlier commit `42646f2` (run 46132426131); the result for this commit is
  not known at commit time.
- Limitations: these are a model draft checked by one person, not independent
  human labels. Nobody labeled without seeing the draft, there is no second
  review and no agreement figure, and the repository holds no export of the
  review beyond the unchanged draft. The labels cannot serve as the held-out
  human-labeled test set of step 5: validation has no unacceptable pair and test
  has one. One triplet can be formed. The baselines were not scored against
  these labels and no model was trained. The 7 pairs with a mismatched unit are
  among the labeled pairs. Step 4 stays in progress; no runtime code changed.

### 2026-11-27 — Anchored annotation pairs (step 4)

- Added `basket/formats.py`, `basket/anchored.py`, `scripts/build_anchored_pairs.py`
  and `data/anchored_pairs.json` (`anchored-pairs-v1`): 364 unlabeled Label Studio
  tasks in the step-4 form. Each of 96 anchors is the original of up to four
  pairs, two `same_format` and two `other_format`.
- `basket/formats.py` flags keyword evidence of another format: drink or pouch
  names and three drink brands among yogurts; coconut at 25 % or more, coconut
  milk names without a drink word, cream, cooking or powder names and dessert or
  juice names among plant-based milks; porridge, flour, bar, snack and bran names
  among cereals. Anchors have no evidence; `other_format` candidates have some.
- Anchors and candidates come in seeded hash order. No similarity score selects
  a pair, unlike the `lookalike` strategy of `pairs-v1`. A candidate serves at
  most three anchors. Candidates are handed out one round at a time, so a scarce
  kind reaches as many anchors as possible. Group pairs already in `pairs-v1` are
  not drawn again, and only products in the family's comparison unit are used.
- Found while building: 7 `pairs-v1` pairs hold a `g` product under an `ml` pair
  (see “Available evidence and limitations”). `pairs-v1` was not modified.
- Validation: 14 new tests (format evidence per family, coconut percentage,
  anchors never candidates, scarce candidates spread within the cap, skipped
  same-unit and earlier pairs, triplet ceiling; committed file reproducible under
  reversed row order, one partition, family and unit and two split units per pair,
  strategy equal to the evidence, unique ids and no repeat of `pairs-v1`, counts,
  caps, shortfalls and ceiling, review-form fields, no label, loadable by the
  agreement check) pass with the other 115. `build_anchored_pairs.py --verify` and
  every earlier verification pass locally. CI gained the anchored pair
  verification; its remote result is not known at commit time. Remote CI was
  observed passing for the earlier commit `458cb4b` (run 46055776641).
- Limitations: no pair carries a label, so step 4 is not complete and the
  triplet ceiling is not a triplet count. The format rules were written after
  reading samples of flagged and unflagged names; their precision and recall were
  not measured, and at least one drink (“Danonino aboire”) was unflagged before a
  rule was added for it. Cereals have few products of another format, so their
  validation and test cells have fewer negatives. The baselines have not ranked
  this set. The alias links behind the partitions are still unreviewed.

### 2026-11-27 — Agreement check for the 300 pairs; triplet yield of `pairs-v1` (step 4)

- `scripts/review_agreement.py` takes `--tasks`, so two exports of
  `data/pairs.json` can be validated and compared like the pilot. For task files
  that record them, the report adds identical decisions per partition and per
  sampling strategy.
- The report now states what each export declares about its annotator. An export
  whose tasks declare a model (`meta.annotator_type`, `meta.human_reviewed: false`
  or a `completed_by` object marked as a model) is compared but named, with a note
  that the figure is not agreement between two people. An undeclared export is
  reported as “not declared as a model”; the script cannot prove a person made it.
- Measured from `data/pairs.json` alone, without any label: 255 distinct original
  products for 300 pairs; 216 originals have one pair, 33 have two and 6 have
  three. With the recorded direction this allows at most 45 triplets (27 train,
  7 validation, 11 test). If either product of a pair could anchor, the bound
  would be 143, but the guide asks for a decision in the direction shown.
- Validation: 5 new tests (300 pairs loaded from the object form, partition and
  strategy counts, a pilot export refused against the sampled pairs, declared
  model recognition, the committed model pilot review named as a model) pass with
  the other 110. No pair file, partition, embedding or baseline report changed;
  their verifications pass locally. Remote CI is not known at commit time. Remote
  CI was observed passing for the earlier commit `53033ce` (run 45989701961).
- Limitations: no human export of the 300 pairs has been run through the script,
  because none is in the repository. Step 4 stays in progress. The triplet bound
  is a ceiling; the real number depends on how labels fall per original.

### 2026-11-27 — Frozen-encoder baseline (step 6, third baseline)

- Pulled the pair sampler and the first two baselines (merge `5d93555`) by
  fast-forward before starting; no local commit was pending.
- Added `scripts/encode_frozen.py`, `basket/embeddings.py`,
  `data/frozen_embeddings.npy` and `data/frozen_embeddings_manifest.json`
  (`frozen-embeddings-v1`). The 1,556 eligible groups are encoded once with
  `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` at revision
  `e8f8c211226b894fcb81acc59f3b34ba3efd5f42` on CPU, from the name and ingredient
  text of each group's lowest barcode. No weight is updated and no label is read.
- The unit vectors are stored as int16 and cosines use integer sums, so every
  machine computes the same score. `run_baselines.py` reads the stored file,
  refuses it when its checksum, model revision or catalog texts do not match, and
  never loads the encoder. `requirements-model.txt` pins Sentence Transformers
  6.3.0, Transformers 5.24.1 and PyTorch 2.15.0 for encoding only;
  `requirements-app.txt` now pins NumPy 2.5.4, which was already installed as a
  pandas dependency.
- `data/baseline_report.json` is now `baselines-v2`: `frozen_encoder` is added to
  every ranking and summary, top-10 agreement is reported for each two baselines,
  and a same-language against cross-language summary is added. The ranks, scores
  and summaries of the three v1 baselines were compared with the previous file
  and are identical for all 336 pairs.
- Measured: see “Available evidence and limitations” for the encoder numbers.
- Validation: 10 new tests (quantization, exact cosine and row order, rejected
  shapes, text fingerprint, baseline wiring; stored file against its manifest and
  the pinned revision, one unit vector per eligible group from the current
  texts, refusal of changed texts, report scores equal to the stored cosines for
  the 300 sampled pairs, language split and agreement keys) pass with the other
  100. `encode_frozen.py --verify`, `run_baselines.py --verify` and every earlier
  verification pass locally. `encode_frozen.py --reencode` reproduced the stored
  vectors exactly on the same machine (largest difference 0 int16 steps); another
  machine was not tried. CI gained the embedding check; its remote result is not
  known at commit time.
- Limitations: CI checks the stored vectors against their manifest and the
  catalog texts but cannot re-run the encoder, so the encoding rests on the local
  run. The encoder reads 128 tokens; 329 of 1,556 texts are longer and are cut.
  Only one representative product per group is encoded. One pretrained model was
  tried and no alternative was compared. No baseline is evaluated against a
  human label, so step 6 is not complete: its evaluation metrics need the step-4
  labels.

### 2026-11-27 — Untrained ranking baselines (step 6, first part)

- Added `basket/baselines.py`, `scripts/run_baselines.py` and
  `data/baseline_report.json` (`baselines-v1`). Three baselines rank the recorded
  candidate of all 336 pairs (300 sampled, 36 pilot) inside the eligible groups of
  its family and partition, minus the groups of the original's own split unit.
- `category_rules` scores 0 for another family or comparison unit and otherwise 1
  minus the mean relative difference on protein, sugars and salt per 100, each
  capped at 1 with denominator floors of 1.0, 1.0 and 0.1 g. `tfidf_char` is the
  cosine of character 4-gram TF-IDF vectors of name and ingredient text, with
  document frequencies from the 1,045 train groups only. `random_control` is a
  seeded hash of the two barcodes. Ties break on the lowest barcode.
- Measured: mean percentile 0.709 `tfidf_char`, 0.628 `category_rules`, 0.484
  `random_control` over the 300 sampled pairs; recall@10 0.397, 0.200 and 0.060.
  `tfidf_char` reaches 0.962 mean percentile on `lookalike` pairs and 0.433 on
  `family_random`, where `category_rules` is higher at 0.490. The two informative
  baselines share 0.284 of their top 10.
- Validation: 19 new tests (n-grams, product text, TF-IDF and cosine, rule filters
  and nutrient distance, seeded control, ranking order and tie break, percentile,
  AUC ties; committed report reproducible under reversed row order, every sampled
  and pilot pair ranked once, ranks inside their pool, pool equal to the family
  and partition minus the own unit, text similarity separating lookalike from
  unrelated pairs, control near 0.5, label section counts and declared source,
  recorded input versions) pass with the other 81. `run_baselines.py --verify`
  and every earlier verification pass locally. CI gained the baseline
  verification; its remote result is not known at commit time.
- Limitations: the frozen-encoder baseline of `docs/PIPELINE.md` is not
  implemented, so step 6 is not complete. No baseline was trained and no human
  label exists, so a high percentile reflects the sampling strategy rather than
  substitutability. The pilot label section rests on 2 unacceptable and 9
  ambiguous model-drafted labels and proves nothing about quality. The rule
  baseline reads three nutrients only; it uses no label, allergen or dietary tag.

### 2026-11-27 — Annotation pairs inside the partitions (step 4)

- Added `basket/pairs.py`, `scripts/build_pairs.py` and `data/pairs.json`
  (`pairs-v1`): 300 unlabeled Label Studio tasks in the step-4 review form. Each
  family gets 60 pairs in train and 20 in validation and test. Both sides are
  eligible groups of one family in one partition and in different split units.
  Calibration groups are excluded.
- Each budget splits over three sampling strategies: `lookalike` (name-token
  Jaccard of at least 0.4, highest first), `brand_variant` (shared brand entry,
  Jaccard below 0.4) and `family_random` (no shared brand, Jaccard below 0.4).
  A seeded SHA-256 of the pair id orders the last two and breaks ties in the
  first. No group is used more than three times per family and partition.
- Moved `brand_tokens` from `scripts/inspect_aliases.py` to `basket/comparable.py`
  so the pair sampler reads it without importing a script;
  `data/alias_report.json` and `data/partitions.json` are byte-identical after
  the move.
- Validation: 12 new tests (representatives, Jaccard, strategy rule, deterministic
  and capped selection, no pair inside one split unit; committed file reproducible
  under reversed row order, one partition and two units per pair, no calibration
  or ineligible group, unique pair ids with the barcodes in order, review-form
  fields present and no label, counts against the budgets, strategy against the
  recorded similarity) pass with the other 69. `build_pairs.py --verify`, the
  partition, alias, pilot and catalog verifications and both raw audits pass
  locally. CI gained the pair verification; its remote result is not known at
  commit time.
- Limitations: no pair carries a label, so step 4 is not complete. A strategy
  records how a pair was sampled and is not a label. The pairs rest on the
  unreviewed alias links behind the partitions. Sampling uses name tokens and
  brand strings only; no ingredient or nutrient evidence enters the selection.

### 2026-11-27 — Product partitions frozen (step 5, first part)

- Added `scripts/freeze_partitions.py` and `data/partitions.json`
  (`partitions-v1`). Eligible groups joined by any alias link, including the 12
  cross-brand links, form one split unit: 1,408 units from 1,556 groups. Units
  holding a pilot group are `calibration` (72 units, 77 groups, which covers the
  five aliases). Within each family the other units are ordered by a seeded
  SHA-256 and sliced 15% test, 15% validation, rest train: 200, 200 and 936 units.
- `scripts/inspect_aliases.py` now exposes its same-brand pair iteration for reuse;
  `data/alias_report.json` is byte-identical after the change.
- Validation: 8 new tests (transitive units, deterministic assignment and shares;
  committed file reproducible under reversed row order, every eligible group in
  exactly one single-family unit, no alias link across partitions, calibration
  equal to the units holding pilot groups, counts and shares per family) pass with
  the other 61. `freeze_partitions.py --verify`, the alias, pilot and catalog
  verifications and both raw audits pass locally. CI gained the partition
  verification; its remote result is not known at commit time. Remote CI was
  observed passing for the earlier commits `68d92f8` (run 45791717131) and
  `d8d2ff6` (run 45962893464).
- Limitations: no person has reviewed the alias links, so the units rest on
  unreviewed rules. Flavor variants of one brand with different names and
  ingredient texts are separate units; 107 same-brand group pairs with a name
  Jaccard of at least 0.6 cross train and test. Renamed products with different
  brand entries and ingredient texts are not detected. Splitting is stratified by
  family only, not by language or brand. A pure-Python hash order was used
  instead of scikit-learn group splitting. No pair, triplet or label was created,
  so step 5 is not complete.

### 2026-11-26 — Model-drafted pilot labels and reported human review (step 4)

- Reported by Joan on 2026-11-26: two people went over the 36 pairs and their
  labels coincide with the model's on every pair. This is recorded as reported.
  The repository holds no export from either reviewer, their identifiers are not
  recorded, it is not recorded whether they labeled before seeing the model's
  labels, and `scripts/review_agreement.py` has not been run on human exports.
- `data/pilot_review_model.json` holds one label and reason for each of the 36
  pilot pairs, written by an AI model (Claude Fable 5.2 through the Cursor agent)
  from the context, names and ingredient texts. Each annotation records that
  provenance in `completed_by`. The file uses the full-JSON export structure, so
  `scripts/review_agreement.py` can compare it with a human reviewer's export.
- Result: 25 acceptable, 9 ambiguous, 2 unacceptable. Five of the nine ambiguous
  pairs are plant-based milks, mostly canned cooking coconut milk as the original.
  Pair `…/8850813507010/8850367100019` (two “Kokosmilch” products) is marked
  “possible duplicate”.
- Validation: the file passes `parse_review` with no errors (36 pairs, one label
  and a nonempty reason each). No agreement was computed; there is no second review.
- Limitations: the label file is a model's review, not a human export. Until the
  two reviewers' own exports or a signed-off record are added, the human review
  rests on the report above and no measured agreement figure exists. The model
  had seen brand strings for a few of these products during the alias inspection.
  Step 4 stays in progress. Committed on 2026-11-27; no runtime code changed.
- Finding for scale-up: six of the nine ambiguous pairs arise because the original
  does not fit the stated use (three cooking coconut milks and a nata de coco soft
  drink among plant-based milks, two drinkable yogurts). Eligibility by category
  tag admits these products, so pair sampling needs a format check first.

### 2026-11-26 — Near-duplicate alias proposal (preparation for step 5)

- Added `scripts/inspect_aliases.py` and its output `data/alias_report.json`.
  Among eligible groups of one family it links groups that share a brand entry
  and have the same normalized name (48 group pairs), the same ingredient text of
  at least 40 normalized characters (94) or a name-token Jaccard of at least 0.8
  (51). Connected groups form 81 proposed clusters and 1,418 split units.
- Not linked: 212 same-name pairs with no shared brand entry (15 groups are
  named “Lait de coco”). Listed for a human decision without merging: 12
  identical-ingredient links between different brands.
- Calibration: five reserved groups have one alias each outside the reservation,
  for example “Choco Krispies” under `Kellogg's` and under `Kellogg's, Choco
  Krispies, …`. No pilot pair joins two linked groups, so the pilot is unchanged.
- Validation: 9 new tests (linking rules on synthetic groups; committed report
  reproducible under reversed row order, clusters disjoint and single-family,
  counts consistent, calibration aliases derived from clusters) pass with the
  other 52. `inspect_aliases.py --verify`, the pilot and catalog verifications and
  both raw audits pass locally. CI gained the report verification; its remote
  result is not known at commit time.
- Limitations: no person has reviewed the clusters. Merging is transitive and
  errs toward larger units: flavors of one line that declare the same ingredient
  text (“arôme naturel”) are joined, as in the Yop cluster. Flavor variants with
  different ingredient text mostly stay separate; 213 same-brand pairs sit at
  Jaccard 0.7 and 355 at 0.6. Renamed products with different brand entries and
  different ingredient text are not detected. `group_id` and the catalog are
  unchanged and no partition is frozen. Step 5 status is unchanged.

### 2026-11-26 — Review validation and agreement report (step 4)

- Added `scripts/review_agreement.py`. It reads two full-JSON Label Studio exports,
  joins them on `data.pair_id` and refuses to compute agreement unless both hold
  all 36 pairs with one submitted annotation, one label from the form and a
  nonempty reason, with task data matching the task file. It reports identical
  decisions, the 3×3 label table, Cohen's kappa, per-family counts, disagreements
  with both reasons and the pairs marked “possible duplicate” with their group IDs.
  It writes no final label; adjudication stays a human record.
- Control names and labels are read from `docs/annotation_form.xml`. The export
  structure was checked against the Label Studio export documentation.
- Validation: 8 new tests with synthetic in-memory exports (complete review, ten
  kinds of incomplete or invalid task, other export formats, kappa against a
  hand-computed value, report contents, command behavior) pass with the existing
  44. Remote CI for this commit is not known at commit time.
- Limitations: not run on a real Label Studio export, because no human review
  exists yet. Step 4 status is unchanged. No labels are stored in the repository.

### 2026-11-26 — Pilot committed after revalidation (step 4)

- Committed the 2026-11-24 pilot files unchanged. Step 4 status is unchanged:
  human reviews are still pending.
- Local validation repeated before committing: 44 tests passed, the pilot and
  comparable catalog verified against a rebuild, both raw audits were unchanged.
  Remote CI for this commit is not known at commit time.
- The 2026-11-10 risks document and the earlier document moves under `output/`
  remain uncommitted in the working tree; only the status entry is versioned.

### 2026-11-24 — Substitution annotation pilot (step 4)

- Prepared 12 directed pairs per family for the three benchmark uses. The 72
  eligible product groups cover 11 source languages. The blind review form
  requires a decision and a reason. Human labels and agreement are pending.
- Reserved calibration groups before pairing. Exclude those groups and their
  aliases from future model partitions and the separate 30-request benchmark.
  Step 5 remains open. Broader near-duplicate review is pending.
- Local validation: 44 tests passed, both raw audits passed, the committed
  coverage report matched and the comparable catalog and pilot rebuilds verified.
  The review form's structure and field bindings were checked locally. Live Label
  Studio import and remote CI have not been run for this change.

### 2026-11-10 — System risks and component status document

- Added the Session 2 risk and component handoff: four testable questions and the
  real, planned stub or pending status of all 13 steps. The two proposed stubs are
  not integrated. No implementation step advanced.
- Validation: checked the contents against the repository and classroom worksheets;
  verified all 13 entries and visually reviewed the one-page Word render.
  Runtime tests were not needed for this document-only addition.
- Next implementation task remains step 4: define annotation rules and prepare
  the first independently reviewed pilot pairs.


### 2026-11-04 — Comparable catalog rebuilt with the expansion (steps 2–3)

- `scripts/build_catalog.py` and `basket/catalog.py` now load the base snapshot and
  `data/catalog_expansion.jsonl.gz` together, verify each against its manifest,
  require the same revision and keep the first occurrence of a barcode (0 duplicate
  codes dropped). Records carry `source_snapshot`; the Parquet manifest lists both
  sources; the report adds rows/eligible per source, distinct eligible groups per
  family and per-family Agribalyse versions.
- Rebuilt `data/catalog.parquet` (13,966 rows, 4.0 MB), report and manifest.
  Coverage went from 142 eligible / 141 groups to 1,684 eligible / 1,556 groups;
  per family see “Available evidence”. Family definitions and eligibility rules
  are unchanged.
- Validation: 40 tests pass (step-1 loader test now derives the expected row count
  from the expansion manifest); `build_catalog.py` then `--verify` passed;
  `audit_data.py` with and without `--catalog` unchanged; base snapshot checksums
  unchanged. Remote CI for this commit is not known at commit time.
- Assessment: the expanded catalog is a practical basis for a first annotation
  pilot in all three families. Eligibility proves data completeness, not that any
  two products are substitutes. Unresolved: language and brand concentration
  described above; the step-1 app displays expansion products but still reads raw
  rows rather than `catalog.parquet`.

### 2026-11-04 — Family-targeted expansion of the raw catalog (return to step 2)

- Added `scripts/expand_catalog.py`. Probed the pinned `food.parquet` footer first:
  4.3 GB, 2,068 row groups of 963–1,024 rows ordered by barcode, so no category
  layout can be exploited. Phase 1 scans only `categories_tags`,
  `product_quantity_unit` and `environmental_score_score` for every row group
  (28.6 MB compressed) to locate candidates of the three families with a recorded
  g/ml unit and a numeric score. Phase 2 reads the full selected fields for the
  row groups richest in candidates of families still below 100 distinct eligible
  groups, in deterministic waves of 8, within a budget of 200 row groups
  (about 1.3 MB each). Both phases cache per row group under `data/cache/`.
- Outcome: 16 row groups read (26.2 MB), 1,678 candidate rows saved to
  `data/catalog_expansion.jsonl.gz` (2.8 MB) with
  `data/catalog_expansion_manifest.json` (revision, fields, criteria, wave log,
  byte estimates, sha256). Stop reason `target_reached` after two waves. The
  database-wide scan counted 14,406 yogurt, 10,923 breakfast-cereal and 3,348
  plant-based-milk candidates in 1,940 row groups. No code overlapped the base
  snapshot; the 12 historical row groups were skipped.
- Validation: 8 new tests (candidate rule, deterministic wave choice, eligibility
  reuse, committed expansion provenance/overlap/field checks, historical checksums)
  pass with the existing 32; `audit_data.py` with and without `--catalog`
  unchanged; base snapshot files not modified. Remote CI not known at commit time.
- Limitation: density-first selection concentrates on a few GS1 prefixes and
  manufacturers (French yogurt ranges, Kellogg's UK, Alpro Belgium); the expansion
  is mostly French-language. The next commit consumes the expansion in the
  comparable catalog and reports coverage per family and distinct groups.

### 2026-11-04 — Comparable catalog (step 3)

- Added `basket/comparable.py`: HTML/entity/allergen-marker cleaning that keeps
  every source language, per-100 nutrient extraction from the source `100g` key
  (verified to be grams even when the display unit is `mg`), plausibility bounds
  (0–100 g, 0–900 kcal) that set values to missing and record them, comparison
  unit from the recorded product unit only, environmental score in the fixed `fr`
  context with `world`, grade, Agribalyse version and `missing_key_data` kept,
  family assignment by category tags, Unicode-aware name+brand grouping, ordered
  exclusion reasons and a per-family minimum of 20 eligible products.
- Added `scripts/build_catalog.py`: writes `data/catalog.parquet` (3.3 MB, 12,288
  rows, 40 columns), `data/catalog_report.json` and `data/catalog_parquet_manifest.json`
  with a content hash over canonical record JSON; `--verify` rebuilds and compares.
  CI runs the verification. Pinned pandas 3.1.0 and pyarrow 26.0.0 in
  `requirements-app.txt`.
- Selected families after measuring coverage: yogurts, breakfast cereals and
  plant-based milk alternatives (matches the Session 2 benchmark plan). The report
  also lists seven candidate families that were not selected.
- Validation (local, Python 3.13 venv): 12 new unit tests pass with the existing 20;
  `build_catalog.py` then `--verify` passed; both `audit_data.py` checks unchanged.
  Found and fixed a grouping bug during review: non-Latin names (Cyrillic, Greek,
  Arabic) had collapsed into one 34-product group. Remote CI for this commit is
  not known at commit time; CI passed for the step-1 commit `1ee166a`.
- Limitations: the step-1 app still reads the raw snapshot; `sugars > carbohydrates`
  in 35 raw products is not flagged; mixed Agribalyse versions and `missing_key_data`
  are recorded, not resolved; near-duplicate detection uses exact normalized
  name+brand, so renamed variants are separate groups.

### 2026-10-28 — Work 3 benchmark plan

- Added `output/Session2/group_6_work_3_benchmark.docx`: a one-page English plan
  with a 30-request primary metric, held-out product groups, reviewer criteria and
  a category/score baseline. Step 12 remains unimplemented; no cases are scored.
- Raw-data screen found 93 yogurt, 29 breakfast-cereal and 20 plant-based milk
  alternative records with ingredients, g/ml product units, all three target
  nutrients and numeric `environmental_score_data.scores.fr`; these are not
  normalized eligibility counts. Family viability must be checked in step 3.
- Added the user's concrete-writing and restrained-formatting preference to AGENTS.md.
- Validation: checked raw counts; rendered and visually reviewed the single-page
  Word document; verified editable text and no tables. Runtime tests not needed.
- Preserved the user's existing document moves/edits and Word lock files without
  staging them. Next implementation task remains step 3.


### 2026-10-28 — Basket input flow and validation (step 1)

- Added `basket/models.py` (Pydantic v2): `Unit` (`g`, `kg`, `ml`, `l` with exact
  canonical conversion), `ProductRef` with raw availability flags, `BasketItem`
  (positive finite quantity, lock flag, unit-basis check against the recorded
  catalog unit, `unit_basis` verified/unverified), `Preferences` and
  `NutritionalConstraints` as declared-only fields, `Basket` (≥1 item, unique
  products, `max_substitutions ≥ 0`, catalog revision and checksum) and
  `build_basket`, which reports every unknown barcode and invalid value at once.
- Added `basket/catalog.py`: verified snapshot loading, exact barcode lookup and
  case-insensitive name/brand search; no cleaning or inference of source values.
- Added `app/streamlit_app.py`: search or barcode selection, product evidence
  display, quantity/unit/lock entry, change limit, preference and constraint fields,
  basket table with lock toggles and removal, JSON output and download. The UI
  states that recommendations and constraint checks are not implemented.
- Added `requirements-app.txt` (pydantic 2.14.1, streamlit 1.66.1); CI now installs
  it before the unit tests. Updated README and pipeline status text.
- Validation (local, Python 3.13 venv): 20 unit tests pass (4 existing data checks,
  13 model/catalog checks, 3 headless `AppTest` runs of the Streamlit screen);
  `scripts/audit_data.py` and `--catalog` unchanged against the committed report;
  manual browser run of the app: search “yogurt”, add 100 g, build basket, observed
  the unverified-unit warning, success message and JSON. Remote CI for this commit
  is not known at commit time.
- Limitations: no nutrient values, eligibility or recommendations in the basket;
  preferences and constraints are stored, not checked; search is substring-only;
  names keep raw source text (HTML entities are unescaped only for display).

### 2026-10-28 — Work 2 walking skeleton worksheet

- Added `output/word/group_6_work_2_walking_skeleton.docx`: an English Group 6
  sprint plan with proposed workstreams, a real/stub log, risks and acceptance criteria.
- Records Level 1 (data in hand) as the current position and Level 2 as the sprint
  target. Planned stubs and ownership are not presented as completed or agreed work.
- Validation: rendered and visually reviewed both pages; verified two editable tables.
  Runtime tests were not needed for this document-only change.
- No implementation step advanced. Next implementation task remains step 1.


### 2026-10-28 — Editable Work 2a Word document

- Added `output/word/group_6_work_2a_stack_editable.docx`, preserving the English
  Group 6 stack table, provisional levels and unconfirmed experience fields.
- Reused the matching local Word content in a separate editable copy; preserved
  the existing untracked Word file. No pipeline step advanced.
- Validation: confirmed the editable 11-row table, rendered and visually reviewed
  the single-page document. Runtime tests were not needed for this format change.
- Next implementation task remains step 1.


### 2026-10-28 — Work 2a stack PDF

- Added `output/pdf/group_6_work_2a_your_stack.pdf`: a one-page English stack table
  for Group 6, covering components, tools, levels, prior use and alternatives.
- Levels 2-3 are provisional estimates requested by the user. Prior team experience
  remains unconfirmed; coaching priorities are conditional on the team's review.
- Validation: rendered and visually reviewed the PDF; checked one-page layout and
  extracted text. Runtime tests were not needed for this document-only addition.
- No pipeline step advanced. Next implementation task remains step 1.


### 2026-10-28 — Shared contributor workflow

- Added root contributor instructions and this shared status tracker; linked both
  from the README and aligned the pipeline's implementation order with steps 1–13.
- Corrected the earlier acquisition-step numbering. No implementation step advanced.
- Validation: documentation links, roadmap numbering and `git diff --check` checked.
  Runtime tests not run for this documentation-only change. Remote CI for this
  commit is not yet known at commit time.
- Next: step 1 input definition and validation; step 3 follows completed step 2.

### 2026-10-28 — Raw catalog acquisition (step 2)

- Added expanded source fields, revision/field-scoped caches, historical-field
  verification, coverage reporting and regression checks.
- Validation: clean dependency installation, download, cached reproduction,
  historical and expanded integrity checks, four regression tests and remote CI
  passed for commit `2ecf444`.
- Remaining: normalization and eligibility; no comparable pairs or recommendations.
