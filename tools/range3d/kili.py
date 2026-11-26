"""
Figure 6 of story 23, "Kilimanjaro: The Water Pump of Life" (Marchant,
Waruingi & Supuk): the mountain as the source of Amboseli's swamps, drawn as
a block diagram in the art of the zoom clips.

Redrawn from the authors' hand sketch: Kilimanjaro behind, the savanna below
it, the swamps in front, and the water that links them. Cloud caught by the
montane forest becomes rain, the rain sinks into the porous lava, travels
underground beneath the plain and rises again as the springs that feed the
swamps. Revised after the authors' feedback (Nov 2026): rain arrives from
the east (left), so the vegetation belts and the cloud are thicker on that
side; the forest is cut into by square fields; the swamps are separate
patches; Maasai bomas, a lodge and its airstrip stand on the plain; and only
two labels remain, Rainfall and Hydrogeology.

The ground is designed, not measured: Kibo's flat summit with its last ice,
Mawenzi's jagged peak to the east, the Shira plateau to the west, a shield
of lava falling to the Amboseli plain some 60 km away. Heights are true;
the block is drawn with a vertical exaggeration (VE).

    python3 kili.py OUT.svg [--light] [--no-text]
"""
import sys
import numpy as np
import terrain as T
import view as V
import svgkit as K
import render as R
import marks as MK

f1 = K.f1
P = R.PAL

# --- the block — adjust here ---------------------------------------------------
CANVAS = (1800, 1200)          # px — adjust canvas size here
MARGIN = (240, 170, 70, 70)     # l, t, r, b: air around the block, px — adjust here
SPAN_M = 60000.0               # ground span of the block, m (Amboseli to the summit is ~45 km)
VE = 4.2                       # vertical exaggeration — adjust the mountain's height here
FLOOR = -450.0                 # the block's floor, m above sea level — adjust the depth of the cut here
N = 520                        # grid
TEXT = '--no-text' not in sys.argv     # the authors' four labels — False draws the picture alone

# where things are, in block coordinates (x right, y back; 0..1)
KIBO = (0.30, 0.80)            # Kibo's summit
MAWENZI = (0.11, 0.87)         # Mawenzi, to the east (left, seen from Amboseli)
SHIRA = (0.56, 0.80)           # the Shira plateau, to the west
# the swamps: patches on the plain, (cx, cy, rx, ry, turn in degrees); the
# first reaches the west face, where its spring shows in section — adjust here
SWAMPS = [(0.06, 0.130, 0.10, 0.042, -8),
          (0.30, 0.170, 0.080, 0.034, 10),
          (0.50, 0.105, 0.066, 0.030, -6),
          (0.71, 0.225, 0.048, 0.024, 15)]
AIRSTRIP = (0.79, 0.40, 0.20, 0.014, 8)      # centre, length, width, turn — adjust here
LODGE = [(0.875, 0.455), (0.905, 0.445), (0.89, 0.475)]
BOMAS = [(0.88, 0.15, 0.044), (0.94, 0.30, 0.037)]   # centre and radius of each Maasai boma

# heights, m — the bands of the mountain. Rain comes from the east (left, seen
# from Amboseli), so every belt is wider and reaches lower on the left than on
# the dry right: (wet side, dry side) — adjust here
PLAIN = 1120                   # Amboseli
FARM_TOP = (1650, 2250)        # cultivation below the forest
FOREST_TOP = (3350, 2800)      # montane forest
UPPER_TOP = (3850, 3250)       # upper (Erica) forest, olive-brown, thinning to the tree line at the cloud base
HEATH_TOP = (4150, 3650)       # Erica heath (the first light-green band)
MOOR_TOP = (4550, 4100)        # moorland (the second, paler green band), alpine desert above
ICE_FROM = 5650                # the summit icefields
CLOUD_AT = 2700                # the cloud belt sits on the forest at this height


def wet(X):
    """1 on the wet, east side (left), falling to 0 on the dry west (right)."""
    return np.clip(1 - np.asarray(X, float) / 0.8, 0, 1)


def band(pair, X):
    w = wet(X)
    return pair[1] + (pair[0] - pair[1]) * w

# extra colours for this figure, dark and light printing — adjust colours here
EXTRA = dict(
    dark=dict(swamp='#2F5A48', papyrus='#4F7A52', savanna='#5E5A3E', heath='#4A5A44', desert='#4B4F55',
              moor='#5E6C52', upperForest='#3E4430', upperBody='#2E301F', upperLit='#5E6240', fence='#8A7458', bomaGround='#6A6048', strip='#9C9480',
              lava='#4A4650', tuff='#5C5242', base='#303A48', flow='#5FB4E8', cloud='#DCE8F1',
              labelInk='#DCE8F1', labelRule='#8AA2B2'),
    light=dict(swamp='#9CC4A0', papyrus='#6E9B6A', savanna='#D6C894', heath='#B4BF98', desert='#CBC8C2',
               moor='#CDD5AE', upperForest='#A6A273', upperBody='#6B6A3E', upperLit='#A39E66', fence='#8C6E4A', bomaGround='#C9B98A', strip='#B9AE95',
               lava='#B3AAB4', tuff='#D9CBA6', base='#9AA3AE', flow='#2E7EB5', cloud='#FFFFFF',
               labelInk='#26333C', labelRule='#64798A'),
)

# land cover codes
SAV, SWAMP, WATER, FARM, FOREST, HEATH, DESERT, ICE, ROCK, MOOR, UPPER = range(11)
COVER = {SAV: 'savanna', SWAMP: 'swamp', WATER: 'water', FARM: 'field', FOREST: 'forest', UPPER: 'upperForest',
         HEATH: 'heath', MOOR: 'moor', DESERT: 'desert', ICE: 'glacier', ROCK: 'rock'}


def smooth(a, b, t):
    return T.smoothstep(a, b, t)


# --- the ground ----------------------------------------------------------------
def swamp_field(X, Y, pad=0.0):
    """0..1: how far inside a swamp a point is (1 at a patch's centre). pad
    widens every patch, for keeping trees and animals off its edge."""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    wob = 0.28 * T.fbm(X * 13, Y * 13, 3, seed=41)                 # lobed, uneven edges
    out = np.zeros(np.broadcast(X, Y).shape)
    for cx, cy, rx, ry, rot in SWAMPS:
        a = np.radians(rot)
        dx, dy = X - cx, Y - cy
        u = dx * np.cos(a) + dy * np.sin(a); v = -dx * np.sin(a) + dy * np.cos(a)
        d = np.sqrt((u / (rx + pad)) ** 2 + (v / (ry + pad)) ** 2)
        out = np.maximum(out, np.clip(1 - d - wob, 0, 1))
    return out


