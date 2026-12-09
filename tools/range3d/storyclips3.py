"""
Zoom clips for the third batch of final texts (December 2026), and the last one (stop 10).

As in storyclips2.py, each clip shapes its own ground inside its window and
draws what its story is about. Numbers are the stories' own; the stop on the
journey follows in brackets.

    16 (stop 1)   Landslides and settlements   a Himalayan valley seen as a satellite
                                               sees it: a town filling the valley floor,
                                               houses along the road, fresh and old
                                               landslide scars on the slope above, and
                                               the satellite overhead
    11 (stop 9)   Walking Mount Sinai          a dry granite wadi: walled orchards on
                                               its floor, the monastery, the path up to
                                               the summit chapel, small new dams on the
                                               bare rock above the orchards
    25 (stop 15)  Mountain permafrost          a rock peak whose flank has collapsed: the
                                               avalanche track, the village half buried,
                                               the lake the debris dammed, a rock glacier
                                               and the instruments that watch the slope
    24 (stop 16)  Mountain snow                one slope from the reservoir and the town
                                               to the summit observatory, the snowline
                                               across it, stakes and a snow pit at the
                                               snowline, the satellite that maps it
    15 (stop 24)  When war reaches the         rounded Carpathian ridges: the village with
                  mountains                    its woodpiles, a wind farm being built on the
                                               high meadow, people meeting at the border
    20 (stop 25)  A place in the text          a glacier lake behind its moraine, the
                                               outlet cut to lower it, the warning siren in
                                               the village below, a meeting on the knoll
                                               under prayer flags
     8 (stop 10)  Beyond mainstream adaptation the national park's broadleaf forest behind
                                               its straight boundary, the Tembo farming every
                                               slope below with their village, and on the
                                               leftover strip at the forest edge the Batwa's
                                               dome huts and the interview (9 Dec 2026)

    python3 storyclips3.py 25 OUT.svg [--light]
    python3 storyclips3.py all OUTDIR [--light]     story-NN-theme.svg

The rules and the checks are storyclips.py's: nothing stands on a tree, in a
stream or against the sky, and every render is audited.
"""
import json
import os
import sys

import numpy as np

import terrain as T
import view as V
import landcover as LC
import svgkit as K
import features as F
import render as R
import marks as MK
import zoom as Z
import storyclips as S
import storyclips2 as S2
from storyclips import (at, ij, visible, downhill, mark_near, tree_items, emit_trees, stream, polyline_mask,
                        slope_of, height_t, house, houses, trail, tussocks, block)
from storyclips2 import shape, soft, screen_path, tinted, lane, ruin, wall_line, flags, bus, cracks, on_ice

f1 = K.f1
P = R.PAL
ICON = Z.ICON
FIG = Z.FIG

# window of the world (for the fine relief and the rock on the cut faces) and
# vertical exaggeration — adjust a story's framing here
S.CLIPS.update({
    16: dict(x0=0.080, y0=0.180, size=0.22, ve=0.85, title='Landslides and settlements from space'),
    11: dict(x0=0.640, y0=0.200, size=0.20, ve=0.85, title='Walking Mount Sinai'),
    25: dict(x0=0.420, y0=0.620, size=0.22, ve=0.85, title='Mountain permafrost'),
    24: dict(x0=0.300, y0=0.560, size=0.22, ve=0.80, title='Mountain snow', relief=1.2),
    15: dict(x0=0.050, y0=0.420, size=0.22, ve=0.85, title='When war reaches the mountains'),
    20: dict(x0=0.480, y0=0.560, size=0.22, ve=0.80, title='A place in the text'),
})


# ---------------------------------------------------------------------------
# the view's own axes: across (a, left to right on screen) and depth (d, from
# the front corner back). Layouts below are written in these, so "behind the
# town" means a larger d whatever the block's turn.
# ---------------------------------------------------------------------------
def from_view(a, d):
    c, s = np.cos(V.THETA), np.sin(V.THETA)
    return np.stack([np.asarray(a) * c + np.asarray(d) * s, -np.asarray(a) * s + np.asarray(d) * c], -1)


