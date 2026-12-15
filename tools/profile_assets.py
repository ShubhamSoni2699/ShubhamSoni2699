#!/usr/bin/env python3
"""Make the SVG images for the GitHub profile README.

Design: two views of one design.
    The dark images draw the profile the way a PCB layout editor shows a
    board: red front copper, blue back copper, gold pads and pale-yellow
    silkscreen. The light images draw the same content as a schematic sheet:
    maroon symbols with pale-yellow bodies, green wires and teal labels.
    Labels use Hershey Simplex, the plotter font that KiCad's own text comes
    from. Body text uses Atkinson Hyperlegible Next, which stays readable when
    GitHub scales an image down. Only the banner moves: one signal run of
    about 4 s that plays one time and then stops.

Usage:
    python3 -m pip install -r tools/requirements.txt
    python3 tools/profile_assets.py

The script writes a light and a dark version of each image to
public/assets/profile/. All text becomes vector paths, so the images need no
web fonts (GitHub blocks fonts inside SVG images). To change a text, edit the
data below and run the script again. Fonts and icons download one time into
tools/.cache/.
"""
from __future__ import annotations

import html
import math
import pathlib
import re
import urllib.request

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "public" / "assets" / "profile"
CACHE = HERE / ".cache"

BODY_FONT_URL = ("https://github.com/google/fonts/raw/main/ofl/atkinsonhyperlegiblenext/"
                 "AtkinsonHyperlegibleNext%5Bwght%5D.ttf")
STROKE_FONT_URL = "https://raw.githubusercontent.com/kamalmostafa/hershey-fonts/master/hershey-fonts/rowmans.jhf"
ICON_URL = "https://cdn.jsdelivr.net/npm/simple-icons@16.41.0/icons/{}.svg"
# The Hershey font terms ask for this text next to the font data.
HERSHEY_NOTE = ("Labels use the Hershey Simplex font. The Hershey Fonts were originally created by "
                "Dr. A. V. Hershey while working at the U. S. National Bureau of Standards. The format "
                "of the Font data in this distribution was originally created by James Hurt, "
                "Cognition, Inc., 900 Technology Park Drive, Billerica, MA 01821 "
                "(mit-eddie!ci-dandelion!hurt).")
# Simple Icons no longer ships the LinkedIn logo, so the path is kept here.
LINKEDIN = ("M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 "
            "2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 "
            "5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 "
            "13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 "
            "1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z")

THEMES = {
    # Layout view: the colours of KiCad's PCB editor, on GitHub's dark page.
    "dark": dict(layout=True, page="#0d1117", board="#001023", grid="#163454",
                 ink="#e6edf3", muted="#9198a1", label="#f2eda1", outline="#f2eda1", edge="#d0d2cd",
                 top="#c83434", bottom="#4d7fc4", pad="#e3b72e", icon="#e3b72e", body="none",
                 hole="#0d1117", pulse="#fff4bd", lit="#ffd75e", off="#10243a",
                 red="#d64545", blue="#4d8fe0"),
    # Schematic view: the colours of KiCad's schematic editor, on GitHub's light page.
    "light": dict(layout=False, page="#ffffff", board="#ffffff", grid="#d9d9cf",
                  ink="#1f2328", muted="#59636e", label="#006464", outline="#840000", edge="#840000",
                  top="#008400", bottom="#008400", pad="#840000", icon="#840000", body="#ffffc2",
                  hole="#ffffff", pulse="#e07b00", lit="#ffc42e", off="#ffffc2",
                  red="#c83434", blue="#2f6fc6"),
}

# ----------------------------------------------------------------------------
# Content (from the 2026 resume)
# ----------------------------------------------------------------------------
NAME = "Shubham Soni"
ROLE = "R&D engineer at Neuroequilibrium, Jaipur"
FIELDS = "Embedded firmware, PCB design and computer vision"

BREAK = (None, None)  # starts a new row in a stack group

STACK = [
    ("Firmware",
     [("c", "C"), ("cplusplus", "C++"), ("espressif", "ESP32"), ("espressif", "ESP-IDF"), BREAK,
      (None, "FreeRTOS"), ("arduino", "Arduino"), ("raspberrypi", "Raspberry Pi")],
     "Buses and links: I²C, SPI, I²S, UART, Wi-Fi, ESP-NOW, WebSocket, OTA"),
    ("Hardware and PCB",
     [(None, "KiCad"), (None, "2-layer boards"), (None, "Gerbers"), BREAK, (None, "IMU, ADC and IR sensors"),
      (None, "Current sensing"), BREAK, (None, "Motor drivers"), (None, "Li-ion and BMS")],
     "From schematic to fabrication files"),
    ("Vision and software",
     [("python", "Python"), ("opencv", "OpenCV"), ("mediapipe", "MediaPipe"), BREAK, ("numpy", "NumPy"),
      ("ultralytics", "YOLOv8"), ("linux", "Linux"), BREAK, ("docker", "Docker"), ("git", "Git")],
     "Tests with unittest, AddressSanitizer and UBSan"),
    ("CAD and BIM",
     [("autocad", "AutoCAD"), ("autodeskrevit", "Revit"), BREAK, ("autodesk", "Navisworks"), ("freecad", "FreeCAD")],
     "2D and 3D BIM models and shop drawings"),
]

TIMELINE = [
    ("2019 – 2023", "B.Tech, Mechanical Engineering", "SKIT, Jaipur"),
    ("Jan – Jul 2025", "MEP engineer", "Pinnacle Infotech Solutions"),
    ("Aug 2025 – now", "R&D engineer", "Neuroequilibrium"),
]


# ----------------------------------------------------------------------------
# Fonts
# ----------------------------------------------------------------------------
def fetch(url: str, dest: pathlib.Path) -> pathlib.Path:
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "profile-assets"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
    return dest


def icon_path(slug: str) -> str:
    if slug == "linkedin":
        return LINKEDIN
    svg = fetch(ICON_URL.format(slug), CACHE / "icons" / f"{slug}.svg").read_text()
    return re.search(r' d="([^"]+)"', svg).group(1)


