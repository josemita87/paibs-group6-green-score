"""Illustrative usual weeks to start from.

These are *examples written by the team*, not survey data: three plausible weeks
of a French or Spanish adult, built from CIQUAL foods with ordinary portions.
They give the optimizer something to change and the user something to edit. A
real deployment would start from the user's own week (or from a dietary survey
such as INCA3 or ENALIA, which the project does not have).

A week is a mapping ``(day, meal, slot) -> (CIQUAL code, grams)``; see
``basket/planner.py`` for the meal structure.
"""
from __future__ import annotations

from basket.planner import DAYS

# Meal templates: slot -> (CIQUAL code, grams)
B = {
    'baguette_butter_coffee': {'base': ('7001', 80), 'spread': ('16402', 10), 'dairy': ('19041', 100),
                               'drink': ('18004', 150)},
    'croissant_coffee': {'base': ('7620', 60), 'dairy': ('19041', 150), 'drink': ('18004', 150)},
    'cornflakes_milk_juice': {'base': ('32005', 45), 'dairy': ('19041', 200), 'drink': ('2012', 150)},
    'bread_fruit_coffee': {'base': ('7100', 70), 'fruit': ('13034', 150), 'dairy': ('19041', 100),
                           'drink': ('18004', 150)},
    'muesli_yogurt_banana': {'base': ('32128', 45), 'dairy': ('19593', 125), 'fruit': ('13005', 120),
                             'drink': ('18020', 200)},
    'chocolate_cereal_milk': {'base': ('32002', 50), 'dairy': ('19041', 250)},
    'toast_jam': {'base': ('7200', 60), 'spread': ('31024', 20), 'dairy': ('19041', 200), 'drink': ('18073', 150)},
}

OMNIVORE = {
    'breakfast': ['baguette_butter_coffee', 'cornflakes_milk_juice', 'baguette_butter_coffee',
                  'cornflakes_milk_juice', 'baguette_butter_coffee', 'croissant_coffee', 'croissant_coffee'],
    'lunch': [
        {'protein': ('6207', 150), 'starch': ('4030', 180), 'vegetable': ('25604', 80), 'bread': ('7001', 40),
         'dessert': ('19593', 125), 'fat': ('17440', 10)},
        {'dish': ('25085', 350), 'dessert': ('12001', 30), 'bread': ('7001', 40)},
        {'protein': ('36018', 140), 'starch': ('9104', 180), 'vegetable': ('20030', 150), 'dessert': ('13039', 150),
         'fat': ('17270', 10)},
        {'dish': ('25517', 220), 'dessert': ('19593', 125)},
        {'protein': ('26229', 130), 'starch': ('9811', 180), 'vegetable': ('20006', 120), 'dessert': ('19593', 125),
         'fat': ('17270', 10)},
        {'dish': ('26274', 300), 'dessert': ('39515', 80)},
        {'protein': ('21503', 150), 'starch': ('4026', 200), 'vegetable': ('20030', 150), 'dessert': ('23490', 100),
         'bread': ('7001', 40), 'fat': ('17270', 10)},
    ],
    'dinner': [
        {'protein': ('22509', 120), 'starch': ('4003', 150), 'vegetable': ('25604', 80), 'bread': ('7001', 40),
         'dessert': ('12115', 30)},
        {'protein': ('28910', 80), 'starch': ('9811', 180), 'vegetable': ('20047_1', 120), 'dessert': ('19593', 125)},
        {'dish': ('25405', 200), 'vegetable': ('25604', 80), 'dessert': ('13038', 100)},
        {'protein': ('30011', 120), 'starch': ('4003', 200), 'vegetable': ('20008', 120), 'dessert': ('19593', 125),
         'fat': ('16402', 10)},
        {'dish': ('25413', 250), 'dessert': ('39515', 80)},
        {'protein': ('26039', 100), 'starch': ('9104', 180), 'vegetable': ('20047_1', 120), 'dessert': ('12001', 30),
         'bread': ('7001', 40)},
        {'protein': ('6253', 120), 'starch': ('9811', 180), 'vegetable': ('20021', 150), 'dessert': ('19593', 125),
         'fat': ('17270', 10)},
    ],
    'snack': [{'snack': ('24000', 30)}, {'snack': ('13039', 150)}, {'snack': ('24000', 30)},
              {'snack': ('13039', 150)}, {'snack': ('24000', 30)}, {'snack': ('31004', 20)}, {}],
}

