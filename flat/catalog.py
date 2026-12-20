"""Original recipes. Weights and pack sizes are edible grams, including drained pulses."""

from functools import lru_cache

from basket.foods import foods

ALLERGENS = [
    "Gluten",
    "Crustaceans",
    "Eggs",
    "Fish",
    "Peanuts",
    "Soy",
    "Milk",
    "Nuts",
    "Celery",
    "Mustard",
    "Sesame",
    "Sulphites",
    "Lupin",
    "Molluscs",
]
FIELDS = {
    "kcal": "energy_kcal",
    "protein": "protein_g",
    "carbs": "carbohydrate_g",
    "fat": "fat_g",
    "fibre": "fibre_g",
    "sugar": "sugars_g",
    "salt": "salt_g",
}
# ID, assumed edible pack, aisle, declared exclusions. Ready-cooked grains.
STOCK = {
    "oats": ("32140", 500, "Dry goods", "Gluten"),
    "bread": ("7110", 400, "Bakery", "Gluten"),
    "rice": ("9103", 250, "Ready cooked", ""),
    "quinoa": ("9341_1", 250, "Ready cooked", ""),
    "potato": ("4014", 500, "Ready cooked", ""),
    "lentils": ("20587", 400, "Ready cooked", ""),
    "chickpeas": ("20532", 240, "Tins", ""),
    "beans": ("20524", 240, "Tins", ""),
    "tomato": ("20047_1", 250, "Produce", ""),
    "passata": ("20169", 400, "Tins", ""),
    "carrot": ("20009", 250, "Produce", ""),
    "cucumber": ("20019", 300, "Produce", ""),
    "spinach": ("20059", 200, "Produce", ""),
    "apple": ("13039", 150, "Produce", ""),
    "banana": ("13005", 120, "Produce", ""),
    "strawberry": ("13014_1", 250, "Produce", ""),
    "avocado": ("13004", 140, "Produce", ""),
    "lemon": ("13009", 80, "Produce", ""),
    "oil": ("17270", 450, "Dry goods", ""),
    "walnuts": ("15005", 150, "Dry goods", "Nuts"),
    "seeds": ("15011", 200, "Dry goods", ""),
    "yogurt": ("19593", 500, "Chilled", "Milk"),
    "feta": ("12061", 150, "Chilled", "Milk"),
    "tofu": ("20904", 250, "Chilled", "Soy"),
    "egg": ("22010", 300, "Ready cooked", "Eggs"),
    "tuna": ("26039", 80, "Tins", "Fish"),
    "chicken": ("36018", 250, "Ready cooked", "Meat"),
}
# Stable recipe IDs double as keys for locks and taste history.
BOOK = """
sunrise|B|Banana crunch oats|8|oats 75 banana 120 seeds 20|Simmer oats in water until thick. Mash in half the banana and top with slices and seeds.
bircher|B|Apple walnut bowl|5|oats 60 apple 150 walnuts 25 yogurt 130|Grate apple into yogurt. Fold in oats and finish with crushed walnuts.
pink|B|Strawberry quinoa breakfast|6|quinoa 200 strawberry 120 banana 90 seeds 30|Warm quinoa with a splash of water. Mash banana through it and add berries and seeds.
toast|B|Tomato avocado toast|8|bread 110 avocado 90 tomato 100 oil 6|Toast bread. Rub with cut tomato and pile on sliced avocado and oil.
silk|B|Apple and sunflower porridge|10|oats 80 apple 150 seeds 25|Dice apple and simmer with oats in water. Scatter toasted seeds on top.
gold|B|Golden banana rice pudding|10|rice 200 banana 120 seeds 25|Heat cooked rice with mashed banana and a little water until steaming. Top with seeds.
hash|B|Potato and bean hash|15|potato 260 beans 150 tomato 120 oil 12|Crisp diced potatoes in oil. Stir in drained beans and chopped tomato and heat through.
eggs|B|Egg and spinach toast|7|bread 120 egg 100 spinach 60 oil 8|Toast the bread and wilt spinach in oil. Top with sliced hard-boiled eggs.
berry|B|Berry yogurt muesli|4|yogurt 200 strawberry 120 oats 70 seeds 20|Slice berries. Layer with yogurt and oats and sprinkle with seeds.
green|B|Chickpea breakfast smash|10|chickpeas 180 avocado 80 tomato 100 potato 180 lemon 15|Toast sliced cooked potato in a pan. Mash chickpeas with avocado and lemon and serve over potato with tomato.
pulse|M|Lemon lentil pilaf|15|rice 230 lentils 180 spinach 70 oil 12 lemon 15|Warm lentils and rice until steaming. Wilt in spinach and dress with oil and lemon.
chilli|M|Red bean and tomato stew|20|beans 200 passata 180 rice 180 oil 10 carrot 90|Soften grated carrot in oil. Simmer with beans and passata and serve with hot rice.
bowl|M|Crisp tofu rice bowl|18|tofu 180 rice 200 cucumber 100 carrot 80 oil 10|Pan-fry cubed tofu in oil. Serve on hot rice with ribbons of cucumber and carrot.
feta|M|Greek chickpea salad|10|chickpeas 200 tomato 140 cucumber 120 feta 70 oil 12|Drain chickpeas and dice vegetables. Toss with oil and crumble feta over the top.
soup|M|Carrot and lentil soup|20|lentils 220 carrot 150 passata 150 bread 100 oil 10|Sweat grated carrots in oil. Add lentils, tomato pulp and water and simmer. Blend half and serve with toast.
lime|M|Avocado quinoa salad|10|quinoa 210 avocado 90 beans 150 tomato 100 lemon 20 seeds 15|Rinse beans and dice tomato. Fold through quinoa with avocado, lemon and toasted seeds.
roast|M|Skillet potatoes with chickpeas|20|potato 300 chickpeas 180 spinach 90 oil 15 lemon 15|Brown quartered steamed potatoes and chickpeas in oil. Wilt in spinach and squeeze over lemon.
mezze|M|Lemony chickpea flat toasts|12|bread 130 chickpeas 170 lemon 20 cucumber 100 oil 12|Blend drained chickpeas with lemon, oil and water. Spread over toast and top with cucumber.
veggie|M|Tomato braised tofu|18|tofu 170 passata 170 quinoa 230 spinach 100 oil 10|Brown tofu in oil. Simmer in tomato pulp with spinach and spoon over warm quinoa.
bean|M|White potato and bean salad|12|potato 280 beans 180 avocado 75 cucumber 120 seeds 20 lemon 20|Slice potatoes and cucumber. Whisk mashed avocado with lemon. Toss with beans and top with seeds.
tuna|M|Tuna and tomato rice|10|tuna 120 rice 220 tomato 130 cucumber 80 oil 12|Warm rice. Flake in drained tuna and fold through diced vegetables and oil.
chicken|M|Lemon chicken skillet|18|chicken 150 potato 300 carrot 100 oil 16 lemon 20|Pan-fry sliced cooked potatoes and grated carrot in oil. Add cooked chicken and heat through. Finish with lemon.
wrap|M|Chicken avocado sandwiches|10|chicken 120 bread 140 avocado 80 spinach 40 tomato 80|Mash avocado onto toasted bread. Layer with sliced cooked chicken, spinach and tomato.
shak|M|Eggs in tomato and beans|15|egg 100 beans 140 passata 180 bread 90 oil 10|Bubble beans in tomato pulp and oil. Nestle halved hard-boiled eggs into the sauce and serve with toast.
red|M|Rustic lentil ragu|18|lentils 200 passata 180 potato 260 oil 15 carrot 80|Cook grated carrot in oil, add tomato and lentils and reduce. Spoon onto hot mashed potatoes.
seed|M|Toasted seed grain bowl|12|quinoa 200 lentils 170 seeds 25 cucumber 100 tomato 100 oil 10|Toast seeds in a dry pan. Toss cooked grains and lentils with chopped vegetables and oil. Finish with seeds.
yellow|M|Warm chickpea tomato rice|15|rice 190 chickpeas 200 passata 130 spinach 60 oil 10|Simmer chickpeas with tomato pulp and spinach. Stir in cooked rice and heat until steaming.
salad|M|Apple walnut lentil salad|10|lentils 230 apple 120 walnuts 35 spinach 80 oil 10 lemon 20|Slice apple thinly and toss with lemon. Add lentils, spinach and oil and finish with chopped walnuts.
"""


