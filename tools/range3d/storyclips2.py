"""
Zoom clips for the second batch of final texts (December 2026).

Like the first six (storyclips.py), each is drawn for its own story. The ground
goes one step further here: where no window of the range is the kind of place a
text describes, the clip shapes its own landform inside the window — a volcano,
a glaciated valley with a dam across it, a hill country of long ridges — and
the land cover, the water and the works follow from that ground.

     1  25 years of glacier science    a shrinking valley glacier inside the
                                       moraines it built, poles on the ice and
                                       below it, a station, a survey drone and
                                       a satellite
     6  Alpine biodiversity            a summit with GLORIA's plots on its four
                                       sides, cushion plants, shrubs moving up,
                                       ibex and marmots on the meadow
     7  Forests, soils and carbon      one slope from dying trees at the foot to
                                       young ones above the treeline, a burnt
                                       gap, a monitoring plot
    10  Mountain food systems          Ghunsa: a high valley, potato fields, a
                                       pair of yaks at the plough, neighbours
                                       planting, a water channel on the slope
    12  Mountains for everyone         a resort and its lifts, the village beside
                                       it, a rope team above
    13  Glacier tourism                a glacier far below its old edge, the
                                       cog railway's terrace, its viaduct and
                                       tunnel, the ice cave under its blankets
    14  Migration                      a hill village emptying, the road down,
                                       the town growing in the valley
    17  Amur falcons, Nagaland         a forested valley, the flock over it, the
                                       village council, people watching and
                                       keeping the register
    18  Land tenure, Naga Hills        the jhum mosaic: this year's fields,
                                       fallows of every age, old forest, gardens
    19  Hydropower                     glacier, reservoir, dam, penstock, power
                                       house, and the slope that may slide
    22  Chimborazo                     the volcano and its streams, the painter
                                       at the easel, fishes at their elevations

Story 23, Kilimanjaro, is not here: its clip is its own Figure 2 (kiliclip.py).

    python3 storyclips2.py 19 OUT.svg [--light]
    python3 storyclips2.py all OUTDIR [--light]     story-NN-theme.svg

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
from storyclips import (at, ij, visible, downhill, mark, mark_near, tree_items, emit_trees, stream, canal,
                        polyline_mask, slope_of, height_t, ground_quad, fenced_plot, fenced_plot_fits, house,
                        houses, garden, trail, road, tussocks, pools, block)

f1 = K.f1
P = R.PAL
ICON = Z.ICON
FIG = Z.FIG

# window of the world (for the fine relief and the rock on the cut faces) and
# vertical exaggeration — adjust a story's framing here
S.CLIPS.update({
    1:  dict(x0=0.480, y0=0.560, size=0.24, ve=0.80, title='Vanishing ice, expanding knowledge'),
    7:  dict(x0=0.400, y0=0.300, size=0.22, ve=0.85, title='Forests, soils and carbon'),
    12: dict(x0=0.700, y0=0.560, size=0.18, ve=0.80, title='Mountains for everyone'),
    14: dict(x0=0.100, y0=0.200, size=0.20, ve=0.85, title='Changing migration dynamics'),
    6:  dict(x0=0.020, y0=0.800, size=0.10, ve=1.15, title='Trap or refuge for alpine species?'),
    10: dict(x0=0.600, y0=0.600, size=0.16, ve=0.75, title='Which direction for mountain food systems?'),
    13: dict(x0=0.420, y0=0.480, size=0.22, ve=0.80, title='Glacier tourism in transition'),
    17: dict(x0=0.050, y0=0.380, size=0.24, ve=0.85, title='When the falcons returned'),
    18: dict(x0=0.050, y0=0.380, size=0.20, ve=0.85, title='Who owns the fallow?'),
    19: dict(x0=0.700, y0=0.420, size=0.22, ve=0.80, title='Mountain batteries'),
    22: dict(x0=0.560, y0=0.600, size=0.40, ve=2.30, title='Thinking with Chimborazo'),
})


# ---------------------------------------------------------------------------
# shaping the ground
# ---------------------------------------------------------------------------
def shape(wc, Lc, H, size, rough=1.0, seed=1):
    """Put the clip's own landform into the window: H (metres), with rills and
    hummocks that grow with the slope, so it wears the range's own texture."""
    X, Y = wc['X'], wc['Y']
    sl = slope_of(H, size)
    H = H + rough * T.fbm(X * 34, Y * 34, 3, seed=seed) * (6 + 46 * np.clip(sl / 30, 0, 1))   # texture — adjust here
    wc['H'][:] = H
    wc['lakes'][:] = []
    Lc['slope'][:] = slope_of(H, size)
    Lc['glacier_d'][:] = 9.0
    return wc['H']


def axis(p0, p1, X, Y):
    """Along and across a line p0 to p1: t is 0 at p0 and 1 at p1, s the signed
    distance from it (window units), positive to the right of its direction."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0; L = np.hypot(*d); d = d / L
    return ((X - p0[0]) * d[0] + (Y - p0[1]) * d[1]) / L, (X - p0[0]) * d[1] - (Y - p0[1]) * d[0]


def on_axis(p0, p1, t, s):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0; L = np.hypot(*d); d = d / L
    return np.stack([p0[0] + d[0] * t * L + d[1] * s, p0[1] + d[1] * t * L - d[0] * s], -1)


def soft(mask, r=2):
    return T.blur(mask.astype(float), r) > 0.5


def screen_path(pts):
    return 'M' + 'L'.join(f'{f1(p[0])} {f1(p[1])}' for p in pts)


def first(sc, cond, n=1, spacing=0.05):
    return Z.find(sc.Lc, sc.H, sc.G, cond, sc.rng, n=n, spacing=spacing)


# ---- 19 · Mountain batteries -------------------------------------------------
VALLEY = ((0.20, -0.06), (0.80, 0.98))          # the valley's line, mouth to head: it opens toward the reader
DAM_T = 0.40                                    # where the dam stands along it — adjust here
DAM_H = 420.0                                   # its height, m, drawn larger than life so it reads — adjust here
DAM_BOW = 0.050                                 # how far the arch bows into the water — adjust here


def valley_floor(t):
    return 1250 + 620 * np.clip(t, 0, 1.2) ** 1.4


def hydropower(rng):
    hold = {}
    size = S.CLIPS[19]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        t, s = axis(*VALLEY, X, Y)
        wob = 0.03 * np.sin(6.0 * t + 0.6)                      # the valley is not a ruler line
        a = np.abs(s - wob)
        floor = valley_floor(t)
        half = 0.040 + 0.050 * np.exp(-((t - 0.62) / 0.13) ** 2)  # wider where the reservoir lies
        wall = np.clip(a - half, 0, None)
        ribs = T.ridged(X * 4.2 + 3, Y * 4.2, 5, seed=191)
        H = floor + 2500 * wall ** 1.12 * (0.82 + 0.5 * ribs) + 160 * T.smoothstep(0.75, 1.1, t)
        H = H + 900 * T.smoothstep(0.80, 1.06, t) * (0.6 + 0.6 * ribs)      # the head wall
        H = H + 430 * np.exp(-((t - DAM_T) / 0.085) ** 2) * T.smoothstep(0.04, 0.19, a)   # the spurs that pinch the valley at the dam
        H = shape(wc, Lc, H, size, rough=0.8, seed=19)
        sl = Lc['slope']
        # the reservoir: the valley behind the dam, filled to one level
        level = float(valley_floor(DAM_T) + DAM_H)
        arch = DAM_T + DAM_BOW * np.clip(1 - (s / 0.20) ** 2, 0, 1)
        wet = (t > arch) & (H < level) & (t < 0.80)
        wet = soft(wet, 1) & (t > arch)
        H[wet] = level
        Lc['slope'][:] = slope_of(H, size)
        noise = T.fbm(X * 7, Y * 7, 3, seed=192)
        z = H + 110 * noise
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[(z < 1900)] = LC.FOREST
        cls[z > 2180] = LC.ROCK
        cls[(a < half + 0.01) & (t < DAM_T)] = LC.ALPINE          # meadows on the valley floor
        cls[soft((z + 260 * (0.5 - ribs) > 2650) & (t > 0.52), 3)] = LC.SNOW
        bare = (t > 0.70) & (t < 0.93) & (a < 0.115 + 0.05 * noise - 0.25 * np.clip(t - 0.83, 0, 1)) & ~wet   # ground the ice has left
        cls[soft(bare, 3)] = LC.FOREFIELD
        ice = (t > 0.83 + 1.6 * a * a) & (a < 0.07 + 0.55 * np.clip(t - 0.83, 0, 1) + 0.02 * noise)
        cls[soft(ice & ~wet, 3)] = LC.GLACIER
        # a slope on the move above the reservoir, as at Vajont
        u, v = (t - 0.63) / 0.095, (s + 0.215) / 0.120
        slide = (u * u + v * v < 1 + 0.35 * noise) & ~wet & (cls != LC.GLACIER)
        cls[slide] = LC.DRYROCK
        cls[wet] = LC.WATER
        hold.update(t=t, s=s, a=a, half=half, wet=wet, level=level, slide=slide)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(19, rng, cover)
    cls, sl, level = Lc['cls'], Lc['slope'], hold['level']
    inf = doc.layer('Infrastructure')
    tree_items(sc, {LC.FOREST: 0.85, LC.ALPINE: 0.03}, step=0.036, conifer=lambda z: True)
    # the river: from the dam's foot out of the valley
    run = downhill(H, *on_axis(*VALLEY, DAM_T - 0.02, 0.0))
    stream(sc, run, 2.2, 4.2)
    arch_dam(sc, level)
    cracks(sc, hold['slide'])
    station = on_axis(*VALLEY, 0.175, 0.085)             # where the power house stands — adjust here
    penstock(sc, station, level)                          # first, so the pipes run in behind the house
    powerhouse(sc, station)
    power_line(sc, station)
    dry = ~np.isin(cls, [LC.WATER, LC.GLACIER, LC.SNOW]) & (sl < 36)
    # two people over a plan, on the bank above the dam
    b = on_axis(*VALLEY, DAM_T + 0.02, 0.235)
    mark_near(sc, 'mapreader', *b, cond=dry, spread=0.02, flip=False)
    mark_near(sc, 'standing', *(b + (0.05, 0.0)), cond=dry, spread=0.02, flip=False)
    emit_trees(sc)
    return doc, sc


def arch_dam(sc, level):
    """An arch dam: a curved wall from bank to bank, bowed into the water, its
    downstream face toward the reader, with the crest road along the top."""
    H, inf = sc.H, sc.doc.layer('Infrastructure')
    crest = level + 22
    bow = DAM_BOW
    ss = np.linspace(-0.34, 0.34, 273)
    line = on_axis(*VALLEY, np.full_like(ss, DAM_T), ss)
    g = V.sample(H, *(on_axis(*VALLEY, np.full_like(ss, DAM_T - 0.035), ss)).T)
    mid = len(ss) // 2
    i0, i1 = mid, mid
    while i0 > 0 and g[i0] < crest + 4:
        i0 -= 1
    while i1 < len(ss) - 1 and g[i1] < crest + 4:
        i1 += 1
    w = (ss[i1] - ss[i0]) / 2; c = (ss[i1] + ss[i0]) / 2
    ss = np.linspace(ss[i0], ss[i1], 41)
    u = (ss - c) / w
    tt = DAM_T + bow * (1 - u * u)
    top = on_axis(*VALLEY, tt, ss)
    toe = on_axis(*VALLEY, tt - 0.022 - 0.014 * (1 - u * u), ss)
    zt = V.sample(H, toe[:, 0], toe[:, 1])
    zt = np.minimum(zt, crest)
    T_ = np.stack(V.project(top[:, 0], top[:, 1], np.full(len(ss), crest)), -1)
    B_ = np.stack(V.project(toe[:, 0], toe[:, 1], zt), -1)
    # the face, in vertical lifts of concrete, lighter where it turns to the light
    for k in range(len(ss) - 1):
        shade = 0.50 * np.clip((u[k] + 1) / 2, 0, 1)
        inf.append(f'<path d="{screen_path([T_[k], T_[k + 1], B_[k + 1], B_[k]])}Z" '
                   f'fill="{F.mix(P["concrete"], P["shade"], 0.08 + shade)}" stroke="{F.mix(P["concrete"], P["shade"], 0.08 + shade)}" stroke-width="0.6"/>')
    for f in (0.25, 0.5, 0.75):                          # the pours
        q = T_ + (B_ - T_) * f
        inf.append(f'<path d="{screen_path(q)}" fill="none" stroke="{P["shade"]}" stroke-width="0.9" stroke-opacity="0.35"/>')
    d = screen_path(T_)
    inf.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="9" stroke-opacity="0.55" stroke-linecap="round"/>')
    inf.append(f'<path d="{d}" fill="none" stroke="{P["whitewash"]}" stroke-width="6" stroke-linecap="round"/>')
    x0, y0 = np.minimum(T_.min(0), B_.min(0)); x1, y1 = np.maximum(T_.max(0), B_.max(0))
    m = toe[len(ss) // 2]
    for k in range(0, len(ss) - 4, 4):                   # claimed strip by strip: the wall is a curve, not a box
        q = np.concatenate([T_[k:k + 5], B_[k:k + 5]])
        sc.claim((q[:, 0].min(), q[:, 1].min() - 6, q[:, 0].max(), q[:, 1].max()), 'dam')


def cracks(sc, slide):
    """The scarps of a slope that has begun to move: short arcs across it."""
    H, G = sc.H, sc.G
    lay = sc.doc.layer('Fields')
    js, is_ = np.nonzero(slide)
    if not len(js):
        return
    n = H.shape[0] - 1
    z = H[js, is_]
    for q in (0.55, 0.75, 0.92):
        lv = float(np.quantile(z, q))
        for _, seg in R.world_lines(H, [lv], slide):
            for r in Z.draped(G, H, seg, 2):
                lay.append(f'<path d="{K.d_smooth(r, False, 1.4)}" fill="none" stroke="{P["shade"]}" stroke-width="3.4" stroke-opacity="0.7" stroke-linecap="round"/>')
                lay.append(f'<path d="{K.d_smooth(r + np.array([0, 2.4]), False, 1.4)}" fill="none" stroke="{P["benchLight"]}" stroke-width="1.3" stroke-opacity="0.8" stroke-linecap="round"/>')


def powerhouse(sc, p):
    """The power house on the river below the dam."""
    k = 1.5 * ICON
    q = at(sc.H, *p)
    w, d, h = 9.5 * k, 5 * k, 4.6 * k
    col = dict(P, wallLit=P['whitewash'], wallShade=P['concrete'], roof=P['powerRoof'])
    sc.doc.layer('Settlements').append(F.box(q[0], q[1], w, d, h, 'gable', col))
    sc.claim(Z.house_box(q[0], q[1], w, d, h), 'power house', p[0], p[1], *q)


def penstock(sc, station, level):
    """Two pipes from the intake beside the dam straight down to the power house."""
    H, inf = sc.H, sc.doc.layer('Settlements')
    top = on_axis(*VALLEY, DAM_T - 0.02, 0.21)
    pts = F.densify(np.array([top, station + (0.012, 0.030)]), 0.01)
    q = np.stack(V.project(pts[:, 0], pts[:, 1], V.sample(H, pts[:, 0], pts[:, 1]) + 8), -1)
    k = np.ones(9) / 9
    q = np.stack([np.convolve(np.pad(q[:, i], 4, mode='edge'), k, 'valid') for i in (0, 1)], 1)
    for o in (-3.2, 3.2):
        d = screen_path(q + np.array([o, 0.4 * o]))
        inf.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="6.4" stroke-opacity="0.6" stroke-linejoin="round" stroke-linecap="round"/>')
        inf.append(f'<path d="{d}" fill="none" stroke="{P["penstock"]}" stroke-width="3.8" stroke-linejoin="round" stroke-linecap="round"/>')
    for k_ in range(6, len(q) - 4, 7):                   # the anchor blocks
        x, y = q[k_]
        inf.append(f'<rect x="{f1(x - 8)}" y="{f1(y - 3)}" width="16" height="7" fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="0.6"/>')
    for a, b in zip(q[:-1:4], q[4::4]):
        sc.claim((min(a[0], b[0]) - 9, min(a[1], b[1]) - 5, max(a[0], b[0]) + 9, max(a[1], b[1]) + 5), 'penstock')
    t = at(H, *top)                                      # the intake tower
    ph = 4.6 * ICON
    inf.append(F.box(t[0], t[1], 3.4 * ICON, 3.0 * ICON, ph, 'flat', dict(P, wallLit=P['whitewash'], wallShade=P['concrete'])))
    sc.claim((t[0] - 14, t[1] - ph - 10, t[0] + 14, t[1] + 6), 'intake')


def pylon(x, y, h):
    """A lattice pylon with three arms."""
    w = h * 0.16
    s = (f'M{f1(x - w)} {f1(y)}L{f1(x - w * 0.18)} {f1(y - h)}L{f1(x + w * 0.18)} {f1(y - h)}L{f1(x + w)} {f1(y)}'
         f'M{f1(x - w * 0.75)} {f1(y - h * 0.3)}L{f1(x + w * 0.52)} {f1(y - h * 0.6)}M{f1(x + w * 0.75)} {f1(y - h * 0.3)}L{f1(x - w * 0.52)} {f1(y - h * 0.6)}')
    for f, a in ((0.66, 1.55), (0.80, 1.25), (0.94, 0.9)):
        s += f'M{f1(x - w * a)} {f1(y - h * f)}L{f1(x + w * a)} {f1(y - h * f)}'
    return (f'<path d="{s}" fill="none" stroke="{P["shade"]}" stroke-width="4" stroke-opacity="0.5" stroke-linejoin="round"/>'
            f'<path d="{s}" fill="none" stroke="{P["pylon"]}" stroke-width="1.9" stroke-linejoin="round"/>')


def power_line(sc, station):
    """Pylons from the power house out to the block's right edge, and the wires."""
    H, G, inf = sc.H, sc.G, sc.doc.layer('Infrastructure')
    h = 15 * ICON                                        # pylon height, px — adjust here
    sites = [(station[0] + 0.12, station[1] + 0.02), (station[0] + 0.29, station[1] + 0.10), (station[0] + 0.47, station[1] + 0.17)]
    tops = []
    for (x, y) in sites:
        if not (0.04 < x < 0.96 and 0.03 < y < 0.96):
            continue
        q = at(H, x, y)
        inf.append(pylon(q[0], q[1], h))
        sc.claim((q[0] - h * 0.26, q[1] - h, q[0] + h * 0.26, q[1]), 'pylon', x, y, *q)
        tops.append(q)
    for a, b in zip(tops[:-1], tops[1:]):
        for f, arm in ((0.66, 1.55), (0.80, 1.25), (0.94, 0.9)):
            for sgn in (-1, 1):
                o = np.array([sgn * h * 0.16 * arm, -h * f])
                p, q = a + o, b + o
                m = (p + q) / 2 + (0, 0.10 * np.hypot(*(q - p)))
                inf.append(f'<path d="M{f1(p[0])} {f1(p[1])}Q{f1(m[0])} {f1(m[1])} {f1(q[0])} {f1(q[1])}" fill="none" '
                           f'stroke="{P["pylon"]}" stroke-width="0.9" stroke-opacity="0.85"/>')