class Face:
    """Atkinson Hyperlegible Next at one weight: HarfBuzz shapes, fontTools draws."""

    def __init__(self, weight: int, key: str):
        path = str(fetch(BODY_FONT_URL, CACHE / "AtkinsonHyperlegibleNext.ttf"))
        face = hb.Face(hb.Blob.from_file_path(path))
        self.key, self.upem = key, face.upem
        self.font = hb.Font(face)
        self.font.set_variations({"wght": weight})
        tt = TTFont(path)
        self.names = tt.getGlyphOrder()
        self.glyphs = tt.getGlyphSet(location={"wght": weight})
        self.outlines: dict[int, str] = {}

    def shape(self, text: str):
        buf = hb.Buffer()
        buf.add_str(text.replace(" ", " "))
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"kern": True, "liga": True})
        out = [(i.codepoint, p.x_advance, p.x_offset, p.y_offset)
               for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
        if any(gid == 0 for gid, *_ in out):
            raise ValueError(f"a character in {text!r} has no glyph")
        return out

    def width(self, text: str, size: float) -> float:
        return sum(adv for _, adv, _, _ in self.shape(text)) * size / self.upem

    def outline(self, gid: int) -> str:
        if gid not in self.outlines:
            pen = SVGPathPen(self.glyphs, ntos=lambda v: str(round(v)))
            self.glyphs[self.names[gid]].draw(pen)
            self.outlines[gid] = pen.getCommands()
        return self.outlines[gid]


class Stroke:
    """Hershey Simplex, a single-line plotter font. 21 units are one cap height."""

    CAP, BASE = 21.0, 9

    def __init__(self):
        lines = fetch(STROKE_FONT_URL, CACHE / "rowmans.jhf").read_text().splitlines()
        self.glyphs: dict[str, tuple] = {}
        i, code = 0, 32
        while i < len(lines):
            count, body = int(lines[i][5:8]), lines[i][8:]
            while len(body) < 2 * count:
                i += 1
                body += lines[i]
            self.glyphs[chr(code)] = self.parse(body[:2 * count])
            code, i = code + 1, i + 1
        self.glyphs[" "] = (-5.5, 5.5, [])
        _, _, strokes = self.glyphs["-"]
        self.glyphs["–"] = (-10, 10, [[(x * 0.7, y) for x, y in s] for s in strokes])

    @staticmethod
    def parse(body: str):
        left, right = ord(body[0]) - 82, ord(body[1]) - 82
        strokes, cur = [], []
        for j in range(2, len(body), 2):
            pair = body[j:j + 2]
            if pair == " R":
                strokes, cur = strokes + [cur] if cur else strokes, []
            else:
                cur.append((ord(pair[0]) - 82, ord(pair[1]) - 82))
        return left, right, strokes + [cur] if cur else strokes

    def width(self, text: str, cap: float) -> float:
        return sum(self.glyphs[ch][1] - self.glyphs[ch][0] for ch in text) * cap / self.CAP

    def path(self, text: str, x: float, base: float, cap: float) -> str:
        k, out, pen = cap / self.CAP, [], x
        for ch in text:
            left, right, strokes = self.glyphs[ch]
            for st in strokes:
                pts = [f"{pen + (px - left) * k:.1f} {base + (py - self.BASE) * k:.1f}" for px, py in st]
                out.append("M" + " L".join(pts))
            pen += (right - left) * k
        return "".join(out)


BODY = Face(400, "r")
MEDIUM = Face(500, "m")
SEMI = Face(600, "s")
STROKE = Stroke()


def wrap(face: Face, text: str, size: float, width: float) -> list[str]:
    lines, line = [], ""
    for word in text.split(" "):
        trial = f"{line} {word}".strip()
        if line and face.width(trial, size) > width:
            lines, line = lines + [line], word
        else:
            line = trial
    return lines + [line] if line else lines


# ----------------------------------------------------------------------------
# Document and drawing parts that know the two views
# ----------------------------------------------------------------------------
class Doc:
    def __init__(self, width: float, height: float, theme: str, label: str):
        self.w, self.h, self.label = width, height, label
        self.c = THEMES[theme]
        self.layout = self.c["layout"]
        self.parts: list[str] = []
        self.css: list[str] = []
        self.defs: dict[str, str] = {}
        self.extra = ""
        self.stroked = False

    def add(self, *parts: str) -> None:
        self.parts.extend(parts)

    def text(self, face: Face, s: str, x: float, y: float, size: float, fill: str,
             anchor: str = "start", attrs: str = "") -> str:
        glyphs = face.shape(s)
        k = size / face.upem
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * sum(g[1] for g in glyphs) * k
        uses, pen = [], x / k
        for gid, adv, xo, yo in glyphs:
            d = face.outline(gid)
            if d:
                ref = f"{face.key}{gid}"
                self.defs[ref] = d
                uses.append(f'<use href="#{ref}" x="{pen + xo:.0f}" y="{yo - y / k:.0f}"/>')
            pen += adv
        return f'<g fill="{fill}" transform="scale({k:.5f} {-k:.5f})" {attrs}>{"".join(uses)}</g>'

    def stroke(self, s: str, x: float, y: float, cap: float, color: str | None = None,
               anchor: str = "start", weight: float | None = None, attrs: str = "") -> str:
        """Text in the single-line font; cap is the cap height in px."""
        self.stroked = True
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * STROKE.width(s, cap)
        w = weight or max(1.15, cap * 0.13)
        return (f'<path d="{STROKE.path(s, x, y, cap)}" fill="none" stroke="{color or self.c["label"]}" '
                f'stroke-width="{w:.2f}" stroke-linecap="round" stroke-linejoin="round" {attrs}/>')

    def icon(self, slug: str, x: float, y: float, size: float, fill: str) -> str:
        self.defs[f"i-{slug}"] = icon_path(slug)
        return f'<use href="#i-{slug}" fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({size / 24:.4f})"/>'

    def svg(self) -> str:
        defs = "".join(f'<path id="{k}" d="{v}"/>' for k, v in self.defs.items())
        css = "".join(self.css)
        if css:
            css += "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        label = html.escape(self.label)
        note = f"<!-- {HERSHEY_NOTE} -->" if self.stroked else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:.0f}" height="{self.h:.0f}" '
                f'viewBox="0 0 {self.w:.0f} {self.h:.0f}" role="img" aria-label="{label}">{note}'
                f"<title>{label}</title>{f'<style>{css}</style>' if css else ''}<defs>{defs}{self.extra}</defs>"
                f'{"".join(self.parts)}</svg>\n')


def poly(points) -> str:
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def length(points) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def bend(d: Doc, x0: float, y0: float, x1: float, y1: float, xb: float):
    """Horizontal run, a 45° jog in the layout view or a square jog in the schematic view, horizontal run."""
    dy = y1 - y0
    if not dy:
        return [(x0, y0), (x1, y1)]
    if d.layout:
        return [(x0, y0), (xb, y0), (xb + abs(dy), y1), (x1, y1)]
    xm = xb + abs(dy) / 2
    return [(x0, y0), (xm, y0), (xm, y1), (x1, y1)]


