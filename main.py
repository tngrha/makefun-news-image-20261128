#!/usr/bin/env python3
"""news-image-20261128: deterministic broadsheet of Saturday 28 November 2026.

Pure stdlib Python 3.13. No network, no fonts on disk: a hand-built vector
serif (thick verticals, thin horizontals, bracketed serifs) drawn straight
into a raw RGB buffer, encoded as PNG with zlib. Two runs are byte-identical.

Writes /output/entry.png (override with OUT env var for local testing).
"""
import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (247, 243, 232)
INK = (18, 18, 16)
RED = (178, 34, 28)
GREEN = (28, 110, 52)
GREY = (110, 104, 92)
LIGHT = (232, 226, 210)
SEA = (214, 226, 224)
LAND = (233, 221, 192)
LANDLINE = (120, 110, 88)


# ---------------------------------------------------------------- PNG + canvas
def png_bytes(rgb, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * w * 3:(y + 1) * w * 3])
    comp = zlib.compress(bytes(raw), 9)
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg)) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x0, y0, x1, y1, c):
        x0 = max(0, int(x0)); y0 = max(0, int(y0))
        x1 = min(self.w, int(x1)); y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def hline(self, x0, x1, y, c, t=1):
        self.rect(x0, y - t // 2, x1, y - t // 2 + t, c)

    def vline(self, x, y0, y1, c, t=1):
        self.rect(x - t // 2, y0, x - t // 2 + t, y1, c)

    def circle(self, cx, cy, r, c):
        r = int(round(r))
        if r <= 0:
            return
        cx, cy = int(round(cx)), int(round(cy))
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, c)

    def ring(self, cx, cy, r, c, t=1):
        for k in range(t):
            rr = r - k
            for a in range(0, 360, 2):
                import math
                x = cx + rr * math.cos(math.radians(a))
                y = cy + rr * math.sin(math.radians(a))
                self.set(int(round(x)), int(round(y)), c)

    def poly(self, pts, c):
        """Scanline fill of a simple polygon (float coords)."""
        if len(pts) < 3:
            return
        ymin = max(0, int(min(p[1] for p in pts)))
        ymax = min(self.h - 1, int(max(p[1] for p in pts)) + 1)
        n = len(pts)
        for y in range(ymin, ymax + 1):
            xs = []
            yc = y + 0.5
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    t = (yc - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.rect(int(xs[k]), y, int(xs[k + 1]) + 1, y + 1, c)

    def line(self, x0, y0, x1, y1, w, c):
        """Thick line as a quad with round caps."""
        import math
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 0.01:
            self.circle(x0, y0, w / 2, c)
            return
        nx, ny = -dy / ln * w / 2, dx / ln * w / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c)
        self.circle(x0, y0, w / 2, c)
        self.circle(x1, y1, w / 2, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for dy in range(-int(ry), int(ry) + 1):
            t = 1 - (dy * dy) / (ry * ry) if ry else 0
            if t < 0:
                continue
            dx = int(rx * (t ** 0.5))
            self.rect(int(cx - dx), int(cy + dy), int(cx + dx) + 1,
                      int(cy + dy) + 1, c)


# ---------------------------------------------------------------- vector serif
# Glyph space: em 16 units; baseline y=0, cap height 11, x-height 8,
# descender -3.5. Strokes: ("L",x1,y1,x2,y2,w) line, ("A",cx,cy,rx,ry,a0,a1,w)
# arc (angles deg, y-up, sweep a0->a1, increasing or decreasing),
# ("D",x,y,r) filled dot. Vertical stems get automatic bracketed serifs.
def L(x1, y1, x2, y2, w):
    return ("L", x1, y1, x2, y2, w)

def A(cx, cy, rx, ry, a0, a1, w):
    return ("A", cx, cy, rx, ry, a0, a1, w)

def D(x, y, r):
    return ("D", x, y, r)

TH, TN = 1.6, 0.85   # thick stem / thin bar
CU = 1.15            # curve weight

UPPER = {
"A": (12, [L(1, 0, 6, 11, 1.5), L(11, 0, 6, 11, 1.5), L(3.6, 4, 8.4, 4, TN)]),
"B": (11, [L(1, 0, 1, 11, TH), A(6, 8.2, 4.6, 3.1, -90, 90, CU),
          A(6, 3.4, 5, 3.4, -90, 90, CU), L(1, 5.2, 6, 5.2, TN)]),
"C": (11, [A(6, 5.5, 5, 5.5, 48, 312, 1.25)]),
"D": (12, [L(1, 0, 1, 11, TH), A(5.5, 5.5, 5.5, 5.5, -90, 90, 1.25),
          L(1, 11, 5.5, 11, TN), L(1, 0, 5.5, 0, TN)]),
"E": (10, [L(1, 0, 1, 11, TH), L(1, 11, 10, 11, TN), L(1, 5.5, 8, 5.5, TN),
          L(1, 0, 10, 0, TN)]),
"F": (10, [L(1, 0, 1, 11, TH), L(1, 11, 10, 11, TN), L(1, 6, 8, 6, TN)]),
"G": (12, [A(6, 5.5, 5, 5.5, 48, 312, 1.25), L(11, 5.5, 11, 1.5, 1.1),
          L(6.5, 1.5, 11, 1.5, TN)]),
"H": (12, [L(1, 0, 1, 11, TH), L(11, 0, 11, 11, TH), L(1, 5.5, 11, 5.5, TN)]),
"I": (7, [L(3.5, 0, 3.5, 11, TH), L(1, 11, 6, 11, TN), L(1, 0, 6, 0, TN)]),
"J": (9, [L(8, 11, 8, 3.5, 1.4), A(5, 3, 3.2, 3, 0, -180, CU),
          L(4, 11, 9, 11, TN)]),
"K": (12, [L(1, 0, 1, 11, TH), L(5, 5.5, 11, 11, 1.2), L(6, 4.5, 11, 0, 1.2)]),
"L": (10, [L(1, 0, 1, 11, TH), L(1, 0, 10, 0, TN)]),
"M": (14, [L(1, 0, 1, 11, TH), L(13, 0, 13, 11, TH),
          L(1, 11, 7, 4, 1.0), L(13, 11, 7, 4, 1.0)]),
"N": (12, [L(1, 0, 1, 11, TH), L(11, 0, 11, 11, TH), L(1, 11, 11, 0, 1.0)]),
"O": (12, [A(6, 5.5, 5, 5.5, 0, 360, 1.3)]),
"P": (11, [L(1, 0, 1, 11, TH), A(5.8, 8.3, 4.8, 3.2, -90, 90, CU),
          L(1, 5, 6, 5, TN)]),
"Q": (12, [A(6, 5.5, 5, 5.5, 0, 360, 1.3), L(8, 2, 12, -0.5, 1.0)]),
"R": (11, [L(1, 0, 1, 11, TH), A(5.8, 8.3, 4.8, 3.2, -90, 90, CU),
          L(1, 5, 6, 5, TN), L(6.5, 5, 11.5, 0, 1.2)]),
"S": (11, [A(6, 8, 4.6, 3, 25, 205, CU), A(6, 3, 4.6, 3, 205, 385, CU)]),
"T": (11, [L(1, 11, 10, 11, TN), L(5.5, 11, 5.5, 0, TH)]),
"U": (12, [L(1, 11, 1, 3, 1.5), A(6, 3, 5, 3, 180, 360, 1.25), L(11, 3, 11, 11, 1.5)]),
"V": (12, [L(1, 11, 6, 0, 1.4), L(11, 11, 6, 0, 1.4)]),
"W": (15, [L(1, 11, 3.5, 0, 1.3), L(3.5, 0, 7.5, 7, 1.3),
           L(7.5, 7, 11.5, 0, 1.3), L(11.5, 0, 14, 11, 1.3)]),
"X": (12, [L(1, 11, 11, 0, 1.3), L(11, 11, 1, 0, 1.3)]),
"Y": (11, [L(1, 11, 5.5, 5, 1.3), L(10, 11, 5.5, 5, 1.3), L(5.5, 5, 5.5, 0, 1.5)]),
"Z": (11, [L(1, 11, 10, 11, TN), L(10, 11, 1, 0, 1.2), L(1, 0, 10, 0, TN)]),
}

LOWER = {
"a": (11, [A(5.5, 4, 4.2, 4, 0, 360, 1.0), L(10.2, 8, 10.2, 0, 1.25),
          L(5.5, 8, 10.2, 8, TN)]),
"b": (11, [L(1, 0, 1, 11, 1.4), A(6, 4, 4.2, 4, 0, 360, 1.0)]),
"c": (10, [A(6, 4, 4.4, 4, 45, 315, 1.1)]),
"d": (11, [A(5.5, 4, 4.2, 4, 0, 360, 1.0), L(10.2, 0, 10.2, 11, 1.4)]),
"e": (11, [A(6, 4, 4.4, 4, -55, 295, 1.1), L(1.6, 4.6, 10.4, 4.6, TN)]),
"f": (8, [L(5, 0, 5, 8, 1.3), A(5, 8, 3, 3, 0, 90, 1.1), L(2, 6, 8, 6, TN)]),
"g": (11, [A(5.5, 4, 4.2, 4, 0, 360, 1.0), L(10.2, 4, 10.2, -2.5, 1.25),
          L(10.2, -2.5, 6, -2.5, 1.0)]),
"h": (11, [L(1, 0, 1, 11, 1.4), A(6, 4, 4.5, 4, 0, 180, 1.1),
          L(10.5, 4, 10.5, 0, 1.3)]),
"i": (5, [L(2.5, 0, 2.5, 8, 1.3), D(2.5, 10.6, 1.15)]),
"j": (6, [L(4, 0, 4, 8, 1.3), A(3, -0.5, 2.6, 2, 0, -180, 1.1), D(4, 10.6, 1.15)]),
"k": (11, [L(1, 0, 1, 11, 1.4), L(5, 4, 10.5, 8, 1.1), L(6, 3, 10.5, 0, 1.1)]),
"l": (5, [L(2.5, 0, 2.5, 11, 1.3)]),
"m": (17, [L(1, 0, 1, 8, 1.3), A(5, 4, 4, 4, 0, 180, 1.1), L(9, 4, 9, 0, 1.2),
           A(13, 4, 4, 4, 0, 180, 1.1), L(17, 4, 17, 0, 1.2)]),
"n": (11, [L(1, 0, 1, 8, 1.3), A(6, 4, 4.5, 4, 0, 180, 1.1), L(10.5, 4, 10.5, 0, 1.3)]),
"o": (11, [A(5.5, 4, 4.2, 4, 0, 360, 1.1)]),
"p": (11, [L(1, -3.5, 1, 8, 1.4), A(6, 4, 4.2, 4, 0, 360, 1.0)]),
"q": (11, [A(5.5, 4, 4.2, 4, 0, 360, 1.0), L(10.2, -3.5, 10.2, 8, 1.4)]),
"r": (8, [L(1, 0, 1, 8, 1.3), A(5.5, 5, 3.8, 2.8, 10, 155, 1.0)]),
"s": (10, [A(5.5, 6, 4, 2.4, 30, 210, 1.05), A(5.5, 2.4, 4, 2.4, 210, 390, 1.05)]),
"t": (8, [L(4, 0, 4, 9, 1.3), L(1.5, 6.5, 7, 6.5, TN), L(4, 0, 7, 0, TN)]),
"u": (11, [L(1, 8, 1, 3, 1.3), A(5.5, 3, 4.5, 3, 180, 360, 1.1), L(10, 3, 10, 8, 1.3)]),
"v": (11, [L(1, 8, 5.5, 0, 1.2), L(10, 8, 5.5, 0, 1.2)]),
"w": (15, [L(1, 8, 3.5, 0, 1.1), L(3.5, 0, 7.5, 5.5, 1.1),
           L(7.5, 5.5, 11.5, 0, 1.1), L(11.5, 0, 14, 8, 1.1)]),
"x": (11, [L(1, 8, 10, 0, 1.1), L(10, 8, 1, 0, 1.1)]),
"y": (11, [L(1, 8, 5.5, 1.5, 1.2), L(10, 8, 5.5, 1.5, 1.2),
           L(5.5, 1.5, 5.5, -3.5, 1.2), L(5.5, -3.5, 9, -3.5, TN)]),
"z": (10, [L(1, 8, 9, 8, TN), L(9, 8, 1, 0, 1.1), L(1, 0, 9, 0, TN)]),
}

DIGITS = {
"0": (12, [A(6, 5.5, 5, 5.5, 0, 360, 1.3)]),
"1": (8, [L(4, 11, 4, 0, TH), L(4, 11, 1.5, 8.5, 1.0), L(1, 0, 7, 0, TN)]),
"2": (11, [A(6, 8, 4.5, 3.5, 180, 0, CU), L(10.5, 8, 1.5, 0, 1.1),
          L(1.5, 0, 10.5, 0, TN)]),
"3": (11, [A(6, 8.2, 4.5, 3, -70, 70, CU), A(6, 3, 4.5, 3, -70, 70, CU),
          L(2, 11, 7.5, 11, TN)]),
"4": (11, [L(8.5, 11, 8.5, 0, 1.4), L(1, 4, 10, 4, 1.0), L(8.5, 11, 1, 3.5, 1.1)]),
"5": (11, [L(2, 11, 10, 11, TN), L(2, 11, 2, 6, 1.2),
          A(6, 3, 4.5, 3, 0, -180, CU), L(2, 6, 10.5, 5, 1.0)]),
"6": (11, [A(6, 4.5, 4.5, 4.5, 45, 315, CU), L(10, 7.7, 7, 10.8, 1.1)]),
"7": (11, [L(1.5, 11, 10.5, 11, TN), L(10.5, 11, 4, 0, 1.2)]),
"8": (11, [A(6, 8, 4, 3, 0, 360, 1.1), A(6, 3, 4.5, 3, 0, 360, 1.1)]),
"9": (11, [A(6, 7, 4.5, 4, 0, 360, CU), L(10.5, 7, 10.5, 0, 1.3),
          L(10.5, 0, 6, 0, TN)]),
}

PUNCT = {
".": (5, [D(2.5, 0.4, 1.15)]),
",": (5, [D(2.5, 0.4, 1.15), L(2.5, 0, 1, -3, 1.0)]),
":": (5, [D(2.5, 3.2, 1.15), D(2.5, 8, 1.15)]),
";": (5, [D(2.5, 8, 1.15), D(2.5, 3.2, 1.15), L(2.5, 2.5, 1, -1.5, 1.0)]),
"'": (4, [L(2.5, 11, 1, 8, 1.0)]),
'"': (7, [L(2.5, 11, 1, 8, 1.0), L(5.5, 11, 4, 8, 1.0)]),
"-": (11, [L(2, 5, 9, 5, TN)]),
"\u2013": (12, [L(1, 5, 11, 5, TN)]),
"\u2014": (14, [L(0, 5, 12, 5, TN)]),
"(": (6, [A(7, 5.5, 4, 5.5, 110, 250, 1.1)]),
")": (6, [A(5, 5.5, 4, 5.5, -70, 70, 1.1)]),
"/": (11, [L(9, 11, 2, -3, 1.0)]),
"%": (13, [A(3.5, 8, 2.5, 2.5, 0, 360, TN), A(9.5, 3, 2.5, 2.5, 0, 360, TN),
           L(11, 11, 2, 0, TN)]),
"+": (11, [L(1, 5.5, 10, 5.5, TN), L(5.5, 1, 5.5, 10, TN)]),
"!": (5, [L(2.5, 11, 2.5, 3, 1.4), D(2.5, 0.4, 1.15)]),
"?": (11, [A(6, 8.5, 3.5, 3, 10, 300, 1.1), L(6, 5.8, 6, 3.5, 1.1), D(6, 0.6, 1.15)]),
"\u00b7": (5, [D(2.5, 5.2, 1.1)]),
"$": (11, [A(6, 8, 4.6, 3, 25, 205, CU), A(6, 3, 4.6, 3, 205, 385, CU),
           L(6, 11.8, 6, -0.8, TN)]),
"=": (11, [L(1, 7, 10, 7, TN), L(1, 3, 10, 3, TN)]),
"*": (10, [L(5, 11, 5, 1, 0.9), L(1, 8.5, 9, 3.5, 0.9), L(9, 8.5, 1, 3.5, 0.9)]),
"&": (12, [A(6, 7.5, 3.5, 3, 0, 360, 1.0), L(9.5, 7.5, 2, 0, 1.0),
           A(6, 2.5, 3.5, 2.2, 180, 360, 1.0)]),
}

GLYPHS = {}
GLYPHS.update(UPPER)
GLYPHS.update(LOWER)
GLYPHS.update(DIGITS)
GLYPHS.update(PUNCT)
GLYPHS[" "] = (6, [])


def glyph_width(ch, size, tracking=0.0):
    adv, _ = GLYPHS.get(ch, (10, []))
    return adv * (size / 16.0) + tracking


def text_width(text, size, tracking=0.0):
    return sum(glyph_width(ch, size, tracking) for ch in text)


def draw_glyph(cv, ch, ox, baseline, size, color):
    """Draw one glyph; ox = left edge, baseline = y of baseline (px, down)."""
    import math
    adv, strokes = GLYPHS.get(ch, (10, []))
    u = size / 16.0
    for st in strokes:
        if st[0] == "L":
            _, x1, y1, x2, y2, w = st
            cv.line(ox + x1 * u, baseline - y1 * u,
                    ox + x2 * u, baseline - y2 * u, max(0.7, w * u), color)
            # automatic bracketed serifs on thick vertical stems
            if abs(x1 - x2) < 0.01 and w >= 1.35:
                sw = max(0.6, 0.55 * u)
                for yy in (y1, y2):
                    cv.line(ox + (x1 - 1.7) * u, baseline - yy * u,
                            ox + (x1 + 1.7) * u, baseline - yy * u, sw, color)
        elif st[0] == "A":
            _, cx, cy, rx, ry, a0, a1, w = st
            span = a1 - a0
            steps = max(4, int(abs(span) / 9) + 1)
            pts = []
            for k in range(steps + 1):
                a = math.radians(a0 + span * k / steps)
                pts.append((ox + (cx + rx * math.cos(a)) * u,
                            baseline - (cy + ry * math.sin(a)) * u))
            for k in range(len(pts) - 1):
                cv.line(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1],
                        max(0.7, w * u), color)
        elif st[0] == "D":
            _, x, y, r = st
            cv.circle(ox + x * u, baseline - y * u, max(0.6, r * u), color)
    return adv * u


def draw_text(cv, text, x, baseline, size, color, tracking=0.0):
    ox = x
    for ch in text:
        ox += draw_glyph(cv, ch, ox, baseline, size, color)
        ox += tracking
    return ox - x


def draw_text_c(cv, text, cx, baseline, size, color, tracking=0.0):
    w = text_width(text, size, tracking)
    return draw_text(cv, text, cx - w / 2, baseline, size, color, tracking)


def wrap_text(text, size, max_w, tracking=0.0):
    words = text.split(" ")
    lines, cur = [], ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if text_width(trial, size, tracking) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- pictograms
def icon_burst(cv, x, y, s, c):
    import math
    cx, cy = x + s / 2, y + s / 2
    pts = []
    for k in range(16):
        a = math.radians(k * 22.5)
        r = s * 0.48 if k % 2 == 0 else s * 0.18
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    cv.poly(pts, c)
    cv.circle(cx, cy, s * 0.10, PAPER)

def icon_ballot(cv, x, y, s, c):
    cv.rect(x + s * 0.12, y + s * 0.30, x + s * 0.88, y + s * 0.92, c)
    cv.rect(x + s * 0.28, y + s * 0.18, x + s * 0.72, y + s * 0.30, PAPER)
    cv.line(x + s * 0.25, y + s * 0.62, x + s * 0.45, y + s * 0.80, s * 0.09, PAPER)
    cv.line(x + s * 0.45, y + s * 0.80, x + s * 0.78, y + s * 0.38, s * 0.09, PAPER)

def icon_ship(cv, x, y, s, c):
    cv.poly([(x + s * 0.08, y + s * 0.62), (x + s * 0.92, y + s * 0.62),
             (x + s * 0.78, y + s * 0.88), (x + s * 0.22, y + s * 0.88)], c)
    cv.rect(x + s * 0.30, y + s * 0.40, x + s * 0.48, y + s * 0.62, c)
    cv.rect(x + s * 0.55, y + s * 0.30, x + s * 0.72, y + s * 0.62, c)
    cv.line(x + s * 0.40, y + s * 0.40, x + s * 0.40, y + s * 0.12, s * 0.06, c)
    cv.poly([(x + s * 0.40, y + s * 0.12), (x + s * 0.62, y + s * 0.20),
             (x + s * 0.40, y + s * 0.28)], RED)

def icon_drone(cv, x, y, s, c):
    for dx, dy in ((0.16, 0.16), (0.84, 0.16), (0.16, 0.84), (0.84, 0.84)):
        cv.ring(x + s * dx, y + s * dy, s * 0.13, c, 2)
    cv.line(x + s * 0.16, y + s * 0.16, x + s * 0.84, y + s * 0.84, s * 0.05, c)
    cv.line(x + s * 0.84, y + s * 0.16, x + s * 0.16, y + s * 0.84, s * 0.05, c)
    cv.circle(x + s * 0.5, y + s * 0.5, s * 0.16, c)

def icon_plane(cv, x, y, s, c):
    cv.poly([(x + s * 0.10, y + s * 0.55), (x + s * 0.70, y + s * 0.30),
             (x + s * 0.95, y + s * 0.30), (x + s * 0.75, y + s * 0.55),
             (x + s * 0.95, y + s * 0.75), (x + s * 0.65, y + s * 0.68),
             (x + s * 0.35, y + s * 0.80), (x + s * 0.10, y + s * 0.72)], c)

def icon_flag(cv, x, y, s, c):
    cv.line(x + s * 0.20, y + s * 0.08, x + s * 0.20, y + s * 0.92, s * 0.06, c)
    cv.poly([(x + s * 0.20, y + s * 0.08), (x + s * 0.88, y + s * 0.22),
             (x + s * 0.20, y + s * 0.40)], RED)

def icon_cross(cv, x, y, s, c):
    cv.circle(x + s * 0.5, y + s * 0.5, s * 0.44, c)
    cv.rect(x + s * 0.42, y + s * 0.22, x + s * 0.58, y + s * 0.78, PAPER)
    cv.rect(x + s * 0.22, y + s * 0.42, x + s * 0.78, y + s * 0.58, PAPER)

def icon_rocket(cv, x, y, s, c):
    cv.poly([(x + s * 0.50, y + s * 0.06), (x + s * 0.68, y + s * 0.45),
             (x + s * 0.62, y + s * 0.72), (x + s * 0.38, y + s * 0.72),
             (x + s * 0.32, y + s * 0.45)], c)
    cv.poly([(x + s * 0.32, y + s * 0.55), (x + s * 0.16, y + s * 0.80),
             (x + s * 0.36, y + s * 0.72)], RED)
    cv.poly([(x + s * 0.68, y + s * 0.55), (x + s * 0.84, y + s * 0.80),
             (x + s * 0.64, y + s * 0.72)], RED)
    cv.poly([(x + s * 0.44, y + s * 0.74), (x + s * 0.56, y + s * 0.74),
             (x + s * 0.50, y + s * 0.94)], RED)

def icon_coins(cv, x, y, s, c):
    for k in range(3):
        yy = y + s * (0.28 + k * 0.22)
        cv.ellipse(x + s * 0.5, yy, s * 0.34, s * 0.13, c)
        cv.ellipse(x + s * 0.5, yy, s * 0.22, s * 0.07, PAPER)

def icon_chart(cv, x, y, s, c):
    cv.line(x + s * 0.12, y + s * 0.88, x + s * 0.12, y + s * 0.12, s * 0.05, c)
    cv.line(x + s * 0.12, y + s * 0.88, x + s * 0.90, y + s * 0.88, s * 0.05, c)
    pts = [(x + s * 0.18, y + s * 0.70), (x + s * 0.38, y + s * 0.55),
           (x + s * 0.55, y + s * 0.62), (x + s * 0.78, y + s * 0.28)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], s * 0.07, RED)
    cv.poly([(x + s * 0.78, y + s * 0.28), (x + s * 0.62, y + s * 0.28),
             (x + s * 0.78, y + s * 0.44)], RED)

