"""Resolve Open Food Facts place tags to points on a world map.

Two fields of the pinned snapshot carry geography. ``countries_tags`` says where
a product is sold; ``origins_tags`` says where its ingredients come from. Both
are free-form tag lists: a tag may name a country, a region, a language-prefixed
phrase, or nothing locatable at all.

Only a tag that names a country in ``COUNTRIES`` is resolved. Everything else is
counted as unresolved and reported, so a map never implies coverage it does not
have. The coordinates below are the usual reference centroids of each country,
rounded to one decimal; they place a marker, and nothing in the project is
computed from them.
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
PLACES_FILE = DATA / 'product_places.json'

COUNTRIES = {
    'andorra': ('Andorra', 42.5, 1.6), 'armenia': ('Armenia', 40.1, 45.0),
    'australia': ('Australia', -25.3, 133.8), 'austria': ('Austria', 47.5, 14.6),
    'belgium': ('Belgium', 50.6, 4.6), 'bolivia': ('Bolivia', -16.3, -64.7),
    'bosnia-and-herzegovina': ('Bosnia and Herzegovina', 44.0, 18.0),
    'bulgaria': ('Bulgaria', 42.8, 25.2), 'canada': ('Canada', 58.0, -102.0),
    'china': ('China', 35.9, 104.2), 'croatia': ('Croatia', 45.1, 15.2),
    'czech-republic': ('Czech Republic', 49.8, 15.5), 'denmark': ('Denmark', 56.0, 10.0),
    'estonia': ('Estonia', 58.6, 25.0), 'finland': ('Finland', 64.0, 26.0),
    'france': ('France', 46.6, 2.5), 'germany': ('Germany', 51.1, 10.4),
    'greece': ('Greece', 39.1, 22.0), 'guadeloupe': ('Guadeloupe', 16.2, -61.6),
    'hong-kong': ('Hong Kong', 22.3, 114.2), 'hungary': ('Hungary', 47.2, 19.4),
    'iceland': ('Iceland', 64.9, -18.6), 'india': ('India', 22.4, 78.7),
    'ireland': ('Ireland', 53.2, -8.0), 'italy': ('Italy', 42.8, 12.6),
    'japan': ('Japan', 36.6, 138.2), 'jordan': ('Jordan', 31.3, 36.8),
    'latvia': ('Latvia', 56.9, 24.9), 'lithuania': ('Lithuania', 55.3, 23.9),
    'luxembourg': ('Luxembourg', 49.8, 6.1), 'madagascar': ('Madagascar', -19.4, 46.7),
    'martinique': ('Martinique', 14.6, -61.0), 'mexico': ('Mexico', 23.9, -102.5),
    'moldova': ('Moldova', 47.2, 28.5), 'montenegro': ('Montenegro', 42.8, 19.3),
    'morocco': ('Morocco', 31.8, -7.1), 'netherlands': ('Netherlands', 52.1, 5.6),
    'new-caledonia': ('New Caledonia', -21.3, 165.3), 'norway': ('Norway', 64.6, 12.1),
    'panama': ('Panama', 8.5, -80.1), 'poland': ('Poland', 52.1, 19.4),
    'portugal': ('Portugal', 39.6, -8.0), 'reunion': ('Reunion', -21.1, 55.5),
    'romania': ('Romania', 45.9, 25.0), 'saudi-arabia': ('Saudi Arabia', 24.1, 44.5),
    'serbia': ('Serbia', 44.2, 20.8), 'singapore': ('Singapore', 1.4, 103.8),
    'slovakia': ('Slovakia', 48.7, 19.5), 'slovenia': ('Slovenia', 46.1, 14.8),
    'spain': ('Spain', 40.2, -3.6), 'sweden': ('Sweden', 62.8, 16.7),
    'switzerland': ('Switzerland', 46.8, 8.2), 'thailand': ('Thailand', 15.1, 101.0),
    'turkey': ('Turkey', 39.1, 35.2), 'ukraine': ('Ukraine', 49.0, 31.4),
    'united-arab-emirates': ('United Arab Emirates', 24.0, 54.0),
    'united-kingdom': ('United Kingdom', 54.1, -2.9),
    'united-states': ('United States', 39.8, -98.6), 'uruguay': ('Uruguay', -32.8, -56.0),
}


def country_of(tag):
    """The country key a tag names, or None when it names something else.

    Only an ``en:`` tag whose remainder is a country in ``COUNTRIES`` resolves.
    A region, a continent, a language-prefixed phrase and ``en:world`` do not.
    """
    if not isinstance(tag, str) or not tag.startswith('en:'):
        return None
    key = tag[3:].strip().lower()
    return key if key in COUNTRIES else None


def load(path=PLACES_FILE):
    """The committed place tags: barcode to its sold and origin tag lists."""
    return json.loads(Path(path).read_text())['products']


def header(path=PLACES_FILE):
    """The committed place file without its products: version, revision, counts."""
    payload = json.loads(Path(path).read_text())
    return {key: value for key, value in payload.items() if key != 'products'}


def counts(places, codes, field='countries'):
    """How many of ``codes`` name each country, and how many resolve to none.

    Returns ``(by_country, unresolved, listed)``: a dictionary from country key
    to product count, the number of products with tags but no country among
    them, and the number of products that carry any tag at all.
    """
    by_country, unresolved, listed = {}, 0, 0
    for code in codes:
        tags = (places.get(str(code)) or {}).get(field) or []
        if not tags:
            continue
        listed += 1
        found = {country for country in map(country_of, tags) if country}
        if not found:
            unresolved += 1
        for country in found:
            by_country[country] = by_country.get(country, 0) + 1
    return by_country, unresolved, listed


def project(latitude, longitude, width=640, height=320):
    """Equirectangular pixel position of one point, north up.

    The whole world fills the box: longitude -180 to 180 across the width and
    latitude 90 to -90 down the height. It distorts area far from the equator,
    which is acceptable for placing a marker.
    """
    x = (longitude + 180.0) / 360.0 * width
    y = (90.0 - latitude) / 180.0 * height
    return x, y


def points(by_country, width=640, height=320):
    """One marker per country, largest first so smaller ones draw on top."""
    marks = []
    for key, count in by_country.items():
        name, latitude, longitude = COUNTRIES[key]
        x, y = project(latitude, longitude, width, height)
        marks.append({'country': key, 'name': name, 'count': count, 'x': x, 'y': y})
    marks.sort(key=lambda mark: (-mark['count'], mark['country']))
    return marks
