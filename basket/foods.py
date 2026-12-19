"""Generic foods for meal planning: Agribalyse impacts x CIQUAL nutrients x Open Prices.

The shop and the any-basket optimizer work on packaged products. A diet is made of
meals, and meals are made of generic foods (a cooked lentil, a baguette, an apple),
most of which have no barcode. This module builds that layer from four committed
extracts, every one with a manifest (``scripts/fetch_impact_data.py`` and
``scripts/fetch_diet_data.py``):

- **Impacts**: ADEME Agribalyse 3.1 synthesis, 16 environmental indicators per kg
  of food as eaten (cooking included for cooked foods), with a data-quality rating
  (DQR, 1 = very good to 5 = very poor).
- **Nutrients**: ANSES-CIQUAL 2020, joined on the CIQUAL code. Cell text is parsed
  as published: ``traces`` is 0, ``< x`` is x / 2, ``-`` or empty is missing. A
  missing micronutrient is imputed with the median of the food's CIQUAL
  sub-sub-group (then sub-group, then group) and listed in ``imputed_nutrients``.
- **Prices**: Open Prices linked through the Open Food Facts taxonomy
  (``data/food_prices.json``). A food without an observed price takes its raw
  counterpart's price converted with a cooking yield (``raw_counterpart``), or the
  median of its CIQUAL sub-sub-group or sub-group (``imputed_*``). The source is
  stored with every price.
- **Second footprint**: Poore & Nemecek (2018) global means. They are not used
  for the plan; they measure how far two life-cycle databases disagree for a
  commodity, which feeds the uncertainty model (``basket/uncertainty.py``).

Each food gets meal **roles** with a portion range in grams, **diet tags** (meat,
red meat, fish, egg, dairy, honey), an **EAT-Lancet group** with a raw-weight
factor, and a **commodity** for the uncertainty model. All rules are below and are
deliberately simple keyword and group rules; ``scripts/build_food_table.py``
reports how many foods each rule reaches.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
AGRIBALYSE_CSV = DATA / 'agribalyse_synthese.csv'
CIQUAL_CSV = DATA / 'ciqual_2020.csv'
POORE_CSV = DATA / 'poore_nemecek_ghg.csv'
FOOD_PRICES = DATA / 'food_prices.json'
GENERAL_CATALOG = DATA / 'general_catalog.parquet'
FOODS = DATA / 'foods.parquet'

# --------------------------------------------------------------------------- impacts

# output column -> Agribalyse synthesis column; every value is per kg of food
IMPACTS = {
    'co2_kg': 'Changement climatique',
    'co2_fossil_kg': 'Changement climatique - émissions fossiles',
    'co2_biogenic_kg': 'Changement climatique - émissions biogéniques',
    'co2_luc_kg': "Changement climatique - émissions liées au changement d'affectation des sols",
    'ef_mpt': 'Score unique EF',
    'water_m3': 'Épuisement des ressources eau',
    'land_pt': 'Utilisation du sol',
    'eutroph_marine_kgn': 'Eutrophisation marine',
    'eutroph_fresh_kgp': 'Eutrophisation eaux douces',
    'acidification_mol': 'Acidification terrestre et eaux douces',
    'particles_dis': 'Particules fines',
    'energy_mj': 'Épuisement des ressources énergétiques',
}
IMPACT_LABELS = {
    'co2_kg': ('Climate change', 'kg CO2e'),
    'ef_mpt': ('EF single score', 'mPt'),
    'water_m3': ('Water scarcity', 'm³ world-eq.'),
    'land_pt': ('Land use', 'Pt'),
    'eutroph_marine_kgn': ('Marine eutrophication', 'kg N-eq'),
    'eutroph_fresh_kgp': ('Freshwater eutrophication', 'kg P-eq'),
    'acidification_mol': ('Acidification', 'mol H+-eq'),
    'particles_dis': ('Fine particles', 'disease inc.'),
    'energy_mj': ('Fossil resource use', 'MJ'),
}

# --------------------------------------------------------------------------- nutrients

# planner nutrient -> (CIQUAL column, unit). Per 100 g of edible part.
NUTRIENTS = {
    'energy_kcal': ('energy_kcal', 'kcal'),
    'protein_g': ('protein_g', 'g'),
    'carbohydrate_g': ('carbohydrate_g', 'g'),
    'fat_g': ('fat_g', 'g'),
    'sat_fat_g': ('sat_fat_g', 'g'),
    'sugars_g': ('sugars_g', 'g'),
    'fibre_g': ('fibre_g', 'g'),
    'salt_g': ('salt_g', 'g'),
    'calcium_mg': ('calcium_mg', 'mg'),
    'iron_mg': ('iron_mg', 'mg'),
    'magnesium_mg': ('magnesium_mg', 'mg'),
    'potassium_mg': ('potassium_mg', 'mg'),
    'zinc_mg': ('zinc_mg', 'mg'),
    'iodine_ug': ('iodine_ug', 'µg'),
    'vitamin_a_ug': (None, 'µg RE'),      # retinol + beta-carotene / 6
    'vitamin_d_ug': ('vitamin_d_ug', 'µg'),
    'vitamin_e_mg': ('vitamin_e_mg', 'mg'),
    'vitamin_c_mg': ('vitamin_c_mg', 'mg'),
    'thiamin_mg': ('thiamin_mg', 'mg'),
    'riboflavin_mg': ('riboflavin_mg', 'mg'),
    'folate_ug': ('folate_ug', 'µg'),
    'vitamin_b12_ug': ('vitamin_b12_ug', 'µg'),
    'ala_g': ('ala_g', 'g'),
    'epa_dha_g': (None, 'g'),             # EPA + DHA
}
MACROS = ('energy_kcal', 'protein_g', 'carbohydrate_g', 'fat_g', 'sat_fat_g', 'sugars_g', 'fibre_g', 'salt_g')


def parse_ciqual(text: str | None) -> float | None:
    """CIQUAL cell text -> number: decimal comma, ``traces`` = 0, ``< x`` = x / 2, ``-`` = missing."""
    text = (text or '').strip()
    if text in ('', '-'):
        return None
    if text.lower() == 'traces':
        return 0.0
    below = text.startswith('<')
    try:
        value = float(text.lstrip('<').strip().replace(',', '.'))
    except ValueError:
        return None
    return value / 2 if below else value


# --------------------------------------------------------------------------- roles

ROLES = {
    'bf_base': 'Breakfast base', 'bf_dairy': 'Breakfast milk or yogurt', 'drink': 'Hot drink or juice',
    'spread': 'Spread', 'fruit': 'Fruit', 'protein': 'Protein', 'starch': 'Starch',
    'vegetable': 'Vegetables', 'dish': 'Complete dish', 'dessert': 'Dessert', 'snack': 'Snack',
    'fat': 'Cooking fat', 'bread_side': 'Bread',
}
SALAD_VEGETABLES = ('tomato', 'cucumber', 'carrot', 'lettuce', 'salad', 'radish', 'sweet pepper', 'pepper', 'endive',
                    'mache', 'rocket', 'beetroot', 'cabbage', 'fennel', 'avocado', 'mushroom', 'celery', 'courgette',
                    'spinach', 'watercress', 'chicory', 'lamb', 'purslane', 'dandelion')
COOKED = re.compile(r'\b(cooked|boiled|roasted|baked|grilled|pan-fried|fried|braised|steamed|sautéed|'
                    r'poached|stewed|puree|mashed|canned|drained|smoked|hard-boiled|soft-boiled|scrambled)\b')


CLEAN = (("lamb's lettuce", 'mache'), ('eggplant', 'aubergine'), ('gooseberr', 'gozeberr'))


def clean(name: str) -> str:
    """Lower-case name with the few compounds that would match a wrong keyword rewritten."""
    name = name.lower()
    for old, new in CLEAN:
        name = name.replace(old, new)
    return name


def has(name: str, *words: str) -> bool:
    """Whole-word match (plural allowed); a keyword ending in ``*`` matches as a prefix."""
    for w in words:
        stem = re.escape(w.rstrip('*'))
        pattern = rf'\b{stem}' if w.endswith('*') else rf'\b{stem}(s|es)?\b'
        if re.search(pattern, name):
            return True
    return False


def roles_of(f: dict) -> list[tuple[str, float, float, float]]:
    """Meal roles of a food with (default, min, max) portion in grams."""
    g, sg, ssg, name = f['group_en'], f['subgroup_en'], f['subsubgroup_en'], clean(f['name_en'])
    if 'archive' in name:
        return []
    roles = []
    add = lambda role, d, lo, hi: roles.append((role, float(d), float(lo), float(hi)))  # noqa: E731
    # breakfast bases
    if sg == 'breads and similar' and ssg == 'breads':
        add('bf_base', 60, 30, 120)
        if not has(name, 'brioche', 'blinis', 'tortilla', 'bun', 'muffin', 'bagel', 'bretzel'):
            add('bread_side', 40, 20, 80)
    if ssg == 'rusks' and not has(name, 'crouton'):
        add('bf_base', 30, 15, 60)
    if sg == 'breakfast cereals':
        add('bf_base', 45, 30, 80)
    if sg == 'Viennese pastries':
        add('bf_base', 60, 40, 90)
    if ssg == 'pasta, rice and grains, cooked' and has(name, 'oat flakes'):
        add('bf_base', 250, 150, 350)
    # breakfast milk / yogurt
    if ssg in ('milk from cow, liquid (not concentrated)', 'milk, other than from cow'):
        add('bf_dairy', 200, 100, 300)
    if ssg == 'plant-based drinks' and not has(name, 'coconut milk', 'soft drink'):
        add('bf_dairy', 200, 100, 300)
    if ssg in ('yoghurts', 'fromages blanc') and not has(name, 'drink', 'beverage'):
        add('bf_dairy', 125, 100, 250)
        add('dessert', 125, 100, 200)
        add('snack', 125, 100, 200)
    if ssg in ('yoghurts',) and has(name, 'drink', 'beverage'):
        add('bf_dairy', 150, 100, 250)
    # drinks
    if ssg == 'coffee, tea, cocoa beverages, etc. ready to drink':
        add('drink', 200, 100, 300)
    if ssg == 'juices':
        add('drink', 150, 100, 250)
    # spreads
    if sg in ('butters', 'margarines') and not has(name, 'cocoa butter', 'butter oil'):
        add('spread', 10, 5, 20)
        add('fat', 10, 5, 20)
    if sg == 'jam' or (sg == 'sugars and honey' and has(name, 'honey')):
        add('spread', 20, 10, 30)
    if sg == 'chocolate and chocolate products' and has(name, 'spread'):
        add('spread', 20, 10, 30)
    if sg == 'vegetable oils' and not has(name, 'blend for frying'):
        add('fat', 10, 5, 20)
    # fruit
    if ssg == 'fresh fruits':
        add('fruit', 150, 80, 250)
        add('dessert', 150, 80, 250)
        add('snack', 150, 80, 250)
    if ssg in ('puréed fruits', 'canned fruits'):
        add('fruit', 100, 80, 200)
        add('dessert', 100, 80, 200)
    if ssg == 'dried fruits':
        add('snack', 30, 15, 50)
    # proteins
    if sg == 'cooked meat' and ssg != 'offals' and not has(name, 'head', 'tongue', 'tail'):
        add('protein', 120, 70, 200)
    if sg == 'fish, cooked' or sg == 'seafood, cooked':
        add('protein', 130, 80, 200)
    if sg == 'fish products' and has(name, 'canned', 'smoked', 'in brine', 'in oil', 'surimi'):
        add('protein', 80, 50, 150)
    if sg == 'eggs' and not has(name, 'powder', 'white', 'yolk') and (
            ssg in ('omelettes and other egg products', 'eggs, cooked')):
        add('protein', 100, 50, 150)
    if ssg == 'legumes, cooked' and not has(name, 'average'):
        add('protein', 180, 100, 300)
    if sg == 'meat substitute' or ssg == 'delicatessen alternatives for vegetarian':
        add('protein', 120, 70, 200)
    if ssg in ('cooked ham', 'raw and cured ham'):
        add('protein', 60, 40, 120)
    if ssg == 'sausages' and COOKED.search(name):
        add('protein', 100, 50, 150)
    # starch
    if ssg == 'pasta, rice and grains, cooked' and not has(name, 'oat flakes'):
        add('starch', 180, 100, 300)
    if sg == 'potatoes and other tubers' and COOKED.search(name) and not has(name, 'crisps', 'raw'):
        fried = has(name, 'fries', 'chips', 'fried', 'dauphine', 'duchesse', 'rostis')
        add('starch', 150 if fried else 200, 100, 220 if fried else 350)
    # vegetables
    if ssg == 'vegetables, cooked' and not has(name, 'paste', 'concentrated', 'puree'):
        add('vegetable', 150, 80, 300)
    if ssg == 'vegetables, raw' and has(name, *SALAD_VEGETABLES) and not has(name, 'dried', 'frozen'):
        add('vegetable', 120, 60, 250)
    if sg == 'soups':
        add('vegetable', 250, 200, 400)
    # complete dishes
    if sg == 'dishes' or sg == 'mixed salads':
        add('dish', 300, 200, 450)
    if sg == 'pizzas, crepe and pies':
        add('dish', 250, 150, 350)
    if sg == 'sandwiches':
        add('dish', 200, 150, 300)
    if sg == 'savoury pastries and other starters':
        add('dish', 150, 100, 250)
    # desserts and snacks
    if sg == 'dairy products and similar' and ssg in ('dairy desserts', 'other desserts', 'plant-based desserts'):
        add('dessert', 110, 80, 160)
    if sg == 'cheese and similar':
        add('dessert', 30, 20, 50)
    if sg == 'cakes and pastry':
        add('dessert', 70, 40, 100)
    if g == 'ice cream and sorbet':
        add('dessert', 80, 50, 120)
    if sg == 'nuts and seeds' and not has(name, 'flour', 'butter', 'paste', 'oil'):
        add('snack', 25, 15, 40)
    if sg in ('sweet biscuits', 'cereal bars', 'savoury biscuits'):
        add('snack', 30, 15, 50)
    if sg == 'chocolate and chocolate products' and not has(name, 'spread', 'powder', 'drink'):
        add('snack', 20, 10, 40)
    return roles


# --------------------------------------------------------------------------- diet tags

MEAT_WORDS = ('beef', 'veal', 'pork', 'ham', 'bacon', 'lardon', 'sausage', 'chicken', 'turkey', 'duck', 'lamb',
              'mutton', 'meat', 'chorizo', 'salami', 'merguez', 'rabbit', 'goose', 'foie gras', 'poultry',
              'bolognese', 'carbonara', 'kebab', 'hamburger', 'cheeseburger', 'cassoulet', 'choucroute',
              'paella', 'hot dog', 'hot-dog', 'pâté', 'guinea fowl', 'quail', 'venison', 'boar', 'horse',
              'andouillette', 'black pudding', 'boudin', 'rillettes', 'gizzard', 'liver', 'tripe', 'confit')
RED_MEAT_WORDS = ('beef', 'veal', 'pork', 'ham', 'bacon', 'lardon', 'sausage', 'lamb', 'mutton', 'chorizo',
                  'salami', 'merguez', 'bolognese', 'carbonara', 'hamburger', 'cheeseburger', 'cassoulet',
                  'choucroute', 'hot dog', 'hot-dog', 'venison', 'boar', 'horse', 'andouillette', 'kebab')
FISH_WORDS = ('fish', 'tuna', 'salmon', 'cod', 'hake', 'pollock', 'sardine', 'mackerel', 'anchov*', 'herring',
              'trout', 'sole', 'plaice', 'whiting', 'monkfish', 'sea bass', 'seabream', 'bream', 'shrimp',
              'prawn', 'crab', 'lobster', 'mussel', 'oyster', 'scallop', 'squid', 'octopus', 'cuttlefish',
              'seafood', 'surimi', 'crayfish', 'clam', 'saithe', 'haddock', 'pangasius', 'tilapia', 'eel',
              'paella', 'bouillabaisse', 'taramasalata', 'caviar', 'roe')
EGG_WORDS = ('egg', 'omelette', 'quiche', 'crepe', 'crêpe', 'pancake', 'mayonnaise', 'brioche', 'custard',
             'flan', 'meringue', 'carbonara', 'soufflé', 'tiramisu')
DAIRY_WORDS = ('cheese', 'milk', 'cream', 'butter', 'yogurt', 'yoghurt', 'emmental', 'mozzarella', 'parmesan',
               'comté', 'camembert', 'brie', 'roquefort', 'feta', 'gratin', 'béchamel', 'bechamel', 'fromage',
               'cappuccino', 'cheeseburger', 'pizza', 'croque', 'lasagna', 'lasagne', 'quiche', 'tartiflette',
               'raclette', 'fondue', 'ice cream', 'custard', 'flan', 'mousse', 'whey', 'lactose', 'ghee')
PLANT_MILK = ('soy drink', 'almond', 'oat-based', 'rice-based', 'coconut', 'chestnut-based', 'soy milk', 'plant-based',
              'vegan', 'tofu', 'soy dessert')


def diet_tags(f: dict) -> dict:
    g, sg, ssg, name = f['group_en'], f['subgroup_en'], f['subsubgroup_en'], clean(f['name_en'])
    vegetarian_alt = ssg in ('delicatessen alternatives for vegetarian', 'cheese alternatives for vegetarian',
                             'plant-based desserts') or sg == 'meat substitute'
    meat = (sg in ('cooked meat', 'raw meat', 'other meat products', 'delicatessen meat and similar')
            and not vegetarian_alt) or ('meat dishes' in ssg) or (not vegetarian_alt and has(name, *MEAT_WORDS))
    fish = sg in ('fish, cooked', 'fish, raw', 'fish products', 'seafood, cooked', 'seafood, raw', 'fish oils') \
        or 'fish dishes' in ssg or has(name, *FISH_WORDS)
    red = meat and (ssg in ('beef and veal', 'lamb and mutton', 'pork', 'cooked ham', 'raw and cured ham',
                            'sausages', 'dry sausages') or has(name, *RED_MEAT_WORDS))
    plant_named = has(name, *PLANT_MILK) and not has(name, 'semi-skimmed milk', 'cow', 'whole milk')
    egg = sg == 'eggs' or (has(name, *EGG_WORDS) and not has(name, 'eggplant', 'without egg', 'vegan'))
    dairy = (g == 'milk and milk products' and not vegetarian_alt) or sg in ('butters', 'cream and similar') \
        or (has(name, *DAIRY_WORDS) and not plant_named and not has(name, 'peanut butter', 'cocoa butter',
                                                                     'coconut milk', 'coconut cream'))
    if ssg == 'milk, other than from cow' and not has(name, 'goat', 'ewe', 'sheep'):
        dairy = has(name, 'goat', 'ewe', 'sheep', 'buffalo')
    honey = has(name, 'honey')
    # Bakery and confectionery recipes usually hold milk, butter or egg unless declared vegan.
    if sg in ('Viennese pastries', 'cakes and pastry', 'sweet biscuits') and not has(name, 'vegan'):
        dairy, egg = True, egg or sg != 'sweet biscuits'
    if sg == 'chocolate and chocolate products' and not has(name, 'dark', 'vegan'):
        dairy = True
    if sg == 'meat substitute' and has(name, 'not vegan'):
        egg = dairy = True
    return {'meat': bool(meat), 'red_meat': bool(red), 'fish': bool(fish), 'egg': bool(egg),
            'dairy': bool(dairy), 'honey': bool(honey)}


DIET_PATTERNS = {
    'omnivore': 'Everything',
    'flexitarian': 'Meat at most 4 meals a week, red meat at most 2',
    'pescatarian': 'Fish, no meat',
    'vegetarian': 'No meat or fish',
    'vegan': 'No animal products',
}
FLEXITARIAN_MEAT_MEALS, FLEXITARIAN_RED_MEALS = 4, 2


def allowed(tags: dict, pattern: str) -> bool:
    if pattern in ('omnivore', 'flexitarian'):
        return True
    if pattern == 'pescatarian':
        return not tags['meat']
    if pattern == 'vegetarian':
        return not (tags['meat'] or tags['fish'])
    if pattern == 'vegan':
        return not any(tags[k] for k in ('meat', 'fish', 'egg', 'dairy', 'honey'))
    raise ValueError(pattern)


# --------------------------------------------------------------------------- EAT-Lancet

# group -> (label, reference g/day for 2,500 kcal, upper bound g/day). Willett et al. 2019, Table 1.
EAT_LANCET = {
    'grains': ('Grains (dry weight)', 232, 464),
    'tubers': ('Potatoes and tubers', 50, 100),
    'vegetables': ('Vegetables', 300, 600),
    'fruits': ('Fruits', 200, 300),
    'dairy': ('Dairy (milk equivalent)', 250, 500),
    'red_meat': ('Beef, lamb and pork (raw)', 14, 28),
    'poultry': ('Poultry (raw)', 29, 58),
    'eggs': ('Eggs', 13, 25),
    'fish': ('Fish and seafood (raw)', 28, 100),
    'legumes': ('Legumes and soy (dry weight)', 75, 150),
    'nuts': ('Nuts and seeds', 50, 75),
    'added_fats': ('Added fats', 51.8, 80),
    'added_sugars': ('Sweets and sugars', 31, 31),
}


def eat_group(f: dict, tags: dict) -> tuple[str | None, float]:
    """EAT-Lancet group and the factor from grams as eaten to the group's reference weight."""
    g, sg, ssg, name = f['group_en'], f['subgroup_en'], f['subsubgroup_en'], clean(f['name_en'])
    if g == 'starters and dishes' or g == 'baby food':
        return 'mixed', 1.0
    if ssg == 'pasta, rice and grains, cooked':
        return 'grains', 0.4                 # about 2.5 kg cooked per kg dry
    if sg in ('pasta, rice and grains', 'breakfast cereals', 'rusks') or ssg == 'breads':
        return 'grains', 1.0 if ssg != 'breads' else 0.75   # bread is about 75 % flour
    if sg == 'potatoes and other tubers':
        return 'tubers', 1.0
    if sg == 'vegetables':
        return 'vegetables', 1.0
    if sg == 'fruits':
        return 'fruits', 1.0 if ssg != 'dried fruits' else 3.0
    if ssg == 'juices':
        return 'fruits', 0.5
    if sg == 'legumes':
        return 'legumes', 0.4 if 'cooked' in ssg else 1.0
    if sg == 'meat substitute':
        return 'legumes', 0.5
    if sg == 'nuts and seeds':
        return 'nuts', 1.0
    if sg == 'cheese and similar' and tags['dairy']:
        return 'dairy', 5.0                  # roughly 5 kg milk per kg cheese
    if g == 'milk and milk products' and tags['dairy']:
        return 'dairy', 1.0
    if sg == 'eggs':
        return 'eggs', 1.0
    if sg.startswith('fish') or sg.startswith('seafood'):
        return 'fish', 1.25 if 'cooked' in sg else 1.0
    if tags['meat']:
        factor = 1.33 if sg == 'cooked meat' else 1.0
        return ('red_meat' if tags['red_meat'] else 'poultry'), factor
    if g == 'fats and oils':
        return 'added_fats', 1.0
    if g == 'sugar and confectionery' and sg in ('jam', 'sugars and honey', 'non-chocolate confectionery',
                                                  'chocolate and chocolate products'):
        return 'added_sugars', 1.0
    return None, 1.0


