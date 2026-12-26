"""Timber, bamboo and bark. V follows the grain."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.tex import Tile, mix, norm01, rgb, sat, save, ss


def grain(t: Tile, rings: int, figure: float, knots: int, knot_r=(.012, .03), fibre=.0011):
    """Wood as a level-set of growth rings. Every later feature reuses the same warp, so checks and fibres follow it."""
    w, h = t.size
    lean = figure * t.noise(.42 * w, .16 * w, 1.8, stretch=6) + .20 * t.noise(.06, .02, 1.2, stretch=11)
    knot = np.zeros((t.px, t.px), np.float32)
    ring = np.zeros_like(knot)
    core = np.zeros_like(knot)
    pts = []
    for _ in range(knots):
        for _try in range(40):
            cu, cv = t.rng.random(2) * t.size
            if all(np.hypot(min(abs(cu - a), w - abs(cu - a)), .35 * min(abs(cv - b), h - abs(cv - b))) > .1 for a, b, _ in pts):
                break
        r = t.rng.uniform(*knot_r)
        pts.append((cu, cv, r))
        ix, lu, lv = t.window(cu, cv, r * 7, r * 16)
        lean_k = t.rng.uniform(-.15, .15)
        d = np.sqrt((lu + lean_k * lv) ** 2 + (lv / 1.35) ** 2) / r
        flow = np.sqrt((lu / 1.5) ** 2 + (lv / 4.6) ** 2) / r
        ring[ix] += np.sign(t.rng.random() - .5) * 3.6 * np.exp(-(flow / 1.05) ** 2)
        core[ix] = np.maximum(core[ix], sat((1.02 - d) * 9))
        knot[ix] = np.maximum(knot[ix], np.exp(-np.maximum(d - 1, 0) * 1.15))
    phi = rings * t.u / w + lean + ring
    p = phi - np.floor(phi)
    late = ss(.30, .80, p) * (1 - ss(.955, 1, p))              # dense latewood, soft on one side, sharp on the other
    du = (phi / rings) * w - t.u                                # the grain-following offset
    fib = t.warp(t.noise(fibre * 4, fibre * .9, .4, stretch=55), du, 0)
    pores = t.warp(t.noise(.0042, .0013, .3, stretch=16), du, 0)
    easy = t.blur(du, .010, .045)                               # splits steer round knots but never pinch into them
    return dict(phi=phi, late=late, knot=knot, core=core, du=du, easy=easy, fib=fib, pores=pores, pts=pts)


def knot_detail(t, g):
    """Radial shakes and rings inside each knot. Returns (tone, depth)."""
    tone, dep = np.zeros((t.px, t.px), np.float32), np.zeros((t.px, t.px), np.float32)
    for cu, cv, r in g["pts"]:
        ix, lu, lv = t.window(cu, cv, r * 1.3, r * 1.6)
        d = np.sqrt(lu ** 2 + (lv / 1.35) ** 2) / r
        an = np.arctan2(lv / 1.35, lu)
        rr = .5 + .5 * np.sin(d * 21 + 1.4 * np.sin(an * 2 + cu * 40))
        star = np.zeros_like(d)
        for k in range(int(t.rng.integers(2, 5))):
            a0 = t.rng.uniform(0, 6.28)
            star = np.maximum(star, sat(1 - np.abs(np.sin((an - a0) / 2)) * d * 26) * (d < .85))
        inside = sat((1.02 - d) * 9)
        tone[ix] = np.maximum(tone[ix], rr * inside)
        dep[ix] = np.maximum(dep[ix], np.maximum(star, ss(.12, 0, np.abs(d - 1)) * .8) * inside)
    return tone, dep


def adze(t, along=.13, across=.045, depth=.00022):
    """Traces of the adze on a dressed post: long shallow facets that come and go under later planing.

    The slot serves both hewn posts and planed joinery, so most of the tile is flat, no facet stands more than about a
    third of a millimetre proud and no ridge is crisp. Deeper scoops read as fish scales as soon as a lamp rakes them."""
    wu, wv = .010 * t.noise(.10, .03, 1.6), .030 * t.noise(.14, .04, 1.6)
    c = t.cells(across, along, jitter=1.0, stagger=True, wu=wu, wv=wv, edge=False)
    lean = (c["rnd"][..., 1] - .5) * 2 * c["lu"] / across + (c["rnd"][..., 2] - .5) * c["lv"] / along
    left = ss(.0, 1.3, t.noise(.55, .10, 1.4, stretch=2.0))      # where the plane did not take the marks out
    return t.blur(depth * lean * (.35 + .65 * c["rnd"][..., 3]), .004, .012) * left, c


def split_edges(crack, t):
    return sat(t.blur(crack, .0012, .003) * 2.2)


def timber_dark():
    t = Tile("Timber_Dark", 2048, (1.2, 2.4))
    g = grain(t, 118, 1.5, 3, (.006, .013))
    ad, cell = adze(t)
    worn = sat(.5 + .22 * t.noise(.12, .02, 1.0, stretch=5))
    split = t.cracks(110, (.10, .70), (.0006, .0017), wander=.002)
    split = np.maximum(split, .5 * t.cracks(620, (.02, .14), (.0005, .0008), wander=.0006))
    split = t.warp(split, g["easy"], 0) * (1 - sat(g["knot"] * 1.6))
    ktone, kdep = knot_detail(t, g)
    soot = .5 + .16 * t.noise(.35, .02, .8, stretch=5) + .10 * t.noise(.05, .006, .8, stretch=8)
    raised = .00034 * g["late"] + .00011 * g["fib"] + .00012 * np.minimum(g["pores"], 0)
    fine = raised + .0008 * g["knot"] - .0045 * split - .0016 * kdep
    h = fine + ad + .0005 * t.noise(.2, .05, 1.5, stretch=3)
    # Smoked and oiled, but still brown. In open shade the eye has to find grain here, so the ground is no blacker than soot
    # and the dense latewood carries the figure.
    tar, brown, bare = rgb(.028, .0205, .0150), rgb(.074, .0480, .0305), rgb(.122, .083, .054)
    ridge = sat(norm01(-t.cavity(fine, .006)) * 1.7 - .8)       # polished grain shows the wood again, a tool mark does not
    c = mix(tar, brown, sat(.34 + .48 * g["late"] * (1 - soot) + .16 * g["fib"] + .30 * (1 - soot) - .1))
    c = mix(c, bare, .55 * ridge * worn + .10 * sat(g["fib"] - .8))
    c = mix(c, rgb(.040, .024, .015), .45 * g["core"] * (.55 + .45 * ktone))
    c = mix(c, rgb(.086, .080, .071), .15 * ss(.2, 1.9, t.noise(.14, .006, .6, stretch=9)))   # dust in the grain
    c = c * (1 - .55 * split[..., None]) * (1 - .05 * cell["rnd"][..., 3:4] * (1 - worn[..., None]))
    r = .62 + .10 * soot - .17 * ridge * worn + .06 * g["fib"] + .22 * split - .06 * g["core"]
    save(t, c, h, sat(r), ao=t.ao(fine, (.003, .010), 1.2) * (1 - .6 * split))


def timber_worn():
    t = Tile("Timber_Worn", 2048, (1.2, 2.4))
    g = grain(t, 134, 1.4, 3, (.006, .013))
    split = t.cracks(170, (.10, .80), (.0007, .0021), wander=.002)
    split = np.maximum(split, .5 * t.cracks(1200, (.02, .16), (.0005, .0009), wander=.0006))
    split = t.warp(split, g["easy"], 0) * (1 - sat(g["knot"] * 1.6))
    ktone, kdep = knot_detail(t, g)
    weather = .5 + .14 * t.noise(.35, .02, .8, stretch=5) + .10 * t.noise(.06, .006, .7, stretch=9)
    eat = ss(-.3, 1.3, t.noise(.10, .012, .9, stretch=7))        # soft wood gone between the rings
    h = .0007 * g["late"] * (.45 + .75 * eat) + .00026 * g["fib"] + .00025 * np.minimum(g["pores"], .3)
    h += .0013 * g["knot"] - .0058 * split - .002 * kdep + .0011 * t.noise(.16, .03, 1.5, stretch=2.5)
    silver, umber, deep = rgb(.165, .152, .134), rgb(.108, .076, .051), rgb(.042, .030, .022)
    ridge = sat(norm01(-t.cavity(h, .004)) * 1.6 - .45)
    c = mix(umber, silver, sat(.15 + .55 * weather + .35 * ridge + .10 * g["fib"]))
    c = mix(c, deep, .62 * (1 - ridge) * sat(.35 + .5 * eat) + .12 * sat(-g["pores"]))
    c = mix(c, rgb(.060, .034, .020), .4 * g["core"] * (.5 + .5 * ktone) + .12 * sat(g["knot"] - .55) * (1 - g["core"]))
    # iron bleed under old fixings, running down the grain
    rust = np.zeros_like(h)
    nail = np.zeros_like(h)
    for _ in range(3):
        cu, cv = t.rng.random(2) * t.size
        ln = t.rng.uniform(.05, .12)
        ix, lu, lv = t.window(cu, cv + ln * .5, .02, ln * .6 + .02)
        y = (lv + ln * .5) / ln
        rust[ix] = np.maximum(rust[ix], np.exp(-(lu / (.0035 + .006 * sat(y))) ** 2) * ss(-.03, .03, y) * np.exp(-2.6 * sat(y)))
        nail[ix] = np.maximum(nail[ix], sat((.0032 - np.hypot(lu, lv + ln * .5)) / t.dx))
    c = mix(c, rgb(.075, .038, .022), .6 * rust * (1 - .4 * ridge))
    c = mix(c, rgb(.030, .024, .021), nail)
    h = h - .0012 * nail
    c = mix(c, rgb(.085, .098, .062), .28 * ss(.7, 1.9, t.noise(.25, .008, .8, stretch=1.5)) * (1 - ridge))
    c = c * (1 - .55 * split[..., None])
    r = .80 + .08 * eat - .08 * ridge + .04 * g["fib"] + .1 * split - .15 * nail
    save(t, c, h, sat(r), ao=t.ao(h, (.003, .010, .03), 1.2) * (1 - .6 * split))


def timber_pale():
    t = Tile("Timber_Pale", 1024, (.8, 1.6))
    g = grain(t, 66, 1.4, 2, (.005, .010))
    split = t.warp(t.cracks(40, (.04, .3), (.0009, .0018), wander=.002), g["easy"], 0)
    ktone, kdep = knot_detail(t, g)
    plane = np.zeros_like(split)                                  # hand-plane passes, 45 mm wide, slightly proud edges
    for k in range(int(t.size[0] / .045)):
        ix, lu, lv = t.window((k + .5) * .045 + t.rng.normal(0, .004), t.rng.random() * 1.6, .03, .8)
        plane[ix] += np.exp(-((np.abs(lu) - .022) / .0012) ** 2) * ss(.8, .4, np.abs(lv)) * t.rng.uniform(.2, 1)
    h = .00016 * g["late"] + .00007 * g["fib"] + .00014 * plane + .0003 * g["knot"] - .002 * split - .0008 * kdep
    c = mix(rgb(.40, .275, .155), rgb(.225, .128, .062), .72 * g["late"] + .10 * g["fib"])
    c = mix(c, rgb(.14, .070, .032), .8 * g["core"] * (.5 + .5 * ktone) + .2 * sat(g["knot"] - .5) * (1 - g["core"]))
    hand = norm01(t.noise(.35, .03, 1.3, stretch=1.5))
    c = c * (1 - .30 * hand[..., None] * rgb(.7, .9, 1.1)) * (1 - .7 * split[..., None])
    c = c * (1 - .16 * sat(-g["pores"])[..., None])
    r = .60 + .08 * g["fib"] * .5 - .09 * g["late"] + .08 * hand + .12 * split
    save(t, c, h, sat(r))


def timber_lacquer():
    t = Tile("Timber_Lacquer", 1024, (.8, 1.6))
    g = grain(t, 38, 1.6, 2, (.006, .012))
    net = t.cells(.020, .034, jitter=.95, wu=.004 * t.noise(.03, .006), wv=.004 * t.noise(.03, .006))
    craze = ss(.0007, .0001, net["e"]) * ss(.1, .9, t.noise(.22, .03, 1.1))
    lift = ss(1.5, 2.3, t.noise(.06, .010, .8, stretch=2.0) + .5 * net["rnd"][..., 1] + .9 * t.noise(.35, .1, 1.5) - .9)
    gone = ss(.32, .44, lift)
    h = .00006 * g["late"] + .00005 * t.noise(.02, .004, 1) + .00028 * (1 - gone) - .00022 * craze + .00004 * g["fib"] * gone
    wood = mix(rgb(.060, .036, .023), rgb(.030, .018, .012), g["late"])
    lac = mix(rgb(.028, .0110, .0075), rgb(.019, .0085, .0063), sat(.5 + .2 * t.noise(.25, .01, .7, stretch=4)))
    c = mix(lac, wood, gone)
    c = mix(c, rgb(.008, .006, .005), .7 * craze * (1 - gone))
    hand = norm01(t.noise(.12, .006, 1.0))
    r = .24 + .17 * hand + .35 * gone + .22 * craze + .03 * t.noise(.004, .001, .5)
    save(t, c, h, sat(r))


def bamboo():
    t = Tile("Bamboo", 1024, (.30, .90))
    fib = t.noise(.0016, .0006, .3, stretch=60)
    h = .00006 * fib
    node, below = np.zeros_like(h), np.zeros_like(h)
    for k in range(3):
        v0 = (.5 + k) * .30 + (.012 if k == 1 else -.007)
        d = (t.v - v0 + .45) % .9 - .45
        node = np.maximum(node, np.exp(-(d / .0028) ** 2) + .55 * np.exp(-((d - .0085) / .0024) ** 2))
        below = np.maximum(below, ss(0, .010, d) * np.exp(-np.maximum(d, 0) / .035))      # waxy bloom under each node
    h += .0011 * node
    old = norm01(t.noise(.10, .012, 1.0, stretch=3.5))
    c = mix(rgb(.225, .185, .080), rgb(.285, .195, .100), old)
    c = mix(c, rgb(.42, .39, .30), .45 * below)
    c = c * (1 + .07 * fib[..., None])
    c = mix(c, rgb(.080, .052, .028), .75 * ss(.55, 1.0, node) * .8)
    spots = t.cells(.022, .05, jitter=.95, edge=False)
    blot = ss(.0045, .0015, spots["d"] + .0012 * t.noise(.004, .001)) * (spots["rnd"][..., 0] > .72)
    c = mix(c, rgb(.10, .062, .035), .7 * blot)
    split = t.cracks(16, (.05, .22), (.0005, .0012), wander=.0006)
    c = c * (1 - .8 * split[..., None])
    h -= .001 * split
    save(t, c, h, sat(.44 + .16 * old + .18 * below + .15 * node))


def bark():
    """Old camphor: long shallow ridges that taper out and overlap. Furrows are lens shapes in the low parts of a stretched
    field. They never close into loops, which is what reads as hide."""
    t = Tile("Bark", 1024, (.80, 1.60))
    n1 = t.noise(.060, .012, 1.3, stretch=9.0)
    n2 = t.noise(.026, .006, 1.2, stretch=8.0)
    fur = ss(-.15, -1.5, n1)
    fine = ss(-.4, -1.7, n2) * .55
    rise = 1 - np.maximum(fur, fine)
    fib = t.noise(.006, .0014, .6, stretch=12)
    flake = t.noise(.022, .004, 1.0, stretch=2.5)
    soft = .5 + .22 * t.noise(.22, .05, 1.4, stretch=2)
    h = .0050 * rise * (.7 + .4 * soft) + .0022 * n1 * .5 + .0006 * flake + .00025 * fib
    c = mix(rgb(.066, .053, .042), rgb(.112, .092, .073), sat(rise * .8 + .10 * fib + .30 * (soft - .5) + .10 * flake))
    c = mix(c, rgb(.142, .130, .112), .34 * ss(.5, 1, rise) * ss(.35, .9, soft))
    blotch = ss(1.0, 1.9, t.noise(.16, .012, 1.3)) * ss(.25, .8, rise)
    c = mix(c, rgb(.150, .158, .130), .35 * blotch)
    save(t, c, h, sat(.90 - .05 * rise), ao=t.ao(h, (.004, .014), .7))


ALL = dict(Timber_Dark=timber_dark, Timber_Worn=timber_worn, Timber_Pale=timber_pale, Timber_Lacquer=timber_lacquer,
           Bamboo=bamboo, Bark=bark)
