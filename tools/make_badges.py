# -*- coding: utf-8 -*-
"""Generate self-hosted flat-square SVG badges for the README.

Why self-hosted: shields.io dynamic GitHub badges (release/downloads/stars) often
fail to load in some networks (they time out and GitHub shows a broken image with
alt text). Static SVGs stored in docs/badges/ always render.

Usage:
    python tools/make_badges.py            # fetch live stats from GitHub API
    python tools/make_badges.py --offline  # keep current values, only re-render

Run this at every release, and it also runs automatically every day via
.github/workflows/badges.yml (commits docs/badges/*.svg only when values change).

Text widths come from a hard-coded Verdana 11px table (no Pillow / system font
needed), so Windows, macOS and the Linux CI runner produce byte-identical SVGs.
"""
import io
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "badges")
REPO = "Ningqifeng2026/AnnaSeed"

# label, value, value color, filename, alt text
BADGES = [
    ("release", None, "#007ec6", "release.svg"),
    ("downloads", None, "#007ec6", "downloads.svg"),
    ("license", "MIT", "#007ec6", "license.svg"),
    ("platform", "Windows / macOS", "#0078d4", "platform.svg"),
    ("stars", None, "#007ec6", "stars.svg"),
    ("python", "3.12", "#3776ab", "python.svg"),
    ("libtorrent", "2.1.3", "#1f6f43", "libtorrent.svg"),
]

FALLBACK = {"release": "v0.5.0", "downloads": "0", "stars": "0"}


# Verdana 11px advance widths (measured once), used instead of a font library so
# the output does not depend on which fonts the machine running this has.
WIDTHS = {
    " ": 4.0, "!": 4.0, '"': 5.0, "#": 9.0, "$": 7.0, "%": 12.0, "&": 8.0, "'": 3.0,
    "(": 5.0, ")": 5.0, "*": 7.0, "+": 9.0, ",": 4.0, "-": 5.0, ".": 4.0, "/": 5.0,
    "0": 7.0, "1": 7.0, "2": 7.0, "3": 7.0, "4": 7.0, "5": 7.0, "6": 7.0, "7": 7.0,
    "8": 7.0, "9": 7.0, ":": 5.0, ";": 5.0, "<": 9.0, "=": 9.0, ">": 9.0, "?": 6.0,
    "@": 11.0, "A": 8.0, "B": 8.0, "C": 8.0, "D": 8.0, "E": 7.0, "F": 6.0, "G": 9.0,
    "H": 8.0, "I": 5.0, "J": 5.0, "K": 8.0, "L": 6.0, "M": 9.0, "N": 8.0, "O": 9.0,
    "P": 7.0, "Q": 9.0, "R": 8.0, "S": 8.0, "T": 7.0, "U": 8.0, "V": 8.0, "W": 11.0,
    "X": 8.0, "Y": 7.0, "Z": 8.0, "[": 5.0, "\\": 5.0, "]": 5.0, "^": 9.0, "_": 7.0,
    "`": 7.0, "a": 7.0, "b": 7.0, "c": 6.0, "d": 7.0, "e": 7.0, "f": 4.0, "g": 7.0,
    "h": 7.0, "i": 3.0, "j": 4.0, "k": 7.0, "l": 3.0, "m": 11.0, "n": 7.0, "o": 7.0,
    "p": 7.0, "q": 7.0, "r": 5.0, "s": 6.0, "t": 4.0, "u": 7.0, "v": 7.0, "w": 9.0,
    "x": 7.0, "y": 7.0, "z": 6.0, "{": 7.0, "|": 5.0, "}": 7.0, "~": 9.0,
}


def _tw(text):
    return float(sum(WIDTHS.get(ch, 7.0) for ch in text))


def make_svg(label, value, color, font=None):
    lw = int(round(_tw(label) + 10))
    vw = int(round(_tw(value) + 10))
    w = lw + vw
    # shields.io flat-square look: 20px tall, #555 label, colored value, white text
    lx = lw / 2.0
    vx = lw + vw / 2.0
    label_len = _tw(label)
    value_len = _tw(value)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" aria-label="{alt}">'
        '<title>{alt}</title>'
        '<g shape-rendering="crispEdges">'
        '<rect width="{lw}" height="20" fill="#555"/>'
        '<rect x="{lw}" width="{vw}" height="20" fill="{color}"/>'
        '</g>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        'text-rendering="geometricPrecision" font-size="11">'
        '<text x="{lx:.1f}" y="14" textLength="{ll:.1f}" lengthAdjust="spacing">{label}</text>'
        '<text x="{vx:.1f}" y="14" textLength="{vl:.1f}" lengthAdjust="spacing">{value}</text>'
        '</g></svg>\n'
    ).format(w=w, lw=lw, vw=vw, color=color, alt="%s: %s" % (label, value),
             lx=lx, vx=vx, ll=label_len, vl=value_len, label=label, value=value)


def _headers():
    h = {"User-Agent": "AnnaSeed-badges", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        h["Authorization"] = "Bearer %s" % token
    return h


def fetch_stats(timeout=20):
    out = {}
    req = urllib.request.Request("https://api.github.com/repos/%s/releases?per_page=100" % REPO,
                                 headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        rels = json.loads(r.read().decode("utf-8"))
    rels = [x for x in rels if not x.get("draft") and not x.get("prerelease")]
    if rels:
        out["release"] = rels[0]["tag_name"]
    total = sum(int(a.get("download_count", 0)) for rel in rels for a in rel.get("assets", []))
    out["downloads"] = str(total)
    req = urllib.request.Request("https://api.github.com/repos/%s" % REPO,
                                 headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as r:
        repo = json.loads(r.read().decode("utf-8"))
    out["stars"] = str(repo.get("stargazers_count", 0))
    return out


def current_values():
    """Read existing values from the generated SVGs (fallback when offline)."""
    vals = dict(FALLBACK)
    for label, _v, _c, fn in BADGES:
        p = os.path.join(OUT, fn)
        if os.path.exists(p):
            s = io.open(p, encoding="utf-8").read()
            i = s.find('aria-label="%s: ' % label)
            if i >= 0:
                j = s.find('"', i + len('aria-label="'))
                vals[label] = s[i + len('aria-label="%s: ' % label):j]
    return vals


def main():
    offline = "--offline" in sys.argv
    vals = current_values()
    if not offline:
        try:
            vals.update(fetch_stats())
        except Exception as e:  # noqa: BLE001
            print("WARN: GitHub API failed (%r), keeping current values" % (e,), file=sys.stderr)
    os.makedirs(OUT, exist_ok=True)
    for label, value, color, fn in BADGES:
        v = value if value is not None else vals.get(label, FALLBACK.get(label, ""))
        svg = make_svg(label, v, color)
        with io.open(os.path.join(OUT, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        print("%-10s -> %-16s (%s)" % (label, v, os.path.join("docs", "badges", fn)))


if __name__ == "__main__":
    main()
