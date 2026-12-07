"""
Zoom clips for the stories whose texts are final (November 2026).

Each one is drawn for its own story rather than from the station's motif list:
the window of the landscape is chosen to be the kind of place the text
describes, its land cover is laid out for that place, and the people, animals
and works in it are the ones the story is about.

     2  Mountain observation systems   a glacier catchment in the Tien Shan:
                                       stakes on the ice, a weather mast, a
                                       fenced weather plot and a gauging cable
     3  Elevation-dependent change     one slope painted in Kilimanjaro's seven
                                       zones, a trail, and stations up it
     4  Social dimensions of glacier   a dry Andean valley under a glacier, a
        loss                           green vega with goats and a herder, a
                                       mine road climbing the periglacial slope
     5  Women's work with mountain     Andean huertas on an irrigation channel
        water                          below a small glacier, women tending them
     9  Kenya's water towers           forest above, smallholdings, a dry plain
                                       with cattle and goats; a weather station
    21  Palcacocha                     the moraine-dammed lake under its glacier,
                                       the siphons over the dam, the town below

The stories whose texts came in December 2026 are in storyclips2.py.

    python3 storyclips.py 21 OUT.svg [--light]
    python3 storyclips.py all OUTDIR          both themes, story-NN-theme.svg

Two rules hold for every clip. Nothing that stands up — a person, an animal,
a house, an instrument — stands on a tree: trees are placed first, everything
else claims its patch of screen, and the trees under a claim are left out.
And every render is audited (audit()): marks that overlap, that stand on water
or ice, that are hidden behind a ridge or cut by the block's edge are reported.
"""
import json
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

f1 = K.f1
P = R.PAL                 # the live palette: use_light() swaps it in place
ICON = Z.ICON
FIG = Z.FIG               # height of a standing person, before marks.EXAG

# window of the world, vertical exaggeration — adjust a story's framing here
CLIPS = {
    2:  dict(x0=0.150, y0=0.640, size=0.20, ve=0.70, title='Mountain observation systems'),
    3:  dict(x0=0.360, y0=0.360, size=0.46, ve=0.55, title='Elevation-dependent climate change'),
    4:  dict(x0=0.690, y0=0.550, size=0.22, ve=0.60, title='Social dimensions of glacier loss'),
    5:  dict(x0=0.700, y0=0.180, size=0.22, ve=0.70, title="Women's work with mountain water"),
    9:  dict(x0=0.060, y0=0.100, size=0.26, ve=0.75, title="Kenya's water towers"),
    21: dict(x0=0.330, y0=0.315, size=0.25, ve=0.75, title='Palcacocha'),
}


# ---------------------------------------------------------------------------
# small geometry
# ---------------------------------------------------------------------------
def at(H, x, y, lift=0.0):
    return Z.at(H, x, y, lift)


def ij(H, x, y):
    n = H.shape[0] - 1
    return int(np.clip(round(y * n), 0, n)), int(np.clip(round(x * n), 0, n))


def visible(G, H, x, y, lift=2.0):
    return bool(G.visible(x, y, float(V.sample(H, x, y)) + lift))


_ACC = {}


def downhill(H, x, y, step=0.0035, n=700):
    """The way water runs from (x, y), to the block's edge: along the range's
    own drainage network (its flow accumulation), always toward where more
    water gathers; by steepest descent only where the network gives no lead."""
    run = _drain(H, x, y)
    if len(run) > 15:
        return run
    gy, gx = np.gradient(H)
    pts, d = [(x, y)], None
    for _ in range(n):
        g = -np.array([V.sample(gx, x, y), V.sample(gy, x, y)])
        g = g / (np.hypot(*g) + 1e-9)
        d = g if d is None else 0.6 * d + 0.4 * g
        d = d / (np.hypot(*d) + 1e-9)
        x, y = x + d[0] * step, y + d[1] * step
        if not (0.005 < x < 0.995 and 0.005 < y < 0.995):
            break
        pts.append((x, y))
    pts = np.array(pts)
    if len(pts) > 9:                                   # soften the small zig-zags of the grid
        k = np.ones(9) / 9
        sm = np.stack([np.convolve(np.pad(pts[:, i], 4, mode='edge'), k, 'valid') for i in (0, 1)], 1)
        sm[0] = pts[0]
        pts = sm
    return pts


_FILLED = {}


def _filled(H):
    """The ground with every hollow filled to its spill point (priority flood,
    with a hair of fall), so water from anywhere drains to the block's edge."""
    import heapq
    key = (H.shape, float(H[::37, ::37].sum()), float(H.sum()))
    if key in _FILLED:
        return _FILLED[key]
    n0, n1 = H.shape
    F_ = H.astype(float).copy()
    done = np.zeros(H.shape, bool)
    pq = []
    for j in range(n0):
        for i in (0, n1 - 1):
            heapq.heappush(pq, (F_[j, i], j, i)); done[j, i] = True
    for i in range(1, n1 - 1):
        for j in (0, n0 - 1):
            heapq.heappush(pq, (F_[j, i], j, i)); done[j, i] = True
    nb = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    while pq:
        z, j, i = heapq.heappop(pq)
        for dj, di in nb:
            jj, ii = j + dj, i + di
            if 0 <= jj < n0 and 0 <= ii < n1 and not done[jj, ii]:
                done[jj, ii] = True
                if F_[jj, ii] <= z:
                    F_[jj, ii] = z + 1e-3
                heapq.heappush(pq, (F_[jj, ii], jj, ii))
    _FILLED.clear()
    _FILLED[key] = F_
    return F_


def _drain(H, x, y, smooth=13):
    """Steepest descent on the filled ground, cell by cell, to the edge."""
    F_ = _filled(H)
    N = F_.shape[0] - 1
    j, i = int(np.clip(round(y * N), 0, N)), int(np.clip(round(x * N), 0, N))
    pts = [(i / N, j / N)]
    nb = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    for _ in range(6000):
        best, bz = None, F_[j, i]
        for dj, di in nb:
            jj, ii = j + dj, i + di
            if 0 <= jj <= N and 0 <= ii <= N:
                dz = (F_[j, i] - F_[jj, ii]) / (1.414 if dj and di else 1.0)
                if dz > 0 and (best is None or dz > best[0]):
                    best = (dz, jj, ii)
        if best is None:
            break
        j, i = best[1], best[2]
        pts.append((i / N, j / N))
        if i in (0, N) or j in (0, N):
            break
    pts = np.array(pts)
    if len(pts) > smooth:
        k = np.ones(smooth) / smooth
        h = smooth // 2
        sm = np.stack([np.convolve(np.pad(pts[:, c], h, mode='edge'), k, 'valid') for c in (0, 1)], 1)
        sm[0], sm[-1] = pts[0], pts[-1]
        pts = sm
    return pts


def _follow_acc(A, x, y, smooth=11):
    N = A.shape[0] - 1
    j, i = int(np.clip(round(y * N), 0, N)), int(np.clip(round(x * N), 0, N))
    pts = [(i / N, j / N)]
    seen = {(j, i)}
    for _ in range(4000):
        moved = False
        for r in (1, 2, 4, 7):                         # nearest cell that gathers more water
            j0, j1, i0, i1 = max(j - r, 0), min(j + r, N), max(i - r, 0), min(i + r, N)
            win = A[j0:j1 + 1, i0:i1 + 1]
            jj, ii = np.unravel_index(np.argmax(win), win.shape)
            jn, in_ = j0 + jj, i0 + ii
            if A[jn, in_] > A[j, i] + 1e-9 and (jn, in_) not in seen:
                j, i = jn, in_; moved = True
                break
        if not moved:
            break
        seen.add((j, i)); pts.append((i / N, j / N))
        if i <= 1 or j <= 1 or i >= N - 1 or j >= N - 1:
            break
    pts = np.array(pts)
    if len(pts) > smooth:                              # soften the grid's steps
        k = np.ones(smooth) / smooth
        h = smooth // 2
        sm = np.stack([np.convolve(np.pad(pts[:, c], h, mode='edge'), k, 'valid') for c in (0, 1)], 1)
        sm[0], sm[-1] = pts[0], pts[-1]
        pts = sm
    return pts