def vpts(pts):
    """A list of (a, d) as world points, cut to the block."""
    w = from_view(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
    return w


def inside(p, m=0.004):
    p = np.asarray(p, float)
    return p[(p[:, 0] > m) & (p[:, 0] < 1 - m) & (p[:, 1] > m) & (p[:, 1] < 1 - m)]


def vline(pts, m=0.004, smooth=0):
    """A line given in (across, depth), made dense first and then cut to the
    block, so a river or road runs right to the block's edge."""
    p = F.densify(np.asarray(pts, float), 0.004)
    w = inside(from_view(p[:, 0], p[:, 1]), m)
    return smooth_line(w, smooth) if smooth and len(w) > smooth else w


def smooth_line(pts, n=9):
    p = F.densify(np.asarray(pts, float), 0.004)
    if len(p) < n:
        return p
    k = np.ones(n) / n
    q = np.stack([np.convolve(np.pad(p[:, i], n // 2, mode='edge'), k, 'valid') for i in (0, 1)], 1)
    q[0], q[-1] = p[0], p[-1]
    return q


def sky_mark(sc, role, x, y, k=1.0):
    """A library mark in the sky, at screen px (x, y)."""
    svg = MK.mark(role, x, y, P, FIG, anchor='centre', shadow=False, halo=False, scale=k)
    if svg:
        sc.doc.layer('People-animals').append(svg)


def town(sc, cond, step=0.040, lo=4.5, hi=10.0):
    """Close-set flat-roofed houses of a few storeys on a grid over `cond`,
    built one beside the other as in story 14's town, drawn back to front."""
    H, rng = sc.H, sc.rng
    cols = [P['roof'], P['awning2'], P['concrete'], P['wallLit'], P['metalRoof'], P['sapling'], P['whitewash']]
    c, s = np.cos(V.THETA), np.sin(V.THETA)
    out = []
    for aa in np.arange(-0.6, 0.9, step):                 # a grid in the view's own axes, so the rows run across the picture
        for dd in np.arange(0.0, 1.4, step * 0.62):
            x, y = aa * c + dd * s + rng.normal(0, 0.003), -aa * s + dd * c + rng.normal(0, 0.003)
            if not (0.05 < x < 0.95 and 0.05 < y < 0.95) or not cond[ij(H, x, y)]:
                continue
            if not visible(sc.G, H, x, y) or sc.wet(x, y, 0.020):
                continue
            q = at(H, x, y)
            w, d, h = (4.9 + rng.random()) * ICON, (4.0 + rng.random()) * ICON, (lo + (hi - lo) * rng.random()) * ICON
            out.append((q[1], q, w, d, h, cols[int(rng.integers(len(cols)))], x, y))
    lay = sc.doc.layer('Settlements')
    for _, q, w, d, h, c_, x, y in sorted(out, key=lambda o: o[0]):
        lay.append(Z.tower_p(q[0], q[1], w, d, h, dict(P, wallLit=F.mix(c_, P['wallLit'], 0.45),
                                                        wallShade=F.mix(c_, P['shade'], 0.42), roofFlat=P['roofFlat'])))
        sc.claim(Z.house_box(q[0], q[1], w, d, h), 'town house', x, y, *q)


def boulders(sc, cond, n=60, k=1.0, col=None):
    """Blocks of rock lying on the ground: debris."""
    H, G, rng = sc.H, sc.G, sc.rng
    js, is_ = np.nonzero(cond)
    if not len(js):
        return
    N = H.shape[0] - 1
    g = ''
    for i in rng.permutation(len(js))[:n]:
        x, y = is_[i] / N, js[i] / N
        if not visible(G, H, x, y, 1):
            continue
        q = at(H, x, y)
        r = (2.4 + 3.4 * rng.random()) * k
        g += (f'M{f1(q[0] - r)} {f1(q[1])}l{f1(r * 0.4)} {f1(-r * 0.9)}l{f1(r * 1.1)} {f1(-r * 0.25)}'
              f'l{f1(r * 0.5)} {f1(r * 1.15)}Z')
    sc.doc.layer('Fields').append(f'<path d="{g}" fill="{col or P["wasteTop"]}" stroke="{P["shade"]}" stroke-width="0.7" stroke-opacity="0.7"/>')


# ===========================================================================
# 16 (stop 1) · How satellite data reveal three decades of change in
# Himalayan landslides and settlements
# ===========================================================================
FOOT_16 = 0.50                                              # depth where the valley floor meets the slope — adjust here
RIVER_16 = [(-0.40, 0.30), (-0.20, 0.24), (0.02, 0.20), (0.25, 0.24), (0.50, 0.17), (0.80, 0.24), (1.00, 0.20)]
TOWN_16 = (0.17, 0.355, 0.30, 0.095)                       # across, depth, half across, half deep — adjust here
# the landslides: across, top, bottom (depth), half-width, fresh or grown over again — adjust here
SLIDES_16 = [(-0.20, 0.80, FOOT_16 + 0.01, 0.040, True),
             (0.04, 0.76, FOOT_16 - 0.005, 0.044, True),    # its fan reaches the town's back street
             (0.30, 0.84, FOOT_16 + 0.04, 0.036, False),
             (0.55, 0.80, FOOT_16 + 0.01, 0.036, True)]     # across the road's hairpins
ROAD_16 = [(-0.32, 0.47), (-0.05, 0.465), (0.25, 0.47), (0.47, 0.49), (0.64, 0.56), (0.45, 0.63), (0.62, 0.70),
           (0.46, 0.765), (0.38, 0.80)]
HAMLET_16 = (0.33, 0.83)
SATELLITE_16 = (300, 300)                                   # px on the drawing — adjust here


def slide_masks(a, d, slides, noise):
    scar, fan, old = (np.zeros(a.shape, bool) for _ in range(3))
    for (a0, top, bot, hw, fresh) in slides:
        f = np.clip((d - bot) / (top - bot), 0, 1)                 # 0 at the toe, 1 at the head
        # a narrow chute below, a wide bowl at the head, its scarp rounded
        w = hw * (0.45 + 0.55 * np.sqrt(f)) * (1 + 0.20 * noise)
        c = a0 + 0.010 * np.sin(28 * d + 3 * a0)
        r = top - 0.03
        m = (np.abs(a - c) < w) & (d > bot) & ((d < r) | (((a - c) / w) ** 2 + ((d - r) / 0.03) ** 2 < 1))
        fn = ((a - a0) / (hw * 2.4)) ** 2 + ((d - bot) / 0.055) ** 2 < 1 + 0.6 * noise
        fn &= d < bot + 0.02
        if fresh:
            scar |= m; fan |= fn
        else:
            old |= m | fn
    return scar, fan, old


def landslides(rng):
    hold = {}
    size = S.CLIPS[16]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 2.6 + 7, Y * 2.6, 5, seed=161)
        foot = FOOT_16 + 0.03 * np.sin(5.0 * a + 0.4)
        e = np.clip((d - foot) / 0.86, 0, 1)
        H = 1050 + 30 * d + 2500 * e ** 1.08 * (0.70 + 0.48 * ribs)
        noise = T.fbm(X * 6, Y * 6, 3, seed=162)
        scar, fan, old = slide_masks(a, d, SLIDES_16, noise)
        H = H - 34 * T.blur(scar.astype(float), 3) + 10 * T.blur(fan.astype(float), 3)
        # the lower slope cut into terraces, as these hills are
        step = 30.0
        bench = np.floor(H / step) * step + 0.2 * (H - np.floor(H / step) * step)
        tz = T.blur(((e > 0.015) & (e < 0.20)).astype(float), 4)
        H = H * (1 - tz) + bench * tz
        H = shape(wc, Lc, H, size, rough=0.45, seed=16)
        t, lo, hi = height_t(H)
        cls = np.full(H.shape, LC.FIELD, np.int8)
        cls[e > 0.012] = LC.TERRACE
        cls[(e + 0.06 * noise > 0.20)] = LC.FOREST
        cls[(e + 0.08 * noise > 0.56)] = LC.ALPINE
        cls[(e + 0.06 * noise + 0.15 * (0.5 - ribs) > 0.72)] = LC.ROCK
        cls[(e + 0.06 * noise + 0.20 * (0.5 - ribs) > 0.80)] = LC.SNOW
        tn = ((a - TOWN_16[0]) / TOWN_16[2]) ** 2 + ((d - TOWN_16[1]) / TOWN_16[3]) ** 2 < 1 + 0.4 * noise
        cls[soft(tn, 2)] = LC.TOWN
        cls[soft(old, 2)] = LC.ALPINE                            # an old scar, grassed over again
        cls[soft(fan, 2)] = LC.SCREE
        cls[soft(scar, 2)] = LC.DRYROCK                          # fresh: the bare ground the satellite sees
        hold.update(a=a, d=d, e=e, scar=scar, fan=fan, town=tn)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(16, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.62, v_range=(-0.3, 1.3))
    Z.terraces_clip(doc, G, H, Lc, step=30)
    tree_items(sc, {LC.FOREST: 0.9}, step=0.032, conifer=lambda z: z > float(np.percentile(H, 80)))
    tree_items(sc, {LC.ALPINE: 0.30}, step=0.030, scale=1.6, shrub=True)
    stream(sc, vline(RIVER_16, smooth=9), 4.0, 6.0)
    road = vline(ROAD_16, 0.01)
    lane(sc, road)
    boulders(sc, hold['fan'] | hold['scar'], n=90)
    town(sc, (cls == LC.TOWN), step=0.036)
    # houses strung along the road, up the hairpins to the hamlet on the spur
    roofs = [P['metalRoof'], P['roof'], P['awning3']]
    for i, (aa, dd) in enumerate(((0.40, 0.505), (0.50, 0.525), (0.60, 0.665), (0.28, 0.835), (0.36, 0.85), (0.33, 0.885))):
        x, y = from_view(aa, dd)
        if visible(G, H, x, y) and sc.clear(Z.house_box(*at(H, x, y), 6 * 1.5 * ICON, 4.6 * 1.5 * ICON, 3.8 * 1.5 * ICON), pad=2):
            house(sc, x, y, 5.6, 4.4, 3.6, 'gable', dict(roof=roofs[i % 3]))
    bx, by = from_view(-0.12, 0.465)
    bus(sc, bx, by)
    # people checking on the ground what the satellite showed: one at the
    # newest scar's foot with a map, one taking notes
    for (aa, dd, role, fl) in ((-0.13, FOOT_16 - 0.025, 'mapreader', True), (0.63, 0.60, 'notes', False),
                               (0.10, FOOT_16 - 0.02, 'digger', False)):   # clearing the fan off the back street
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, cond=~np.isin(cls, [LC.WATER]), spread=0.006, flip=fl)
    sky_mark(sc, 'satellite', *SATELLITE_16)
    emit_trees(sc)
    return doc, sc


# ===========================================================================
# 11 (stop 9) · Walking Mount Sinai
# ===========================================================================
WADI_11 = lambda d: 0.16 + 0.07 * np.sin(3.1 * d + 0.5)    # the wadi's line, across, by depth — adjust its course here
FLOOR_11 = lambda d: 0.060 + 0.020 * np.sin(5.0 * d)       # half its floor's width
SUMMIT_11 = (0.20, 1.12)                                   # the summit — adjust here
CHAPEL_11 = (0.21, 1.04)                                   # the chapel and the path's end: just below the summit, so the
                                                           # whole building stands against the land, not the sky — adjust here
KNOB_11 = (-0.30, 0.98)                                    # the second summit, behind the wadi's left wall
MONASTERY_11 = (0.10, 0.36)
ORCHARDS_11 = [(0.47, 0.075, 0.050), (0.61, 0.070, 0.048), (0.75, 0.062, 0.045)]   # depth, half across, half deep
PATH_11 = [(0.20, 0.36), (0.25, 0.50), (0.255, 0.66), (0.33, 0.76), (0.22, 0.83), (0.34, 0.90), (0.21, 0.97),
           (0.31, 1.00), CHAPEL_11]
DAMS_11 = [0.86, 0.92, 0.98]                               # small new dams across the dry bed above the orchards (depth)


def sinai(rng):
    hold = {}
    size = S.CLIPS[11]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        c = WADI_11(d)
        half = FLOOR_11(d)
        off = np.clip(np.abs(a - c) - half, 0, None)
        knobs = T.ridged(X * 3.8 + 2, Y * 3.8, 4, seed=111)       # granite: domes and knobs — adjust their size here
        floor = 1500 + 380 * np.clip(d, 0, 1.4) ** 1.3
        H = floor + 2500 * off ** 1.05 * (0.60 + 0.7 * knobs)
        for (sa, sd, hh, r) in ((*SUMMIT_11, 820, 0.30), (*KNOB_11, 700, 0.30)):
            H = H + hh * np.clip(1 - np.hypot(a - sa, (d - sd) * 1.2) / r, 0, 1) ** 1.6
        H = shape(wc, Lc, H, size, rough=0.55, seed=11)
        noise = T.fbm(X * 7, Y * 7, 3, seed=112)
        # all warm granite, a sandy floor: no grey rock, no forest — the desert's colours
        cls = np.full(H.shape, LC.DRYROCK, np.int8)
        cls[off <= 0.0 + 0.006 * noise] = LC.DRY                  # the wadi's sandy floor
        orch = np.zeros(H.shape, bool)
        for (od, hu, hv) in ORCHARDS_11:
            orch |= (np.abs(a - WADI_11(od)) < hu) & (np.abs(d - od) < hv)
        cls[orch] = LC.FIELD                                       # irrigated ground inside the walls
        hold.update(a=a, d=d, off=off, orch=orch)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(11, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    a, d = hold['a'], hold['d']
    # the dry bed down the wadi: sand and pebbles, water only after a storm
    bed = vline([(WADI_11(dd) - 0.4 * FLOOR_11(dd), dd) for dd in np.linspace(1.2, -0.2, 60)])
    lay = doc.layer('Streams')
    for r in Z.draped(G, H, bed, 1):
        lay.append(f'<path d="{K.d_smooth(r, False, 1.2)}" fill="none" stroke="{P["alluvium"]}" stroke-width="5" '
                   f'stroke-opacity="0.85" stroke-linecap="round" stroke-dasharray="2 4"/>')
    # boulders fallen from the walls, along their foot
    boulders(sc, (hold['off'] > 0.004) & (hold['off'] < 0.03), n=80, k=1.1, col=P['dryrock'])
    # walled orchards: almond, apricot and olive trees inside dry-stone walls
    tree_items(sc, {LC.FIELD: 0.75}, step=0.019, scale=1.7, conifer=lambda z: False)
    for (od, hu, hv) in ORCHARDS_11:
        ring = [(WADI_11(od) - hu, od - hv), (WADI_11(od) + hu, od - hv), (WADI_11(od) + hu, od + hv),
                (WADI_11(od) - hu, od + hv), (WADI_11(od) - hu, od - hv)]
        wall_line(sc, vline(ring))
    # small new dams across the dry bed above the orchards: they hold the flash floods back
    for dd in DAMS_11:
        x, y = from_view(WADI_11(dd), dd)
        q = at(H, x, y)
        doc.layer('Infrastructure').append(Z.checkdam(q[0], q[1], 2.4))
        sc.claim((q[0] - 24, q[1] - 12, q[0] + 24, q[1] + 6), 'dam', x, y, *q)
    # the monastery: a walled compound, the church and its tower inside
    mx, my = from_view(*MONASTERY_11)
    fort = dict(wallLit=F.mix(P['dryrock'], P['wallLit'], 0.55), wallShade=F.mix(P['dryrock'], P['shade'], 0.45),
                roofFlat=F.mix(P['dryrock'], P['roofFlat'], 0.5))
    house(sc, mx, my, 14, 11, 5.2, 'flat', fort, what='monastery')
    house(sc, mx + 0.006, my + 0.012, 5.5, 3.2, 6.4, 'gable', dict(wallLit=P['whitewash'], wallShade=P['concrete'],
                                                                     roof=P['metalRoof']), what='church')
    house(sc, mx + 0.032, my - 0.006, 1.8, 1.8, 9.5, 'tower', dict(wallLit=P['whitewash'], wallShade=P['concrete'],
                                                                     roof=P['metalRoof']), what='bell tower')
    # the path up to the summit, and the chapel at its end; the path runs under the people, trees and buildings
    walk = vline(PATH_11, smooth=5)
    trail(sc, walk, col=P['whitewash'], layer='Streams')
    sx, sy = from_view(*CHAPEL_11)
    house(sc, sx, sy, 3.6, 2.6, 3.4, 'gable', dict(wallLit=P['whitewash'], wallShade=P['concrete'], roof=P['whitewash']),
          what='chapel')
    # a Jabaliya guide with his camel leading walkers up the path; more walkers higher up; a gardener; goats
    for (f, role, fl) in ((0.16, 'camel', False), (0.22, 'walker', False), (0.30, 'backpacker', False),
                          (0.58, 'trekker', False), (0.86, 'trekker', True)):
        p = walk[int(f * (len(walk) - 1))]
        mark_near(sc, role, p[0] + 0.010, p[1] - 0.008, spread=0.006, flip=fl, cond=cls != LC.FIELD)
    og = ORCHARDS_11[1]
    x, y = from_view(WADI_11(og[0]) - og[1] - 0.03, og[0])
    mark_near(sc, 'picker', x, y, spread=0.008, flip=False, cond=cls != LC.FIELD)
    for k in range(3):
        x, y = from_view(WADI_11(0.40) - 0.10 + 0.035 * k, 0.40 + 0.012 * k)
        mark_near(sc, 'goat', x, y, spread=0.008, flip=bool(k % 2), cond=cls != LC.FIELD)
    emit_trees(sc)
    return doc, sc


# ===========================================================================
# 25 (stop 15) · Mountain permafrost and the Blatten (2025) and Nepal (2026)
# catastrophes
# ===========================================================================
FOOT_25 = 0.56
PEAK_25 = (0.18, 1.12)                                      # the peak whose flank fell — adjust here
TRACK_25 = 0.18                                             # across: where the avalanche came down
DEPOSIT_25 = (0.24, 0.115)                                  # half across, half deep of the debris on the floor
LAKE_25 = (-0.12, 0.42, 0.095, 0.065)                       # the lake the debris dammed: across, depth, half sizes
VILLAGE_25 = [(0.44, 0.47), (0.50, 0.42), (0.56, 0.47), (0.62, 0.44)]    # the houses spared downstream
RUINS_25 = [(0.07, 0.46), (0.15, 0.41), (0.27, 0.47), (0.33, 0.40)]       # roofs and walls sticking out of the debris
ROCKGLACIER_25 = (0.47, 0.76)                               # the rock glacier creeping down the slope
SATELLITE_25 = (290, 290)


def blatten(rng):
    hold = {}
    size = S.CLIPS[25]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 3.0 + 1, Y * 3.0, 5, seed=251)
        foot = FOOT_25 + 0.03 * np.sin(4.0 * a)
        e = np.clip((d - foot) / 0.80, 0, 1)
        H = 1500 + 40 * d + 2400 * e ** 1.15 * (0.70 + 0.55 * ribs)
        pk = np.clip(1 - np.hypot(a - PEAK_25[0], (d - PEAK_25[1]) * 1.3) / 0.36, 0, 1)
        H = H + 1100 * pk ** 1.9
        noise = T.fbm(X * 6, Y * 6, 3, seed=252)
        # the track: from the glacier under the peak straight down to the floor, narrow above and wider below
        f = np.clip((d - foot) / 0.42, 0, 1)
        track = (np.abs(a - TRACK_25 - 0.015 * np.sin(14 * d)) < (0.042 - 0.027 * f) * (1 + 0.2 * noise)) & (d > foot - 0.04) & (d < foot + 0.42)
        # the deposit: a broad lobe across the valley floor
        dep = ((a - TRACK_25) / DEPOSIT_25[0]) ** 2 + ((d - foot + 0.08) / DEPOSIT_25[1]) ** 2 < 1 + 0.35 * noise
        dep &= d < foot + 0.03
        H = H - 50 * T.blur(track.astype(float), 3) * f + 40 * T.blur(dep.astype(float), 5)
        # a bench where the rock glacier lies, tilted to the left so the tongue runs across the picture
        # rather than straight at the viewer (where it would stand up like a pillar)
        ra, rd = ROCKGLACIER_25
        bench = np.clip(1 - np.hypot((a - ra) / 0.17, (d - rd) / 0.12), 0, 1)
        h0 = float(V.sample(H, *from_view(ra, rd)))
        w_ = T.smoothstep(0.0, 0.55, bench)
        H = H * (1 - w_) + (h0 + 250 * (d - rd) + 650 * (a - ra)) * w_
        lk = ((a - LAKE_25[0]) / LAKE_25[2]) ** 2 + ((d - LAKE_25[1]) / LAKE_25[3]) ** 2 < 1 + 0.5 * noise
        lk &= ~T.blur(dep.astype(float), 2).astype(bool) & (d < foot)
        H = shape(wc, Lc, H, size, rough=0.7, seed=25)
        if lk.any():
            H[lk] = float(np.quantile(H[lk], 0.35))
        Lc['slope'][:] = slope_of(H, size)
        sl = Lc['slope']
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[(e > 0.03) & (e + 0.07 * noise < 0.30)] = LC.FOREST
        cls[e + 0.06 * noise > 0.45] = LC.SCREE
        cls[(e + 0.05 * noise > 0.55) | (sl > 40)] = LC.ROCK
        cls[(e + 0.05 * noise + 0.2 * (0.5 - ribs) > 0.80) & (sl < 42)] = LC.SNOW
        gl = (np.abs(a - TRACK_25 + 0.02) < 0.16) & (d > foot + 0.36) & (d < foot + 0.50) & (sl < 52)
        cls[soft(gl & ~track, 2)] = LC.GLACIER                      # what is left of the glacier the rock fell onto
        cls[soft(track, 2)] = LC.DRYROCK                            # the track, the same debris all the way down
        cls[bench > 0.15] = LC.SCREE                                # the rock glacier's bench: bare debris above the trees
        cls[soft(dep, 3)] = LC.DRYROCK                              # the debris, brown
        cls[lk] = LC.WATER
        hold.update(a=a, d=d, e=e, track=track, dep=dep, lake=lk, bench=bench)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(25, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    tree_items(sc, {LC.FOREST: 0.9}, step=0.032, conifer=lambda z: True)
    # the river: into the lake from upstream, and on below the debris
    stream(sc, vline([(-0.40, 0.44), (-0.30, 0.43), (-0.22, 0.42)], smooth=5), 2.4, 3.0)
    stream(sc, vline([(0.44, 0.36), (0.58, 0.32), (0.75, 0.35), (1.0, 0.31)], smooth=7), 3.0, 4.4)
    boulders(sc, hold['dep'], n=160, k=1.3)
    boulders(sc, hold['track'], n=40, k=1.0, col=P['wasteTop'])
    rock_glacier(sc, from_view(*ROCKGLACIER_25), W=0.045, L=0.20)
    for (aa, dd) in RUINS_25:
        x, y = from_view(aa, dd)
        ruin(sc, x, y, h=2.2)                                  # half buried — adjust how much shows here
    for i, (aa, dd) in enumerate(VILLAGE_25):
        x, y = from_view(aa, dd)
        house(sc, x, y, 6.0, 5.0, 4.6, 'gable', dict(wallLit=P['benchLight'], wallShade=P['benchDark'],
                                                     roof=[P['roof'], P['metalRoof']][i % 2]))
    # the instruments: a station on the slope beside the scar, and the satellite whose radar measures the creep
    x, y = from_view(TRACK_25 - 0.17, FOOT_25 + 0.30)
    q = at(H, x, y)
    doc.layer('Infrastructure').append(Z.mast(q[0], q[1], 0.36 * ICON))
    sc.claim((q[0] - 6 * ICON, q[1] - 22 * ICON, q[0] + 6 * ICON, q[1]), 'monitoring station', x, y, *q)
    sky_mark(sc, 'satellite', *SATELLITE_25)
    for (aa, dd, role, fl) in ((0.64, FOOT_25 + 0.05, 'notes', True), (0.36, FOOT_25 + 0.06, 'mapreader', False)):
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, spread=0.008, flip=fl, cond=np.isin(cls, [LC.ALPINE, LC.SCREE]))
    emit_trees(sc)
    return doc, sc


def rock_glacier(sc, c, W=0.05, L=0.13):
    """A rock glacier: a blunt tongue of frozen debris creeping down the fall
    line, its surface ridged with arcs that bow downslope, ending in a steep
    dark front (story.py's drawing, at the clip's scale)."""
    H = sc.H
    lay = sc.doc.layer('Fields')
    gy_, gx_ = np.gradient(H)
    c = np.asarray(c, float)
    down = -np.array([V.sample(gx_, *c), V.sample(gy_, *c)], float)
    down /= np.hypot(*down)
    side = np.array([-down[1], down[0]])
    t = np.linspace(0, np.pi, 30)
    front = np.array([c + down * (L * 0.5 + 0.35 * L * np.sin(u)) + side * W * np.cos(u) for u in t])
    outline = np.vstack([[c - down * L * 0.5 + side * W * 0.85], front, [c - down * L * 0.5 - side * W * 0.85]])

    def scr(p, lift=6):
        z = V.sample(H, p[:, 0], p[:, 1]) + lift
        return np.stack(V.project(p[:, 0], p[:, 1], z), 1)
    lay.append(f'<path d="{K.d_smooth(scr(outline), True, 1.0)}" fill="{P["rockGlacier"]}" stroke="none"/>')
    lay.append(f'<path d="{K.d_smooth(scr(front), False, 1.0)}" fill="none" stroke="{P["rgFront"]}" stroke-width="4" stroke-linecap="round"/>')
    arcs = ''
    for k in range(6):
        f = -0.42 + k * 0.17
        arc = np.array([c + down * L * (f + 0.18 * np.sin(u)) + side * W * 0.88 * np.cos(u)
                        for u in np.linspace(0.25, np.pi - 0.25, 16)])
        arcs += K.d_smooth(scr(arc, 8), False, 1.0)
    lay.append(f'<path d="{arcs}" fill="none" stroke="{P["rgRidge"]}" stroke-width="1.8" stroke-opacity="0.7" stroke-linecap="round"/>')
    q = at(H, *c)
    sc.claim((q[0] - 60, q[1] - 30, q[0] + 60, q[1] + 30), 'rock glacier', None, None, *q)


# ===========================================================================
# 24 (stop 16) · Mountain snow: a dwindling water reservoir
# ===========================================================================
SUMMIT_24 = (0.20, 0.90)                                    # the summit and its observatory — adjust here
SNOWLINE_24 = 0.50                                          # share of the height where the snow begins — adjust here
RESERVOIR_24 = (-0.12, 0.34, 0.13, 0.07)
TOWN_24 = (0.32, 0.30)
STAKES_24 = [(0.06, 0.66), (0.11, 0.675), (0.16, 0.69), (0.21, 0.705)]
PIT_24 = (0.24, 0.76)
SATELLITE_24 = (300, 290)


def snow(rng):
    hold = {}
    size = S.CLIPS[24]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 2.4 + 9, Y * 2.4, 5, seed=241)
        r = np.hypot(a - SUMMIT_24[0], (d - SUMMIT_24[1]) * 1.05)
        cone = np.clip(1 - r / 0.90, 0, 1)
        H = 900 + 1800 * cone ** 1.45 * (0.78 + 0.38 * ribs) + 60 * d
        lk = ((a - RESERVOIR_24[0]) / RESERVOIR_24[2]) ** 2 + ((d - RESERVOIR_24[1]) / RESERVOIR_24[3]) ** 2 < 1
        H = shape(wc, Lc, H, size, rough=0.7, seed=24)
        lv = float(np.quantile(H[lk], 0.5)) if lk.any() else None
        if lv is not None:
            w_ = T.blur(lk.astype(float), 6)
            H[:] = np.where(lk, lv, H * (1 - 0.8 * w_) + (lv + 6) * 0.8 * w_)
        Lc['slope'][:] = slope_of(H, size)
        sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(X * 7, Y * 7, 3, seed=242)
        z = t + 0.06 * noise
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[z < 0.16] = LC.FIELD
        cls[(z > 0.13) & (z < 0.38)] = LC.FOREST
        cls[(sl > 38) & (z > 0.55)] = LC.ROCK
        patchy = (z > SNOWLINE_24 - 0.10) & (T.fbm(X * 16, Y * 16, 3, seed=243) + 2.2 * (z - SNOWLINE_24) > 0.02)
        cls[patchy & (sl < 40)] = LC.SNOW                          # the snowline, ragged where it is melting back
        cls[(z > SNOWLINE_24) & (sl < 40)] = LC.SNOW
        tn = np.hypot(a - TOWN_24[0], (d - TOWN_24[1]) * 1.4) < 0.13 + 0.02 * noise
        cls[tn & (z < 0.2)] = LC.TOWN
        cls[lk] = LC.WATER
        hold.update(a=a, d=d, t=t, lake=lk, town=tn)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(24, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.62, v_range=(-0.3, 1.3))
    tree_items(sc, {LC.FOREST: 0.9}, step=0.032, conifer=lambda z: True)
    # meltwater: from the snow down to the reservoir
    for start in ((0.02, 0.80), (0.40, 0.74)):
        run = downhill(H, *from_view(*start))
        stream(sc, run, 1.6, 3.6)
    town(sc, cls == LC.TOWN, step=0.036, lo=2.5, hi=5.5)
    # the observatory on the summit
    sx, sy = from_view(*SUMMIT_24)
    stone = dict(wallLit=P['wallLit'], wallShade=P['wallShade'], roof=P['metalRoof'], roofFlat=P['roofFlat'])
    house(sc, sx, sy, 6.0, 4.4, 3.6, 'flat', stone, what='observatory')
    house(sc, sx + 0.008, sy - 0.004, 2.0, 2.0, 7.5, 'tower', stone, what='observatory tower')
    q = at(H, sx - 0.012, sy + 0.004)
    doc.layer('Infrastructure').append(on_ice(Z.mast, q[0], q[1] - 3.6 * 1.5 * ICON, 0.22 * ICON))   # the roof's instruments — adjust size here
    # stakes along the snowline, and someone digging a pit to weigh the snow
    for (aa, dd) in STAKES_24:
        x, y = from_view(aa, dd)
        q = at(H, x, y)
        doc.layer('Infrastructure').append(Z.stake(q[0], q[1], 0.44 * ICON))
        sc.claim((q[0] - 8, q[1] - 12 * ICON, q[0] + 8, q[1]), 'stake', x, y, *q)
    # (named for what they do, so the audit's rule against people on snow lets them be)
    x, y = from_view(*PIT_24)
    tinted(sc, 'spade', x, y, flip=True, snow=bool(cls[ij(H, x, y)] in (LC.SNOW, LC.GLACIER)), what='digging a snow pit')
    x, y = from_view(PIT_24[0] + 0.06, PIT_24[1] + 0.01)
    tinted(sc, 'notes', x, y, flip=True, snow=bool(cls[ij(H, x, y)] in (LC.SNOW, LC.GLACIER)), what='weighing the snow')
    sky_mark(sc, 'satellite', *SATELLITE_24)
    emit_trees(sc)
    return doc, sc


# ===========================================================================
# 15 (stop 24) · When war reaches the mountains: the Carpathians
# ===========================================================================
RIDGE_15 = 1.04                                             # depth of the main ridge, the border — adjust here
MEADOW_15 = (0.42, 0.72)                                    # the high meadow where the wind farm is going up
TURBINES_15 = [(0.30, 0.74, True), (0.42, 0.70, True), (0.55, 0.69, True), (0.66, 0.72, False)]   # the last one half built
VILLAGE_15 = [(-0.15, 0.36), (-0.05, 0.31), (0.04, 0.37), (-0.10, 0.44), (0.10, 0.30), (0.15, 0.40)]
ROAD_15 = [(-0.32, 0.30), (-0.10, 0.34), (0.12, 0.35), (0.26, 0.42), (0.34, 0.52), (0.28, 0.60), (0.38, 0.66),
           (0.42, 0.70)]
BORDER_15 = [(-0.10, RIDGE_15 - 0.07), (0.01, RIDGE_15 - 0.06), (0.12, RIDGE_15 - 0.06), (0.23, RIDGE_15 - 0.065)]


def carpathians(rng):
    hold = {}
    size = S.CLIPS[15]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        roll = T.fbm(X * 2.2 + 3, Y * 2.2, 3, seed=151)
        # rounded ridges: a main ridge behind, a lower one in front of it carrying the meadow
        main = np.exp(-((d - RIDGE_15) / 0.30) ** 2)
        mid = np.exp(-((a - MEADOW_15[0]) / 0.40) ** 2 - ((d - MEADOW_15[1]) / 0.18) ** 2)
        valley = np.exp(-((d - 0.34) / 0.16) ** 2)
        H = 650 + 1500 * main + 850 * mid + 420 * roll - 200 * valley + 260 * np.clip(d - 0.4, 0, None)
        H = shape(wc, Lc, H, size, rough=0.4, seed=15)
        sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(X * 6, Y * 6, 3, seed=152)
        z = t + 0.07 * noise
        cls = np.full(H.shape, LC.FOREST, np.int8)
        cls[z < 0.16] = LC.FIELD                                   # hay meadows on the valley floor
        cls[(z > 0.70) | (mid * (1 + 0.3 * noise) > 0.72)] = LC.ALPINE   # the polonyna: the treeless high meadow
        cut = polyline_mask(H.shape, inside(vpts(ROAD_15[3:]), 0.002), 0.030)
        cls[soft(cut, 1) & (z > 0.25)] = LC.DRY                      # the new construction road, a raw cut
        hold.update(a=a, d=d, t=t)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(15, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.62, v_range=(-0.3, 1.3))
    tree_items(sc, {LC.FOREST: 0.95}, step=0.030, conifer=lambda z: z > float(np.percentile(H, 45)))
    river = inside(vpts([(-0.40, 0.25), (-0.15, 0.24), (0.05, 0.21), (0.25, 0.27), (0.45, 0.24), (0.70, 0.30), (0.95, 0.26)]))
    stream(sc, smooth_line(river), 2.4, 4.0)
    lane(sc, inside(vpts(ROAD_15), 0.01))
    wood = dict(wallLit=P['benchLight'], wallShade=P['benchDark'])
    for i, (aa, dd) in enumerate(VILLAGE_15):
        x, y = from_view(aa, dd)
        house(sc, x, y, 6.0, 4.6, 3.8, 'gable', dict(wood, roof=P['metalRoof'] if i % 2 else P['roof']))
    for (aa, dd) in ((-0.06, 0.40), (0.07, 0.345), (0.19, 0.33)):
        x, y = from_view(aa, dd)
        woodpile(sc, x, y)
    # the wind farm on the meadow; one tower still waiting for its blades, a crane beside it
    for (aa, dd, done) in TURBINES_15:
        x, y = from_view(aa, dd)
        turbine(sc, x, y, done)
    # the border on the main ridge, and people from both sides meeting at it
    for (aa, dd) in BORDER_15:
        x, y = from_view(aa, dd)
        q = at(H, x, y)
        doc.layer('Infrastructure').append(Z.post(q[0], q[1], 0.62 * ICON))
        sc.claim((q[0] - 4, q[1] - 14 * 0.62 * ICON, q[0] + 9 * 0.62 * ICON, q[1]), 'border post', x, y, *q)
    for (aa, dd, role, fl) in ((-0.02, RIDGE_15 - 0.12, 'walker', False), (0.04, RIDGE_15 - 0.12, 'mapreader', False),
                               (0.11, RIDGE_15 - 0.115, 'notes', True), (0.17, RIDGE_15 - 0.12, 'standing', True)):
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, spread=0.006, flip=fl, cond=cls == LC.ALPINE)
    # people who have come here for safety, arriving in the village, and a neighbour with firewood
    for (aa, dd, role, fl) in ((-0.08, 0.27, 'family', False), (0.24, 0.38, 'fodder', True)):
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, spread=0.008, flip=fl, cond=~np.isin(cls, [LC.WATER, LC.FOREST]))
    emit_trees(sc)
    return doc, sc


