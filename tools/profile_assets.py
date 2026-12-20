#!/usr/bin/env python3
"""Make the SVG images for the GitHub profile README.

Design: the profile is drawn as a circuit board.
    Every image uses the parts and conventions of PCB design tools. Four
    themes give the same drawings different materials:

      kicad      Dark: KiCad's PCB editor (red and blue copper, gold pads,
                 pale-yellow silkscreen). Light: KiCad's schematic editor.
      green      A classic green solder-mask board with white silkscreen.
      copper     Bare copper traces and gold pads on a black board.
      blueprint  White drafting lines on blueprint blue.

    The kicad theme has a different view for GitHub's light and dark pages.
    The other themes draw each image on its own board or sheet, so their
    light and dark files are the same.

    Labels use Hershey Simplex, the plotter font that KiCad's own text comes
    from. Body text uses Atkinson Hyperlegible Next, which stays readable when
    GitHub scales an image down.

    Motion: the banner and the activity panel play one time. The project
    drawings loop. Visitors who ask for reduced motion see still images.

Usage:
    python3 -m pip install -r tools/requirements.txt
    python3 tools/profile_assets.py                  # static images
    python3 tools/profile_assets.py --theme green    # static images in another theme
    python3 tools/profile_assets.py activity         # contribution heat map (network)

Static images go to public/assets/profile/. The heat map goes to tools/dist/;
the GitHub Action in .github/workflows/activity.yml makes it every six hours and
publishes it to the output branch. All text becomes vector paths, so the
images need no web fonts (GitHub blocks fonts inside SVG images). To change a
text, edit the data below and run the script again. Fonts and icons download
one time into tools/.cache/.
"""
from __future__ import annotations

import argparse
import collections
import colorsys
import datetime as dt
import html
import math
import os
import pathlib
import re
import urllib.request

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "public" / "assets" / "profile"
DIST = HERE / "dist"
CACHE = HERE / ".cache"

DEFAULT_THEME = "kicad"
GITHUB_USER = "ShubhamSoni2699"
CONTRIB_URL = "https://github.com/users/{}/contributions"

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

# ----------------------------------------------------------------------------
# Themes. heat: unlit LED, then GitHub's four contribution levels (checked as
# one-hue ramps with monotone lightness against the surface they sit on).
# pieces: the photo wall's four piece colours (blue, red, green, yellow); neg: the
# white that its other boxes show, dimmed for the board (layout views only).
# ----------------------------------------------------------------------------
# The touch colours of the five bowls in the water-bowl animation: red, green, blue, orange and magenta,
# from the station's default colours. Each theme lightens or deepens them for its background.
DARK_BOWLS = ("#ff5c5c", "#4cc76b", "#6b96ff", "#ffa53f", "#ff5ee4")
KICAD_DARK = dict(
    layout=True, page="#0d1117", panel=None, panel_edge=None, panel_rx=0, board="#001023", grid="#163454",
    ink="#e6edf3", muted="#9198a1", label="#f2eda1", outline="#f2eda1", edge="#d0d2cd",
    top="#c83434", bottom="#4d7fc4", pad="#e3b72e", icon="#e3b72e", body="none",
    hole="#0d1117", pulse="#fff4bd", lit="#ffd75e", off="#10243a", seg_on="#ffd75e", seg_off="#16283d",
    red="#e05252", blue="#4d8fe0", trio=("#e05252", "#4d8fe0", "#4fbf6a"),
    pieces=("#4d8fe0", "#e05252", "#4fbf6a", "#ffd75e"), neg="#b9c2cc",
    heat=("#132840", "#5c4a17", "#9a7419", "#d4a52a", "#ffd75e"),
    bowls=DARK_BOWLS)
KICAD_LIGHT = dict(
    layout=False, page="#ffffff", panel=None, panel_edge=None, panel_rx=0, board="#ffffff", grid="#d9d9cf",
    ink="#1f2328", muted="#59636e", label="#006464", outline="#840000", edge="#840000",
    top="#008400", bottom="#008400", pad="#840000", icon="#840000", body="#ffffc2",
    hole="#ffffff", pulse="#e07b00", lit_ink="#840000", lit="#ffc42e", off="#ffffc2", seg_on="#d03b3b", seg_off="#efe5b4",
    red="#d03b3b", blue="#2f6fc6", trio=("#d03b3b", "#2f6fc6", "#2e9e4f"),
    pieces=("#2f6fc6", "#d03b3b", "#2e9e4f", "#ffc42e"), neg=None,
    heat=("#f3f1e4", "#e3a83f", "#d88a24", "#c2660f", "#8f3f05"),
    bowls=("#e02f2f", "#1f9a43", "#2f62e8", "#ef8700", "#d334c0"))
GREEN = dict(
    layout=True, page="none", panel="#11502f", panel_edge="#0b3a21", panel_rx=18, board="#11502f", grid="#1e6a41",
    ink="#f3f3ee", muted="#b5d3c0", label="#f3f3ee", outline="#f3f3ee", edge="#0b3a21",
    top="#5aa877", bottom="#3f8f5c", pad="#e8b54a", icon="#e8b54a", body="none",
    hole="#0a0f0c", pulse="#fff3b0", lit="#ffe27a", off="#0d4026", seg_on="#fff3b0", seg_off="#123f28",
    red="#ff6b5e", blue="#6fb6ff", trio=("#ff6b5e", "#6fb6ff", "#ffd75e"),
    pieces=("#3f86e8", "#e8473c", "#24a352", "#f5c218"), neg="#d9eadf",
    heat=("#0d4026", "#4a9466", "#7fb593", "#b9dcc6", "#f4fff7"),
    bowls=("#ff6b6b", "#7ce58f", "#7aa4ff", "#ffad4d", "#ff6fe6"))
COPPER = dict(
    layout=True, page="none", panel="#151515", panel_edge="#3a3631", panel_rx=18, board="#151515", grid="#2a2724",
    ink="#f1efe8", muted="#aaa59b", label="#f1efe8", outline="#f1efe8", edge="#3a3631",
    top="#c8834a", bottom="#9c6236", pad="#e0b350", icon="#e0b350", body="none",
    hole="#050505", pulse="#ffd9a8", lit="#ffc070", off="#24211e", seg_on="#ffc070", seg_off="#2b2723",
    red="#ff6b5e", blue="#6fb6ff", trio=("#ff6b5e", "#6fb6ff", "#ffd75e"),
    pieces=("#4a8be6", "#e5533f", "#3daa5c", "#f0b52b"), neg="#e6dfd2",
    heat=("#24211e", "#6e4526", "#a0642f", "#d38b4b", "#ffc58a"),
    bowls=DARK_BOWLS)
BLUEPRINT = dict(
    layout=False, page="none", panel="#14467a", panel_edge="#0d3360", panel_rx=3, board="#14467a", grid="#2a5c91",
    ink="#f4f8fc", muted="#b4cbe3", label="#ffffff", outline="#e9f1fa", edge="#e9f1fa",
    top="#e9f1fa", bottom="#e9f1fa", pad="#e9f1fa", icon="#e9f1fa", body="#1b5591",
    hole="#14467a", pulse="#ffd75e", lit_ink="#14467a", lit="#ffe9a0", off="#1b5591", seg_on="#ffffff", seg_off="#245f9c",
    red="#ff8f86", blue="#9fd0ff", trio=("#ff8f86", "#9fd0ff", "#ffe08a"),
    pieces=("#9fd0ff", "#ff8f86", "#8fe0a6", "#ffe08a"), neg=None,
    heat=("#1a4f86", "#4f86bf", "#7ea8d6", "#b5cfeb", "#eaf4ff"),
    bowls=("#ff7a7a", "#6fe08f", "#8fb4ff", "#ffb45e", "#ff8ae9"))

THEMES = {
    "kicad": {"dark": KICAD_DARK, "light": KICAD_LIGHT},
    "green": {"dark": GREEN, "light": GREEN},
    "copper": {"dark": COPPER, "light": COPPER},
    "blueprint": {"dark": BLUEPRINT, "light": BLUEPRINT},
}

# ----------------------------------------------------------------------------
# Content (from the 2026 resume)
# ----------------------------------------------------------------------------
NAME = "Shubham Soni"
ROLE = "R&D engineer at Neuroequilibrium, Jaipur"
FIELDS = "Embedded firmware, PCB design and computer vision"

STACK = [
    ("Firmware",
     [("c", "C"), ("cplusplus", "C++"), ("espressif", "ESP32"), ("espressif", "ESP-IDF"),
      (None, "FreeRTOS"), ("arduino", "Arduino"), ("raspberrypi", "Raspberry Pi")],
     "Buses and links: I²C, SPI, I²S, UART, Wi-Fi, ESP-NOW, WebSocket, OTA"),
    ("Hardware and PCB",
     [(None, "KiCad"), (None, "2-layer boards"), (None, "Gerbers"), (None, "IMU, ADC and IR sensors"),
      (None, "Current sensing"), (None, "Motor drivers"), (None, "Li-ion and BMS")],
     "From schematic to fabrication files"),
    ("Vision and software",
     [("python", "Python"), ("opencv", "OpenCV"), ("mediapipe", "MediaPipe"), ("numpy", "NumPy"),
      ("ultralytics", "YOLOv8"), ("linux", "Linux"), ("docker", "Docker"), ("git", "Git")],
     "Tests with unittest, AddressSanitizer and UBSan"),
]

