#!/usr/bin/env python3
"""
Schematic thumbnails of the four summary figures, for the cards that open them
(figcards.js). One colour each, drawn from the figures' own data:

    timeline       agreements as stacked blocks, by year since 1950
                   (mountain-specific solid, potentially relevant faint)
    observatories  station density as a halftone over a faint world
    hazards        mountain areas as a halftone, the risk points on them
                   (size and strength by the risk level at 1.3–1.7 °C)
    glaciers       the world's glaciers, year by year: losses hang below the
                   line, the few gains stand above it in outline

Every mark is drawn in currentColor, so the card sets the colour and the
thumbnails follow the light/dark theme. Writes figures/figure-thumbs.js
(window.MRI_FIG_THUMBS). Run it again whenever a figure's data changes:

    python3 tools/make-figure-thumbs.py
"""
import base64
import json
import math
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / 'figures'
W, H = 320, 200                      # the thumbnail's drawing box (16:10, as the card)
FAINT = 0.28                         # adjust: opacity of the background marks
MID = 0.55                           # adjust: opacity of secondary marks


def data(path):
    s = (FIG / path).read_text()
    s = s[s.index('{'):s.rindex('}') + 1]
    try:
        return json.loads(s)
    except json.JSONDecodeError:                      # a JS object literal, not JSON
        return None


def svg(body):
    return (f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" fill="currentColor" '
            f'aria-hidden="true" focusable="false">{body}</svg>')


def f(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


# ---------------------------------------------------------------------------
def timeline():
    d = data('timeline/timeline-data.js')
    counts = {}
    for t in d['treaties']:
        y = t.get('year')
        if y is None or y < 1950 or t.get('level') not in ('L1', 'L2'):
            continue
        c = counts.setdefault(y, [0, 0])
        c[0 if t['level'] == 'L1' else 1] += 1
    years = list(range(1950, 2026))
    x0, x1 = 18, W - 18
    step = (x1 - x0) / len(years)
    peak = max(sum(v) for v in counts.values())
    cell = min(step, (H - 40) / peak)                 # square blocks, as in the figure
    base = (H + peak * cell) / 2                      # the stack sits in the middle of the card
    s = cell * 0.78
    out = []
    for i, y in enumerate(years):
        l1, l2 = counts.get(y, [0, 0])
        for k in range(l1 + l2):
            op = '' if k < l1 else f' fill-opacity="{MID}"'
            out.append(f'<rect x="{f(x0 + i * step)}" y="{f(base - (k + 1) * cell)}" width="{f(s)}" height="{f(s)}"{op}/>')
    out.append(f'<rect x="{x0}" y="{f(base + 3)}" width="{x1 - x0}" height="0.8" fill-opacity="{FAINT}"/>')
    return svg(''.join(out))


# ---------------------------------------------------------------------------
GEO = data('hazards/hazards-geo.js')
FW, FH = GEO['frame']['w'], GEO['frame']['h']
SC = (W - 16) / FW                                    # the Robinson frame, fitted with a margin
OX, OY = 8, (H - FH * SC) / 2


SOUTH = 0.86                                          # adjust: share of the frame kept (drops Antarctica's strip)


def raster(polys, step):
    """Which grid cells (step px in thumbnail space) fall inside the polygons."""
    gw, gh = int(W / step), int(H / step)
    im = Image.new('L', (gw * 4, gh * 4), 0)
    dr = ImageDraw.Draw(im)
    for p in polys:
        xy = [((OX + p[i] * SC) / step * 4, (OY + p[i + 1] * SC) / step * 4) for i in range(0, len(p) - 1, 2)]
        if len(xy) > 2:
            dr.polygon(xy, fill=255)
    a = np.asarray(im.resize((gw, gh), Image.BOX)) > 60
    a[int((OY + FH * SC * SOUTH) / step):, :] = False
    return a


def sphere():
    p = GEO['sphere'][0]
    pts = ' '.join(f'{f(OX + p[i] * SC)},{f(OY + p[i + 1] * SC)}' for i in range(0, len(p) - 1, 2))
    return f'<polygon points="{pts}" fill="none" stroke="currentColor" stroke-opacity="{FAINT}" stroke-width="0.8"/>'


def observatories():
    s = (FIG / 'observatories/observatories-data.js').read_text()
    D = json.loads(s[s.index('{'):s.rindex('}') + 1])
    px = np.frombuffer(base64.b64decode(D['x']), '<u2').astype(float) / 65535
    py = np.frombuffer(base64.b64decode(D['y']), '<u2').astype(float) / 65535
    step = 4.6                                        # adjust halftone pitch here
    gw, gh = int(W / step), int(H / step)
    gx = ((OX + px * FW * SC) / step).astype(int).clip(0, gw - 1)
    gy = ((OY + py * FH * SC) / step).astype(int).clip(0, gh - 1)
    count = np.zeros((gh, gw)); np.add.at(count, (gy, gx), 1)
    land = raster(GEO['land'], step)
    top = math.log1p(count.max())
    out = [sphere()]
    for j in range(gh):
        for i in range(gw):
            cx, cy = (i + 0.5) * step, (j + 0.5) * step
            if count[j, i]:
                r = 0.55 + 1.75 * math.log1p(count[j, i]) / top
                out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}"/>')
            elif land[j, i]:
                out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="0.55" fill-opacity="{FAINT}"/>')
    return svg(''.join(out))