def link(d: Doc, points, layer: str = "top", width: float | None = None, dash: str = "") -> str:
    """A copper trace (layout view) or a wire (schematic view)."""
    c = d.c
    w = width or (3 if d.layout else 1.6)
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<path d="{poly(points)}" fill="none" stroke="{c[layer]}" stroke-width="{w}" '
            f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')


def node(d: Doc, x: float, y: float, r: float = 6) -> str:
    """A via (layout view) or a junction dot (schematic view)."""
    c = d.c
    if d.layout:
        return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c["hole"]}" stroke="{c["pad"]}" '
                f'stroke-width="{r * 0.5:.1f}"/>')
    return f'<circle cx="{x}" cy="{y}" r="{r * 0.6:.1f}" fill="{c["top"]}"/>'


def part(d: Doc, x: float, y: float, w: float, h: float, rx: float = 2) -> str:
    """A part: a silkscreen outline (layout view) or a symbol body (schematic view)."""
    c = d.c
    if d.layout:
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" '
                f'stroke="{c["outline"]}" stroke-width="1.4"/>')
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{c["body"]}" '
            f'stroke="{c["outline"]}" stroke-width="1.6"/>')


def pins(d: Doc, side: str, x: float, ys, size=(10, 5)) -> str:
    """Pads on a part edge (layout view) or pin stubs (schematic view). side: left/right."""
    c, out = d.c, []
    for y in ys:
        if d.layout:
            pw, ph = size
            out.append(f'<rect x="{x - pw / 2:.1f}" y="{y - ph / 2:.1f}" width="{pw}" height="{ph}" '
                       f'rx="1" fill="{c["pad"]}"/>')
        else:
            x2 = x - 12 if side == "left" else x + 12
            out.append(f'<path d="M{x} {y} H{x2}" stroke="{c["outline"]}" stroke-width="1.6"/>')
    return "".join(out)


def pin_end(d: Doc, side: str, x: float) -> float:
    """Where a trace or wire meets a pad (centre) or a pin (its outer end)."""
    if d.layout:
        return x
    return x - 12 if side == "left" else x + 12


def lamp(d: Doc, x: float, y: float, r: float, color: str, glow: bool = True) -> str:
    out = f'<circle cx="{x}" cy="{y}" r="{r * 1.9:.1f}" fill="{color}" fill-opacity=".22"/>' if glow and d.layout else ""
    return out + f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def ref(d: Doc, text: str, x: float, y: float, anchor: str = "start", cap: float = 9) -> str:
    """A reference designator or part name in the single-line font."""
    return d.stroke(text, x, y, cap, d.c["label"], anchor, weight=1.35)


def note(d: Doc, text: str, x: float, y: float, anchor: str = "start", size: float = 12.5) -> str:
    """A short value or caption in the body font."""
    return d.text(BODY, text, x, y, size, d.c["muted"], anchor)


def page(d: Doc) -> str:
    return f'<rect width="{d.w:.0f}" height="{d.h:.0f}" fill="{d.c["page"]}"/>'