def build():
    xs = np.linspace(0, 1, N)
    X, Y = np.meshgrid(xs, xs)
    H = PLAIN + 280 * Y ** 1.5                                   # the plain, rising toward the mountain
    r = np.hypot((X - KIBO[0]) * 0.85, (Y - KIBO[1]) * 1.1)      # broader east-west than north-south
    H += 2900 * np.clip(1 - r / 0.62, 0, 1) ** 1.9              # the shield
    H += 2300 * smooth(0.0, 1.0, np.clip(1 - r / 0.26, 0, 1)) ** 0.8   # Kibo's dome, cut off below
    # the summit: a broad, flat top with a shallow crater, its rim near 5,900 m
    top = 5780 + 110 * smooth(0.035, 0.07, r)
    H = np.where(H > top, top + (H - top) * 0.03, H)
    H -= 110 * np.clip(1 - r / 0.03, 0, 1) ** 0.7               # the inner crater
    # Mawenzi: a jagged, eroded peak
    rm = np.hypot(X - MAWENZI[0], (Y - MAWENZI[1]) * 1.2)
    rough = 0.75 + 0.5 * T.ridged(X * 18, Y * 18, 4, seed=7)
    H += 1750 * np.clip(1 - rm / 0.13, 0, 1) ** 1.3 * rough
    # the Shira plateau
    rs = np.hypot(X - SHIRA[0], (Y - SHIRA[1]) * 1.3)
    H += 650 * np.clip(1 - rs / 0.12, 0, 1) ** 0.5
    # radial gullies on the flanks, and the small relief of the plain
    ang = np.arctan2(Y - KIBO[1], X - KIBO[0])
    flank = smooth(1500, 2600, H) * (1 - smooth(4800, 5600, H))
    H += 45 * flank * T.ridged(np.cos(ang) * 9 + X * 3, np.sin(ang) * 9 + Y * 3, 3, seed=11)
    H += 25 * T.fbm(X * 14, Y * 14, 4, seed=5) + 90 * flank * T.fbm(X * 30, Y * 30, 3, seed=9)
    # parasitic cones on the lower flank, as on the real mountain
    for cx, cy, h in [(0.53, 0.55, 140), (0.24, 0.60, 120), (0.70, 0.62, 110)]:
        H += h * np.clip(1 - np.hypot(X - cx, Y - cy) / 0.03, 0, 1) ** 1.3
    # the swamps lie in a shallow trough
    S = swamp_field(X, Y)
    H -= 8 * S
    return X, Y, H, S


def classify(X, Y, H, S):
    rng_ = T.fbm(X * 11, Y * 11, 3, seed=21) * 160                   # band edges wander
    farm, forest, upper, heath, moor = (band(b, X) for b in (FARM_TOP, FOREST_TOP, UPPER_TOP, HEATH_TOP, MOOR_TOP))
    C = np.full(H.shape, SAV)
    C[H > farm + rng_ - (150 + 350 * wet(X))] = FARM                 # a wide farm belt only on the wet side
    # farms only where the mountain's soils are: a patchy band, not a belt
    patchy = T.fbm(X * 16, Y * 16, 3, seed=31) > -0.15
    C[(C == FARM) & ~patchy & (H < farm - 150)] = SAV
    C[H > farm + rng_] = FOREST
    C[H > forest + rng_] = UPPER
    C[H > upper + rng_] = HEATH
    C[H > heath + rng_] = MOOR
    C[H > moor + rng_] = DESERT
    # forest conversion: square blocks of farmland cut into the lower forest,
    # most of them on the wet side where the forest is richest — adjust here
    cell = 0.024
    ci, cj = np.floor(X / cell), np.floor(Y / cell)
    lot = (np.sin(ci * 12.9898 + cj * 78.233) * 43758.5453) % 1.0      # one draw per block
    cut = (C == FOREST) & (H < farm + 700) & (lot < 0.15 + 0.45 * wet(X))
    C[cut] = FARM
    ys, xs = np.gradient(H, SPAN_M / (N - 1))
    slope = np.degrees(np.arctan(np.hypot(xs, ys)))
    C[(H > 3900) & (slope > 22)] = ROCK                              # Mawenzi's and Kibo's bare walls
    # the last ice: fragments on Kibo's summit plateau
    for cx, cy, rad in [(KIBO[0] - 0.012, KIBO[1] - 0.034, 0.022), (KIBO[0] + 0.03, KIBO[1] + 0.02, 0.012), (KIBO[0] - 0.035, KIBO[1] + 0.012, 0.008)]:
        C[(np.hypot(X - cx, (Y - cy) * 1.4) < rad + 0.004 * T.fbm(X * 80, Y * 80, 2, seed=3)) & (H > ICE_FROM)] = ICE
    C[S > 0.02] = SWAMP
    C[S > 0.55] = WATER
    return C


# --- drawing -------------------------------------------------------------------
def at(H, x, y, lift=0.0):
    return V.project(x, y, V.sample(H, x, y) + lift)


def ground(doc, H, C, G):
    m = G.mask
    px, py = np.nan_to_num(G.px), np.nan_to_num(G.py)
    doc.defs.append(f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
                    f'<stop offset="0" stop-color="{P["sky0"]}"/><stop offset="1" stop-color="{P["sky1"]}"/></linearGradient>')
    doc.layer('Sky').append(f'<rect width="{V.W}" height="{V.H_PX}" fill="url(#sky)"/>')
    doc.layer('Ground').append(f'<path d="{K.trace(m, blur=0, step=1.5)}" fill="{P["savanna"]}"/>')
    CC = np.where(m, V.nearest(C, px, py), -1)
    for code, nm in COVER.items():
        if code == SAV:
            continue
        mk = CC == code
        if mk.sum() < 20:
            continue
        doc.layer('Cover').append(f'<path d="{K.trace(mk, blur=1, step=2.0)}" fill="{P[nm]}" fill-rule="evenodd"/>')
    # light and shade, from the north-west, as on every clip
    gy, gx = np.gradient(H, SPAN_M / (N - 1))
    nx, ny, nz = -gx * VE * 1.6, -gy * VE * 1.6, np.ones_like(H)
    hs = (nx * R.LIGHT[0] + ny * R.LIGHT[1] + nz * R.LIGHT[2]) / np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    Sh = np.where(m, V.sample(hs, px, py), 1.0)
    for lv, op in [(0.62, 0.12), (0.48, 0.12), (0.34, 0.13)]:      # shade bands — adjust shading here
        doc.layer('Shade').append(f'<path d="{K.trace(m & (Sh < lv), blur=2, step=2.2)}" fill="{P["shade"]}" '
                                  f'fill-opacity="{op}" fill-rule="evenodd"/>')
    # contours every 200 m, index every 1,000 m — adjust intervals here
    D = R.depth_image(G)
    jump = np.zeros_like(m)
    dd = np.abs(np.diff(np.nan_to_num(D, nan=9), axis=0)) > 0.012
    jump[1:] |= dd; jump[:-1] |= dd
    Z = np.where(m & ~jump, G.pz, np.nan)
    for lv, segs in K.lines(Z, list(range(1200, 6000, 200))).items():
        idx = lv % 1000 == 0
        d = ''.join(K.d_poly(sg, False, 2.0) for sg in segs)
        if d:
            doc.layer('Contours').append(f'<path d="{d}" fill="none" stroke="{P["ink"]}" stroke-width="{0.9 if idx else 0.5}" '
                                         f'stroke-opacity="{0.32 if idx else 0.16}"/>')
    top = np.where(m.any(0), m.argmax(0), -1)
    cols = np.nonzero(top >= 0)[0]
    doc.layer('Skyline').append(f'<path d="{K.d_smooth(np.stack([cols + 0.5, top[cols] + 0.5], 1), False, 2.0)}" '
                                f'fill="none" stroke="{P["ink"]}" stroke-width="1.4" stroke-opacity="0.7"/>')