# Data excerpt only: Soy de Temporada, calendario.csv, CC BY-NC 4.0.
# https://creativecommons.org/licenses/by-nc/4.0/ • academic, non-commercial use.
# Translated keys, Jan–Dec (X in season, Y transition, - blank), source COUNT.
CALENDAR_URL = "https://github.com/soydetemporada/website/blob/5d2d05782342f2d6117785295095bd8c4d946bb0/data/seasons/calendario.csv"
SEASONS = {
    "avocado": ("aguacate", "XXXXY----YXX", 1),
    "spinach": ("espinaca", "XXXXYY-YXXXX", 13),
    "strawberry": ("fresa", "---YXXXYY---", 9),
    "lemon": ("limon", "XXXYYY---YXX", 4),
    "apple": ("manzana", "------YYXYYY", 8),
    "cucumber": ("pepino", "-----XXXX---", 16),
    "tomato": ("tomate", "-----YXXXY--", 22),
    "carrot": ("zanahoria", "YYYXXXXXXXXX", 14),
}


# Public Spanish listings reviewed 2026-12-20. Each row is a pricing proxy,
# never a claim about a specific store's stock, nutrients or allergen safety.
PRICE_DATE = "2026-12-20"
OFFERS = {
    "DIA": {
        "oats": {
            "pack": 500,
            "cents": 82,
            "label": "Gran Dia integral",
            "url": "https://www.dia.es/galletas-cereales-y-mermeladas/cereales-integrales-y-muesli/p/105429",
        },
        "rice": {
            "pack": 250,
            "cents": 125,
            "label": "Brillante integral 2×125",
            "url": "https://www.dia.es/arroz-pastas-y-legumbres/arroz/p/145913",
        },
        "quinoa": {
            "pack": 250,
            "cents": 173,
            "label": "Brillante blanca y roja",
            "url": "https://www.dia.es/arroz-pastas-y-legumbres/quinoa-couscous-y-soja/p/222177",
        },
        "lentils": {
            "pack": 400,
            "cents": 90,
            "label": "Vegecampo cocidas",
            "url": "https://www.dia.es/arroz-pastas-y-legumbres/lentejas/p/58809",
        },
        "spinach": {
            "pack": 250,
            "cents": 149,
            "label": "Vegecampo lavadas",
            "url": "https://www.dia.es/verduras/lechugas-y-hojas-verdes/p/105301",
        },
        "feta": {
            "pack": 150,
            "cents": 249,
            "label": "Selección Mundial DOP",
            "url": "https://www.dia.es/quesos/fresco/p/293265",
        },
        "walnuts": {
            "pack": 150,
            "cents": 180,
            "label": "Naturmundo troceadas",
            "url": "https://www.dia.es/aperitivos-y-frutos-secos/frutos-secos/p/309779",
        },
        "yogurt": {
            "pack": 750,
            "cents": 100,
            "label": "Láctea natural 6×125",
            "url": "https://www.dia.es/yogures-y-postres/naturales-y-desnatados/p/310847",
        },
        "chicken": {
            "pack": 125,
            "cents": 215,
            "label": "La Pila tiras asadas",
            "url": "https://www.dia.es/charcuteria/pavo-y-pollo/p/105462",
        },
        "seeds": {
            "pack": 200,
            "cents": 110,
            "label": "Naturmundo fritas saladas",
            "url": "https://www.dia.es/aperitivos-y-frutos-secos/frutos-secos/p/271639",
        },
        "bread": {
            "pack": 400,
            "cents": 129,
            "label": "El Molino espelta integral",
            "url": "https://www.dia.es/panaderia/pan-de-molde-y-especiales/p/309631",
        },
        "tomato": {
            "pack": 250,
            "cents": 149,
            "label": "Cherry pera",
            "url": "https://www.dia.es/verduras/tomates-pimientos-y-pepinos/p/161628",
        },
        "passata": {
            "pack": 400,
            "cents": 55,
            "label": "Vegecampo triturado",
            "url": "https://www.dia.es/aceites-salsas-y-especias/salsas-de-tomate-y-pasta/p/326",
        },
        "beans": {
            "pack": 400,
            "cents": 120,
            "label": "Vegecampo rojas",
            "url": "https://www.dia.es/arroz-pastas-y-legumbres/garbanzos-y-alubias/p/210523",
        },
        "chickpeas": {
            "pack": 400,
            "cents": 80,
            "label": "Vegecampo cocidos",
            "url": "https://www.dia.es/arroz-pastas-y-legumbres/garbanzos-y-alubias/p/1232",
        },
    },
    "Carrefour": {
        "oats": {
            "pack": 500,
            "cents": 84,
            "label": "Original avena integral",
            "url": "https://www.carrefour.es/supermercado/copos-de-avena-integral-original-carrefour-500-g/R-641402048/p",
        },
        "rice": {
            "pack": 250,
            "cents": 125,
            "label": "Brillante integral 2×125",
            "url": "https://www.carrefour.es/supermercado/arroz-integral-para-microondas-brillante-pack-de-2-unidades-de-125-g/R-521005544/p",
        },
        "quinoa": {
            "pack": 250,
            "cents": 169,
            "label": "Brillante blanca y roja",
            "url": "https://www.carrefour.es/supermercado/quinoa-blanca-y-roja-para-microondas-brillante-pack-de-2-unidades-de-125-g/R-834407519/p",
        },
        "lentils": {
            "pack": 400,
            "cents": 90,
            "label": "Classic cocidas",
            "url": "https://www.carrefour.es/supermercado/lentejas-cocidas-categoria-extra-classic-carrefour-400-g/R-521005501/p",
        },
        "tofu": {
            "pack": 250,
            "cents": 245,
            "label": "Soria Natural ecológico",
            "url": "https://www.carrefour.es/supermercado/tofu-natural-ecologico-soria-natural-sin-gluten-250-g/R-544101732/p",
        },
        "walnuts": {
            "pack": 150,
            "cents": 170,
            "label": "Original troceadas",
            "url": "https://www.carrefour.es/supermercado/nuez-pelada-troceada-original-carrefour-doy-pack-150-g/R-VC4AECOMM-696886/p",
        },
        "chickpeas": {
            "pack": 400,
            "cents": 80,
            "label": "Classic cocidos",
            "url": "https://www.carrefour.es/supermercado/garbanzos-cocidos-categoria-extra-classic-carrefour-400-g/R-521005495/p",
        },
        "beans": {
            "pack": 400,
            "cents": 120,
            "label": "Classic rojas",
            "url": "https://www.carrefour.es/supermercado/alubias-rojas-cocidas-classic-carrefour-400-g/R-VC4AECOMM-784128/p",
        },
        "chicken": {
            "pack": 140,
            "cents": 225,
            "label": "Pechuga al horno en tiras",
            "url": "https://www.carrefour.es/supermercado/pechuga-de-pollo-al-horno-en-tiras-carrefour-sin-gluten-140-g/R-VC4AECOMM-476943/p",
        },
        "bread": {
            "pack": 400,
            "cents": 215,
            "label": "El Mercado espelta integral",
            "url": "https://www.carrefour.es/supermercado/media-hogaza-de-pan-integral-de-trigo-espelta-carrefour-el-mercado-400-g/R-VC4AECOMM-516203/p",
        },
        "passata": {
            "pack": 390,
            "cents": 54,
            "label": "Classic triturado",
            "url": "https://www.carrefour.es/supermercado/tomate-triturado-classic-carrefour-lata-de-390-g/R-fprod1190604/p",
        },
    },
}


