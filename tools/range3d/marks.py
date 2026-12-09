"""
People and animals on the clips, from the Noun Project library.

A clip stands its people and animals upright on the ground, facing the reader,
as billboards: the ground is built in the projection, the things that are read
rather than seen are not. Until now each was drawn here by hand. This module
places a library silhouette instead, by *role* — a walker, a trekker, a gaur —
scaled to the role's size, standing on its point, turned to face either way,
with a contact shadow and a thin halo so it holds against snow as well as
forest.

A role draws on one or more *slots* in tools/noun-icons.json; a slot names the
Noun Project icon chosen for it and carries its credit. Slots are filled when
an icon is chosen (`python3 tools/noun.py use SLOT ID "note"`), never while
drawing, so parallel renders only ever read the manifest.

Icons are on by default, and on the page, since 8 October 2026.
`--no-icons` (or MRI_ICONS=0) draws the hand-drawn marks instead. Two licence
questions to Noun Project were still open when they went on — whether an icon
may be modified, and whether finished artwork carrying icon geometry may sit in
a public repository. The icon files live in the git-ignored cache; where a slot
or its file is missing, mark() returns None and the caller draws the old mark,
so a fresh clone of this repository still renders, with the drawn marks.

The set (October 2026): people by Gan Khoon Lay (leremy), one hand for every
human role; animals from izwarm's Mammal Glyph set, yaks from AmethystStudio
(izwarm has none); falcons from prosymbols' Eagles Glyph set. The weather mast
and the snow stakes stay drawn: the library has no stake at all, and its
weather stations are instrument close-ups that do not read as a field station
standing in a landscape.
"""
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))   # tools/
import noun as N                                                             # noqa: E402
import iconkit as KIT                                                        # noqa: E402

ENABLED = not ('--no-icons' in sys.argv or os.environ.get('MRI_ICONS') == '0')

