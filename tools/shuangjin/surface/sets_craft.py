"""Paper, cloth, cordage, metal, glaze, lacquer and trade goods."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.sets_ground import stones
from tools.shuangjin.surface.sets_mineral import map_cracks, pits
from tools.shuangjin.surface.tex import Tile, mix, rgb, sat, save, ss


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
    # The window diffuses broad daylight. Oiled paper and stationery keep their denser, more varied pulp.
    if calm:
        thick = .55 + .06 * pulp - .12 * fib - .05 * age
    else:
        thick = .50 + .10 * pulp - .22 * fib - .16 * age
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
            # Thin ragged slits in pasted paper. The opaque screen shades alpha as a tear, so
            # round holes become a repeating pattern of black dots as soon as the room lights up.
            cu, cv = t.rng.random(2) * t.size
            length = t.rng.uniform(.006, .019)
            width = t.rng.uniform(.0012, .0023)
            ix, x, y = t.window(cu, cv, length * 1.25, length * 1.25)
            a = t.rng.uniform(0, 2 * np.pi)
            along = (x * np.cos(a) + y * np.sin(a)) / length
            across = x * np.sin(a) - y * np.cos(a)
            bend = width * (.57 * np.sin(along * 6) + .31 * np.sin(along * 17))
            half = width * sat(1 - np.abs(along)) ** .63
            cut[ix] = np.maximum(cut[ix], sat(.5 + (half - np.abs(across - bend)) / t.dx) * sat(half / t.dx))
        edge = sat(t.blur(cut, .0013) * 1.55) * (1 - cut)
        c = mix(c, c * .76, edge)
        h += .00027 * edge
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
def weave(t: Tile, n, paired=False, twill=False):
    """Slubs follow individual yarns. Broad tension variations move both sets of threads together."""
    x = t.u / t.size[0] * n + .29 * t.noise(.059, .014, 1.15, stretch=1.8)
    y = t.v / t.size[1] * n + .29 * t.noise(.059, .014, 1.15, stretch=1.8, angle=np.pi / 2)
    ix, iy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - ix - .5, y - iy - .5
    # Indigo is a denser twill, sail canvas has doubled ends and picks. Plain cloth alternates every yarn.
    if paired:
        over = (ix // 2 + iy // 2) % 2 == 0
    elif twill:
        over = (ix + iy) % 4 < 2
    else:
        over = (ix + iy) % 2 == 0

    def yarn(f, index, angle):
        bulk = t.rng.standard_normal(n).astype(np.float32)[index % n]
        thick = t.noise(.007, .002, .8, stretch=11, angle=angle)
        radius = np.clip(.493 + .062 * bulk + .055 * thick, .35, .60)
        crown = np.sqrt(sat(1 - (f / radius) ** 2))
        shade = sat(.48 + .175 * bulk + .13 * thick)
        return crown, shade

    warp, warp_tone = yarn(fx, ix, 0)
    weft, weft_tone = yarn(fy, iy, np.pi / 2)
    warp *= np.where(over, .62 + .38 * np.cos(np.pi * fy), .42)
    weft *= np.where(over, .42, .62 + .38 * np.cos(np.pi * fx))
    hi = np.maximum(warp, weft).astype(np.float32)
    shade = np.where(warp > weft, warp_tone, weft_tone)
    return hi, shade, ss(.31, .10, hi)


def cloth(name, size, n, c0, c1, fade=.35, mend=0, dirt=.25, tail=None):
    t = Tile(name, 1024, size)
    hi, shade, gap = weave(t, n, paired=name == "Cloth_Sail", twill=name == "Cloth_Indigo")
    pitch = size[0] / n
    fuzz = t.noise(.0035, .0012, .3)
    # Groups of unevenly drawn yarns and soft compression folds carry the dye beyond the first mips.
    draw = t.noise(.031, .007, .85, stretch=5)
    worn = sat(.50 + .18 * t.noise(.13, .025, 1.1) + .095 * draw)
    crease = ss(.15, .01, t.ridged(.094, .027, 1.4, stretch=2.1, angle=.42)) * ss(-.18, 1.65, draw)
    c = mix(c0, c1, sat(.18 + .37 * shade + fade * (worn - .3) + .052 * fuzz))
    c *= .694 + .322 * hi[..., None] - .125 * gap[..., None]
    c = mix(c, c * rgb(.60, .52, .42), dirt * ss(.2, 1.7, t.noise(.16, .010, .9)))
    c *= 1 + .065 * crease[..., None]
    h = pitch * (.157 * hi + .014 * fuzz) + .0011 * t.noise(.16, .036, 1.7) + .00033 * crease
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
    rough = .89 + .019 * fuzz - .075 * worn + .025 * gap
    save(t, c, h, sat(rough), ao=sat(.70 + .34 * hi) * (1 - .37 * gap))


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
    # Three laid strands. At close range some lines already model this lay in the mesh.
    x = t.u / t.size[0] * 3 + t.v / t.size[1] * 4 + .047 * t.noise(.051, .012, 1.2)
    f = (x - np.floor(x) - .5) * 2
    dome = np.sqrt(1 - (f * .952) ** 2)
    y = x * 7 - t.v / t.size[1] * 34 + .068 * t.noise(.016, .004, .85)
    g = (y - np.floor(y) - .5) * 2
    yarn = np.sqrt(1 - (g * .922) ** 2)
    fibre = t.noise(.002, .0008, .5, stretch=7, angle=-.5)
    polished = sat(.4 + .2 * t.noise(.052, .014, 1.1, stretch=1.5) + .26 * dome)
    hair = fibres(t, 120, (.008, .03), (.0002, .0003))
    h = .0034 * dome + .00046 * yarn * dome + .000069 * fibre + .000038 * hair
    c = mix(rgb(.088, .055, .030), rgb(.301, .219, .128), sat(.18 + .46 * dome * yarn + .10 * fibre + .14 * polished))
    c = mix(c, rgb(.350, .286, .174), .53 * hair)
    c *= 1 - .20 * ss(.2, 1.6, t.noise(.065, .011, .96))[..., None]
    save(t, c, h, sat(.95 - .102 * polished + .025 * fibre), ao=sat(.41 + .65 * dome) * (.71 + .29 * yarn), nstrength=.75)


def wicker():
    """Flattened cane passes over alternate stakes. The wall behind modelled bands uses this tile too."""
    t = Tile("Wicker", 1024, (.32, .32))
    n, m = 16, 20
    x = t.u / t.size[0] * n + .20 * t.noise(.132, .052, 1.3, stretch=2)
    y = t.v / t.size[1] * m + .15 * t.noise(.138, .052, 1.3, stretch=2, angle=np.pi / 2)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix - .5, y - iy - .5
    over = (ix + iy) % 2 == 0
    # The widths and earth tones follow each strip around the weave.
    wide = .433 + .025 * t.rng.standard_normal(m)[iy % m]
    narrow = .331 + .026 * t.rng.standard_normal(n)[ix % n]
    weft = ss(wide, wide - .12, np.abs(fy)) * (.55 + .36 * np.where(over, 1, -1) * np.cos(np.pi * fx))
    stake = ss(narrow, narrow - .105, np.abs(fx)) * (.56 - .33 * np.where(over, 1, -1) * np.cos(np.pi * fy))
    weft *= 1 - .24 * (fy / wide) ** 2
    stake *= 1 - .38 * (fx / narrow) ** 2
    top = weft > stake
    hi = np.maximum(weft, stake).astype(np.float32)
    gu = t.noise(.005, .0013, .4, stretch=15, angle=np.pi / 2)
    gv = t.noise(.005, .0013, .4, stretch=15)
    g = np.where(top, gu, gv)
    tone = np.where(top, t.rng.random(m)[iy % m], t.rng.random(n)[ix % n] * .64).astype(np.float32)
    c = mix(rgb(.131, .079, .038), rgb(.295, .198, .098), sat(.18 + .55 * tone + .10 * g))
    c *= (.62 + .43 * hi[..., None])
    valley = ss(.39, .045, hi)
    c = mix(c, rgb(.035, .020, .012), .72 * valley)
    c *= 1 - .16 * ss(.1, 1.6, t.noise(.14, .008, .9))[..., None]
    h = .00225 * hi + .00005 * g
    save(t, c, h, sat(.73 - .11 * hi + .027 * g + .15 * valley), ao=sat(.42 + .71 * hi), nstrength=.73)


def straw():
    """Rush matting: long rushes lie side by side along V, tied by a pair of warp threads every 8 cm.

    Loose sheaves, hats and capes use this slot too. A stalk cut from it keeps its fibres along its length, and a tie falls
    where a straw has its node. A cross weave would chop every stalk into dashes."""
    t = Tile("Straw", 1024, (.80, .80))
    n, ties = 128, 10                                             # 6 mm rushes
    x = t.u / t.size[0] * n + .22 * t.noise(.16, .03, 1.4, stretch=3)
    y = t.v / t.size[1] * ties + .03 * t.noise(.10, .02, 1.4)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    side, off = np.abs(x - ix - .5), np.abs(y - iy - .5) * t.size[1] / ties                               # distance from rush and tie centres
    rush = t.rng.random((n, 4)).astype(np.float32)[ix % n]
    crown = np.sqrt(sat(1 - (side / (.454 + .065 * rush[..., 3])) ** 2.5))
    fib = t.noise(.0022, .0008, .4, stretch=30)
    tone = sat(.12 + .62 * rush[..., 0] + .09 * fib + .10 * t.noise(.035, .012, 1.2, stretch=9))
    c = mix(rgb(.225, .165, .080), rgb(.350, .275, .148), tone)
    c = mix(c, rgb(.200, .160, .098), .5 * ss(.86, .90, rush[..., 1])[..., None])                         # a darker stalk here and there
    slack = .00047 * t.noise(.059, .021, .9)
    tie = 1 - ss(.0010, .0034, np.abs(off - .0036 - slack))               # two threads, 7 mm apart
    over = ((ix + (y - iy > .5)) % 2 == 0) * tie                  # each passes over one rush and under the next
    under = tie - over
    c = c * (.46 + .58 * crown[..., None]) * (1 - .30 * under[..., None])
    c = mix(c, rgb(.165, .122, .066), .75 * over[..., None])
    c = c * (1 - .06 * ss(0, 1.7, t.noise(.3, .05, 1.4))[..., None])                                      # handled, never blotched
    h = .00135 * crown * (1 - .32 * tie) + .00059 * over + .000054 * fib + .00072 * t.noise(.2, .05, 1.5)
    save(t, c, h, sat(.66 + .10 * (1 - crown) + .04 * rush[..., 2]), ao=sat(.48 + .56 * crown), nstrength=.72)


# -- metal ------------------------------------------------------------------------------------------------------
def iron():
    t = Tile("Iron", 1024, (.50, .50))
    strike = t.cells(.028, jitter=.95, edge=False)
    hammer = t.blur((strike["d"] / .028) ** 2, .0014)
    pit, _ = pits(t, .009, .00155, .38)
    scale = ss(.13, 1.04, t.noise(.047, .006, .85))
    file_mark = t.noise(.0038, .0012, .45, stretch=12, angle=.26)
    # Broad hammer hollows retain the dark scale. A few pits hold oxide after the file passes over them.
    h = .00075 * hammer - .00042 * pit + .00008 * scale
    low = t.cavity(h, .006)
    rust = ss(.56, 2.0, .78 * t.noise(.052, .003, .64) + .48 * low + .20 * scale)
    bright = sat(.58 - .28 * scale - .16 * low + .105 * file_mark)
    metal = mix(rgb(.079, .076, .072), rgb(.196, .187, .170), bright)
    oxide = mix(rgb(.057, .027, .016), rgb(.135, .059, .025), sat(.5 + .22 * t.noise(.012, .003, .7)))
    c = mix(metal, oxide, .91 * rust)
    h += .000105 * rust + .000027 * file_mark * bright
    rough = .56 - .17 * bright + .065 * scale + .32 * rust
    save(t, c, h, sat(rough), metal=sat(.95 - .096 * scale - .935 * rust))


def bronze():
    t = Tile("Bronze", 1024, (.50, .50))
    pit, _ = pits(t, .011, .0015, .30)
    fine = t.noise(.005, .0015, .5, stretch=7, angle=-.34)
    h = .00042 * t.noise(.086, .022, 1.6) - .00036 * pit
    # Burnished ribs remain golden. Copper salts gather in the brown skin and settle into casting pits.
    age = .76 * t.noise(.114, .014, .96) + .46 * t.noise(.038, .005, .68)
    brown = ss(-1.20, 1.04, age + .14 * t.cavity(h, .008))
    verd = ss(.92, 2.20, .72 * t.noise(.029, .003, .58, stretch=1.4) + .60 * age + .58 * pit)
    c = mix(rgb(.371, .255, .119), rgb(.135, .076, .038), .88 * brown)
    c = mix(c, mix(rgb(.061, .112, .094), rgb(.136, .187, .142), sat(.5 + .21 * fine)), .89 * verd)
    h += .00012 * verd + .000021 * fine
    rough = .36 + .16 * brown + .33 * verd + .03 * fine
    save(t, c, h, sat(rough), metal=sat(1 - .31 * brown - .94 * verd))


# -- glaze and lacquer -----------------------------------------------------------------------------------------
def ceramic_celadon():
    t = Tile("Ceramic_Celadon", 1024, (.30, .30))
    cr, _ = map_cracks(t, .024, .0004, -2.0, .003)
    cr2, _ = map_cracks(t, .009, .0003, .1, .001)
    # U runs around the jar. Under glassy glaze the throwing rings remain broad and shallow.
    throw = t.noise(.012, .004, 1.1, stretch=14, angle=np.pi / 2)
    pool = .50 + .055 * t.noise(.16, .06, 1.8) + .05 * throw
    c = mix(rgb(.185, .272, .212), rgb(.310, .382, .310), sat(pool))
    c = mix(c, rgb(.150, .125, .080), .28 * cr + .14 * cr2)
    pin, _ = pits(t, .014, .0007, .4)
    c = mix(c, rgb(.13, .10, .06), .6 * pin)
    h = .000024 * throw + .000055 * t.noise(.05, .01, 1.5) - .000032 * cr - .000085 * pin
    save(t, c, h, sat(.16 + .05 * cr + .05 * ss(0, 1.5, t.noise(.08, .003, .7)) + .3 * pin))


def ceramic_brown():
    t = Tile("Ceramic_Brown", 1024, (.60, .60))
    # Thin iron glaze over thrown stoneware. Keep the clay continuous around the body of the jar.
    # A little ash melts into the glaze. The few exposed flecks are dry and rough.
    throw = t.noise(.018, .005, .9, stretch=13, angle=np.pi / 2)
    firing = t.noise(.14, .03, 1.1)
    depth = sat(.51 + .13 * firing + .10 * throw)
    ash = ss(1.45, 2.25, .88 * t.noise(.022, .003, .7) + .36 * firing)
    grit, _ = pits(t, .011, .0011, .38)
    dry = ss(1.78, 2.62, t.noise(.032, .005, .8) - .32 * firing)
    c = mix(rgb(.090, .040, .021), rgb(.151, .082, .040), depth)
    c = mix(c, rgb(.171, .109, .058), .46 * ash)
    c = mix(c, rgb(.047, .025, .016), .75 * grit)
    c = mix(c, rgb(.149, .093, .056), .65 * dry)
    h = .000065 * throw + .000095 * firing + .00006 * ash - .000105 * dry - .00014 * grit
    rough = .35 - .087 * depth + .08 * ash + .30 * dry + .19 * grit + .018 * t.noise(.011, .003, .65)
    save(t, c, h, sat(rough))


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