def icon_gavel(cv, x, y, s, c):
    cv.line(x + s * 0.20, y + s * 0.78, x + s * 0.72, y + s * 0.26, s * 0.09, c)
    cv.rect(x + s * 0.58, y + s * 0.10, x + s * 0.92, y + s * 0.32, c)
    cv.rect(x + s * 0.10, y + s * 0.82, x + s * 0.55, y + s * 0.90, c)

def icon_waves(cv, x, y, s, c):
    import math
    for row in range(3):
        yy = y + s * (0.28 + row * 0.24)
        pts = []
        for k in range(21):
            xx = x + s * (0.08 + 0.84 * k / 20)
            pts.append((xx, yy + s * 0.07 * math.sin(k * 0.63)))
        for a, b in zip(pts, pts[1:]):
            cv.line(a[0], a[1], b[0], b[1], s * 0.06, c)

def icon_syringe(cv, x, y, s, c):
    cv.line(x + s * 0.72, y + s * 0.22, x + s * 0.90, y + s * 0.04, s * 0.05, c)
    cv.line(x + s * 0.30, y + s * 0.64, x + s * 0.68, y + s * 0.26, s * 0.16, c)
    cv.line(x + s * 0.14, y + s * 0.80, x + s * 0.30, y + s * 0.64, s * 0.05, c)
    cv.line(x + s * 0.62, y + s * 0.32, x + s * 0.78, y + s * 0.16, s * 0.05, c)

