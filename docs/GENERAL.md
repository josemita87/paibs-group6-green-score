# Any basket: general catalog, climate receipt and API

This extension takes the optimizer beyond the three breakfast families. It adds no
step to `docs/PIPELINE.md` and changes none of the pinned step 3–6 artifacts:
it reads them and writes its own files next to them.

## What it adds

| Piece | Files | What it does |
|---|---|---|
| General catalog | `basket/general.py`, `scripts/build_general_catalog.py`, `data/general_catalog.parquet`, `data/general_catalog_report.json` | 2,179 product groups in 26 aisles (meat, fish, cheese, legumes, bread, snacks, sauces, drinks, ready meals, breakfast). 1,139 are outside the breakfast families. |
| Two more datasets | `scripts/fetch_impact_data.py`, `data/agribalyse_synthese.csv`, `data/open_prices.json` and their manifests | ADEME Agribalyse synthesis table (water, land use, EF score per kg) and Open Prices shelf prices. |
| Retrieval | `scripts/encode_general.py`, `data/general_embeddings.npy` + manifest | The same pinned frozen encoder as step 6 (`paraphrase-multilingual-MiniLM-L12-v2`, revision `e8f8c21`), int16 vectors, cosine within one aisle and unit. |
| N-item optimizer | `basket/optimizer.py` | Exact CP-SAT model (OR-Tools): one choice per position, locks, swap budget, sugar/salt maxima, protein floor, cost limit, rejected swaps. Objective: highest published score, or lowest kg CO2e. |
| Climate receipt | `basket/receipt.py`, `app/pages/2_Any_basket.py` | kg CO2e before/after split by life-cycle stage, a yearly figure for a weekly shop, water and land use, cost where known, nutrients, and the reason for each swap. |
| HTTP API | `api/main.py`, `requirements-api.txt` | `GET /health`, `/aisles`, `/products`, `/products/{code}`, `/products/{code}/alternatives`; `POST /baskets/optimize`. Interactive docs at `/docs`. |

## Data and joins

- **kg CO2e per kg** is the Agribalyse block that Open Food Facts attaches to each
  product (`environmental_score_data.agribalyse.co2_total`, with the six stage
  values). It is already in the pinned raw snapshot, so it shares the catalog's
  revision.
- **ADEME synthesis** (`agribalyse-31-synthese`, Licence Ouverte 2.0) is joined on
  the CIQUAL code in that block: 2,168 exact matches, 10 after dropping an OFF
  variant suffix such as `_1`, 1 unmatched. A cross-check of the two CO2 values:
  for products tagged Agribalyse 3.2, 1,853 of 2,127 agree within 0.005 kg CO2e/kg
  (median difference 0); for the 51 tagged 3.1.1 none do (median 0.13), since the
  OFF value comes from another version. The receipt uses the OFF value
  throughout, so every product is scored with the version it was tagged with;
  water and land use come from ADEME 3.1.
- **Open Prices** (ODbL) is pinned to Hugging Face revision `ce52f76`. Of 2,786
  price rows for catalog barcodes, 2,228 are kept (regular EUR price of one item,
  no duplicates, 0.05–200 EUR/kg). 569 barcodes have a price; 317 of the 2,179
  catalog groups do. The 86 MB source stays in `data/cache/` (not committed);
  `--verify` rebuilds the extract from it when present.
- Groups that step 5 placed in the calibration, validation or test partitions are
  left out (553 rows), so the held-out benchmark never feeds this demo. Only the
  three breakfast families are in `data/partitions.json`, so this hold-out covers
  the breakfast aisle alone. The other 23 aisles have no partition and therefore
  no held-out set: nothing here may be used to measure retrieval outside
  breakfast without first splitting those aisles.

## What these numbers cannot tell you

- Agribalyse gives a **category average**, not a measurement of a brand. Two
  products mapped to the same Agribalyse food have the same kg CO2e per kg. Most
  savings therefore come from changing product type (ham to sausage meat,
  emmental to camembert), and the receipt says so on each line.
- **Similarity** inside the new aisles has not been reviewed by anyone. The only
  human-facing evaluation of the encoder is the breakfast benchmark, where it did
  not beat TF-IDF on recall@10. A retrieved alternative can be a poor substitute
  for its use (sausage meat is not sliced ham); the "Not for me" button and
  locks are there for that, and they are recorded only in the session.
- **Prices** cover a minority of products, mostly French shops in 2024–2025. The
  cost limit holds over the whole basket: a position keeps its original product
  whenever the cost change cannot be computed, because the original or the
  alternative has no price. The limit is therefore honest about the total, at the
  price of a smaller set of alternatives while it is on.
- **Climate objective** can raise other impacts: in the example basket water use
  goes up while CO2e goes down. The receipt shows both rather than a single score.
- The yearly figure multiplies one basket by 52. It is a scale, not a forecast.
- `ml` is counted as `g` for kg CO2e per kg and EUR per kg.

## Run

```bash
python scripts/fetch_impact_data.py --verify
python scripts/build_general_catalog.py --verify
python scripts/encode_general.py --verify
streamlit run app/streamlit_app.py           # then "Any basket" in the top bar
uvicorn api.main:app --reload                # needs requirements-api.txt; docs at /docs
```

Rebuilding from scratch: `python scripts/fetch_impact_data.py` (network),
`python scripts/build_general_catalog.py`, then `python scripts/encode_general.py`
(needs `requirements-model.txt`). The catalog and the embeddings are read once per
process and cached, so restart the server or the app after a rebuild.

Example request:

```bash
curl -s localhost:8000/baskets/optimize -H 'content-type: application/json' \
  -d '{"items":[{"code":"3302740048715","quantity":200},{"code":"3700566466315","quantity":500,"locked":true}],"objective":"climate"}'
```