def hazards():
    js = (FIG / 'hazards/hazards-data.js').read_text()
    # risk at the first warming level, per subregion: haz: [['high', 2], ...]
    risk = dict(re.findall(r"id:\s*'([A-Z]+)'.*?haz:\s*\[\[\s*'([a-z]+)'", js, re.S))
    step = 4.0
    gw, gh = int(W / step), int(H / step)
    land, mts = raster(GEO['land'], step), raster(GEO['gmba'], step)
    out = [sphere()]
    for j in range(gh):
        for i in range(gw):
            cx, cy = (i + 0.5) * step, (j + 0.5) * step
            if mts[j, i]:
                out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="1.05" fill-opacity="{MID}"/>')
            elif land[j, i]:
                out.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="0.55" fill-opacity="{FAINT}"/>')
    size = {'mod': 3.4, 'high': 4.6, 'vhigh': 5.8}     # adjust risk point sizes here
    for code, (x, y) in GEO['subAnchors'].items():
        lv = risk.get(code)
        if lv in size:
            out.append(f'<circle cx="{f(OX + x * SC)}" cy="{f(OY + y * SC)}" r="{size[lv]}" '
                       f'stroke="var(--mri-frame, #0A2233)" stroke-width="1"/>')
    return svg(''.join(out))


# ---------------------------------------------------------------------------
def glaciers():
    g = data('glaciers/glaciers-data.js')['global']
    x0, x1, zero = 18, W - 18, 64
    step = (x1 - x0) / len(g)
    peak = max(abs(r['gt']) for r in g)
    k = (H - 26 - zero) / peak
    out = [f'<rect x="{x0}" y="{zero}" width="{x1 - x0}" height="0.8" fill-opacity="{FAINT + 0.15}"/>']
    for i, r in enumerate(g):
        x, w, h = x0 + i * step + step * 0.15, step * 0.7, abs(r['gt']) * k
        if r['gt'] < 0:
            out.append(f'<rect x="{f(x)}" y="{zero + 1}" width="{f(w)}" height="{f(h)}"/>')
        else:                                       # a gain: outlined, as in the figure
            out.append(f'<rect x="{f(x + 0.4)}" y="{f(zero - h)}" width="{f(w - 0.8)}" height="{f(h)}" '
                       f'fill="none" stroke="currentColor" stroke-width="0.8"/>')
    return svg(''.join(out))


def main():
    thumbs = dict(timeline=timeline(), observatories=observatories(), hazards=hazards(), glaciers=glaciers())
    (FIG / 'figure-thumbs.js').write_text(
        '/* Generated by tools/make-figure-thumbs.py: do not edit by hand. */\n'
        'window.MRI_FIG_THUMBS = ' + json.dumps(thumbs) + ';\n')
    for k, v in thumbs.items():
        print(f'{k:14s} {len(v) / 1024:6.1f} kB')


if __name__ == '__main__':
    main()
