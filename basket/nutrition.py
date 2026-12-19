"""Nutritional targets and adequacy scores for a day or a week of meals.

Targets are published reference values for healthy adults (18-64), not advice for
one person:

- **EFSA Dietary Reference Values** (EFSA 2017, *Summary report on DRVs for
  nutrients*): population reference intakes (PRI) or adequate intakes (AI). Iron
  for women is the premenopausal PRI; zinc assumes a phytate intake of 600 mg/day.
- **Limits**: saturated fat < 10 % of energy (WHO 2023); salt < 5 g/day (WHO 2012);
  total sugars <= 100 g/day (ANSES 2016, which excludes lactose; counting it here
  makes the limit stricter).
- Protein: at least the EFSA PRI of 0.83 g per kg of body weight and 10 % of energy.

Two nutrients are reported but not constrained, as is usual in diet-optimization
studies: vitamin D (mostly made in the skin; food alone rarely reaches the AI) and
iodine (mostly from iodised salt, which CIQUAL foods do not reflect).

Adequacy is scored with the mean adequacy ratio (MAR: the mean of intake / target,
each ratio capped at 1) and the mean excess ratio (MER: the mean excess over the
limits), following Vieux et al. (2013) and Perignon et al. (2016).
"""
from __future__ import annotations

from dataclasses import dataclass, field

KCAL_DEFAULT = {'female': 2000, 'male': 2500}
WEIGHT_DEFAULT = {'female': 60, 'male': 70}

# nutrient -> (label, unit, female target, male target)
MINIMA = {
    'fibre_g': ('Fibre', 'g', 25, 25),
    'calcium_mg': ('Calcium', 'mg', 950, 950),
    'iron_mg': ('Iron', 'mg', 16, 11),
    'magnesium_mg': ('Magnesium', 'mg', 300, 350),
    'potassium_mg': ('Potassium', 'mg', 3500, 3500),
    'zinc_mg': ('Zinc', 'mg', 8.9, 11.7),
    'vitamin_a_ug': ('Vitamin A', 'µg RE', 650, 750),
    'vitamin_e_mg': ('Vitamin E', 'mg', 11, 13),
    'vitamin_c_mg': ('Vitamin C', 'mg', 95, 110),
    'riboflavin_mg': ('Riboflavin (B2)', 'mg', 1.6, 1.6),
    'folate_ug': ('Folate (B9)', 'µg', 330, 330),
    'vitamin_b12_ug': ('Vitamin B12', 'µg', 4.0, 4.0),
    'epa_dha_g': ('EPA + DHA', 'g', 0.25, 0.25),
}
REPORTED_ONLY = {
    'vitamin_d_ug': ('Vitamin D', 'µg', 15, 15),
    'iodine_ug': ('Iodine', 'µg', 150, 150),
}
B12_SUPPLEMENT_UG = 4.0      # a daily B12 supplement, offered for vegan plans


@dataclass
class Profile:
    sex: str = 'female'
    energy_kcal: float | None = None
    weight_kg: float | None = None
    energy_tolerance: float = 0.10          # daily energy within +/- 10 %
    b12_supplement: bool = False
    min_adequacy: float = 1.0               # share of each minimum met on the weekly average

    def __post_init__(self):
        if self.sex not in KCAL_DEFAULT:
            raise ValueError("sex must be 'female' or 'male'")
        self.energy_kcal = self.energy_kcal or KCAL_DEFAULT[self.sex]
        self.weight_kg = self.weight_kg or WEIGHT_DEFAULT[self.sex]


@dataclass
class Targets:
    energy_kcal: float
    energy_low: float
    energy_high: float
    protein_min_g: float
    sat_fat_max_g: float
    salt_max_g: float
    sugars_max_g: float
    minima: dict = field(default_factory=dict)        # nutrient -> daily minimum
    reported: dict = field(default_factory=dict)      # nutrient -> daily reference, not constrained
    thiamin_min_mg: float = 0.0
    ala_min_g: float = 0.0


def targets(profile: Profile) -> Targets:
    e = profile.energy_kcal
    column = 2 if profile.sex == 'female' else 3
    minima = {n: spec[column] * profile.min_adequacy for n, spec in MINIMA.items()}
    if profile.b12_supplement:
        minima['vitamin_b12_ug'] = max(0.0, minima['vitamin_b12_ug'] - B12_SUPPLEMENT_UG)
    megajoules = e * 4.184 / 1000
    minima['thiamin_mg'] = 0.1 * megajoules * profile.min_adequacy        # EFSA PRI 0.1 mg/MJ
    minima['ala_g'] = 0.005 * e / 9 * profile.min_adequacy                # EFSA AI 0.5 % of energy
    return Targets(
        energy_kcal=e,
        energy_low=e * (1 - profile.energy_tolerance),
        energy_high=e * (1 + profile.energy_tolerance),
        protein_min_g=max(0.83 * profile.weight_kg, 0.10 * e / 4),
        sat_fat_max_g=0.10 * e / 9,
        salt_max_g=5.0,
        sugars_max_g=100.0,
        minima=minima,
        reported={n: spec[column] for n, spec in REPORTED_ONLY.items()},
    )


LABELS = {**{n: (s[0], s[1]) for n, s in MINIMA.items()}, **{n: (s[0], s[1]) for n, s in REPORTED_ONLY.items()},
          'thiamin_mg': ('Thiamin (B1)', 'mg'), 'ala_g': ('Omega-3 ALA', 'g'),
          'energy_kcal': ('Energy', 'kcal'), 'protein_g': ('Protein', 'g'), 'sat_fat_g': ('Saturated fat', 'g'),
          'salt_g': ('Salt', 'g'), 'sugars_g': ('Total sugars', 'g'), 'fat_g': ('Fat', 'g'),
          'carbohydrate_g': ('Carbohydrate', 'g')}


def adequacy(daily: dict, t: Targets, b12_supplement: bool = False) -> dict:
    """Score average daily intakes against the targets.

    Returns per-nutrient ratios, the MAR (minima, each capped at 1, in percent), the
    MER (limits, mean excess in percent) and the list of nutrients below target.
    """
    intake = dict(daily)
    if b12_supplement:
        intake['vitamin_b12_ug'] = intake.get('vitamin_b12_ug', 0) + B12_SUPPLEMENT_UG
        full = {**t.minima, 'vitamin_b12_ug': t.minima['vitamin_b12_ug'] + B12_SUPPLEMENT_UG}
    else:
        full = dict(t.minima)
    minima = {**full, 'protein_g': t.protein_min_g}
    ratios = {n: (intake.get(n, 0) / v if v else 1.0) for n, v in minima.items()}
    limits = {'sat_fat_g': t.sat_fat_max_g, 'salt_g': t.salt_max_g, 'sugars_g': t.sugars_max_g}
    excess = {n: max(0.0, intake.get(n, 0) / v - 1) for n, v in limits.items()}
    return {
        'ratios': ratios,
        'limits': {n: intake.get(n, 0) / v for n, v in limits.items()},
        'mar': 100 * sum(min(1.0, r) for r in ratios.values()) / len(ratios),
        'mer': 100 * sum(excess.values()) / len(excess),
        'below': sorted(n for n, r in ratios.items() if r < 0.999),
        'above': sorted(n for n, e in excess.items() if e > 0.001),
        'reported': {n: intake.get(n, 0) / v for n, v in t.reported.items()},
        'energy_ratio': intake.get('energy_kcal', 0) / t.energy_kcal,
    }