def dome_hut(sc, x, y, k=1.0):
    """A Batwa hut: a low dome of bent sticks thatched with leaves, sitting on the
    ground, a dark doorway on its lit side. Drawn, as the clips' buildings are."""
    q = at(sc.H, x, y)
    r, h = 7.2 * ICON * k, 5.4 * ICON * k                      # half-width and height, px — adjust size here
    lit, shade = P['thatch'], F.mix(P['thatch'], P['shade'], 0.42)   # adjust the hut's colours here
    g = (f'<path d="M{f1(q[0] - r)} {f1(q[1])}A{f1(r)} {f1(h)} 0 0 1 {f1(q[0] + r)} {f1(q[1])}Z" fill="{lit}" '
         f'stroke="{P["shade"]}" stroke-width="0.8" stroke-opacity="0.7"/>'
         f'<path d="M{f1(q[0] + r * 0.18)} {f1(q[1] - h * 0.98)}A{f1(r)} {f1(h)} 0 0 1 {f1(q[0] + r)} {f1(q[1])}'
         f'L{f1(q[0] + r * 0.18)} {f1(q[1])}Z" fill="{shade}" fill-opacity="0.55"/>')
    for t in (0.35, 0.62):                                     # two rings of thatch
        g += (f'<path d="M{f1(q[0] - r * (1 - t * 0.35))} {f1(q[1] - h * t)}Q{f1(q[0])} {f1(q[1] - h * t - h * 0.10)} '
              f'{f1(q[0] + r * (1 - t * 0.35))} {f1(q[1] - h * t)}" fill="none" stroke="{P["shade"]}" stroke-width="0.7" stroke-opacity="0.45"/>')
    dw, dh = r * 0.30, h * 0.48                                # the doorway
    g += (f'<path d="M{f1(q[0] - r * 0.55)} {f1(q[1])}l0 {f1(-dh * 0.55)}a{f1(dw / 2)} {f1(dh * 0.45)} 0 0 1 {f1(dw)} 0'
          f'l0 {f1(dh * 0.55)}Z" fill="{F.mix(lit, P["shade"], 0.8)}"/>')
    sc.doc.layer('Settlements').append(g)
    sc.claim((q[0] - r, q[1] - h, q[0] + r, q[1]), 'hut', x, y, *q)