# --------------------------------------------------------------------------- commodities

# (commodity, keywords). First match wins; matched on the CIQUAL English name.
COMMODITIES = (
    ('Lamb & Mutton', ('lamb', 'mutton')),
    ('Beef', ('beef', 'veal')),
    ('Pig Meat', ('pork', 'ham', 'bacon', 'sausage', 'lardon', 'chorizo', 'salami')),
    ('Poultry Meat', ('chicken', 'turkey', 'duck', 'poultry', 'guinea fowl', 'goose', 'quail')),
    ('Prawns (farmed)', ('prawn', 'shrimp')),
    ('Fish (farmed)', FISH_WORDS),
    ('Eggs', ('egg',)),
    ('Cheese', ('cheese', 'emmental', 'camembert', 'comté', 'brie', 'mozzarella', 'feta', 'roquefort')),
    ('Tofu', ('tofu',)),
    ('Soy milk', ('soy drink',)),
    ('Milk', ('milk', 'yogurt', 'yoghurt', 'fromage blanc')),
    ('Rice', ('rice',)),
    ('Maize', ('maize', 'corn', 'polenta')),
    ('Oatmeal', ('oat', 'oatmeal')),
    ('Barley', ('barley',)),
    ('Wheat & Rye', ('wheat', 'bread', 'pasta', 'couscous', 'bulgur', 'semolina', 'baguette', 'rye')),
    ('Potatoes', ('potato',)),
    ('Root Vegetables', ('carrot', 'beetroot', 'turnip', 'celeriac', 'radish', 'parsnip', 'salsify')),
    ('Tomatoes', ('tomato',)),
    ('Onions & Leeks', ('onion', 'leek', 'shallot')),
    ('Brassicas', ('cabbage', 'broccoli', 'cauliflower', 'brussels', 'kale')),
    ('Citrus Fruit', ('orange', 'lemon', 'clementine', 'mandarin', 'grapefruit', 'lime')),
    ('Bananas', ('banana',)),
    ('Apples', ('apple',)),
    ('Berries & Grapes', ('grape', 'strawberr*', 'raspberr*', 'blueberr*', 'blackberr*', 'currant', 'berr*')),
    ('Groundnuts', ('peanut',)),
    ('Nuts', ('almond', 'walnut', 'hazelnut', 'cashew', 'pistachio', 'pecan', 'macadamia', 'nut')),
    ('Peas', ('pea', 'split pea')),
    ('Other Pulses', ('lentil', 'bean', 'chick pea')),
    ('Dark Chocolate', ('dark chocolate',)),
)
BEEF_HERDS = ('Beef (beef herd)', 'Beef (dairy herd)')
DEFAULT_DB_SIGMA = 0.3     # for foods without a commodity: about the median of the commodities
MIN_DB_SIGMA = 0.1