# role -> (slots, height as a share of a standing person, palette key)
# Heights are of the icon's whole silhouette, props included — adjust sizes here.
# The plate draws its marks at its own sizes (height=), using the same roles.
ROLES = {
    'walker':  (('walker/1', 'walker/2', 'walker/3'), 1.00, 'figure'),
    'trekker': (('trekker/1', 'trekker/2'), 1.02, 'figure'),
    'standing': (('trekker/3',), 1.02, 'figure'),
    'painter': (('painter',), 1.10, 'figure'),
    'planter': (('planter',), 0.62, 'figure'),
    'gaur':    (('gaur',), 0.92, 'animal'),
    'cattle':  (('cattle/1', 'cattle/2'), 0.84, 'animal'),
    'buffalo': (('buffalo',), 0.78, 'animal'),
    'elephant': (('elephant',), 1.40, 'animal'),
    'llama':   (('llama',), 1.00, 'animal'),
    'yak':     (('yak/1', 'yak/2'), 0.90, 'yak'),
    'falcon':  (tuple('falcon/%d' % i for i in range(1, 10)), 1.0, 'ink'),
    # figure 6, Kilimanjaro (kili.py): Amboseli's wildlife from the same izwarm
    # Mammal Glyph set, one wading bird, kareemov's acacias, a pump and a hut
    'zebra':   (('zebra',), 0.86, 'animal'),
    'wildebeest': (('wildebeest',), 0.86, 'animal'),
    'hippo':   (('hippo',), 0.62, 'animal'),
    'egret':   (('egret',), 0.70, 'light'),
    'acacia':  (('acacia/1', 'acacia/2'), 2.6, 'treeBody'),
    'pump':    (('pump',), 0.95, 'ink'),
    'hut':     (('hut',), 1.15, 'wallLit'),
    'manyatta': (('manyatta',), 0.62, 'thatch'),
    'plane':   (('plane',), 0.75, 'ink'),
    'watcher': (('binoculars',), 1.0, 'figure'),
    # the ready stories' clips (storyclips.py, Nov 2026): Gan Khoon Lay's farm
    # and garden figures, the same hand as every person above, and two more of
    # Izwar Muis's Mammal Glyph animals
    'woman': (('woman',), 1.0, 'figure'),
    'gardener': (('gardener',), 1.0, 'figure'),
    'digger': (('digger',), 1.0, 'figure'),
    'grower': (('grower',), 1.0, 'figure'),
    'goat': (('goat',), 0.6, 'animal'),
    'horse': (('horse',), 1.0, 'animal'),
    # the second batch of final texts (storyclips2.py, Dec 2026): the same two
    # hands again, and one survey drone, which neither of them has drawn
    'leaver': (('leaver',), 1.0, 'figure'),
    'backpacker': (('backpacker',), 1.04, 'figure'),
    'family': (('family',), 1.0, 'figure'),
    'fodder': (('fodder',), 1.05, 'figure'),
    'photographer': (('taking-picture',), 0.72, 'figure'),
    'notes': (('notes',), 1.0, 'figure'),
    'elder': (('elder',), 0.92, 'figure'),          # bent over a cane (story 8, stop 10) — adjust size here
    'mapreader': (('mapreader',), 1.0, 'figure'),
    'picker': (('picker',), 1.04, 'figure'),
    'spade': (('spade',), 1.0, 'figure'),
    'villager': (('walker/2',), 1.0, 'figure'),      # the walking woman alone, for a group of women
    'drone': (('drone',), 0.5, 'figure'),
    'fish': (('fish',), 0.6, 'waterLine'),
    'child': (('child',), 0.74, 'figure'),            # arms up, so its head reaches about 0.55
    'ibex': (('ibex',), 0.84, 'animal'),
    'marmot': (('marmot/1', 'marmot/2'), 0.40, 'animal'),
    'eagle': (('eagle',), 0.62, 'ink'),
    'satellite': (('satellite',), 1.05, 'ink'),
    # the third batch (storyclips3.py, Dec 2026): Sinai's camel, from the same
    # Mammal Glyph set as the goat
    'camel': (('camel',), 1.15, 'animal'),
}
# How much larger than true scale the library marks are drawn. At true scale a
# person on a clip is 38 px of an 1800 px drawing, which the page shows at a
# third of that: correct, and too small to see. The marks are read rather than
# measured, so they are exaggerated, as the motifs already are. One knob for
# the clips, one for the plate (chosen 8 Oct 2026 from tests at 1, 1.6 and
# 2.2); MRI_ICON_SCALE / MRI_PLATE_ICON_SCALE override them for a test render
# — adjust here.
EXAG = float(os.environ.get('MRI_ICON_SCALE', '2.4'))
EXAG_PLATE = float(os.environ.get('MRI_PLATE_ICON_SCALE', '2.2'))
HALO = 0.8          # px of halo outside the silhouette, in the paper colour — adjust here
HALO_OPACITY = 0.8  # — adjust here
SHADOW = 0.42       # opacity of the contact shadow — adjust here
# Which way each icon faces as drawn, for callers that say which way an animal
# should face rather than whether to mirror it. Anything not listed faces right.
FACES_LEFT = {'yak/1', 'yak/2'}

_geo = {}


def _geometry(slot):
    """(inner markup, bounds) for a slot, or None if it is not chosen or not cached."""
    if slot in _geo:
        return _geo[slot]
    ent = N.manifest().get(slot)
    f = N.CACHE / 'svg' / ('%s.svg' % ent['id']) if ent else None
    if not f or not f.exists():
        _geo[slot] = None
        return None
    _, inner = N.normalise(f.read_text())
    pts = [p for d in re.findall(r'<path[^>]*\sd="([^"]+)"', inner)
           for _, ps in KIT._walk(d) for p in ps]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    _geo[slot] = (inner, (min(xs), min(ys), max(xs), max(ys)))
    return _geo[slot]


_solid = {}


def _silhouette(slot):
    """The icon reduced to its outline: every subpath that lies inside another
    one (the ear, the fold of a leg, an eye — the holes that carry the
    drawing's detail) is dropped, leaving a plain silhouette that reads at a
    small size."""
    if slot in _solid:
        return _solid[slot]
    ent = N.manifest().get(slot)
    _, inner = N.normalise((N.CACHE / 'svg' / ('%s.svg' % ent['id'])).read_text())
    subs = [(d, pts) for path in re.findall(r'<path[^>]*\sd="([^"]+)"', inner)
            for d, pts in KIT._walk(path) if len(pts) > 2]
    boxes = [(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
             for _, pts in subs]
    def inside(a, b):
        return a != b and a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]
    keep = [d for (d, _), bx in zip(subs, boxes) if not any(inside(bx, o) for o in boxes)]
    _solid[slot] = '<path d="%s"/>' % ' '.join(keep)
    return _solid[slot]