# ---------------------------------------------------------------------------
# volcanoes
# ---------------------------------------------------------------------------
def volcano(X, Y, cx, cy, R0, h, p=1.5, ribs=170.0, seed=1):
    """A stratovolcano: a cone that steepens to its summit, cut by radial
    gullies. Returns the height above its foot and t (1 at the summit)."""
    r = np.hypot(X - cx, Y - cy)
    th = np.arctan2(Y - cy, X - cx)
    t = np.clip(1 - r / R0, 0, 1)
    g = T.ridged(np.cos(th) * 2.6 + 5 + r * 0.8, np.sin(th) * 2.6 + r * 0.8, 4, seed=seed)
    body = h * t ** p
    return body + ribs * (g - 0.5) * np.clip(4 * t * (1 - t), 0, 1), t, r, g


# ---- 22 · Thinking with Chimborazo -------------------------------------------
def chimborazo(rng):
    hold = {}
    size = S.CLIPS[22]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        h, t, r, g = volcano(X, Y, 0.60, 0.66, 0.66, 1800, p=1.8, ribs=200, seed=221)
        h = np.where(h > 1480, 1480 + 0.55 * (h - 1480), h)                        # Chimborazo is a dome, not a needle
        h2, *_ = volcano(X, Y, 0.725, 0.590, 0.15, 330, p=0.9, ribs=0, seed=222)   # the second summit
        roll = 46 * T.fbm(X * 3.2, Y * 3.2, 3, seed=223)
        H = 1150 + h + h2 + roll + 90 * (X * 0.5 + Y * 0.87)
        H = shape(wc, Lc, H, size, rough=0.9, seed=22)
        sl = Lc['slope']
        noise = T.fbm(X * 8, Y * 8, 3, seed=224)
        z = t + 0.05 * noise + 0.16 * (g - 0.5) * np.clip(2.4 * t, 0, 1)
        cls = np.full(H.shape, LC.ALPINE, np.int8)                # the paramo
        cls[T.fbm(X * 3.4, Y * 3.4, 3, seed=225) + 0.9 * (0.24 - t) > 0.10] = LC.GROUND
        cls[z > 0.47] = LC.DRY                                    # the arenal, the sand desert
        cls[z > 0.555] = LC.SCREE
        snow = z > 0.665
        cls[snow] = LC.SNOW
        cls[snow & (z < 0.735)] = LC.GLACIER                      # the tongues under the cap
        # a lake on the paramo, where the streams gather
        lk = ((X - 0.245) / 0.095) ** 2 + ((Y - 0.30) / 0.060) ** 2 < 1 + 0.9 * noise
        lv = float(np.quantile(H[lk], 0.12))
        w_ = T.blur(lk.astype(float), 9)
        H[:] = H * (1 - np.clip(1.6 * w_, 0, 1)) + lv * np.clip(1.6 * w_, 0, 1)
        H[lk] = lv
        Lc['slope'][:] = slope_of(H, size)
        cls[lk] = LC.WATER
        hold.update(t=t, lake=lk, snow=snow)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(22, rng, cover)
    cls, sl, t = Lc['cls'], Lc['slope'], hold['t']
    tussocks(sc, (cls == LC.ALPINE) | (cls == LC.GROUND), n=420)
    n = H.shape[0] - 1
    runs = []
    for ang in (200, 238, 285):                                   # three streams off the ice, toward the reader
        a = np.radians(ang)
        x, y = 0.60 + 0.235 * np.cos(a), 0.66 + 0.235 * np.sin(a)
        runs.append(downhill(H, x, y))
        stream(sc, runs[-1], 1.6, 3.8)
    for (i, f) in ((0, 0.30), (1, 0.42), (2, 0.62)):              # the fishes, at their elevations
        fish(sc, runs[i][int(f * (len(runs[i]) - 1))])
    meadow = np.isin(cls, [LC.ALPINE, LC.GROUND]) & (sl < 22)
    mark_near(sc, 'painter', 0.47, 0.15, cond=meadow, spread=0.015, flip=False)
    mark_near(sc, 'notes', 0.62, 0.17, cond=meadow, spread=0.015, flip=True)
    emit_trees(sc)
    return doc, sc


def fish(sc, p, dx=52, dy=-6, k=1.0):
    """The fishes of the aquatic Tableau Physique, beside the water they live in."""
    q = at(sc.H, *p) + np.array([dx, dy])
    svg = MK.mark('fish', q[0], q[1], P, FIG, anchor='centre', shadow=False, scale=k)
    w, h = MK.size('fish', FIG * k)
    box = (q[0] - w / 2, q[1] - h / 2, q[0] + w / 2, q[1] + h / 2)
    if svg:
        sc.doc.layer('People-animals').append(svg)
        sc.claim(box, 'fishes')


# ---------------------------------------------------------------------------
# small things people build and keep
# ---------------------------------------------------------------------------
def tinted(sc, role, x, y, flip=False, k=1.0, colour=None, dx=0, dy=0, claim=True, snow=False, what=None, **kw):
    """A library mark at (x, y), shifted on screen, in a colour of its own.
    snow=True draws it dark with a pale edge: the cream figures of the night
    palette disappear on snow and ice."""
    q = at(sc.H, x, y) + np.array([dx, dy])
    svg = MK.mark(role, q[0], q[1], P, FIG, flip=flip, scale=k, colour=P['tent'] if snow else colour,
                  halo_colour=P['snow'] if snow else None, **kw)
    if not svg:
        return None
    sc.doc.layer('People-animals').append(svg)
    w, h = MK.size(role, FIG * k)
    if claim:
        sc.claim((q[0] - w / 2, q[1] - h, q[0] + w / 2, q[1]), what or role, x, y, q[0], q[1])
    return q, w, h


def on_ice(draw, *a):
    """One of zoom.py's pale instruments, drawn dark: it stands on ice."""
    keep = P['light']
    P['light'] = P['tent']
    try:
        return draw(*a)
    finally:
        P['light'] = keep


