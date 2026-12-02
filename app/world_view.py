"""Draw the place tags of a set of products on a world map.

``basket.places`` resolves the ``countries_tags`` and ``origins_tags`` of the
pinned snapshot to country markers; this module turns those markers into a
picture. ``svg`` builds a standalone document and ``card`` serves it as an
image inside a titled block, the same way ``app.ui.neighbourhood_card`` serves
its neighbourhood map: Streamlit's ``st.html`` strips an inline ``<svg>``, so
the document is embedded as a ``data:`` URI.

The picture states its own coverage instead of hiding it. A country that
``basket.places.COUNTRIES`` has no coordinate for is not drawn, and the caption
reports how many products carry a tag at all and how many of those resolve to
no country. No coordinate and no count is invented here; both arrive from the
caller.
"""
from html import escape
from urllib.parse import quote

GREEN_900 = '#0b3d2a'
GREEN_700 = '#0f6b3f'
GREEN_600 = '#12824c'
GREEN_100 = '#dcefe2'
GREEN_50 = '#eef7f1'
INK = '#17251d'
MUTED = '#5b6b62'
LINE = '#e3e9e4'
AMBER = '#f4a40b'
CARD = '#ffffff'

MERIDIAN_STEP = 30.0
PARALLEL_STEP = 30.0
LABELLED = 5
MIN_RADIUS = 3.6
MAX_RADIUS = 26.0

MAP_STYLE = f"""<style>
text {{ font-family: Helvetica, Arial, sans-serif; }}
.sea {{ fill:{GREEN_50}; stroke:{LINE}; stroke-width:1; }}
.grat {{ fill:none; stroke:{GREEN_100}; stroke-width:1; }}
.equator {{ fill:none; stroke:{GREEN_100}; stroke-width:1.4; stroke-dasharray:5 4; }}
.mark {{ fill:{GREEN_600}; fill-opacity:.42; stroke:{GREEN_700}; stroke-width:1.4;
  animation: rise .45s ease-out both; }}
.mark.pick {{ fill:{AMBER}; fill-opacity:.5; stroke:{AMBER}; }}
.ring {{ fill:none; stroke:{AMBER}; stroke-width:1.6; stroke-dasharray:3 3; opacity:.85;
  animation: rise .45s ease-out both; }}
.lead {{ stroke:{GREEN_700}; stroke-width:1; opacity:.3;
  animation: show .45s ease-out both; }}
.key {{ fill:{GREEN_600}; fill-opacity:.42; stroke:{GREEN_700}; stroke-width:1.4;
  animation: show .45s ease-out both; }}
.key.pick {{ fill:{AMBER}; fill-opacity:.5; stroke:{AMBER}; }}
.name {{ font-size:10.5px; font-weight:700; fill:{GREEN_900};
  animation: show .45s ease-out both; }}
.tally {{ font-size:10.5px; font-weight:600; fill:{MUTED};
  animation: show .45s ease-out both; }}
@keyframes show {{ from {{ opacity:0; }} }}
@keyframes rise {{ from {{ opacity:0; transform: scale(.45); transform-box: fill-box;
  transform-origin: center; }} }}
</style>"""


def _radius(count, largest):
    """Marker radius on a square-root scale, with a visible floor.

    Area grows with the count, so the largest country does not swallow the map.
    """
    if count <= 0 or largest <= 0:
        return MIN_RADIUS
    share = (float(count) / float(largest)) ** 0.5
    return MIN_RADIUS + (MAX_RADIUS - MIN_RADIUS) * share