def available(role):
    return ENABLED and any(_geometry(s) for s in ROLES[role][0])


def mark(role, x, y, P, person_h, flip=False, pick=None, anchor='bottom', shadow=True,
         scale=1.0, colour=None, opacity=1.0, width=None, halo=True, height=None,
         halo_colour=None, halo_opacity=None, face=None, exag=None, solid=False):
    """The silhouette for `role` standing on (x, y), or None to fall back.

    person_h is the height of a standing person at this spot, in px; the role's
    own share of it sets the icon's height. pick chooses among the role's
    variants (by index, wrapped); left to itself it varies with position, so a
    group is a group of different people without the caller saying so.
    width, when given, sizes by width instead — a bird is known by its span;
    height sets the height outright, as the plate does at its own scale.
    halo is True for the standard halo, a number for a halo of that many px,
    or False. face=+1/-1 asks for an animal facing right/left, whichever way
    its icon happens to be drawn; it overrides flip. exag is the exaggeration
    over true scale, EXAG unless the caller (the plate) says otherwise."""
    if not ENABLED:
        return None
    slots, share, key = ROLES[role]
    ok = [s for s in slots if _geometry(s)]
    if not ok:
        return None
    i = (int(abs(x) / 7) if pick is None else pick) % len(ok)
    inner, (x0, y0, x1, y1) = _geometry(ok[i])
    if solid:                                  # outline only, inner detail dropped
        inner = _silhouette(ok[i])
    if face is not None:
        flip = (face < 0) != (ok[i] in FACES_LEFT)
    ex = EXAG if exag is None else exag
    h = (height if height else person_h * share * scale) * ex
    s = width * ex / max(x1 - x0, 1e-6) if width else h / max(y1 - y0, 1e-6)
    w = (x1 - x0) * s
    cx = (x0 + x1) / 2
    ty = y - (y1 if anchor == 'bottom' else (y0 + y1) / 2) * s
    tf = ('translate(%.2f %.2f) scale(%.5f %.5f)' % (x + cx * s, ty, -s, s) if flip else
          'translate(%.2f %.2f) scale(%.5f)' % (x - cx * s, ty, s))
    col = colour or P[key]
    out = []
    if shadow and anchor == 'bottom':
        rx = w * (0.30 if key == 'figure' else 0.42)
        out.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s" fill-opacity="%.2f"/>'
                   % (x, y, rx, rx * 0.30, P['shade'], SHADOW))
    # the halo is a stroke drawn behind the fill (paint-order), so the
    # silhouette keeps its own shape; its width is set in the icon's units
    op = '' if opacity >= 1 else ' opacity="%.2f"' % opacity
    if halo:
        hw = HALO if halo is True else float(halo)
        out.append('<g transform="%s" fill="%s" stroke="%s" stroke-width="%.3f" stroke-opacity="%.2f" '
                   'stroke-linejoin="round" paint-order="stroke"%s>%s</g>'
                   % (tf, col, halo_colour or P['paper'], 2 * hw / s,
                      HALO_OPACITY if halo_opacity is None else halo_opacity, op, inner))
    else:
        out.append('<g transform="%s" fill="%s"%s>%s</g>' % (tf, col, op, inner))
    return ''.join(out)


def size(role, person_h, pick=0, height=None, exag=None):
    """(width, height) in px that mark() would give, for spacing a group."""
    slots, share, _ = ROLES[role]
    ok = [s for s in slots if _geometry(s)]
    if not ok:
        return person_h * 0.5, person_h
    _, (x0, y0, x1, y1) = _geometry(ok[pick % len(ok)])
    h = (height if height else person_h * share) * (EXAG if exag is None else exag)
    return (x1 - x0) * h / (y1 - y0), h
