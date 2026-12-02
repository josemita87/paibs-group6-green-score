# Log slide — Group 6, Basket Optimizer

Session 3 asks for one slide that guides the spoken log: scope, risks and rules,
milestones and the smoke test. Every number below comes from the repository.

## What we are building

We are building a breakfast basket comparison for a shopper so they can raise the
published France-context environmental score of three products while keeping a
locked favourite and staying inside their nutrient limits.

## Scope

In scope: yogurts, breakfast cereals and plant-based milk alternatives, three
slots, locks, a maximum number of swaps and whole-basket protein, sugar and salt
limits. The catalog holds 13,966 products from the pinned Open Food Facts revision
`89cfb571db20b1f1b246f27cab71837fc96225b1`, of which 1,684 are eligible in 1,556
groups.

Out of scope this cycle: price, retailer stock, allergy assessment, emissions
estimates and a general-purpose solver. We dropped price and stock because no
retailer source was verified.

## Real and faked

The products, scores, nutrient totals, rankings and the search are real and
computed from committed data. The opening basket is a chosen teaching example.
No substitution model has been fine-tuned; the demo ranks with a frozen
`paraphrase-multilingual-MiniLM-L12-v2` encoder whose weights were never updated.

## Decisions that changed the project

| Date | Decision | Effect |
|---|---|---|
| 28 Oct | Drop Green-Score regression, move to basket substitution | Score regression lost to the category baseline: 15.87 against 12.69 mean absolute error |
| 27 Nov | Freeze product partitions before step 4 finishes | Every later annotation pair is built inside one partition |
| 1 Dec | Run the expo on the frozen baseline | Independent labels are not ready; step 7 stays open |
| 2 Dec | Add an optional original-protein floor | With the drink locked, protein fell from 7.00 g to 5.97 g; the floor raises it to 13.88 g |

## Bottleneck

Independent human labels. Three baselines rank the recorded candidate inside its
family and partition: character TF-IDF reaches 0.3967 recall at ten, the frozen
encoder 0.2967, category rules 0.2000 and a seeded random control 0.0600. These
are rank statistics against our own sampling, not substitution accuracy. The
simplest text method currently ranks best, and we report that rather than hide it.

## Risks and the rule for stopping

The worst failure is a swap that looks plausible and does not work at breakfast.
The held-out pilot freezes 30 requests and produces 54 blinded pairs. Until two
reviewers score them, we show the tool and claim no acceptance rate. If fine-tuning
later fails to beat both baselines on those 30 requests, we keep the simpler
baseline.

## What a visitor sees

Section 3 opens with the points gained and a histogram of every eligible product,
with the basket marked before and after, so the gain is read against the catalog.
Section 4 draws one map per slot: every product of that family placed around the
one in the slot, at its cosine distance from it, with the shortlisted products
numbered. Visitors can decline a swap, and the map then drops it. The map is what
makes the retrieval visible; the distance is the ranking quantity and the
direction only spreads the dots apart.

Section 5 widens that to the whole catalog: all 924 displayed products as one
dot each, on the plane through the three family averages, with an arrow from the
original product to the suggested one. 96.32% of products have their nearest
neighbour in the same family, though the encoder was given only the product name
and the ingredient text. Section 6 maps the countries the products are tagged
with and prints a code per product, so a visitor's phone opens it from the
screen.

## Milestones

| Date | Done when |
|---|---|
| 2 Dec | Visitors use the tool at the expo and their feedback is recorded in `peer-feedback.csv` |
| Before 18 Dec | Two reviewers score the 54 blinded pairs and the success rates are adjudicated |
| 18 Dec | Demo video and final report submitted on eCampus |

## Smoke test

`python scripts/smoke_showcase.py` looks up the demo rice drink, compares a 200 ml
portion, confirms the score rises and confirms that a lock keeps the original. The
full suite runs 207 tests. Both passed on the merged code on 2 December. An
outside-team launch from a clean checkout has not been observed; ask a visitor to
do it today and record the first blocker.
