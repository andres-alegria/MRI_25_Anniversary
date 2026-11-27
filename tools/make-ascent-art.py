#!/usr/bin/env python3
"""
The ascent's artwork, cut from the served plates.

The ascent (ascent.js) opens on the landscape without its route or its
numbered stations, and draws the route itself, story by story. It needs:

    art/range-dark-bare.svg, art/range-light-bare.svg
        the plates with the Route and Stations layers removed
    art/route.json
        the route's path (the same geometry in both themes) and the colours
        each theme draws it and its stations in, read from the plates so they
        stay the plate's own

Run it again whenever art/range-*.svg is re-rendered:

    python3 tools/make-ascent-art.py
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'art'
sys.path.insert(0, str(ROOT / 'tools' / 'range3d'))
import svgkit as K                                                   # noqa: E402

# Where the route doubles back on itself between two consecutive stations, that
# stretch is redrawn as one smooth curve from the first to the second, leaving
# along the route's own heading and arriving along it. (13, 14): the route
# dropped into a hairpin below station 14 and climbed back out. Adjust here.
SMOOTH_BETWEEN = [(13, 14)]
SMOOTH_PULL = 0.38            # how far the curve follows each end's heading, as a share of the gap

# Stretches redrawn through waypoints (plate units), as a smooth curve from one
# station to the next. (16, 17): coming down from 16 the route ran alongside
# the climb from 14 to 15 and merged with it above station 14; it now crosses
# the slope further east, well clear of it. (10, 11), (22, 23) and (23, 24) are
# legs the renumbering of 27 Nov 2026 created; each keeps its own line without
# the planner's spikes, as do (6, 7), (12, 13) and (21, 22). Keys are climb
# numbers (the order of story.STATIONS), so renumbering the climb again moves
# them onto other legs: check each one after a renumbering. Adjust the
# waypoints here.
ROUTE_VIA = {(6, 7): [(1396, 752), (1384, 786), (1362, 774), (1336, 740), (1300, 731), (1262, 718), (1243, 724)],   # had two notches past the dam
             (10, 11): [(858, 901), (837, 915), (825, 950), (822, 995)],              # was a notch below 10
             (12, 13): [(693, 899), (680, 884), (676, 866), (681, 846), (690, 832)],  # was a hook above 12
             (15, 16): [(516, 531)],                          # was a sharp V dipping onto the 14-15 climb
             (16, 17): [(592, 545), (640, 592), (688, 634)],
             (21, 22): [(905, 566), (914, 547), (925, 532)],                          # was a spike dropping off the climb
             (22, 23): [(968, 518), (1040, 556), (1120, 569), (1200, 598), (1248, 585)],   # was a zig-zag across the glacier
             (23, 24): [(1279, 530), (1285, 500)]}                                    # was a hook below 23 and a V past 24

# Things on the plate the ascent leaves out: the label and arrows for the
# moist westerlies (labels.winds), top left of the plate.
DROP = [
    r'<text x="150\.0" y="308\.0"[^>]*>moist winds from the west</text>',
    r'<path d="M150\.0 (330|352|374)\.0q40 -10 80 0t80 0"[^>]*/>',
    r'<path d="M302\.0 (324|346|368)\.0l10 6l-10 6"[^>]*/>',
]


def polyline(d, n=8):
    """The route's points, densely: its M/L moves and quadratic curves sampled n times each."""
    toks = re.findall(r'[MLQ]|-?\d+\.?\d*', d)
    pts, i, cur, cmd = [], 0, None, None
    while i < len(toks):
        t = toks[i]
        if t in 'MLQ':
            cmd = t; i += 1; continue
        if cmd in 'ML':
            cur = (float(toks[i]), float(toks[i + 1])); pts.append(cur); i += 2
        else:
            c = (float(toks[i]), float(toks[i + 1])); e = (float(toks[i + 2]), float(toks[i + 3])); i += 4
            for k in range(1, n + 1):
                u = k / n
                pts.append(((1 - u) ** 2 * cur[0] + 2 * (1 - u) * u * c[0] + u * u * e[0],
                            (1 - u) ** 2 * cur[1] + 2 * (1 - u) * u * c[1] + u * u * e[1]))
            cur = e
    return np.array(pts)