def swamp_detail(doc, H, C, G, rng):
    """Papyrus tussocks across the swamp, and a pale sheen on its open water."""
    out = []
    for _ in range(4000):
        x, y = rng.uniform(0, 0.82), rng.uniform(0.05, 0.30)
        if V.nearest(C, x, y) != SWAMP:
            continue
        z = V.sample(H, x, y)
        if not G.visible(x, y, z + 1):
            continue
        sx, sy = V.project(x, y, z)
        h = rng.uniform(4, 8)                                         # tussock size, px — adjust here
        out.append(f'M{f1(sx - h * 0.5)} {f1(sy)}L{f1(sx - h * 0.15)} {f1(sy - h)}M{f1(sx)} {f1(sy)}L{f1(sx)} {f1(sy - h * 1.2)}'
                   f'M{f1(sx + h * 0.5)} {f1(sy)}L{f1(sx + h * 0.15)} {f1(sy - h)}')
    doc.layer('Swamp').append(f'<path d="{"".join(out)}" fill="none" stroke="{P["papyrus"]}" stroke-width="1.1" '
                              f'stroke-linecap="round"/>')


def _mix(a, b, t):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]; cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02X%02X%02X' % tuple(int(round(ca[k] + (cb[k] - ca[k]) * t)) for k in range(3))


def trees(doc, H, C, G, rng):
    """The montane forest as a dense stand of round crowns, two-toned as on the clips."""
    X, Y = np.meshgrid(np.arange(0.002, 1, 0.0062), np.arange(0.002, 1, 0.0062))
    X = (X + rng.uniform(-0.003, 0.003, X.shape)).ravel(); Y = (Y + rng.uniform(-0.003, 0.003, Y.shape)).ravel()
    # the north side's forest is drier and more open than the south's, and cut
    # into by clearings — adjust its density here
    gaps = T.fbm(X * 22, Y * 22, 3, seed=61) < -0.25
    dens = np.clip(0.55 + 0.25 * wet(X) + 0.9 * T.fbm(X * 7, Y * 7, 3, seed=62), 0.15, 1.0)   # thick and thin stands
    cls = V.nearest(C, X, Y)
    Zc = V.sample(H, X, Y)
    lo, hi = band(FOREST_TOP, X), band(UPPER_TOP, X)
    up = np.clip((Zc - lo) / (hi - lo), 0, 1) * (cls == UPPER)       # 0 at the forest's top, 1 at the tree line
    dens = np.where(cls == UPPER, np.maximum(dens, 0.8) * (1 - 0.6 * up ** 2.2), dens)   # dense, opening out only near the tree line
    keep = np.isin(cls, (FOREST, UPPER)) & (rng.random(X.shape) < dens) & (~gaps | (cls == UPPER))
    X, Y, up = X[keep], Y[keep], up[keep]
    Z = V.sample(H, X, Y)
    vis = G.visible(X, Y, Z + 2)
    X, Y, Z, up = X[vis], Y[vis], Z[vis], up[vis]
    sx, sy = V.project(X, Y, Z)
    order = np.argsort(sy)
    # crowns grade from the forest's greens to the upper forest's olive-browns,
    # in four steps, with a little mixing across each step — adjust tones here
    steps = 4
    tones = [(_mix(P['treeBody'], P['upperBody'], i / (steps - 1)), _mix(P['treeLit'], P['upperLit'], i / (steps - 1)))
             for i in range(steps)]
    lit = [[] for _ in range(steps)]; body = [[] for _ in range(steps)]
    for k in order:
        g = np.clip(up[k] * 1.25 + rng.normal(0, 0.12), 0, 1)
        b = int(round(g * (steps - 1)))
        r = (3.2 + rng.random() * 1.6) * (1 - 0.45 * up[k])             # crown radius, px; smaller toward the tree line — adjust here
        cx, cy = sx[k], sy[k] - r * 1.1
        body[b].append(f'M{f1(cx - r)} {f1(cy)}a{f1(r)} {f1(r * 0.9)} 0 1 1 {f1(2 * r)} 0a{f1(r)} {f1(r * 0.9)} 0 1 1 {f1(-2 * r)} 0Z')
        lit[b].append(f'M{f1(cx - r * 0.1)} {f1(cy - r * 0.9)}A{f1(r)} {f1(r * 0.9)} 0 0 0 {f1(cx - r * 0.1)} {f1(cy + r * 0.9)}'
                   f'A{f1(r * 0.55)} {f1(r * 0.9)} 0 0 1 {f1(cx - r * 0.1)} {f1(cy - r * 0.9)}Z')
    for b in reversed(range(steps)):                                  # higher (farther) stands first
        if body[b]:
            doc.layer('Trees').append(f'<path d="{"".join(body[b])}" fill="{tones[b][0]}"/>')
            doc.layer('Trees').append(f'<path d="{"".join(lit[b])}" fill="{tones[b][1]}"/>')


def fields(doc, H, C, G, rng):
    """Farmland as a mosaic of small square parcels, set square to the block,
    so the forest cut back for it reads as fields."""
    out = {k: [] for k in ('fieldGreen', 'fieldOchre', 'fieldFallow', 'field')}
    step = 0.0075                                                     # parcel size — adjust here
    for x in np.arange(step / 2, 1, step):
        for y in np.arange(0.2, 1, step):
            if V.nearest(C, x, y) != FARM or rng.random() < 0.12:
                continue
            g = step * 0.42
            pts = np.array([[x - g, y - g], [x + g, y - g], [x + g, y + g], [x - g, y + g]])
            z = V.sample(H, pts[:, 0], pts[:, 1]) + 1
            if not G.visible(pts[:, 0], pts[:, 1], z).all():
                continue
            sx, sy = V.project(pts[:, 0], pts[:, 1], z)
            out[['fieldGreen', 'fieldOchre', 'fieldFallow', 'field'][int(rng.integers(4))]].append(
                'M' + 'L'.join(f'{f1(a_)} {f1(b_)}' for a_, b_ in zip(sx, sy)) + 'Z')
    for k, ds in out.items():
        if ds:
            doc.layer('Fields').append(f'<path d="{"".join(ds)}" fill="{P[k]}" stroke="{P["shade"]}" '
                                       f'stroke-width="0.4" stroke-opacity="0.35"/>')