def woodpile(sc, x, y):
    """Firewood stacked for the winter: a low pile of split logs, their ends showing."""
    q = at(sc.H, x, y)
    w, h = 4.6 * ICON, 2.0 * ICON
    g = f'<rect x="{f1(q[0] - w / 2)}" y="{f1(q[1] - h)}" width="{f1(w)}" height="{f1(h)}" fill="{P["benchDark"]}" stroke="{P["shade"]}" stroke-width="0.8"/>'
    for i in range(5):
        for j in range(2):
            g += f'<circle cx="{f1(q[0] - w / 2 + w * (i + 0.5 + 0.5 * j) / 5.5)}" cy="{f1(q[1] - h * (0.28 + 0.46 * j))}" r="{f1(h * 0.22)}" fill="{P["fieldOchre"]}"/>'
    sc.doc.layer('Settlements').append(g)
    sc.claim((q[0] - w / 2, q[1] - h, q[0] + w / 2, q[1]), 'woodpile', x, y, *q)


def turbine(sc, x, y, done=True):
    """A wind turbine: tapered white tower, nacelle and three blades; unfinished,
    a tower without its rotor and a crane beside it."""
    q = at(sc.H, x, y)
    h = 30 * ICON                                            # hub height, px — adjust here
    top = q - (0, h)
    g = (f'<path d="M{f1(q[0] - 5)} {f1(q[1])}L{f1(top[0] - 2)} {f1(top[1])}L{f1(top[0] + 2)} {f1(top[1])}L{f1(q[0] + 5)} {f1(q[1])}Z" '
         f'fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="0.8" stroke-opacity="0.6"/>')
    if done:
        g += f'<rect x="{f1(top[0] - 5)}" y="{f1(top[1] - 4)}" width="13" height="7" rx="2" fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="0.6"/>'
        rot = np.radians(18 + 37 * (x * 7 % 1))
        L = h * 0.62
        bl = ''
        for k in range(3):
            th = rot + k * 2 * np.pi / 3
            tip = top + L * np.array([np.cos(th), np.sin(th)])
            side = np.array([-np.sin(th), np.cos(th)]) * 3.2
            bl += screen_path([top + side, tip, top - side]) + 'Z'
        g += f'<path d="{bl}" fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="0.6" stroke-opacity="0.7"/>'
        g += f'<circle cx="{f1(top[0])}" cy="{f1(top[1])}" r="3.4" fill="{P["concrete"]}"/>'
        sc.claim((top[0] - L, top[1] - L, top[0] + L, q[1]), 'wind turbine', x, y, *q)
    else:
        g += f'<path d="M{f1(top[0] - 7)} {f1(top[1])}l14 0" stroke="{P["red"]}" stroke-width="3" stroke-linecap="round"/>'
        c = q + (34, 4)
        g += Z.crane(c[0], c[1], 2.2)
        sc.claim((q[0] - 20, top[1] - 30, q[0] + 120, q[1]), 'turbine being built', x, y, *q)
    pad = ''.join(f'{f1(p[0])},{f1(p[1])} ' for p in S.ground_quad(sc.H, x, y, 0.014, 0.010))
    sc.doc.layer('Fields').append(f'<polygon points="{pad}" fill="{P["road"]}" fill-opacity="0.85"/>')
    sc.doc.layer('Infrastructure').append(g)