def icon_scales(cv, x, y, s, c):
    cv.line(x + s * 0.50, y + s * 0.10, x + s * 0.50, y + s * 0.78, s * 0.06, c)
    cv.line(x + s * 0.16, y + s * 0.22, x + s * 0.84, y + s * 0.22, s * 0.06, c)
    for cx in (0.16, 0.84):
        cv.line(x + s * cx, y + s * 0.22, x + s * cx, y + s * 0.52, s * 0.04, c)
        cv.poly([(x + s * (cx - 0.13), y + s * 0.52), (x + s * (cx + 0.13), y + s * 0.52),
                 (x + s * cx, y + s * 0.72)], c)
    cv.rect(x + s * 0.34, y + s * 0.78, x + s * 0.66, y + s * 0.86, c)

def icon_parliament(cv, x, y, s, c):
    cv.poly([(x + s * 0.08, y + s * 0.42), (x + s * 0.50, y + s * 0.10),
             (x + s * 0.92, y + s * 0.42)], c)
    for k in range(4):
        xx = x + s * (0.18 + k * 0.22)
        cv.rect(xx, y + s * 0.48, xx + s * 0.08, y + s * 0.82, c)
    cv.rect(x + s * 0.10, y + s * 0.82, x + s * 0.90, y + s * 0.90, c)