def best_stream(H, cond, rng, tries=40, front=0.12):
    """Of several sources where cond holds, the descent that runs furthest and
    ends nearest the block's front edge."""
    n = H.shape[0] - 1
    js, is_ = np.nonzero(cond)
    if not len(js):
        return None
    best = None
    for k in rng.permutation(len(js))[:tries]:
        run = downhill(H, is_[k] / n, js[k] / n)
        if len(run) < 20:
            continue
        score = len(run) * (2.0 if run[-1][1] < front else 1.0) - 400 * min(run[-1][0], 1 - run[-1][0]) * 0
        if best is None or score > best[0]:
            best = (score, run)
    return best[1] if best else None


def polyline_mask(shape, pts, width):
    """Grid mask of the cells within `width` (window units) of a polyline."""
    n = shape[0] - 1
    js, is_ = np.mgrid[0:shape[0], 0:shape[1]]
    X, Y = is_ / n, js / n
    m = np.zeros(shape, bool)
    for a, b in zip(pts[:-1], pts[1:]):
        lo = np.minimum(a, b) - width; hi = np.maximum(a, b) + width
        sl = (slice(max(0, int(lo[1] * n)), int(hi[1] * n) + 2), slice(max(0, int(lo[0] * n)), int(hi[0] * n) + 2))
        x, y = X[sl], Y[sl]
        ab = b - a; L2 = ab @ ab + 1e-12
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L2, 0, 1)
        d = np.hypot(x - (a[0] + t * ab[0]), y - (a[1] + t * ab[1]))
        m[sl] |= d < width
    return m


def slope_of(H, size):
    span = LC.SPAN_M * size
    gy, gx = np.gradient(H, span / (H.shape[0] - 1))
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def flatten_floor(wc, Lc, run, t_lo, t_hi, width=0.07, size=0.2):
    """Give a valley a flat floor: where the stream runs between heights t_lo
    and t_hi (as shares of the window's relief), fill the gorge up to a
    gently falling floor, as gravel and peat fill a high Andean valley.
    Changes the clip's heights in place and returns the floor's mask."""
    H = wc['H']
    t, lo, hi = height_t(H)
    st = V.sample(t, run[:, 0], run[:, 1])
    sel = np.nonzero((st > t_lo) & (st < t_hi))[0]
    if len(sel) < 12:
        return None
    seg = run[sel[0]:sel[-1] + 1][::2]
    za, zb = float(V.sample(H, *seg[0])), float(V.sample(H, *seg[-1]))
    n = H.shape[0] - 1
    js, is_ = np.mgrid[0:H.shape[0], 0:H.shape[1]]
    X, Y = is_ / n, js / n
    best = np.full(H.shape, 9.0); u = np.zeros(H.shape)
    cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(seg, axis=0).T))]); cum /= cum[-1]
    for k in range(len(seg) - 1):
        a, b = seg[k], seg[k + 1]
        ab = b - a; L2 = ab @ ab + 1e-12
        tt = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / L2, 0, 1)
        d = np.hypot(X - (a[0] + tt * ab[0]), Y - (a[1] + tt * ab[1]))
        m = d < best
        best[m] = d[m]; u[m] = cum[k] + (cum[k + 1] - cum[k]) * tt[m]
    floor = za + (zb - za) * u
    w = np.clip((width - best) / (0.45 * width), 0, 1)          # 1 on the floor, 0 beyond the walls' foot
    core = (best < width) & (H < floor + 60)
    Hn = np.where(core, floor, H)
    H[:] = H * (1 - w) + Hn * w
    Lc['slope'][:] = slope_of(H, size)
    return best < width * 0.6


def skyline(G):
    """Screen row of the top of the ground, per column."""
    m = G.mask
    top = np.where(m.any(0), m.argmax(0), m.shape[0])
    return top


# ---------------------------------------------------------------------------
# claims: everything standing claims its box; trees under a claim are dropped
# ---------------------------------------------------------------------------
class Scene:
    def __init__(self, doc, G, H, Lc, rng):
        self.doc, self.G, self.H, self.Lc, self.rng = doc, G, H, Lc, rng
        self.placed = []          # (what, sx, sy, box, x, y) for the audit
        self.trees = []
        self.sky = skyline(G)
        self.water = []           # stream and channel lines: nothing stands in them

    def wet(self, x, y, d):
        """Is (x, y) within d (window units) of a stream or a channel?"""
        for pts in self.water:
            if np.min(np.hypot(pts[:, 0] - x, pts[:, 1] - y)) < d:
                return True
        return False

    def claim(self, box, what='thing', x=None, y=None, sx=None, sy=None):
        Z.claim(self.doc, box)
        self.placed.append((what, sx, sy, box, x, y))

    def clear(self, box, pad=3):
        return Z.clear(self.doc, box, pad)


def mark(sc, role, x, y, flip=False, k=1.0, layer='People-animals', force=False):
    """A library mark standing at world (x, y), if its box is clear."""
    q = at(sc.H, x, y)
    w, h = MK.size(role, FIG * k)
    box = (q[0] - w / 2, q[1] - h, q[0] + w / 2, q[1])
    if not force and not sc.clear(box):
        return False
    if not force and sc.wet(x, y, 0.018):              # never standing in a stream — adjust the margin here
        return False
    if not force:                                      # wholly in front of the ground, never against the sky
        top = sc.sky[int(max(0, box[0])):int(min(len(sc.sky), box[2] + 1))]
        if len(top) and box[1] < top.max() + 6:
            return False
    svg = MK.mark(role, q[0], q[1], P, FIG, flip=flip, scale=k)
    if not svg:
        return False
    sc.doc.layer(layer).append(svg)
    sc.claim(box, role, x, y, q[0], q[1])
    return True


def mark_near(sc, role, x, y, cond=None, spread=0.03, tries=120, flip=None, k=1.0):
    """Try (x, y), then spots around it, until the mark stands clear on good ground."""
    w, _ = MK.size(role, FIG * k)
    base = max(spread, 0.9 * w / V.SCALE)             # at least a body's width, in window units
    for t in range(tries):
        s_ = base * (1 + t / 20)                       # and wider the longer it looks
        xx = x if t == 0 else float(np.clip(x + sc.rng.normal(0, s_), 0.06, 0.94))
        yy = y if t == 0 else float(np.clip(y + sc.rng.normal(0, s_ * 0.7), 0.06, 0.90))
        if cond is not None and not cond[ij(sc.H, xx, yy)]:
            continue
        if not visible(sc.G, sc.H, xx, yy):
            continue
        fl = (sc.rng.random() < 0.5) if flip is None else flip
        if mark(sc, role, xx, yy, flip=fl, k=k):
            return (xx, yy)
    return None


# ---------------------------------------------------------------------------
# trees, placed first and drawn last
# ---------------------------------------------------------------------------
def tree_items(sc, hosts, step=0.05, scale=2.6, keep=0.9, conifer=None, shrub=False):
    """Trees on the classes in `hosts` (code -> density 0..1). conifer(z) says
    whether a tree at height z is a spire; shrub draws low round bushes."""
    G, H, Lc, rng = sc.G, sc.H, sc.Lc, sc.rng
    X, Y = F.jittered(step, rng)
    c = V.nearest(Lc['cls'], X, Y)
    dens = np.zeros(X.shape)
    for code, d in hosts.items():
        dens[c == code] = d
    ok = rng.random(X.shape) < dens * keep
    X, Y = X[ok], Y[ok]
    Zw = V.sample(H, X, Y)
    vis = G.visible(X, Y, Zw + 2)
    X, Y, Zw = X[vis], Y[vis], Zw[vis]
    sx, sy = V.project(X, Y, Zw)
    for k in range(len(X)):
        x, y = sx[k], sy[k]
        h = (7.5 + rng.random() * 4.5) * scale * (0.55 if shrub else 1.0)
        spire = conifer(Zw[k]) if conifer else False
        if spire:
            wdt = h * (0.30 + rng.random() * 0.08); yb = y - h * 0.08
            s = f'M{f1(x)} {f1(y - h)}L{f1(x + wdt)} {f1(yb)}L{f1(x)} {f1(yb)}Z'
            l_ = f'M{f1(x)} {f1(y - h)}L{f1(x)} {f1(yb)}L{f1(x - wdt)} {f1(yb)}Z'
            box = (x - wdt, y - h, x + wdt, y)
        else:
            r = h * (0.36 + rng.random() * 0.1) * (1.25 if shrub else 1.0)
            cx, cy = x, y - (r * 0.85 if shrub else h * 0.62)
            s = (f'M{f1(cx - r)} {f1(cy)}a{f1(r)} {f1(r * 0.92)} 0 1 1 {f1(2 * r)} 0'
                 f'a{f1(r)} {f1(r * 0.92)} 0 1 1 {f1(-2 * r)} 0Z')
            l_ = (f'M{f1(cx - r * 0.1)} {f1(cy - r * 0.92)}A{f1(r)} {f1(r * 0.92)} 0 0 0 {f1(cx - r * 0.1)} {f1(cy + r * 0.92)}'
                  f'A{f1(r * 0.55)} {f1(r * 0.92)} 0 0 1 {f1(cx - r * 0.1)} {f1(cy - r * 0.92)}Z')
            box = (cx - r, cy - r, cx + r, y)
        sc.trees.append((y, s, l_, box))