def lane(sc, pts, w=5.4):
    """A road with its corners rounded, lying under whatever is built beside it."""
    p = np.asarray(pts, float)
    for _ in range(3):                                   # round the corners
        q = np.empty((2 * len(p) - 2, 2))
        q[0::2] = p[:-1] * 0.75 + p[1:] * 0.25; q[1::2] = p[:-1] * 0.25 + p[1:] * 0.75
        p = np.vstack([p[:1], q, p[-1:]])
    lay = sc.doc.layer('Streams')
    for r in Z.draped(sc.G, sc.H, F.densify(p, 0.003), 2):
        if len(r) > 15:
            k = np.ones(9) / 9
            m = np.stack([np.convolve(np.pad(r[:, i], 4, mode='edge'), k, 'valid') for i in (0, 1)], 1)
            m[0], m[-1] = r[0], r[-1]; r = m
        d = K.d_smooth(r, False, 1.0)
        lay.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="{w + 2.8:.1f}" stroke-opacity="0.5" stroke-linecap="round" stroke-linejoin="round"/>')
        lay.append(f'<path d="{d}" fill="none" stroke="{P["road"]}" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
    return p


def windows(sc, x, y, w, d, h, rows=3, cols=6):
    """Rows of windows on the two faces of a big building already standing at (x, y)."""
    k = 1.5 * ICON
    q = at(sc.H, x, y); w, d, h = w * k, d * k, h * k
    ux, vy = F.axes()
    a = q - ux * w / 2 - vy * d / 2
    out = ''
    for face, n, L in ((ux, cols, w), (vy, max(2, round(cols * d / w)), d)):
        for i in range(n):
            for j in range(rows):
                p = a + face * L * (i + 0.28) / n + np.array([0, -h * (0.14 + 0.82 * j / rows)])
                e = face * L * 0.44 / n; u = np.array([0, -h * 0.42 / rows])
                out += f'{screen_path([p, p + e, p + e + u, p + u])}Z'
    sc.doc.layer('Settlements').append(f'<path d="{out}" fill="{P["solar"]}" fill-opacity="0.8"/>')


def ruin(sc, x, y, w=6.5, d=5.0, h=3.4):
    """A house nobody lives in any more: four walls and no roof."""
    k = 1.5 * ICON
    q = at(sc.H, x, y); w, d, h = w * k, d * k, h * k
    ux, vy = F.axes()
    a = q - ux * w / 2 - vy * d / 2; b = a + ux * w; c = b + vy * d; e = a + vy * d
    up = lambda p, f: p + np.array([0, -h * f])
    lit, dark = F.mix(P['wallLit'], P['concrete'], 0.55), F.mix(P['wallShade'], P['shade'], 0.25)
    g = [f'<path d="{screen_path([e, c, up(c, 0.8), up((e + c) / 2, 0.55), up(e, 1.0)])}Z" fill="{dark}"/>',      # the far walls, seen from inside
         f'<path d="{screen_path([b, c, up(c, 0.8), up(b, 0.6)])}Z" fill="{F.mix(lit, dark, 0.4)}"/>',
         f'<path d="{screen_path([a, e, up(e, 1.0), up((a + e) / 2, 0.7), up(a, 0.9)])}Z" fill="{lit}"/>',        # the near walls, broken
         f'<path d="{screen_path([a, b, up(b, 0.6), up(a + (b - a) * 0.62, 0.42), up(a + (b - a) * 0.3, 0.75), up(a, 0.9)])}Z" fill="{dark}" stroke="{P["shade"]}" stroke-width="0.6"/>']
    sc.doc.layer('Settlements').append(''.join(g))
    sc.claim(Z.house_box(q[0], q[1], w, d, h), 'ruin', x, y, *q)


def wall_line(sc, pts):
    """A dry-stone wall: a pale beaded line on the ground."""
    lay = sc.doc.layer('Fields')
    for r in Z.draped(sc.G, sc.H, F.densify(np.asarray(pts, float), 0.004), 1.5):
        d = K.d_poly(r, False, 0.6)
        lay.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="5" stroke-opacity="0.45" stroke-linecap="round"/>')
        lay.append(f'<path d="{d}" fill="none" stroke="{P["waste"]}" stroke-width="3.4" stroke-dasharray="3.2 0.9"/>')


def plot(sc, c, hu, hv, ang, kind='green', walls=True, rows=9):
    """A field: a turned rectangle on the ground. kind: 'soil' is ploughed
    earth in furrows, 'green' a crop in rows."""
    ca, sa = np.cos(ang), np.sin(ang)
    P2 = lambda u, v: np.array([c[0] + u * ca - v * sa, c[1] + u * sa + v * ca])
    edge = np.array([P2(-hu, -hv), P2(hu, -hv), P2(hu, hv), P2(-hu, hv)])
    ring = F.densify(np.vstack([edge, edge[:1]]), 0.006)
    q = np.stack(V.project(ring[:, 0], ring[:, 1], V.sample(sc.H, ring[:, 0], ring[:, 1]) + 0.5), -1)
    fill, row, dash = {'soil': (P['fieldFallow'], P['soil'], ''),
                       'green': (P['fieldGreen'], P['treeLit'], ' stroke-dasharray="3.4 3"'),
                       'bright': (P['paddyGreen2'], P['treeLit'], ' stroke-dasharray="3.4 3"')}[kind]
    lay = sc.doc.layer('Fields')
    lay.append(f'<path d="{screen_path(q)}Z" fill="{fill}"/>')
    d = ''
    for v in np.linspace(-hv, hv, rows + 2)[1:-1]:
        ln = np.array([P2(u, v) for u in np.linspace(-hu * 0.95, hu * 0.95, 12)])
        s_ = np.stack(V.project(ln[:, 0], ln[:, 1], V.sample(sc.H, ln[:, 0], ln[:, 1]) + 0.7), -1)
        d += screen_path(s_)
    lay.append(f'<path d="{d}" fill="none" stroke="{row}" stroke-width="2.1" stroke-opacity="0.85" stroke-linecap="round"{dash}/>')
    if walls:
        wall_line(sc, np.vstack([edge, edge[:1]]))
    return P2


def flags(sc, a, b, n=14):
    """A line of prayer flags between two poles."""
    H, lay = sc.H, sc.doc.layer('Infrastructure')
    pa, pb = at(H, *a), at(H, *b)
    h = 9.5 * ICON                                       # pole height, px — adjust here
    ta, tb = pa - (0, h), pb - (0, h)
    m = (ta + tb) / 2 + (0, 0.13 * np.hypot(*(tb - ta)))
    for p, t_ in ((pa, ta), (pb, tb)):
        lay.append(f'<path d="M{f1(p[0])} {f1(p[1])}L{f1(t_[0])} {f1(t_[1])}" stroke="{P["benchLight"]}" stroke-width="2.6" stroke-linecap="round"/>')
    B = lambda u: (1 - u) ** 2 * ta + 2 * u * (1 - u) * m + u * u * tb
    lay.append(f'<path d="{screen_path([B(u) for u in np.linspace(0, 1, 24)])}" fill="none" stroke="{P["light"]}" stroke-width="0.9"/>')
    cols = [P['awning3'], P['whitewash'], P['red'], P['sapling'], P['awning2']]      # blue, white, red, green, yellow
    us = np.linspace(0.03, 0.97, n + 1)
    for i in range(n):
        p, q = B(us[i]), B(us[i] * 0.22 + us[i + 1] * 0.78)
        lay.append(f'<path d="M{f1(p[0])} {f1(p[1])}L{f1(q[0])} {f1(q[1])}l0 9.5L{f1(p[0])} {f1(p[1] + 9.5)}Z" fill="{cols[i % 5]}"/>')
    for p in (pa, pb):
        sc.claim((p[0] - 3, p[1] - h, p[0] + 3, p[1]), 'flag pole')
    sc.claim((min(ta[0], tb[0]), min(ta[1], tb[1]), max(ta[0], tb[0]), max(ta[1], tb[1]) + 16), 'flags')


# ---- 10 · Which direction for mountain food systems? --------------------------
def ghunsa(rng):
    hold = {}
    size = S.CLIPS[10]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)                                    # across the view, and into it
        ribs = T.ridged(X * 2.6 + 1, Y * 2.6, 5, seed=101)
        foot = 0.66 + 0.07 * np.sin(3.2 * a + 0.8)                # where the slopes begin
        up = np.clip(d - foot, 0, None)
        H = 1500 + 70 * d + 2300 * up ** 1.18 * (0.62 + 0.75 * ribs)
        H = H + 12 * T.fbm(X * 4, Y * 4, 2, seed=102)
        bed = F.densify(np.array([(0.865, 0.840), (0.915, 0.700), (0.870, 0.560), (0.800, 0.400), (0.760, 0.270), (0.690, 0.140), (0.650, -0.02)]), 0.004)
        k = np.ones(41) / 41                                      # the river's bed, worn into the floor — adjust its course here
        bed = np.stack([np.convolve(np.pad(bed[:, i], 20, mode='edge'), k, 'valid') for i in (0, 1)], 1)
        for w_, cut in ((0.045, 10.0), (0.018, 16.0)):
            H = H - cut * T.blur(polyline_mask(H.shape, bed[::4], w_).astype(float), 5)
        H = shape(wc, Lc, H, size, rough=0.55, seed=10)
        sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(X * 7, Y * 7, 3, seed=103)
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[(up > 0.015) & (t + 0.10 * noise < 0.46)] = LC.FOREST
        cls[t + 0.08 * noise > 0.52] = LC.SCREE
        cls[t + 0.10 * noise + 0.18 * (0.5 - ribs) > 0.62] = LC.SNOW
        hold.update(up=up, d=d, a=a, t=t, bed=bed)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(10, rng, cover)
    cls, sl, up = Lc['cls'], Lc['slope'], hold['up']
    tree_items(sc, {LC.FOREST: 0.85, LC.ALPINE: 0.02}, step=0.036, conifer=lambda z: True)
    # the river, out of the snow and across the valley floor
    run = hold['bed']
    run = run[(run[:, 1] > 0.003) & (run[:, 1] < 0.84)]
    stream(sc, run, 1.8, 4.6)
    # the water channel: taken off the stream and led level along the slope,
    # above the fields, with someone walking it
    z_ch = float(np.median(H[(up > 0.05) & (up < 0.075)]))
    zr = V.sample(H, run[:, 0], run[:, 1])
    take = run[int(np.argmin(np.abs(zr - z_ch)))]
    seg = canal(sc, z_ch, x_from=0.17, x_to=float(take[0]), near=take, width=3.4)
    # the fields: ploughed earth and the first green, each inside its stone wall
    ang = np.radians(-30)                                         # square to the view — adjust here
    ff = []
    for (x, y, hu, hv, kind) in FIELDS_10:
        plot(sc, (x, y), hu, hv, ang, kind)
        ff.append((x, y))
        q = ground_quad(H, x, y, hu * 0.7, hv * 0.7)
    plough_team(sc, *PLOUGH_10)
    for (x, y, role, fl) in HANDS_10:
        tinted(sc, role, x, y, flip=fl)
    # the village: timber houses under the slope, prayer flags, trekkers passing
    wood = dict(wallLit=P['benchLight'], wallShade=P['benchDark'])
    for (x, y, rf) in VILLAGE_10:
        house(sc, x, y, 6.6, 5.0, 4.2, 'gable', dict(wood, roof=P[rf]))
    flags(sc, (0.06, 0.775), (0.20, 0.765))
    # up the valley, houses left standing empty
    for (x, y) in RUINS_10:
        ruin(sc, x, y)
    mark_near(sc, 'trekker', 0.655, 0.40, cond=(cls == LC.ALPINE) & (sl < 22), spread=0.01, flip=False)
    if seg is not None and len(seg) > 20:
        p = seg[int(len(seg) * 0.55)]
        mark_near(sc, 'spade', p[0] - 0.012, p[1] + 0.045, cond=(up > 0.05), spread=0.02, flip=False)
    emit_trees(sc)
    return doc, sc


# the fields (x, y, half length, half width, kind), the plough team, the people,
# the houses and the empty houses — adjust the layout here
FIELDS_10 = [(0.400, 0.215, 0.170, 0.105, 'soil'), (0.130, 0.375, 0.110, 0.095, 'soil'),
             (0.510, 0.385, 0.085, 0.050, 'green'), (0.200, 0.135, 0.085, 0.060, 'green')]
PLOUGH_10 = (0.395, 0.255)
HANDS_10 = [(0.320, 0.175, 'planter', False), (0.400, 0.130, 'planter', False), (0.485, 0.085, 'planter', False),
            (0.105, 0.345, 'digger', False), (0.205, 0.300, 'villager', True)]
VILLAGE_10 = [(0.130, 0.660, 'metalRoof'), (0.270, 0.620, 'thatch'), (0.185, 0.545, 'metalRoof'), (0.350, 0.500, 'roofFlat')]
RUINS_10 = [(0.870, 0.360), (0.900, 0.240)]


def plough_team(sc, x, y):
    """A pair of yaks, the plough behind them and the ploughman."""
    q = at(sc.H, x, y)
    pl = sc.doc.layer('People-animals')
    w, h = MK.size('yak', FIG)
    col = P['animal']
    far, near = q + np.array([34, -27]), q                        # the pair, side by side
    man = q + np.array([w * 1.42, 8])
    for p, i in ((far, 0), (near, 1)):
        pl.append(MK.mark('yak', p[0], p[1], P, FIG, pick=i, colour=col) or '')
    # the beam from the yoke back to the share, and the handle up to his hand
    share = q + np.array([w * 0.86, 8]); yoke = q + np.array([-w * 0.12, -h * 0.72]); hand = man + np.array([-12, -44])
    beam = f'M{f1(yoke[0])} {f1(yoke[1])}L{f1(share[0] - 8)} {f1(share[1] - 14)}L{f1(share[0])} {f1(share[1])}M{f1(share[0] - 8)} {f1(share[1] - 14)}L{f1(hand[0])} {f1(hand[1])}'
    pl.append(f'<path d="{beam}" fill="none" stroke="{P["shade"]}" stroke-width="7" stroke-opacity="0.7" stroke-linejoin="round" stroke-linecap="round"/>')
    pl.append(f'<path d="{beam}" fill="none" stroke="{P["hat"]}" stroke-width="3.6" stroke-linejoin="round" stroke-linecap="round"/>')
    pl.append(MK.mark('walker', man[0], man[1], P, FIG, flip=True, pick=0) or '')
    sc.claim((q[0] - w * 0.6, q[1] - h - 24, q[0] + w * 0.6 + 30, q[1] + 2), 'plough team', x, y, *q)
    sc.claim((man[0] - 22, man[1] - 92, man[0] + 22, man[1]), 'ploughman', None, None, *man)