ICONS = {"burst": icon_burst, "ballot": icon_ballot, "ship": icon_ship,
         "drone": icon_drone, "plane": icon_plane, "flag": icon_flag,
         "cross": icon_cross, "rocket": icon_rocket, "coins": icon_coins,
         "chart": icon_chart, "gavel": icon_gavel, "waves": icon_waves,
         "syringe": icon_syringe, "scales": icon_scales,
         "parliament": icon_parliament}


# ---------------------------------------------------------------- world map
# Rough equirectangular continent outlines (lon, lat).
CONTINENTS = [
[(-168, 66), (-150, 70), (-130, 71), (-110, 68), (-95, 80), (-80, 73),
 (-65, 62), (-55, 47), (-65, 44), (-75, 35), (-81, 26), (-87, 21),
 (-90, 14), (-97, 16), (-105, 20), (-114, 28), (-124, 40), (-125, 49),
 (-135, 58), (-150, 60), (-165, 60)],
[(-79, 10), (-62, 8), (-52, 4), (-44, -3), (-35, -8), (-39, -15),
 (-41, -23), (-48, -28), (-57, -35), (-65, -41), (-70, -52), (-73, -44),
 (-73, -30), (-72, -18), (-77, -12), (-81, -4), (-80, 2)],
[(-17, 15), (-16, 21), (-10, 31), (-5, 35), (10, 37), (20, 32),
 (30, 31), (34, 28), (39, 21), (43, 12), (51, 11), (48, 2),
 (41, -2), (40, -10), (36, -18), (32, -26), (28, -33), (19, -35),
 (15, -27), (12, -18), (13, -10), (9, -1), (9, 4), (-8, 4),
 (-13, 8), (-17, 12)],
[(-10, 36), (-9, 43), (-2, 44), (0, 46), (3, 43), (8, 44),
 (12, 45), (18, 40), (23, 36), (26, 38), (30, 36), (36, 36),
 (36, 42), (41, 41), (44, 39), (48, 38), (50, 37), (54, 39),
 (57, 37), (60, 25), (58, 24), (57, 26), (61, 25), (66, 25),
 (72, 20), (76, 10), (80, 13), (85, 19), (89, 22), (92, 21),
 (94, 17), (98, 10), (100, 8), (104, 2), (104, 9), (109, 13),
 (106, 20), (110, 21), (114, 22), (119, 25), (122, 31), (127, 33),
 (129, 35), (130, 38), (132, 43), (135, 44), (139, 45), (142, 50),
 (142, 55), (142, 59), (150, 60), (156, 52), (158, 56), (162, 60),
 (170, 60), (178, 65), (178, 69), (170, 66), (160, 70), (150, 72),
 (140, 72), (130, 71), (120, 73), (110, 74), (100, 76), (90, 75),
 (80, 73), (70, 72), (68, 69), (60, 69), (55, 68), (50, 68),
 (45, 67), (40, 66), (35, 66), (30, 70), (25, 71), (20, 70),
 (15, 68), (12, 65), (10, 62), (5, 60), (5, 58), (8, 57),
 (10, 54), (8, 52), (5, 53), (2, 51), (0, 48), (-2, 47),
 (-5, 43), (-9, 38)],
[(114, -22), (114, -30), (115, -35), (120, -34), (124, -33), (129, -32),
 (132, -32), (136, -35), (138, -35), (140, -38), (145, -38), (150, -37),
 (153, -27), (151, -24), (146, -19), (142, -11), (137, -12), (132, -12),
 (126, -14), (122, -17), (118, -20), (114, -22)],
[(18, 54), (19, 55), (21, 55), (22, 54), (19, 53)],
[(130, 31), (131, 33), (133, 34), (136, 35), (138, 36), (140, 38),
 (141, 41), (140, 44), (142, 45), (140, 42), (137, 38), (134, 35),
 (131, 33)],
]