# ===========================================================================
# 20 (stop 25) · A place in the text: mountains and the UN climate regime
# ===========================================================================
ICE_20 = ((0.30, 0.00), (0.92, 0.98))                       # the glacier's valley, from the village up to its head
SNOUT_20 = 0.60                                             # where the ice ends — adjust here
LAKE_20 = 0.47                                              # where the lake's middle lies along the valley
MORAINE_20 = 0.38                                           # the terminal moraine that holds it
KNOLL_20 = (0.86, 0.36)                                     # the knoll where the meeting is held (world x, y)
VILLAGE_20 = [(0.30, 0.10), (0.38, 0.07), (0.25, 0.16), (0.43, 0.14), (0.33, 0.20)]


def bend_20(t):
    return 0.05 * np.sin(4.6 * t + 0.6)


def un_regime(rng):
    hold = {}
    size = S.CLIPS[20]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        t, s = S2.axis(*ICE_20, X, Y)
        s = s - bend_20(t); a_ = np.abs(s)
        ribs = T.ridged(X * 3.0 + 6, Y * 3.0, 5, seed=201)
        half = 0.105 + 0.07 * T.smoothstep(0.65, 1.0, t)            # the valley floor's half-width — adjust here
        wall = np.clip(a_ - half, 0, None)
        H = 1700 + 480 * np.clip(t, 0, 1.2) ** 1.3 + 2600 * wall ** 1.0 * (0.62 + 0.7 * ribs) * np.clip(0.35 + 1.1 * t, 0.35, 1)
        H = H + 520 * T.smoothstep(0.88, 1.12, t) * (0.5 + 0.8 * ribs)
        kn = np.hypot(X - KNOLL_20[0], (Y - KNOLL_20[1]) * 1.2)
        H = H + 340 * np.clip(1 - kn / 0.16, 0, 1) ** 1.4               # the knoll beside the valley
        noise = T.fbm(X * 7, Y * 7, 3, seed=202)
        mor = np.abs(t - (MORAINE_20 + 0.30 * s * s)) < 0.028 + 0.006 * noise
        H = H + 90 * T.blur((mor & (a_ < half + 0.02)).astype(float), 2)
        H = shape(wc, Lc, H, size, rough=0.6, seed=20)
        sl = Lc['slope']
        z = H + 80 * noise
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[(z > 2350)] = LC.SCREE
        cls[(sl > 36) & (z > 2300)] = LC.ROCK
        cls[z + 240 * (0.5 - ribs) > 2850] = LC.SNOW
        cls[soft(mor & (a_ < half + 0.02), 1)] = LC.SCREE
        lo = T.fbm(X * 3.5, Y * 3.5, 2, seed=203)
        edge = 0.80 * half * (1 + 0.12 * lo)                           # the tongue's width — adjust here
        ice = (t > SNOUT_20 + 3.0 * a_ * a_ + 0.01 * noise) & (a_ < edge)
        ice = soft(ice, 3)
        lat = (a_ >= edge) & (a_ < edge + 0.026) & (t > SNOUT_20 - 0.03) & (t < 0.95)   # lateral moraines along the ice
        H += 40 * T.blur(ice.astype(float), 4) * np.clip(1 - (a_ / edge) ** 2, 0, 1)    # the tongue's camber
        H += 30 * T.blur(lat.astype(float), 2)
        cls[soft(lat, 1)] = LC.SCREE
        cls[ice] = LC.GLACIER
        cls[ice & (t > 0.86 + 0.05 * lo)] = LC.SNOW
        lk = ((t - LAKE_20) / 0.100) ** 2 + (s / 0.125) ** 2 < 1 + 1.0 * noise
        lk = soft(lk & ~ice & (t > MORAINE_20 + 0.02), 2) & ~ice
        if lk.any():
            H[lk] = float(np.quantile(H[lk], 0.3)); cls[lk] = LC.WATER
        Lc['slope'][:] = slope_of(H, size)
        hold.update(t=t, s=s, a=a_, ice=ice, lake=lk)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(20, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    P20 = lambda tt, ss: S2.on_axis(*ICE_20, tt, ss + bend_20(tt))
    # the outlet: a channel cut through the moraine, its gate, and the river below
    a0, a1 = P20(MORAINE_20 + 0.045, 0.0), P20(MORAINE_20 - 0.035, 0.0)
    run = downhill(H, *P20(MORAINE_20 - 0.04, 0.0))
    stream(sc, np.vstack([np.array([a0, a1]), run]), 2.6, 4.6)
    gate(sc, P20(MORAINE_20, 0.0))
    for (tt, ss, role, fl) in ((MORAINE_20 + 0.005, 0.05, 'spade', False), (MORAINE_20 - 0.01, -0.06, 'digger', True)):
        mark_near(sc, role, *P20(tt, ss), spread=0.006, flip=fl, cond=~np.isin(cls, [LC.WATER, LC.GLACIER]))
    # a station watching the lake, and the warning siren over the village
    x, y = P20(LAKE_20, -0.15)
    q = at(H, x, y)
    doc.layer('Infrastructure').append(Z.mast(q[0], q[1], 0.42 * ICON))
    sc.claim((q[0] - 6 * ICON, q[1] - 25 * ICON, q[0] + 6 * ICON, q[1]), 'lake station', x, y, *q)
    stone = dict(wallLit=P['wallLit'], wallShade=P['wallShade'])
    for i, (x, y) in enumerate(VILLAGE_20):
        house(sc, x, y, 6.0, 4.6, 3.6, 'gable', dict(stone, roof=[P['metalRoof'], P['roof'], P['awning3']][i % 3]))
    siren(sc, 0.47, 0.20)
    # the knoll: prayer flags, and people met there
    kx, ky = KNOLL_20
    flags(sc, (kx - 0.10, ky - 0.035), (kx + 0.02, ky + 0.05), n=18)
    for (dx, dy, role, fl) in ((-0.07, -0.07, 'standing', False), (-0.02, -0.085, 'notes', True),
                               (-0.11, -0.05, 'walker', False), (0.02, -0.06, 'trekker', True)):
        mark_near(sc, role, kx + dx, ky + dy, spread=0.006, flip=fl, cond=~np.isin(cls, [LC.WATER, LC.GLACIER, LC.SNOW]))
    crevasses_20(sc, hold['ice'])
    emit_trees(sc)
    return doc, sc


def crevasses_20(sc, ice):
    """Crevasses at the tongue's margins, angled up-glacier, as storyclips2's crevasses_1."""
    H, G, rng = sc.H, sc.G, sc.rng
    d = ''
    for tt in np.arange(SNOUT_20 + 0.03, 0.90, 0.022):
        for side in (-1, 1):
            s0 = side * (0.030 + 0.04 * rng.random()); L = 0.025 + 0.03 * rng.random()
            u = np.linspace(0, 1, 8)
            p = S2.on_axis(*ICE_20, tt - 0.020 * u, s0 + side * L * u + bend_20(tt))
            if all(ice[ij(H, *q)] and visible(G, H, *q) for q in p):
                d += screen_path(np.stack(V.project(p[:, 0], p[:, 1], V.sample(H, p[:, 0], p[:, 1]) + 1), -1))
    sc.doc.layer('Fields').append(f'<path d="{d}" fill="none" stroke="{P["crevasse"]}" stroke-width="2.2" stroke-opacity="0.75" stroke-linecap="round"/>')


def gate(sc, p):
    """A concrete sluice across the outlet channel, with its two piers."""
    q = at(sc.H, *p)
    k = ICON
    g = (f'<rect x="{f1(q[0] - 5.5 * k)}" y="{f1(q[1] - 2.6 * k)}" width="{f1(11 * k)}" height="{f1(2.2 * k)}" fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="0.8"/>'
         f'<rect x="{f1(q[0] - 5.5 * k)}" y="{f1(q[1] - 5.2 * k)}" width="{f1(2.0 * k)}" height="{f1(5.0 * k)}" fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="0.8"/>'
         f'<rect x="{f1(q[0] + 3.5 * k)}" y="{f1(q[1] - 5.2 * k)}" width="{f1(2.0 * k)}" height="{f1(5.0 * k)}" fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="0.8"/>'
         f'<path d="M{f1(q[0] - 3.5 * k)} {f1(q[1] - 4.6 * k)}l{f1(7 * k)} 0" stroke="{P["red"]}" stroke-width="{f1(0.9 * k)}"/>')
    sc.doc.layer('Infrastructure').append(g)
    sc.claim((q[0] - 6 * k, q[1] - 5.6 * k, q[0] + 6 * k, q[1]), 'outlet gate', p[0], p[1], *q)


def siren(sc, x, y):
    """An early-warning siren: a pole with its horns, and the sound going out."""
    q = at(sc.H, x, y); h = 13 * ICON
    g = (f'<path d="M{f1(q[0])} {f1(q[1])}l0 {f1(-h)}" stroke="{P["shade"]}" stroke-width="5" stroke-opacity="0.5"/>'
         f'<path d="M{f1(q[0])} {f1(q[1])}l0 {f1(-h)}" stroke="{P["ink"]}" stroke-width="2.4"/>')
    for sg in (-1, 1):
        g += (f'<path d="M{f1(q[0])} {f1(q[1] - h + 3)}l{f1(sg * 12)} -6l0 14Z" fill="{P["red"]}"/>')
        for r in (20, 30):
            cx, cy = q[0] + sg * 10, q[1] - h + 4
            g += (f'<path d="M{f1(cx + sg * r * 0.85)} {f1(cy - r * 0.5)}A{r} {r} 0 0 {1 if sg > 0 else 0} {f1(cx + sg * r * 0.85)} {f1(cy + r * 0.5)}" '
                  f'fill="none" stroke="{P["ink"]}" stroke-width="2" stroke-opacity="{1.1 - r / 40:.2f}" stroke-linecap="round"/>')
    sc.doc.layer('Infrastructure').append(g)
    sc.claim((q[0] - 34, q[1] - h - 18, q[0] + 34, q[1]), 'siren', x, y, *q)


# ===========================================================================
# 8 (stop 10) · "This doesn't work here": beyond mainstream adaptation
# (the last text, 9 Dec 2026). Eastern DRC: the forest the Batwa were expelled
# from is a national park now; below its boundary the Tembo farm every slope;
# the Batwa live on the leftover strip at the forest edge, with no fields.
# ===========================================================================
PARK_8 = 0.80                                               # depth of the park boundary — adjust here
STRIP_8 = (-0.42, 0.10, 0.095)                              # the Batwa strip: from, to (across), its depth below the boundary
HUTS_8 = [(-0.34, 0.755), (-0.27, 0.770), (-0.21, 0.745)]  # dome huts of sticks and leaves
TALK_8 = [(-0.12, 0.745, 'notes', False), (-0.06, 0.745, 'walker', True), (0.00, 0.745, 'elder', True)]
#        the interview: the researcher writing, the translator, the old man facing them — adjust here
TEMBO_8 = [(0.22, 0.34), (0.31, 0.31), (0.40, 0.35), (0.27, 0.42), (0.37, 0.44), (0.47, 0.40)]
S.CLIPS.update({8: dict(x0=0.190, y0=0.220, size=0.22, ve=0.85, title='Beyond mainstream adaptation')})


def beyond_adaptation(rng):
    hold = {}
    size = S.CLIPS[8]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        roll = T.fbm(X * 2.4 + 5, Y * 2.4, 3, seed=81)
        spurs = T.ridged(X * 3.2 + 1, Y * 3.2, 4, seed=82)
        # steep rounded hills climbing from the stream at the front to the park's ridge behind
        rise = np.clip(d - 0.12, 0, None)
        H = 1500 + 1150 * rise ** 1.15 * (0.75 + 0.45 * spurs) + 260 * roll
        H = shape(wc, Lc, H, size, rough=0.45, seed=8)
        noise = T.fbm(X * 6, Y * 6, 3, seed=83)
        edge = PARK_8 + 0.008 * np.sin(9 * a)                      # an administrative line, nearly straight
        cls = np.full(H.shape, LC.FIELD, np.int8)                  # the Tembo farm right up to it
        cls[d > edge] = LC.FOREST                                  # the park: closed broadleaf forest
        strip = (a > STRIP_8[0]) & (a < STRIP_8[1]) & (d > edge - STRIP_8[2] - 0.01 * noise) & (d <= edge)
        cls[strip] = LC.ALPINE                                     # the leftover ground the Batwa live on: no fields
        hold.update(a=a, d=d, strip=strip)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(8, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.62, v_range=(-0.3, 1.3))
    tree_items(sc, {LC.FOREST: 0.95}, step=0.026, conifer=lambda z: False)     # montane forest: no conifers
    tree_items(sc, {LC.FIELD: 0.10}, step=0.030, scale=1.8, conifer=lambda z: False)   # banana and shade trees
    # no stream and no markers: the story has no water in it, and the park's boundary is the forest's straight edge
    # the Tembo village: earth walls, iron and thatch roofs
    earth = dict(wallLit=F.mix(P['soil'], P['wallLit'], 0.5), wallShade=F.mix(P['soil'], P['wallShade'], 0.5))
    for i, (aa, dd) in enumerate(TEMBO_8):
        x, y = from_view(aa, dd)
        house(sc, x, y, 5.6, 4.4, 3.4, 'gable', dict(earth, roof=P['metalRoof'] if i % 2 else P['thatch']))
    # the Batwa huts on the strip, small domes of sticks and leaves — adjust their colour here
    for (aa, dd) in HUTS_8:
        dome_hut(sc, *from_view(aa, dd))
    # the interview beside the huts, on the strip
    strip = hold['strip']
    for (aa, dd, role, fl) in TALK_8:
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, spread=0.004, flip=fl, cond=strip)
    # the Tembo at work in their fields
    for (aa, dd, role, fl) in ((0.48, 0.58, 'grower', False), (0.62, 0.52, 'digger', True),
                               (0.12, 0.52, 'woman', False)):
        x, y = from_view(aa, dd)
        mark_near(sc, role, x, y, spread=0.008, flip=fl, cond=cls == LC.FIELD)
    emit_trees(sc)
    return doc, sc


STORIES = {16: landslides, 11: sinai, 25: blatten, 24: snow, 15: carpathians, 20: un_regime, 8: beyond_adaptation}


def make(num, out):
    rng = np.random.default_rng(300 + num)
    doc, sc = STORIES[num](rng)
    open(out, 'w').write(doc.svg())
    rep = S.audit(sc)
    rep['story'] = num
    return rep


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--light' in sys.argv:
        R.use_light()
    which, out = args[0], args[1]
    if which == 'all':
        os.makedirs(out, exist_ok=True)
        theme = 'light' if '--light' in sys.argv else 'dark'
        reps = [make(n, os.path.join(out, f'story-{n:02d}-{theme}.svg')) for n in sorted(STORIES)]
    else:
        reps = [make(int(which), out)]
    for r in reps:
        print(json.dumps(r))