# ---- 18 · Who owns the fallow? -------------------------------------------------
def naga(rng):
    hold = {}
    size = S.CLIPS[18]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        # long ridges, one behind the other, as the hills stand on this border
        u = X * np.cos(0.42) - Y * np.sin(0.42); v = X * np.sin(0.42) + Y * np.cos(0.42)
        warp = 0.07 * T.fbm(X * 2.2, Y * 2.2, 3, seed=181)
        rid = 0.5 + 0.5 * np.cos(2 * np.pi * (v + warp - 0.43) / 0.56)
        H = 900 + 520 * d + 520 * rid ** 1.25 * (0.80 + 0.35 * np.sin(5.2 * u + 1.0)) + 150 * T.fbm(X * 4.5, Y * 4.5, 4, seed=182)
        H = shape(wc, Lc, H, size, rough=0.8, seed=18)
        # the mosaic: patches of ground that take their turn. Cells of a warped
        # grid of seeds, each one a field this year, a fallow or old forest
        r2 = np.random.default_rng(1804)
        px, py = F.jittered(0.135, r2, -0.1, 1.1, -0.1, 1.1, j=0.42)
        wx = X + 0.05 * T.fbm(X * 6, Y * 6, 3, seed=183); wy = Y + 0.05 * T.fbm(X * 6, Y * 6, 3, seed=184)
        best = np.full(X.shape, 9.0); cell = np.zeros(X.shape, int)
        for i, (cx, cy) in enumerate(zip(np.ravel(px), np.ravel(py))):
            q = (wx - cx) ** 2 + (wy - cy) ** 2
            m = q < best
            best[m] = q[m]; cell[m] = i
        kinds = r2.permutation(np.tile([0, 1, 2, 3, 1, 2, 3, 0, 2], 20)[: np.size(px)])   # how many of each — adjust here
        kind = kinds[cell]
        old = (d > 1.02) | (rid < 0.10)                           # old forest on the far ridge and in the gullies
        cls = np.array([LC.DRY, LC.TERRACE, LC.ALPINE, LC.FOREST], np.int8)[kind]
        cls[soft(old, 4)] = LC.FOREST
        vx, vy = VILLAGE_18
        vil = np.hypot((X - vx) / 1.35, Y - vy) < 0.125
        w_ = np.clip((0.19 - np.hypot((X - vx) / 1.35, Y - vy)) / 0.07, 0, 1)    # the village's level ground on its ridge
        zc = float(np.median(H[vil]))
        H[:] = H * (1 - w_) + (zc + 0.12 * (H - zc)) * w_
        Lc['slope'][:] = slope_of(H, size)
        cls[soft(vil, 3)] = LC.GROUND
        hold.update(cell=cell, kind=kind, rid=rid, d=d, vil=vil)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(18, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    jhum_marks(sc, cls == LC.DRY)
    tree_items(sc, {LC.FOREST: 0.95}, step=0.034, scale=2.8, conifer=lambda z: False)     # old forest
    tree_items(sc, {LC.ALPINE: 0.75}, step=0.034, scale=1.7, conifer=lambda z: False)     # a fallow of some years
    tree_items(sc, {LC.TERRACE: 0.75}, step=0.032, scale=1.5, shrub=True)                 # a young fallow
    vx, vy = VILLAGE_18
    for (dx, dy, rf) in HOUSES_18:
        house(sc, vx + dx, vy + dy, 7.2, 4.6, 3.6, 'gable', dict(wallLit=P['benchLight'], wallShade=P['benchDark'], roof=P[rf]))
    for (dx, dy) in GARDENS_18:
        garden(sc, vx + dx, vy + dy, 0.030, 0.022)
    # the village council under its tree, and the elders' talk
    for (dx, dy, role, fl) in COUNCIL_18:
        tinted(sc, role, vx + dx, vy + dy, flip=fl)
    orchard(sc, ORCHARD_18)
    mark_near(sc, 'picker', ORCHARD_18[0] - 0.115, ORCHARD_18[1] - 0.005, spread=0.008, flip=False)
    field = cls == LC.DRY
    inner = (wc['X'] > 0.10) & (wc['X'] < 0.90) & (wc['Y'] > 0.10) & (wc['Y'] < 0.88)       # away from the block's edges
    near = first(sc, field & inner & (sl < 32) & (np.hypot(wc['X'] - ORCHARD_18[0], wc['Y'] - ORCHARD_18[1]) > 0.14), n=6, spacing=0.20)
    for (x, y), role in zip(near, ('digger', 'planter', 'grower')):
        mark_near(sc, role, x, y, cond=field, spread=0.02, flip=False)
    path = first(sc, np.isin(cls, [LC.TERRACE, LC.ALPINE]) & inner & (sl < 26) & (hold['d'] < 0.70), n=12, spacing=0.12)
    for (x, y) in path:
        if mark_near(sc, 'fodder', x, y, spread=0.005, tries=3, flip=False):
            break
    emit_trees(sc)
    return doc, sc


VILLAGE_18 = (0.52, 0.50)                                # where the village stands — adjust here
HOUSES_18 = [(-0.030, 0.085, 'metalRoof'), (0.085, 0.060, 'thatch'), (-0.130, 0.030, 'thatch'), (0.165, -0.015, 'metalRoof')]
GARDENS_18 = [(-0.150, -0.060), (-0.075, -0.095)]
COUNCIL_18 = [(-0.015, -0.015, 'villager', False), (0.045, -0.045, 'woman', False), (0.105, -0.070, 'walker', True)]
ORCHARD_18 = (0.735, 0.235)                              # the fenced orchard, down the ridge — adjust here


def orchard(sc, c, hu=0.088, hv=0.066, ang=-0.42):
    """A planted orchard in straight rows behind its own fence: land someone
    has begun to call theirs."""
    ca, sa = np.cos(ang), np.sin(ang)
    P2 = lambda u, v: np.array([c[0] + u * ca - v * sa, c[1] + u * sa + v * ca])
    H = sc.H
    edge = np.array([P2(-hu, -hv), P2(hu, -hv), P2(hu, hv), P2(-hu, hv)])
    ring = F.densify(np.vstack([edge, edge[:1]]), 0.006)
    q = np.stack(V.project(ring[:, 0], ring[:, 1], V.sample(H, ring[:, 0], ring[:, 1]) + 0.5), -1)
    sc.doc.layer('Fields').append(f'<path d="{screen_path(q)}Z" fill="{P["fieldGreen"]}"/>')
    inf = sc.doc.layer('Infrastructure')
    hp = 2.0 * ICON
    inf.append(f'<path d="{screen_path(q - (0, hp * 0.55))}Z{screen_path(q - (0, hp * 0.95))}Z" fill="none" stroke="{P["benchLight"]}" stroke-width="1.3"/>')
    inf.append('<path d="' + ''.join(f'M{f1(a)} {f1(b)}l0 {f1(-hp)}' for a, b in q[::4]) + f'" stroke="{P["benchLight"]}" stroke-width="1.8"/>')
    for v in np.linspace(hv * 0.68, -hv * 0.68, 3):
        for u in np.linspace(-hu * 0.80, hu * 0.80, 5):
            t_ = at(H, *P2(u, v))
            inf.append(Z.sapling(t_[0], t_[1], 1.9))
    sc.claim((q[:, 0].min() - 2, q[:, 1].min() - 26, q[:, 0].max() + 2, q[:, 1].max() + 1), 'orchard', c[0], c[1], *q.mean(0))


def jhum_marks(sc, mask, n=520):
    """This year's fields on a slope: rows of crop between blackened stumps."""
    H, G, rng = sc.H, sc.G, sc.rng
    js, is_ = np.nonzero(mask)
    N = H.shape[0] - 1
    crop, stumps = [], []
    for k in rng.permutation(len(js))[:n]:
        x, y = is_[k] / N, js[k] / N
        if not (0.01 < x < 0.99 and 0.01 < y < 0.99) or not visible(G, H, x, y, 1):
            continue
        q = at(H, x, y)
        if rng.random() < 0.10:
            stumps.append(f'M{f1(q[0])} {f1(q[1])}l0 {f1(-5 - 4 * rng.random())}')
        else:
            crop.append(f'M{f1(q[0] - 2.6)} {f1(q[1] - 3.6)}l2.6 3.6l2.6 -3.6M{f1(q[0])} {f1(q[1])}l0 -5')
    lay = sc.doc.layer('Fields')
    lay.append(f'<path d="{"".join(crop)}" fill="none" stroke="{P["paddyGreen2"]}" stroke-width="1.3" stroke-opacity="0.9"/>')
    lay.append(f'<path d="{"".join(stumps)}" fill="none" stroke="{P["pitShadow"]}" stroke-width="3.4" stroke-linecap="round"/>')


# ---- 6 · Trap or refuge for alpine species? -------------------------------------
def summit(rng):
    hold = {}
    size = S.CLIPS[6]['size']
    cx, cy = 0.60, 0.62

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        r = np.hypot(X - cx, Y - cy); th = np.arctan2(Y - cy, X - cx)
        g = T.ridged(np.cos(th) * 1.5 + 2 + r, np.sin(th) * 1.5 + r, 4, seed=61)
        t = np.clip(1 - r / 0.82, 0, 1)
        H = 1750 + 980 * t ** 1.9 * (0.86 + 0.28 * g) + 46 * T.fbm(X * 5, Y * 5, 4, seed=62)
        H = np.where(H > 2560, 2560 + 0.35 * (H - 2560), H)                          # the top is rounded
        H = shape(wc, Lc, H, size, rough=0.55, seed=6)
        for dx, dy in PLOTS_6:                                    # the plots are laid out on even ground
            rp = np.maximum(np.abs(X - cx - dx), np.abs(Y - cy - dy))
            k = rp < 0.060
            A = np.stack([X[k], Y[k], np.ones(k.sum())], 1)
            c = np.linalg.lstsq(A, H[k], rcond=None)[0]
            w_ = np.clip((0.085 - rp) / 0.035, 0, 1)
            H[:] = H * (1 - w_) + (c[0] * X + c[1] * Y + c[2] + 0.12 * (H - c[0] * X - c[1] * Y - c[2])) * w_
        Lc['slope'][:] = slope_of(H, size)
        noise = T.fbm(X * 8, Y * 8, 3, seed=63)
        z = t + 0.06 * noise + 0.12 * (g - 0.5)
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[z < 0.42] = LC.GROUND                                 # dwarf-shrub heath
        cls[z < 0.27] = LC.FOREST
        cls[z > 0.66] = LC.SCREE
        cls[(z > 0.66) & (noise > 0.16)] = LC.ROCK
        snow = (T.fbm(X * 6.2 + 4, Y * 6.2, 3, seed=64) > 0.27) & (z > 0.50) & (r > 0.10)
        cls[soft(snow, 3)] = LC.SNOW                              # the last snow patches of early summer
        hold.update(t=t, z=z, r=r)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(6, rng, cover)
    cls, sl, z = Lc['cls'], Lc['slope'], hold['z']
    tree_items(sc, {LC.FOREST: 0.85}, step=0.042, conifer=lambda z_: True)
    # shrubs climbing: thick in the heath, thinning out toward the summit
    tree_items(sc, {LC.GROUND: 0.80, LC.ALPINE: 0.16}, step=0.030, scale=1.8, shrub=True)
    cushions(sc, (z > 0.48) & (cls != LC.SNOW), z)
    q0 = at(H, cx, cy)
    # GLORIA's four plots, one on each side of the summit, tied to its highest point
    for (dx, dy) in PLOTS_6:
        gloria(sc, (cx, cy), (cx + dx, cy + dy))
    cairn(sc, cx, cy)
    for (x, y, role, fl) in ((cx - 0.275, cy - 0.085, 'planter', False), (cx + 0.130, cy - 0.215, 'photographer', True),
                             (cx - 0.130, cy - 0.300, 'notes', False), (cx + 0.150, cy - 0.320, 'mapreader', False)):
        mark_near(sc, role, x, y, cond=(cls != LC.SNOW), spread=0.006, flip=fl)
    for (dx, dy, role, fl, pick) in ANIMALS_6:
        tinted(sc, role, cx + dx, cy + dy, flip=fl, pick=pick)
    doc.layer('People-animals').append(MK.mark('eagle', *EAGLE_6, P, FIG, anchor='centre', shadow=False, halo=False, flip=True))
    emit_trees(sc)
    return doc, sc


# the animals of the high slopes, around the summit, and the eagle above them
# (px on the drawing) — adjust here
ANIMALS_6 = [(-0.420, -0.085, 'ibex', False, 0), (-0.330, -0.215, 'ibex', False, 0), (0.270, -0.395, 'ibex', True, 0),
             (0.020, -0.430, 'marmot', False, 0), (0.085, -0.475, 'marmot', True, 1)]
EAGLE_6 = (560, 300)
PLOTS_6 = ((-0.180, -0.040), (0.015, -0.190), (0.195, -0.02), (0.0, 0.165))   # around the summit — adjust here


def gloria(sc, top, c, half=0.042):
    """A 3 x 3 cluster of survey squares, and the line from the summit to it."""
    H, G = sc.H, sc.G
    lay = sc.doc.layer('Infrastructure')
    for r in Z.draped(G, H, F.densify(np.array([top, c]), 0.004), 2):
        lay.append(f'<path d="{K.d_poly(r, False, 0.8)}" fill="none" stroke="{P["awning2"]}" stroke-width="1.5" stroke-dasharray="6 5" stroke-opacity="0.8"/>')
    if not visible(G, H, *c):
        return
    q = np.array(ground_quad(H, *c, half, half))
    area = 0.5 * abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)))
    if area < 2500:                                       # on the far side, seen edge-on: the line is enough
        return
    lay.append(f'<path d="{screen_path(q)}Z" fill="{P["alpine"]}" fill-opacity="0.75"/>')
    d = ''
    for t in np.linspace(0, 1, 4):
        for a, b in ((-1, 0), (0, 1)):
            u = -half + 2 * half * t
            ln = [(c[0] + u, c[1] - half), (c[0] + u, c[1] + half)] if a else [(c[0] - half, c[1] + u), (c[0] + half, c[1] + u)]
            ln = F.densify(np.array(ln), 0.01)
            d += screen_path(np.stack(V.project(ln[:, 0], ln[:, 1], V.sample(H, ln[:, 0], ln[:, 1]) + 1.2), -1))
    lay.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="4.4" stroke-opacity="0.5"/>')
    lay.append(f'<path d="{d}" fill="none" stroke="{P["awning2"]}" stroke-width="2.2"/>')
    q = np.array(q)
    sc.claim((q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()), 'survey plot', c[0], c[1], *q.mean(0))


def cairn(sc, x, y):
    q = at(sc.H, x, y)
    g = ''
    for i, (w, h) in enumerate(((26, 8), (20, 8), (14, 7), (8, 6))):
        g += f'<rect x="{f1(q[0] - w / 2)}" y="{f1(q[1] - 8 * (i + 1) + 2)}" width="{w}" height="{h}" rx="3" fill="{P["wasteTop"]}" stroke="{P["shade"]}" stroke-width="0.8"/>'
    sc.doc.layer('Infrastructure').append(g)
    sc.claim((q[0] - 14, q[1] - 34, q[0] + 14, q[1] + 2), 'cairn', None, None, *q)


def cushions(sc, mask, z, n=620):
    """Cushion plants in flower, thickest where the ground is highest."""
    H, G, rng = sc.H, sc.G, sc.rng
    js, is_ = np.nonzero(mask)
    N = H.shape[0] - 1
    pick = rng.permutation(len(js))[:n]
    green, flower = [], {c: [] for c in ('red', 'whitewash', 'awning2')}
    for k in pick:
        x, y = is_[k] / N, js[k] / N
        if not (0.01 < x < 0.99 and 0.01 < y < 0.99) or not visible(G, H, x, y, 1):
            continue
        q = at(H, x, y); r = 2.6 + 2.4 * rng.random()
        green.append(f'M{f1(q[0] - r * 1.5)} {f1(q[1])}a{f1(r * 1.5)} {f1(r * 1.1)} 0 0 1 {f1(3 * r)} 0Z')
        c = ('red', 'whitewash', 'awning2')[int(rng.choice(3, p=(0.5, 0.3, 0.2)))]
        for _ in range(3):
            a, b = q[0] + rng.normal(0, r * 0.6), q[1] - r * 0.5 + rng.normal(0, r * 0.2)
            flower[c].append(f'M{f1(a - 1.2)} {f1(b)}a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0 -2.4 0Z')
    lay = sc.doc.layer('Fields')
    lay.append(f'<path d="{"".join(green)}" fill="{P["sapling"]}" fill-opacity="0.8"/>')
    for c, d in flower.items():
        lay.append(f'<path d="{"".join(d)}" fill="{P[c]}"/>')


# ---- 13 · Glacier tourism in transition ------------------------------------------
ICE_13 = ((0.30, -0.10), (0.90, 1.00))                   # the glacier's valley, mouth to head
SNOUT = 0.52                                             # where the ice ends now along it — adjust here