# --- the cut faces: the mountain's plumbing -----------------------------------
def face_line(face, n=600):
    s = np.linspace(0, 1, n)
    return (s, np.zeros_like(s), s) if face == 'west' else (s, s, np.zeros_like(s))


def layers_of(ztop):
    """The rock beneath a face, top to bottom: a skin of soil and ash, lava
    flows that are porous (the aquifers) between tighter beds of tuff, lake
    beds under the plain, and the old basement the volcano was built on."""
    k = np.ones(61) / 61
    zs = np.convolve(np.pad(ztop, 30, mode='edge'), k, 'valid')     # the flows follow the ground, smoothed
    basement = -250 + 150 * np.clip((zs - PLAIN) / 3000, 0, 1)        # top of the old basement, m — adjust here
    plain = np.clip((PLAIN + 260 - zs) / 260, 0, 1)                 # 1 under the plain
    frac = lambda f: basement + (zs - basement) * f
    soil = ztop - 35
    beds = [('lava', soil, frac(0.78)), ('tuff', frac(0.78), frac(0.64)), ('lava', frac(0.64), frac(0.40)),
            ('tuff', frac(0.40), frac(0.30)), ('lava', frac(0.30), basement)]
    lake = ztop - 35 - 170 * plain                                   # lake beds and silts under the plain
    return soil, beds, lake, plain, basement, frac


def faces(doc, H, rng):
    lay = doc.layer('Faces'); sym = doc.layer('Face-symbols')
    fl = doc.layer('Groundwater')
    out = {}
    for face in ('west', 'south'):
        s, x, y = face_line(face)
        ztop = V.sample(H, x, y)
        tone = 1.04 if face == 'west' else 0.86
        soil, beds, lake, plain, basement, frac = layers_of(ztop)
        base = np.full_like(ztop, V.ZBASE)
        def band(top_z, bot_z, col, op=1.0):
            top_z = np.minimum(top_z, ztop); bot_z = np.minimum(np.maximum(bot_z, base), top_z)
            if np.all(top_z - bot_z < 0.5):
                return
            t_ = np.stack(V.project(x, y, top_z), 1); b_ = np.stack(V.project(x, y, bot_z), 1)
            lay.append(f'<path d="{K.d_poly(np.concatenate([t_, b_[::-1]]), True, 1.0)}" fill="{R._tone(col, tone)}" '
                       f'fill-opacity="{op}" stroke="{P["shade"]}" stroke-width="0.4" stroke-opacity="0.45"/>')
        band(basement, base, P['base'])
        for nm, t_, b_ in beds:
            band(t_, b_, P[nm])
        band(np.where(plain > 0.02, soil, base), np.where(plain > 0.02, lake, base), P['alluvium'])
        band(ztop, soil, P['soil'])
        # symbols: vesicles in the lava, dots in the tuff, crosses in the basement
        along = np.array(V.project(x[8], y[8], 0)) - np.array(V.project(x[0], y[0], 0)); along /= np.hypot(*along)
        d_lava, d_tuff, d_base = [], [], []
        for si in range(4, len(s) - 4, 7):
            for z in np.arange(V.ZBASE + 30, ztop[si] - 50, 85):
                zz = z + rng.uniform(-20, 20)
                px_, py_ = V.project(x[si], y[si], zz)
                if zz < basement[si]:
                    d_base.append(f'M{f1(px_ - 2.2)} {f1(py_)}l4.4 0M{f1(px_)} {f1(py_ - 2.2)}l0 4.4')
                elif plain[si] > 0.02 and lake[si] < zz < soil[si]:
                    a = np.array([px_, py_]) - along * 3; b = a + along * 6
                    d_tuff.append(f'M{f1(a[0])} {f1(a[1])}L{f1(b[0])} {f1(b[1])}')
                else:
                    nm = next((n_ for n_, t_, b_ in beds if b_[si] <= zz < t_[si]), None)
                    if nm == 'lava':
                        rr = rng.uniform(0.8, 1.5)
                        d_lava.append(f'M{f1(px_ - rr)} {f1(py_)}a{f1(rr)} {f1(rr * 0.7)} 0 1 0 {f1(2 * rr)} 0'
                                      f'a{f1(rr)} {f1(rr * 0.7)} 0 1 0 {f1(-2 * rr)} 0')
                    elif nm == 'tuff':
                        d_tuff.append(f'M{f1(px_)} {f1(py_)}l0.1 0M{f1(px_ + 3)} {f1(py_ + 1)}l0.1 0')
        for d, wdt in ((d_lava, 0.6), (d_tuff, 1.2), (d_base, 0.6)):
            if d:
                sym.append(f'<path d="{"".join(d)}" fill="none" stroke="{P["ink"]}" stroke-width="{wdt}" '
                           f'stroke-opacity="0.28" stroke-linecap="round"/>')
        # the water table: deep under the mountain, at the surface in the swamp
        swamp = swamp_field(x, y) > 0.02
        depth = 40 + 0.22 * np.clip(ztop - PLAIN - 150, 0, None)
        wt = np.where(swamp, ztop + 2, ztop - depth)
        wt = np.convolve(np.pad(wt, 12, mode='edge'), np.ones(25) / 25, 'valid')
        wt = np.minimum(wt, ztop + 2)
        pts = np.stack(V.project(x, y, wt), 1)
        fl.append(f'<path d="{K.d_poly(pts, False, 1)}" fill="none" stroke="{P["flow"]}" stroke-width="1.2" '
                  f'stroke-dasharray="7 4" stroke-opacity="0.9"/>')
        # the outline of the face
        t_ = np.stack(V.project(x, y, ztop), 1); b_ = np.stack(V.project(x, y, base), 1)
        lay.append(f'<path d="{K.d_poly(np.concatenate([t_, b_[::-1]]), True, 1.0)}" fill="none" stroke="{P["ink"]}" '
                   f'stroke-width="1.2" stroke-opacity="0.8" stroke-linejoin="round"/>')
        out[face] = (s, x, y, ztop, beds, frac, swamp)
    return out