# ----------------------------------------------------------------------------
# Banner: a camera, an ESP32-S3 and six chained LEDs, with one signal run
# ----------------------------------------------------------------------------
def banner(theme: str) -> Doc:
    W, H = 840, 300
    d = Doc(W, H, theme, f"{NAME}, {ROLE}. {FIELDS}. The drawing shows a camera connected to an "
                         "ESP32-S3 module that drives a chain of six LEDs.")
    c, lay = d.c, d.layout
    d.add(page(d))
    d.extra += (f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">'
                f'<circle cx="12" cy="12" r="1" fill="{c["grid"]}"/></pattern>')
    if lay:
        d.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{c["board"]}" '
              f'stroke="{c["edge"]}" stroke-width="1.5"/>',
              f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="url(#grid)"/>')
        for hx, hy in [(28, 28), (W - 28, 28), (28, H - 28), (W - 28, H - 28)]:
            d.add(f'<circle cx="{hx}" cy="{hy}" r="9" fill="{c["hole"]}" stroke="{c["pad"]}" stroke-width="3.5"/>')
    else:
        d.add(f'<rect x="20" y="20" width="{W - 40}" height="{H - 40}" fill="url(#grid)"/>')
        for inset in (6, 20):
            d.add(f'<rect x="{inset}" y="{inset}" width="{W - 2 * inset}" height="{H - 2 * inset}" '
                  f'fill="none" stroke="{c["edge"]}" stroke-width="1.2"/>')
        for k in range(6):
            x0 = 20 + (W - 40) * k / 6
            if k:
                d.add(f'<path d="M{x0:.1f} 6 V20 M{x0:.1f} {H - 20} V{H - 6}" stroke="{c["edge"]}" stroke-width="1.2"/>')
            for yy in (16.5, H - 9.5):
                d.add(d.stroke(str(k + 1), x0 + (W - 40) / 12, yy, 7, c["edge"], "middle", weight=1.1))
        for k in range(3):
            y0 = 20 + (H - 40) * k / 3
            if k:
                d.add(f'<path d="M6 {y0:.1f} H20 M{W - 20} {y0:.1f} H{W - 6}" stroke="{c["edge"]}" stroke-width="1.2"/>')
            for xx in (13, W - 13):
                d.add(d.stroke("ABC"[k], xx, y0 + (H - 40) / 6 + 3.5, 7, c["edge"], "middle", weight=1.1))

    # Name and role.
    d.add(d.stroke(NAME, 56, 128, 38, c["label"] if lay else c["ink"], weight=4.6))
    d.add(d.text(MEDIUM, ROLE, 57, 172, 21, c["ink"]))
    d.add(d.text(BODY, FIELDS, 57, 202, 17, c["muted"]))

    # Geometry. The schematic view uses one pin pitch, so its bus wires run straight.
    jx, jy, jw = 500, 126, 44
    bus_y = [138, 146, 154, 162] if lay else [138, 150, 162, 174]
    jh = 48 if lay else 60
    ux, uy, uw, uh = 604, 62, 112, 176
    side_y = [114 + 12 * i for i in range(10)]
    lx, led_y = 792, [70 + 32 * i for i in range(6)]
    din, out0 = pin_end(d, "left", lx - 11), pin_end(d, "right", ux + uw)
    x_from, x_to = pin_end(d, "right", jx + jw), pin_end(d, "left", ux)
    bus = [bend(d, x_from, y0, x_to, y1, 566) for y0, y1 in zip(bus_y, side_y[2:6])]
    if lay:
        via = (744, side_y[0])
        first = [(out0, side_y[0]), via]
        to_d1 = [via, (744, 86), (766, led_y[0] - 6), (din, led_y[0] - 6)]
    else:
        first = [(out0, side_y[0]), (748, side_y[0])]
        to_d1 = [(748, side_y[0]), (748, led_y[0] - 6), (din, led_y[0] - 6)]
    jogs = []
    for a, b in zip(led_y, led_y[1:]):
        if lay:
            jogs.append([(din, a + 6), (din - 8, a + 6), (din - 12, a + 10), (din - 12, b - 10), (din - 8, b - 6), (din, b - 6)])
        else:
            jogs.append([(din, a + 6), (din - 8, a + 6), (din - 8, b - 6), (din, b - 6)])

    # The signal path from U1 through every LED, and where it reaches each LED input.
    path = first + to_d1[1:]
    hits = [length(path)]
    for jog in jogs:
        path = path + jog
        hits.append(length(path))
    path = path + [(din, led_y[-1] + 6)]
    dash, t_bus, t_chain, dur = 16, 0.55, 1.45, 2.1
    total = length(path)
    lit_at = [t_chain + dur * (h + 8 + dash) / (total + dash) for h in hits]

    # Traces or wires.
    for pts in bus:
        d.add(link(d, pts, "top", 2.4 if lay else None))
    if lay:
        d.add(link(d, first, "top"), link(d, to_d1, "bottom"))
    else:
        d.add(link(d, first + to_d1[1:], "top"))
    for jog in jogs:
        d.add(link(d, jog, "bottom"))
    if lay:
        d.add(node(d, *via, r=6))

    # J2: camera.
    d.add(part(d, jx, jy, jw, jh, 3))
    d.add(f'<circle cx="{jx + jw / 2}" cy="{jy + jh / 2}" r="13" fill="{c["hole"] if lay else c["body"]}" '
          f'stroke="{c["pad"]}" stroke-width="{3 if lay else 1.6}"/>')
    d.add(f'<circle class="lens" cx="{jx + jw / 2}" cy="{jy + jh / 2}" r="5.5" fill="{c["outline"]}" fill-opacity=".9"/>')
    d.add(pins(d, "right", jx + jw, bus_y, (8, 4.5)))
    d.add(ref(d, "J2", jx, jy - 10), note(d, "Camera", jx + jw / 2, jy + jh + 20, "middle"))

    # U1: ESP32-S3 module.
    d.add(part(d, ux, uy, uw, uh))
    if lay:
        d.extra += (f'<pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                    f'<path d="M0 0 V7" stroke="{c["outline"]}" stroke-opacity=".45" stroke-width="1.1"/></pattern>')
        d.add(f'<rect x="{ux + 4}" y="{uy + 4}" width="{uw - 8}" height="34" fill="url(#hatch)" '
              f'stroke="{c["outline"]}" stroke-opacity=".6" stroke-dasharray="3 3"/>')
        d.add(pins(d, "left", ux, side_y), pins(d, "right", ux + uw, side_y))
        for j in range(7):
            bx = ux + 20 + 12 * j
            d.add(f'<rect x="{bx - 2.5}" y="{uy + uh - 5}" width="5" height="10" rx="1" fill="{c["pad"]}"/>')
    else:
        ax = ux + uw / 2
        d.add(f'<path d="M{ax} {uy} V{uy - 16} M{ax - 9} {uy - 30} L{ax + 9} {uy - 30} L{ax} {uy - 16} Z" '
              f'fill="none" stroke="{c["outline"]}" stroke-width="1.6" stroke-linejoin="round"/>')
        d.add(pins(d, "left", ux, side_y[2:6]), pins(d, "right", ux + uw, side_y[:1]))
    d.add(ref(d, "U1", ux, uy - 10))
    d.add(d.stroke("ESP32-S3", ux + uw / 2, uy + uh / 2 + 22, 11, c["label"], "middle", weight=1.5))
    d.add(note(d, "Wi-Fi and BLE", ux + uw / 2, uy + uh / 2 + 44, "middle", 12))

    # D1 to D6: addressable LEDs. Each one switches on when the data reaches it.
    for y, t in zip(led_y, lit_at):
        anim = f'style="animation:on .25s ease-out {t:.2f}s both"'
        d.add(part(d, lx - 11, y - 11, 22, 22, 2))
        d.add(pins(d, "left", lx - 11, [y - 6, y + 6], (7, 4)))
        if lay:
            d.add(pins(d, "right", lx + 11, [y - 6, y + 6], (7, 4)),
                  f'<path d="M{lx - 11} {y - 5} L{lx - 5} {y - 11}" stroke="{c["outline"]}" stroke-width="1.2"/>',
                  f'<g {anim}>{lamp(d, lx, y, 5.5, c["lit"])}</g>')
        else:
            d.add(f'<rect x="{lx - 10.2}" y="{y - 10.2}" width="20.4" height="20.4" rx="1.5" fill="{c["lit"]}" {anim}/>',
                  f'<path d="M{lx - 5} {y - 5} V{y + 5} L{lx + 4} {y} Z M{lx + 4} {y - 5} V{y + 5}" '
                  f'fill="none" stroke="{c["outline"]}" stroke-width="1.2" stroke-linejoin="round"/>')
    d.add(ref(d, "D1 – D6", lx - 24, led_y[-1] + 32, "middle"))

    # One signal run: the lens flashes, the bus carries the frame, U1 sends data down the chain.
    def run(points, start, secs, name):
        span = length(points)
        d.css.append(f"@keyframes {name}{{from{{stroke-dashoffset:{dash}}}to{{stroke-dashoffset:{-span:.1f}}}}}")
        d.add(f'<path d="{poly(points)}" fill="none" stroke="{c["pulse"]}" stroke-width="{3.2 if lay else 2.6}" '
              f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{dash} {span + 2 * dash:.1f}" '
              f'stroke-dashoffset="{dash}" style="animation:{name} {secs}s linear {start:.2f}s both"/>')

    for i, pts in enumerate(bus):
        run(pts, t_bus + 0.07 * i, 0.6, f"b{i}")
    run(path, t_chain, dur, "ch")
    d.css.append("@keyframes on{from{opacity:0}to{opacity:1}}")
    d.css.append(f"@keyframes flash{{0%,100%{{fill:{c['outline']}}}35%{{fill:{c['lit']}}}}}"
                 ".lens{animation:flash .6s ease-out .15s}")
    return d


# ----------------------------------------------------------------------------
# Stack: four groups, drawn as silkscreen blocks or dashed schematic boxes
# ----------------------------------------------------------------------------
def marker(d: Doc, x: float, y: float) -> str:
    """A small pad for an item that has no logo."""
    return f'<rect x="{x - 4}" y="{y - 4}" width="8" height="8" rx="{1.5 if d.layout else 0}" fill="{d.c["pad"]}"/>'


def items_flow(d: Doc, items, x: float, y: float, width: float, size: float = 15, row: float = 32,
               gap: float = 22):
    c, out, cx, cy = d.c, [], x, y
    for slug, label in items:
        if label is None:
            cx, cy = x, cy + row
            continue
        lead = 26 if slug else 18
        w = lead + MEDIUM.width(label, size)
        if cx > x and cx + w > x + width:
            cx, cy = x, cy + row
        mid = cy + row / 2
        if slug:
            out.append(d.icon(slug, cx, mid - 8.5, 17, c["icon"]))
        else:
            out.append(marker(d, cx + 4, mid))
        out.append(d.text(MEDIUM, label, cx + lead, mid + size * 0.34, size, c["ink"]))
        cx += w + gap
    return "".join(out), cy + row


def group_box(d: Doc, x: float, y: float, w: float, h: float, title: str) -> str:
    c = d.c
    cap = 10
    tw = STROKE.width(title, cap)
    if d.layout:
        box = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="none" stroke="{c["outline"]}" '
               f'stroke-opacity=".55" stroke-width="1.3"/>')
    else:
        box = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{c["outline"]}" '
               f'stroke-width="1.3" stroke-dasharray="7 4"/>')
    gap = f'<rect x="{x + 12}" y="{y - 8}" width="{tw + 14:.1f}" height="16" fill="{c["page"]}"/>'
    return box + gap + d.stroke(title, x + 19, y + cap / 2, cap, c["label"], weight=1.45)


