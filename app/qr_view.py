"""QR codes that send a visitor's phone straight to one product.

At the expo a visitor points a phone at a QR code on the screen and the shop
opens on the phone with that barcode already filled in. These functions build
the link, the QR image and the markup around it. They are pure: no Streamlit
import, no network call, no file read.

The markup is an ``<img>`` whose ``src`` is a ``data:`` URI, the same shape
``ui.neighbourhood_card`` uses, because ``st.html`` drops an inline ``<svg>``
element but keeps such an image.

Every value that comes from data is escaped with ``html.escape``, so a product
label cannot inject markup.

NOTE ON THE LINK SHAPE: the app does not read a query parameter yet. The shop
takes a barcode only through the header text input, whose widget key is
``barcode`` (``app/ui.py``), which ``app/streamlit_app.py`` hands to
``on_barcode``. ``?barcode=<code>`` below follows that name, so that reading it
in ``main()`` is a small addition; until that addition is made, the link opens
the shop without selecting the product.
"""
from html import escape
from urllib.parse import quote

import segno

PARAM = 'barcode'


def product_url(code: str, base: str) -> str:
    """The deep link for one product barcode.

    ``base`` is the app origin, for example ``'http://localhost:8512'``, with or
    without a trailing slash.
    """
    return f'{base.rstrip("/")}/?{PARAM}={quote(str(code), safe="")}'


def qr_src(text: str, scale: int = 4, border: int = 2) -> str:
    """The QR code for ``text`` as an SVG ``data:`` URI."""
    return segno.make(text).svg_data_uri(scale=scale, border=border)


def tag(code: str, base: str, size: int = 120, label: str = None) -> str:
    """One QR code with a caption naming the barcode, and ``label`` when given."""
    url = product_url(code, base)
    caption = escape(str(code))
    if label:
        caption = f'{escape(str(label))} · {caption}'
    return (f'<div class="qr">'
            f'<img src="{qr_src(url)}" alt="QR code for barcode {escape(str(code))}" '
            f'width="{int(size)}" height="{int(size)}">'
            f'<span>{caption}</span></div>')


def strip(codes, base: str, labels=None, size: int = 110) -> str:
    """A row of QR codes, one per barcode, for showing a whole basket.

    ``labels`` is an optional mapping of barcode to product name, or a sequence
    in the same order as ``codes``.
    """
    codes = list(codes)
    if labels is None:
        chosen = [None] * len(codes)
    elif hasattr(labels, 'get'):
        chosen = [labels.get(code) for code in codes]
    else:
        labels = list(labels)
        chosen = [labels[i] if i < len(labels) else None for i in range(len(codes))]
    tags = ''.join(tag(code, base, size=size, label=label)
                   for code, label in zip(codes, chosen))
    return f'<div class="qr-strip">{tags}</div>'