# (lon, lat) of the 16 illustrated stories, in panel order.
PINS = [(70.5, 34.5), (30.5, 50.5), (59, 24), (121, 23.5), (96, 21),
        (-4, 40), (145, -37.8), (35.2, 31.8), (34.45, 31.5), (46.7, 24.6),
        (4.35, 50.85), (-74, 40.7), (40.1, -3.2), (-79, -5), (-75.7, 45.4),
        (32.6, 0.3)]


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, x + w, y + h, SEA)
    def px(lon, lat):
        return (x + (lon + 180) / 360.0 * w, y + (84 - lat) / 144.0 * h)
    for cont in CONTINENTS:
        pts = [px(lon, lat) for lon, lat in cont]
        cv.poly(pts, LAND)
        for a, b in zip(pts, pts[1:] + pts[:1]):
            cv.line(a[0], a[1], b[0], b[1], 1.0, LANDLINE)
    # Leader-line offsets for pins that would otherwise pile up (Gaza next
    # to Jerusalem; Uganda next to the Kenya coast).
    OFF = {9: (15, 12), 16: (-16, 12)}
    for i, (lon, lat) in enumerate(PINS, 1):
        cx, cy = px(lon, lat)
        dx, dy = OFF.get(i, (0, 0))
        if dx or dy:
            cv.line(cx, cy, cx + dx, cy + dy, 1, INK)
            cx, cy = cx + dx, cy + dy
        cv.circle(cx, cy, 8, RED)
        draw_text_c(cv, str(i), cx, cy + 3.5, 9 if i >= 10 else 10, PAPER)