def arrowhead(p, q, size=9):
    """A filled arrowhead at q, pointing from p."""
    d = np.array(q, float) - np.array(p, float); d /= max(np.hypot(*d), 1e-6)
    n = np.array([-d[1], d[0]])
    a = q - d * size + n * size * 0.45; b = q - d * size - n * size * 0.45
    return f'M{f1(q[0])} {f1(q[1])}L{f1(a[0])} {f1(a[1])}L{f1(b[0])} {f1(b[1])}Z'


def groundwater(doc, H, F_, rng):
    """The pump of the title, in section on the west face: rain on the forest
    sinks into the lava, runs downslope within the porous flows, under the
    plain, and comes up as springs where the swamp meets the face."""
    s, x, y, ztop, beds, frac, swamp = F_['west']
    fl = doc.layer('Groundwater')
    col = P['flow']
    i_sw = int(np.argmax(swamp_field(x, y)))                      # the swamp's centre on the face
    forest = (ztop > band(FARM_TOP, 0.0) + 50) & (ztop < band(FOREST_TOP, 0.0))
    heads = []
    for f_mid, start_f, w in [(0.71, 0.92, 5.0), (0.52, 0.80, 4.4), (0.35, 0.70, 3.8)]:   # one line per aquifer — adjust here
        # start under the forest, follow the aquifer toward the reader, rise at the swamp
        i0 = int(np.nonzero(forest)[0][int(len(np.nonzero(forest)[0]) * start_f) - 1])
        idx = np.arange(i0, i_sw - 1, -1)
        z = frac(f_mid)[idx]
        z = np.minimum(z, ztop[idx] - 60)
        rise = np.clip((idx - i_sw) / max(i0 - i_sw, 1), 0, 1)
        lift = np.clip(1 - (idx - i_sw) / 45.0, 0, 1) ** 2          # the last stretch: up to the spring
        z = z * (1 - lift) + (ztop[idx] - 4) * lift
        # infiltration: from the forest floor down into the aquifer
        zi = np.linspace(ztop[i0] - 10, z[0], 20)
        down = np.stack(V.project(x[[i0] * 20], y[[i0] * 20], zi), 1)
        path = np.stack(V.project(x[idx], y[idx], z), 1)
        pts = np.concatenate([down, path])
        fl.append(f'<path d="{K.d_smooth(pts, False, 2.0)}" fill="none" stroke="{col}" stroke-width="{w}" '
                  f'stroke-linecap="round" stroke-linejoin="round"/>')
        heads.append(arrowhead(pts[-6], pts[-1], 9 + w * 2.0))
        mid = len(path) // 2                                          # an arrow midway, so the direction reads
        heads.append(arrowhead(path[mid - 4], path[mid], 8 + w * 2.0))
    fl.append(f'<path d="{"".join(heads)}" fill="{col}"/>')
    # the spring: rings where the water reaches the swamp on the face
    sx, sy = V.project(x[i_sw], y[i_sw], ztop[i_sw])
    fl.append(f'<path d="M{f1(sx - 10)} {f1(sy - 2)}q10 -9 20 0M{f1(sx - 17)} {f1(sy + 1)}q17 -15 34 0" fill="none" '
              f'stroke="{col}" stroke-width="2.4" stroke-linecap="round"/>')


def cloud_belt(doc, H, G, rng):
    """Cloud caught on the forest, banked up on the wet, east side (left) where
    the rain arrives and thinning out over the dry west. Returns the cloud
    centres, screen px."""
    lay = doc.layer('Clouds')
    puffs, rain, centres = [], [], []
    # more clouds, and bigger, toward the left — adjust angles (degrees from east) here
    rings = [(a, CLOUD_AT) for a in (-176, -166, -156, -146, -136, -124, -110, -92, -66, -34)] + \
            [(a, CLOUD_AT + 600) for a in (-170, -150)]
    for deg, level in rings:
        a = np.radians(deg)
        x = y = None
        for rr in np.linspace(0.05, 0.7, 260):                     # walk out until the ground drops to the cloud
            xx, yy = KIBO[0] + rr * np.cos(a) / 0.85, KIBO[1] + rr * np.sin(a) / 1.1
            if not (0.005 < xx < 0.99 and 0.01 < yy < 0.99):
                break
            x, y = xx, yy
            if V.sample(H, xx, yy) < level:
                break
        if x is None:
            continue
        w_ = float(wet(x))
        z = V.sample(H, x, y)
        sx, sy = V.project(x, y, z + 650 + rng.uniform(-120, 200))
        w = (40 + 42 * w_) * rng.uniform(0.9, 1.15)                 # puff size, px — adjust here
        centres.append((sx, sy, w))
        for dx, dy, k in [(-0.55, 0.12, 0.55), (0, -0.05, 0.75), (0.5, 0.1, 0.6), (0.2, 0.25, 0.5), (-0.25, 0.25, 0.5)]:
            rx = w * k * 0.75
            puffs.append(f'<ellipse cx="{f1(sx + dx * w)}" cy="{f1(sy + dy * w)}" rx="{f1(rx)}" ry="{f1(rx * 0.62)}"/>')
        for j in range(int(round(1 + 3 * w_))):                      # rain falls mostly on the wet side
            qx = sx + rng.uniform(-0.55, 0.55) * w; qy = sy + 0.38 * w + rng.uniform(0, 8)
            ln = rng.uniform(12, 22)
            rain.append(f'M{f1(qx)} {f1(qy)}l{f1(-ln * 0.25)} {f1(ln)}')
    lay.append(f'<path d="{"".join(rain)}" fill="none" stroke="{P["flow"]}" stroke-width="1.2" stroke-opacity="0.6" '
               f'stroke-linecap="round"/>')
    lay.append(f'<g fill="{P["cloud"]}" fill-opacity="0.66">{"".join(puffs)}</g>')
    return centres