def stack(theme: str) -> Doc:
    W, gx, gy, pad = 840, 24, 34, 20
    gw = (W - gx) / 2
    d = Doc(W, 0, theme, "Tech stack. " + " ".join(
        f"{t}: {', '.join(lbl for _, lbl in items if lbl)}. {cap}." for t, items, cap in STACK))
    c = d.c
    groups = []
    for title, items, caption in STACK:
        body, bottom = items_flow(d, items, pad, 24, gw - 2 * pad)
        lines = wrap(BODY, caption, 13.5, gw - 2 * pad)
        cap_svg = "".join(d.text(BODY, ln, pad, bottom + 22 + 19 * i, 13.5, c["muted"]) for i, ln in enumerate(lines))
        groups.append((title, body + cap_svg, bottom + 22 + 19 * (len(lines) - 1) + 18))
    y, out = 10.0, []
    for r in range(0, len(groups), 2):
        pair = groups[r:r + 2]
        h = max(g[2] for g in pair)
        for col, (title, body, _) in enumerate(pair):
            x = col * (gw + gx) + 0.75
            out.append(group_box(d, x, y, gw - 1.5, h, title))
            out.append(f'<g transform="translate({x:.1f} {y:.1f})">{body}</g>')
        y += h + gy
    d.h = y - gy + 2
    d.add(page(d), *out)
    return d


# ----------------------------------------------------------------------------
# Timeline: one trace with a via at each change (or a wire with junctions)
# ----------------------------------------------------------------------------
def timeline(theme: str) -> Doc:
    W, H, y0 = 840, 150, 60
    xs = [140, 420, 700]
    d = Doc(W, H, theme, "Timeline. " + " ".join(f"{a}: {b}, {p}." for a, b, p in TIMELINE))
    c = d.c
    d.add(page(d))
    stops = [24] + xs + [W - 24]
    layers = ["bottom", "top", "bottom", "top"]
    for i, (a, b) in enumerate(zip(stops, stops[1:])):
        future = i == len(stops) - 2
        d.add(link(d, [(a, y0), (b, y0)], layers[i] if d.layout else "top", dash="2 8" if future else ""))
    if d.layout:
        d.add(f'<circle cx="24" cy="{y0}" r="5" fill="{c["pad"]}"/>')
    for i, (when, what, where) in enumerate(TIMELINE):
        x = xs[i]
        if i == len(xs) - 1 and d.layout:
            d.add(f'<circle cx="{x}" cy="{y0}" r="16" fill="none" stroke="{c["pad"]}" stroke-opacity=".35" stroke-width="1.5"/>')
        d.add(node(d, x, y0, 9 if d.layout else 7))
        d.add(d.stroke(when, x, y0 - 24, 10, c["label"], "middle", weight=1.45))
        d.add(d.text(SEMI, what, x, y0 + 46, 17, c["ink"], "middle"))
        d.add(d.text(BODY, where, x, y0 + 70, 14.5, c["muted"], "middle"))
    return d


# ----------------------------------------------------------------------------
# Project drawings (no titles: the README holds the text)
# ----------------------------------------------------------------------------
def person(d: Doc, x: float, foot: float, h: float = 50) -> str:
    c = d.c
    head = foot - h + 7
    return (f'<circle cx="{x}" cy="{head}" r="6.5" fill="none" stroke="{c["muted"]}" stroke-width="1.6"/>'
            f'<path d="M{x - 10} {foot} V{head + 21} Q{x - 10} {head + 11} {x} {head + 11} '
            f'Q{x + 10} {head + 11} {x + 10} {head + 21} V{foot}" fill="none" stroke="{c["muted"]}" '
            f'stroke-width="1.6" stroke-linejoin="round"/>')


def wifi(d: Doc, x: float, y: float, s: float = 1) -> str:
    c = d.c
    arcs = "".join(f'<path d="M{x - r * s:.1f} {y:.1f} A{r * s:.1f} {r * s:.1f} 0 0 1 {x + r * s:.1f} {y:.1f}" '
                   f'transform="rotate(0)" fill="none" stroke="{c["label"]}" stroke-width="1.6" '
                   f'stroke-linecap="round"/>' for r in (6, 11, 16))
    return arcs + f'<circle cx="{x}" cy="{y + 1}" r="2" fill="{c["label"]}"/>'


def camera(d: Doc, x: float, y: float, w: float = 40, h: float = 26) -> str:
    c = d.c
    return (part(d, x, y, w, h, 4)
            + f'<circle cx="{x + w / 2}" cy="{y + h / 2}" r="{h * 0.3:.1f}" fill="{c["hole"] if d.layout else c["body"]}" '
              f'stroke="{c["pad"]}" stroke-width="{2.2 if d.layout else 1.4}"/>')


