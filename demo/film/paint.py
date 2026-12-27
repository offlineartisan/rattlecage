"""Type, windows and labels in offlineartisan.github.io's Limbo theme, drawn with Cairo."""

from math import floor

import cairo as ca

from .timeline import out, ramp

W, H = 1920, 1080

# Telephx teal roles in app/kit/theme/limbo.css, then syntax roles in ArticlePage.module.css.
SURFACE, ALT, SUNK, KEY = "101211", "232625", "060707", "2F3837"
INK, DIM, RULE = "ECEBE4", "A9AAA2", "70736C"
PANEL, RAISED = "1F7A68", "3A8A7A"
TEAL, CYAN, PINK, YELLOW = "6CC5B2", "A5DFE6", "E3A9D8", "E4C98D"

c = None
_cur_font = None
_RGB_CACHE = {}
_TEXT_CACHE = {}
_TEXT_CACHE_MAX = 8192

_FONT_OPTIONS = ca.FontOptions()
_FONT_OPTIONS.set_hint_style(ca.HINT_STYLE_NONE)
_FONT_OPTIONS.set_hint_metrics(ca.HINT_METRICS_OFF)
_FONT_OPTIONS.set_antialias(ca.ANTIALIAS_GRAY)


def begin(surface):
    global c, _cur_font
    c = ca.Context(surface)
    c.set_font_options(_FONT_OPTIONS)
    _cur_font = None
    return c


def stepped(t, duration, count):
    return floor(ramp(t, duration) * count) / count


def _rgb(v):
    rgb = _RGB_CACHE.get(v)
    if rgb is None:
        rgb = (int(v[0:2], 16) / 255.0, int(v[2:4], 16) / 255.0, int(v[4:6], 16) / 255.0)
        _RGB_CACHE[v] = rgb
    return rgb


def color(v, a=1.0):
    r, g, b = _rgb(v)
    c.set_source_rgba(r, g, b, a)


def box(x, y, w, h, col, a=1.0):
    if w > 0 and h > 0:
        r, g, b = _rgb(col)
        c.set_source_rgba(r, g, b, a)
        c.rectangle(x, y, w, h)
        c.fill()


def path(points, col, width=3, a=1.0, dash=None):
    color(col, a)
    c.set_line_width(width)
    c.set_line_join(ca.LINE_JOIN_MITER)
    c.set_dash(dash or [])
    for i, (x, y) in enumerate(points):
        (c.line_to if i else c.move_to)(x, y)
    c.stroke()
    c.set_dash([])


def _set_font(size, bold):
    global _cur_font
    key = (size, bold)
    if _cur_font != key:
        weight = ca.FONT_WEIGHT_BOLD if bold else ca.FONT_WEIGHT_NORMAL
        c.select_font_face("JuliaMono", ca.FONT_SLANT_NORMAL, weight)
        c.set_font_size(size)
        _cur_font = key


def _text_info(s, size, bold):
    key = (s, size, bold)
    info = _TEXT_CACHE.get(key)
    if info is not None:
        return info
    _set_font(size, bold)
    adv = c.text_extents(s).x_advance
    glyphs = tuple(c.get_scaled_font().text_to_glyphs(0, 0, s, False))
    info = (adv, glyphs)
    if len(_TEXT_CACHE) >= _TEXT_CACHE_MAX:
        _TEXT_CACHE.clear()
    _TEXT_CACHE[key] = info
    return info


def measure(s, size, bold=False, spacing=0.0):
    adv, _ = _text_info(s, size, bold)
    return adv + spacing * max(0, len(s) - 1)


def text(x, y, s, size, col=INK, *, alpha=1.0, bold=False, spacing=0.0, right=False, centre=False):
    adv, glyphs = _text_info(s, size, bold)
    width = adv + spacing * max(0, len(s) - 1)
    x -= width if right else width / 2 if centre else 0
    if x < 0 or x + width > W:
        raise ValueError(f"Text leaves frame: {s}")
    _set_font(size, bold)
    r, g, b = _rgb(col)
    c.set_source_rgba(r, g, b, alpha)
    if spacing:
        c.show_glyphs([(g_id, x + dx + i * spacing, y + dy) for i, (g_id, dx, dy) in enumerate(glyphs)])
    else:
        c.show_glyphs([(g_id, x + dx, y + dy) for g_id, dx, dy in glyphs])
    return width