def emit_trees(sc, body=None, lit=None):
    """Draw the trees, back to front, leaving out every one under a claim."""
    keep = [t for t in sorted(sc.trees, key=lambda t: t[0]) if sc.clear(t[3], pad=2)]
    sc.dropped_trees = len(sc.trees) - len(keep)
    lay = sc.doc.layer('Trees')
    lay.append(f'<path d="{"".join(t[1] for t in keep)}" fill="{body or P["treeBody"]}"/>')
    lay.append(f'<path d="{"".join(t[2] for t in keep)}" fill="{lit or P["treeLit"]}"/>')


# ---------------------------------------------------------------------------
# water
# ---------------------------------------------------------------------------
def stream(sc, pts, w0=1.6, w1=4.5, cut=None):
    """A stream along pts, widening downstream, hidden where a ridge hides it."""
    G, H = sc.G, sc.H
    lay = sc.doc.layer('Streams')
    pts = F.densify(np.asarray(pts, float), 0.002)
    sc.water.append(pts)
    n = len(pts)
    for k0 in range(0, n - 1, 6):                    # short runs, so the width can grow
        seg = pts[k0:min(n, k0 + 7)]
        w = w0 + (w1 - w0) * (k0 / max(n - 1, 1))
        for r in Z.draped(G, H, seg, 1.5):
            d = K.d_poly(r, False, 0.8)
            lay.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="{w + 2.2:.1f}" '
                       f'stroke-opacity="0.45" stroke-linecap="round"/>')
            lay.append(f'<path d="{d}" fill="none" stroke="{P["waterLine"]}" stroke-width="{w:.1f}" '
                       f'stroke-linecap="round"/>')


def canal(sc, z, x_from=0.0, x_to=1.0, near=None, width=3.0, trim_from=None, length=None):
    """An irrigation channel on the contour at height z (it must keep its level),
    the longest run of that contour within [x_from, x_to]."""
    G, H = sc.G, sc.H
    best = None
    for lv, seg in R.world_lines(H, [z]):
        seg = seg[(seg[:, 0] >= x_from) & (seg[:, 0] <= x_to)]
        if len(seg) < 20:
            continue
        if near is not None:
            d = np.hypot(seg[:, 0] - near[0], seg[:, 1] - near[1]).min()
            score = -d
        else:
            score = len(seg)
        if best is None or score > best[0]:
            best = (score, seg)
    if best is None:
        return None
    seg = best[1]
    if trim_from is not None:                           # start at the stream, and run one way only
        k0 = int(np.argmin(np.hypot(seg[:, 0] - trim_from[0], seg[:, 1] - trim_from[1])))
        a, b = seg[k0:], seg[:k0 + 1][::-1]
        side = a if (len(a) and a[:, 1].mean() <= (b[:, 1].mean() if len(b) else 9)) else b
        if length is not None and len(side) > 2:
            cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(side, axis=0).T))])
            side = side[cum <= length]
        seg = side if len(side) > 10 else seg
    sc.water.append(np.asarray(seg, float))
    lay = sc.doc.layer('Streams')
    for r in Z.draped(G, H, seg, 2):
        d = K.d_smooth(r, False, 1.4)
        lay.append(f'<path d="{d}" fill="none" stroke="{P["benchDark"]}" stroke-width="{width + 3:.1f}" stroke-opacity="0.75" stroke-linecap="round"/>')
        lay.append(f'<path d="{d}" fill="none" stroke="{P["waterLine"]}" stroke-width="{width:.1f}" stroke-linecap="round"/>')
    return seg


# ---------------------------------------------------------------------------
# things people built, drawn (no icon library has them at this angle)
# ---------------------------------------------------------------------------
def ground_quad(H, x, y, hx, hy):
    """Screen corners of a world rectangle centred on (x, y), on the ground."""
    c = [(x - hx, y - hy), (x + hx, y - hy), (x + hx, y + hy), (x - hx, y + hy)]
    return [at(H, a, b, 0.5) for a, b in c]


def fenced_plot(sc, x, y, half=0.03, what='weather plot'):
    """A fenced weather plot: posts and two rails round a mown square, a
    louvred screen on legs and a rain gauge inside."""
    H, doc = sc.H, sc.doc
    q = ground_quad(H, x, y, half, half)
    inf = doc.layer('Infrastructure')
    poly = ' '.join(f'{f1(a[0])},{f1(a[1])}' for a in q)
    inf.append(f'<polygon points="{poly}" fill="{P["alpine"]}" fill-opacity="0.55" stroke="none"/>')
    hp = 2.2 * ICON                                    # fence height, px — adjust here
    posts, rails = [], []
    for a, b in zip(q, q[1:] + q[:1]):
        for t in np.linspace(0, 1, 5)[:-1]:
            p = a + (b - a) * t
            posts.append(f'M{f1(p[0])} {f1(p[1])}l0 {f1(-hp)}')
        for f in (0.55, 0.95):
            rails.append(f'M{f1(a[0])} {f1(a[1] - hp * f)}L{f1(b[0])} {f1(b[1] - hp * f)}')
    inf.append(f'<path d="{"".join(rails)}" fill="none" stroke="{P["benchLight"]}" stroke-width="1.3"/>')
    inf.append(f'<path d="{"".join(posts)}" fill="none" stroke="{P["benchLight"]}" stroke-width="1.8"/>')
    c = at(H, x + half * 0.25, y + half * 0.15)
    w = 2.6 * ICON
    inf.append(f'<path d="M{f1(c[0] - w * 0.35)} {f1(c[1])}l0 {f1(-w * 0.9)}M{f1(c[0] + w * 0.35)} {f1(c[1])}l0 {f1(-w * 0.9)}" '
               f'stroke="{P["whitewash"]}" stroke-width="1.4"/>')
    inf.append(F.box(c[0], c[1] - w * 0.9, w * 0.9, w * 0.7, w * 0.85, 'gable',
                     dict(P, wallLit=P['whitewash'], wallShade=P['concrete'], roof=P['whitewash'])))
    g = at(H, x - half * 0.45, y - half * 0.2)
    r = 0.55 * ICON
    inf.append(f'<path d="M{f1(g[0] - r)} {f1(g[1])}l0 {f1(-2.6 * r)}a{f1(r)} {f1(r * 0.4)} 0 0 1 {f1(2 * r)} 0l0 {f1(2.6 * r)}Z" '
               f'fill="{P["concrete"]}" stroke="{P["shade"]}" stroke-width="0.6"/>')
    xs = [a[0] for a in q]; ys = [a[1] for a in q]
    box = (min(xs) - 2, min(ys) - hp - w * 1.9, max(xs) + 2, max(ys) + 1)
    sc.claim(box, what, x, y, *at(H, x, y))
    return box


