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
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'art'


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
        (ART / f'range-{theme}-bare.svg').write_text(bare)
        print(f'art/range-{theme}-bare.svg  ({len(svg) - len(bare)} bytes of route and stations removed)')
    (ART / 'route.json').write_text(json.dumps(out))
    print('art/route.json')


if __name__ == '__main__':
    main()
