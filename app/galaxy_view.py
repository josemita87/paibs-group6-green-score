"""The product galaxy: every product of the three families as one dot.

``basket.neighbourhood.galaxy`` places each product on a square from a
two-dimensional projection of its encoder vector, and the products of one
family fall into their own cloud. The encoder only ever read the product name
and the ingredient text, and was never told the family, so the clouds are a
result and not a drawing choice. ``family_neighbour_rate`` counts the share of
products whose nearest neighbour sits in the same family, and ``card`` prints
that share beside the picture.

Both functions here are pure: they read no file, import no Streamlit, and
return strings. ``svg`` returns a standalone SVG document with its own style
block and no external font, because ``card`` serves it as a ``data:`` image.
Streamlit's ``st.html`` strips an inline ``<svg>`` element, so the picture has
to travel inside an ``<img>``.
"""
from html import escape
from typing import Iterable, Mapping, Sequence, Tuple
from urllib.parse import quote

PANEL = '#0b1f17'
PANEL_EDGE = '#17402f'
GREEN = '#12824c'
AMBER = '#f4a40b'
MUTED = '#5b6b62'
LINE = '#e3e9e4'
INK = '#17251d'
DEEP = '#0b3d2a'

FAMILY_STYLE = {
    'breakfast_cereals': ('Breakfast cereals', '#f4a40b'),
    'plant_based_milk_alternatives': ('Plant drinks', '#4fc3f7'),
    'yogurts': ('Yogurts', '#5ee6a8'),
}

OTHER = ('Other', '#b7c3bb')
STAGGER = 12          # number of fade-in buckets for the dots
STAGGER_STEP = 70     # milliseconds between buckets, so the dots land by ~840ms


def _style(family_keys: Sequence[str]) -> str:
    """The SVG style block, with one dot class per family and the fade buckets."""
    dots = ''.join(f'.f{index} {{ fill:{colour}; }}\n'
                   for index, colour in enumerate(family_keys))
    waits = ''.join(f'.s{bucket} {{ animation-delay:{bucket * STAGGER_STEP}ms; }}\n'
                    for bucket in range(STAGGER))
    return ('<style>\n'
            'text { font-family: Helvetica, Arial, sans-serif; }\n'
            f'.panel {{ fill:{PANEL}; stroke:{PANEL_EDGE}; stroke-width:1; }}\n'
            '.grid { stroke:#17402f; stroke-width:1; opacity:.55; }\n'
            '.dot { opacity:.78; animation: rise .55s ease-out both; }\n'
            '.glow { opacity:.14; animation: rise .55s ease-out both; }\n'
            f'.arrow {{ fill:none; stroke:{AMBER}; stroke-width:2.2; stroke-linecap:round;\n'
            '  stroke-dasharray:800; stroke-dashoffset:800;\n'
            '  animation: draw .75s ease-out both; animation-delay:900ms; }\n'
            f'.tip {{ fill:{AMBER}; opacity:0; animation: show .3s ease-out both;\n'
            '  animation-delay:1480ms; }\n'
            f'.fx {{ fill:{OTHER[1]}; }}\n'
            f'.caption {{ font-size:10px; font-weight:700; fill:#7f9a8c; letter-spacing:.06em; }}\n'
            + dots + waits +
            '@keyframes rise { from { opacity:0; } }\n'
            '@keyframes draw { to { stroke-dashoffset:0; } }\n'
            '@keyframes show { to { opacity:1; } }\n'
            '</style>')


def svg(points: list, families: Mapping[str, Tuple[str, str]],
        marks: Iterable[Tuple[int, int]] = (),
        size: Tuple[int, int] = (640, 420)) -> str:
    """A standalone SVG document of the whole catalogue, one dot per product.

    ``points`` comes from ``basket.neighbourhood.galaxy``: each item carries a
    ``group_id``, a ``family`` and an ``x`` and ``y`` in [-1, 1]. ``families``
    maps a family key to ``(label, hex colour)``; a product of any other family
    is drawn grey. Each pair in ``marks`` is ``(before_group_id,
    after_group_id)`` and is drawn as an arrow with an arrowhead from the first
    product to the second; a pair naming an identifier that is not in
    ``points`` is skipped.

    The dots fade in in buckets and the arrows draw themselves in, all within
    about 1.5 seconds. The document carries its own style block and names its
    own font, because it is served as an image and inherits no page CSS.
    """
    width, height = int(size[0]), int(size[1])
    pad = 26
    keys = list(families)
    index_of = {key: order for order, key in enumerate(keys)}
    located = {point['group_id']: point for point in points}

    def place(point):
        """Screen position, with x and y clamped so no dot leaves the panel."""
        x = min(max(float(point['x']), -1.0), 1.0)
        y = min(max(float(point['y']), -1.0), 1.0)
        half_w, half_h = (width - 2 * pad) / 2, (height - 2 * pad) / 2
        return pad + half_w * (1 + x), pad + half_h * (1 + y)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}">', _style([families[key][1] for key in keys])]
    parts.append(f'<rect class="panel" x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14"/>')
    for share in (0.25, 0.5, 0.75):
        x = pad + (width - 2 * pad) * share
        y = pad + (height - 2 * pad) * share
        parts.append(f'<line class="grid" x1="{x:.1f}" y1="{pad}" x2="{x:.1f}" y2="{height - pad}"/>')
        parts.append(f'<line class="grid" x1="{pad}" y1="{y:.1f}" x2="{width - pad}" y2="{y:.1f}"/>')

    for order, point in enumerate(points):
        x, y = place(point)
        family = str(point.get('family', ''))
        shade = f'f{index_of[family]}' if family in index_of else 'fx'
        bucket = f's{order % STAGGER}'
        parts.append(f'<circle class="glow {shade} {bucket}" cx="{x:.1f}" cy="{y:.1f}" r="6"/>')
        parts.append(f'<circle class="dot {shade} {bucket}" cx="{x:.1f}" cy="{y:.1f}" r="2.4"/>')

    for before_id, after_id in marks:
        start, end = located.get(before_id), located.get(after_id)
        if start is None or end is None:
            continue
        x1, y1 = place(start)
        x2, y2 = place(end)
        parts.append(f'<path class="arrow" d="M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}"/>')
        parts.append(_head(x1, y1, x2, y2))

    parts.append(f'<text class="caption" x="{pad}" y="{height - 10}">'
                 'TWO-DIMENSIONAL PROJECTION OF THE ENCODER VECTORS</text>')
    parts.append('</svg>')
    return ''.join(parts)