def gauge_cable(sc, a, b):
    """A river gauge: two posts on the banks and a cable across, with the
    hanging cradle the hydrologists ride out in."""
    H, inf = sc.H, sc.doc.layer('Infrastructure')
    pa, pb = at(H, *a), at(H, *b)
    hp = 6.5 * ICON
    ta, tb = pa - (0, hp), pb - (0, hp)
    sag = 0.12 * np.hypot(*(tb - ta))
    mid = (ta + tb) / 2 + (0, sag)
    inf.append(f'<path d="M{f1(pa[0])} {f1(pa[1])}L{f1(ta[0])} {f1(ta[1])}M{f1(pb[0])} {f1(pb[1])}L{f1(tb[0])} {f1(tb[1])}" '
               f'stroke="{P["pylon"]}" stroke-width="2.4" stroke-linecap="round"/>')
    inf.append(f'<path d="M{f1(ta[0])} {f1(ta[1])}Q{f1(mid[0])} {f1(mid[1])} {f1(tb[0])} {f1(tb[1])}" fill="none" '
               f'stroke="{P["pylon"]}" stroke-width="1.2"/>')
    t = 0.42
    cx = (1 - t) ** 2 * ta + 2 * (1 - t) * t * mid + t * t * tb
    cw = 2.2 * ICON
    inf.append(f'<path d="M{f1(cx[0])} {f1(cx[1])}l0 {f1(1.4 * ICON)}" stroke="{P["pylon"]}" stroke-width="1"/>'
               f'<rect x="{f1(cx[0] - cw / 2)}" y="{f1(cx[1] + 1.4 * ICON)}" width="{f1(cw)}" height="{f1(cw * 0.55)}" '
               f'fill="{P["awning2"]}" stroke="{P["shade"]}" stroke-width="0.7"/>')
    for p in (pa, pb):
        sc.claim((p[0] - 3, p[1] - hp - 2, p[0] + 3, p[1]), 'gauge post', None, None, *p)
    sc.claim((cx[0] - cw / 2 - 2, cx[1], cx[0] + cw / 2 + 2, cx[1] + 1.4 * ICON + cw * 0.6), 'gauge cradle')


def house(sc, x, y, w=8.0, d=6.0, h=5.5, roof='gable', colours=None, what='house'):
    """One building, sized in plate px times the clip's motif scale."""
    k = 1.5 * ICON
    q = at(sc.H, x, y)
    Pb = dict(P, **(colours or {}))
    sc.doc.layer('Settlements').append(F.box(q[0], q[1], w * k, d * k, h * k, roof, Pb))
    sc.claim(Z.house_box(q[0], q[1], w * k, d * k, h * k), what, x, y, *q)


def houses(sc, x, y, n, radius=0.03, cond=None, roofs=None, small=False, smax=32):
    """A cluster of n houses round (x, y), each on clear, gentle ground."""
    H, rng = sc.H, sc.rng
    roofs = roofs or [P['roof'], P['roofFlat'], P.get('metalRoof', P['roof'])]
    got = []
    for _ in range(n * 30):
        if len(got) >= n:
            break
        r = radius * np.sqrt(rng.random()); a = rng.random() * 2 * np.pi
        xx, yy = x + r * np.cos(a), y + r * np.sin(a) * 0.8
        if not (0.06 < xx < 0.94 and 0.06 < yy < 0.9):
            continue
        j, i = ij(H, xx, yy)
        if sc.Lc['slope'][j, i] > smax or (cond is not None and not cond[j, i]):
            continue
        if not visible(sc.G, H, xx, yy) or sc.wet(xx, yy, 0.035):
            continue
        k = 1.5 * ICON
        w_, d_, h_ = (5 + rng.random() * 2.5, 4 + rng.random() * 2, 3.6 + rng.random() * 1.8)
        if small:
            w_, d_, h_ = w_ * 0.8, d_ * 0.8, h_ * 0.8
        q = at(H, xx, yy)
        box = Z.house_box(q[0], q[1], w_ * k, d_ * k, h_ * k)
        if not sc.clear(box, pad=4):
            continue
        house(sc, xx, yy, w_, d_, h_, 'gable' if rng.random() < 0.55 else 'flat',
              dict(roof=roofs[int(rng.integers(len(roofs)))]))
        got.append((xx, yy))
    return got


def garden(sc, x, y, hx=0.026, hy=0.019):
    """A huerta: a small walled plot in rows, greener than anything round it."""
    H, inf = sc.H, sc.doc.layer('Fields')
    q = ground_quad(H, x, y, hx, hy)
    poly = ' '.join(f'{f1(a[0])},{f1(a[1])}' for a in q)
    inf.append(f'<polygon points="{poly}" fill="{P["paddyGreen2"]}" stroke="{P["benchLight"]}" stroke-width="1.4"/>')
    rows = []
    for t in np.linspace(0.12, 0.88, 7):              # planting rows, across the slope
        a = q[0] + (q[3] - q[0]) * t; b = q[1] + (q[2] - q[1]) * t
        rows.append(f'M{f1(a[0])} {f1(a[1])}L{f1(b[0])} {f1(b[1])}')
    inf.append(f'<path d="{"".join(rows)}" stroke="{P["treeLit"]}" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="3 2.4"/>')
    xs = [a[0] for a in q]; ys = [a[1] for a in q]
    return (min(xs), min(ys), max(xs), max(ys))