def commodity_of(f: dict) -> str | None:
    name = clean(f['name_en'])
    if f['group_en'] == 'starters and dishes':
        return None
    for commodity, words in COMMODITIES:
        if has(name, *words):
            return commodity
    sg = f['subgroup_en']
    if sg == 'vegetables':
        return 'Other Vegetables'
    if sg == 'fruits':
        return 'Other Fruit'
    return None


def poore_table() -> dict:
    with POORE_CSV.open(encoding='utf-8') as handle:
        values = {r['entity']: float(r['ghg_emissions_per_kilogram__poore__and__nemecek__2018'])
                  for r in csv.DictReader(handle)}
    values['Beef'] = math.exp(statistics.mean(math.log(values[h]) for h in BEEF_HERDS))
    return values


def anchor(f: dict) -> bool:
    """A food close enough to a farm commodity to compare two databases on it."""
    name = f['name_en'].lower()
    return ('raw' in name and f['group_en'] != 'starters and dishes') or f['subsubgroup_en'] in (
        'milk from cow, liquid (not concentrated)', 'semihard cheeses', 'soft cheeses', 'breads')


def dqr_sigma(dqr: float | None) -> float:
    """Assumed log-scale spread from the Agribalyse data-quality rating: 0.1 per DQR point.

    DQR 1 (very good) gives a 95 % interval of about x/÷ 1.2; DQR 2.5 (the median) about
    x/÷ 1.6; DQR 4.8 about x/÷ 2.6. The mapping is an assumption, stated in docs/MEAL_PLANNER.md.
    """
    return 0.1 * (dqr if dqr and dqr > 0 else 3.0)