def store_items(store):
    base = catalog()["items"]
    return {n: {**item, **OFFERS.get(store, {}).get(n, {})} for n, item in base.items()}


@lru_cache
def catalog():
    db = foods()
    items = {}
    for name, (code, pack, aisle, flag) in STOCK.items():
        row = db.rows[code]
        items[name] = {
            "code": code,
            "pack": pack,
            "aisle": aisle,
            "flag": flag,
            "label": row["name_en"],
            "cents": max(1, round(db.price(row, "ES") * pack / 10)),
            "source": "ES observed" if row["eur_per_kg_es"] else row["price_source"],
            "co2": row["co2_kg"],
            "nutrients": {k: row[v] for k, v in FIELDS.items()},
        }
    recipes = {}
    for line in BOOK.strip().splitlines():
        key, kind, title, time, raw, steps = line.split("|")
        tokens = iter(raw.split())
        parts = {name: int(g) for name, g in zip(tokens, tokens)}
        flags = sorted({items[n]["flag"] for n in parts} - {""})
        recipes[key] = {
            "title": title,
            "kind": kind,
            "minutes": int(time),
            "parts": parts,
            "flags": flags,
            "steps": steps,
        }
    return {
        "seasons": SEASONS,
        "calendar_url": CALENDAR_URL,
        "offers": OFFERS,
        "price_date": PRICE_DATE,
        "items": items,
        "recipes": recipes,
        "allergens": ALLERGENS,
        "fields": list(FIELDS),
    }
