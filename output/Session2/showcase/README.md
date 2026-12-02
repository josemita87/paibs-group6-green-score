# Group 6 · 2 December tool expo

Start in the repository root with Python 3.12. Install once before class and run locally.

```sh
python -m pip install -r requirements-app.txt
python -m streamlit run app/streamlit_app.py
```

Open **Open breakfast comparison** below the green banner, or **Breakfast** in the top bar. The laptop needs internet for product photos. The first screen also supports free-form barcode and basket entry. The comparison page uses its own editable three-slot basket. After installation, the demo uses local catalog data and stored embeddings. The [narrated video](demo.mp4) reproduces the default walkthrough.

## A ten-minute turn

| Time | Host and visitor |
|---|---|
| 0–1 min | Ask the visitor which breakfast item they would keep. Explain that the goal is a better published product score within a small change budget. |
| 1–3 min | Start with 40 g muesli, 200 ml rice drink and 125 g raspberry yogurt. With one swap, Organic Rice (66) becomes Boisson de riz (94). The equally weighted mean increases by 9.3 points. |
| 3–5 min | Let the visitor lock the rice drink. The cereal now changes from Muesli bio nature (75) to Krounchy Nature (99). Read the nutrient totals. Would that still be acceptable for their breakfast? |
| 5–6 min | Set maximum swaps to zero; all three products stay. In nutrient limits enter a 999 g protein minimum. The app explains that the shortlist is infeasible. Clear the limit before the next turn. |
| 6–8 min | Let the visitor change a product or portion. Open product evidence to see the barcode, ingredients, Agribalyse version and any missing-data warning. Ask whether the evidence changes their decision. |
| 8–10 min | Ask what made one swap acceptable or unacceptable, which constraint was missing, and what they would need to trust the score. Record the observed action and their words. Reload a fresh session for the next visitor. |

## What runs at the table

The demo retrieves neighbors from 924 training-partition representatives across three families. This keeps the held-out pilot separate. It excludes flagged formats and cross-unit, cross-version and same-split-unit candidates. A frozen multilingual encoder ranks by cosine; the three nearest are examined and only strictly better France scores enter the search. Keeping each original is always an option. Up to 64 combinations are enumerated. The app maximizes the sum of the three product scores, with fewer changes winning a tie. Nutrient totals scale with portion; the environmental index weights each product equally. It measures neither emissions saved nor price.

All displayed products, index values, rankings and totals are calculated from committed data. The preset is a chosen teaching example. The full production workflow is incomplete: no fine-tuned model, validated acceptance threshold, store stock, price or allergy assessment. The free-form input screen records preferences separately. Exact enumeration works for three small shortlists; larger baskets motivate a dedicated solver.

## Evidence to take forward

Record feedback after each actual visit. Run `python scripts/log_feedback.py` between visitors: it asks for the task, the observed action, the visitor's own words, whether they accepted the swap, the implication and the change to test, then appends one row to [peer-feedback.csv](peer-feedback.csv). It asks for no name and stores none. `python scripts/log_feedback.py --list` shows what is recorded. Commit the file after the session. Team peer review is a separate in-class activity. Add actual outcomes to the report after the expo.

The [pilot](benchmark/README.md) freezes 30 requests. Its labels and success rates remain pending. The [report draft](report-draft.docx) compiles the work to date. Final Report and Demo Video open on 3 December. On 18 December eCampus displays 23:56 for the video and 23:58 for the report. One team member submits each item. The draft uses the official course template. Complete the firsthand observations, team reflections and actual submission date before uploading.

### Trying your own breakfast basket

In the shop, add one eligible cereal, one plant drink and one yogurt. Click
**Optimize my basket** to carry their portions, product locks, swap budget and
nutrient limits into the breakfast demo. The handoff requires an exact catalog
barcode for each slot. A message explains unsupported products or dietary
preferences.

Open **Compare swap budgets** to see the best reachable mean score and nutrient
totals for zero through three allowed swaps. Decline a suggested replacement to
rerun the comparison without that pair, or restore declined swaps to reset the
shortlist. If the basket is infeasible, the demo offers a single nutrient-limit
change only when it can satisfy every other active limit at the selected budget.