# ---------------------------------------------------------------- content
# All 52 stories verified live 29 Nov 2026 (events of Sat 28 Nov 2026).
# (n, region, topic, icon, headline, dek, verdict, source)
HEROES = [
(1, "ASIA", "DISASTER", "burst",
 "Blast beside Afghan school kills 10",
 "Depot blast in Kunar wounds about 110, most of them children.",
 "CONFIRMED", "AP"),
(2, "EUROPE", "UKRAINE WAR", "drone",
 "Russia claims 1,246 drones downed",
 "Nine killed; Kyiv proposes a Black Sea ceasefire for grain ships.",
 "CLAIM", "RUSSIA"),
(3, "MIDDLE EAST", "IRAN WAR", "ship",
 "US disables ship in Iran blockade",
 "CENTCOM says an aircraft hit the Pacific Archer in the Gulf of Oman.",
 "CONFIRMED", "CENTCOM"),
(4, "ASIA", "ELECTION", "ballot",
 "Taiwan votes, China circles",
 "KMT holds Taipei; DPP nearly doubles seats; 33 warplanes fly by.",
 "CONFIRMED", "AP"),
]

PANELS = [
(5, "ASIA", "CONFLICT", "plane",
 "Airstrike hits Myanmar wedding, about 20 killed",
 "Witnesses say children are among the dead in a civil-war zone.",
 "REPORTED", "AL JAZEERA"),
(6, "EUROPE", "ELECTION", "ballot",
 "Spain votes Sunday as right leads polls",
 "PP and Vox may win a majority; Sanchez asks for a progressive one.",
 "CONFIRMED", "GUARDIAN"),
(7, "OCEANIA", "ELECTION", "parliament",
 "Labor loses Victoria after 12 years",
 "Jess Wilson to become the state's first woman premier at an election.",
 "CONFIRMED", "GUARDIAN"),
(8, "MIDDLE EAST", "POLITICS", "flag",
 "Netanyahu offers Eisenkot first turn",
 "A rotating premiership is proposed in unity talks; two years each.",
 "REPORTED", "FRANCE 24"),
(9, "MIDDLE EAST", "GAZA", "cross",
 "Israeli strike kills two MSF staff",
 "The charity condemns the Gaza City clinic attack; the WHO also condemns it.",
 "CONFIRMED", "MSF"),
(10, "MIDDLE EAST", "WAR", "rocket",
 "Houthis and Saudis trade attacks",
 "A missile aimed at Riyadh is downed; Saudi strikes on Sanaa wound 15.",
 "CONFIRMED", "COALITION"),
(11, "EUROPE", "EU", "coins",
 "EU leaders fail to agree budget",
 "The seven-year plan stalls over EUR 64bn in Ukraine loans; talks resume in December.",
 "CONFIRMED", "CNBC"),
(12, "N. AMERICA", "MARKETS", "chart",
 "Wall Street rebounds; S&P up 1.6%",
 "The best week in over a year; Black Friday online spending hits $13.1bn.",
 "CONFIRMED", "AP"),
(13, "AFRICA", "JUSTICE", "gavel",
 "Cult leader guilty of 123 more deaths",
 "Mackenzie told followers to starve to meet Jesus; a 200-year term is already set.",
 "CONFIRMED", "AP"),
(14, "S. AMERICA", "WEATHER", "waves",
 "El Nino floods hit Peru and Ecuador",
 "34 dead in Ecuador, 47,000 affected; 2,000 families hit in Peru's Piura.",
 "CONFIRMED", "AL JAZEERA"),
(15, "N. AMERICA", "JUSTICE", "scales",
 "Canada court upholds Quebec symbols ban",
 "The top court largely backs Bill 21; teachers had argued it breached rights.",
 "CONFIRMED", "BBC"),
(16, "AFRICA", "HEALTH", "syringe",
 "Uganda starts first mRNA Ebola trial",
 "Africa's first mRNA trial targets Bundibugyo Ebola, with Moderna.",
 "CONFIRMED", "AFRICANEWS"),
]