def svg(marks, size=(640, 320), highlight=()):
    """A standalone SVG document placing one circle per country marker.

    ``marks`` comes from ``basket.places.points`` called with the same ``size``,
    largest count first. A graticule of meridians and parallels reads the box as
    a world map. Each circle has a radius on a square-root scale of its count,
    the largest few carry their country name and count, and every key in
    ``highlight`` is drawn in amber with a ring around it.

    The document carries its own style block and names its font there, because
    ``card`` serves it as an image, where page CSS does not reach.
    """
    width, height = float(size[0]), float(size[1])
    chosen = set(highlight)
    ordered = list(marks)
    largest = max((mark['count'] for mark in ordered), default=0)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" height="{height:g}" '
             f'viewBox="0 0 {width:g} {height:g}">', MAP_STYLE,
             f'<rect class="sea" x="0.5" y="0.5" width="{width - 1:g}" height="{height - 1:g}" rx="10"/>']

    longitude = -180.0 + MERIDIAN_STEP
    while longitude < 180.0:
        x = (longitude + 180.0) / 360.0 * width
        parts.append(f'<line class="grat" x1="{x:.1f}" y1="1" x2="{x:.1f}" y2="{height - 1:g}"/>')
        longitude += MERIDIAN_STEP

    latitude = 90.0 - PARALLEL_STEP
    while latitude > -90.0:
        y = (90.0 - latitude) / 180.0 * height
        style = 'equator' if abs(latitude) < 1e-9 else 'grat'
        parts.append(f'<line class="{style}" x1="1" y1="{y:.1f}" x2="{width - 1:g}" y2="{y:.1f}"/>')
        latitude -= PARALLEL_STEP

    for order, mark in enumerate(ordered):
        x, y = float(mark['x']), float(mark['y'])
        radius = _radius(mark['count'], largest)
        wait = f'style="animation-delay:{min(60 + order * 45, 1100)}ms"'
        picked = mark['country'] in chosen
        parts.append(f'<circle class="mark{" pick" if picked else ""}" cx="{x:.1f}" cy="{y:.1f}" '
                     f'r="{radius:.1f}" {wait}/>')
        if picked:
            parts.append(f'<circle class="ring" cx="{x:.1f}" cy="{y:.1f}" '
                         f'r="{radius + 5.0:.1f}" {wait}/>')

    # The largest counts sit close together in western Europe, where a label on
    # each marker covers the next. They are named in a stack in the empty lower
    # left instead, each row joined to its marker by a thin line.
    named = ordered[:LABELLED]
    row_height = 15.0
    top = height - 12.0 - row_height * len(named)
    for order, mark in enumerate(named):
        x, y = float(mark['x']), float(mark['y'])
        radius = _radius(mark['count'], largest)
        row_y = top + row_height * order
        wait = f'style="animation-delay:{min(420 + order * 60, 1250)}ms"'
        parts.append(f'<line class="lead" x1="26" y1="{row_y - 3.5:.1f}" x2="{x:.1f}" y2="{y:.1f}" '
                     f'{wait}/>')
        parts.append(f'<circle class="key{" pick" if mark["country"] in chosen else ""}" cx="20" '
                     f'cy="{row_y - 3.5:.1f}" r="4" {wait}/>')
        parts.append(f'<text class="name" x="30" y="{row_y:.1f}" {wait}>'
                     f'{escape(str(mark["name"]))}</text>')
        parts.append(f'<text class="tally" x="{30 + 6.3 * len(str(mark["name"])) + 6:.1f}" '
                     f'y="{row_y:.1f}" {wait}>{int(mark["count"])}</text>')

    parts.append('</svg>')
    return ''.join(parts)


def card(marks, unresolved, listed, total, title='Where these products are sold',
         note='Circle area grows with the number of products, not their score.',
         highlight=()):
    """A titled card holding the world map and a caption stating its coverage.

    ``listed`` of ``total`` products carry a place tag, and ``unresolved`` of
    those listed carry tags that name no country in
    ``basket.places.COUNTRIES`` - a region, a continent, ``en:world`` or free
    text. Both numbers are printed, so the map is read for what it covers.
    """
    source = 'data:image/svg+xml;utf8,' + quote(svg(marks, highlight=highlight))
    drawn = len(list(marks))
    caption = (f'{listed} of {total} products carry a place tag, across {drawn} '
               f'{"country" if drawn == 1 else "countries"}. '
               f'{unresolved} of those {listed} name no country on this map '
               f'(a region, a continent, en:world or free text) and are not drawn.')

    return (f'<div class="worldmap" style="background:{CARD};border:1px solid {LINE};'
            f'border-radius:16px;padding:12px 12px 10px">'
            f'<h4 style="margin:0 0 2px;padding:0;font-size:14px;font-weight:800;color:{INK}">'
            f'{escape(str(title))}</h4>'
            f'<div style="font-size:12px;color:{MUTED};line-height:1.35;margin-bottom:6px">'
            f'{escape(str(note))}</div>'
            f'<img style="display:block;width:100%;height:auto" src="{source}" '
            f'alt="World map of the countries these products are tagged with">'
            f'<div style="font-size:11.5px;color:{MUTED};line-height:1.4;margin-top:6px">'
            f'{escape(caption)}</div></div>')