def lookout(rng):
    hold = {}
    size = S.CLIPS[13]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        t, s = axis(*ICE_13, X, Y)
        s = s - bend_13(t); a = np.abs(s)
        ribs = T.ridged(X * 3.6 + 7, Y * 3.6, 5, seed=131)
        floor = 1500 + 520 * np.clip(t, 0, 1.1)
        half = 0.115
        wall = np.clip(a - half, 0, None)
        H = floor + 2350 * wall ** 1.10 * (0.72 + 0.6 * ribs) + 700 * T.smoothstep(0.84, 1.08, t) * (0.5 + 0.7 * ribs)
        # the shoulder the railway climbs to, level above the old ice edge
        b = on_axis(*ICE_13, *SHOULDER)
        rb = np.hypot(X - b[0], Y - b[1])
        w_ = np.clip((0.215 - rb) / 0.075, 0, 1)
        zb = float(1500 + 520 * SHOULDER[0] + 430)
        H = H * (1 - w_) + (zb + 0.06 * (H - zb)) * w_
        H = shape(wc, Lc, H, size, rough=0.7, seed=13)
        noise = T.fbm(X * 7, Y * 7, 3, seed=132)
        old = floor + 330 + 60 * np.clip(t, 0, 1)                  # how high the ice once stood — adjust here
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        z = H + 90 * noise
        cls[(z < 2160) & (H > old)] = LC.FOREST
        cls[z > 2420] = LC.ROCK
        cls[z + 220 * (0.5 - ribs) > 2780] = LC.SNOW
        trim = (H < old + 18 * noise) & (a < 0.42)
        cls[trim] = LC.FOREFIELD                                   # bare to the line the ice once reached
        # the ice itself: still a river of ice, sunk between its walls, ending at a lake
        ice = (t > SNOUT + 3.4 * a * a + 0.012 * noise) & (a < half + 0.004 + 0.035 * noise + 0.35 * np.clip(t - 0.88, 0, 1))
        ice = soft(ice, 3)
        H[ice] += 70 * np.clip(1 - (a[ice] / (half + 0.02)) ** 2, 0, 1) * np.clip((t[ice] - SNOUT) / 0.06, 0.25, 1)
        cls[ice] = LC.GLACIER
        lk = (((t - SNOUT + 0.02) / 0.125) ** 2 + (s / (half * 0.98)) ** 2 < 1 + 0.5 * noise) & (t < SNOUT + 0.07) & ~ice
        lk = soft(lk, 2) & ~ice
        if lk.any():
            H[lk] = float(np.quantile(H[lk], 0.3))
            cls[lk] = LC.WATER
        # the rock spur that comes down the wall between the terrace and the
        # ice, across the railway's way, which the tunnel goes through
        c = on_axis(*ICE_13, *SPUR)
        al, ac = axis(c, c + RAIL_DIR, X, Y)                       # along the railway from the tunnel's mouth, and across it
        cut = 430 * np.exp(-((al + 0.064) / 0.048) ** 4) * np.clip(1 - np.abs(ac - 0.03) / 0.13, 0, 1) ** 0.7     # the gully the viaduct crosses
        H[~lk] = np.maximum(np.minimum(H, floor + 60), H - cut)[~lk]
        crest = RAIL_Z + 450 + 350 * np.clip(-ac - 0.02, 0, 1) - 4200 * np.clip(ac - 0.030, 0, 1) - 60000 * np.clip(ac - 0.072, 0, 1) ** 1.6 + 420 * (ribs - 0.5) + 160 * noise
        off = al - 0.055 - 0.018 * noise
        top = crest - np.where(off < 0, 7600, 8200) * np.abs(off) - 16000 * np.clip(-off - 0.058, 0, 1) + 240 * (T.ridged(X * 9, Y * 9, 3, seed=133) - 0.5)
        spur = (top > H + 8) & (np.abs(off) < 0.16) & (ac > -0.30) & (ac < 0.20) & (rb > 0.185)
        H[spur] = top[spur]
        cls[soft(spur, 1)] = LC.ROCK
        Lc['slope'][:] = slope_of(H, size)
        bench = rb < 0.165
        cls[bench] = LC.ALPINE
        hold.update(t=t, s=s, a=a, ice=ice & ~spur, lake=lk, old=old, bench=bench, spur=T.blur(spur.astype(float), 6) > 0.05)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(13, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    tree_items(sc, {LC.FOREST: 0.85}, step=0.038, conifer=lambda z: True)
    ice_lines(sc, hold['ice'], ICE_13)
    run = downhill(H, *on_axis(*ICE_13, SNOUT - 0.15, bend_13(SNOUT - 0.15)))
    stream(sc, run, 2.0, 4.0)
    old_edge(sc, hold['t'], hold['a'], hold['old'], hold['spur'])
    b = on_axis(*ICE_13, *SHOULDER)
    cog_railway(sc, b)
    ice_cave(sc)
    for (dx, dy, role, fl) in VISITORS_13:
        mark_near(sc, role, b[0] + dx, b[1] + dy, cond=hold['bench'], spread=0.006, flip=fl)
    for (tt, ss, role) in GUESTS_13:
        tinted(sc, role, *on_axis(*ICE_13, tt, ss + bend_13(tt)), snow=True, pick=0)
    # the old snouts, marked on the ground the ice has left
    for tt in (0.175, 0.250, 0.330):
        x, y = on_axis(*ICE_13, tt, 0.075 + bend_13(tt))
        if visible(G, H, x, y):
            q = at(H, x, y)
            sc.doc.layer('Infrastructure').append(Z.stake(q[0], q[1], 0.42 * ICON))
            sc.claim((q[0] - 8, q[1] - 12 * ICON, q[0] + 8, q[1]), 'year post', x, y, *q)
    emit_trees(sc)
    return doc, sc


# the railway beyond the terrace: the tunnel's mouth (along the valley, across
# it), the line's direction there, its height and the viaduct's length — adjust here
SPUR = (0.530, -0.085)
RAIL_DIR = np.array([0.976, 0.218])
RAIL_Z = 2110.0
VIADUCT = 0.130
SHOULDER = (0.42, -0.315)                                # the terrace: along the valley, and to its left — adjust here
VISITORS_13 = [(0.125, 0.030, 'photographer', False), (0.085, 0.080, 'watcher', False),
               (-0.130, 0.030, 'trekker', False)]


GUESTS_13 = [(0.556, -0.008, 'trekker')]                 # on the way to the ice cave — adjust here


def bend_13(t):
    """How far the glacier's valley swings off its straight line."""
    return 0.075 * np.sin(4.6 * t - 0.4)


def ice_lines(sc, ice, ax, n=9):
    """Crevasses across the ice, and the dirt bands that bend with its flow."""
    H, G, rng = sc.H, sc.G, sc.rng
    lay = sc.doc.layer('Fields')
    d = ''
    for tt in np.arange(SNOUT + 0.03, 0.88, 0.028):
        for side in (-1, 1):
            s0 = side * (0.045 + 0.055 * rng.random()); L = 0.028 + 0.03 * rng.random()
            u = np.linspace(0, 1, 8)
            p = on_axis(*ax, tt - 0.020 * u, s0 + side * L * u + bend_13(tt))
            ok = [ice[ij(H, *q)] and visible(G, H, *q) for q in p]
            if all(ok):
                d += screen_path(np.stack(V.project(p[:, 0], p[:, 1], V.sample(H, p[:, 0], p[:, 1]) + 1), -1))
    lay.append(f'<path d="{d}" fill="none" stroke="{P["crevasse"]}" stroke-width="2.2" stroke-opacity="0.8" stroke-linecap="round"/>')


def old_edge(sc, t, a, old, spur):
    """The line the ice once reached along both walls."""
    H, G = sc.H, sc.G
    lay = sc.doc.layer('Fields')
    D = H - old
    for _, seg in R.world_lines(D, [0.0], (a < 0.42) & (t > -0.05) & (t < 0.95) & ~spur):
        if len(seg) < 30:
            continue
        for r in Z.draped(G, H, seg, 2):
            lay.append(f'<path d="{K.d_smooth(r, False, 1.4)}" fill="none" stroke="{P["moraineCrest"]}" stroke-width="2.6" stroke-dasharray="10 7" stroke-opacity="0.95" stroke-linecap="round"/>')


def cog_railway(sc, b):
    """The rack railway: up from the valley to the terrace's station, and on over
    a viaduct into the tunnel through the spur, one unbroken line."""
    H, G = sc.H, sc.G
    inf = sc.doc.layer('Infrastructure')
    mouth = on_axis(*ICE_13, *SPUR)                      # the tunnel's mouth
    edge = mouth - RAIL_DIR * VIADUCT                    # where the viaduct leaves the terrace
    ground = np.array([on_axis(*ICE_13, -0.07, -0.222), on_axis(*ICE_13, 0.02, -0.235), on_axis(*ICE_13, 0.16, -0.265),
                       b + (-0.140, -0.095), b + (-0.120, -0.010), b + (-0.060, -0.005), b + (0.040, -0.062), edge - RAIL_DIR * 0.030, edge])
    line = F.densify(ground, 0.004)
    k = np.ones(21) / 21
    line = np.stack([np.convolve(np.pad(line[:, i], 10, mode='edge'), k, 'valid') for i in (0, 1)], 1)
    line = line[(line[:, 0] > 0.002) & (line[:, 1] > 0.0005)]                     # it leaves over the block's edge
    z = V.sample(H, line[:, 0], line[:, 1])
    z = np.convolve(np.pad(z, 10, mode='edge'), k, 'valid')
    m = len(line)
    span = edge + (mouth - edge) * np.linspace(0, 1, 40)[1:, None]
    zs = z[-1] + (RAIL_Z - z[-1]) * T.smoothstep(0, 1, np.linspace(0, 1, 40)[1:])
    line, z = np.vstack([line, span]), np.concatenate([z, zs])
    q = np.stack(V.project(line[:, 0], line[:, 1], z + 2), -1)
    tunnel_mouth(sc, mouth, RAIL_Z)
    viaduct(sc, line[m - 1:], z[m - 1:])
    d = screen_path(q)
    inf.append(f'<path d="{screen_path(q[:m])}" fill="none" stroke="{P["shade"]}" stroke-width="11" stroke-opacity="0.55" stroke-linejoin="round"/>')
    inf.append(f'<path d="{d}" fill="none" stroke="{P["waste"]}" stroke-width="8" stroke-linejoin="round"/>')
    inf.append(f'<path d="{d}" fill="none" stroke="{P["pitShadow"]}" stroke-width="6.5" stroke-dasharray="1.8 4.4"/>')
    for o in (-2.2, 2.2):
        inf.append(f'<path d="{screen_path(q + np.array([0.35 * o, o]))}" fill="none" stroke="{P["light"]}" stroke-width="1.1"/>')
    for a0, a1 in zip(q[:-1:8], q[8::8]):
        sc.claim((min(a0[0], a1[0]) - 8, min(a0[1], a1[1]) - 8, max(a0[0], a1[0]) + 8, max(a0[1], a1[1]) + 6), 'railway')
    # the train: two red cars on the line
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    for back in (168, 106):                               # standing at the platform, this many px before the viaduct — adjust here
        i = int(np.argmin(np.abs(cum - (cum[m - 1] - back)))); c = q[i]; e = q[i + 6] - q[i - 6]; e = e / np.hypot(*e)
        car(inf, c, e)
        sc.claim((c[0] - 32, c[1] - 40, c[0] + 34, c[1] + 4), 'train')
    house(sc, b[0] - 0.020, b[1] + 0.085, 9.5, 4.6, 5.4, 'gable', dict(wallLit=P['whitewash'], wallShade=P['concrete'], roof=P['roof']))
    windows(sc, b[0] - 0.020, b[1] + 0.085, 9.5, 4.6, 5.4, rows=2, cols=5)


def viaduct(sc, line, z, n=5):
    """Stone arches carrying the line from the terrace to the spur."""
    H = sc.H
    inf = sc.doc.layer('Infrastructure')
    m = len(line)
    deck = np.stack(V.project(line[:, 0], line[:, 1], z), -1)
    foot = np.stack(V.project(line[:, 0], line[:, 1], np.minimum(V.sample(H, line[:, 0], line[:, 1]), z)), -1)
    at_ = np.linspace(0, m - 1, n + 1)
    pt = lambda f, A: np.array([np.interp(f, np.arange(m), A[:, i]) for i in (0, 1)])
    d = screen_path([pt(f, deck) for f in np.linspace(0, m - 1, 24)])
    thick, pier = 13, 4.2                                # px: the deck's depth and half a pier's width — adjust here
    for a, b in list(zip(at_[:-1], at_[1:]))[::-1]:      # back along the underside, arch by arch
        A, B = pt(a, deck), pt(b, deck)
        fa, fb = pt(a, foot), pt(b, foot)
        x0, x1 = A[0] + pier, B[0] - pier
        r = (x1 - x0) / 2
        y0, y1 = A[1] + thick + r, B[1] + thick + r
        fy = lambda x: np.interp(x, foot[:, 0], foot[:, 1])
        d += f'L{f1(B[0])} {f1(max(fb[1], B[1] + thick))}L{f1(x1)} {f1(max(fy(x1) + 2, B[1] + thick))}'
        if fy(x1) > y1 and fy(x0) > y0:
            d += f'L{f1(x1)} {f1(y1)}A{f1(r)} {f1(r)} 0 0 0 {f1(x0)} {f1(y0)}'
        d += f'L{f1(x0)} {f1(max(fy(x0) + 2, A[1] + thick))}L{f1(A[0])} {f1(max(fa[1], A[1] + thick))}'
    inf.append(f'<path d="{d}Z" fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="1.2" stroke-linejoin="round"/>')
    inf.append(f'<path d="{screen_path([p + (0, 6) for p in deck])}" fill="none" stroke="{P["whitewash"]}" stroke-width="2.4" stroke-opacity="0.85"/>')
    for a0, a1, b0 in zip(deck[:-1:6], deck[6::6], foot[::6]):
        sc.claim((a0[0] - 4, a1[1] - 6, a1[0] + 4, b0[1]), 'viaduct')


def tunnel_mouth(sc, c, z, half=0.027, wall=0.046):
    """The tunnel's stone portal, facing back down the line."""
    inf = sc.doc.layer('Infrastructure')
    across = np.array([RAIL_DIR[1], -RAIL_DIR[0]])       # along the portal's face, to the right
    dz = 1 / float(V.project(0.5, 0.5, 0.0)[1] - V.project(0.5, 0.5, 1.0)[1])       # metres to a px
    def p(u, h):                                          # u across the face, h px up from the rails
        q = c + across * u
        return np.array(V.project(q[0], q[1], z + h * dz), float)
    th = np.linspace(0, np.pi, 17)
    front = [p(-wall, -16), p(-wall, 37), p(-wall * 0.55, 49), p(wall * 0.55, 49), p(wall, 37), p(wall, -16)]
    hole = [p(-half, -3)] + [p(-half * np.cos(t), 16 + 19 * np.sin(t)) for t in th] + [p(half, -3)]
    ring = [p(-half * 1.28, -3)] + [p(-half * 1.28 * np.cos(t), 16 + 24 * np.sin(t)) for t in th] + [p(half * 1.28, -3)]
    inf.append(f'<path d="{screen_path(front)}Z" fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="1.2" stroke-linejoin="round"/>')
    inf.append(f'<path d="{screen_path(ring)}Z" fill="{P["whitewash"]}"/>')
    inf.append(f'<path d="{screen_path(hole)}Z" fill="{P["shade"]}" stroke="{P["shade"]}" stroke-width="1"/>')
    xs, ys = zip(*front)
    sc.claim((min(xs), min(ys), max(xs), max(ys)), 'tunnel')


def car(lay, c, e, L=58, h=27):
    """One railway car standing on the line at c, along the direction e."""
    n = np.array([0, -1.0])
    a, b = c - e * L / 2, c + e * L / 2
    lift = np.array([0, -3.0])
    a, b = a + lift, b + lift
    top = [a + n * h, b + n * h]
    lay.append(f'<path d="{screen_path([a, b, top[1], top[0]])}Z" fill="{P["red"]}" stroke="{P["shade"]}" stroke-width="1.1" stroke-linejoin="round"/>')
    lay.append(f'<path d="{screen_path([top[0], top[1], top[1] + (5, -6), top[0] + (5, -6)])}Z" fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="0.9" stroke-linejoin="round"/>')
    for f in (0.14, 0.40, 0.66):
        p, q = a + (b - a) * f, a + (b - a) * (f + 0.18)
        lay.append(f'<path d="{screen_path([p + n * h * 0.45, q + n * h * 0.45, q + n * h * 0.84, p + n * h * 0.84])}Z" fill="{P["solar"]}"/>')


def ice_cave(sc):
    """The ice cave's mouth, under the white blankets that slow its melting."""
    x, y = on_axis(*ICE_13, SNOUT + 0.090, 0.066 + bend_13(SNOUT + 0.090))
    q = at(sc.H, x, y)
    inf = sc.doc.layer('Infrastructure')
    w = 36
    inf.append(f'<path d="M{f1(q[0] - w * 1.5)} {f1(q[1] + 4)}Q{f1(q[0] - w * 1.2)} {f1(q[1] - 34)} {f1(q[0])} {f1(q[1] - 40)}Q{f1(q[0] + w * 1.3)} {f1(q[1] - 36)} {f1(q[0] + w * 1.6)} {f1(q[1] - 2)}Z" '
               f'fill="{P["whitewash"]}" stroke="{P["shade"]}" stroke-width="1.2" stroke-opacity="0.7"/>')
    inf.append(f'<path d="M{f1(q[0] - w * 0.8)} {f1(q[1] - 24)}q8 12 5 25M{f1(q[0] + w * 0.75)} {f1(q[1] - 27)}q8 12 10 25" fill="none" stroke="{P["inkSoft"]}" stroke-width="1.4"/>')
    inf.append(f'<path d="M{f1(q[0] - 14)} {f1(q[1] + 3)}l0 -13a14 13 0 0 1 28 0l0 12Z" fill="{P["crevasse"]}" stroke="{P["shade"]}" stroke-width="1.2"/>')
    sc.claim((q[0] - w * 1.6, q[1] - 42, q[0] + w * 1.7, q[1] + 6), 'ice cave', x, y, *q)


# ---- 7 · Forests, soils and carbon ------------------------------------------------
def forests(rng):
    hold = {}
    size = S.CLIPS[7]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 2.4 + 3, Y * 2.4, 5, seed=71)
        e = np.clip((d - 0.10) / 1.25, 0, 1)
        H = 800 + 1750 * e ** 1.12 * (0.74 + 0.42 * ribs) + 70 * T.fbm(X * 4, Y * 4, 4, seed=72)
        H = shape(wc, Lc, H, size, rough=0.7, seed=7)
        sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(X * 6, Y * 6, 3, seed=73)
        z = t + 0.06 * noise
        cls = np.full(H.shape, LC.FOREST, np.int8)
        cls[z < 0.20] = LC.DRY                                    # drought: the lowest forest is dying back
        cls[z > 0.66] = LC.ALPINE                                 # the treeline, and the meadows above it
        cls[z > 0.86] = LC.SCREE
        cls[z + 0.20 * (0.5 - ribs) > 0.97] = LC.SNOW
        burn = ((X - BURN_7[0]) / 0.125) ** 2 + ((Y - BURN_7[1]) / 0.105) ** 2 < 1 + 3.0 * noise + 0.8 * T.fbm(X * 16, Y * 16, 2, seed=74)
        burn = soft(burn, 3)
        cls[burn] = LC.DRYROCK                                    # where fire has been through
        hold.update(z=z, burn=burn)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(7, rng, cover)
    cls, sl, z = Lc['cls'], Lc['slope'], hold['z']
    lo, hi = height_t(H)[1:]
    # conifers above, broadleaves below, and young trees moving up past the treeline
    tree_items(sc, {LC.FOREST: 0.95}, step=0.032, scale=2.7, conifer=lambda h: (h - lo) / (hi - lo) > 0.40 + 0.10 * rng.random())
    Ly = dict(Lc); Ly['cls'] = np.where((cls == LC.ALPINE) & (z < 0.83), 1, 0).astype(np.int8) * LC.ALPINE
    sc.Lc = Ly
    tree_items(sc, {LC.ALPINE: 0.42}, step=0.034, scale=1.25, conifer=lambda h: True)
    sc.Lc = Lc
    araucarias(sc, (z > 0.58) & (z < 0.70) & (sl < 34), n=9)
    snags(sc, cls == LC.DRY, 0.55, dry=True)
    tree_items(sc, {LC.DRY: 0.30}, step=0.040, scale=2.2, conifer=lambda h: False)
    snags(sc, hold['burn'], 0.85, dry=False)
    # the monitoring plot: stakes and string round measured trees, and the people measuring
    x, y = PLOT_7
    forest_plot(sc, x, y)
    for (dx, dy, role, fl) in ((-0.120, -0.015, 'notes', False), (0.035, -0.125, 'mapreader', False)):
        mark_near(sc, role, x + dx, y + dy, spread=0.006, flip=fl)
    q = at(H, x, y)
    svg = MK.mark('drone', q[0] + 12, q[1] - 205, P, FIG, anchor='centre', shadow=False)
    if svg:
        doc.layer('People-animals').append(svg)
        sc.claim((q[0] - 40, q[1] - 235, q[0] + 64, q[1] - 180), 'survey drone')
    emit_trees(sc)
    return doc, sc


