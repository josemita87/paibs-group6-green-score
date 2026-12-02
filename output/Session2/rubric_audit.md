# Hackathon 1 self-audit against the stated course criteria

Date: 2 December 2026, revised after pull requests 2, 3 and 4 were merged.
Author: Josep Cubedo, with assistance.

This checks the current repository against the criteria the course actually
states, in the syllabus and in the Session 1, 2 and 3 slides. Quoted text is
copied from those documents. Nothing here is an official mark.

## Where the criteria come from

The syllabus sets the weights: group project work 50%, peer review 25%, final
exam 25%. Inside the group half, the "Hackathon 1 deliverable (15%)" is "a working
technical prototype and supporting documentation".

Session 1 slide 8 names four deliverables: working demo, repository, decisions and
log. Session 3 slide 24 repeats them for 2 December and adds "Prepare one slide to
be use as a guide" for the logs.

Session 2 slide 4 gives the level ladder used in class.

## Technical minimums (Session 1, slides 9 and 12)

| Requirement, as stated | Evidence | Verdict |
|---|---|---|
| "Real use of AI, not a prompt with a UI" | Frozen `paraphrase-multilingual-MiniLM-L12-v2` encoder ranks candidates by cosine over our own indexed catalog; `basket/embeddings.py`, `data/frozen_embeddings.npy`. Section 4 draws the ranking per slot and section 5 draws the whole catalog, where 96.32% of products have their nearest neighbour in the same family although the encoder was never given the family | Met through the retrieval route, not the training route |
| "A model you trained or fine-tuned on the challenge data" | No weights were updated. `data/baseline_report.json` records `trained_on_labels: false` and `weights_updated: false` | **Not met.** Step 7 is not started |
| "Retrieval over your own indexed corpus (embeddings, vector search), with evaluation" | Retrieval exists. Evaluation is three baselines plus a random control over 336 pairs | Partly met: the evaluation has no human labels |
| "Several components integrated into one system" | Ingestion, catalog build, partitions, encoder, shortlist search, Streamlit interface | Met |
| "Version-controlled repository" | 58 commits, four merged pull requests, 207 tests, CI in `.github/workflows/checks.yml` | Met |
| "Commits from all members across weeks" | Non-merge commits on `main`: Joan 24, Adria 10, Josep 9, Natan 6, Teo 1. Josep merged pull requests 1 and 2, Natan merged 3 and 4. Three further commits are authored by Codex or by assisted preparation | Met for four members. **Teo has one commit** |
| "If we removed the AI and a rule with three conditions gives the same result, it is not a PAIBS project" | Category rules reach 0.2000 recall at ten; the frozen encoder reaches 0.2967; the random control reaches 0.0600 | Met against rules. See the exposure below |

### The exposure to name before a grader does

Character TF-IDF reaches 0.3967 recall at ten and beats the frozen encoder's
0.2967 on the same 300 pairs. The simplest text method currently ranks best.
Session 2 slide 18 states: "If your model does not beat a three-condition rule,
that is a result, not a failure." The same honesty applies here. Report the number,
state that name-overlap sampling favours a character model, and say what would
settle it: human labels and the fine-tuning of step 7.

## Level ladder (Session 2, slide 4)

| Level | "Done when" | State |
|---|---|---|
| 0 Idea | "One-line statement and system sketch exist" | Done |
| 1 Data in hand | "A filtered subset is loaded and you analyse it: know its gaps" | Done. `data/catalog_audit.json` records coverage and missing data |
| 2 Skeleton runs | "Input to output runs end to end, even with stubs" | Done. The breakfast page runs the full loop with no stub |
| 3 One part real | "Your key AI component is measured against a baseline" | Partly. The encoder is measured against rules, TF-IDF and a random control on rank statistics, and now against a category-score policy on the held-out pilot. Every pilot label is a model draft |
| 4 Shown | "Someone outside the team used it, feedback is logged" | Not yet. `peer-feedback.csv` holds only its header |

Session 2 slide 24 says: "Demo day (2 December): another team will use your tool.
That is level 4." Level 4 is reachable today and only today.

## Benchmark (Session 2, slides 18 and 21)

The course asks for one metric, an evaluation set of 20 to 50 hand-checked cases
fixed in advance, and a baseline, with the same set used for both.

`output/Session2/showcase/benchmark/` meets the design: seed 20261028 freezes 30
held-out requests, two policies produce 54 unique blinded pairs, and both use
identical numeric filters. `predictions.csv` records every row with the status
"awaiting independent labels".

The pilot now has a scored dry run. `Group6-Final-AI-Review.csv` labels all 54
pairs and `scripts/evaluate_showcase.py` reports 26 of 30 for the category-score
policy and 25 of 30 for the frozen encoder, each abstaining once.

Every one of those labels was written by a model. The sheet records the reviewer
as "Codex (AI draft)", the benchmark README calls it a dry run, and the script
output carries `independent_human_review: false`. Session 2 slide 7 permits this:
"Faking is fine when it is deliberate and declared." The same slide sets the
limit: "Faking your riskiest part is not." The team's own riskiest question is
whether two people agree on what makes a breakfast substitute acceptable, so the
dry run proves the pipeline and cannot answer the question.

What is missing is two people. Give two reviewers a blank copy of
`blind_review.csv`, run `python -m scripts.compare_benchmark_reviews a.csv b.csv`
and read the kappa, adjudicate the disagreements, then score the adjudicated
sheet. Until then, 26/30 may be quoted only with the words "AI draft" attached.

## Deliverables for 18 December

| Item | eCampus due | State |
|---|---|---|
| Hackathon 1: Video and materials | 18 Dec 23:59 | Not submitted |
| Demo Video | 18 Dec 23:56 | Not submitted. `demo.mp4` exists in the repository |
| Final Report | 18 Dec 23:58 | Not submitted. `report-draft.docx` fills the official template, version 0.9 |

The report draft leaves four places blank on purpose: the firsthand expo
observations, the team reflections, the peer discussion that Session 1 recorded
only as "discussing with Team 10", and the submission date.

## Priority order

1. Record visitor feedback at today's expo into `peer-feedback.csv`. Without it the
   team cannot claim level 4, and the slot does not come again.
2. Have two people score the 54 pairs and adjudicate. The tooling and a model dry
   run are in place; only the independent judgement is missing, and it is what the
   riskiest question asks for.
3. Get more than one commit from Teo. Natan now has six commits and merged pull
   requests 3 and 4, so the criterion is met for four of the five members. It is stated
   twice, in Session 1 slide 9 and Session 3 slide 24, and slide 24 asks for
   reviews as well as commits.
4. Decide whether to attempt step 7 before 18 December, and record the decision
   either way.
5. Fill the four blank places in the report and submit all three items.
