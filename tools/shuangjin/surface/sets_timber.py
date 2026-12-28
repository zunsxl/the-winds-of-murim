"""Timber, bamboo and bark. V follows the grain."""
from __future__ import annotations

import numpy as np

from tools.shuangjin.surface.tex import Tile, mix, norm01, rgb, sat, save, ss


def grain(t: Tile, rings: int, knots: int):
    """One sawn face. Growth rings of uneven width and colour curve around the branch collars."""
    w = t.size[0]
    du = .011 * t.noise(.45 * w, .16 * w, 1.4, stretch=3.5)
    du += .0014 * t.noise(.086, .032, 1.2, stretch=5)
    # A shallow cut near the heart opens the bands out into long arches.
    for _ in range(3):
        ru = t.rng.uniform(.029, .052)
        rv = t.rng.uniform(.15, .29)
        ix, x, y = t.window(*(t.rng.random(2) * t.size), 3.5 * ru, 3 * rv)
        x = x + t.rng.uniform(-.022, .022) * y
        du[ix] += t.rng.choice((-1, 1)) * .94 * ru * np.exp(-((x / ru) ** 2 + (y / rv) ** 2))
    curl = np.zeros_like(du)
    core = np.zeros_like(du)
    shake = np.zeros_like(du)
    for _ in range(knots):
        cu, cv = t.rng.random(2) * t.size
        r = t.rng.uniform(.005, .012)
        ix, x, y = t.window(cu, cv, r * 9, r * 18)
        x = x + t.rng.uniform(-.14, .14) * y
        across = x / r
        along = y / (r * t.rng.uniform(1.2, 1.7))
        du[ix] -= x * np.exp(-((across / 2.25) ** 2 + (along / 3.5) ** 2))
        a = np.arctan2(along, across)
        radius = np.hypot(across, along) * (1 + .05 * np.sin(a * 3 + cu * 12))
        collar = ss(1.10, .87, radius)
        curl[ix] = np.maximum(curl[ix], ss(2.1, .8, radius))
        core[ix] = np.maximum(core[ix], collar * (.74 + .23 * np.sin(radius * 24 + np.sin(a * 2))))
        seam = ss(.15, .01, np.abs(radius - .92))
        ray = ss(.15, .02, np.abs(np.sin(a - cv)) * radius) * collar
        shake[ix] = np.maximum(shake[ix], np.maximum(seam, ray))

    # The year boundary and the fibre field share a displacement, including across the seam.
    ends = np.r_[0, np.cumsum(t.rng.uniform(.58, 1.42, rings))]
    ends *= w / ends[-1]
    year = np.interp((t.u + du) % w, ends, np.arange(rings + 1)).astype(np.float32)
    i = np.floor(year).astype(np.int32)
    phase = year - np.floor(year)
    dense, onset = t.rng.random((2, rings)).astype(np.float32)[:, i % rings]
    late = ss(.27 + .32 * onset, .81, phase) * ss(1., .82, phase) * (.45 + .55 * dense)
    fib = t.warp(t.noise(.0046, .0014, .4, stretch=32), du, 0)
    pores = ss(.48, 2.2, t.warp(t.noise(.004, .0015, .45, stretch=12), du, 0))
    ribbon = t.warp(t.noise(.116, .024, 1.0, stretch=7), du, 0)
    return dict(late=late, fib=fib, pores=pores, ribbon=ribbon, curl=curl, core=core, shake=shake, du=du)


def checking(t, g, count):
    """Dark hairlines open in groups. Broader, shallower shoulders carry the relief at grazing angles."""
    lines = t.cracks(count, (.055, .53), (.0006, .0018), wander=.0013)
    lines = np.maximum(lines, .50 * t.cracks(count * 6, (.02, .13), (.0005, .0010), wander=.0006))
    lines = t.warp(lines, t.blur(g["du"], .005, .015), 0)
    lines *= (1 - g["curl"]) * sat(.72 + .28 * t.noise(.11, .011, .9, stretch=4))
    # Blend height and occlusion keep the deep check. Only the rounded shoulders deflect the normal.
    return lines, t.blur(lines, .00055, .0011)


def plane_marks(t):
    """Uneven hand-plane passes. Only the entry and a few narrow edges of the iron remain visible."""
    out = np.zeros_like(t.u)
    for _ in range(round(t.size[0] * t.size[1] * 30)):
        w, h = t.rng.uniform(.014, .030), t.rng.uniform(.060, .28)
        ix, x, y = t.window(*(t.rng.random(2) * t.size), w + .014, h)
        u, v = (x + t.rng.uniform(-.019, .019) * y) / w, y / h
        tip = ss(1., .44, np.abs(v))
        edge = np.exp(-((np.abs(u) - .88) / .068) ** 2)
        out[ix] += (edge - .4 * sat(1. - u * u)) * tip * t.rng.uniform(.25, 1.)
    return out