def photo_wall(theme: str) -> Doc:
    W, H = 840, 232
    d = Doc(W, H, theme, "How the LED photo wall works: a webcam watches a floor zone with three people, "
                         "a Raspberry Pi 4 counts them with YOLOv8n and sends the count over Wi-Fi to an "
                         "ESP32, and the ESP32 drops one lit block per person into a wall of 24 boxes.")
    c = d.c
    d.add(page(d))
    floor = 196
    # Scene: webcam over a floor zone with three people.
    d.add(camera(d, 30, 40))
    d.add(ref(d, "Webcam", 30, 30))
    d.add(f'<path d="M44 66 L70 {floor - 58} M56 66 L196 {floor - 58}" stroke="{c["muted"]}" '
          f'stroke-opacity=".7" stroke-width="1.2" stroke-dasharray="3 4"/>')
    for px in (98, 136, 174):
        d.add(person(d, px, floor))
    d.add(f'<path d="M66 {floor + 4} H204 M66 {floor - 2} V{floor + 10} M204 {floor - 2} V{floor + 10}" '
          f'stroke="{c["muted"]}" stroke-width="1.4"/>')
    d.add(note(d, "Floor zone", 135, floor + 26, "middle"))
    # Raspberry Pi, Wi-Fi, ESP32.
    rx, ry, rw, rh = 262, 64, 132, 64
    d.add(link(d, bend(d, 70, 53, rx if d.layout else rx - 0, ry + 18, 150), "top"))
    d.add(part(d, rx, ry, rw, rh, 3), ref(d, "Raspberry Pi 4", rx, ry - 10))
    d.add(d.text(SEMI, "YOLOv8n", rx + rw / 2, ry + 30, 16, c["ink"], "middle"),
          note(d, "counts people", rx + rw / 2, ry + 50, "middle", 12.5))
    ex, ey, ew, eh = 486, 64, 104, 64
    d.add(f'<path d="M{rx + rw} {ry + rh / 2} H{ex}" stroke="{c["label"]}" stroke-width="1.6" stroke-dasharray="2 6" '
          f'stroke-linecap="round"/>')
    d.add(wifi(d, (rx + rw + ex) / 2, ry + rh / 2 - 10, 0.9), note(d, "Wi-Fi", (rx + rw + ex) / 2, ry + rh / 2 + 24, "middle", 12.5))
    d.add(part(d, ex, ey, ew, eh, 3), ref(d, "ESP32", ex, ey - 10))
    d.add(d.text(SEMI, "LED data", ex + ew / 2, ey + 30, 16, c["ink"], "middle"),
          note(d, "3,000+ LEDs", ex + ew / 2, ey + 50, "middle", 12.5))
    # The wall: 6 x 4 boxes, one block per person.
    box, gap, wx, wy = 26, 6, 626, 34
    d.add(link(d, [(ex + ew, ey + eh / 2), (wx - 5, ey + eh / 2)], "top"))
    lit = {(3, 1): 1, (3, 4): 1, (1, 2): 1, (0, 2): 0.35}
    for r in range(4):
        for col in range(6):
            bx, by = wx + col * (box + gap), wy + r * (box + gap)
            a = lit.get((r, col))
            if a:
                glow = (f'<rect x="{bx - 4}" y="{by - 4}" width="{box + 8}" height="{box + 8}" rx="6" fill="{c["lit"]}" '
                        f'fill-opacity="{0.18 * a:.2f}"/>' if d.layout else "")
                d.add(glow + f'<rect x="{bx}" y="{by}" width="{box}" height="{box}" rx="3" fill="{c["lit"]}" '
                             f'fill-opacity="{a}" stroke="{c["outline"]}" stroke-opacity="{.6 if d.layout else 1}" stroke-width="1.2"/>')
            else:
                d.add(f'<rect x="{bx}" y="{by}" width="{box}" height="{box}" rx="3" fill="{c["off"] if d.layout else "none"}" '
                      f'stroke="{c["outline"]}" stroke-opacity="{.45 if d.layout else .8}" stroke-width="1.2"/>')
    d.add(note(d, "24 boxes, one block per person", wx + (6 * box + 5 * gap) / 2, wy + 4 * (box + gap) + 18, "middle"))
    return d