BURN_7 = (0.735, 0.500)                                  # where the fire went through — adjust here
PLOT_7 = (0.360, 0.450)                                  # where the monitoring plot lies — adjust here


def snags(sc, mask, dens, dry=True, step=0.030):
    """Dead trees: bare trunks with broken branches, and in a burn the fallen ones too."""
    G, H, rng = sc.G, sc.H, sc.rng
    X, Y = F.jittered(step, rng)
    ok = V.nearest(mask, X, Y) & (rng.random(X.shape) < dens)
    d, fallen = '', ''
    for x, y in zip(X[ok], Y[ok]):
        if not (0.02 < x < 0.98 and 0.02 < y < 0.98) or not visible(G, H, x, y):
            continue
        q = at(H, x, y); h = 17 + 12 * rng.random()
        box = (q[0] - 6, q[1] - h, q[0] + 6, q[1])
        if not sc.clear(box, pad=2):
            continue
        if not dry and rng.random() < 0.40:
            fallen += f'M{f1(q[0] - 12)} {f1(q[1] + 2)}l{f1(22 + 8 * rng.random())} {f1(-5 + 3 * rng.random())}'
            continue
        d += f'M{f1(q[0])} {f1(q[1])}l0 {f1(-h)}'
        for f, s_ in ((0.45, 1), (0.60, -1), (0.76, 1)):
            d += f'M{f1(q[0])} {f1(q[1] - h * f)}l{f1(s_ * 6.0 * (1.15 - f))} {f1(-5.5)}'
    col = F.mix(P['ink'], P['dry'], 0.42) if dry else P['pitShadow']
    lay = sc.doc.layer('Trees')
    lay.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.3" stroke-linecap="round"/>')
    if fallen:
        lay.append(f'<path d="{fallen}" fill="none" stroke="{P["waste"]}" stroke-width="3.2" stroke-linecap="round"/>')


def araucarias(sc, mask, n=8):
    """Araucaria near the treeline: a bare trunk under a flat, layered crown."""
    for (x, y) in first(sc, mask, n=60, spacing=0.055):
        if n <= 0:
            break
        if not (0.06 < x < 0.94 and 0.06 < y < 0.94):
            continue
        q = at(sc.H, x, y); h = 44 + 10 * sc.rng.random()
        box = (q[0] - 17, q[1] - h - 3, q[0] + 17, q[1])
        if not sc.clear(box, pad=3):
            continue
        g = f'<path d="M{f1(q[0])} {f1(q[1])}l0 {f1(-h * 0.8)}" stroke="{P["treeBody"]}" stroke-width="3" stroke-linecap="round"/>'
        for f, w in ((0.58, 17), (0.74, 15), (0.90, 10)):
            g += (f'<path d="M{f1(q[0] - w)} {f1(q[1] - h * f)}Q{f1(q[0])} {f1(q[1] - h * f - 11)} {f1(q[0] + w)} {f1(q[1] - h * f)}'
                  f'Q{f1(q[0])} {f1(q[1] - h * f + 5)} {f1(q[0] - w)} {f1(q[1] - h * f)}Z" fill="{P["treeLit"]}" stroke="{P["treeBody"]}" stroke-width="1.1"/>')
        sc.doc.layer('Trees').append(g)
        sc.claim(box, 'araucaria', x, y, *q)
        n -= 1


def forest_plot(sc, x, y, half=0.085):
    """A permanent plot: corner stakes, string, and every tree inside it tagged."""
    H, G = sc.H, sc.G
    q = np.array(ground_quad(H, x, y, half, half))
    ring = F.densify(np.array([(x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half), (x - half, y - half)]), 0.008)
    g = np.stack(V.project(ring[:, 0], ring[:, 1], V.sample(H, ring[:, 0], ring[:, 1]) + 1), -1)
    sc.doc.layer('Fields').append(f'<path d="{screen_path(g)}Z" fill="{P["alpine"]}" fill-opacity="0.75"/>')
    inf = sc.doc.layer('Infrastructure')
    trees = []
    for i, v in enumerate((0.62, 0.05, -0.55)):
        for u in (-0.62, 0.0, 0.62):
            p = at(H, x + (u + 0.16 * (i % 2)) * half, y + v * half)
            trees.append((p[1], p))
    for _, p in sorted(trees, key=lambda k: k[0]):
        h = 30 + 6 * sc.rng.random(); w = h * 0.31
        inf.append(f'<path d="M{f1(p[0])} {f1(p[1])}l0 -6" stroke="{P["benchLight"]}" stroke-width="3.2"/>'
                   f'<path d="M{f1(p[0])} {f1(p[1] - h)}L{f1(p[0] + w)} {f1(p[1] - 5)}L{f1(p[0])} {f1(p[1] - 5)}Z" fill="{P["treeBody"]}"/>'
                   f'<path d="M{f1(p[0])} {f1(p[1] - h)}L{f1(p[0])} {f1(p[1] - 5)}L{f1(p[0] - w)} {f1(p[1] - 5)}Z" fill="{P["treeLit"]}"/>'
                   f'<path d="M{f1(p[0] - 2.4)} {f1(p[1] - 3)}l4.8 0" stroke="{P["awning2"]}" stroke-width="3"/>')
    d = screen_path(g) + 'Z'
    inf.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="4.6" stroke-opacity="0.5"/>')
    inf.append(f'<path d="{d}" fill="none" stroke="{P["awning2"]}" stroke-width="2.2"/>')
    for c in q:
        inf.append(f'<path d="M{f1(c[0])} {f1(c[1])}l0 -20" stroke="{P["whitewash"]}" stroke-width="3.6" stroke-linecap="round"/>'
                   f'<path d="M{f1(c[0])} {f1(c[1] - 14)}l0 -6" stroke="{P["red"]}" stroke-width="3.6" stroke-linecap="round"/>')
    sc.claim((q[:, 0].min() - 3, q[:, 1].min() - 34, q[:, 0].max() + 3, q[:, 1].max() + 2), 'forest plot', x, y, *q.mean(0))