def timber_dark():
    t = Tile("Timber_Dark", 2048, (1.2, 2.4))
    g = grain(t, 153, 2)
    split, shoulder = checking(t, g, 68)
    plane = plane_marks(t)
    ash = t.noise(.26, .022, .9, stretch=3)
    burnish = sat(.40 + .21 * g["ribbon"] + .11 * ash + .27 * g["late"])
    tooth = .00024 * g["late"] + .000089 * g["fib"] - .00022 * g["pores"]
    tooth += .00020 * plane + .00028 * g["curl"] - .00145 * shoulder - .00042 * g["shake"]
    h = tooth + .000175 * t.noise(.20, .048, 1.4, stretch=3.5)
    # Smoked and oiled. Warm brown fibres break through the dark finish along the rubbed high grain.
    tar, brown = rgb(.028, .019, .014), rgb(.098, .061, .036)
    coat = sat(.28 + .33 * burnish + .24 * g["late"] + .105 * g["fib"] - .20 * g["pores"])
    c = mix(tar, brown, coat)
    c = mix(c, rgb(.096, .082, .066), .19 * ss(.34, 1.95, ash + .22 * g["fib"]))
    c = mix(c, rgb(.033, .019, .011), .72 * g["core"])
    c *= 1 - .43 * split[..., None]
    rough = .70 - .14 * burnish + .039 * g["fib"] + .085 * g["pores"] + .17 * split
    save(t, c, h - .0035 * split, sat(rough), normal=t.normal(h), ao=t.ao(tooth, (.003, .010), 1.2) * (1 - .39 * split))