# --------------------------------------------------------------------------- prices

YIELD_RULES = (  # (CIQUAL sub-sub-group or sub-group, kg raw per kg cooked)
    ('pasta, rice and grains, cooked', 0.4),
    ('legumes, cooked', 0.4),
    ('cooked meat', 1.33),
    ('fish, cooked', 1.25),
    ('seafood, cooked', 1.25),
    ('eggs, cooked', 1.0),
    ('vegetables, cooked', 1.0),
    ('potatoes and other tubers', 1.0),
)
RAW_HINTS = ('raw', 'dried', 'dry', 'uncooked')
# kg of dry product per kg of drink, for drinks whose observed price is that of the dry product
BREW_RATIO = (('milk', None), ('cocoa', 0.08), ('chocolate', 0.08), ('espresso', 0.12), ('instant', 0.02),
              ('chicory', 0.02), ('coffee', 0.06), ('tea', 0.01), ('infusion', 0.01))


def base_name(name: str) -> str:
    return name.lower().split(',')[0].strip()


# --------------------------------------------------------------------------- build

def load_agribalyse() -> list[dict]:
    with AGRIBALYSE_CSV.open(encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def load_ciqual() -> dict:
    with CIQUAL_CSV.open(encoding='utf-8') as handle:
        return {r['ciqual_code']: r for r in csv.DictReader(handle)}


def nutrients_of(c: dict) -> dict:
    out = {}
    for key, (column, _) in NUTRIENTS.items():
        if column:
            out[key] = parse_ciqual(c.get(column))
    retinol, carotene = parse_ciqual(c.get('retinol_ug')), parse_ciqual(c.get('beta_carotene_ug'))
    out['vitamin_a_ug'] = None if retinol is None and carotene is None else (retinol or 0) + (carotene or 0) / 6
    epa, dha = parse_ciqual(c.get('epa_g')), parse_ciqual(c.get('dha_g'))
    out['epa_dha_g'] = None if epa is None and dha is None else (epa or 0) + (dha or 0)
    return out


def impute(foods: list[dict]) -> None:
    """Fill missing nutrients with the median of the closest CIQUAL grouping that has values."""
    for key in NUTRIENTS:
        medians = {}
        for level in ('subsubgroup_en', 'subgroup_en', 'group_en'):
            values = defaultdict(list)
            for f in foods:
                if f[key] is not None:
                    values[f[level]].append(f[key])
            medians[level] = {k: statistics.median(v) for k, v in values.items()}
        for f in foods:
            if f[key] is None:
                for level in ('subsubgroup_en', 'subgroup_en', 'group_en'):
                    if f[level] in medians[level]:
                        f[key] = medians[level][f[level]]
                        break
                else:
                    f[key] = 0.0
                f['imputed_nutrients'].append(key)


def attach_prices(foods: list[dict], prices: dict) -> None:
    by_code = {}
    for key, entry in prices.items():
        code = key.split('_')[0]
        if code not in by_code or entry['observations'] > by_code[code]['observations']:
            by_code[code] = entry
    for f in foods:
        entry = prices.get(f['agb_code']) or by_code.get(f['ciqual_code'])
        if entry and f['subsubgroup_en'] == 'coffee, tea, cocoa beverages, etc. ready to drink':
            # Shops sell the dry product (leaves, ground or instant coffee, cocoa powder) under the
            # category Open Food Facts links to the brewed drink: convert to the drink.
            ratio = next((r for word, r in BREW_RATIO if word in f['name_en'].lower()), None)
            if ratio is None:
                continue
            entry = {**entry, 'eur_per_kg': round(entry['eur_per_kg'] * ratio, 3), 'by_country': {}}
            f['price_note'] = f'dry product price x {ratio} (brewing ratio)'
        if entry:
            f.update(eur_per_kg=entry['eur_per_kg'], price_source='observed',
                     price_observations=entry['observations'],
                     eur_per_kg_es=(entry['by_country'].get('ES') or {}).get('eur_per_kg'),
                     eur_per_kg_fr=(entry['by_country'].get('FR') or {}).get('eur_per_kg'))
    # cooked food: the price of its raw counterpart converted with a cooking yield
    raw = defaultdict(list)
    for f in foods:
        if f['price_source'] == 'observed' and any(h in f['name_en'].lower() for h in RAW_HINTS):
            raw[base_name(f['name_en'])].append(f)
    for f in foods:
        if f['price_source']:
            continue
        ratio = next((r for key, r in YIELD_RULES if key in (f['subsubgroup_en'], f['subgroup_en'])), None)
        twins = raw.get(base_name(f['name_en']))
        if ratio and twins:
            source = max(twins, key=lambda t: t['price_observations'])
            f.update(eur_per_kg=round(source['eur_per_kg'] * ratio, 3), price_source='raw_counterpart',
                     price_note=f"{source['name_en']} x {ratio}")
    for level, label in (('subsubgroup_en', 'imputed_subsubgroup'), ('subgroup_en', 'imputed_subgroup'),
                         ('group_en', 'imputed_group')):
        values = defaultdict(list)
        for f in foods:
            if f['price_source'] in ('observed', 'raw_counterpart'):
                values[f[level]].append(f['eur_per_kg'])
        for f in foods:
            if not f['price_source'] and values.get(f[level]):
                f.update(eur_per_kg=round(statistics.median(values[f[level]]), 3), price_source=label)


def attach_uncertainty(foods: list[dict], reference: list[dict]) -> dict:
    """Database disagreement per commodity, measured on every joined Agribalyse food (raw ones too)."""
    poore = poore_table()
    ratios = defaultdict(list)
    for f in reference:
        if f['commodity'] and f['commodity'] in poore and anchor(f) and f['co2_kg'] > 0:
            ratios[f['commodity']].append(math.log(f['co2_kg'] / poore[f['commodity']]))
    medians = {commodity: statistics.median(values) for commodity, values in ratios.items()}
    # A shift shared by every commodity (France vs world, system boundaries) cancels when two
    # foods are compared, so only a commodity's departure from the common shift counts.
    offset = statistics.median(medians.values())
    disagreement = {}
    for commodity, values in sorted(ratios.items()):
        log_ratio = medians[commodity]
        disagreement[commodity] = {
            'poore_kg_co2e_per_kg': round(poore[commodity], 3),
            'agribalyse_anchor_median': round(poore[commodity] * math.exp(log_ratio), 3),
            'anchors': len(values),
            'log_ratio': round(log_ratio, 4),
            'relative_log_ratio': round(log_ratio - offset, 4),
            'sigma': round(max(MIN_DB_SIGMA, abs(log_ratio - offset) / math.sqrt(2)), 4),
        }
    disagreement['_common_log_offset'] = round(offset, 4)
    for f in foods:
        d = disagreement.get(f['commodity']) if f['commodity'] else None
        f['sigma_db'] = d['sigma'] if d else DEFAULT_DB_SIGMA
        f['sigma_dqr'] = round(dqr_sigma(f['dqr']), 4)
        f['uncertainty_group'] = f['commodity'] if d else f"other:{f['subgroup_en']}"
    return disagreement


def attach_products(foods: list[dict]) -> None:
    """Packaged products of the general catalog that Open Food Facts maps to the same food."""
    import pyarrow.parquet as pq
    rows = pq.read_table(GENERAL_CATALOG, columns=['code', 'name', 'brands', 'agribalyse_code',
                                                   'eur_per_kg']).to_pylist()
    by_code = defaultdict(list)
    for r in rows:
        if r['agribalyse_code']:
            by_code[str(r['agribalyse_code']).split('_')[0]].append(r)
    for f in foods:
        hits = sorted(by_code.get(f['ciqual_code'], []), key=lambda r: (r['eur_per_kg'] is None, r['code']))
        f['products_json'] = json.dumps([{k: r[k] for k in ('code', 'name', 'brands', 'eur_per_kg')}
                                         for r in hits[:5]], ensure_ascii=False)
        f['products_available'] = len(hits)


def build_foods() -> tuple[list[dict], dict]:
    """Every Agribalyse food with a CIQUAL match and at least one meal role."""
    ciqual = load_ciqual()
    foods, reference, counts = [], [], defaultdict(int)
    agribalyse = load_agribalyse()
    # A few CIQUAL foods have several Agribalyse variants (powder / ready-to-drink...): each
    # variant is its own food, identified by its Agribalyse code and named by its LCI name.
    duplicated = defaultdict(int)
    for a in agribalyse:
        duplicated[a['Code CIQUAL']] += 1
    counts['agribalyse_variants_of_one_ciqual_food'] = sum(n for n in duplicated.values() if n > 1)
    for a in agribalyse:
        c = ciqual.get(a['Code CIQUAL'])
        if c is None:
            counts['no_ciqual_match'] += 1
            continue
        variant = duplicated[a['Code CIQUAL']] > 1
        f = {'code': a['Code AGB'], 'agb_code': a['Code AGB'], 'ciqual_code': a['Code CIQUAL'],
             'name_en': a['LCI Name'] if variant else c['name_en'],
             'name_fr': a['Nom du Produit en Français'], 'group_en': c['group_en'],
             'subgroup_en': c['subgroup_en'], 'subsubgroup_en': c['subsubgroup_en'],
             'dqr': float(a['DQR']) if a['DQR'] else None, 'imputed_nutrients': [],
             'eur_per_kg': None, 'price_source': None, 'price_observations': 0, 'price_note': None,
             'eur_per_kg_es': None, 'eur_per_kg_fr': None}
        for key, column in IMPACTS.items():
            f[key] = float(a[column]) if a[column] not in ('', None) else 0.0
        f.update(nutrients_of(c))
        if f['energy_kcal'] is None and None not in (f['protein_g'], f['carbohydrate_g'], f['fat_g']):
            # EU Regulation 1169/2011 conversion factors
            f['energy_kcal'] = round(4 * f['protein_g'] + 4 * f['carbohydrate_g'] + 9 * f['fat_g']
                                     + 2 * (f['fibre_g'] or 0), 1)
            counts['energy_from_macros'] += 1
        f['commodity'] = commodity_of(f)
        reference.append(f)
        roles = roles_of(f)
        if not roles:
            counts['no_meal_role'] += 1
            continue
        tags = diet_tags(f)
        group, factor = eat_group(f, tags)
        f.update({f'is_{k}': v for k, v in tags.items()})
        f['roles_json'] = json.dumps(roles)
        f['eat_group'], f['eat_factor'] = group, factor
        foods.append(f)
    impute(foods)
    for f in foods:
        f['imputed_nutrients'] = json.dumps(f['imputed_nutrients'])
    attach_prices(foods, json.loads(FOOD_PRICES.read_text()))
    disagreement = attach_uncertainty(foods, reference)
    attach_products(foods)
    foods.sort(key=lambda f: (int(f['ciqual_code']), f['code']))
    counts['foods'] = len(foods)
    return foods, {'counts': dict(counts), 'database_disagreement': disagreement}


# --------------------------------------------------------------------------- load

class Foods:
    """Read-only access to ``data/foods.parquet``."""

    def __init__(self, path: Path = FOODS):
        import pyarrow.parquet as pq
        self.rows = {r['code']: r for r in pq.read_table(path).to_pylist()}
        for r in self.rows.values():
            r['roles'] = {role: (d, lo, hi) for role, d, lo, hi in json.loads(r['roles_json'])}
            r['products'] = json.loads(r['products_json'])
            r['imputed'] = json.loads(r['imputed_nutrients'])
            r['tags'] = {k: r[f'is_{k}'] for k in ('meat', 'red_meat', 'fish', 'egg', 'dairy', 'honey')}

    def with_role(self, role: str, pattern: str = 'omnivore', excluded=()) -> list[dict]:
        return [r for r in self.rows.values()
                if role in r['roles'] and allowed(r['tags'], pattern) and r['code'] not in excluded]

    def search(self, text: str, role: str | None = None, limit: int = 30) -> list[dict]:
        words = text.lower().split()
        hits = [r for r in self.rows.values() if (role is None or role in r['roles'])
                and all(w in r['name_en'].lower() for w in words)]
        return sorted(hits, key=lambda r: (len(r['name_en']), r['name_en']))[:limit]

    def price(self, row: dict, country: str | None = None) -> float:
        if country == 'ES' and row['eur_per_kg_es']:
            return row['eur_per_kg_es']
        if country == 'FR' and row['eur_per_kg_fr']:
            return row['eur_per_kg_fr']
        return row['eur_per_kg']


@lru_cache(maxsize=1)
def foods() -> Foods:
    return Foods()
