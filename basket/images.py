"""Product photo references from the pinned Open Food Facts snapshot.

``data/product_images.json`` maps a barcode to one image file recorded in the
``images`` field of the same pinned ``food.parquet`` revision as the catalog
(see ``scripts/fetch_images.py``). The photo itself is served by Open Food Facts;
nothing here downloads it. Products without a recorded image get a generated
family illustration, so every product can be shown with a picture.
"""
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
IMAGES_FILE = ROOT / 'data/product_images.json'
IMAGE_HOST = 'https://images.openfoodfacts.org/images/products'
PREFERRED_SIZES = ('400', '200', 'full', '100')


def product_folder(code: str) -> str:
    """OFF storage folder: codes longer than 8 digits are padded to 13 and split 3/3/3/rest."""
    code = str(code).strip()
    if len(code) <= 8 or not code.isdigit():
        return code
    code = code.zfill(13)
    return f'{code[:3]}/{code[3:6]}/{code[6:9]}/{code[9:]}'


def _size(entry: dict) -> Optional[str]:
    sizes = entry.get('sizes') or {}
    return next((size for size in PREFERRED_SIZES if sizes.get(size)), None)


def choose_image(images: Optional[list], lang: Optional[str] = None) -> Optional[str]:
    """File stem of the best recorded image, e.g. ``front_fr.12.400``; None when none.

    Selected front images are preferred: the product's own language, then English,
    French and any other language in alphabetical order. Without a selected front
    image the earliest uploaded raw image is used, because uploaders usually start
    with the front of the pack. That fallback is a heuristic, not a verified front.
    """
    images = [entry for entry in images or [] if entry and entry.get('key')]
    fronts = {entry['key']: entry for entry in images
              if entry['key'].startswith('front_') and entry.get('rev') is not None and _size(entry)}
    order = [f'front_{lang}'] if lang else []
    order += ['front_en', 'front_fr', *sorted(fronts)]
    for key in order:
        if key in fronts:
            entry = fronts[key]
            return f"{key}.{entry['rev']}.{_size(entry)}"
    raw = sorted((entry for entry in images if entry['key'].isdigit() and _size(entry)),
                 key=lambda entry: int(entry['key']))
    if raw:
        size = _size(raw[0])
        return raw[0]['key'] + ('' if size == 'full' else f'.{size}')
    return None


def image_url(code: str, stem: Optional[str]) -> Optional[str]:
    if not stem:
        return None
    return f'{IMAGE_HOST}/{product_folder(code)}/{stem}.jpg'


FAMILY_ART = {
    # background, accent, emoji
    'yogurts': ('#FDF2F8', '#DB2777', '🥣'),
    'breakfast_cereals': ('#FEF3C7', '#D97706', '🥣'),
    'plant_based_milk_alternatives': ('#ECFDF5', '#059669', '🥛'),
    None: ('#F1F5F9', '#475569', '🛒'),
}
FAMILY_EMOJI = {'yogurts': '🍦', 'breakfast_cereals': '🌾', 'plant_based_milk_alternatives': '🥛'}


def placeholder_url(family: Optional[str] = None, name: str = '') -> str:
    """A generated SVG card (data URI) for products without a recorded photo."""
    background, accent, _ = FAMILY_ART.get(family, FAMILY_ART[None])
    emoji = FAMILY_EMOJI.get(family, '🛒')
    initials = ''.join(word[0] for word in name.split()[:2] if word[:1].isalnum()).upper() or '·'
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400">'
        f'<rect width="400" height="400" fill="{background}"/>'
        f'<circle cx="200" cy="170" r="96" fill="#fff" stroke="{accent}" stroke-opacity=".25" stroke-width="6"/>'
        f'<text x="200" y="205" font-size="96" text-anchor="middle">{emoji}</text>'
        f'<text x="200" y="330" font-family="Helvetica,Arial,sans-serif" font-size="44" '
        f'font-weight="700" fill="{accent}" text-anchor="middle">{initials}</text>'
        '<text x="200" y="370" font-family="Helvetica,Arial,sans-serif" font-size="20" '
        f'fill="{accent}" fill-opacity=".7" text-anchor="middle">no photo in source</text>'
        '</svg>'
    )
    return 'data:image/svg+xml;utf8,' + quote(svg)


@lru_cache(maxsize=1)
def load_images(path: Path = IMAGES_FILE) -> dict:
    """Barcode → image file stem; empty when the reference file has not been built."""
    if not path.exists():
        return {}
    return json.loads(path.read_text())['images']


def photo(code: str, family: Optional[str] = None, name: str = '') -> str:
    """Remote OFF photo URL when one is recorded, otherwise a generated illustration."""
    return image_url(code, load_images().get(str(code))) or placeholder_url(family, name)
