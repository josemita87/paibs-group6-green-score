# Final demo video: script and shot list (about 4 minutes)

Record the screen at 1280 × 800 or larger, browser zoom 100%. Start the app from
the repository root with `python -m streamlit run app/streamlit_app.py` and, for
scene 6, `uvicorn api.main:app` in a second terminal. Every number below comes
from the committed data and was reproduced on 16 December 2026; if a number on
screen differs, say the number on screen.

The narration is a suggestion. Say it in your own words.

| # | Time | Screen | Narration |
|---|---|---|---|
| 1 | 0:00–0:20 | Shop home page | "Basket Optimizer suggests greener swaps for a grocery basket. It uses real Open Food Facts products, explains every number, and never changes more than the shopper allows." |
| 2 | 0:20–0:55 | Breakfast page, default basket (muesli 40 g, rice drink 200 ml, yogurt 125 g), one swap allowed | "We started with breakfast. With one swap the rice drink moves from 66 to 94 and the basket mean rises 9.3 points. If I lock the drink, the swap moves to the cereal instead. Alternatives are retrieved with a multilingual sentence encoder over names and ingredients." |
| 3 | 0:55–1:25 | Shop: type barcode `3302740048715` (Jambon), add to basket, click **Optimize my basket** | "Real baskets are not only breakfast. A basket with ham now goes to the any-basket optimizer: 2,179 product groups in 26 aisles, from cheese and legumes to snacks and drinks." |
| 4 | 1:25–2:30 | **Any basket**, click **Load the example basket**, objective *Lowest kg CO2e*, 3 swaps | "Here is a weekly shop of six products. Optimizing for climate, three swaps bring the basket from 4.30 to 3.81 kg CO2e, 11.4 percent, about 26 kg a year if bought every week. The receipt shows where the emissions come from, stage by stage, and what else changes: here water use goes up, so the shopper sees the trade-off. Each line says why a product was proposed and whether the saving comes from changing product type." |
| 5 | 2:30–3:00 | Tick **No extra cost where prices are known**, then click **Not for me** on the cheese line | "Prices come from Open Prices. With no extra cost allowed, only the swap without a price increase remains. If I reject a suggestion, the optimizer proposes the next one. The solver is OR-Tools CP-SAT, so the answer is exact for any basket size." |
| 6 | 3:00–3:25 | Browser at `http://localhost:8000/docs`, run `POST /baskets/optimize` with the example in `docs/GENERAL.md` | "The same engine is available as an HTTP API, so a retailer app or a shopping-list app could call it." |
| 7 | 3:25–3:50 | Breakfast page: switch **Ranking model** to *Fine-tuned (step 7)* | "We also fine-tuned the encoder with triplets: original, acceptable substitute, unacceptable substitute. On 77 held-out test triplets, scored once, it places the acceptable substitute closer to the original than the unacceptable one 92 percent of the time, against 64 percent for the frozen encoder and 60 percent for TF-IDF. Here, with the fine-tuned model, the same breakfast gains 12.7 points instead of 9.3, with more protein and less sugar. The labels it learned from are provisional drafts, so independent human review is the next step." |
| 8 | 3:50–4:10 | Repository page on GitHub | "Everything is reproducible: pinned data, manifests and CI that rebuilds every artifact. The main limits: Agribalyse gives category averages, not brand measurements, and substitute acceptability still needs independent human review." |

## Before recording

- Reload the page between scenes 2 and 3 so the basket counter starts at zero.
- On the any-basket page, make sure no product is locked before scene 4.
- Keep the mouse still while narrating numbers.
- Export as MP4 and keep it under the eCampus size limit.
