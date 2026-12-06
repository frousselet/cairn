# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The mineral shapes of the interface, drawn from a seed.

The elements that carry data or identity take an organic outline : a gauge,
a cell of a risk grid, a pebble (a level badge, a lifecycle marker, a matrix
marker, an avatar). Three rules hold them (``docs/brand/brand-guidelines.md``,
Mineral components) :

- every shape is unique : no two elements share an outline;
- every shape is rounded : no corner, no flat facet, no slanted cut;
- every shape is stable : it is drawn from a fixed seed, the stable key of the
  element (the record, the cell coordinates, the row index), so a page renders
  the same shapes on every load and in screenshots.

The shapes are computed here, server side, and handed to the template as a
CSS value (``border-radius`` or a ``mask-image`` of an inline SVG). They are
decoration : each element keeps its value as text or as an accessible name.
Buttons and cards stay regular and never come here.
"""

import hashlib
import random
from contextvars import ContextVar
from functools import lru_cache
from urllib.parse import quote

# The rank of the elements drawn without a key on the page being rendered :
# {"path": ..., kind: count}, set by MineralPageMiddleware for each request, so
# an element rendered by any template of the page (an inclusion tag included)
# takes the next rank, and no two elements of one page share an outline.
_page = ContextVar("cairn_mineral_page", default=None)


def begin_page(path=""):
    """Start counting the keyless elements of a page; returns the reset token."""
    return _page.set({"path": path})


def end_page(token):
    _page.reset(token)


def page_key(kind):
    """The seed of a keyless element : the page and its rank there, or None outside a request."""
    page = _page.get()
    if page is None:
        return None
    page[kind] = page.get(kind, 0) + 1
    return f"{kind}:{page['path']}:{page[kind]}"


class MineralPageMiddleware:
    """Gives each response its own count of keyless mineral elements."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = begin_page(request.path)
        try:
            return self.get_response(request)
        finally:
            end_page(token)


def _rng(key, salt):
    """A random generator seeded by ``key`` : the same key, the same numbers."""
    digest = hashlib.sha256(f"{salt}:{key}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


@lru_cache(maxsize=4096)
def pebble(key):
    """``border-radius`` of a pebble : eight elliptical radii between 36 and 64 %.

    For a level badge, a checkbox, a lifecycle marker, a matrix marker or an
    avatar. Every side stays curved, since no radius falls under a third.
    """
    rng = _rng(key, "pebble")
    values = [f"{36 + rng.random() * 28:.0f}%" for _ in range(8)]
    return f"{' '.join(values[:4])} / {' '.join(values[4:])}"


@lru_cache(maxsize=4096)
def pill(key):
    """``border-radius`` of a long pebble : a badge, a reference, a tag, a key.

    Its ends are rounded by 8 to 15 px across and 40 to 60 % of its height,
    each corner its own : a pill whose four ends differ, whatever its length,
    so the text inside always sits on the stone (a pebble's percentages would
    turn a long pill into a lens).
    """
    rng = _rng(key, "pill")
    across = [f"{8 + rng.random() * 7:.0f}px" for _ in range(4)]
    down = [f"{40 + rng.random() * 20:.0f}%" for _ in range(4)]
    return f"{' '.join(across)} / {' '.join(down)}"


@lru_cache(maxsize=4096)
def rock(key):
    """``border-radius`` of a cut stone : eight radii between 6 and 17 px.

    For a cell of a risk grid : a square whose every corner is rounded
    differently, so the grid reads as a wall of stones, never as a table.
    """
    rng = _rng(key, "rock")
    values = [f"{6 + rng.random() * 11:.0f}px" for _ in range(8)]
    return f"{' '.join(values[:4])} / {' '.join(values[4:])}"


def _point(x, y):
    return f"{x:.2f} {y:.2f}"


def _smooth(points):
    """A quadratic curve through the midpoints of ``points`` : no corner."""
    path = ""
    for index in range(1, len(points) - 1):
        here, after = points[index], points[index + 1]
        middle = ((here[0] + after[0]) / 2, (here[1] + after[1]) / 2)
        path += f" Q{_point(*here)} {_point(*middle)}"
    return path + f" L{_point(*points[-1])}"


@lru_cache(maxsize=4096)
def strata_path(key):
    """The outline of a gauge, on a 100 x 10 box : a stratum of rock.

    The top and the bottom edges wander by up to 1.8 units through seven
    points each, joined by curves; both ends are round caps. Stretched over
    the bar (the SVG keeps no aspect ratio), it stays smooth at any width.
    """
    rng = _rng(key, "strata")
    count = 6
    top, bottom = [], []
    for index in range(count + 1):
        x = 2 + index / count * 96
        top.append((x, 0.2 + rng.random() * 1.8))
        bottom.append((x, 9.8 - rng.random() * 1.8))
    last_top, last_bottom = top[-1], bottom[-1]
    return (
        f"M{_point(*top[0])}{_smooth(top)}"
        f" C100 {last_top[1]:.2f} 100 {last_bottom[1]:.2f} {_point(*last_bottom)}"
        f"{_smooth(list(reversed(bottom)))}"
        f" C0 {bottom[0][1]:.2f} 0 {top[0][1]:.2f} {_point(*top[0])}Z"
    )


@lru_cache(maxsize=4096)
def gauge_mask(key):
    """``mask-image`` value of a gauge : its outline as an inline SVG.

    Served as a ``data:`` URL, which the Content Security Policy allows for
    images (``core/csp.py``) : nothing is fetched.
    """
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 10' preserveAspectRatio='none'>"
        f"<path d='{strata_path(key)}'/></svg>"
    )
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'