def dam_and_siphons(sc, lake, river=None):
    """Palcacocha's works: a dam across the outlet and, laid over it, the
    siphon pipes that hold the lake's level down."""
    H, G = sc.H, sc.G
    n = H.shape[0] - 1
    js, is_ = np.nonzero(lake)
    if not len(js):
        return None
    if river is not None and river.any():               # the outlet: where the lake runs out into its river
        rj, ri = np.nonzero(river)
        d = np.min(np.hypot(js[:, None] - rj[None, ::7], is_[:, None] - ri[None, ::7]), axis=1)
        k = int(np.argmin(d))
    else:
        k = int(np.argmin(js + 0.25 * is_))            # else the lake's front end
    ox, oy = is_[k] / n, js[k] / n
    path = downhill(H, ox, oy - 0.004, step=0.003, n=60)
    if len(path) < 3:
        return None
    d = path[min(10, len(path) - 1)] - path[0]; d = d / (np.hypot(*d) + 1e-9)
    nrm = np.array([-d[1], d[0]])
    inf = sc.doc.layer('Infrastructure')
    a, b = (np.array([ox, oy]) - nrm * 0.022), (np.array([ox, oy]) + nrm * 0.022)
    for r in Z.draped(G, H, F.densify(np.array([a, b]), 0.002), 2):
        inf.append(f'<path d="{K.d_poly(r, False, 0.8)}" fill="none" stroke="{P["shade"]}" stroke-width="{1.6 * ICON:.1f}" stroke-opacity="0.6" stroke-linecap="round"/>')
        inf.append(f'<path d="{K.d_poly(r, False, 0.8)}" fill="none" stroke="{P["concrete"]}" stroke-width="{1.15 * ICON:.1f}" stroke-linecap="round"/>')
    # the siphons: four pipes out of the lake, over the dam and down the
    # outflow's bank. Drawn straight between their ends on screen, as pipes
    # are; draped over every bump of the ground they read as a claw.
    end = np.array([ox, oy]) + d * 0.10 + nrm * 0.03
    p0 = at(H, *(np.array([ox, oy]) - d * 0.025), 2)
    p1 = at(H, ox, oy, 6)
    p2 = at(H, *end, 2)
    sd = np.array([1.0, 0.45]) * 0.55 * ICON           # side-by-side offset on screen — adjust spacing here
    for i in range(4):
        o = sd * (i - 1.5)
        pth = f'M{f1(p0[0] + o[0])} {f1(p0[1] + o[1])}L{f1(p1[0] + o[0])} {f1(p1[1] + o[1])}L{f1(p2[0] + o[0])} {f1(p2[1] + o[1])}'
        inf.append(f'<path d="{pth}" fill="none" stroke="{P["light"]}" stroke-width="{0.55 * ICON:.1f}" stroke-opacity="0.8" stroke-linecap="round" stroke-linejoin="round"/>')
        inf.append(f'<path d="{pth}" fill="none" stroke="#1A1D22" stroke-width="{0.34 * ICON:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
    sc.claim((min(p0[0], p2[0]) - 8, min(p0[1], p1[1]) - 8, max(p0[0], p2[0]) + 8, max(p0[1], p2[1]) + 8), 'siphons')
    pa = at(H, *a); pb = at(H, *b)
    sc.claim((min(pa[0], pb[0]) - 6, min(pa[1], pb[1]) - 10, max(pa[0], pb[0]) + 6, max(pa[1], pb[1]) + 6), 'dam', ox, oy)
    return (ox, oy), path


def trail(sc, pts, col=None, layer='Route'):
    """A footpath: a dotted line on the ground. layer='Streams' draws it under
    the trees, buildings and people instead of over them."""
    lay = sc.doc.layer(layer)
    for r in Z.draped(sc.G, sc.H, F.densify(np.asarray(pts, float), 0.002), 2):
        lay.append(f'<path d="{K.d_smooth(r, False, 1.2)}" fill="none" stroke="{col or P["road"]}" stroke-width="2.2" '
                   f'stroke-dasharray="1 5" stroke-linecap="round" stroke-opacity="0.95"/>')


def road(sc, pts):
    """A dirt road: a pale band with a darker edge."""
    lay = sc.doc.layer('Infrastructure')
    for r in Z.draped(sc.G, sc.H, F.densify(np.asarray(pts, float), 0.002), 2):
        d = K.d_smooth(r, False, 1.2)
        lay.append(f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="6" stroke-opacity="0.5" stroke-linecap="round" stroke-linejoin="round"/>')
        lay.append(f'<path d="{d}" fill="none" stroke="{P["road"]}" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>')


def tussocks(sc, mask, n=90, col=None):
    """Clumps of grass on wet ground: short strokes, in the front of the eye."""
    H, G, rng = sc.H, sc.G, sc.rng
    js, is_ = np.nonzero(mask)
    if not len(js):
        return
    N = H.shape[0] - 1
    out = []
    for k in rng.permutation(len(js))[:n]:
        x, y = is_[k] / N, js[k] / N
        if not visible(G, H, x, y, 1):
            continue
        q = at(H, x, y)
        h = 2.2 + rng.random() * 2.6
        out.append(f'M{f1(q[0] - 1.6)} {f1(q[1])}l1 {f1(-h)}M{f1(q[0])} {f1(q[1])}l0 {f1(-h * 1.2)}M{f1(q[0] + 1.6)} {f1(q[1])}l-1 {f1(-h)}')
    sc.doc.layer('Fields').append(f'<path d="{"".join(out)}" stroke="{col or P["sapling"]}" stroke-width="0.9" stroke-opacity="0.8"/>')


def pools(sc, mask, n=10):
    H, G, rng = sc.H, sc.G, sc.rng
    js, is_ = np.nonzero(mask)
    if not len(js):
        return
    N = H.shape[0] - 1
    lay = sc.doc.layer('Fields')
    for k in rng.permutation(len(js))[:n]:
        x, y = is_[k] / N, js[k] / N
        if not visible(G, H, x, y, 1):
            continue
        q = at(H, x, y)
        r = 3 + rng.random() * 5
        lay.append(f'<ellipse cx="{f1(q[0])}" cy="{f1(q[1])}" rx="{f1(r * 1.6)}" ry="{f1(r * 0.6)}" fill="{P["water"]}" '
                   f'stroke="{P["waterLine"]}" stroke-width="0.8"/>')


# ---------------------------------------------------------------------------
# the clip: block, cover, then the story
# ---------------------------------------------------------------------------
def block(num, rng, cover):
    cfg = dict(CLIPS[num]); cfg['skirt'] = Z.SKIRT

    def with_network(wc, Lc):                          # streams follow this window's drainage
        _ACC['acc'] = Lc['acc']
        return cover(wc, Lc)
    keep = R.FACE_RECEDE
    R.FACE_RECEDE = 0.45                               # the geology sits back on a clip
    try:
        cfg, wc, Lc, H, G, doc, hs = Z.base_block(cfg, rng, with_network)
    finally:
        R.FACE_RECEDE = keep
    return cfg, wc, Lc, H, G, doc, Scene(doc, G, H, Lc, rng)


def height_t(H):
    lo, hi = float(np.percentile(H, 1)), float(np.percentile(H, 99.5))
    return np.clip((H - lo) / (hi - lo), 0, 1), lo, hi


# ---- 21 · Palcacocha ---------------------------------------------------------
_TOWN = {}


def cover_21(wc, Lc):
    H = wc['H']; cls = Lc['cls'].copy(); sl = Lc['slope']
    t, lo, hi = height_t(H)
    Y = wc['Y']
    noise = T.fbm(wc['X'] * 7, Y * 7, 3, seed=211)
    # the valley under the lake is puna grassland with stands of quenual, not
    # the plate's wet forest; the town's fields open out at the front
    cls[cls == LC.FOREST] = LC.ALPINE
    cls[(cls == LC.ALPINE) & (noise > 0.32) & (sl > 14)] = LC.FOREST
    # Huaraz: a level site on the broadest gentle ground at the valley's mouth,
    # in the path of anything the lake lets go
    gentle = (Y > 0.1) & (Y < 0.38) & (wc['X'] > 0.12) & (wc['X'] < 0.88) & (sl < 30) & ~np.isin(cls, [LC.WATER, LC.GLACIER])
    score = T.blur(gentle.astype(float), 18)
    j0, i0 = np.unravel_index(np.argmax(score), score.shape)
    n = H.shape[0] - 1
    cx, cy = i0 / n, j0 / n
    r = np.hypot(wc['X'] - cx, Y - cy)
    w_ = np.clip((0.11 - r) / 0.05, 0, 1)                # level inside, blended at the rim — adjust the site's size here
    zc = float(np.median(H[r < 0.06]))
    H[:] = H * (1 - w_) + zc * w_
    Lc['slope'][:] = slope_of(H, CLIPS[21]['size'])
    cls[(r < 0.09) & ~np.isin(cls, [LC.WATER])] = LC.FIELD
    _TOWN['at'] = (cx, cy)
    sl = Lc['slope']
    cls[(Y < 0.2) & (sl >= 16) & ~np.isin(cls, [LC.WATER, LC.GLACIER, LC.FIELD])] = LC.GROUND
    return cls


def palcacocha(rng):
    cfg, wc, Lc, H, G, doc, sc = block(21, rng, cover_21)
    cls = Lc['cls']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.75, v_range=(-0.3, 1.3))
    tree_items(sc, {LC.FOREST: 0.55}, step=0.042)
    lake = np.zeros(cls.shape, bool)
    for lk, lvl, kind in wc['lakes']:
        lake |= lk
    lake &= cls == LC.WATER
    works = dam_and_siphons(sc, lake, river=(cls == LC.WATER) & ~lake)
    if works:
        (ox, oy), path = works
        run = downhill(H, *path[-1], step=0.003)
        stream(sc, np.vstack([path, run]), 1.8, 4.2)
        # two engineers at the siphons, and the early-warning mast on the moraine
        dry = ~np.isin(cls, [LC.WATER, LC.GLACIER]) & (Lc['slope'] < 30)
        mark_near(sc, 'standing', ox - 0.03, oy - 0.01, cond=dry, spread=0.012, flip=False)
        mark_near(sc, 'walker', ox + 0.03, oy - 0.02, cond=dry, spread=0.012, flip=True)
        for (x, y) in Z.find(Lc, H, G, (cls == LC.FOREFIELD) & (Lc['slope'] < 26), rng, n=6, spacing=0.03):
            q = at(H, x, y)
            box = (q[0] - 7 * ICON, q[1] - 27 * ICON, q[0] + 7 * ICON, q[1])
            if sc.clear(box):
                doc.layer('Infrastructure').append(Z.mast(q[0], q[1], 0.46 * ICON))
                sc.claim(box, 'warning mast', x, y, *q)
                break
    # Huaraz, in the flood path at the valley's foot, and Saúl Lliuya at his field
    if 'at' in _TOWN:
        tx, ty = _TOWN['at']
        got = houses(sc, tx, ty, 8, radius=0.1, cond=(cls == LC.FIELD),
                     roofs=[P['roof'], P['roof'], P['roofFlat'], P['metalRoof']], small=True, smax=28)
        if got:
            gx, gy = got[0]
            mark_near(sc, 'digger', gx + 0.03, gy - 0.02, cond=(cls == LC.FIELD), spread=0.02)
    emit_trees(sc)
    return doc, sc


# ---- 2 · CAMON, the Tien Shan ------------------------------------------------
def cover_2(wc, Lc):
    cls = Lc['cls'].copy()
    return cls


def camon(rng):
    cfg, wc, Lc, H, G, doc, sc = block(2, rng, cover_2)
    cls, sl = Lc['cls'], Lc['slope']
    tree_items(sc, {LC.FOREST: 0.8, LC.ALPINE: 0.05}, step=0.04, conifer=lambda z: True)   # Tien Shan spruce
    glacier = cls == LC.GLACIER
    n = H.shape[0] - 1
    js, is_ = np.nonzero(glacier)
    if len(js):
        k = int(np.argmin(H[js, is_]))                   # the snout: the glacier's lowest cell
        sx_, sy_ = is_[k] / n, js[k] / n
        run = downhill(H, sx_, sy_ - 0.01)
        stream(sc, run, 1.6, 4.6)
        # the stakes, across the tongue, and the glaciologist reading them
        gs = Z.find(Lc, H, G, glacier & (sl < 16), rng, n=1) or Z.find(Lc, H, G, glacier & (sl < 26), rng, n=1)
        if gs:
            gx, gy = gs[0]
            for i in range(5):
                xx = float(np.clip(gx + (i - 2) * 0.04, 0.05, 0.95)); yy = float(np.clip(gy + (i - 2) * 0.008, 0.05, 0.95))
                if glacier[ij(H, xx, yy)] and visible(G, H, xx, yy):
                    q = at(H, xx, yy)
                    box = (q[0] - 2 * ICON, q[1] - 14 * ICON, q[0] + 2 * ICON, q[1])
                    if sc.clear(box):
                        doc.layer('Infrastructure').append(Z.stake(q[0], q[1], 0.52 * ICON))
                        sc.claim(box, 'stake', xx, yy, *q)
            mark_near(sc, 'trekker', gx + 0.02, gy - 0.02, cond=glacier, spread=0.02, flip=False)
        # the weather mast on the moraine below the snout
        for (x, y) in Z.find(Lc, H, G, np.isin(cls, [LC.ROCK, LC.SCREE, LC.ALPINE]) & (sl < 24) &
                             (np.hypot(np.arange(n + 1)[None, :] / n - sx_, np.arange(n + 1)[:, None] / n - sy_) < 0.18),
                             rng, n=8, spacing=0.03):
            q = at(H, x, y)
            box = (q[0] - 7 * ICON, q[1] - 27 * ICON, q[0] + 7 * ICON, q[1])
            if sc.clear(box):
                doc.layer('Infrastructure').append(Z.mast(q[0], q[1], 0.46 * ICON))
                sc.claim(box, 'weather mast', x, y, *q)
                break
        # lower down: the station's hut and its fenced weather plot on the meadow
        meadow = np.isin(cls, [LC.ALPINE, LC.GROUND]) & (sl < 14)
        for (x, y) in Z.find(Lc, H, G, meadow, rng, n=10, spacing=0.04):
            if fenced_plot_fits(sc, x, y):
                fenced_plot(sc, x, y)
                hs = houses(sc, x + 0.05, y + 0.01, 1, radius=0.02, cond=meadow)
                break
        # and the gauge, where the stream leaves the meadow
        on = V.nearest(cls, run[:, 0], run[:, 1])
        ok_ = np.nonzero(np.isin(on, [LC.ALPINE, LC.FOREST, LC.GROUND]) & (np.arange(len(run)) > 10))[0]
        if len(ok_) > 4:
            k = int(ok_[len(ok_) // 3])
            p, q_ = run[k], run[min(k + 4, len(run) - 1)]
            d = (q_ - p) / (np.hypot(*(q_ - p)) + 1e-9); nrm = np.array([-d[1], d[0]])
            a, b = p - nrm * 0.035, p + nrm * 0.035
            if visible(G, H, *a) and visible(G, H, *b):
                gauge_cable(sc, a, b)
                mark_near(sc, 'standing', *(a - nrm * 0.012), spread=0.01, flip=False)
                mark_near(sc, 'walker', *(a - nrm * 0.02 - d * 0.02), spread=0.012, flip=True)
    emit_trees(sc)
    return doc, sc


def fenced_plot_fits(sc, x, y, half=0.03):
    q = ground_quad(sc.H, x, y, half, half)
    xs = [a[0] for a in q]; ys = [a[1] for a in q]
    box = (min(xs) - 2, min(ys) - 4.2 * ICON, max(xs) + 2, max(ys) + 1)
    return all(visible(sc.G, sc.H, x + dx, y + dy) for dx in (-half, half) for dy in (-half, half)) and sc.clear(box, pad=6)


# ---- 4 · Mendoza: the dry Andes ---------------------------------------------
def cover_4(wc, Lc):
    H = wc['H']; cls = Lc['cls'].copy(); sl = Lc['slope']
    t, lo, hi = height_t(H)
    noise = T.fbm(wc['X'] * 8, wc['Y'] * 8, 3, seed=41)
    cls[np.isin(cls, [LC.FOREST, LC.ALPINE, LC.GROUND])] = LC.DRY
    cls[np.isin(cls, [LC.ROCK, LC.SCREE])] = LC.DRYROCK
    cls[(cls == LC.DRYROCK) & (noise < -0.25)] = LC.DRY
    return cls


def mendoza(rng):
    vega_holder = {}

    def cover(wc, Lc):
        cls = cover_4(wc, Lc)
        H = wc['H']; sl = Lc['slope']
        n = H.shape[0] - 1
        g = cls == LC.GLACIER
        js, is_ = np.nonzero(g)
        if len(js):
            k = int(np.argmin(H[js, is_]))
            run = downhill(H, is_[k] / n, js[k] / n - 0.01)
            # the vega: the green, peat-forming meadow on the flat floor the
            # meltwater stream wanders across
            vega = flatten_floor(wc, Lc, run, 0.01, 0.30, width=0.15, size=CLIPS[4]['size'])   # adjust the vega's width here
            run = downhill(H, is_[k] / n, js[k] / n - 0.01)    # the water's way over the new floor
            vega_holder['run'] = run
            if vega is not None:
                vega &= ~np.isin(cls, [LC.GLACIER, LC.WATER])
                cls[vega] = LC.ALPINE
                vega_holder['vega'] = vega
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(4, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    run, vega = vega_holder.get('run'), vega_holder.get('vega')
    if run is not None:
        stream(sc, run, 1.4, 3.6)
    if vega is not None:
        tussocks(sc, vega, n=140)
        pools(sc, vega, n=9)
        js, is_ = np.nonzero(vega)
        if len(js):
            n = H.shape[0] - 1
            spots = Z.find(Lc, H, G, vega & (sl < 9), rng, n=1)
            cx, cy = spots[0] if spots else (is_.mean() / n, js.mean() / n)
            # the puesto: a stone hut and a round corral at the vega's edge
            hs = houses(sc, cx - 0.06, cy + 0.04, 1, radius=0.1, small=True,
                        roofs=[P['thatch']], cond=None, smax=36)
            for k_ in range(6):
                mark_near(sc, 'goat', cx + sc.rng.normal(0, 0.03), cy + sc.rng.normal(0, 0.02), cond=vega, spread=0.025)
            mark_near(sc, 'horse', cx + 0.05, cy - 0.02, cond=vega, spread=0.02)
            mark_near(sc, 'walker', cx - 0.03, cy - 0.04, cond=vega | ((cls == LC.DRY) & (sl < 30)), spread=0.03, flip=False)
    # the mine's road: switchbacks up the bare periglacial slope above the vega,
    # out over the ridge toward the pit across the border — adjust its bends here
    rock = np.isin(cls, [LC.DRYROCK, LC.DRY]) & (Lc['glacier_d'] > 0.05)
    starts = Z.find(Lc, H, G, rock & (sl < 30) & (Lc['glacier_d'] < 0.4), rng, n=8, spacing=0.05)
    for (rx, ry) in starts:
        if not (0.3 < rx < 0.85 and 0.12 < ry < 0.6):
            continue
        pts = [(rx, ry)]
        for i in range(6):
            pts.append((rx + (0.07 if i % 2 == 0 else -0.01), ry + 0.045 * (i + 1)))
        pts = [p for p in pts if 0.05 < p[0] < 0.95 and 0.05 < p[1] < 0.95]
        if len(pts) > 3:
            road(sc, pts)
            break
    # the glaciologist at the edge of the ice, verifying the inventory
    gl = cls == LC.GLACIER
    front = np.zeros(gl.shape, bool); front[: int(0.7 * gl.shape[0]), :] = True   # not on the skyline
    gs = Z.find(Lc, H, G, gl & (sl < 26) & front, rng, n=1)
    if gs:
        mark_near(sc, 'trekker', *gs[0], cond=gl & front, spread=0.02)
    emit_trees(sc)
    return doc, sc


# ---- 5 · huertas below the Cordillera Blanca --------------------------------
def huertas(rng):
    hold = {}

    def cover(wc, Lc):
        H = wc['H']; cls = Lc['cls'].copy(); sl = Lc['slope']
        t, lo, hi = height_t(H)
        cls[np.isin(cls, [LC.FOREST, LC.ALPINE, LC.TERRACE, LC.FIELD, LC.GROUND])] = LC.DRY
        cls[(t > 0.93) & (sl < 45)] = LC.SNOW               # the glacier upstream, small in the frame
        cls[(t > 0.965)] = LC.GLACIER
        # below the channel the slope is green: everything the acequia can reach
        z = float(np.percentile(H, 38))                     # the channel's level — adjust here
        noise = T.fbm(wc['X'] * 9, wc['Y'] * 9, 3, seed=55)
        irrigated = (H < z - 6) & (H > z - 300 + 70 * noise) & (sl < 40) & ~np.isin(cls, [LC.WATER])
        irrigated = T.blur(irrigated.astype(float), 2) > 0.5
        # andenes: the belt is cut into benches, each nearly flat, so there is
        # ground for a garden and a house — adjust the bench height here
        step = 38.0
        stepped = np.floor(H / step) * step + 0.22 * (H - np.floor(H / step) * step)
        wgt = T.blur(irrigated.astype(float), 4)
        H[:] = H * (1 - wgt) + stepped * wgt
        Lc['slope'][:] = slope_of(H, CLIPS[5]['size'])
        cls[irrigated] = LC.TERRACE
        cls[irrigated & (noise > 0.35)] = LC.FIELD
        hold['t'], hold['z'], hold['irr'] = t, z, irrigated
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(5, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    t = hold['t']
    n = H.shape[0] - 1
    # the stream from the ice, and the acequia taken off it along the contour
    jj, ii = np.unravel_index(np.argmax(np.where(cls == LC.SNOW, H, -1)), H.shape)
    run = downhill(H, ii / n, jj / n - 0.02)
    stream(sc, run, 1.4, 3.8)
    z_canal = hold['z']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.75, v_range=(-0.3, 1.3))
    Z.terraces_clip(doc, G, H, Lc, step=38)
    zr = V.sample(H, run[:, 0], run[:, 1])
    kx = int(np.argmin(np.abs(zr - z_canal)))
    take = run[kx]
    seg = canal(sc, z_canal, near=take, trim_from=take, length=0.7)
    if seg is None:
        return doc, sc
    # the huertas hang just below the channel, beside the houses that tend them
    below = hold['irr'] & (sl < 26)
    plots, gardens = [], []
    near_canal = polyline_mask(H.shape, seg, 0.09) & below
    for (x, y) in Z.find(Lc, H, G, near_canal, sc.rng, n=40, spacing=0.035):
        if len(plots) >= 7:
            break
        q = ground_quad(H, x, y, 0.026, 0.019)
        xs = [c[0] for c in q]; ys = [c[1] for c in q]
        box = (min(xs), min(ys) - 3, max(xs), max(ys))
        if sc.clear(box, pad=3):
            gardens.append(garden(sc, x, y))
            sc.claim(box, 'huerta', x, y, *at(H, x, y))
            plots.append((x, y))
    for (x, y) in plots[::2]:
        houses(sc, x + 0.05, y + 0.02, 1, radius=0.07, cond=hold['irr'] | (sl < 30), smax=36,
               roofs=[P['roof'], P['roof'], P['metalRoof']])
    # eucalyptus round the houses: the only trees on these dry slopes
    green = polyline_mask(H.shape, seg, 0.05) & (H < z_canal) & (sl < 30)
    Lc2 = dict(Lc); Lc2['cls'] = np.where(green, LC.FOREST, LC.DRY).astype(np.int8)
    sc.Lc = Lc2
    tree_items(sc, {LC.FOREST: 0.32}, step=0.03, scale=2.4, conifer=lambda z: False)
    sc.Lc = Lc
    # the women at their huertas
    roles = ['woman', 'gardener', 'woman']
    for role, (x, y) in zip(roles, plots[:: max(1, len(plots) // 3)]):
        mark_near(sc, role, x, y, cond=hold['irr'], spread=0.02, flip=sc.rng.random() < 0.5)
    emit_trees(sc)
    return doc, sc


# ---- 9 · Mount Kenya's water tower -------------------------------------------
def kenya(rng):
    hold = {}

    def cover(wc, Lc):
        H = wc['H']; cls = Lc['cls'].copy(); sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(wc['X'] * 6, wc['Y'] * 6, 3, seed=97)
        cls[:] = LC.FIELD                                   # the smallholdings of the midlands
        cls[t + 0.06 * noise > 0.58] = LC.FOREST              # the montane forest, the tower itself
        cls[t + 0.05 * noise < 0.2] = LC.DRY                  # the dry plains below
        wet = (t > 0.62) & (t < 0.85) & (sl < 7)              # a high wetland, the sponge
        wet = T.blur(wet.astype(float), 2) > 0.5
        cls[wet] = LC.ALPINE
        hold['wet'], hold['t'] = wet, t
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(9, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    t = hold['t']
    n = H.shape[0] - 1
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.75, v_range=(-0.3, 1.3))
    tussocks(sc, hold['wet'], n=80); pools(sc, hold['wet'], n=8)
    X_ = np.arange(n + 1)[None, :] / n
    run = best_stream(H, (cls == LC.FOREST) & (np.abs(X_ - 0.5) < 0.25) & (t > 0.7), rng)
    if run is None:
        run = downhill(H, 0.5, 0.9)
    stream(sc, run, 1.6, 4.8)
    tree_items(sc, {LC.FOREST: 0.85, LC.FIELD: 0.06, LC.DRY: 0.015}, step=0.04, conifer=lambda z: False)
    # the volunteer observer's weather station among the farms
    farm = (cls == LC.FIELD) & (sl < 22)
    for (x, y) in Z.find(Lc, H, G, farm, rng, n=12, spacing=0.04):
        if fenced_plot_fits(sc, x, y):
            fenced_plot(sc, x, y)
            mark_near(sc, 'standing', x - 0.03, y - 0.03, cond=(cls == LC.FIELD), spread=0.02, flip=False)
            houses(sc, x + 0.07, y + 0.02, 4, radius=0.09, cond=(cls == LC.FIELD), smax=34)
            break
    # a smallholder at her crops
    for (x, y) in Z.find(Lc, H, G, farm, rng, n=6, spacing=0.06):
        if mark_near(sc, 'grower', x, y, cond=farm, spread=0.01):
            break
    # the agro-pastoralists' cattle and goats on the plain, near the river
    plain = (cls == LC.DRY) & (sl < 10)
    near = polyline_mask(H.shape, run, 0.12) & plain
    spots = Z.find(Lc, H, G, near if near.any() else plain, rng, n=1)
    if spots:
        cx, cy = spots[0]
        for k_ in range(3):
            mark_near(sc, 'cattle', cx + sc.rng.normal(0, 0.04), cy + sc.rng.normal(0, 0.025), cond=plain, spread=0.03)
        for k_ in range(3):
            mark_near(sc, 'goat', cx + sc.rng.normal(0, 0.04), cy + sc.rng.normal(0, 0.025), cond=plain, spread=0.03)
        mark_near(sc, 'walker', cx - 0.06, cy - 0.03, cond=(cls == LC.DRY), spread=0.03, flip=True)
    emit_trees(sc)
    return doc, sc


# ---- 3 · Kilimanjaro's seven zones -------------------------------------------
# share of the climb each zone takes, from the authors' own tour of the
# mountain: savannah <1200 m, cultivated 1200-1800, rainforest 1800-3000,
# giant heather 3000-3800, moorland 3800-4500, alpine desert 4500-5600,
# ice field >5600 (summit 5895 m, foot ~700 m)
ZONES = [1200, 1800, 3000, 3800, 4500, 5600]
FOOT, TOP = 700.0, 5895.0
# share of the block's ground each zone takes, foot to summit — adjust here
SHARE = [0.13, 0.16, 0.22, 0.13, 0.13, 0.14, 0.09]


def kilimanjaro(rng):
    hold = {}

    def cover(wc, Lc):
        H = wc['H']; cls = Lc['cls'].copy(); sl = Lc['slope']
        t, lo, hi = height_t(H)
        noise = T.fbm(wc['X'] * 5, wc['Y'] * 5, 3, seed=33) * 0.03 * (hi - lo)
        H = T.blur(H, 22)                                     # broad belts across the slope, not every ridge — adjust the blur here
        # the seven zones in their order up the slope, each given a fair share
        # of the ground so all seven read (the real mountain's heights are in
        # ZONES; this window's are not Kilimanjaro's)
        cuts = np.quantile(H + noise, np.cumsum(SHARE)[:-1])
        bands = [LC.DRY, LC.FIELD, LC.FOREST, LC.TERRACE, LC.ALPINE, LC.DRYROCK, LC.GLACIER]
        code = np.digitize(H + noise, cuts)
        e = H
        cls = np.array(bands, dtype=np.int8)[code]
        cls[(code == 5) & (sl > 30)] = LC.SCREE
        cls[(code == 6) & (sl > 35)] = LC.SNOW
        hold['code'], hold['e'] = code, e
        return cls

    cfg, wc, Lc, H, G, doc, sc = block(3, rng, cover)
    cls, sl = Lc['cls'], Lc['slope']
    code = hold['code']
    F.fields(doc, G, H, Lc, P, rng, k=1 / cfg['size'] * 0.75, v_range=(-0.3, 1.3))
    tussocks(sc, code == 4, n=160)
    # trees by zone: a few on the savannah, homegarden trees among the farms,
    # dense rainforest, and the giant heather as low bushes
    tree_items(sc, {LC.FOREST: 0.9, LC.FIELD: 0.12}, step=0.032, scale=2.2, conifer=lambda z: False)
    tree_items(sc, {LC.TERRACE: 0.7}, step=0.03, scale=2.2, shrub=True)
    # the trail, from the plain to the ice, and the stations along it
    n = H.shape[0] - 1
    t, lo, hi = height_t(H)
    a = (Z.find(Lc, H, G, (code == 0) & (sl < 14) & (wc['Y'] < 0.35) & (np.abs(wc['X'] - 0.5) < 0.2), rng, n=1)
         or Z.find(Lc, H, G, (code <= 1) & (sl < 20) & (wc['Y'] < 0.4), rng, n=1))
    js, is_ = np.nonzero(code == 6)
    if a and len(js):
        k = int(np.argmin(np.hypot(is_ / n - a[0][0], js / n - a[0][1]) - 0.5 * H[js, is_] / H.max()))
        b = (is_[k] / n, js[k] / n)
        cost = F.cost_grid(H, Lc, 'trail', n=160)
        pts = F.route(cost, a[0], b)
        if pts is not None and len(pts) > 4:
            trail(sc, pts)
            # one station per zone up the line, as on the real mountain
            zones_on = V.nearest(code, pts[:, 0], pts[:, 1])
            last = None
            for z in (1, 2, 3, 4):
                idx = np.nonzero(zones_on == z)[0]
                if not len(idx):
                    continue
                p = pts[idx[len(idx) // 2]]
                if last is not None and np.hypot(*(p - last)) < 0.07:   # keep the stations apart
                    continue
                last = p
                for dx in (0.0, 0.015, -0.015, 0.03, -0.03):
                    x, y = float(p[0] + dx), float(p[1])
                    if not visible(G, H, x, y):
                        continue
                    q = at(H, x, y)
                    box = (q[0] - 4.5 * ICON, q[1] - 17 * ICON, q[0] + 4.5 * ICON, q[1])
                    if sc.clear(box):
                        doc.layer('Infrastructure').append(Z.mast(q[0], q[1], 0.3 * ICON))   # adjust station size here
                        sc.claim(box, 'station', x, y, *q)
                        break
            # and the highest one, on the right-hand peak, against the sky
            q = at(H, *PEAK_3)
            doc.layer('Infrastructure').append(sky_mast(q[0], q[1], 0.3 * ICON))
            sc.claim((q[0] - 4.5 * ICON, q[1] - 17 * ICON, q[0] + 4.5 * ICON, q[1]), 'station', *PEAK_3, *q)
            # walkers on the trail in the moorland
            for z in (2, 4, 5):                                  # walkers in the forest, the moorland, the desert
                idx = np.nonzero(zones_on == z)[0]
                if len(idx):
                    mark_near(sc, 'trekker', *pts[idx[len(idx) // 3]], spread=0.01, flip=False)
    emit_trees(sc)
    return doc, sc


PEAK_3 = (0.922, 0.728)                                  # the station on the right-hand peak — adjust here


def sky_mast(x, y, k):
    """The weather station again, in the colour of what stands against the sky."""
    keep = P['light']
    P['light'] = P['ink']
    try:
        return Z.mast(x, y, k)
    finally:
        P['light'] = keep


STORIES = {2: camon, 3: kilimanjaro, 4: mendoza, 5: huertas, 9: kenya, 21: palcacocha}


# ---------------------------------------------------------------------------
# the beauty check
# ---------------------------------------------------------------------------
def audit(sc):
    """What a reader would find odd, listed. Marks that overlap one another, a
    person or animal standing on water or ice, marks hidden behind a ridge or
    cut by the block's edge, trees left under a mark."""
    H, G, Lc = sc.H, sc.G, sc.Lc
    issues = []
    figures = [p for p in sc.placed if p[0] in MK.ROLES]
    for a in range(len(figures)):
        for b in range(a + 1, len(figures)):
            A, B = figures[a][3], figures[b][3]
            ox = max(0, min(A[2], B[2]) - max(A[0], B[0])); oy = max(0, min(A[3], B[3]) - max(A[1], B[1]))
            small = min((A[2] - A[0]) * (A[3] - A[1]), (B[2] - B[0]) * (B[3] - B[1]))
            if small > 0 and ox * oy / small > 0.15:
                issues.append(f'overlap: {figures[a][0]} and {figures[b][0]}')
    for what, sx, sy, box, x, y in sc.placed:
        if x is None:
            continue
        c = int(Lc['cls'][ij(H, x, y)])
        if what in MK.ROLES and what not in ('trekker',) and c in (LC.WATER, LC.GLACIER, LC.SNOW):
            issues.append(f'{what} stands on {LC.NAMES[c]}')
        if what in MK.ROLES and what == 'trekker' and c == LC.WATER:
            issues.append(f'{what} stands on water')
        if not visible(G, H, x, y, 1):
            issues.append(f'{what} is hidden behind the ground')
        if what in MK.ROLES and sc.wet(x, y, 0.012):
            issues.append(f'{what} stands in a stream')
        if not (0.04 < x < 0.96 and 0.04 < y < 0.96):
            issues.append(f'{what} is at the block edge')
    return dict(issues=issues, marks=sorted({p[0] for p in sc.placed}),
                count=len(sc.placed), trees_dropped=getattr(sc, 'dropped_trees', 0))


def make(num, out):
    rng = np.random.default_rng(300 + num)
    doc, sc = STORIES[num](rng)
    open(out, 'w').write(doc.svg())
    rep = audit(sc)
    rep['story'] = num
    return rep


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--light' in sys.argv:
        R.use_light()
    which, out = args[0], args[1]
    if which == 'all':
        import os
        os.makedirs(out, exist_ok=True)
        theme = 'light' if '--light' in sys.argv else 'dark'
        reps = [make(n, os.path.join(out, f'story-{n:02d}-{theme}.svg')) for n in sorted(STORIES)]
    else:
        reps = [make(int(which), out)]
    for r in reps:
        print(json.dumps(r))