def rain_arrows(doc, G, clouds):
    """Moist air from the Indian Ocean, arriving from the east (left): soft
    streams of air that run in low over the plain and rise up the wet flank
    into the cloud bank, swelling and darkening as they go, the way the
    figure's clouds and water are drawn rather than as diagram arrows.
    Returns a point above the top stream, for the label."""
    lay = doc.layer('Water-cycle')
    corner = V.project(0.0, 1.0, 0.0)[1] - 30 * 0 + 0.0                # (unused) kept for reference
    cols = np.nonzero(G.mask.any(0))[0]
    x_left = cols.min() if len(cols) else 0                            # the block's left edge on screen
    edge_y = np.argmax(G.mask[:, x_left]) if len(cols) else V.H_PX       # top of the block at that edge
    left = sorted([c for c in clouds if c[0] < V.W * 0.45 and c[1] + c[2] * 0.12 < edge_y - 8],
                  key=lambda c: c[0])
    if not left:
        return None
    # three streams into the windward side of the cloud bank, at three heights
    lead = left[0]
    targets = []
    for off in (-0.55, -0.05, 0.45):
        y = lead[1] + off * lead[2]
        near = [c for c in clouds if abs(c[1] - y) < c[2] * 0.45] or [lead]
        c = min(near, key=lambda c: c[0])
        targets.append((c[0], y, c[2]))
    if not targets:
        return None
    x_end = max(t[0] for t in targets)
    doc.defs.append(f'<linearGradient id="moist" gradientUnits="userSpaceOnUse" x1="10" y1="0" x2="{f1(x_end)}" y2="0">'
                    f'<stop offset="0" stop-color="{P["flow"]}" stop-opacity="0"/>'
                    f'<stop offset="0.45" stop-color="{P["flow"]}" stop-opacity="0.45"/>'
                    f'<stop offset="1" stop-color="{P["flow"]}" stop-opacity="0.9"/></linearGradient>')
    top = None
    for k, (tx, ty, tw) in enumerate(sorted(targets, key=lambda t: t[1])):
        end = np.array([tx - tw * 0.45, ty])                          # into the cloud's windward side
        p0 = np.array([14.0, end[1] + 120 + 30 * k])                   # low from the east, then rising — adjust here
        c1 = np.array([x_left * 0.55, p0[1] - 10]); c2 = np.array([x_left - 30, end[1] + 6])
        t = np.linspace(0, 1, 60)[:, None]
        pts = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * c1 + 3 * (1 - t) * t ** 2 * c2 + t ** 3 * end
        tang = np.gradient(pts, axis=0); tang /= np.hypot(tang[:, 0], tang[:, 1])[:, None]
        nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
        half = (1.0 + 8.0 * t[:, 0] ** 0.8)[:, None]                  # the stream swells as it rises — adjust width here
        body = pts[:-6]
        ribbon = np.concatenate([body + nrm[:-6] * half[:-6], (body - nrm[:-6] * half[:-6])[::-1]])
        lay.append(f'<path d="{K.d_smooth(ribbon, True, 1.0)}" fill="url(#moist)"/>')
        # a soft open head, like the clouds' own curves rather than a hard triangle
        a, b = pts[-7], pts[-1]
        dvec = (b - a) / np.hypot(*(b - a)); n_ = np.array([-dvec[1], dvec[0]])
        hw = half[-7, 0] * 2.1
        tip = b + dvec * 6
        l_ = a - dvec * 4 + n_ * hw; r_ = a - dvec * 4 - n_ * hw
        lay.append(f'<path d="M{f1(l_[0])} {f1(l_[1])}Q{f1(a[0] + dvec[0] * 6)} {f1(a[1] + dvec[1] * 6)} {f1(tip[0])} {f1(tip[1])}'
                   f'Q{f1(a[0] + dvec[0] * 6)} {f1(a[1] + dvec[1] * 6)} {f1(r_[0])} {f1(r_[1])}Q{f1(a[0] + dvec[0] * 3)} '
                   f'{f1(a[1] + dvec[1] * 3)} {f1(l_[0])} {f1(l_[1])}Z" fill="{P["flow"]}" fill-opacity="0.9"/>')
        if top is None:                                               # the label rides above the top stream
            top = (24.0, float(np.interp(60, pts[:, 0], pts[:, 1])) - 22)
    return top


# --- life on the plain: Noun Project marks --------------------------------------
PERSON = 46.5        # height of a standing person on this figure, px (exaggerated, as on the clips) — adjust here
ICON_HALO = 0.35     # px of halo around each icon — adjust outline weight here
BOXES = []           # screen boxes of everything placed so far: icons, then labels


def _hits(box, pad=4):
    return any(box[0] - pad < o[2] and o[0] < box[2] + pad and box[1] - pad < o[3] and o[1] < box[3] + pad
               for o in BOXES)


def box_of(role, H, x, y, scale=1.0, pick=0):
    sx, sy = at(H, x, y)
    w, h = MK.size(role, PERSON, pick=pick, exag=1.0)
    w, h = w * scale, h * scale
    return (sx - w / 2, sy - h, sx + w / 2, sy)


def put(doc, role, H, x, y, flip=False, scale=1.0, pick=None, layer='People-animals', halo=None, solid=True):
    """A Noun Project mark standing on (x, y), drawn as a plain silhouette with
    a thin halo, and its box remembered so nothing else lands on it."""
    # step aside, a little at a time, until it stands clear of everything placed
    for dx, dy in [(0, 0), (0.012, 0), (-0.012, 0), (0, -0.01), (0.024, 0), (-0.024, 0), (0.012, -0.012),
                   (-0.012, -0.012), (0.036, 0), (-0.036, 0), (0, -0.022), (0.024, -0.02), (-0.024, -0.02)]:
        if not _hits(box_of(role, H, x + dx, y + dy, scale, pick or 0), pad=2):
            x, y = x + dx, y + dy
            break
    sx, sy = at(H, x, y)
    m = MK.mark(role, sx, sy, P, PERSON, flip=flip, scale=scale, pick=pick, exag=1.0,
                halo=ICON_HALO if halo is None else halo, solid=solid)
    if m:
        doc.layer(layer).append(m)
        BOXES.append(box_of(role, H, x, y, scale, pick or 0))
    return sx, sy


def ring(H, cx, cy, r, n=72, lift=1.0):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x, y = cx + r * np.cos(t), cy + r * np.sin(t)
    return np.stack(V.project(x, y, V.sample(H, x, y) + lift), 1)


def boma(doc, H, cx, cy, r, rng):
    """A Maasai boma: a ring of thorn fence around low houses, with the
    cattle kraal at its centre."""
    lay = doc.layer('Infrastructure')
    outer = ring(H, cx, cy, r); inner = ring(H, cx, cy, r * 0.42)
    lay.append(f'<path d="{K.d_smooth(outer, True, 1.5)}" fill="{P["bomaGround"]}" fill-opacity="0.85"/>')
    for pts, w in ((outer, 4.2), (inner, 3.0)):                       # fence weight — adjust here
        d = K.d_smooth(pts, True, 1.5)
        lay.append(f'<path d="{d}" fill="none" stroke="{P["fence"]}" stroke-width="{w}" stroke-linejoin="round"/>'
                   f'<path d="{d}" fill="none" stroke="{P["shade"]}" stroke-width="{w * 0.5}" stroke-opacity="0.35" '
                   f'stroke-dasharray="1.2 2.6" stroke-linecap="round"/>')
    BOXES.append((outer[:, 0].min(), outer[:, 1].min() - 12, outer[:, 0].max(), outer[:, 1].max()))
    houses = []
    for t in np.linspace(0, 2 * np.pi, 8, endpoint=False) + rng.uniform(0, 0.4):
        houses.append((cx + r * 0.72 * np.cos(t), cy + r * 0.72 * np.sin(t)))
    for x, y in sorted(houses, key=lambda p: -p[1]):                  # far ones first
        sx, sy = at(H, x, y)
        m = MK.mark('manyatta', sx, sy, P, PERSON, scale=0.55, exag=1.0, halo=ICON_HALO, solid=True, shadow=False)
        if m:
            lay.append(m)