# (n, headline, source)
BRIEFS = [
(17, "Falklands tribunal rejects Argentina's bid, 18-3", "BBC"),
(18, "Zelensky calls Trump-Putin friendship 'strange'", "BBC"),
(19, "Lebanon PM: plan to keep UN peacekeepers on", "AP"),
(20, "Pakistan, Turkey back Saudi against Houthis", "AP"),
(21, "Hamas: chief's son survived Gaza strike", "AL JAZEERA"),
(22, "Italy: Iranian drone killed two Italians in Kuwait", "AL JAZEERA"),
(23, "UK energy bills to rise 26% in January", "BBC"),
(24, "Norse Atlantic files for bankruptcy", "CNBC"),
(25, "Brent oil near $91 as Houthi attacks tighten supply", "OILPRICE"),
(26, "Baghdad moves to control Kurdish oil, borders", "OILPRICE"),
(27, "WHO: measles progress stalled; three nations lose status", "UN NEWS"),
(28, "UN: hunger to deepen in 16 countries", "FAO/WFP"),
(29, "Albania: student protests turn violent in Tirana", "CBC"),
(30, "US storms leave 700,000 without power", "BBC"),
(31, "UK pensions department confirms cyber-attack", "GUARDIAN"),
(32, "N. Korea hackers launder $6.3bn crypto haul", "JAPAN TIMES"),
(33, "Lula picks banker Trabuco as finance minister", "LA NACION"),
(34, "Peru military helicopter crash kills eight", "BBC"),
(35, "Prosecutors seek 25 years for poison seller Law", "BBC"),
(36, "Uganda to pull troops from Lubero in DR Congo", "FRANCE 24"),
(37, "Estonia to close all five Russia crossings on 1 Dec", "EURONEWS"),
(38, "Turkey detains nine in Halk TV probe", "BBC"),
(39, "India revives bill on seats and women's quota", "AL JAZEERA"),
(40, "Venezuela to repeal law barring opposition", "AL JAZEERA"),
(41, "Germany approves biggest defence spend since Cold War", "EL PAIS"),
(42, "Shanghai stocks jump 3.7%; Hang Seng up 2.1%", "CNBC"),
(43, "Telescope images black hole jet in detail", "PHYS.ORG"),
(44, "Storms flood Australia's east coast", "GUARDIAN"),
(45, "Malinin sets short program world record, 114.81", "JAPAN TIMES"),
(46, "Costa Rica bars UN rapporteur Albanese", "GUARDIAN"),
(47, "Eight found dead on migrant boat near Canaries", "NZZ"),
(48, "Tanker capsizes off Ibiza with 7,000t diesel", "BBC"),
(49, "Putin unveils nuclear submarine with Zircon missiles", "AL JAZEERA"),
(50, "Matildas beat Colombia 3-1 in Catley's 150th", "ABC NEWS"),
(51, "S. Korea breaks ground on major AI data centre", "YONHAP"),
(52, "Mexico files complaint over DEA tip lines", "EURONEWS"),
]

TIMELINE = [
("~04:00", "Kunar blast"),
("~05:00", "Storms flood NSW"),
("~08:00", "Victoria result"),
("~10:00", "1,246 drones"),
("~13:00", "EU budget fails"),
("~18:00", "S&P +1.6%"),
("~20:00", "Riyadh missile"),
]

DATE_CHECK = [
("BepiColombo in Mercury orbit", "Fri 21 Nov"),
("FCC clears SpaceX 1m satellites", "Thu 26 Nov"),
("FedEx plane overruns Miami runway", "Tue 25 Nov"),
("Denisovan remains found in S. China", "Mon 24 Nov"),
("Antarctic sea-ice record low", "October data"),
("Argentina bans central bank printing money", "Thu 26 Nov"),
]

NUMBERS = ("THE DAY IN NUMBERS  \u2014  1,246 drones  \u00b7  10 killed in Kunar  "
           "\u00b7  123 verdicts  \u00b7  $13.1bn Black Friday  "
           "\u00b7  3.7% Shanghai  \u00b7  114.81 Malinin")


# ---------------------------------------------------------------- layout
def verdict_tag(cv, x, baseline, verdict, source, size=11):
    vcol = GREEN if verdict == "CONFIRMED" else RED
    w = draw_text(cv, verdict, x, baseline, size, vcol)
    w += draw_text(cv, "  \u00b7  " + source, x + w, baseline, size, INK)
    return w


def draw_hero(cv, x, y, w, h, item):
    n, region, topic, icon, head, dek, verdict, source = item
    cv.rect(x, y, x + w, y + h, (255, 255, 255))
    cv.rect(x, y, x + w, y + 1, INK)
    cv.rect(x, y + h - 1, x + w, y + h, INK)
    cv.rect(x, y, x + 1, y + h, INK)
    cv.rect(x + w - 1, y, x + w, y + h, INK)
    # icon band
    cv.rect(x + 1, y + 1, x + w - 1, y + 38, LIGHT)
    ICONS[icon](cv, x + w / 2 - 17, y + 2, 34, INK)
    cv.circle(x + 14, y + 49, 9, RED)
    draw_text_c(cv, str(n), x + 14, y + 52.5, 11, PAPER)
    draw_text(cv, region + "  \u00b7  " + topic, x + 28, y + 53, 10, RED)
    yy = y + 66
    for ln in wrap_text(head, 17, w - 16)[:2]:
        draw_text(cv, ln, x + 8, yy, 17, INK)
        yy += 16
    yy += 2
    for ln in wrap_text(dek, 11, w - 16)[:2]:
        draw_text(cv, ln, x + 8, yy, 11, INK)
        yy += 11.5
    verdict_tag(cv, x + 8, y + h - 7, verdict, source, 10)


def draw_panel(cv, x, y, w, h, item):
    n, region, topic, icon, head, dek, verdict, source = item
    cv.rect(x, y, x + w, y + h, (255, 255, 255))
    cv.rect(x, y, x + w, y + 1, INK)
    cv.rect(x, y + h - 1, x + w, y + h, INK)
    cv.rect(x, y, x + 1, y + h, INK)
    cv.rect(x + w - 1, y, x + w, y + h, INK)
    cv.rect(x + 1, y + 1, x + 31, y + 31, LIGHT)
    ICONS[icon](cv, x + 3, y + 3, 26, INK)
    cv.circle(x + 42, y + 12, 8, RED)
    draw_text_c(cv, str(n), x + 42, y + 15.5, 10, PAPER)
    draw_text(cv, region + "  \u00b7  " + topic, x + 54, y + 15, 9, RED)
    yy = y + 44
    for ln in wrap_text(head, 15, w - 14)[:2]:
        draw_text(cv, ln, x + 7, yy, 15, INK)
        yy += 14
    yy += 1
    for ln in wrap_text(dek, 10.5, w - 14)[:2]:
        draw_text(cv, ln, x + 7, yy, 10.5, INK)
        yy += 11
    verdict_tag(cv, x + 7, y + h - 6, verdict, source, 9)