# ---- 12 · Mountains for everyone ----------------------------------------------------
def everyone(rng):
    hold = {}
    size = S.CLIPS[12]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 2.3 + 11, Y * 2.3, 5, seed=121)
        peak = np.hypot(X - 0.80, Y - 0.86)
        e = np.clip((d - 0.34) / 1.0, 0, 1)
        H = 1250 + 110 * d + 1150 * e ** 1.25 * (0.72 + 0.45 * ribs) + 900 * np.clip(1 - peak / 0.55, 0, 1) ** 1.5
        pass_ = np.hypot(X - PASS_12[0], Y - PASS_12[1])
        H = H + 10 * T.fbm(X * 4, Y * 4, 3, seed=122)
        H = shape(wc, Lc, H, size, rough=0.6, seed=12)
        sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(X * 6, Y * 6, 3, seed=123)
        z = t + 0.07 * noise
        cls = np.full(H.shape, LC.ALPINE, np.int8)
        cls[(z > 0.13) & (z < 0.36)] = LC.FOREST
        cls[z > 0.50] = LC.SNOW
        run = polyline_mask(H.shape, np.array(PISTE_12), 0.050)    # the ski run, cut through the forest down to the resort
        run = T.blur(run.astype(float), 5) + 0.10 * noise > 0.5
        cls[run] = LC.SNOW
        hold.update(z=z, run=run, t=t)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(12, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    tree_items(sc, {LC.FOREST: 0.85}, step=0.036, conifer=lambda z: True)
    # the road up from the plain, and the bus the people who work here come on
    lane(sc, [(0.40, 0.0), (0.39, 0.10), (0.47, 0.17), (0.60, 0.185), (0.72, 0.145), (0.84, 0.145), (0.90, 0.17)])
    bus(sc, 0.395, 0.075)
    # the resort: one grand hotel and its chalets, most of them second homes
    hx, hy = RESORT_12
    house(sc, hx, hy + 0.055, 14, 5.4, 10.0, 'gable', dict(wallLit=P['whitewash'], wallShade=P['concrete'], roof=P['roof']))
    windows(sc, hx, hy + 0.055, 14, 5.4, 10.0, rows=4, cols=7)
    chalet = dict(wallLit=P['benchLight'], wallShade=P['benchDark'], roof=P['metalRoof'])
    for (dx, dy) in ((0.170, 0.020), (0.150, -0.070), (0.015, -0.065)):
        house(sc, hx + dx, hy + dy, 7.4, 6.0, 4.4, 'gable', chalet)
    # the old village across the meadow
    for (x, y, rf) in VILLAGE_12:
        house(sc, x, y, 5.4, 4.4, 3.6, 'gable', dict(roof=P[rf]))
    chairlift(sc, LIFT_12)
    # a rope team on the snow
    rope_team(sc, ROPE_12)
    # whose mountains: hikers of every kind on the meadow path, a worker arriving
    # with a suitcase, and people seeking refuge, coming over the pass
    trail(sc, [(0.02, 0.36), (0.12, 0.35), (0.22, 0.30), (0.30, 0.22), (0.385, 0.16)])
    for (x, y, role, fl) in PEOPLE_12:
        mark_near(sc, role, x, y, spread=0.006, flip=fl, cond=~np.isin(cls, [LC.WATER]))
    q = at(H, *PASS_12)
    doc.layer('Infrastructure').append(Z.post(q[0], q[1], 0.62 * ICON))
    sc.claim((q[0] - 4, q[1] - 14 * 0.62 * ICON, q[0] + 9 * 0.62 * ICON, q[1]), 'border post', *PASS_12, *q)
    emit_trees(sc)
    return doc, sc


# the resort, the lift, the run, the rope team, the pass, the village and the
# people — adjust the layout here
RESORT_12 = (0.690, 0.270)
PISTE_12 = [(0.70, 0.40), (0.715, 0.50), (0.69, 0.60), (0.72, 0.72), (0.76, 0.80)]
LIFT_12 = [(0.800, 0.335), (0.835, 0.465), (0.850, 0.595), (0.855, 0.725)]
ROPE_12 = [(0.520, 0.735), (0.610, 0.760), (0.700, 0.785)]
PASS_12 = (0.330, 0.830)
VILLAGE_12 = [(0.075, 0.555, 'thatch'), (0.170, 0.515, 'metalRoof'), (0.085, 0.460, 'roof')]
PEOPLE_12 = [(0.235, 0.255, 'villager', False), (0.175, 0.300, 'trekker', False), (0.115, 0.320, 'walker', False),
             (0.470, 0.120, 'leaver', True),
             # a hiker, a child and someone taking a photograph, up by the flag
             (0.130, 0.830, 'backpacker', False), (0.180, 0.800, 'child', False), (0.232, 0.772, 'photographer', False)]


def bus(sc, x, y):
    q = at(sc.H, x, y)
    w, d, h = 4.2 * ICON, 8.6 * ICON, 3.3 * ICON
    sc.doc.layer('Settlements').append(F.box(q[0], q[1], w, d, h, 'flat', dict(P, wallLit=P['bus'], wallShade=F.mix(P['bus'], P['shade'], 0.35), roofFlat=P['whitewash'])))
    ux, vy = F.axes()
    a = q - ux * w / 2 - vy * d / 2
    for f in (0.10, 0.32, 0.54, 0.76):                   # its windows, down the lit side
        p = a + vy * d * f + np.array([0, -h * 0.45]); r = vy * d * 0.16
        sc.doc.layer('Settlements').append(f'<path d="{screen_path([p, p + r, p + r + (0, -h * 0.36), p + (0, -h * 0.36)])}Z" fill="{P["solar"]}"/>')
    sc.claim(Z.house_box(q[0], q[1], w, d, h), 'bus', x, y, *q)


def chairlift(sc, pts):
    """A chairlift: pylons up the slope, the cable over them and the chairs on it."""
    H, inf = sc.H, sc.doc.layer('Infrastructure')
    h = 11.0 * ICON
    tops = []
    for (x, y) in pts:
        q = at(H, x, y)
        col = P['benchDark'] if sc.Lc['cls'][ij(H, x, y)] in (LC.SNOW, LC.GLACIER) else P['pylon']     # dark where it stands on snow
        inf.append(f'<path d="M{f1(q[0])} {f1(q[1])}l0 {f1(-h)}M{f1(q[0] - 15)} {f1(q[1] - h)}l30 0" stroke="{P["shade"]}" stroke-width="6" stroke-opacity="0.5" stroke-linecap="round"/>'
                   f'<path d="M{f1(q[0])} {f1(q[1])}l0 {f1(-h)}M{f1(q[0] - 15)} {f1(q[1] - h)}l30 0" stroke="{col}" stroke-width="3.4" stroke-linecap="round"/>')
        sc.claim((q[0] - 16, q[1] - h - 2, q[0] + 16, q[1]), 'lift pylon', x, y, *q)
        tops.append(q - (0, h))
    for a, b in zip(tops[:-1], tops[1:]):
        for o in (-15, 15):
            p, q = a + (o, 0), b + (o, 0)
            m = (p + q) / 2 + (0, 0.07 * np.hypot(*(q - p)))
            inf.append(f'<path d="M{f1(p[0])} {f1(p[1])}Q{f1(m[0])} {f1(m[1])} {f1(q[0])} {f1(q[1])}" fill="none" stroke="{P["benchDark"]}" stroke-width="1.8"/>')
            for t in ((0.5,) if o < 0 else (0.28, 0.76)):
                c = (1 - t) ** 2 * p + 2 * t * (1 - t) * m + t * t * q
                inf.append(f'<path d="M{f1(c[0])} {f1(c[1])}l0 13l-6 0l0 9l14 0" fill="none" stroke="{P["red"]}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>')


def rope_team(sc, pts):
    """Three hikers with their packs, on one rope."""
    H = sc.H
    qs = [tinted(sc, role, x, y, flip=False, snow=True, what='rope team')
          for (x, y), role in zip(pts, ('trekker', 'backpacker', 'trekker'))]
    hips = [q[0] - (0, q[2] * 0.50) for q in qs if q]
    d = ''
    for a, b in zip(hips[:-1], hips[1:]):
        m = (a + b) / 2 + (0, 0.22 * np.hypot(*(b - a)))
        d += f'M{f1(a[0])} {f1(a[1])}Q{f1(m[0])} {f1(m[1])} {f1(b[0])} {f1(b[1])}'
    sc.doc.layer('People-animals').append(f'<path d="{d}" fill="none" stroke="{P["red"]}" stroke-width="3.2" stroke-linecap="round"/>')


# ---- 14 · Changing migration dynamics -----------------------------------------------
def migration(rng):
    hold = {}
    size = S.CLIPS[14]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 1.9 + 5, Y * 1.9, 4, seed=141)
        foot = 0.50 + 0.05 * np.sin(4.0 * a)
        e = np.clip((d - foot) / 0.86, 0, 1)
        H = 900 + 40 * d + 1250 * e ** 1.05 * (0.76 + 0.42 * ribs) + 8 * T.fbm(X * 4, Y * 4, 3, seed=142)
        # the hill is cut into terraces, as these hills are
        step = 34.0
        bench = np.floor(H / step) * step + 0.20 * (H - np.floor(H / step) * step)
        w_ = T.blur(((d > foot + 0.02) & (e < 0.72)).astype(float), 5)
        # level ground for the village on its spur
        rv = np.hypot(X - HAMLET_14[0], Y - HAMLET_14[1])
        H = H * (1 - w_) + bench * w_
        H = shape(wc, Lc, H, size, rough=0.28, seed=14)
        noise = T.fbm(X * 5, Y * 5, 3, seed=143)
        cls = np.full(H.shape, LC.FIELD, np.int8)
        cls[d > foot + 0.01] = LC.TERRACE
        gone = (noise > 0.02) & (d > foot + 0.10)                 # terraces nobody works any more, going back to scrub
        cls[soft(gone, 3)] = LC.GROUND
        cls[(e + 0.09 * noise > 0.70)] = LC.FOREST
        town = np.hypot((X - TOWN_14[0]) / 1.5, (Y - TOWN_14[1]) / 0.95) < 0.165 + 0.02 * noise
        cls[town] = LC.TOWN
        hold.update(d=d, e=e, town=town, gone=gone)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(14, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.62, v_range=(-0.3, 1.3))
    both = dict(Lc); both['cls'] = np.where(np.isin(cls, [LC.TERRACE, LC.GROUND]), LC.TERRACE, cls)
    Z.terraces_clip(doc, G, H, both, step=34)
    tree_items(sc, {LC.FOREST: 0.9}, step=0.034, conifer=lambda z: False)
    tree_items(sc, {LC.GROUND: 0.62}, step=0.032, scale=1.7, shrub=True)
    # the road: from the village down its hairpins to the town, and out
    lane(sc, ROAD_14)
    bus(sc, *BUS_14)
    town_blocks(sc)
    for (x, y, rf) in HOMES_14:
        house(sc, x, y, 6.4, 4.8, 4.2, 'gable', dict(roof=P[rf]))
    for (x, y) in EMPTY_14:
        ruin(sc, x, y)
    phone_mast(sc, *MAST_14)
    for (x, y, role, fl) in PEOPLE_14:
        mark_near(sc, role, x, y, spread=0.006, flip=fl)
    emit_trees(sc)
    return doc, sc


# the village, the town, the road between them and the people on it — adjust
# the layout here
HAMLET_14 = (0.50, 0.66)
TOWN_14 = (0.345, 0.200)
ROAD_14 = [(0.60, 0.66), (0.47, 0.60), (0.38, 0.58), (0.50, 0.50), (0.66, 0.43), (0.74, 0.37), (0.62, 0.345), (0.585, 0.24), (0.60, 0.12), (0.63, 0.0)]
BUS_14 = (0.607, 0.085)
HOMES_14 = [(0.590, 0.745, 'roof'), (0.470, 0.700, 'thatch')]
EMPTY_14 = [(0.700, 0.665), (0.335, 0.715)]
MAST_14 = (0.205, 0.795)
PEOPLE_14 = [(0.440, 0.545, 'leaver', False), (0.600, 0.470, 'backpacker', False), (0.700, 0.375, 'leaver', True),
             (0.535, 0.625, 'villager', True), (0.255, 0.590, 'fodder', False), (0.815, 0.465, 'woman', False)]


def town_blocks(sc):
    """The town that is growing on the valley's fields: close-set flat-roofed
    houses of three to six storeys, built one beside the other."""
    H, rng = sc.H, sc.rng
    cols = [P['roof'], P['awning2'], P['concrete'], P['wallLit'], P['metalRoof'], P['sapling'], P['whitewash']]
    out = []
    k = ICON
    for i, u in enumerate(np.linspace(-0.215, 0.215, 8)):
        for j, v in enumerate(np.linspace(-0.130, 0.130, 5)):
            x, y = TOWN_14[0] + u + rng.normal(0, 0.005), TOWN_14[1] + v + rng.normal(0, 0.005)
            if (u / 0.235) ** 2 + (v / 0.150) ** 2 > 1.0 or not (0.05 < x < 0.95 and 0.055 < y < 0.95):
                continue
            if sc.Lc['cls'][ij(H, x, y)] != LC.TOWN:
                continue
            q = at(H, x, y)
            w, d, h = (4.9 + rng.random()) * k, (4.0 + rng.random()) * k, (4.5 + 5.5 * rng.random()) * k
            out.append((q[1], q, w, d, h, cols[int(rng.integers(len(cols)))], x, y))
    lay = sc.doc.layer('Settlements')
    for _, q, w, d, h, c, x, y in sorted(out, key=lambda o: o[0]):
        lay.append(Z.tower_p(q[0], q[1], w, d, h, dict(P, wallLit=F.mix(c, P['wallLit'], 0.45), wallShade=F.mix(c, P['shade'], 0.42), roofFlat=P['roofFlat'])))
        sc.claim(Z.house_box(q[0], q[1], w, d, h), 'town house', x, y, *q)


def phone_mast(sc, x, y):
    """A mobile-phone mast, and its signal."""
    q = at(sc.H, x, y); h = 15 * ICON; w = h * 0.11
    s = f'M{f1(q[0] - w)} {f1(q[1])}L{f1(q[0] - 2)} {f1(q[1] - h)}L{f1(q[0] + 2)} {f1(q[1] - h)}L{f1(q[0] + w)} {f1(q[1])}'
    for i in range(6):
        a, b = i / 6, (i + 1) / 6
        wa, wb = w * (1 - a) + 2 * a, w * (1 - b) + 2 * b
        sg = 1 if i % 2 else -1
        s += f'M{f1(q[0] - sg * wa)} {f1(q[1] - h * a)}L{f1(q[0] + sg * wb)} {f1(q[1] - h * b)}'
    g = (f'<path d="{s}" fill="none" stroke="{P["shade"]}" stroke-width="5" stroke-opacity="0.5" stroke-linejoin="round"/>'
         f'<path d="{s}" fill="none" stroke="{P["ink"]}" stroke-width="2.2" stroke-linejoin="round"/>'
         f'<path d="M{f1(q[0] - 7)} {f1(q[1] - h * 0.98)}l0 18M{f1(q[0] + 7)} {f1(q[1] - h * 0.98)}l0 18" stroke="{P["red"]}" stroke-width="4" stroke-linecap="round"/>')
    for r in (20, 32, 44):
        for sg in (-1, 1):
            a0, a1 = np.radians(-32), np.radians(32)
            cx, cy = q[0] + sg * 2, q[1] - h + 8
            g += (f'<path d="M{f1(cx + sg * r * np.cos(a0))} {f1(cy + r * np.sin(a0))}A{r} {r} 0 0 {1 if sg > 0 else 0} '
                  f'{f1(cx + sg * r * np.cos(a1))} {f1(cy + r * np.sin(a1))}" fill="none" stroke="{P["ink"]}" stroke-width="2.2" stroke-opacity="{1.05 - r / 60:.2f}" stroke-linecap="round"/>')
    sc.doc.layer('Infrastructure').append(g)
    sc.claim((q[0] - 46, q[1] - h - 22, q[0] + 46, q[1]), 'phone mast', x, y, *q)