def catmull(ctrl, n=30):
    """A smooth curve through every point in ctrl (uniform Catmull-Rom, ends reflected)."""
    P = [2 * ctrl[0] - ctrl[1]] + list(ctrl) + [2 * ctrl[-1] - ctrl[-2]]
    u = np.linspace(0, 1, n, endpoint=False)[:, None]
    segs = []
    for k in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[k - 1], P[k], P[k + 1], P[k + 2]
        segs.append(0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2
                           + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return np.vstack(segs + [ctrl[-1][None, :]])


def smooth_route(d, stations):
    pts = polyline(d)
    st = sorted(stations, key=lambda s: s['order'])
    # each station's point on the route: the first close pass after the one before
    idx, start = {}, 0
    for s in st:
        dd = np.hypot(pts[start:, 0] - s['anchor_x'], pts[start:, 1] - s['anchor_y'])
        near = np.nonzero(dd < 6)[0]
        k = start + (int(near[0] + np.argmin(dd[near[0]:near[0] + 200])) if len(near) else int(np.argmin(dd)))
        idx[s['order']] = start = k
    out = pts
    edits = [(a, b, None) for a, b in SMOOTH_BETWEEN] + [(a, b, w) for (a, b), w in ROUTE_VIA.items()]
    for a, b, via in sorted(edits, reverse=True):             # from the end, so indices hold
        i, j = idx[a], idx[b]
        p0, p3 = out[i], out[j]
        if via is None:
            t0 = out[i] - out[max(i - 12, 0)]; t0 /= np.hypot(*t0)
            t1 = out[min(j + 12, len(out) - 1)] - out[j]; t1 /= np.hypot(*t1)
            gap = math.dist(p0, p3)
            p1, p2 = p0 + t0 * gap * SMOOTH_PULL, p3 - t1 * gap * SMOOTH_PULL
            u = np.linspace(0, 1, 80)[:, None]
            curve = (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u * u * p2 + u ** 3 * p3
        else:
            curve = catmull([p0] + [np.array(w, float) for w in via] + [p3])
        out = np.vstack([out[:i], curve, out[j + 1:]])
    return K.d_smooth(out, False, 2.0)


def group(svg, name):
    """(start, end) of <g id="name"> … its matching </g>."""
    i = svg.find(f'<g id="{name}">')
    if i < 0:
        raise SystemExit(f'No <g id="{name}"> in the plate.')
    depth = 0
    for m in re.finditer(r'<g\b|</g>', svg[i:]):
        depth += 1 if m.group() == '<g' else -1
        if depth == 0:
            return i, i + m.end()
    raise SystemExit(f'Unbalanced <g id="{name}">.')


def main():
    out = {}
    for theme in ('dark', 'light'):
        svg = (ART / f'range-{theme}.svg').read_text()
        a, b = group(svg, 'Route')
        route = svg[a:b]
        paths = re.findall(r'<path d="([^"]+)"[^>]*stroke="(#[0-9A-Fa-f]{6})"', route)
        if len(paths) != 2:
            raise SystemExit(f'Expected a casing and a line in the {theme} route, found {len(paths)}.')
        (d, casing), (d2, line) = paths
        if d != d2:
            raise SystemExit('The route casing and line differ in shape.')
        a2, b2 = group(svg, 'Stations')
        st = svg[a2:b2]
        leader = re.search(r'<path d="M[^"]+" stroke="(#[0-9A-Fa-f]{6})"', st).group(1)
        fill, ring = re.search(r'r="13\.0" fill="(#[0-9A-Fa-f]{6})" stroke="(#[0-9A-Fa-f]{6})"', st).groups()
        text = re.search(r'font-size="13" fill="(#[0-9A-Fa-f]{6})"', st).group(1)
        sky = re.findall(r'<stop offset="[01]" stop-color="(#[0-9A-Fa-f]{6})"/>', svg[:2000])[:2]
        if 'd' in out and out['d'] != d:
            raise SystemExit('The dark and light routes differ in shape.')
        out['d'] = d
        out[theme] = dict(casing=casing, line=line, leader=leader, fill=fill, ring=ring, text=text, sky=sky)
        # the plate without them: same file otherwise, byte for byte
        lo, hi = sorted([(a, b), (a2, b2)])
        bare = svg[:lo[0]] + svg[lo[1]:hi[0]] + svg[hi[1]:]
        for pat in DROP:
            bare, n = re.subn(pat, '', bare)
            if not n:
                raise SystemExit(f'Nothing on the {theme} plate matched {pat!r}.')
        (ART / f'range-{theme}-bare.svg').write_text(bare)
        print(f'art/range-{theme}-bare.svg  ({len(svg) - len(bare)} bytes of route and stations removed)')
    stations = json.loads((ART / 'stations.json').read_text())['stations']
    out['d'] = smooth_route(out['d'], stations)
    (ART / 'route.json').write_text(json.dumps(out))
    print('art/route.json')


if __name__ == '__main__':
    main()