TIMELINE = [
    ("2019 – 2023", "B.Tech, Mechanical Engineering", "SKIT, Jaipur"),
    ("2024 – now", "Founder", "Bhagya Tech Innovations"),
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
        buf.add_str(text.replace("\u00a0", " "))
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
# Document
# ----------------------------------------------------------------------------
class Doc:
    def __init__(self, width: float, height: float, pal: dict, label: str):
        self.w, self.h, self.label = width, height, label
        self.c = pal
        self.layout = pal["layout"]
        self.parts: list[str] = []
        self.css: list[str] = []
        self.defs: dict[str, str] = {}
        self.extra = ""
        self.stroked = False
        self.frames = 0

    def add(self, *parts: str) -> None:
        self.parts.extend(parts)

    def anim(self, stops, secs: float, count: str = "infinite") -> str:
        """Keyframes from (time in s, CSS) stops; returns the animation for a style attribute."""
        self.frames += 1
        name = f"k{self.frames}"
        body = "".join(f"{100 * min(max(t, 0), secs) / secs:.3f}%{{{css}}}" for t, css in stops)
        self.css.append(f"@keyframes {name}{{{body}}}")
        return f"animation:{name} {secs:g}s linear {count} both"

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


def bg(c: dict) -> str:
    """The colour behind the drawing: the board or sheet, else GitHub's page."""
    return c["panel"] or c["page"]


def page_only(d: Doc) -> str:
    return f'<rect width="{d.w:.0f}" height="{d.h:.0f}" fill="{d.c["page"]}"/>' if d.c["page"] != "none" else ""


PANEL_PAD = 18


def finish(d: Doc, pad: float = PANEL_PAD) -> Doc:
    """Put the drawing on GitHub's page colour, or on its own board or sheet with a margin."""
    c = d.c
    if c["panel"]:
        d.parts = [f'<g transform="translate({pad} {pad})">{"".join(d.parts)}</g>']
        d.w, d.h = d.w + 2 * pad, d.h + 2 * pad
        d.parts.insert(0, f'<rect x=".75" y=".75" width="{d.w - 1.5:.1f}" height="{d.h - 1.5:.1f}" '
                          f'rx="{c["panel_rx"]}" fill="{c["panel"]}" stroke="{c["panel_edge"]}" stroke-width="1.5"/>')
    d.parts.insert(0, page_only(d))
    return d


# ----------------------------------------------------------------------------
# Drawing parts that know the two drawing conventions
# ----------------------------------------------------------------------------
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


# ----------------------------------------------------------------------------
# Banner: a camera, an ESP32-S3 and six chained LEDs, with one signal run
# ----------------------------------------------------------------------------
def banner(pal: dict) -> Doc:
    W, H = 840, 300
    d = Doc(W, H, pal, f"{NAME}, {ROLE}. {FIELDS}. The drawing shows a camera connected to an "
                       "ESP32-S3 module that drives a chain of six LEDs.")
    c, lay = d.c, d.layout
    d.add(page_only(d))
    d.extra += (f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">'
                f'<circle cx="12" cy="12" r="1" fill="{c["grid"]}"/></pattern>')
    if lay:
        d.add(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="{c["board"]}" '
              f'stroke="{c["edge"]}" stroke-width="1.5"/>',
              f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="url(#grid)"/>')
        for hx, hy in [(28, 28), (W - 28, 28), (28, H - 28), (W - 28, H - 28)]:
            d.add(f'<circle cx="{hx}" cy="{hy}" r="9" fill="{c["hole"]}" stroke="{c["pad"]}" stroke-width="3.5"/>')
    else:
        if c["panel"]:
            d.add(f'<rect width="{W}" height="{H}" rx="{c["panel_rx"]}" fill="{c["panel"]}"/>')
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
            def diode(ink):
                return (f'<path d="M{lx - 5} {y - 5} V{y + 5} L{lx + 4} {y} Z M{lx + 4} {y - 5} V{y + 5}" '
                        f'fill="none" stroke="{ink}" stroke-width="1.2" stroke-linejoin="round"/>')
            d.add(diode(c["outline"]), f'<g {anim}><rect x="{lx - 10.2}" y="{y - 10.2}" width="20.4" height="20.4" '
                                       f'rx="1.5" fill="{c["lit"]}"/>{diode(c["lit_ink"])}</g>')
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
# Stack: three groups side by side, one item per row
# ----------------------------------------------------------------------------
def marker(d: Doc, x: float, y: float) -> str:
    """A small pad for an item that has no logo."""
    return f'<rect x="{x - 4}" y="{y - 4}" width="8" height="8" rx="{1.5 if d.layout else 0}" fill="{d.c["pad"]}"/>'


def items_list(d: Doc, items, x: float, y: float, size: float = 15, row: float = 30):
    c, out = d.c, []
    for i, (slug, label) in enumerate(items):
        mid = y + i * row + row / 2
        if slug:
            out.append(d.icon(slug, x, mid - 8.5, 17, c["icon"]))
        else:
            out.append(marker(d, x + 8.5, mid))
        out.append(d.text(MEDIUM, label, x + 28, mid + size * 0.34, size, c["ink"]))
    return "".join(out), y + len(items) * row


def group_box(d: Doc, x: float, y: float, w: float, h: float, title: str) -> str:
    c = d.c
    cap = 10
    tw = STROKE.width(title, cap)
    if d.layout:
        box = (f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="none" stroke="{c["outline"]}" '
               f'stroke-opacity=".55" stroke-width="1.3"/>')
    else:
        box = (f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h:.1f}" fill="none" stroke="{c["outline"]}" '
               f'stroke-width="1.3" stroke-dasharray="7 4"/>')
    gap = f'<rect x="{x + 12}" y="{y - 8}" width="{tw + 14:.1f}" height="16" fill="{bg(c)}"/>'
    return box + gap + d.stroke(title, x + 19, y + cap / 2, cap, c["label"], weight=1.45)


COLS, GUTTER, INSET = 3, 24, 20  # the column grid that the stack and the activity panel share


def column_x(i: int, width: float = 840) -> float:
    return i * ((width - GUTTER * (COLS - 1)) / COLS + GUTTER)


def stack(pal: dict) -> Doc:
    W, row = 840, 30
    gw = (W - GUTTER * (COLS - 1)) / COLS
    d = Doc(W, 0, pal, "Tech stack. " + " ".join(
        f"{t}: {', '.join(lbl for _, lbl in items)}. {cap}." for t, items, cap in STACK))
    c = d.c
    lists = [items_list(d, items, INSET, 24, row=row) for _, items, _ in STACK]
    cap_y = max(bottom for _, bottom in lists) + 22
    captions = [wrap(BODY, cap, 13.5, gw - 2 * INSET) for _, _, cap in STACK]
    h = cap_y + 19 * (max(len(lines) for lines in captions) - 1) + 20
    y = 10
    for i, ((title, _, _), (body, _), lines) in enumerate(zip(STACK, lists, captions)):
        x = column_x(i, W) + 0.75
        cap_svg = "".join(d.text(BODY, ln, INSET, cap_y + 19 * k, 13.5, c["muted"]) for k, ln in enumerate(lines))
        d.add(group_box(d, x, y, gw - 1.5, h, title), f'<g transform="translate({x:.1f} {y})">{body}{cap_svg}</g>')
    d.h = y + h + 2
    return finish(d)


# ----------------------------------------------------------------------------
# Timeline: one trace with a via at each change (or a wire with junctions)
# ----------------------------------------------------------------------------
def timeline(pal: dict) -> Doc:
    W, H, y0, margin = 840, 150, 60, 24
    n = len(TIMELINE)
    xs = [W * (2 * i + 1) / (2 * n) for i in range(n)]
    # A wide label at either end moves its node inward, so that the label stays inside the margin.
    half = [max(SEMI.width(what, 17), BODY.width(where, 14.5), STROKE.width(when, 10)) / 2
            for when, what, where in TIMELINE]
    xs[0] = max(xs[0], margin + half[0])
    xs[-1] = min(xs[-1], W - margin - half[-1])
    xs = [xs[0] + (xs[-1] - xs[0]) * i / (n - 1) for i in range(n)] if n > 2 else xs
    d = Doc(W, H, pal, "Timeline. " + " ".join(f"{a}: {b}, {p}." for a, b, p in TIMELINE))
    c = d.c
    stops = [margin] + xs + [W - margin]
    for i, (a, b) in enumerate(zip(stops, stops[1:])):
        future = i == len(stops) - 2
        layer = ("bottom", "top")[i % 2] if d.layout else "top"
        d.add(link(d, [(a, y0), (b, y0)], layer, dash="2 8" if future else ""))
    if d.layout:
        d.add(f'<circle cx="{margin}" cy="{y0}" r="5" fill="{c["pad"]}"/>')
    for i, (when, what, where) in enumerate(TIMELINE):
        x = xs[i]
        if when.endswith("now") and d.layout:
            d.add(f'<circle cx="{x}" cy="{y0}" r="16" fill="none" stroke="{c["pad"]}" stroke-opacity=".35" stroke-width="1.5"/>')
        d.add(node(d, x, y0, 9 if d.layout else 7))
        d.add(d.stroke(when, x, y0 - 24, 10, c["label"], "middle", weight=1.45))
        d.add(d.text(SEMI, what, x, y0 + 46, 17, c["ink"], "middle"))
        d.add(d.text(BODY, where, x, y0 + 70, 14.5, c["muted"], "middle"))
    return finish(d)


# ----------------------------------------------------------------------------
# Activity: three seven-segment displays and a 53 x 7 LED matrix
# ----------------------------------------------------------------------------
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "4": "bcfg", "5": "acdfg",
            "6": "acdefg", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def segment_shapes(x: float, y: float, w: float = 19, h: float = 34, t: float = 5, gap: float = 1.2):
    """The seven segments of one digit, as polygons that lean right like a real display."""
    def pt(px, py):
        return x + px + (h - py) * 0.12, y + py

    def across(x1, x2, yc):
        x1, x2 = x1 + gap, x2 - gap
        return [pt(x1, yc), pt(x1 + t / 2, yc - t / 2), pt(x2 - t / 2, yc - t / 2), pt(x2, yc),
                pt(x2 - t / 2, yc + t / 2), pt(x1 + t / 2, yc + t / 2)]

    def down(xc, y1, y2):
        y1, y2 = y1 + gap, y2 - gap
        return [pt(xc, y1), pt(xc + t / 2, y1 + t / 2), pt(xc + t / 2, y2 - t / 2), pt(xc, y2),
                pt(xc - t / 2, y2 - t / 2), pt(xc - t / 2, y1 + t / 2)]

    m = h / 2
    return {"a": across(0, w, 0), "b": down(w, 0, m), "c": down(w, m, h), "d": across(0, w, h),
            "e": down(0, m, h), "f": down(0, 0, m), "g": across(0, w, m)}


def seven_segment(d: Doc, value: str, x: float, y: float) -> str:
    """A display that shows 8 on every digit at power-on, then the value."""
    c, pitch, out = d.c, 27, []
    hw, hh = len(value) * pitch - 8 + 26, 52
    if d.layout:
        out.append(f'<rect x="{x}" y="{y}" width="{hw}" height="{hh}" rx="3" fill="{c["hole"]}" '
                   f'stroke="{c["outline"]}" stroke-opacity=".55" stroke-width="1.2"/>')
    else:
        out.append(f'<rect x="{x}" y="{y}" width="{hw}" height="{hh}" rx="1" fill="{c["body"]}" '
                   f'stroke="{c["outline"]}" stroke-width="1.4"/>')
    for k, ch in enumerate(value):
        for name, pts in segment_shapes(x + 11 + k * pitch, y + 9).items():
            shape = poly(pts) + "Z"
            if name in SEGMENTS[ch]:
                glow = (f' stroke="{c["seg_on"]}" stroke-opacity=".3" stroke-width="2.5" stroke-linejoin="round"'
                        if d.layout else "")
                out.append(f'<path d="{shape}" fill="{c["seg_on"]}"{glow}/>')
            else:
                out.append(f'<path class="t" d="{shape}" fill="{c["seg_off"]}"/>')
    return "".join(out)


def counter(d: Doc, x: float, y: float, steps, secs: float) -> str:
    """A one-digit display that shows each (time, digit) step in turn. The first digit is the still frame."""
    c = d.c
    if d.layout:
        out = [f'<rect x="{x}" y="{y}" width="45" height="52" rx="3" fill="{c["hole"]}" stroke="{c["outline"]}" '
               f'stroke-opacity=".55" stroke-width="1.2"/>']
    else:
        out = [f'<rect x="{x}" y="{y}" width="45" height="52" rx="1" fill="{c["body"]}" stroke="{c["outline"]}" '
               f'stroke-width="1.4"/>']
    for name, pts in segment_shapes(x + 11, y + 9).items():
        colour = [c["seg_on"] if name in SEGMENTS[digit] else c["seg_off"] for _, digit in steps]
        stops = [(0, f"fill:{colour[0]};stroke:{colour[0]}")]
        for (t, _), before, after in zip(steps[1:], colour, colour[1:]):
            if before != after:
                stops += [(t, f"fill:{before};stroke:{before}"), (t + 0.03, f"fill:{after};stroke:{after}")]
        stops.append((secs, f"fill:{colour[-1]};stroke:{colour[-1]}"))
        glow = 'stroke-opacity=".3" stroke-width="2.5" stroke-linejoin="round"' if d.layout else 'stroke-width="0"'
        out.append(f'<path d="{poly(pts)}Z" fill="{colour[0]}" stroke="{colour[0]}" {glow} '
                   f'style="{d.anim(stops, secs)}"/>')
    return "".join(out)


def contributions(user: str, saved: pathlib.Path | None = None) -> list[tuple[str, int, int]]:
    """(date, level 0-4, count) for each day of the last year, from the public contributions page."""
    if saved:
        page = saved.read_text(encoding="utf-8")
    else:
        req = urllib.request.Request(CONTRIB_URL.format(user), headers={"User-Agent": "profile-assets"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            page = resp.read().decode("utf-8")
    days = {}
    for m in re.finditer(r'<td\b[^>]*\bContributionCalendar-day\b[^>]*>', page):
        tag = m.group(0)
        date, level, ident = (re.search(p, tag) for p in
                              (r'data-date="([\d-]+)"', r'data-level="(\d)"', r'\bid="([^"]+)"'))
        if date and level and ident:
            days[ident.group(1)] = [date.group(1), int(level.group(1)), 0]
    for m in re.finditer(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        count = re.match(r"\s*([\d,]+) contributions?\b", m.group(2))
        if m.group(1) in days and count:
            days[m.group(1)][2] = int(count.group(1).replace(",", ""))
    cal = sorted(tuple(v) for v in days.values())
    if len(cal) < 300:
        raise SystemExit(f"Found {len(cal)} days on the contributions page: GitHub may have changed it.")
    if not any(n for *_, n in cal) and any(level for _, level, _ in cal):
        raise SystemExit("Found the days but not their counts: GitHub may have changed the page.")
    return cal


def activity(pal: dict, cal: list, user: str) -> Doc:
    W = 840
    total = sum(n for *_, n in cal)
    active = sum(1 for *_, n in cal if n)
    longest = run = 0
    for *_, n in cal:
        run = run + 1 if n else 0
        longest = max(longest, run)
    last = dt.date.fromisoformat(cal[-1][0])
    updated = f"{last.day} {last:%b %Y}"
    d = Doc(W, 0, pal, f"GitHub contributions by {user} in the last year: {total:,} contributions on {active} "
                       f"days. The longest streak is {longest} days. Updated {updated}.")
    c = d.c

    # Three displays on the stack's column grid.
    top = 36
    for i, (value, text) in enumerate(((total, "contributions"), (active, "days with contributions"),
                                       (longest, "days in the longest streak"))):
        x = column_x(i, W) + INSET
        d.add(seven_segment(d, str(value), x, top), d.text(BODY, text, x, top + 74, 13.5, c["muted"]))
    d.css.append(f"@keyframes test{{0%,80%{{fill:{c['seg_on']}}}81%,100%{{fill:{c['seg_off']}}}}}"
                 ".t{animation:test .8s linear both}")

    # The LED matrix: one column per week, Sunday at the top.
    start = dt.date.fromisoformat(cal[0][0])
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    cells = []
    for date, level, _ in cal:
        day = dt.date.fromisoformat(date)
        cells.append(((day - start).days // 7, (day.weekday() + 1) % 7, level))
    ncol = max(k for k, _, _ in cells) + 1
    x0, x1, y0 = 56, W - INSET, top + 128
    pitch = (x1 - x0) / ncol
    size = pitch - 3.5
    labels = [(k, day) for k in range(ncol)
              for day in [start + dt.timedelta(days=7 * k + j) for j in range(7)] if day.day == 1]
    if not labels or labels[0][0] >= 3:
        labels.insert(0, (0, start + dt.timedelta(days=6)))
    for k, day in labels:
        d.add(d.stroke(f"{day:%b}", x0 + k * pitch, y0 - 10, 8, c["label"], weight=1.25))
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        d.add(d.stroke(name, INSET, y0 + r * pitch + size / 2 + 4, 8, c["muted"], weight=1.2))
    rx = 2.5 if d.layout else 1
    rim = "" if d.layout or c["panel"] else f' stroke="{c["grid"]}" stroke-width=".8"'
    unlit, lit = [], collections.defaultdict(list)
    for k, r, level in cells:
        x, y = x0 + k * pitch, y0 + r * pitch
        unlit.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{rx}" '
                     f'fill="{c["heat"][0]}"{rim}/>')
        if level:
            color = c["heat"][level]
            halo = (f'<rect x="{x - 2.5:.1f}" y="{y - 2.5:.1f}" width="{size + 5:.1f}" height="{size + 5:.1f}" '
                    f'rx="{rx + 2}" fill="{color}" fill-opacity=".28"/>' if level == 4 and d.layout else "")
            lit[k].append(halo + f'<rect x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" '
                                 f'rx="{rx}" fill="{color}"/>')
    d.add("".join(unlit))
    for k in sorted(lit):
        d.add(f'<g style="animation:on .3s ease-out {0.5 + 1.6 * k / ncol:.2f}s both">{"".join(lit[k])}</g>')
    d.css.append("@keyframes on{from{opacity:0}to{opacity:1}}")

    # Legend and date.
    ly = y0 + 7 * pitch + 20
    d.add(note(d, f"Updated {updated}", INSET, ly + 4))
    d.add(note(d, "More", x1, ly + 4, "end"))
    xs = x1 - BODY.width("More", 12.5) - 8 - 5 * pitch + 3.5
    for i in range(5):
        d.add(f'<rect x="{xs + i * pitch:.1f}" y="{ly - size / 2 - 1:.1f}" width="{size:.1f}" height="{size:.1f}" '
              f'rx="{rx}" fill="{c["heat"][i]}"{rim if i == 0 else ""}/>')
    d.add(note(d, "Less", xs - 8, ly + 4, "end"))
    d.h = ly + 26
    d.add(group_box(d, 0.75, 10, W - 1.5, d.h - 12, "Contributions in the last year"))
    return finish(d)


# ----------------------------------------------------------------------------
# Project animations (no titles: the README holds the text)
# ----------------------------------------------------------------------------
def person(d: Doc, x: float, foot: float, h: float = 50) -> str:
    c = d.c
    head = foot - h + 7
    return (f'<circle cx="{x}" cy="{head}" r="6.5" fill="none" stroke="{c["muted"]}" stroke-width="1.6"/>'
            f'<path d="M{x - 10} {foot} V{head + 21} Q{x - 10} {head + 11} {x} {head + 11} '
            f'Q{x + 10} {head + 11} {x + 10} {head + 21} V{foot}" fill="none" stroke="{c["muted"]}" '
            f'stroke-width="1.6" stroke-linejoin="round"/>')


def camera(d: Doc, x: float, y: float, w: float = 40, h: float = 26) -> str:
    c = d.c
    return (part(d, x, y, w, h, 4)
            + f'<circle cx="{x + w / 2}" cy="{y + h / 2}" r="{h * 0.3:.1f}" fill="{c["hole"] if d.layout else c["body"]}" '
              f'stroke="{c["pad"]}" stroke-width="{2.2 if d.layout else 1.4}"/>')


def tile(d: Doc, x: float, y: float, w: float, h: float, rx: float = 4) -> str:
    """A box of the photo wall that shows the background colour: lit white (layout view) or an outline
    (schematic view)."""
    c = d.c
    fill = c["neg"] if d.layout else "none"
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{c["outline"]}" '
            f'stroke-opacity="{.45 if d.layout else .8}" stroke-width="1.2"/>')


# The real photo wall: 24 boxes as (column, row), with row 0 at the bottom, in rows of 7, 6, 5, 5 and 1.
WALL_ROWS = ((0, 1, 2, 3, 4, 5, 6), (0, 1, 2, 3, 4, 5), (0, 1, 2, 4, 5), (0, 1, 2, 4, 5), (0,))
WALL_CELLS = [(col, row) for row, cols in enumerate(WALL_ROWS) for col in cols]
# One of the 60 ways to fill that wall with six four-box pieces, in a drop order that the controller can
# choose: of the pieces that can land, the lowest goes first. Pieces that touch have different colours.
# The colour is an index into pieces: blue, red, green and yellow, the four piece colours of the wall.
PIECES = [
    (((2, 0), (3, 0), (4, 0), (3, 1)), 3),
    (((0, 0), (1, 0), (1, 1), (2, 1)), 0),
    (((5, 0), (6, 0), (5, 1), (5, 2)), 1),
    (((0, 1), (0, 2), (0, 3), (0, 4)), 2),
    (((4, 1), (4, 2), (4, 3), (5, 3)), 0),
    (((1, 2), (2, 2), (1, 3), (2, 3)), 3),
]


def photo_wall(pal: dict) -> Doc:
    """People step into the floor zone one by one. For each person, a piece of four boxes falls into the wall
    one row at a time, as the controller draws it: a falling piece shows only in the boxes that it passes."""
    W, H, T = 840, 252, 11.0
    d = Doc(W, H, pal, "Animation of the LED photo wall: a camera counts the people who step into the floor "
                       "zone, and a display shows the count. The wall has 24 boxes in rows of 7, 6, 5, 5 and 1 "
                       "from the bottom. For each person, a piece of four boxes falls into the wall row by row "
                       "and flashes when it lands. Six pieces fill the wall.")
    c = d.c
    bw, bh, gap = 52, 36, 6
    rows = len(WALL_ROWS)
    ww, wh = 7 * bw + 6 * gap, rows * bh + (rows - 1) * gap
    wx, wy = W - 40 - ww, 12
    spot = lambda col, row: (wx + col * (bw + gap), wy + (rows - 1 - row) * (bh + gap))
    floor, px0, pdx = wy + wh, 64, 46
    ground = f'stroke="{c["muted"]}" stroke-width="1.4" stroke-linecap="round"'
    d.add(f'<path d="M40 {floor + 4} H{px0 + 5 * pdx + 24}" {ground}/>',
          f'<path d="M{wx - 10} {floor + 4} H{wx + ww + 10}" {ground}/>',
          note(d, "people in the zone", px0 + 2.5 * pdx, floor + 26, "middle"))
    # The camera counts the people, the display shows the count, and each new count goes to the wall.
    cy, dash = spot(0, 3)[1] + bh / 2, 16
    arrivals = [2.1 + 1.2 * i for i in range(6)]
    d.add(link(d, [(80, cy), (96, cy)], "top"), camera(d, 40, cy - 13),
          counter(d, 96, cy - 26, [(0, "6"), (0.8, "0")] + [(a, str(i + 1)) for i, a in enumerate(arrivals)], T),
          note(d, "people counted", 40, cy + 50))
    wire = [(141, cy), (wx - 6, cy)]
    d.add(link(d, wire, "top"))
    if d.layout:
        d.add(f'<rect x="{wx - 10}" y="{cy - 3}" width="8" height="6" rx="1" fill="{c["pad"]}"/>')
    span = length(wire)
    stops = [(0, f"stroke-dashoffset:{dash}")]
    for a in arrivals:
        stops += [(a - 0.05, f"stroke-dashoffset:{dash}"), (a + 0.2, f"stroke-dashoffset:{-span:.1f}"),
                  (a + 0.21, f"stroke-dashoffset:{dash}")]
    stops.append((T, f"stroke-dashoffset:{dash}"))
    d.add(f'<path d="{poly(wire)}" fill="none" stroke="{c["pulse"]}" stroke-width="{3.2 if d.layout else 2.6}" '
          f'stroke-linecap="round" stroke-dasharray="{dash} {span + 2 * dash:.1f}" stroke-dashoffset="{dash}" '
          f'style="{d.anim(stops, T)}"/>')
    box = lambda x, y, grow=0, rx=4: (f'<rect x="{x - grow:.1f}" y="{y - grow:.1f}" width="{bw + 2 * grow}" '
                                      f'height="{bh + 2 * grow}" rx="{rx}"/>')
    d.extra += f'<clipPath id="wall">{"".join(box(*spot(*cell)) for cell in WALL_CELLS)}</clipPath>'
    # Each piece starts one row above the wall and falls one row every 0.15 s (the controller's default
    # step). It flashes when it lands. At the start of the loop the people leave and the pieces fade out.
    step, fade = 0.15, [(1.1, "ease-in-out"), (1.7, "")]
    halos, blocks, people = [], [], []
    for i, ((cells, tint), a) in enumerate(zip(PIECES, arrivals)):
        colour = c["pieces"][tint]
        rise = rows - min(r for _, r in cells)
        spawn = a + 0.3
        land = spawn + rise * step
        up = f"translate(0px,{-rise * (bh + gap)}px)"
        rects = "".join(box(*spot(*cell)) for cell in cells)
        fall = d.anim([
            (0, "transform:translate(0px,0px);opacity:1"),
            (fade[0][0], f"transform:translate(0px,0px);opacity:1;animation-timing-function:{fade[0][1]}"),
            (fade[1][0], "transform:translate(0px,0px);opacity:0"),
            (fade[1][0] + 0.02, f"transform:{up};opacity:0"),
            (fade[1][0] + 0.04, f"transform:{up};opacity:1"),
            (spawn, f"transform:{up};opacity:1;animation-timing-function:steps({rise},end)"),
            (land, "transform:translate(0px,0px);opacity:1"),
            (T, "transform:translate(0px,0px);opacity:1"),
        ], T)
        flash = d.anim([(0, "opacity:0"), (land, "opacity:0"), (land + 0.01, "opacity:.55"),
                        (land + 0.2, "opacity:0"), (T, "opacity:0")], T)
        blocks.append(f'<g style="{fall}"><g fill="{colour}" stroke="{c["outline"]}" '
                      f'stroke-opacity="{.6 if d.layout else 1}" stroke-width="1.2">{rects}</g>'
                      f'<g fill="#fff" opacity="0" style="{flash}">{rects}</g></g>')
        if d.layout:
            glow = d.anim([(0, "opacity:1"), (fade[0][0], f"opacity:1;animation-timing-function:{fade[0][1]}"),
                           (fade[1][0], "opacity:0"), (land, "opacity:0"), (land + 0.01, "opacity:1"),
                           (T, "opacity:1")], T)
            halo = "".join(box(*spot(*cell), grow=5, rx=8) for cell in cells)
            halos.append(f'<g style="{glow}"><g fill="{colour}" opacity=".3">{halo}</g></g>')
        show = d.anim([(0, "opacity:1"), (0.6, "opacity:1"), (1.0, "opacity:0"), (a, "opacity:0"),
                       (a + 0.25, "opacity:1"), (T, "opacity:1")], T)
        people.append(f'<g style="{show}">{person(d, px0 + i * pdx, floor)}</g>')
    # The glow sits under the boxes, so that it shows in the gaps around a lit piece.
    d.add(*halos, *(tile(d, *spot(*cell), bw, bh) for cell in WALL_CELLS),
          f'<g clip-path="url(#wall)">{"".join(blocks)}</g>', *people)
    return finish(d)


def cube(d: Doc, x: float, y: float, s: float) -> tuple[str, str]:
    """A glowing cube in oblique view, as (glow, body). The enclosing group gives the colour."""
    c = d.c
    dx, dy = 12, 10
    top = poly([(x + 3, y), (x + 3 + dx, y - dy), (x + s + dx - 3, y - dy), (x + s - 3, y)]) + "Z"
    side = poly([(x + s, y + 3), (x + s + dx, y - dy + 3), (x + s + dx, y + s - dy - 3), (x + s, y + s - 3)]) + "Z"
    line = f'stroke="{c["outline"]}" stroke-opacity="{.75 if d.layout else 1}" stroke-width="1.3" stroke-linejoin="round"'
    glow = (f'<rect x="{x - 7}" y="{y - 7}" width="{s + 14}" height="{s + 14}" rx="14" fill-opacity=".2"/>'
            if d.layout else "")
    body = (f'<path d="{side}" {line}/><path d="{side}" fill="#000" fill-opacity=".28"/>'
            f'<path d="{top}" {line}/><path d="{top}" fill="#fff" fill-opacity=".3"/>'
            f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="6" {line}/>')
    return glow, body


def color_connect(pal: dict) -> Doc:
    """Cube A moves away, comes back and touches cube B, and B takes A's colour 0.5 s after the touch."""
    W, H, T = 320, 210, 4.0
    d = Doc(W, H, pal, "Animation of the Color Connect cubes: a red cube slides over and touches a blue cube, "
                       "and right after the touch the blue cube turns red. A third cube waits beside them.")
    c = d.c
    red, blue, green = c["trio"]
    s, y = 56, 104
    ax, bx, cx, back = 58, 114, 226, 30
    touch, done = 1.75, 2.25
    dark = d.layout or c["panel"]
    shadow = lambda x: (f'<ellipse cx="{x + s / 2 + 6}" cy="{y + s + 10}" rx="{s / 2 + 6}" ry="5" '
                        f'fill="{"#000" if dark else c["muted"]}" fill-opacity="{.3 if dark else .18}"/>')
    move = d.anim([(0, "transform:translate(0px,0px)"),
                   (0.5, "transform:translate(0px,0px);animation-timing-function:ease-in-out"),
                   (0.9, f"transform:translate({-back}px,0px)"),
                   (1.3, f"transform:translate({-back}px,0px);animation-timing-function:ease-in"),
                   (touch, "transform:translate(0px,0px)"), (T, "transform:translate(0px,0px)")], T)
    trails = d.anim([(0, "opacity:0"), (1.3, "opacity:0"), (1.36, "opacity:1"), (touch - 0.04, "opacity:1"),
                     (touch + 0.04, "opacity:0"), (T, "opacity:0")], T)
    lines = "".join(f'<path d="M{ax - 20 + 4 * (k % 2)} {y + 16 + 14 * k} H{ax - 7}" stroke="{c["muted"]}" '
                    f'stroke-width="1.6" stroke-linecap="round"/>' for k in range(3))
    # B goes back to blue when A leaves, and turns red 0.5 s after A touches it again.
    turn = d.anim([(0, f"fill:{red}"), (0.6, f"fill:{red}"), (0.62, f"fill:{blue}"), (done - 0.02, f"fill:{blue}"),
                   (done, f"fill:{red}"), (T, f"fill:{red}")], T)
    pop = d.anim([(0, "transform:scale(1)"), (done, "transform:scale(1)"), (done + 0.1, "transform:scale(1.07)"),
                  (done + 0.26, "transform:scale(1)"), (T, "transform:scale(1)")], T)
    d.css.append(".pop,.flash{transform-box:fill-box;transform-origin:center}")
    (glow_a, body_a), (glow_b, body_b), (glow_c, body_c) = (cube(d, x, y, s) for x in (ax, bx, cx))
    # B is nearer than A in this view, so B is drawn last and hides A's side face when they touch.
    d.add(shadow(bx), shadow(cx), f'<g style="{move}">{shadow(ax)}<g style="{trails}">{lines}</g></g>',
          f'<g fill="{green}">{glow_c}{body_c}</g>', f'<g fill="{red}" style="{move}">{glow_a}</g>',
          f'<g fill="{red}" style="{turn}">{glow_b}</g>', f'<g fill="{red}" style="{move}">{body_a}</g>',
          f'<g class="pop" style="{pop}"><g fill="{red}" style="{turn}">{body_b}</g></g>')
    # A ring opens from the point of contact during the 0.5 s.
    flash = d.anim([(0, "opacity:0;transform:scale(.4)"), (touch, "opacity:0;transform:scale(.4)"),
                    (touch + 0.02, "opacity:.95;transform:scale(.4)"), (done, "opacity:0;transform:scale(1.7)"),
                    (T, "opacity:0;transform:scale(1.7)")], T)
    d.add(f'<circle class="flash" cx="{bx}" cy="{y + s / 2}" r="12" fill="none" stroke="{c["pulse"]}" '
          f'stroke-width="2.5" opacity="0" style="{flash}"/>')
    return finish(d)


def visitor(d: Doc, x: float, foot: float, fill: str) -> str:
    """A visitor seen from the front, in a shirt of the given fill."""
    c = d.c
    line = f'stroke="{c["muted"]}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"'
    shirt = (f"M{x - 8} {foot - 88} L{x - 20} {foot - 85} L{x - 29} {foot - 66} L{x - 22} {foot - 63} "
             f"L{x - 19} {foot - 72} V{foot - 44} H{x + 19} V{foot - 72} L{x + 22} {foot - 63} L{x + 29} {foot - 66} "
             f"L{x + 20} {foot - 85} L{x + 8} {foot - 88} Q{x} {foot - 82} {x - 8} {foot - 88}Z")
    legs = (f"M{x - 18} {foot - 44} L{x - 16} {foot} H{x - 3} L{x} {foot - 30} L{x + 3} {foot} H{x + 16} "
            f"L{x + 18} {foot - 44}")
    arms = f"M{x - 25.5} {foot - 64.5} L{x - 26} {foot - 42} M{x + 25.5} {foot - 64.5} L{x + 26} {foot - 42}"
    return (f'<circle cx="{x}" cy="{foot - 100}" r="9.5" fill="none" {line}/>'
            f'<path d="{legs}" fill="none" {line}/><path d="{arms}" fill="none" {line}/>'
            f'<path d="{shirt}" fill="{fill}" {line}/>')


# The colour detector's gateway, as built: 25 light boxes. Two pillars of 4 boxes carry a lintel of 3, which
# rests on the inner halves of the pillar tops, and steps of 3, 2, 1 and 1 boxes run out from each pillar.
# A strip runs through each side from the outer ground box (box 1): along the steps, up the pillar and over
# the lintel, 13 boxes on the left and 12 on the right. A new colour opens like a curtain from the middle
# chip of each strip, in box 7, out to both ends.
GATE_STEPS = (1, 1, 2, 3)                  # the steps' heights, from the outer end to the pillar
GATE_PILLAR = 4
GATE_COLUMNS = 2 * len(GATE_STEPS) + 4     # steps, a pillar, the opening of 2 boxes, a pillar, steps
GATE_LINTEL = ((4.5, 5.5), (6.5,))         # the lintel's columns: two on the left strip, one on the right


def gate_boxes():
    """The gateway's boxes as (column, row, boxes from the curtain's start), with row 0 on the ground. The
    strip goes up and down the columns in turn, so box 7 is the ground box beside the pillar."""
    boxes = []
    for side, lintel in zip((-1, 1), GATE_LINTEL):
        strip = []
        for k, h in enumerate(GATE_STEPS + (GATE_PILLAR,)):
            x = k if side < 0 else GATE_COLUMNS - 1 - k
            strip += [(x, r) for r in (range(h) if k % 2 == 0 else range(h - 1, -1, -1))]
        strip += [(x, GATE_PILLAR) for x in lintel]
        start = sum(GATE_STEPS) - 1
        boxes += [(x, r, abs(i - start)) for i, (x, r) in enumerate(strip)]
    return boxes


def colour_detector(pal: dict) -> Doc:
    """Three visitors in turn walk up to the gateway. The camera on the left pillar reads the main colour of
    each shirt, the gateway takes that colour and the visitor walks through. Each colour stays until the next
    visitor's colour is found."""
    W, H, T = 840, 252, 11.4
    red, blue, third = pal["trio"]
    r, g, b = (int(third[i:i + 2], 16) / 255 for i in (1, 3, 5))
    third_name = "green" if 75 < 360 * colorsys.rgb_to_hls(r, g, b)[0] < 170 else "yellow"
    d = Doc(W, H, pal, "Animation of the clothing colour detector: a gateway of 25 light boxes, with two pillars "
                       "of 4 boxes, a lintel of 3 boxes on top and steps of 3, 2, 1 and 1 boxes on each side. "
                       f"Three visitors walk up to it in turn, in a red plaid shirt, a blue shirt and a {third_name} "
                       "striped shirt. A camera on the left pillar reads the main colour of each shirt, and the "
                       "gateway changes to that colour: the new colour starts at the foot of each pillar and "
                       "spreads up over the lintel and out along the steps. Then the visitor walks through the "
                       "gateway.")
    c = d.c
    colours = [red, blue, third]
    floor, p, gap = 238, 44, 4
    s = p - gap
    x0 = (W - GATE_COLUMNS * p) // 2
    spot = lambda col, row: (x0 + col * p + gap / 2, floor - (row + 1) * p + gap / 2)
    d.add(f'<path d="M{x0 - 30} {floor} H{x0 + GATE_COLUMNS * p + 30}" stroke="{c["muted"]}" stroke-width="1.4" '
          f'stroke-linecap="round"/>')
    # A visit: the visitor steps into the opening, the camera scans the shirt, the corner marks take its main
    # colour, the gateway changes, and the visitor walks on through the gateway.
    starts = [3.8 * i for i in range(3)]
    scan = [(t + 0.95, t + 1.65) for t in starts]
    curtain = [t + 1.75 for t in starts]
    walk = [t + 2.9 for t in starts]
    # Each box changes to the new colour in 0.15 s when the curtain reaches it, 0.2 s a box from box 7.
    boxes = gate_boxes()
    fills = {}
    for far in sorted({f for _, _, f in boxes}):
        stops, last = [(0, f"fill:{colours[2]}")], colours[2]
        for start, col in zip(curtain, colours):
            t = start + 0.2 * far
            stops += [(t, f"fill:{last}"), (t + 0.15, f"fill:{col}")]
            last = col
        fills[far] = d.anim(stops + [(T, f"fill:{last}")], T)
    placed = [(*spot(col, row), far) for col, row, far in boxes]
    if d.layout:      # the glow sits under the boxes, so that it shows in the gaps
        d.add(*(f'<rect x="{x - 4:.1f}" y="{y - 4:.1f}" width="{s + 8}" height="{s + 8}" rx="8" '
                f'fill="{colours[2]}" opacity=".3" style="{fills[far]}"/>' for x, y, far in placed))
    d.add(*(f'<rect x="{x:.1f}" y="{y:.1f}" width="{s}" height="{s}" rx="4" fill="{colours[2]}" '
            f'stroke="{c["outline"]}" stroke-opacity="{.6 if d.layout else 1}" stroke-width="1.2" '
            f'style="{fills[far]}"/>' for x, y, far in placed))
    # The camera sits on the outer half of the left pillar's top, beside the lintel.
    px, top = spot(len(GATE_STEPS), GATE_PILLAR - 1)
    lens = (px + 10, top - 5.5)
    d.add(part(d, px + 1, top - 11, 18, 11, 2),
          f'<circle cx="{lens[0]}" cy="{lens[1]}" r="3" fill="{c["hole"] if d.layout else c["body"]}" '
          f'stroke="{c["pad"]}" stroke-width="1.4"/>')
    # The visitor stands in the opening, drawn 1.1 times the usual size: a person is about 0.7 times as tall
    # as a pillar of 4 boxes.
    vx, k = W // 2, 1.1
    box_l, box_t, box_r, box_b = vx - 37, floor - 103, vx + 37, floor - 42
    d.extra += (f'<pattern id="plaid" width="14" height="14" patternUnits="userSpaceOnUse">'
                f'<rect width="14" height="14" fill="{red}"/>'
                f'<rect y="4" width="14" height="2.5" fill="{blue}" fill-opacity=".85"/>'
                f'<rect x="4" width="2.5" height="14" fill="{blue}" fill-opacity=".85"/>'
                f'<rect y="10.5" width="14" height="1.3" fill="#fff" fill-opacity=".45"/></pattern>'
                f'<pattern id="stripes" width="10" height="10" patternUnits="userSpaceOnUse">'
                f'<rect width="10" height="10" fill="{third}"/><rect width="3.5" height="10" fill="#fff" '
                f'fill-opacity=".32"/></pattern>')
    # To walk through, the visitor shrinks to 0.8 about the feet and moves 10 px up, as if farther away.
    at = lambda dx, dy, q: f"transform:translate({dx:.1f}px,{dy:.1f}px) scale({q})"
    away, near, q = at(-24, 0, 1), at(0, 0, 1), 0.8
    through = at(vx * (1 - q), floor * (1 - q) - 10, q)
    for i, fill in enumerate(("url(#plaid)", blue, "url(#stripes)")):
        come = starts[i] + 0.35
        stops = [(0, f"opacity:0;{away}"), (come, f"opacity:0;{away};animation-timing-function:ease-out"),
                 (come + 0.5, f"opacity:1;{near}"), (walk[i], f"opacity:1;{near};animation-timing-function:ease-in"),
                 (walk[i] + 0.7, f"opacity:0;{through}"), (walk[i] + 0.72, f"opacity:0;{away}"), (T, f"opacity:0;{away}")]
        d.add(f'<g opacity="{1 if i == 2 else 0}" style="{d.anim(stops, T)}"><g transform="translate({vx} {floor}) '
              f'scale({k}) translate({-vx} {-floor})">{visitor(d, vx, floor, fill)}</g></g>')
    marks = (f"M{box_l} {box_t + 9} V{box_t} H{box_l + 9} M{box_r - 9} {box_t} H{box_r} V{box_t + 9} "
             f"M{box_r} {box_b - 9} V{box_b} H{box_r - 9} M{box_l + 9} {box_b} H{box_l} V{box_b - 9}")
    stops = [(0, f"opacity:0;stroke:{c['pulse']}")]
    for i, (a, z) in enumerate(scan):
        stops += [(a - 0.02, f"opacity:0;stroke:{c['pulse']}"), (a + 0.02, f"opacity:1;stroke:{c['pulse']}"),
                  (z - 0.02, f"opacity:1;stroke:{c['pulse']}"), (z + 0.02, f"opacity:1;stroke:{colours[i]}"),
                  (walk[i], f"opacity:1;stroke:{colours[i]}"), (walk[i] + 0.25, f"opacity:0;stroke:{colours[i]}")]
    stops.append((T, f"opacity:0;stroke:{colours[2]}"))
    d.add(f'<path d="{marks}" fill="none" stroke="{colours[2]}" stroke-width="2.4" stroke-linecap="round" '
          f'stroke-linejoin="round" style="{d.anim(stops, T)}"/>')
    drop, still = box_b - box_t - 8, "transform:translate(0px,0px)"
    stops = [(0, f"opacity:0;{still}")]
    for a, z in scan:
        stops += [(a, f"opacity:0;{still}"), (a + 0.02, f"opacity:1;{still}"),
                  (z - 0.05, f"opacity:1;transform:translate(0px,{drop}px)"),
                  (z, f"opacity:0;transform:translate(0px,{drop}px)"), (z + 0.02, f"opacity:0;{still}")]
    stops.append((T, f"opacity:0;{still}"))
    d.add(f'<g opacity="0" style="{d.anim(stops, T)}"><rect x="{box_l + 4}" y="{box_t - 4}" width="{box_r - box_l - 8}" '
          f'height="8" fill="{c["pulse"]}" fill-opacity=".22"/><path d="M{box_l + 4} {box_t + 4} H{box_r - 4}" '
          f'stroke="{c["pulse"]}" stroke-width="2.2" stroke-linecap="round"/></g>')
    # While it scans, the camera's lens lights and its view shows as two dashed lines to the shirt.
    look = d.anim([(0, "opacity:0")] + [st for a, z in scan for st in
                  ((a - 0.02, "opacity:0"), (a + 0.02, "opacity:1"), (z - 0.02, "opacity:1"), (z + 0.05, "opacity:0"))]
                  + [(T, "opacity:0")], T)
    d.add(f'<path d="M{lens[0]} {lens[1]} L{box_l + 6} {box_t + 6} M{lens[0]} {lens[1]} L{box_r - 6} {box_t + 6}" '
          f'stroke="{c["pulse"]}" stroke-width="1.4" stroke-dasharray="3 4" stroke-linecap="round" opacity="0" '
          f'style="{look}"/>',
          f'<circle cx="{lens[0]}" cy="{lens[1]}" r="3" fill="{c["pulse"]}" opacity="0" style="{look}"/>')
    return finish(d)


def voice_assistant(pal: dict) -> Doc:
    """Hold the button and speak; the recording fills one row, the spoken reply fills the next."""
    W, H, T = 320, 210, 7.0
    d = Doc(W, H, pal, "Animation of the push-to-talk voice assistant: a button is held while a voice "
                       "waveform records, then the reply plays back as a second waveform.")
    c = d.c
    bx, by = 62, 100
    d.css.append(".bar,.press{transform-box:fill-box;transform-origin:center}")
    ring = d.anim([(0, "opacity:0"), (1.15, "opacity:0"), (1.25, "opacity:.9"), (3.35, "opacity:.9"),
                   (3.45, "opacity:0"), (T, "opacity:0")], T)
    press = d.anim([(0, "transform:scale(1)"), (1.15, "transform:scale(1)"), (1.25, "transform:scale(.92)"),
                    (3.35, "transform:scale(.92)"), (3.45, "transform:scale(1)"), (T, "transform:scale(1)")], T)
    face = c["board"] if d.layout else c["body"]
    rim = c["pad"] if d.layout else c["outline"]
    mic = c["label"] if d.layout else c["outline"]
    d.add(f'<circle cx="{bx}" cy="{by}" r="39" fill="none" stroke="{c["pulse"]}" stroke-width="2.5" opacity="0" '
          f'style="{ring}"/>')
    d.add(f'<g class="press" style="{press}"><circle cx="{bx}" cy="{by}" r="30" fill="{face}" stroke="{rim}" '
          f'stroke-width="2.2"/><rect x="{bx - 6}" y="{by - 15}" width="12" height="20" rx="6" fill="none" '
          f'stroke="{mic}" stroke-width="1.8"/><path d="M{bx - 11} {by - 2} a11 11 0 0 0 22 0 M{bx} {by + 9} '
          f'v6 M{bx - 6} {by + 15} h12" fill="none" stroke="{mic}" stroke-width="1.8" stroke-linecap="round"/></g>')
    d.add(d.stroke("Hold to talk", bx, by + 58, 8, c["label"], "middle", weight=1.25))
    x0, pitch = 122, 11.2
    rows = [(78, "Voice", c["blue"], [8, 14, 24, 18, 30, 22, 36, 26, 16, 28, 20, 32, 22, 12, 18, 10], 1.35, 0.12),
            (138, "Reply", c["pad"], [10, 18, 12, 26, 20, 34, 24, 30, 18, 26, 14, 22, 28, 16, 12, 8], 4.3, 0.09)]
    for yc, name, color, heights, t0, step in rows:
        d.add(d.stroke(name, x0, yc - 26, 8, c["label"], weight=1.25))
        for i, h in enumerate(heights):
            t = t0 + step * i
            grow = d.anim([(0, "transform:scaleY(1)"), (0.5, "transform:scaleY(1)"), (0.9, "transform:scaleY(.12)"),
                           (t, "transform:scaleY(.12)"), (t + 0.14, "transform:scaleY(1.15)"),
                           (t + 0.24, "transform:scaleY(1)"), (T, "transform:scaleY(1)")], T)
            d.add(f'<rect class="bar" x="{x0 + i * pitch:.1f}" y="{yc - h / 2:.1f}" width="6" height="{h}" rx="3" '
                  f'fill="{color}" style="{grow}"/>')
    # Three dots after the Reply label while the reply is on its way.
    dots_x = x0 + STROKE.width("Reply", 8) + 7
    for k in range(3):
        o = 0.08 * k
        wait = d.anim([(0, "opacity:0"), (3.5 + o, "opacity:0"), (3.6 + o, "opacity:1"), (3.75 + o, "opacity:.3"),
                       (3.9 + o, "opacity:1"), (4.05 + o, "opacity:.3"), (4.2 + o, "opacity:0"), (T, "opacity:0")], T)
        d.add(f'<circle cx="{dots_x + 7 * k:.1f}" cy="{rows[1][0] - 28}" r="2" fill="{c["muted"]}" opacity="0" style="{wait}"/>')
    return finish(d)


def closed_curve(points, steps: int = 30):
    """A closed Catmull-Rom curve through the points, as a dense polyline."""
    out, n = [], len(points)
    for i in range(n):
        p0, p1, p2, p3 = points[i - 1], points[i], points[(i + 1) % n], points[(i + 2) % n]
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    return out


def along(points, n: int):
    """n + 1 evenly spaced positions and headings around a closed polyline; headings never jump."""
    loop = points + points[:1]
    dist = [0.0]
    for a, b in zip(loop, loop[1:]):
        dist.append(dist[-1] + math.dist(a, b))
    out, j, prev = [], 0, None
    for i in range(n + 1):
        target = dist[-1] * i / n
        while j < len(dist) - 2 and dist[j + 1] < target:
            j += 1
        (xa, ya), (xb, yb) = loop[j], loop[j + 1]
        f = (target - dist[j]) / ((dist[j + 1] - dist[j]) or 1)
        angle = math.degrees(math.atan2(yb - ya, xb - xa))
        if prev is not None:
            angle += 360 * round((prev - angle) / 360)
        prev = angle
        out.append((xa + (xb - xa) * f, ya + (yb - ya) * f, angle))
    return out


def robot(d: Doc) -> str:
    """The line follower from above, facing right, with the middle IR sensors on the line."""
    c = d.c
    fill = c["board"] if d.layout else c["body"]
    wheels = "".join(f'<rect x="-13" y="{y}" width="16" height="6" rx="2" fill="{c["muted"]}"/>' for y in (-21, 15))
    sensors = "".join(f'<circle cx="20" cy="{-10.5 + 4.2 * k:.1f}" r="1.6" fill="{c["red"] if k in (2, 3) else c["muted"]}"/>'
                      for k in range(6))
    return (f'{wheels}<rect x="-18" y="-15" width="36" height="30" rx="5" fill="{fill}" stroke="{c["outline"]}" '
            f'stroke-width="1.4"/><rect x="-11" y="-7" width="15" height="14" rx="1.5" fill="none" '
            f'stroke="{c["outline"]}" stroke-opacity=".7" stroke-width="1.1"/><rect x="17" y="-13" width="6" '
            f'height="26" rx="2" fill="{fill}" stroke="{c["pad"]}" stroke-width="1.2"/>{sensors}')


TRACK = [(70, 40), (160, 34), (252, 42), (290, 96), (268, 158), (214, 172), (176, 140), (128, 168), (62, 170),
         (32, 108)]


def line_follower(pal: dict) -> Doc:
    """The robot drives round a closed track and stays on the line."""
    W, H, T = 320, 210, 7.0
    d = Doc(W, H, pal, "Animation of the line follower robot: the robot drives round a closed track with "
                       "curves and stays on the line.")
    c = d.c
    curve = closed_curve(TRACK)
    d.add(f'<path d="{poly(curve)}Z" fill="none" stroke="{c["top"]}" stroke-width="9" stroke-linejoin="round" '
          f'stroke-opacity=".9"/>')
    steps = along(curve, 90)
    drive = d.anim([(T * i / 90, f"transform:translate({x:.1f}px,{y:.1f}px) rotate({a:.1f}deg)")
                    for i, (x, y, a) in enumerate(steps)], T)
    x, y, a = steps[0]
    d.add(f'<g transform="translate({x:.1f} {y:.1f}) rotate({a:.1f})" style="{drive}">{robot(d)}</g>')
    return finish(d)


def mix(a: str, b: str, t: float) -> str:
    """The colour at a fraction t of the way from colour a to colour b."""
    pa, pb = ([int(x[i:i + 2], 16) for i in (1, 3, 5)] for x in (a, b))
    return "#" + "".join(f"{round(u + (v - u) * t):02x}" for u, v in zip(pa, pb))


def pot_body(cx: float, cy: float, r: float, ry: float) -> str:
    """A big round bowl below the front half of its rim: a short lip, a deep round belly and a small base."""
    k = lambda dx, dy: f"{cx + dx * r:.1f} {cy + dy * r:.1f}"
    return (f"M{k(-1, 0)} L{k(-1, .07)} C{k(-1.02, .13)} {k(-1.15, .32)} {k(-1.14, .55)} "
            f"C{k(-1.13, .8)} {k(-.85, 1.05)} {k(-.5, 1.1)} A{.5 * r:.1f} {.5 * ry:.1f} 0 0 0 {k(.5, 1.1)} "
            f"C{k(.85, 1.05)} {k(1.13, .8)} {k(1.14, .55)} C{k(1.15, .32)} {k(1.02, .13)} {k(1, .07)} "
            f"L{k(1, 0)} A{r:.1f} {ry:.1f} 0 0 1 {k(-1, 0)}Z")


def hand(d: Doc) -> str:
    """A hand from above that points down with its index finger; the fingertip is at (0, 0)."""
    c = d.c
    line = f'stroke="{c["muted"]}" stroke-linejoin="round" stroke-linecap="round"'
    return (f'<path d="M-14 -280 V-72 Q-14 -63 -8 -60 V-8 A8 8 0 0 0 8 -8 V-52 Q8 -46 14.5 -46 Q21 -46 21 -52 '
            f'Q21 -47 27 -48 Q33 -49 33 -56 Q34 -60 34 -68 V-280" fill="{bg(c)}" {line} stroke-width="2"/>'
            f'<path d="M-4.6 -18 H4.6 V-9 A4.6 4.6 0 0 1 -4.6 -9 Z M-5 -32 Q0 -30 5 -32" fill="none" {line} '
            f'stroke-width="1.5"/>')


NOTE_GLYPH = ('<ellipse rx="4.4" ry="3.2" transform="rotate(-22)"/><path d="M3.1 -1 V-17 H4.6 V-1 Z"/>'
              '<path d="M4.6 -17 C5.4 -13 10.5 -12 9.2 -6.2 C8.6 -9.4 6.6 -10.6 4.6 -11 Z"/>')


def water_bowls(pal: dict) -> Doc:
    """Five big bowls in two staggered rows. At power-on they run the station's start show and then glow warm
    white; a finger dips into one bowl after another, and each touched bowl shows its own colour for a moment."""
    W, H, T = 840, 226, 11.4
    d = Doc(W, H, pal, "Animation of the water-bowl installation: five big bowls of water stand on the floor in "
                       "two staggered rows. At power-on the bowls light up one by one in their own colours, then "
                       "all of them show red, green and blue, and then they glow warm white. A finger dips into "
                       "one bowl after another: the touched bowl changes to its own colour, ripples spread on the "
                       "water and a note rises, then the bowl fades back to warm white.")
    c = d.c
    squash = 0.36                              # how flat a circle looks in this view from above
    # (centre x, rim centre y, rim radius): the front row is lower and bigger than the back row.
    bowls = [(140, 120, 68), (280, 74, 58), (420, 120, 68), (560, 74, 58), (700, 120, 68)]
    colours = c["bowls"]
    idle = mix(c["lit"], "#ffffff", 0.5)
    dim = c["off"] if d.layout else c["body"]
    rim_fill = mix(dim, c["outline"], 0.12)
    edge = lambda o=1.0, w=1.4: f'stroke="{c["outline"]}" stroke-opacity="{o * (.75 if d.layout else 1):.2f}" stroke-width="{w}"'
    line = edge()
    dark = d.layout or c["panel"]
    up = 30                                    # the fingertip above all rims, between two touches
    d.css.append(".ripple,.rise{transform-box:fill-box;transform-origin:center}")

    # The station's start show, with its own step times: each bowl alone in its own colour for 0.3 s, then
    # every bowl red, green and blue for 0.25 s each, then every bowl in its own colour, fading out. (The
    # show also runs one white LED along the chain; the drawing leaves that out.) Then the idle glow comes up.
    walk = [0.3 + 0.3 * k for k in range(len(bowls))]
    rgb = walk[-1] + 0.3
    chord = rgb + 3 * 0.25
    touches = [(0, 4.4), (1, 5.5), (3, 6.6), (4, 7.7), (2, 8.8)]
    last = touches[-1][0]
    warm = d.anim([(0, "opacity:0"), (chord + 0.9, "opacity:0"), (chord + 1.5, "opacity:1"), (T - 0.6, "opacity:1"),
                   (T - 0.1, "opacity:0"), (T, "opacity:0")], T)
    flood = [d.anim([(0, "opacity:0"), (rgb + 0.25 * j, "opacity:0"), (rgb + 0.25 * j + 0.02, "opacity:1"),
                     (rgb + 0.25 * j + 0.25, "opacity:1"), (rgb + 0.25 * j + 0.27, "opacity:0"), (T, "opacity:0")], T)
             for j in range(3)]
    shine = []
    for k in range(len(bowls)):
        stops = [(0, "opacity:0"), (walk[k], "opacity:0"), (walk[k] + 0.02, "opacity:1"),
                 (walk[k] + 0.3, "opacity:1"), (walk[k] + 0.32, "opacity:0"),
                 (chord, "opacity:0"), (chord + 0.02, "opacity:1"), (chord + 1.0, "opacity:0")]
        for b, t in touches:
            if b == k:
                stops += [(t, "opacity:0"), (t + 0.05, "opacity:1"),
                          (t + 0.35, "opacity:1;animation-timing-function:ease-out"), (t + 1.65, "opacity:0")]
        stops.append((T, "opacity:0"))
        shine.append(d.anim(stops, T))

    d.extra += (f'<radialGradient id="spill-idle"><stop offset="0" stop-color="{idle}" stop-opacity=".45"/>'
                f'<stop offset="1" stop-color="{idle}" stop-opacity="0"/></radialGradient>')
    back, front, water_at = [], [], []
    for k, ((cx, cy, r), col) in enumerate(zip(bowls, colours)):
        ry = r * squash
        rw, ryw, cyw = 0.82 * r, 0.82 * ry, cy + 3
        water_at.append((cx, cyw, rw, ryw))
        lit = f'opacity="{1 if k == last else 0}" style="{shine[k]}"'
        glow = f'opacity="1" style="{warm}"'
        d.extra += (f'<radialGradient id="spill{k}"><stop offset="0" stop-color="{col}" stop-opacity=".55"/>'
                    f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        spill = f'cx="{cx}" cy="{cy - 0.1 * r:.1f}" rx="{1.35 * r:.1f}" ry="{0.85 * r:.1f}"'
        band = "".join(f'<path d="M{cx - w * r:.1f} {cy + dy * r:.1f} A{w * r:.1f} {w * ry:.1f} 0 0 0 '
                       f'{cx + w * r:.1f} {cy + dy * r:.1f}" fill="none" {edge(.5, 1)}/>'
                       for dy, w in ((0.3, 1.125), (0.46, 1.14)))
        dots = "".join(f"M{cx + 1.135 * r * math.cos(a):.1f} {cy + 0.38 * r + 1.135 * ry * math.sin(a):.1f}h0"
                       for a in (math.radians(15 + 15 * i) for i in range(11)))
        surface = f'cx="{cx}" cy="{cyw}" rx="{rw:.1f}" ry="{ryw:.1f}"'
        half = f"M{cx - rw:.1f} {cyw} A{rw:.1f} {ryw:.1f} 0 0 0 {cx + rw:.1f} {cyw}Z"
        # The red, green and blue steps of the start show use the colours of the first three bowls.
        rgb_spill = "".join(f'<g opacity="0" style="{flood[j]}"><ellipse {spill} fill="url(#spill{j})"/></g>'
                            for j in range(3))
        rgb_water = "".join(f'<g opacity="0" style="{flood[j]}"><ellipse {surface} fill="{colours[j]}"/></g>'
                            for j in range(3))
        back.append(
            f'<ellipse cx="{cx}" cy="{cy + 1.1 * r:.1f}" rx="{0.8 * r:.1f}" ry="{0.2 * r:.1f}" '
            f'fill="{"#000" if dark else c["muted"]}" fill-opacity="{.3 if dark else .15}"/>'
            + (f'<g {glow}><ellipse {spill} fill="url(#spill-idle)"/></g>'
               f'<g {lit}><ellipse {spill} fill="url(#spill{k})"/></g>{rgb_spill}' if d.layout else "")
            + f'<path d="{pot_body(cx, cy, r, ry)}" fill="{dim}" {line} stroke-linejoin="round"/>{band}'
            f'<path d="{dots}" stroke="{c["outline"]}" stroke-opacity=".6" stroke-width="3" stroke-linecap="round"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{r}" ry="{ry:.1f}" fill="{rim_fill}" {line}/>'
            f'<ellipse cx="{cx}" cy="{cy + 1}" rx="{0.9 * r:.1f}" ry="{0.9 * ry:.1f}" fill="{c["hole"]}" {edge(.5)}/>'
            f'<g {glow}><ellipse {surface} fill="{idle}"/></g><g {lit}><ellipse {surface} fill="{col}"/></g>'
            f'{rgb_water}')
        # Over the finger: the front half of the water again, so that a fingertip under the surface takes
        # the water's colour, then the rings that the light shows on the bottom of the bowl.
        rings = "".join(f'<ellipse cx="{cx}" cy="{cyw}" rx="{f * rw:.1f}" ry="{f * ryw:.1f}" fill="none" '
                        f'stroke="#000" stroke-opacity=".1"/>' for f in (0.3, 0.55, 0.8))
        front.append(f'<g {glow}><path d="{half}" fill="{idle}" fill-opacity=".6"/></g>'
                     f'<g {lit}><path d="{half}" fill="{col}" fill-opacity=".6"/></g>{rings}')

    # The finger: it shows up above the first bowl, dips into each bowl of the phrase and stays a moment
    # in the last one. It is drawn smaller than the drawing scale, so that the bowls look big.
    def at(t, x, y, o, ease=""):
        timing = f";animation-timing-function:{ease}" if ease else ""
        return (t, f"transform:translate({x}px,{y}px);opacity:{o}{timing}")
    dips = [(cx, round(cyw + 4)) for cx, cyw, _, _ in water_at]
    x0, first = dips[touches[0][0]][0], touches[0][1]
    moves = [at(0, x0, up - 14, 0), at(first - 0.6, x0, up - 14, 0, "ease-out"), at(first - 0.35, x0, up, 1)]
    for i, (k, t) in enumerate(touches):
        x, y = dips[k]
        hold = 1.0 if i == len(touches) - 1 else 0.25
        moves += [at(t - 0.22, x, up, 1, "ease-in"), at(t, x, y, 1),
                  at(t + hold, x, y, 1, "ease-out"), at(t + hold + 0.2, x, up, 1, "ease-in-out")]
    end = touches[-1][1] + 1.0 + 0.2
    xl, yl = dips[last]
    moves += [at(end + 0.2, xl, up, 1, "ease-in"), at(end + 0.5, xl, up - 14, 0), at(T, x0, up - 14, 0)]
    # On a board or sheet, the hand stops just inside the edge, so that it does not cover the edge line.
    top = 1.5 - PANEL_PAD if c["panel"] else 0
    d.extra += f'<clipPath id="reach"><rect x="-20" y="{top}" width="{W + 40}" height="{H + 40}"/></clipPath>'
    finger = (f'<g clip-path="url(#reach)"><g transform="translate({xl} {yl})" style="{d.anim(moves, T)}">'
              f'<g transform="scale(.75)">{hand(d)}</g></g></g>')

    # Ripples on the water and a rising note for each touch.
    marks = []
    for k, t in touches:
        cx, cyw, rw, ryw = water_at[k]
        for j, delay in enumerate((0, 0.16)):
            s = t + delay
            grow = d.anim([(0, "opacity:0;transform:scale(.25)"), (s, "opacity:0;transform:scale(.25)"),
                           (s + 0.02, "opacity:1;transform:scale(.25)"), (s + 1.0, "opacity:0;transform:scale(1.1)"),
                           (T, "opacity:0;transform:scale(1.1)")], T)
            shown = .8 if (k == last and j == 0) else 0
            marks.append(f'<ellipse class="ripple" cx="{cx}" cy="{cyw}" rx="{0.8 * rw:.1f}" ry="{0.8 * ryw:.1f}" '
                         f'fill="none" stroke="#000" stroke-opacity=".45" stroke-width="1.4" opacity="{shown}" '
                         f'style="{grow}"/>')
        bx, by, br = bowls[k]
        rise = d.anim([(0, "opacity:0;transform:translate(0px,8px)"), (t, "opacity:0;transform:translate(0px,8px)"),
                       (t + 0.12, "opacity:1;transform:translate(0px,4px)"), (t + 1.2, "opacity:0;transform:translate(0px,-24px)"),
                       (T, "opacity:0;transform:translate(0px,-24px)")], T)
        marks.append(f'<g class="rise" opacity="{1 if k == last else 0}" style="{rise}">'
                     f'<g transform="translate({bx - 0.62 * br:.1f} {by - br * squash - 6:.1f})" fill="{c["label"]}">'
                     f'{NOTE_GLYPH}</g></g>')

    d.add(*back, finger, *front, *marks)
    return finish(d)


# ----------------------------------------------------------------------------
# Link buttons
# ----------------------------------------------------------------------------
def button(pal: dict, label: str, slug: str) -> Doc:
    H, pad, size = 44, 16, 15
    W = pad + 18 + 10 + SEMI.width(label, size) + pad
    d = Doc(W, H, pal, label)
    c = d.c
    d.add(page_only(d))
    if d.layout:
        d.add(f'<rect x="0.75" y="0.75" width="{W - 1.5:.1f}" height="{H - 1.5}" rx="4" fill="{c["board"]}" '
              f'stroke="{c["outline"]}" stroke-opacity=".7" stroke-width="1.5"/>')
    else:
        d.add(f'<rect x="0.8" y="0.8" width="{W - 1.6:.1f}" height="{H - 1.6}" rx="1" fill="{c["body"]}" '
              f'stroke="{c["outline"]}" stroke-width="1.6"/>')
    d.add(d.icon(slug, pad, H / 2 - 9, 18, c["icon"]))
    d.add(d.text(SEMI, label, pad + 28, H / 2 + size * 0.34, size, c["ink"]))
    return d


# ----------------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------------
def static_images(theme: str) -> dict[str, Doc]:
    docs = {}
    for mode, pal in THEMES[theme].items():
        docs.update({
            f"banner-{mode}": banner(pal), f"stack-{mode}": stack(pal), f"timeline-{mode}": timeline(pal),
            f"project-water-bowls-{mode}": water_bowls(pal), f"project-photo-wall-{mode}": photo_wall(pal),
            f"project-color-connect-{mode}": color_connect(pal),
            f"project-colour-detector-{mode}": colour_detector(pal),
            f"project-voice-assistant-{mode}": voice_assistant(pal),
            f"project-line-follower-{mode}": line_follower(pal),
            f"link-linkedin-{mode}": button(pal, "LinkedIn", "linkedin"),
            f"link-stackoverflow-{mode}": button(pal, "Stack Overflow", "stackoverflow"),
        })
    return docs


def write(docs: dict[str, Doc], out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, doc in docs.items():
        path = out / f"{name}.svg"
        path.write_text(doc.svg(), encoding="utf-8")
        print(f"{path}  {path.stat().st_size / 1024:.1f} KiB")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Make the SVG images for the GitHub profile README.")
    ap.add_argument("what", nargs="?", choices=("static", "activity", "all"), default="static",
                    help="static images, the contribution heat map, or both (default: static)")
    ap.add_argument("--theme", choices=sorted(THEMES), default=DEFAULT_THEME)
    ap.add_argument("--out", type=pathlib.Path, help="output folder")
    ap.add_argument("--data", type=pathlib.Path, help="a saved copy of the contributions page, to work offline")
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER") or GITHUB_USER)
    args = ap.parse_args(argv)
    if args.what in ("static", "all"):
        write(static_images(args.theme), args.out or OUT)
    if args.what in ("activity", "all"):
        cal = contributions(args.user, args.data)
        write({f"activity-{mode}": activity(pal, cal, args.user) for mode, pal in THEMES[args.theme].items()},
              args.out or DIST)


if __name__ == "__main__":
    main()