def _head(x1: float, y1: float, x2: float, y2: float, length: float = 9.0,
          spread: float = 4.6) -> str:
    """An arrowhead triangle at (x2, y2), pointing away from (x1, y1)."""
    dx, dy = x2 - x1, y2 - y1
    span = (dx * dx + dy * dy) ** 0.5 or 1.0
    ux, uy = dx / span, dy / span
    base_x, base_y = x2 - ux * length, y2 - uy * length
    left = (base_x - uy * spread, base_y + ux * spread)
    right = (base_x + uy * spread, base_y - ux * spread)
    return (f'<polygon class="tip" points="{x2:.1f},{y2:.1f} '
            f'{left[0]:.1f},{left[1]:.1f} {right[0]:.1f},{right[1]:.1f}"/>')


def card(points: list, families: Mapping[str, Tuple[str, str]], rate: float,
         marks: Iterable[Tuple[int, int]] = (),
         title: str = 'The catalogue, as the encoder sees it',
         note: str = ('The encoder read only the product name and the ingredient text. '
                      'It was never given the family, yet the families separate.')) -> str:
    """A titled card holding the galaxy picture, the rate and a family legend.

    ``rate`` is the share in [0, 1] of products whose nearest neighbour is of
    the same family, from ``basket.neighbourhood.family_neighbour_rate``; it is
    printed as a percentage. The legend names every family in ``families`` with
    its colour and how many products of it are in ``points``. All text taken
    from the data is escaped.
    """
    marks = list(marks)
    source = 'data:image/svg+xml;utf8,' + quote(svg(points, families, marks))
    counts = {}
    for point in points:
        family = str(point.get('family', ''))
        counts[family] = counts.get(family, 0) + 1

    legend = ''.join(
        f'<li><i style="background:{escape(str(families[key][1]))}"></i>'
        f'<span>{escape(str(families[key][0]))}</span>'
        f'<em>{counts.get(key, 0)} products</em></li>'
        for key in families)

    return (f'{CARD_STYLE}<div class="galaxy"><h4>{escape(str(title))}</h4>'
            f'<div class="cap">{escape(str(note))}</div>'
            f'<img src="{source}" alt="Every product of the three families as one dot, '
            f'placed by encoder similarity">'
            f'<div class="rate"><b>{rate * 100:.2f}%</b>'
            f'<span>of the {len(points)} products have their nearest neighbour '
            f'in the same family</span></div>'
            f'<ul class="legend">{legend}</ul></div>')


CARD_STYLE = f"""<style>
.galaxy {{ background:#fff; border:1px solid {LINE}; border-radius:16px; padding:14px;
  box-shadow:0 1px 2px rgba(16,40,28,.06),0 4px 16px rgba(16,40,28,.06);
  font-family:'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; color:{INK}; }}
.galaxy h4 {{ font-size:15px; font-weight:800; margin:0 0 3px; padding:0; letter-spacing:-.01em; }}
.galaxy .cap {{ font-size:12.5px; color:{MUTED}; line-height:1.4; margin-bottom:10px; }}
.galaxy img {{ display:block; width:100%; height:auto; border-radius:14px; }}
.galaxy .rate {{ display:flex; align-items:baseline; gap:10px; margin-top:12px; }}
.galaxy .rate b {{ font-size:26px; font-weight:800; color:{GREEN}; letter-spacing:-.02em; }}
.galaxy .rate span {{ font-size:12.5px; color:{MUTED}; line-height:1.35; }}
.galaxy .legend {{ list-style:none; display:flex; flex-wrap:wrap; gap:8px 18px;
  margin:12px 0 0; padding:10px 0 0; border-top:1px solid {LINE}; }}
.galaxy .legend li {{ display:flex; align-items:center; gap:7px; }}
.galaxy .legend i {{ width:10px; height:10px; border-radius:50%; flex:none;
  box-shadow:0 0 0 3px rgba(18,130,76,.08); }}
.galaxy .legend span {{ font-size:12.5px; font-weight:650; color:{DEEP}; }}
.galaxy .legend em {{ font-style:normal; font-size:11.5px; font-weight:600; color:{MUTED}; }}
</style>"""