def color_connect(theme: str) -> Doc:
    W, H = 320, 210
    d = Doc(W, H, theme, "Three Color Connect cubes. Two cubes touch on pogo pins and the cube that moved "
                         "farthest passes its red colour to the next cube. The third cube, still blue, "
                         "talks to them over ESP-NOW.")
    c = d.c
    d.add(page(d))
    s, y = 62, 92
    cubes = [(34, c["red"]), (34 + s + 4, c["red"]), (34 + 2 * s + 76, c["blue"])]
    for x, col in cubes:
        d.add(part(d, x, y, s, s, 8), lamp(d, x + s / 2, y + s / 2, 11, col))
    # Motion marks on the first cube, contacts between the first two.
    for k, yy in enumerate((y + 16, y + 31, y + 46)):
        d.add(f'<path d="M{14 + 4 * (k % 2)} {yy} H{26}" stroke="{c["muted"]}" stroke-width="1.6" stroke-linecap="round"/>')
    cx = 34 + s + 2
    for yy in (y + 22, y + 40):
        d.add(f'<rect x="{cx - 3}" y="{yy - 3}" width="6" height="6" rx="1" fill="{c["pad"]}"/>')
    d.add(note(d, "pogo pins", cx, y + s + 22, "middle", 12))
    # The colour passes from cube 1 to cube 2.
    a, b = 34 + s / 2, 34 + s + 4 + s / 2
    d.add(f'<path d="M{a} {y - 8} Q{(a + b) / 2} {y - 34} {b} {y - 8}" fill="none" stroke="{c["label"]}" '
          f'stroke-width="1.6" stroke-linecap="round"/>'
          f'<path d="M{b - 7} {y - 13} L{b} {y - 8} L{b - 1} {y - 16}" fill="none" stroke="{c["label"]}" '
          f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
    d.add(note(d, "colour in about 2 s", (a + b) / 2, y - 40, "middle", 12))
    # ESP-NOW between cube 2 and cube 3.
    x2, x3 = 34 + 2 * s + 4, 34 + 2 * s + 76
    d.add(f'<path d="M{x2 + 6} {y + s / 2} H{x3 - 6}" stroke="{c["label"]}" stroke-width="1.6" '
          f'stroke-dasharray="2 6" stroke-linecap="round"/>')
    d.add(ref(d, "ESP-NOW", (x2 + x3) / 2, y + s / 2 - 12, "middle", 8))
    d.add(note(d, "no master cube", x3 + s / 2, y + s + 22, "middle", 12))
    return d


def colour_detector(theme: str) -> Doc:
    W, H = 320, 210
    d = Doc(W, H, theme, "A camera looks at a plaid shirt, a Raspberry Pi 4 finds its main colour in about "
                         "70 ms and a WS2811 LED strip shows that colour.")
    c = d.c
    d.add(page(d))
    d.add(camera(d, 26, 30, 40, 26), ref(d, "Camera", 26, 20))
    # A shirt with a plaid pattern.
    sx, sy = 30, 92
    shirt = (f"M{sx + 22} {sy} L{sx} {sy + 14} L{sx + 9} {sy + 34} L{sx + 19} {sy + 29} V{sy + 92} H{sx + 75} "
             f"V{sy + 29} L{sx + 85} {sy + 34} L{sx + 94} {sy + 14} L{sx + 72} {sy} "
             f"Q{sx + 47} {sy + 14} {sx + 22} {sy}Z")
    d.extra += (f'<pattern id="plaid" width="16" height="16" patternUnits="userSpaceOnUse">'
                f'<rect width="16" height="16" fill="{c["red"]}" fill-opacity="{.75 if d.layout else .85}"/>'
                f'<rect y="5" width="16" height="3" fill="{c["blue"]}"/><rect x="5" width="3" height="16" fill="{c["blue"]}"/>'
                f'<rect y="12" width="16" height="1.5" fill="{c["page"]}" fill-opacity=".6"/></pattern>')
    d.add(f'<path d="{shirt}" fill="url(#plaid)" stroke="{c["muted"]}" stroke-width="1.6" stroke-linejoin="round"/>')
    d.add(f'<path d="M46 56 L{sx + 10} {sy - 6} M46 56 L{sx + 84} {sy - 6}" stroke="{c["muted"]}" '
          f'stroke-opacity=".7" stroke-width="1.2" stroke-dasharray="3 4"/>')
    # Raspberry Pi and the LED strip.
    rx, ry, rw, rh = 174, 30, 120, 58
    d.add(link(d, bend(d, 66, 43, rx, ry + 22, 110), "top"))
    d.add(part(d, rx, ry, rw, rh, 3), ref(d, "Raspberry Pi 4", rx, ry - 10))
    d.add(d.text(SEMI, "about 70 ms", rx + rw / 2, ry + 26, 15, c["ink"], "middle"),
          note(d, "MediaPipe, OpenCV", rx + rw / 2, ry + 45, "middle", 12))
    lx0, ly = 178, 150
    d.add(link(d, [(rx + rw / 2, ry + rh), (rx + rw / 2, ly - 22), (lx0 + 4, ly - 22), (lx0 + 4, ly - 10)], "top"))
    for i in range(8):
        x = lx0 + 4 + i * 15
        d.add(part(d, x - 6, ly - 6, 12, 12, 2), lamp(d, x, ly, 3.6, c["red"], glow=True))
    d.add(note(d, "WS2811 strip", lx0 + 4 + 52, ly + 30, "middle", 12))
    return d


def voice_assistant(theme: str) -> Doc:
    W, H = 320, 210
    d = Doc(W, H, theme, "A microphone sends 16 kHz audio over I2S to an ESP32-S3, which sends it as one WAV "
                         "file over an authenticated WebSocket to a Python server and plays the reply.")
    c = d.c
    d.add(page(d))
    # Microphone.
    mx, my = 36, 62
    d.add(f'<rect x="{mx - 9}" y="{my}" width="18" height="34" rx="9" fill="{c["body"] if not d.layout else "none"}" '
          f'stroke="{c["outline"]}" stroke-width="1.6"/>'
          f'<path d="M{mx - 15} {my + 22} a15 15 0 0 0 30 0 M{mx} {my + 37} v12 M{mx - 9} {my + 49} h18" '
          f'fill="none" stroke="{c["outline"]}" stroke-width="1.6" stroke-linecap="round"/>')
    d.add(ref(d, "Mic", mx, my - 12, "middle"))
    # ESP32-S3.
    ex, ey, ew, eh = 88, 56, 96, 62
    d.add(link(d, [(mx + 16, my + 17), (ex, my + 17)], "top"), note(d, "I²S", (mx + 16 + ex) / 2, my + 8, "middle", 12))
    d.add(part(d, ex, ey, ew, eh, 3), ref(d, "ESP32-S3", ex, ey - 10))
    d.add(d.text(SEMI, "1.5 MiB", ex + ew / 2, ey + 27, 15, c["ink"], "middle"),
          note(d, "PSRAM buffer", ex + ew / 2, ey + 46, "middle", 12))
    # Server.
    sx, sy, sw, sh = 252, 62, 56, 50
    d.add(f'<path d="M{ex + ew} {ey + eh / 2} H{sx}" stroke="{c["label"]}" stroke-width="1.6" stroke-dasharray="2 6" '
          f'stroke-linecap="round"/>')
    lx, ly = (ex + ew + sx) / 2, ey + eh / 2
    d.add(f'<rect x="{lx - 7}" y="{ly - 4}" width="14" height="11" rx="2" fill="{c["page"]}" stroke="{c["label"]}" stroke-width="1.5"/>'
          f'<path d="M{lx - 4} {ly - 4} V{ly - 8} a4 4 0 0 1 8 0 V{ly - 4}" fill="none" stroke="{c["label"]}" stroke-width="1.5"/>')
    d.add(part(d, sx, sy, sw, sh, 3), ref(d, "Server", sx, sy - 10))
    d.add(d.text(SEMI, "Python", sx + sw / 2, sy + 30, 14, c["ink"], "middle"))
    d.add(note(d, "WebSocket", lx, ly + 26, "middle", 12))
    # A short recording, drawn as a waveform.
    heights = [6, 14, 26, 18, 34, 22, 40, 28, 16, 30, 20, 36, 24, 12, 28, 18, 8, 14, 22, 10]
    base = 166
    for i, h in enumerate(heights):
        x = 40 + i * 12
        d.add(f'<rect x="{x}" y="{base - h / 2:.1f}" width="5" height="{h}" rx="2.5" fill="{c["label"]}" fill-opacity=".85"/>')
    d.add(note(d, "one 16 kHz WAV per press", 40 + 19 * 6, base + 36, "middle", 12))
    return d


def line_follower(theme: str) -> Doc:
    W, H = 320, 210
    d = Doc(W, H, theme, "Drawing of the line follower controller board, 150 by 150 mm: six IR sensors at "
                         "the front edge, two ADCs, an ESP32 module, a motor driver, two motor connectors "
                         "and a battery connector.")
    c = d.c
    d.add(page(d))
    bx, by, bs = 40, 12, 150
    if d.layout:
        d.add(f'<rect x="{bx}" y="{by}" width="{bs}" height="{bs}" rx="10" fill="{c["board"]}" stroke="{c["edge"]}" stroke-width="1.5"/>')
        for hx, hy in [(bx + 12, by + 12), (bx + bs - 12, by + 12), (bx + 12, by + bs - 12), (bx + bs - 12, by + bs - 12)]:
            d.add(f'<circle cx="{hx}" cy="{hy}" r="5" fill="{c["hole"]}" stroke="{c["pad"]}" stroke-width="2.4"/>')
    else:
        d.add(f'<rect x="{bx}" y="{by}" width="{bs}" height="{bs}" rx="10" fill="none" stroke="{c["edge"]}" stroke-width="1.6"/>')
        for hx, hy in [(bx + 12, by + 12), (bx + bs - 12, by + 12), (bx + 12, by + bs - 12), (bx + bs - 12, by + bs - 12)]:
            d.add(f'<circle cx="{hx}" cy="{hy}" r="4.5" fill="none" stroke="{c["edge"]}" stroke-width="1.4"/>')
    cx = bx + bs / 2
    # Six IR sensors in an arc along the front edge.
    sensors = []
    for i in range(6):
        a = math.radians(-50 + 20 * i)
        x, y = cx + 62 * math.sin(a), by + 22 + 62 * (1 - math.cos(a)) * 0.55
        sensors.append((x, y))
        d.add(f'<g transform="rotate({math.degrees(a):.1f} {x:.1f} {y:.1f})">{part(d, x - 6, y - 4, 12, 8, 1.5)}'
              f'<circle cx="{x - 2.5:.1f}" cy="{y:.1f}" r="1.6" fill="{c["pad"]}"/>'
              f'<circle cx="{x + 2.5:.1f}" cy="{y:.1f}" r="1.6" fill="{c["pad"]}"/></g>')
    # Two ADCs, the ESP32 module, the motor driver.
    adcs = [(cx - 44, by + 56), (cx + 22, by + 56)]
    for k, (ax, ay) in enumerate(adcs):
        d.add(part(d, ax, ay, 22, 16, 1.5))
        for sx, sy in sensors[3 * k:3 * k + 3]:
            d.add(link(d, [(sx, sy + 5), (sx, ay - 6 if abs(sx - (ax + 11)) > 2 else ay), (ax + 11, ay)], "top", 1.4 if d.layout else 1.1))
    ux, uy = cx - 26, by + 80
    d.add(part(d, ux, uy, 52, 36, 2), ref(d, "U1", ux + 26, uy + 22, "middle", 8))
    for ax, ay in adcs:
        d.add(link(d, [(ax + 11, ay + 16), (ax + 11, uy - 8), (ux + 26 + (-10 if ax < cx else 10), uy - 8), (ux + 26 + (-10 if ax < cx else 10), uy)],
                   "bottom", 1.4 if d.layout else 1.1))
    mx, my = cx - 14, by + 122
    d.add(part(d, mx, my, 28, 16, 1.5))
    d.add(link(d, [(cx, uy + 36), (cx, my)], "top", 1.4 if d.layout else 1.1))
    for side in (-1, 1):
        jx = cx + side * (bs / 2 - 16)
        d.add(part(d, jx - 7, my - 4, 14, 24, 1.5),
              f'<circle cx="{jx}" cy="{my + 3}" r="2.4" fill="{c["pad"]}"/><circle cx="{jx}" cy="{my + 13}" r="2.4" fill="{c["pad"]}"/>')
        d.add(link(d, [(mx + (28 if side > 0 else 0), my + 8), (jx - side * 7, my + 8)], "top", 1.4 if d.layout else 1.1))
    # Dimension lines.
    dy = by + bs + 14
    d.add(f'<path d="M{bx} {dy - 5} V{dy + 5} M{bx + bs} {dy - 5} V{dy + 5} M{bx} {dy} H{bx + bs}" stroke="{c["muted"]}" stroke-width="1.2"/>')
    d.add(note(d, "150 × 150 mm", cx, dy + 18, "middle", 12))
    d.add(ref(d, "2 layers", bx + bs + 18, by + 30), note(d, "ESP32-WROOM", bx + bs + 18, by + 52, size=12),
          note(d, "6 IR sensors", bx + bs + 18, by + 70, size=12), note(d, "2S Li-ion, BMS", bx + bs + 18, by + 88, size=12))
    return d


# ----------------------------------------------------------------------------
# Link buttons
# ----------------------------------------------------------------------------
def button(theme: str, label: str, slug: str) -> Doc:
    H, pad, size = 44, 16, 15
    W = pad + 18 + 10 + SEMI.width(label, size) + pad
    d = Doc(W, H, theme, label)
    c = d.c
    d.add(page(d))
    if d.layout:
        d.add(f'<rect x="0.75" y="0.75" width="{W - 1.5:.1f}" height="{H - 1.5}" rx="4" fill="{c["board"]}" '
              f'stroke="{c["outline"]}" stroke-opacity=".7" stroke-width="1.5"/>')
    else:
        d.add(f'<rect x="0.8" y="0.8" width="{W - 1.6:.1f}" height="{H - 1.6}" rx="1" fill="{c["body"]}" '
              f'stroke="{c["outline"]}" stroke-width="1.6"/>')
    d.add(d.icon(slug, pad, H / 2 - 9, 18, c["icon"]))
    d.add(d.text(SEMI, label, pad + 28, H / 2 + size * 0.34, size, c["ink"]))
    return d


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        docs = {
            "banner": banner(theme), "stack": stack(theme), "timeline": timeline(theme),
            "project-photo-wall": photo_wall(theme), "project-color-connect": color_connect(theme),
            "project-colour-detector": colour_detector(theme), "project-voice-assistant": voice_assistant(theme),
            "project-line-follower": line_follower(theme),
            "link-linkedin": button(theme, "LinkedIn", "linkedin"),
            "link-stackoverflow": button(theme, "Stack Overflow", "stackoverflow"),
        }
        for name, doc in docs.items():
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(doc.svg(), encoding="utf-8")
            print(f"{path.relative_to(HERE.parent)}  {path.stat().st_size / 1024:.1f} KiB")


if __name__ == "__main__":
    main()
