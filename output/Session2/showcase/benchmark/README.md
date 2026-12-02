# Held-out first-suggestion pilot

Regenerate with `python scripts/prepare_showcase_benchmark.py`. Seed 20261028 selects ten original split units per family in the frozen test partition. Use 100 g cereal or yogurt and 100 ml plant drink. No original was selected based on the availability of an improvement. Both methods consider the same eligible held-out family and unit, excluding the original split unit. The candidate must strictly raise the France score and preserve same-portion protein.

Category/score selects the highest published score, breaking ties by barcode. Frozen/cosine ranks by similarity instead. These policies produce 29 suggestions and one abstention each, with 54 unique pairs to judge. Here the numeric filter precedes ranking. The live demo instead looks at three training-pool neighbors and makes a whole-basket decision. The two exercises answer different questions.

Give two reviewers separate copies of **blind_review.csv** only. Independently enter acceptable, unacceptable or ambiguous plus the usage reason. Open **predictions.csv** only after collecting both sheets. Join on review_id, discuss disagreements and record the adjudicated label and reason. Count a success only for an acceptable first suggestion satisfying both numeric conditions. Each method's denominator is 30. Abstentions, unresolved cases and failed conditions score zero. Preserve the two original sheets. No human label or success rate has been recorded. Keep the held-out data out of model selection. Add the fine-tuned method only after training and validation decisions are fixed.

## Coordinator workflow

Give each reviewer only the unfilled sheet and usage instructions. After receiving
two separate completed CSV exports, run from the repository root:

    python -m scripts.compare_benchmark_reviews first.csv second.csv

Read the disagreement list, discuss the evidence and save an adjudicated copy.
Keep unresolved cases ambiguous. Preserve source fields and IDs on export.
Score the adjudicated copy with:

    python scripts/evaluate_showcase.py adjudicated.csv

The numerator is successful suggestions and the denominator includes every
request, including abstentions. In the published **AI draft dry run**, rules
score 26/30 and frozen cosine scores 25/30. Each abstains once. The judgments
come from one AI draft; independent human agreement and success remain pending.
GitHub Actions rebuilds ai-draft-score.json from the published CSV.