def airstrip(doc, H):
    """A murram airstrip for the lodge, with its centre line."""
    cx, cy, L, W, rot = AIRSTRIP
    a = np.radians(rot); u = np.array([np.cos(a), np.sin(a)]); v = np.array([-u[1], u[0]])
    c = np.array([cx, cy])
    def poly(l, w):
        q = np.array([c - u * l / 2 - v * w / 2, c + u * l / 2 - v * w / 2, c + u * l / 2 + v * w / 2, c - u * l / 2 + v * w / 2])
        return np.stack(V.project(q[:, 0], q[:, 1], V.sample(H, q[:, 0], q[:, 1]) + 1), 1)
    lay = doc.layer('Infrastructure')
    p = poly(L, W)
    lay.append(f'<path d="{K.d_poly(p, True, 0.5)}" fill="{P["strip"]}" stroke="{P["shade"]}" stroke-width="0.5" stroke-opacity="0.4"/>')
    e = [c - u * L * 0.45, c + u * L * 0.45]
    e = np.stack(V.project(np.array([e[0][0], e[1][0]]), np.array([e[0][1], e[1][1]]), V.sample(H, cx, cy) + 2), 1)
    lay.append(f'<path d="M{f1(e[0][0])} {f1(e[0][1])}L{f1(e[1][0])} {f1(e[1][1])}" stroke="{P["paper"]}" '
               f'stroke-width="1.1" stroke-dasharray="6 5"/>')
    BOXES.append((p[:, 0].min(), p[:, 1].min() - 8, p[:, 0].max(), p[:, 1].max()))
    return c, u