def timber_worn():
    t = Tile("Timber_Worn", 2048, (1.2, 2.4))
    g = grain(t, 171, 3)
    split, shoulder = checking(t, g, 150)
    # Open, sun-grey early wood between the denser, warmer ribs. Handling polishes the latter first.
    air = t.noise(.22, .04, 1.05, stretch=3)
    silver = sat(.55 + .055 * g["ribbon"] + .045 * air + .085 * g["fib"])
    grain_height = .00052 * g["late"] + .00015 * g["fib"] - .00029 * g["pores"]
    h = grain_height * (.62 + .57 * silver) + .00021 * g["curl"] - .0024 * shoulder - .0004 * g["shake"]
    h += .00022 * t.noise(.16, .032, 1.3, stretch=3)
    c = mix(rgb(.112, .083, .058), rgb(.181, .165, .142), silver)
    c = mix(c, rgb(.067, .042, .026), sat(.50 * g["late"] + .33 * g["pores"] + .60 * g["core"]))
    c *= 1 - .64 * split[..., None]
    rough = .724 + .14 * silver - .092 * g["late"] + .06 * g["pores"] + .12 * split + .019 * g["fib"]
    # Walls of a check steeper than about 16 degrees catch a lamp hung behind the board. Round them off there.
    n = t.normal(h)
    lean = .29 * np.tanh(n[..., :2] / n[..., 2:] / .29)
    n = np.dstack([lean, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    save(t, c, h - .0027 * split, sat(rough), normal=n, ao=t.ao(h, (.003, .010), 1.2) * (1 - .45 * split))


def timber_pale():
    t = Tile("Timber_Pale", 1024, (.8, 1.6))
    g = grain(t, 102, 1)
    split, shoulder = checking(t, g, 24)
    plane = plane_marks(t)
    h = .00013 * g["late"] + .000045 * g["fib"] - .00007 * g["pores"] + .00016 * plane
    h += .00023 * g["curl"] - .00064 * shoulder - .00038 * g["shake"]
    tone = sat(.10 + .65 * g["late"] - .12 * g["fib"] + .25 * g["pores"] - .065 * g["ribbon"])
    c = mix(rgb(.344, .228, .132), rgb(.184, .103, .048), tone)
    hand = sat(.48 + .17 * t.noise(.24, .03, 1.3, stretch=1.6) - .16 * g["ribbon"])
    c = mix(c, rgb(.119, .071, .032), g["core"])
    c *= (1 - .19 * hand[..., None] * rgb(.7, .9, 1.1)) * (1 - .52 * split[..., None])
    rough = .65 + .032 * g["fib"] - .062 * g["late"] - .06 * hand + .14 * split
    save(t, c, h - .00125 * split, sat(rough), normal=t.normal(h))


def timber_lacquer():
    t = Tile("Timber_Lacquer", 1024, (.8, 1.6))
    g = grain(t, 74, 1)
    net = t.cells(.020, .034, jitter=.95, wu=.004 * t.noise(.03, .006), wv=.004 * t.noise(.03, .006))
    craze = ss(.0007, .0001, net["e"]) * ss(.3, 1.1, t.noise(.22, .03, 1.1))
    lift = t.noise(.056, .011, .8, stretch=2.3) + .35 * net["rnd"][..., 1] + .68 * g["ribbon"]
    gone = ss(2.57, 3.03, lift)
    h = .000034 * g["late"] + .000034 * t.noise(.02, .004, 1) - .00023 * gone - .00014 * craze
    wood = mix(rgb(.079, .044, .026), rgb(.048, .024, .012), g["late"])
    lacquer = mix(rgb(.037, .015, .010), rgb(.022, .009, .006), sat(.53 + .16 * g["ribbon"] - .19 * g["late"]))
    c = mix(lacquer, wood, gone)
    c = mix(c, rgb(.008, .006, .005), .59 * craze * (1 - gone))
    rub = sat(.44 + .17 * t.noise(.12, .006, 1.0) + .09 * g["ribbon"])
    rough = .30 + .14 * rub + .34 * gone + .18 * craze + .021 * g["fib"]
    save(t, c, h, sat(rough))


def bamboo():
    t = Tile("Bamboo", 1024, (.30, .90))
    fibre = t.noise(.002, .0008, .4, stretch=46)
    node, below = np.zeros_like(fibre), np.zeros_like(fibre)
    # Three paired nodes. The sheaths shed unevenly and leave wax immediately below each scar.
    bow = .0016 * t.noise(.15, .048, 1.25) + .00048 * t.noise(.042, .008)
    for k in range(3):
        v0 = (.5 + k) * .30 + (.012 if k == 1 else -.007)
        d = (t.v - v0 + bow + .45) % .9 - .45
        node = np.maximum(node, np.exp(-(d / .0029) ** 2) + .53 * np.exp(-((d - .0085) / .0024) ** 2))
        below = np.maximum(below, ss(0, .010, d) * np.exp(-np.maximum(d, 0) / .025))
    old = norm01(t.noise(.10, .012, 1.0, stretch=3.5))
    pale = sat(.42 + .17 * t.noise(.013, .003, .7, stretch=28))
    c = mix(rgb(.211, .175, .077), rgb(.294, .197, .092), old)
    c = mix(c, rgb(.42, .39, .30), .51 * below * pale)
    c *= 1 + .058 * fibre[..., None] + .12 * (pale[..., None] - .5)
    c = mix(c, rgb(.080, .052, .028), .49 * ss(.55, 1.0, node))
    stain = ss(1.85, 2.61, t.noise(.015, .002, .7, stretch=2.2) + .26 * old)
    c = mix(c, rgb(.10, .062, .035), .57 * stain)
    split = t.cracks(16, (.05, .22), (.0005, .0012), wander=.0006)
    c *= 1 - .47 * split[..., None]
    h = .000034 * fibre + .00081 * node - .00026 * t.blur(split, .00039)
    save(t, c, h, sat(.45 + .14 * old + .12 * below + .13 * node + .10 * stain))


def bark():
    """Camphor. The furrows follow the trunk and break unevenly where the outer skin has flaked away."""
    t = Tile("Bark", 1024, (.80, 1.60))
    du = .008 * t.noise(.23, .08, 1.3, stretch=2) + .002 * t.noise(.055, .021, 1.1, stretch=2.8)
    wide = t.warp(t.noise(.060, .014, 1.15, stretch=6.8), du, 0)
    narrow = t.warp(t.noise(.021, .006, .95, stretch=7.8), du, 0)
    ridge = 1 - np.maximum(ss(-.12, -1.58, wide), .54 * ss(-.34, -1.85, narrow))
    fibre = t.warp(t.noise(.006, .0017, .5, stretch=10), du, 0)
    split = t.warp(t.cracks(280, (.019, .14), (.0012, .0033), wander=.0015), du, 0)
    broken = ss(.1, 1.4, t.noise(.033, .006, .96, stretch=2.25))
    light = sat(.49 + .21 * t.noise(.22, .046, 1.4, stretch=2) - .20 * broken)
    h = .0035 * ridge * (.74 + .41 * light) + .00075 * wide + .00014 * fibre - .00064 * broken - .00084 * split
    c = mix(rgb(.051, .041, .033), rgb(.126, .102, .080), sat(.68 * ridge + .17 * light + .078 * fibre + .08 * narrow))
    c = mix(c, rgb(.154, .140, .122), .48 * ridge * ss(.52, .88, light))
    c = mix(c, rgb(.043, .037, .029), .50 * split + .26 * broken)
    lichen = ss(1.13, 1.91, t.noise(.133, .012, 1.2) + .32 * narrow) * ridge
    c = mix(c, rgb(.163, .170, .136), .48 * lichen)
    rough = .91 - .071 * ridge + .05 * broken + .033 * lichen
    save(t, c, h, sat(rough), ao=t.ao(h, (.004, .014), .76))


ALL = dict(Timber_Dark=timber_dark, Timber_Worn=timber_worn, Timber_Pale=timber_pale, Timber_Lacquer=timber_lacquer,
           Bamboo=bamboo, Bark=bark)