MEDITERRANEAN = {
    'breakfast': ['bread_fruit_coffee', 'muesli_yogurt_banana', 'bread_fruit_coffee', 'muesli_yogurt_banana',
                  'bread_fruit_coffee', 'croissant_coffee', 'bread_fruit_coffee'],
    'lunch': [
        {'protein': ('20505', 200), 'starch': ('9104', 150), 'vegetable': ('20047_1', 120), 'dessert': ('13034', 150),
         'bread': ('7100', 40), 'fat': ('17270', 10)},
        {'protein': ('36018', 130), 'starch': ('9683', 160), 'vegetable': ('20021', 150), 'dessert': ('19593', 125),
         'fat': ('17270', 10)},
        {'protein': ('26120', 150), 'starch': ('4003', 200), 'vegetable': ('20030', 150), 'dessert': ('13039', 150),
         'bread': ('7100', 40), 'fat': ('17270', 10)},
        {'protein': ('20507', 200), 'starch': ('9811', 150), 'vegetable': ('20006', 120), 'dessert': ('13005', 120),
         'fat': ('17270', 10)},
        {'protein': ('26040', 90), 'starch': ('4003', 200), 'vegetable': ('20047_1', 150), 'dessert': ('19593', 125),
         'bread': ('7100', 40)},
        {'dish': ('25138', 350), 'dessert': ('13034', 150)},
        {'protein': ('28007', 130), 'starch': ('4026', 200), 'vegetable': ('20030', 150), 'dessert': ('23490', 90),
         'bread': ('7100', 40), 'fat': ('17270', 10)},
    ],
    'dinner': [
        {'protein': ('22510', 150), 'starch': ('4003', 120), 'vegetable': ('25604', 80),
         'bread': ('7100', 40), 'dessert': ('19593', 125)},
        {'dish': ('25131', 300), 'vegetable': ('25604', 80), 'dessert': ('13039', 150)},
        {'protein': ('26039', 100), 'starch': ('9811', 160), 'vegetable': ('20047_1', 120), 'dessert': ('12001', 30)},
        {'dish': ('25150', 300), 'dessert': ('19593', 125)},
        {'protein': ('22011', 100), 'starch': ('9104', 150), 'vegetable': ('20021', 150), 'dessert': ('13034', 150),
         'fat': ('17270', 10)},
        {'dish': ('25404', 300), 'vegetable': ('25604', 80)},
        {'protein': ('26025', 140), 'starch': ('4003', 180), 'vegetable': ('20006', 120), 'dessert': ('19593', 125),
         'fat': ('17270', 10)},
    ],
    'snack': [{'snack': ('15041', 25)}, {'snack': ('13039', 150)}, {'snack': ('19593', 125)},
              {'snack': ('15041', 25)}, {'snack': ('13005', 120)}, {}, {'snack': ('13039', 150)}],
}

STUDENT = {
    'breakfast': ['chocolate_cereal_milk', 'toast_jam', 'chocolate_cereal_milk', 'toast_jam',
                  'chocolate_cereal_milk', 'croissant_coffee', 'toast_jam'],
    'lunch': [
        {'dish': ('25517', 230), 'dessert': ('19593', 125)},
        {'protein': ('28910', 80), 'starch': ('9811', 220), 'vegetable': ('20048', 80), 'fat': ('17440', 10)},
        {'dish': ('25085', 380)},
        {'protein': ('22010', 100), 'starch': ('4030', 200), 'vegetable': ('25604', 60), 'dessert': ('19593', 125)},
        {'dish': ('25413', 250)},
        {'protein': ('6253', 120), 'starch': ('9811', 220), 'vegetable': ('20048', 80), 'fat': ('17440', 10)},
        {'dish': ('25435', 330)},
    ],
    'dinner': [
        {'protein': ('30005', 120), 'starch': ('4030', 200), 'vegetable': ('25604', 60)},
        {'dish': ('25404', 320)},
        {'protein': ('26039', 100), 'starch': ('9104', 200), 'vegetable': ('20048', 80), 'dessert': ('19593', 125)},
        {'dish': ('25135', 350)},
        {'protein': ('36006', 130), 'starch': ('4030', 200), 'vegetable': ('25604', 60)},
        {'dish': ('25462', 330)},
        {'protein': ('22509', 120), 'starch': ('9811', 200), 'vegetable': ('20048', 80), 'dessert': ('19593', 125)},
    ],
    'snack': [{'snack': ('24000', 40)}, {'snack': ('31004', 25)}, {'snack': ('24000', 40)},
              {'snack': ('31004', 25)}, {'snack': ('24000', 40)}, {}, {'snack': ('13039', 150)}],
}

PERSONAS = {
    'omnivore': ('Typical omnivore', 'Meat or fish at most meals, bread and coffee breakfasts, a ready meal or '
                                     'sandwich a few times a week.', OMNIVORE),
    'mediterranean': ('Mediterranean', 'Legumes twice a week, fish, olive oil, fruit for dessert.', MEDITERRANEAN),
    'student': ('Student on a budget', 'Pasta, ready meals and fast food, few vegetables.', STUDENT),
}


def week(persona: str) -> dict:
    """The usual week of a persona as ``(day, meal, slot) -> (code, grams)``."""
    spec = PERSONAS[persona][2]
    out = {}
    for i, day in enumerate(DAYS):
        for meal in ('breakfast', 'lunch', 'dinner', 'snack'):
            template = spec[meal][i]
            slots = B[template] if isinstance(template, str) else template
            for slot, (code, grams) in slots.items():
                out[(day, meal, slot)] = (code, float(grams))
    return out