def life(doc, H, C, G, rng):
    """Built things first, then the animals, and the acacias last, so no tree
    stands on an animal and nothing stands on a boma or the airstrip."""
    groups = {}
    for cx, cy, r in BOMAS:
        boma(doc, H, cx, cy, r, rng)
    c, u = airstrip(doc, H)
    put(doc, 'plane', H, *(c - u * 0.06), flip=False, scale=0.75)
    for x, y in LODGE:
        put(doc, 'hut', H, x, y, scale=0.9)
    sw = SWAMPS
    # in and around the swamps: hippos in the first, egrets in the next, elephants by the third
    for x, y in [(sw[0][0] + 0.005, sw[0][1] - 0.002), (sw[0][0] + 0.045, sw[0][1] + 0.004)]:
        put(doc, 'hippo', H, x, y, flip=x > 0.07)
    for x, y in [(sw[1][0] - 0.02, sw[1][1] + 0.004), (sw[1][0] + 0.022, sw[1][1] - 0.006), (sw[3][0] + 0.012, sw[3][1] - 0.004)]:
        put(doc, 'egret', H, x, y, flip=x > 0.3, scale=1.3)
    for i, x in enumerate((sw[2][0] - 0.05, sw[2][0] + 0.02, sw[2][0] + 0.09)):
        put(doc, 'elephant', H, x, sw[2][1] + 0.042 - 0.004 * i, flip=True, scale=1.0 - 0.15 * (i == 2))
    # wildlife on the open plain
    for x, y in [(0.44, 0.30), (0.49, 0.285), (0.465, 0.345)]:
        put(doc, 'zebra', H, x, y, flip=x > 0.6, solid=False)       # the stripes are the zebra: kept
    for x, y in [(0.60, 0.29), (0.655, 0.275), (0.625, 0.335)]:
        put(doc, 'wildebeest', H, x, y, flip=True)
    # a herder walking cattle from the boma to the last swamp
    for x, y, k in [(0.745, 0.18, 0), (0.795, 0.165, 1), (0.765, 0.21, 0)]:
        put(doc, 'cattle', H, x, y, flip=True, pick=k)
    put(doc, 'walker', H, 0.83, 0.17, flip=True, pick=0)
    # engineering: a borehole pump among the fields at the foot of the wet side
    ys = np.linspace(0.30, 0.70, 200)
    fy = [y for y in ys if V.nearest(C, 0.035, y) == FARM]
    px, py = 0.035, (fy[len(fy) // 2] if fy else 0.52)
    put(doc, 'pump', H, px, py, scale=2.0)
    # acacias: clumps of woodland and a few loners, on open savanna clear of everything above
    def ok(x, y):
        return (0.02 < x < 0.98 and 0.04 < y < 0.45 and V.nearest(C, x, y) == SAV
                and swamp_field(x, y, pad=0.02) == 0)
    centres = []
    while len(centres) < 7:                                          # clump count — adjust here
        x, y = rng.uniform(0.05, 0.95), rng.uniform(0.06, 0.42)
        if ok(x, y) and all(np.hypot(x - a, y - b) > 0.12 for a, b in centres):
            centres.append((x, y))
    cand = [(a + rng.normal(0, 0.020), b + rng.normal(0, 0.014)) for a, b in centres for _ in range(10)]
    cand += [(rng.uniform(0.03, 0.97), rng.uniform(0.05, 0.43)) for _ in range(10)]
    pts, mine = [], []
    for x, y in cand:
        if not ok(x, y):
            continue
        k = rng.uniform(0.40, 0.55) / 1.5                    # acacia size (kept as before the icons grew) — adjust here
        bx = box_of('acacia', H, x, y, k)
        trunk = ((bx[0] + bx[2]) / 2 - 4, bx[3] - 6, (bx[0] + bx[2]) / 2 + 4, bx[3])
        if _hits(bx, pad=3) or any(abs(trunk[0] - t[0]) < 9 and abs(trunk[3] - t[3]) < 5 for t in mine):
            continue                                         # trees in a clump may overlap, not stand on one another
        pts.append((x, y, k)); mine.append(trunk)
    BOXES.extend(box_of('acacia', H, x, y, k) for x, y, k in pts)
    for x, y, k in sorted(pts, key=lambda p: -p[1]):
        sx, sy = at(H, x, y)
        m = MK.mark('acacia', sx, sy, P, PERSON, flip=rng.random() < 0.5, scale=k, exag=1.0, halo=False, solid=True)
        if m:
            doc.layer('Trees-savanna').append(m)
    return (px, py), groups


def borehole(doc, H, F_, pump):
    """The pump's borehole, shown in section on the west face, drawing from the
    upper aquifer."""
    s, x, y, ztop, beds, frac, swamp = F_['west']
    i = int(np.argmin(np.abs(y - pump[1])))
    z0, z1 = ztop[i], frac(0.58)[i]
    a = V.project(0.0, y[i], z0); b = V.project(0.0, y[i], z1)
    lay = doc.layer('Groundwater')
    lay.append(f'<path d="M{f1(a[0])} {f1(a[1])}L{f1(b[0])} {f1(b[1])}" stroke="{P["ink"]}" stroke-width="3.2" stroke-opacity="0.9"/>')
    lay.append(f'<path d="M{f1(a[0])} {f1(a[1])}L{f1(b[0])} {f1(b[1])}" stroke="{P["flow"]}" stroke-width="1.2"/>')
    lay.append(f'<path d="{arrowhead(b, (a[0], a[1] + 24), 9)}" fill="{P["flow"]}"/>')
    return b


# --- the authors' labels ----------------------------------------------------------
LABEL = 23           # label size, px — adjust here


def label(doc, to, text_, prefer=(), reach=(70, 230)):
    """A label in the page's sans, with a hairline leader to what it names.
    It takes the first spot, nearest first in the preferred directions, where
    it covers no icon, no other label and stays on the canvas."""
    w, h = 0.56 * LABEL * len(text_.replace('&amp;', '&')), LABEL
    angles = list(prefer) + [a for a in range(-180, 180, 15) if a not in prefer]
    best = None
    for r in np.arange(reach[0], reach[1] + 1, 15):
        for a in angles:
            cx, cy = to[0] + r * np.cos(np.radians(a)), to[1] - r * np.sin(np.radians(a))
            x0 = cx - w / 2; y0 = cy - h / 2
            bx = (x0, y0, x0 + w, y0 + h)
            if x0 < 12 or y0 < 12 or x0 + w > V.W - 12 or y0 + h > V.H_PX - 12 or _hits(bx, pad=8):
                continue
            best = bx
            break
        if best:
            break
    if best is None:                                     # nowhere clear: above it, as before
        best = (to[0] - w / 2, to[1] - reach[0] - h, to[0] + w / 2, to[1] - reach[0])
    BOXES.append(best)
    x0, y0, x1, y1 = best
    # the leader meets the nearer side of the text block
    ex = min(max(to[0], x0), x1); ey = y1 + 4 if to[1] > y1 else (y0 - 4 if to[1] < y0 else (y0 + y1) / 2)
    if to[1] >= y0 and to[1] <= y1:
        ex = x0 - 6 if to[0] < x0 else x1 + 6
    lay = doc.layer('Labels')
    lay.append(f'<path d="M{f1(to[0])} {f1(to[1])}L{f1(ex)} {f1(ey)}" stroke="{P["labelRule"]}" stroke-width="1"/>'
               f'<circle cx="{f1(to[0])}" cy="{f1(to[1])}" r="2.6" fill="{P["labelRule"]}"/>')
    x, y = x0, y1 - 0.2 * h
    for fill, extra in ((P['paper'], f' stroke="{P["paper"]}" stroke-width="5" stroke-opacity="0.7" stroke-linejoin="round"'),
                        (P['labelInk'], '')):
        lay.append(f'<text x="{f1(x)}" y="{f1(y)}" font-family="{K.SANS}" font-weight="600" font-size="{LABEL}" '
                   f'fill="{fill}"{extra}>{text_}</text>')


def _text(x, y, text_, anchor='start', rotate=None, size=None):
    size = size or LABEL
    tf = f' transform="rotate({f1(rotate)} {f1(x)} {f1(y)})"' if rotate is not None else ''
    out = []
    for fill, extra in ((P['paper'], f' stroke="{P["paper"]}" stroke-width="5" stroke-opacity="0.7" stroke-linejoin="round"'),
                        (P['labelInk'], '')):
        out.append(f'<text x="{f1(x)}" y="{f1(y)}" font-family="{K.SANS}" font-weight="600" font-size="{size}" '
                   f'text-anchor="{anchor}"{tf} fill="{fill}"{extra}>{text_}</text>')
    return ''.join(out)


def plain_label(doc, x, y, text_):
    doc.layer('Labels').append(_text(x, y, text_))


def face_label(doc, w, text_):
    """Set along the west face, inside the block, in the slope of its edge."""
    s, x, y, ztop, beds, frac, swamp = w
    a = np.array(V.project(0.0, 1.0, 0.0)); b = np.array(V.project(0.0, 0.0, 0.0))   # back to front, so it reads downhill
    ang = np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0]))
    i = int(len(s) * 0.56)                                        # how far back along the face — adjust here
    z = frac(0.05)[i] - 80                                        # below the deepest flow line
    q = V.project(0.0, y[i], z)
    doc.layer('Labels').append(_text(q[0], q[1], text_, anchor='middle', rotate=ang))


def figure(out):
    rng = np.random.default_rng(23)
    X, Y, H, S = build()
    C = classify(X, Y, H, S)
    V.W, V.H_PX = CANVAS
    V.SCALE = 1330.0
    V.ZK = VE * V.SCALE / SPAN_M
    V.ZBASE = FLOOR
    V.fit(H, margin=MARGIN)
    G = V.GBuffer(H, V.W, V.H_PX)
    doc = K.Doc(V.W, V.H_PX, P['sky1'])
    for nm in ['Sky', 'Ground', 'Cover', 'Fields', 'Shade', 'Contours', 'Swamp', 'Skyline', 'Infrastructure',
               'Trees', 'Faces', 'Face-symbols', 'Groundwater', 'Trees-savanna', 'People-animals', 'Clouds', 'Water-cycle', 'Labels']:
        doc.layer(nm)
    ground(doc, H, C, G)
    swamp_detail(doc, H, C, G, rng)
    fields(doc, H, C, G, rng)
    trees(doc, H, C, G, rng)
    F_ = faces(doc, H, rng)
    groundwater(doc, H, F_, rng)
    BOXES.clear()
    pump, groups = life(doc, H, C, G, rng)
    bh = borehole(doc, H, F_, pump)
    clouds = cloud_belt(doc, H, G, rng)
    rain = rain_arrows(doc, G, clouds)
    if TEXT:
        # only two labels: what the picture cannot say by itself
        if rain:
            plain_label(doc, rain[0], rain[1], 'Rainfall')
        w = F_['west']
        face_label(doc, w, 'Hydrogeology')
    open(out, 'w').write(doc.svg())
    return doc


if __name__ == '__main__':
    theme = 'light' if '--light' in sys.argv else 'dark'
    if theme == 'light':
        R.use_light()
    P.update(EXTRA[theme])
    figure(sys.argv[1])
    print('wrote', sys.argv[1])
