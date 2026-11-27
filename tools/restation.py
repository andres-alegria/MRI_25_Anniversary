#!/usr/bin/env python3
"""
Redraw the plate's route and numbered stations from story.STATIONS, without
re-rendering the landscape.

The route and the stations are the only parts of the plate that depend on the
stations' places and climbing order (tools/range3d/story.py, STATIONS). When
those change, this replaces the Route and Stations layers of
art/range-dark.svg and art/range-light.svg with layers drawn by the plate's
own code (story.story_route, same terrain, same camera), and writes where the
stations now are:

    art/stations.json                  the copy the page reads
    art/range-<theme>-stations.json    the render's by-products (git-ignored)

Then rebuild what is cut from the plates:

    python3 tools/restation.py
    python3 tools/make-ascent-art.py
    python3 tools/make-plate-js.py

--check draws the layers without writing anything and says whether they match
the plates byte for byte, which they do while STATIONS is unchanged: the proof
that this redraws exactly what the full render would.
"""
import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / 'art'
sys.path.insert(0, str(ROOT / 'tools' / 'range3d'))
import terrain as T                                                  # noqa: E402
import view as V                                                     # noqa: E402
import landcover as LC                                               # noqa: E402
import svgkit as K                                                   # noqa: E402
import story as ST                                                   # noqa: E402
import render as R                                                   # noqa: E402

LAYERS = ('Route', 'Stations')


def group_span(svg, name):
    """Start and end of <g id="name"> … its matching </g>."""
    start = svg.index(f'<g id="{name}">')
    depth, i = 0, start
    for m in re.compile(r'<g[\s>]|</g>').finditer(svg, start):
        depth += 1 if m.group(0) != '</g>' else -1
        if depth == 0:
            return start, m.end()
    raise ValueError(f'unclosed group {name}')


def main():
    check = '--check' in sys.argv
    w = T.build()
    H = w['H']
    V.fit(H)
    L = LC.classify(w)
    G = V.GBuffer(H)
    dark = copy.deepcopy(R.PAL)
    light = dict(dark, **R.PAL_LIGHT)
    same = True
    for theme, pal in (('dark', dark), ('light', light)):
        doc = K.Doc(V.W, V.H_PX, pal['sky1'])
        stations = ST.story_route(doc, G, H, L, pal)
        path = ART / f'range-{theme}.svg'
        svg = path.read_text()
        for name in LAYERS:
            new = f'<g id="{name}">' + ''.join(doc.layer(name)) + '</g>'
            a, b = group_span(svg, name)
            if svg[a:b] != new:
                same = False
                print(f'{theme}: {name} differs ({b - a} -> {len(new)} chars)')
            svg = svg[:a] + new + svg[b:]
        if not check:
            path.write_text(svg)
            table = dict(width=V.W, height=V.H_PX, stations=stations)
            (ART / f'range-{theme}-stations.json').write_text(json.dumps(table, indent=1))
            if theme == 'dark':
                (ART / 'stations.json').write_text(json.dumps(table, indent=1))
    if check:
        print('the plates already carry these stations' if same else 'the plates differ from STATIONS')
    else:
        print('wrote art/range-dark.svg, art/range-light.svg and art/stations.json')


if __name__ == '__main__':
    main()