def headline(t, x, y, s, size, **kw):
    """ArticlesPage.module.css: a 640 ms, eight-step cyan and magenta reconvergence."""
    if t < 0:
        return
    split = 1 - stepped(t, 0.64, 8)
    if split:
        for sign, col in ((-1, "00FFFF"), (1, "FF00FF")):
            offset = sign * min(size * 0.14, 14) * split
            text(x + offset, y, s, size, col, alpha=0.8 * split, spacing=-0.02 * size, **kw)
    text(x, y, s, size, spacing=-0.02 * size, **kw)


def window(t, x, y, w, h, title=None, note=None, border=RULE, gone=None):
    """A square panel over a flat shadow that steps in. Returns False while it is closed."""
    if t < 0 or (gone is not None and gone >= 0.2):
        return False
    offset = 10 + 22 * (1 - stepped(t, 0.32, 4))
    if gone is not None and gone > 0:
        offset += 30 * stepped(gone, 0.2, 4)
    # Integer-aligned opaque panels occlude the interior of their shadow and border; draw only visible strips.
    aligned = int(x) == x and int(y) == y and int(w) == w and int(h) == h and int(offset) == offset
    if aligned and 0 < offset < w and 0 < offset < h:
        box(x + w, y + offset, offset, h - offset, "000000", 0.5)
        box(x + offset, y + h, w, offset, "000000", 0.5)
    else:
        box(x + offset, y + offset, w, h, "000000", 0.5)
    if aligned and w > 4 and h > 4:
        r, g, b = _rgb(border)
        c.set_source_rgba(r, g, b, 1.0)
        c.rectangle(x, y, w, 2)
        c.rectangle(x, y + h - 2, w, 2)
        c.rectangle(x, y + 2, 2, h - 4)
        c.rectangle(x + w - 2, y + 2, 2, h - 4)
        c.fill()
    else:
        box(x, y, w, h, border)
    box(x + 2, y + 2, w - 4, h - 4, SURFACE)
    if title:
        box(x + 2, y + 2, w - 4, 50, ALT)
        box(x + 2, y + 52, w - 4, 2, border)
        text(x + 24, y + 36, title, 23, INK, bold=True)
        if note:
            text(x + w - 24, y + 36, note, 22, DIM, right=True)
    return True


def code(x, y, lines, size=26, lead=40):
    """Lines are lists of (text, colour) runs. Returns the advance of one character."""
    unit = measure("0", size)
    for i, runs in enumerate(lines):
        cx = x
        for s, col in runs:
            text(cx, y + i * lead, s, size, col)
            cx += unit * len(s)
    return unit


def caption(t, s, until):
    """One plain sentence, always in the same place."""
    if t < 0 or until <= -0.2:
        return
    size = 44
    width = measure(s, size, spacing=-0.4) + 76
    window(t, 96, 916, width, 92, gone=-until if until < 0 else None)
    shown = s[: int(len(s) * out(t - 0.04, 0.5) + 0.999)]
    text(134, 977, shown, size, INK, spacing=-0.4)


def tag(t, px, py, s, col=INK, *, dx=70, dy=-90, size=28, sub=None, right=False):
    """A label card with a leader back to the thing it names."""
    if t < 0:
        return
    k = out(t, 0.3)
    width = max(measure(s, size, True), measure(sub, size - 4) if sub else 0) + 48
    height = 54 + (36 if sub else 0)
    x = px + dx - (width if right else 0)
    y = py + dy - height
    path([(px, py), (px + dx * k, py + dy * k)], col, 3)
    box(px - 6, py - 6, 12, 12, col)
    if t < 0.12:
        return
    box(x + 8, y + 8, width, height, "000000", 0.5)
    box(x, y, width, height, col)
    box(x + 2, y + 2, width - 4, height - 4, SURFACE)
    text(x + 24, y + 37, s, size, col, bold=True)
    if sub:
        text(x + 24, y + 73, sub, size - 4, DIM)
