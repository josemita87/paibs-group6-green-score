# Open Food Facts data attribution

Source: Open Food Facts — https://world.openfoodfacts.org/
Dataset: https://huggingface.co/datasets/openfoodfacts/product-database
The compressed JSONL files are selected snapshots, not the full database.
See `data/manifest.json` for the historical sample and `data/catalog_manifest.json`
for the expanded raw catalog, including revision and checksums.

The Open Food Facts database is provided under the Open Database License (ODbL): https://opendatacommons.org/licenses/odbl/1-0/
Individual contents are under the Database Contents License: https://opendatacommons.org/licenses/dbcl/1-0/
Preserve the relevant attribution and licence when reusing or redistributing the data. No product image binaries are included.

The data licence does not imply endorsement of this prototype by Open Food Facts. The prototype's suggestions are not official OFF scores or verified corrections.

# Open Prices

Source: Open Prices by Open Food Facts — https://prices.openfoodfacts.org/
Dataset: https://huggingface.co/datasets/openfoodfacts/open-prices, revision
`ce52f767e6472118c10fc88ca9b4a9c540d1c388`. Licence: ODbL. `data/open_prices.json` is
a derived per-barcode extract; `data/open_prices_manifest.json` records the rules
and checksums. The full source file is not committed.

# AGRIBALYSE (ADEME)

Source: ADEME, AGRIBALYSE — Synthèse, https://data.ademe.fr/datasets/agribalyse-31-synthese
Licence: Licence Ouverte / Open Licence 2.0 (Etalab). `data/agribalyse_synthese.csv`
is an unmodified copy of the table; `data/agribalyse_manifest.json` records its source
and checksum. The Agribalyse values attached to products inside the Open Food Facts
snapshot remain under the Open Food Facts terms above.