def draw_timeline(cv, x, y, w, h):
    draw_text(cv, "THE DAY IN UTC", x, y + 12, 12, INK)
    axis = y + 52
    cv.hline(x, x + w, axis, INK, 2)
    for hr in (0, 6, 12, 18, 24):
        tx = x + hr / 24.0 * w
        cv.vline(int(tx), axis - 4, axis + 4, INK, 1)
        draw_text_c(cv, "%02d:00" % hr, tx, y + 118, 9, GREY)
    for i, (t, label) in enumerate(TIMELINE):
        hr = int(t[1:3]) + int(t[4:6]) / 60.0
        tx = x + hr / 24.0 * w
        cv.circle(tx, axis, 4, RED)
        if i % 2 == 0:
            draw_text_c(cv, t, tx, y + 30, 10, RED)
            draw_text_c(cv, label, tx, y + 41, 10, INK)
        else:
            draw_text_c(cv, t, tx, y + 72, 10, RED)
            draw_text_c(cv, label, tx, y + 83, 10, INK)


def draw_briefs(cv, x, y, w, h):
    draw_text(cv, "ALSO ON SATURDAY 28 NOVEMBER  \u00b7  AMERICAS, EUROPE, MIDDLE EAST, AFRICA, ASIA, OCEANIA, MARKETS", x, y + 11, 12, INK)
    cv.hline(x, x + w, y + 16, INK, 2)
    colw = (w - 16) // 2
    for idx, (n, head, source) in enumerate(BRIEFS):
        col = idx // 18
        row = idx % 18
        bx = x + col * (colw + 16)
        by = y + 26 + row * 8.8
        draw_text(cv, str(n), bx, by, 9.5, RED)
        tw = text_width(str(n) + " ", 9.5)
        draw_text(cv, head, bx + tw + 2, by, 9.5, INK)
        hw = text_width(head, 9.5)
        draw_text(cv, "  \u00b7  " + source, bx + tw + 2 + hw, by, 8.5, GREY)


def draw_datecheck(cv, x, y, w, h):
    cv.rect(x, y, x + w, y + h, (255, 255, 255))
    cv.rect(x, y, x + w, y + 1, RED)
    cv.rect(x, y + h - 1, x + w, y + h, RED)
    cv.rect(x, y, x + 1, y + h, RED)
    cv.rect(x + w - 1, y, x + w, y + h, RED)
    draw_text(cv, "DATE CHECK  \u00b7  LEFT OUT AS OLDER NEWS", x + 8, y + 13, 11, RED)
    colw = (w - 16) // 3
    for idx, (item, when) in enumerate(DATE_CHECK):
        col = idx // 2
        row = idx % 2
        bx = x + 8 + col * colw
        by = y + 26 + row * 11
        draw_text(cv, item, bx, by, 9.5, INK)
        iw = text_width(item, 9.5)
        draw_text(cv, "  -  " + when, bx + iw, by, 9.5, GREY)


def build():
    cv = Canvas(W, H, PAPER)
    M = 14
    CW = W - 2 * M
    # masthead: auto-fit the date to the page width
    draw_text_c(cv, "THE WORLD'S NEWS OF ONE DAY", W / 2, 24, 13, RED, 1.0)
    tsize = 54
    while text_width("Saturday 28 November 2026", tsize) > 980 and tsize > 30:
        tsize -= 1
    draw_text_c(cv, "Saturday 28 November 2026", W / 2, 76, tsize, INK)
    draw_text_c(cv, "52 STORIES  \u00b7  7 REGIONS  \u00b7  16 FIELDS  \u00b7  ALL FROM THIS SATURDAY",
                W / 2, 100, 13, INK, 0.5)
    cv.hline(M, W - M, 107, INK, 2)
    cv.hline(M, W - M, 111, INK, 1)
    # heroes
    hw = (CW - 3 * 8) // 4
    for i, item in enumerate(HEROES):
        draw_hero(cv, M + i * (hw + 8), 118, hw, 144, item)
    # panels 5-16: 3 rows x 4
    pw = hw
    for i, item in enumerate(PANELS):
        r, c = divmod(i, 4)
        draw_panel(cv, M + c * (pw + 8), 270 + r * 106, pw, 100, item)
    # map + timeline
    my = 590
    draw_text(cv, "WHERE IT HAPPENED", M, my + 11, 12, INK)
    draw_text(cv, "1-16 = THE PANELS ABOVE", M + 350, my + 11, 9, GREY)
    draw_map(cv, M, my + 16, 500, 118)
    draw_timeline(cv, M + 516, my, CW - 516, 130)
    # numbers strip
    ny = 740
    cv.hline(M, W - M, ny, INK, 1)
    draw_text_c(cv, NUMBERS, W / 2, ny + 13, 11, INK)
    cv.hline(M, W - M, ny + 19, INK, 1)
    # briefs
    draw_briefs(cv, M, 766, CW, 180)
    # date check + footer
    draw_datecheck(cv, M, 956, CW, 38)
    draw_text_c(cv, "Every story here happened, or was first reported, on Saturday 28 November 2026.",
                W / 2, 1004, 10, INK)
    draw_text_c(cv, "CONFIRMED = independently confirmed. CLAIM = one side's account. REPORTED = as reported by the named source. Sources: AP, Reuters, BBC, Al Jazeera, Guardian, CNBC, AFP, UN News.",
                W / 2, 1016, 8.5, GREY)
    return cv

def main():
    out = os.environ.get("OUT", "/output/entry.png")
    cv = build()
    data = png_bytes(cv.px, W, H)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (out, len(data)))


if __name__ == "__main__":
    main()