# ---- 1 · Vanishing ice, expanding knowledge ------------------------------------------
ICE_1 = ((0.10, 0.02), (0.86, 0.98))                     # the glacier's line, from the plain to its head
SNOUT_1 = 0.50                                           # where it ends now — adjust here
STAKES_1 = ((0.700, -0.010), (0.590, 0.045), (0.325, 0.050), (0.205, 0.060))   # along the valley, across it — adjust here
SATELLITE_1 = (270, 300)                                 # px on the drawing — adjust here
OLD_1 = (0.135, 0.255, 0.365)                            # where it ended before: the moraines — adjust here


def bend_1(t):
    return 0.060 * np.sin(5.0 * t + 0.4)


def glacier_science(rng):
    hold = {}
    size = S.CLIPS[1]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        t, s = axis(*ICE_1, X, Y)
        s = s - bend_1(t); a = np.abs(s)
        ribs = T.ridged(X * 3.0 + 4, Y * 3.0, 5, seed=11)
        half = 0.125 + 0.16 * T.smoothstep(0.62, 1.0, t) + 0.40 * np.clip(0.32 - t, 0, 1)
        wall = np.clip(a - half, 0, None)
        H = 1500 + 640 * np.clip(t, 0, 1.2) ** 1.25 + 1900 * wall ** 1.08 * (0.62 + 0.7 * ribs) * np.clip(0.25 + 1.2 * t, 0.25, 1)
        H = H + 620 * T.smoothstep(0.86, 1.10, t) * (0.5 + 0.8 * ribs)
        H = shape(wc, Lc, H, size, rough=0.6, seed=1)
        noise = T.fbm(X * 7, Y * 7, 3, seed=12)
        # the moraines: a loop for every place the ice has stood
        loop = np.zeros(H.shape, bool)
        for k, t0 in enumerate(OLD_1):
            wd = 0.150 + 0.075 * (len(OLD_1) - 1 - k)
            f = t - (t0 + 0.50 * (s / wd) ** 2 * wd)               # zero along the old edge
            end = np.clip((1.25 - a / wd) / 0.45, 0, 1)            # lower and thinner toward its ends
            H += 46 * np.exp(-(f / 0.016) ** 2) * end * (0.8 + 0.5 * noise)
            loop |= np.abs(f) < 0.017 * np.sqrt(end)
        z = H + 90 * noise
        cls = np.full(H.shape, LC.ROCK, np.int8)
        cls[(z < 2080) & (a > half * 0.95)] = LC.ALPINE
        inside = (t > OLD_1[0] + 0.50 * (s / 0.30) ** 2 * 0.30) & (a < half + 0.04) & (t < 0.95)
        cls[t < 0.24] = LC.ALPINE
        cls[soft(inside, 2)] = LC.FOREFIELD                        # bare ground, the younger the nearer the ice
        cls[soft(loop, 1) & (t < 0.6)] = LC.SCREE
        cls[z + 240 * (0.5 - ribs) > 2520] = LC.SNOW
        ice = (t > SNOUT_1 + 3.0 * a * a + 0.012 * noise) & (a < half - 0.012 + 0.03 * noise)
        ice = soft(ice, 3)
        H[ice] += 60 * np.clip(1 - (a[ice] / half[ice]) ** 2, 0, 1) * np.clip((t[ice] - SNOUT_1) / 0.06, 0.25, 1)
        cls[ice] = LC.GLACIER
        cls[ice & (t > 0.80 + 0.05 * noise)] = LC.SNOW             # last winter's snow, still lying above the snowline
        lk = ((t - SNOUT_1 + 0.045) / 0.070) ** 2 + (s / 0.095) ** 2 < 1 + 1.5 * noise
        lk = soft(lk & ~ice, 2) & ~ice
        if lk.any():
            H[lk] = float(np.quantile(H[lk], 0.3)); cls[lk] = LC.WATER
        Lc['slope'][:] = slope_of(H, size)
        hold.update(t=t, s=s, a=a, ice=ice)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(1, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    P1 = lambda tt, ss: on_axis(*ICE_1, tt, ss + bend_1(tt))
    run = downhill(H, *P1(SNOUT_1 - 0.12, 0.0))
    stream(sc, run, 1.8, 4.0)
    crevasses_1(sc, hold['ice'])
    # a line of poles from the ice down onto the ground it has left
    for tt, ss in STAKES_1:
        x, y = P1(tt, ss)
        q = at(H, x, y)
        doc.layer('Infrastructure').append(Z.stake(q[0], q[1], 0.44 * ICON))
        sc.claim((q[0] - 8, q[1] - 12 * ICON, q[0] + 8, q[1]), 'stake', x, y, *q)
    x, y = P1(0.735, 0.105)                                         # the station on the ice
    q = at(H, x, y)
    doc.layer('Infrastructure').append(on_ice(Z.mast, q[0], q[1], 0.42 * ICON))
    sc.claim((q[0] - 6 * ICON, q[1] - 25 * ICON, q[0] + 6 * ICON, q[1]), 'weather station', x, y, *q)
    # the satellite that maps the world's glaciers, up in the corner of the sky
    doc.layer('People-animals').append(MK.mark('satellite', *SATELLITE_1, P, FIG, anchor='centre', shadow=False, halo=False))
    tinted(sc, 'trekker', *P1(0.575, -0.045), flip=False, snow=True)
    tinted(sc, 'trekker', *P1(0.700, -0.110), flip=False, snow=True)
    # the drone's pilot on the youngest moraine, and the drone over the snout
    x, y = P1(0.375, 0.150)
    mark_near(sc, 'notes', x, y, cond=cls != LC.WATER, spread=0.006, flip=True)
    q = at(H, *P1(0.395, -0.175)) + (0, -70)                      # clear of the ice, where a pale drone shows
    svg = MK.mark('drone', q[0], q[1], P, FIG, anchor='centre', shadow=False, scale=1.1)
    if svg:
        doc.layer('People-animals').append(svg)
        sc.claim((q[0] - 45, q[1] - 30, q[0] + 45, q[1] + 30), 'survey drone')
    emit_trees(sc)
    return doc, sc


def crevasses_1(sc, ice):
    H, G, rng = sc.H, sc.G, sc.rng
    d = ''
    for tt in np.arange(SNOUT_1 + 0.03, 0.80, 0.024):
        for side in (-1, 1):
            s0 = side * (0.040 + 0.05 * rng.random()); L = 0.030 + 0.035 * rng.random()
            u = np.linspace(0, 1, 8)
            p = on_axis(*ICE_1, tt - 0.022 * u, s0 + side * L * u + bend_1(tt))
            if all(ice[ij(H, *q)] and visible(G, H, *q) for q in p):
                d += screen_path(np.stack(V.project(p[:, 0], p[:, 1], V.sample(H, p[:, 0], p[:, 1]) + 1), -1))
    sc.doc.layer('Fields').append(f'<path d="{d}" fill="none" stroke="{P["crevasse"]}" stroke-width="2.2" stroke-opacity="0.75" stroke-linecap="round"/>')


# ---- 17 · When the falcons returned ----------------------------------------------
def falcons(rng):
    hold = {}
    size = S.CLIPS[17]['size']

    def cover(wc, Lc):
        X, Y = wc['X'], wc['Y']
        a, d = V.to_view(X, Y)
        ribs = T.ridged(X * 2.2 + 6, Y * 2.2, 5, seed=171)
        t, s = axis(*RIVER_17, X, Y)
        s = s - bend_17(t)
        # forested ridges on both sides of a river valley, the far side the higher
        far = np.clip(-s, 0, None); near = np.clip(s, 0, None)
        H = 640 + 130 * np.clip(t, 0, 1) + 2050 * np.clip(far - 0.030, 0, None) ** 1.10 * (0.62 + 0.62 * ribs)
        H = H + 1000 * np.clip(near - 0.030, 0, None) ** 1.05 * (0.65 + 0.6 * ribs) + 60 * T.fbm(X * 4.5, Y * 4.5, 4, seed=172)
        # level ground on the spur for the village, and on the lookout
        for (cx, cy), rr in ((VILLAGE_17, 0.150), (LOOKOUT_17, 0.060)):
            rv = np.hypot((X - cx) / 1.25, Y - cy)
            w_ = np.clip((rr + 0.070 - rv) / 0.070, 0, 1)
            zc = float(np.median(H[rv < rr]))
            H = H * (1 - w_) + (zc + 0.12 * (H - zc)) * w_
        H = shape(wc, Lc, H, size, rough=0.75, seed=17)
        noise = T.fbm(X * 6, Y * 6, 3, seed=173)
        cls = np.full(H.shape, LC.FOREST, np.int8)
        jh = ((X - JHUM_17[0]) / 0.125) ** 2 + ((Y - JHUM_17[1]) / 0.095) ** 2 < 1 + 1.4 * noise
        cls[soft(jh, 3)] = LC.DRY                                   # this year's jhum field
        fl = ((X - FALLOW_17[0]) / 0.120) ** 2 + ((Y - FALLOW_17[1]) / 0.085) ** 2 < 1 + 1.4 * noise
        cls[soft(fl, 3) & (cls == LC.FOREST)] = LC.ALPINE           # and an older one, growing back
        vil = np.hypot((X - VILLAGE_17[0]) / 1.35, Y - VILLAGE_17[1]) < 0.135
        cls[soft(vil, 3)] = LC.GROUND
        cls[np.hypot((X - LOOKOUT_17[0]) / 1.2, Y - LOOKOUT_17[1]) < 0.070] = LC.ALPINE
        hold.update(t=t, s=s, vil=vil)
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(17, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    P17 = lambda tt: on_axis(*RIVER_17, tt, bend_17(tt))
    line = np.array([P17(tt) for tt in np.linspace(1.02, -0.02, 90)])
    line = line[(line[:, 0] > 0.003) & (line[:, 0] < 0.997) & (line[:, 1] > 0.003) & (line[:, 1] < 0.997)]
    stream(sc, line, 3.0, 6.0)
    jhum_marks(sc, cls == LC.DRY)
    tree_items(sc, {LC.FOREST: 0.97}, step=0.031, scale=2.7, conifer=lambda z: False)
    tree_items(sc, {LC.ALPINE: 0.70}, step=0.034, scale=1.6, conifer=lambda z: False)
    tree_items(sc, {LC.DRY: 0.22}, step=0.050, scale=2.6, conifer=lambda z: False)          # trees kept standing in the field
    vx, vy = VILLAGE_17
    for (dx, dy, rf) in HOUSES_17:
        house(sc, vx + dx, vy + dy, 7.0, 4.6, 3.6, 'gable', dict(wallLit=P['benchLight'], wallShade=P['benchDark'], roof=P[rf]))
    for (dx, dy, role, fl) in COUNCIL_17:
        tinted(sc, role, vx + dx, vy + dy, flip=fl)
    for (dx, dy, role, fl) in WATCHERS_17:
        tinted(sc, role, LOOKOUT_17[0] + dx, LOOKOUT_17[1] + dy, flip=fl)
    mark_near(sc, 'digger', *JHUM_17, cond=cls == LC.DRY, spread=0.02, flip=False)
    flock(sc)
    emit_trees(sc)
    return doc, sc


# the valley, the village, the lookout and the fields — adjust the layout here
RIVER_17 = ((0.16, -0.02), (1.02, 0.60))
VILLAGE_17 = (0.300, 0.560)
LOOKOUT_17 = (0.600, 0.115)
JHUM_17 = (0.120, 0.300)
FALLOW_17 = (0.840, 0.740)
HOUSES_17 = [(-0.010, 0.095, 'metalRoof'), (0.110, 0.060, 'thatch'), (-0.120, 0.050, 'thatch'), (0.180, -0.010, 'metalRoof')]
COUNCIL_17 = [(-0.060, -0.030, 'villager', False), (0.000, -0.050, 'woman', False), (0.058, -0.072, 'walker', True)]
WATCHERS_17 = [(-0.035, 0.030, 'watcher', False), (0.045, -0.020, 'notes', True)]


def bend_17(t):
    return 0.055 * np.sin(6.2 * t + 0.3)


def flock(sc, n=170):
    """Amur falcons over their roost: a turning flock, and a stream of them
    arriving over the ridge. Sizes and spread — adjust here."""
    rng = np.random.default_rng(1712)
    pl = sc.doc.layer('People-animals')
    i = 0
    put = []
    for k in range(n):
        u = k / (n - 1)
        if u < 0.62:                                          # the turning flock
            th = 2 * np.pi * rng.random(); rr = np.sqrt(rng.random())
            x, y = 1120 + 250 * rr * np.cos(th), 505 + 120 * rr * np.sin(th) - 0.14 * 250 * rr * np.cos(th)
        else:                                                 # the ones still coming in
            f = (u - 0.62) / 0.38
            x, y = 1370 + 350 * f + rng.normal(0, 16), 450 - 170 * f ** 0.8 + rng.normal(0, 26)
        sz = 15 + 10 * rng.random()
        if any(abs(x - a) < 1.05 * (sz + c) and abs(y - b) < 0.62 * (sz + c) for a, b, c in put):
            continue
        put.append((x, y, sz))
    for x, y, sz in put:
        i += 1
        pl.append(MK.mark('falcon', x, y, P, 0, pick=i, anchor='centre', shadow=False, width=sz, halo=False, flip=bool(rng.random() < 0.3)))


STORIES = {1: glacier_science, 6: summit, 7: forests, 10: ghunsa, 12: everyone, 13: lookout, 14: migration, 17: falcons,
           18: naga, 19: hydropower, 22: chimborazo}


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
