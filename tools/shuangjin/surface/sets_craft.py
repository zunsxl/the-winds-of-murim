"""Paper, cloth, cordage, metal, glaze, lacquer and trade goods."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.sets_ground import stones
from tools.shuangjin.surface.sets_mineral import map_cracks, pits
from tools.shuangjin.surface.tex import Tile, mix, norm01, rgb, sat, save, ss


# -- paper ------------------------------------------------------------------------------------------------------
def fibres(t: Tile, count, length, width):
    """Long curled mulberry fibres. Returns summed density."""
    out = np.zeros((t.px, t.px), np.float32)
    for _ in range(count):
        n = 26
        ln = t.rng.uniform(*length)
        a = np.cumsum(t.rng.normal(0, .16, n)) + t.rng.uniform(0, 6.28)
        pu, pv = t.rng.random() * t.size[0] + np.cumsum(np.cos(a)) * ln / n, t.rng.random() * t.size[1] + np.cumsum(np.sin(a)) * ln / n
        k = max(2, int(ln / n / t.dx) + 1)
        f = np.linspace(0, 1, k, endpoint=False)
        for i in range(n - 1):
            u, v = pu[i] + (pu[i + 1] - pu[i]) * f, pv[i] + (pv[i + 1] - pv[i]) * f
            np.add.at(out, ((v / t.dy).astype(int) % t.px, (u / t.dx).astype(int) % t.px), .5)
    w = t.rng.uniform(*width)
    return sat(t.blur(out, w) * (1 + 7 * (w / t.dx) ** 2) * .55)


def paper(name, size, base, aged, dye=None, sheets=0, ribs=0.0, tears=0, px=1024):
    t = Tile(name, px, size)
    fib = fibres(t, int(1500 * size[0] * size[1] / .64), (.02, .09), (.0004, .0006))
    pulp = t.noise(.012, .0015, .9)
    calm = name == "Paper_Window"
    age = ss(-.6, 1.9, t.noise(.30, .012, 1.1)) if not calm else sat(.35 + .12 * t.noise(.40, .10, 1.8))
    cockle = t.noise(.10, .02, 1.6)
    h = .0010 * cockle + .00010 * fib + .00004 * pulp
    thick = .55 + .06 * pulp - (.12 if calm else .22) * fib - (.05 if calm else .16) * age
    c = mix(base, aged, sat(.15 + .65 * age + .04 * pulp))
    c = c * (1 - .16 * fib[..., None])
    if dye is not None:
        fade = sat(.30 + .20 * t.noise(.25, .02, 1.1) - .25 * fib)
        c = mix(dye[0], dye[1], fade)
    rib = np.zeros_like(h)
    if sheets:                                                   # sheets pasted with a 14 mm lap
        for ax, sz in ((t.u, t.size[0]), (t.v, t.size[1])):
            w = sz / sheets
            d = np.abs((ax + .003 * t.noise(.2, .03) + w * .31) % w - w / 2)
            lap = ss(.0085, .0070, d)
            c = c * (1 - .07 * lap[..., None])
            thick = thick - .10 * lap
            h += .00022 * lap
    if ribs:                                                     # split-bamboo hoops under the skin
        n = round(t.size[1] / ribs)
        d = np.abs((t.v + .0006 * t.noise(.1, .02)) % (t.size[1] / n) - t.size[1] / n / 2)
        rib = np.exp(-(d / .0016) ** 2)
        sag = np.cos((t.v % (t.size[1] / n)) / (t.size[1] / n) * 2 * np.pi)
        h += .0011 * rib - .0010 * sag
        m = round(t.size[0] / .16)
        d2 = np.abs((t.u + .002 * np.sin(t.v * 30)) % (t.size[0] / m) - t.size[0] / m / 2)
        seam = np.exp(-(d2 / .0022) ** 2)
        rib = np.maximum(rib, .55 * seam)
        thick = thick * (1 - .62 * rib)
        c = c * (1 - .34 * rib[..., None])
    stain = np.exp(-((t.noise(.35, .02, 1.2) - 1.1) / .10) ** 2) * (0 if name == "Paper_Plain" else .35 if calm else 1)
    c = mix(c, c * rgb(.62, .50, .36), .45 * stain)
    thick = thick - .12 * stain
    alpha = None
    if tears:
        cut = np.zeros_like(h)
        for _ in range(tears):
            cu, cv, r = *(t.rng.random(2) * t.size), t.rng.uniform(.008, .026)
            ix, x, y = t.window(cu, cv, r * 1.7, r * 1.7)
            a = np.arctan2(y, x)
            p = t.rng.uniform(0, 6.28, 4)
            rad = r * (.62 + .22 * np.sin(2 * a + p[0]) + .16 * np.sin(5 * a + p[1]) + .10 * np.sin(11 * a + p[2]))
            cut[ix] = np.maximum(cut[ix], sat((rad - np.hypot(x, y)) / t.dx + .5))
        edge = sat(t.blur(cut, .0022) * 2) * (1 - cut)
        c = mix(c, c * .62, edge)
        h += .0011 * edge
        alpha = 1 - cut
    alpha = np.ones_like(h) if alpha is None else alpha
    save(t, c, h, sat(.78 - .20 * age * (dye is None) + .05 * fib), alpha=alpha, metal=sat(thick), ao=np.ones_like(h))


def paper_window():
    paper("Paper_Window", (.8, .8), rgb(.52, .455, .335), rgb(.42, .340, .220), sheets=2, tears=5)


def paper_lantern():
    paper("Paper_Lantern", (.32, .32), rgb(.50, .385, .225), rgb(.36, .235, .110), ribs=.032)


def paper_lantern_red():
    paper("Paper_Lantern_Red", (.32, .32), rgb(.4, .1, .05), rgb(.3, .06, .03), (rgb(.31, .028, .016), rgb(.39, .070, .034)), ribs=.032)


def paper_plain():
    paper("Paper_Plain", (.5, .5), rgb(.56, .505, .40), rgb(.43, .345, .225), px=1024)


# -- cloth ------------------------------------------------------------------------------------------------------
def weave(t: Tile, n, slub=.25, gap=.16):
    """Plain weave of n x n threads with uneven spinning. Returns height 0..1, thread shade, open gaps."""
    x = t.u / t.size[0] * n + .22 * t.noise(.05, .008, 1.2)
    y = t.v / t.size[1] * n + .22 * t.noise(.05, .008, 1.2)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix - .5, y - iy - .5
    wx = 1 + slub * (t.rng.standard_normal(n)[ix % n] * .6 + t.noise(.02, .004, .7, stretch=14))
    wy = 1 + slub * (t.rng.standard_normal(n)[iy % n] * .6 + t.noise(.02, .004, .7, stretch=.07))
    over = (ix + iy) % 2 == 0
    a = np.sqrt(np.maximum(1 - (fx / (.5 * np.clip(wx, .6, 1.3))) ** 2, 0)) * (.55 + .45 * np.where(over, np.cos(np.pi * fy), -.3))
    b = np.sqrt(np.maximum(1 - (fy / (.5 * np.clip(wy, .6, 1.3))) ** 2, 0)) * (.55 + .45 * np.where(~over, np.cos(np.pi * fx), -.3))
    hi = np.maximum(a, b).astype(np.float32)
    ra, rb = t.rng.random(n), t.rng.random(n)
    shade = np.where(a > b, ra[ix % n], rb[iy % n]).astype(np.float32)
    return hi, shade, ss(gap + .1, gap, hi), a > b


def cloth(name, size, n, c0, c1, fade=.35, mend=0, dirt=.25, tail=None):
    t = Tile(name, 1024, size)
    hi, shade, gap, warpish = weave(t, n)
    pitch = size[0] / n
    fuzz = t.noise(.0035, .0012, .3)
    worn = sat(.5 + .22 * t.noise(.12, .012, .9) + .12 * t.noise(.02, .004, .6))
    c = mix(c0, c1, sat(.18 + .40 * shade + fade * (worn - .3) + .06 * fuzz))
    c = c * (.62 + .45 * hi[..., None])
    c = mix(c, c * rgb(.60, .52, .42), dirt * ss(.2, 1.7, t.noise(.16, .010, .9)))
    crease = .35 * ss(.09, .0, t.ridged(.09, .02, 1.7)) * ss(0, 2, t.noise(.1, .03, 1.2))
    c = c * (1 + .10 * crease[..., None])
    h = pitch * .28 * hi + .0014 * t.noise(.16, .03, 1.7) + .0008 * crease + pitch * .03 * fuzz
    for _ in range(mend):                                        # darned patch with running stitch
        cu, cv = t.rng.random(2) * t.size
        a, wa, wb = t.rng.normal(0, .12), t.rng.uniform(.035, .06), t.rng.uniform(.03, .055)
        ix, x, y = t.window(cu, cv, .09, .09)
        s, q = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        d = np.maximum(np.abs(s) - wa, np.abs(q) - wb)
        inside = sat(.5 - d / t.dx)
        run = np.where(np.abs(s) - wa > np.abs(q) - wb, q, s)
        st = (np.abs(d + .0045) < .0010) * (np.mod(run, .008) < .0048)
        tone = t.rng.uniform(.72, 1.35)
        c[ix] = mix(c[ix], c[ix] * tone, inside)
        c[ix] = mix(c[ix], rgb(.34, .30, .22), .8 * st)
        h[ix] += .0005 * inside + .0006 * st
    save(t, c, h, sat(.86 + .05 * fuzz * .5 - .04 * worn), ao=sat(.55 + .5 * hi) * (1 - .5 * gap))


def cloth_flax():
    cloth("Cloth_Flax", (.36, .36), 168, rgb(.27, .225, .155), rgb(.43, .375, .275))


def cloth_indigo():
    cloth("Cloth_Indigo", (.36, .36), 180, rgb(.013, .019, .042), rgb(.040, .057, .102), fade=.45, dirt=.15)


def cloth_ochre():
    cloth("Cloth_Ochre", (.36, .36), 168, rgb(.22, .120, .044), rgb(.36, .220, .094))


def cloth_sail():
    cloth("Cloth_Sail", (.60, .60), 200, rgb(.165, .128, .084), rgb(.300, .245, .170), fade=.4, dirt=.5)


def rope():
    t = Tile("Rope", 1024, (.10, .20))
    n, k = 3, 4
    x = t.u / t.size[0] * n + t.v / t.size[1] * k + .05 * t.noise(.05, .01, 1.2)
    i = np.floor(x)
    f = (x - i - .5) * 2
    dome = np.sqrt(np.maximum(1 - (f * .96) ** 2, 0))
    y = x * 7 - t.v / t.size[1] * 34                               # yarns laid against the strand
    g = (y - np.floor(y) - .5) * 2
    yarn = np.sqrt(np.maximum(1 - (g * .9) ** 2, 0))
    fib = t.noise(.0018, .0006, .5, stretch=5, angle=-.5)
    h = .0060 * dome + .0011 * yarn * dome + .00025 * fib
    c = mix(rgb(.120, .082, .046), rgb(.295, .220, .130), sat(.15 + .5 * dome * yarn + .10 * fib + .2 * (np.floor(y) % 3) / 3))
    hair = fibres(t, 160, (.008, .03), (.0002, .0003))
    c = mix(c, rgb(.36, .29, .19), .5 * hair)
    c = c * (1 - .3 * ss(.2, 1.6, t.noise(.06, .006, .9))[..., None])
    save(t, c, h, np.full_like(h, .92), ao=sat(.35 + .7 * dome) * (.7 + .3 * yarn), nstrength=.8)


def wicker():
    t = Tile("Wicker", 1024, (.32, .32))
    n, m = 16, 20                                                 # stakes across, weavers up
    x, y = t.u / t.size[0] * n, t.v / t.size[1] * m
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix - .5, y - iy - .5
    over = (ix // 1 + iy) % 2 == 0
    wide = .44 + .03 * t.rng.standard_normal(m)[iy % m]
    skew = .05 * np.sin(x * 2 * np.pi / 4 + t.rng.random(m)[iy % m] * 6)
    weft_in = ss(wide, wide - .06, np.abs(fy + skew))
    weft = weft_in * (.55 + .45 * np.where(over, np.cos(np.pi * fx), -np.cos(np.pi * fx))) * (1 - .35 * (fy / .5) ** 2)
    stake = ss(.30, .24, np.abs(fx)) * (.5 - .32 * np.where(over, np.cos(np.pi * fy), -np.cos(np.pi * fy))) * (1 - .6 * (fx / .3) ** 2)
    top = weft > stake
    hi = np.maximum(weft, stake)
    gu, gv = t.noise(.004, .0009, .3, stretch=.04), t.noise(.004, .0009, .3, stretch=30)
    g = np.where(top, gu, gv)
    tone = np.where(top, t.rng.random(m)[iy % m], t.rng.random(n)[ix % n] * .5)
    c = mix(rgb(.135, .080, .036), rgb(.300, .205, .100), sat(.15 + .65 * tone + .10 * g))
    c = c * (.45 + .65 * sat(hi * 1.3)[..., None])
    c = mix(c, rgb(.012, .009, .006), ss(.10, .02, hi))
    c = c * (1 - .28 * ss(.1, 1.6, t.noise(.14, .008, .9))[..., None])
    h = .0046 * hi + .00010 * g
    save(t, c, h, sat(.66 + .05 * g * .5 + .2 * ss(.1, .02, hi)), ao=sat(.25 + .85 * hi))


def straw():
    """Rush matting: long rushes lie side by side along V, tied by a pair of warp threads every 8 cm.

    Loose sheaves, hats and capes use this slot too. A stalk cut from it keeps its fibres along its length, and a tie falls
    where a straw has its node. A cross weave would chop every stalk into dashes."""
    t = Tile("Straw", 1024, (.80, .80))
    n, ties = 128, 10                                             # 6 mm rushes
    x = t.u / t.size[0] * n + .22 * t.noise(.16, .03, 1.4, stretch=3)
    y = t.v / t.size[1] * ties + .03 * t.noise(.10, .02, 1.4)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    side, off = np.abs(x - ix - .5), np.abs(y - iy - .5) * t.size[1] / ties                               # rush widths, metres
    crown = np.sqrt(np.maximum(1 - (side / .49) ** 2.6, 0))
    rush = t.rng.random((n, 4)).astype(np.float32)[ix % n]
    fib = t.noise(.0022, .0008, .4, stretch=30)
    tone = sat(.12 + .62 * rush[..., 0] + .09 * fib + .10 * t.noise(.035, .012, 1.2, stretch=9))
    c = mix(rgb(.225, .165, .080), rgb(.350, .275, .148), tone)
    c = mix(c, rgb(.200, .160, .098), .5 * ss(.86, .90, rush[..., 1])[..., None])                         # a darker stalk here and there
    tie = 1 - ss(.0010, .0034, np.abs(off - .0036))               # two threads, 7 mm apart
    over = ((ix + (y - iy > .5)) % 2 == 0) * tie                  # each passes over one rush and under the next
    under = tie - over
    c = c * (.46 + .58 * crown[..., None]) * (1 - .30 * under[..., None])
    c = mix(c, rgb(.165, .122, .066), .75 * over[..., None])
    c = c * (1 - .06 * ss(0, 1.7, t.noise(.3, .05, 1.4))[..., None])                                      # handled, never blotched
    h = .0019 * crown * (1 - .35 * tie) + .0007 * over + .00008 * fib + .0010 * t.noise(.2, .05, 1.5)
    save(t, c, h, sat(.66 + .10 * (1 - crown) + .04 * rush[..., 2]), ao=sat(.48 + .56 * crown), nstrength=.8)


# -- metal ------------------------------------------------------------------------------------------------------
def iron():
    t = Tile("Iron", 1024, (.50, .50))
    c0 = t.cells(.030, jitter=.9, edge=False)
    ham = (c0["d"] / .030) ** 2
    pit, _ = pits(t, .009, .0021, .45)
    scale = ss(.2, .9, t.noise(.05, .004, .8))
    rust = ss(.3, 2.2, t.noise(.06, .002, .55) + .5 * t.cavity(.0008 * ham - .0009 * pit, .006))
    fine = t.noise(.004, .001, .5)
    h = .0011 * ham - .0008 * pit + .00016 * scale + .0003 * rust * (.5 + fine * .5) + .00004 * fine
    metal = mix(rgb(.105, .102, .100), rgb(.175, .172, .168), sat(.4 + .25 * fine * .5 - .35 * scale))
    ox = mix(rgb(.070, .034, .020), rgb(.125, .062, .032), sat(.5 + .25 * t.noise(.012, .002, .7)))
    c = mix(metal, ox, .85 * rust)
    save(t, c, h, sat(.44 + .10 * scale + .42 * rust + .04 * fine), metal=sat(.92 - 1.0 * rust))


def bronze():
    t = Tile("Bronze", 1024, (.50, .50))
    fine = t.noise(.005, .001, .6)
    pit, _ = pits(t, .012, .0016, .30)
    low = t.noise(.12, .006, .9)
    brown = ss(-1.0, .9, low)
    verd = ss(.5, 2.2, .8 * t.noise(.04, .002, .5, stretch=1.8) + .5 * low + .35 * pit)
    h = .0005 * t.noise(.1, .02, 1.5) - .0006 * pit + .00025 * verd * (1 + fine) + .00003 * fine
    c = mix(rgb(.40, .275, .130), rgb(.130, .078, .040), .85 * brown)
    c = mix(c, mix(rgb(.095, .165, .135), rgb(.170, .235, .190), sat(.5 + .3 * fine)), .80 * verd)
    save(t, c, h, sat(.34 + .16 * brown + .40 * verd + .04 * fine), metal=sat(1 - .30 * brown - 1.0 * verd))


# -- glaze and lacquer -----------------------------------------------------------------------------------------
def ceramic_celadon():
    t = Tile("Ceramic_Celadon", 1024, (.30, .30))
    cr, _ = map_cracks(t, .024, .0004, -2.0, .003)
    cr2, _ = map_cracks(t, .009, .0003, .1, .001)
    throw = t.noise(.03, .006, .8, stretch=.06)
    # One glaze, one colour. It only breathes a little with its thickness and the potter's turning. Wide drift in this tile would
    # wrap round a jar as patches, because the shape is about as big as the tile.
    pool = .5 + .045 * t.noise(.16, .06, 1.8) + .06 * throw
    c = mix(rgb(.185, .272, .212), rgb(.310, .382, .310), sat(pool))
    c = mix(c, rgb(.150, .125, .080), .34 * cr + .16 * cr2)
    pin, _ = pits(t, .014, .0007, .4)
    c = mix(c, rgb(.13, .10, .06), .7 * pin)
    h = .00004 * throw + .00006 * t.noise(.05, .01, 1.5) - .00005 * cr - .0002 * pin
    save(t, c, h, sat(.14 + .05 * cr + .05 * ss(0, 1.5, t.noise(.08, .003, .7)) + .3 * pin))


def ceramic_brown():
    t = Tile("Ceramic_Brown", 1024, (.60, .60))
    throw = t.noise(.030, .006, .7, stretch=.04)
    run = t.noise(.045, .006, .9, stretch=5)
    ash = ss(.2, 1.4, .7 * run + .6 * t.noise(.22, .03, 1.2))
    speck, _ = pits(t, .008, .0014, .35)
    c = mix(rgb(.070, .034, .019), rgb(.145, .075, .036), sat(.45 + .22 * run + .14 * throw))
    c = mix(c, rgb(.215, .170, .085), .55 * ash)
    c = mix(c, rgb(.020, .013, .010), .7 * speck)
    bare = ss(1.4, 1.9, t.noise(.10, .006, .9))
    c = mix(c, rgb(.155, .100, .066), bare)
    h = .00016 * throw + .00012 * run * .5 + .00025 * ash - .0003 * bare
    save(t, c, h, sat(.26 + .12 * ash + .42 * bare + .04 * t.noise(.01, .002, .6)))


def lacquer_cinnabar():
    t = Tile("Lacquer_Cinnabar", 1024, (.80, .80))
    g = t.noise(.010, .0014, .5, stretch=26)
    craze, net = map_cracks(t, .030, .0007, -.1, .004)
    field = t.noise(.07, .008, .8, stretch=2.2) + .45 * net["rnd"][..., 1] + 1.0 * t.noise(.35, .08, 1.5)
    gone = ss(2.0, 2.4, field)
    thin = ss(.2, 2.0, field)
    lac = mix(rgb(.172, .030, .018), rgb(.112, .024, .016), sat(.5 + .22 * t.noise(.15, .006, .8, stretch=2)))
    lac = mix(lac, rgb(.045, .016, .012), .65 * thin)             # black ground showing through rubbed red
    wood = mix(rgb(.050, .032, .021), rgb(.085, .055, .035), sat(.5 + .25 * g))
    c = mix(lac, wood, gone)
    c = mix(c, rgb(.030, .010, .008), .7 * craze * (1 - gone))
    h = .00005 * g * (.3 + gone) + .00026 * (1 - gone) - .0002 * craze + .00012 * t.noise(.03, .008, 1.2)
    save(t, c, h, sat(.36 + .14 * thin + .28 * gone + .12 * craze + .05 * t.noise(.06, .004, .8)))


def ink_black():
    t = Tile("Ink_Black", 512, (.30, .30))
    dry = t.noise(.006, .0012, .4, stretch=12)
    c = mix(rgb(.0085, .0080, .0085), rgb(.030, .028, .028), ss(.4, 2.2, dry + .3 * t.noise(.05, .01, 1)))
    save(t, c, .00005 * dry, sat(.52 + .06 * dry))


def food_mixed():
    """Loose goods in drifts about 12 cm wide: rice, broad beans, red dates, dried greens."""
    t = Tile("Food_Mixed", 1024, (.48, .48))
    kind = t.noise(.13, .02, 1.4)
    other = t.noise(.13, .02, 1.4)
    c = np.zeros((t.px, t.px, 3), np.float32)
    h = np.zeros((t.px, t.px), np.float32)
    r = np.full_like(h, .6)
    sets = ((.0062, rgb(.42, .365, .245), rgb(.32, .245, .130), .45, .003, kind > .35),
            (.0150, rgb(.225, .165, .075), rgb(.110, .070, .032), .50, .007, (kind <= .35) & (other > .2)),
            (.0200, rgb(.120, .022, .012), rgb(.060, .013, .010), .30, .010, (kind <= .35) & (other <= .2) & (kind > -.6)),
            (.0120, rgb(.060, .072, .022), rgb(.105, .100, .040), .75, .004, (kind <= -.6) & (other <= .2)))
    for size, a, b, rough, lift, where in sets:
        d, m, rn = stones(t, size, 2, .6, .02)
        cc = mix(a, b, rn[..., 2]) * (.72 + .5 * rn[..., :1]) * (.35 + .75 * sat(d)[..., None])
        c = np.where(where[..., None], cc, c)
        h = np.where(where, lift * d, h)
        r = np.where(where, rough, r)
    save(t, c, h + .004 * t.noise(.12, .03, 1.4), r.astype(np.float32), ao=t.ao(h, (.002, .006), 1.0), nstrength=.8)


ALL = {f.__name__.title().replace("_", "_"): f for f in (
    paper_window, paper_lantern, paper_lantern_red, paper_plain, cloth_flax, cloth_indigo, cloth_ochre, cloth_sail, rope,
    wicker, straw, iron, bronze, ceramic_celadon, ceramic_brown, lacquer_cinnabar, ink_black, food_mixed)}
