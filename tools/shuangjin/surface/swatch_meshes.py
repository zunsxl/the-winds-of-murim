"""Blender step: proof meshes for swatches.py, painted by the city rules. Written to Saved, never to the city manifest."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common import frame  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh, rot_z  # noqa: E402

frame.STAGE = frame.ROOT / "Saved/Crossings/swatch"


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def quad_grid(m, x0, x1, z0, z1, y, nx, nz, mat, thick=.06):
    """Upright panel facing -y."""
    xs, zs = np.linspace(x0, x1, nx), np.linspace(z0, z1, nz)
    p = np.array([[[x, y, z] for x in xs] for z in zs])
    return m.grid(p, mat, thickness=thick)


def kit():
    """A 1.5 x 2.1 m panel, a sphere and a level slab. Left: untouched. Middle: painted age. Right 0.35 m: sheltered."""
    m = Mesh("SM_SwKit")
    r = quad_grid(m, -.75, .75, .12, 2.1, 0, 31, 41, "Stone_Paver")

    def age(p, c):
        x, z = p[:, 0], p[:, 2]
        mid = sm(-.25, -.05, x) * sm(.42, .30, x)
        c[:, 0] = mid * np.maximum(sm(1.3, 2.1, z), .8 * sm(.7, .12, z))
        c[:, 1] = mid * .9 * np.exp(-((z - 1.05) / .22) ** 2)
        c[:, 2] = mid * sm(.55, .12, z) * .9
        c[:, 3] = sm(.38, .44, x)
        return c
    m.paint(age, r)
    s = m.lathe([(.30 * math.cos(a), .30 * math.sin(a)) for a in np.linspace(-1.5, 1.5, 25)], (-.42, -.55, .42), "Stone_Paver", n=40)
    b = m.box((0, -.62, .06), (1.5, 1.0, .12), "Stone_Paver", bevel=.02)
    m.paint(lambda p, c: np.column_stack([c[:, 0], .8 * np.exp(-((p[:, 0] - .3) / .18) ** 2), c[:, 2], sm(.38, .44, p[:, 0])]), b)
    del s
    m.export("Swatch")


def cards():
    """Atlas cards bent like sprigs: a 4 x 4 field, one atlas cell each, 0.6 m wide."""
    m = Mesh("SM_SwCards")
    rng = np.random.default_rng(4)
    for i in range(16):
        r_, c_ = divmod(i, 4)
        n = 5
        for turn in (0, 1):
            pts, uvs = [], []
            a = rng.uniform(-.5, .5) + turn * 1.4
            for k in range(n):
                f = k / (n - 1)
                for sx in (-1, 0, 1):
                    x, y, z = sx * .3, -.12 * f * f + .05 * abs(sx), .6 * f
                    pts.append((c_ * .66 - 1 + x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a) - r_ * .02, (3 - r_) * .64 + z))
                    uvs.append(((c_ + .02 + .96 * (sx + 1) / 2) / 4, 1 - (r_ + 1) / 4 + (.01 + .98 * f) / 4))
            faces, fuv = [], []
            for k in range(n - 1):
                for j in range(2):
                    q = (k * 3 + j, k * 3 + j + 1, k * 3 + j + 4, k * 3 + j + 3)
                    faces.append(q)
                    fuv.append(np.array([uvs[t] for t in q]))
            age = rng.random()                                     # one value per card, as the trees are painted
            col = np.array([[k / (n - 1), age, .2 * (turn), 0] for k in range(n) for _ in range(3)])
            m.add(pts, faces, "Leaf_Broad", uvs=fuv, color=col, jitter=False)
    m.export("Swatch", nanite=False)


def corner():
    """A yard corner: rain-open paving, plastered wall under a tiled coping, a timber bay with lit paper, steps and a quay."""
    m = Mesh("SM_SwCorner")
    rng = np.random.default_rng(11)
    y = -7.0                                                       # paving, individually cut and tilted slabs
    while y < 0:
        d = rng.uniform(.55, .85)
        x = -5.0 + rng.uniform(-.3, 0)
        while x < 5.0:
            w = rng.uniform(.6, 1.15)
            t = rot_z(rng.normal(0, .5))
            a, b = rng.normal(0, .007, 2)
            tilt = t @ np.array([[1, 0, a], [0, 1, b], [-a, -b, 1.0]])
            r = m.box((x + w / 2, y + d / 2, -.06 + rng.normal(0, .004)), (w - .018, d - .018, .12), "Stone_Paver", tilt, .012)
            wear = .55 * math.exp(-((x + w / 2 + .6) / 1.5) ** 2) + rng.uniform(0, .15)
            m.paint(lambda p, c, q=wear: np.column_stack([
                .25 + .45 * sm(-.9, 0, p[:, 1]), np.full(len(p), q), np.where(p[:, 2] < -.02, .9, .10) + .55 * sm(-.7, 0, p[:, 1]) * (p[:, 0] < 1.2),
                sm(1.35, 1.75, p[:, 0]) * sm(-2.5, -2.1, p[:, 1])]), r)
            x += w
        y += d
    m.box((0, -3.5, -.12), (10.6, 7.2, .16), "Earth")
    # ashlar plinth and plastered wall
    x = -5.0
    while x < 1.2:
        w = min(rng.uniform(.5, .95), 1.2 - x)
        r = m.box((x + w / 2, .10, .27), (w - .008, .34, .54), "Stone_Ashlar", bevel=.018)
        m.paint(lambda p, c: np.column_stack([.75 * sm(.5, 0, p[:, 2]), .1 + 0 * p[:, 0], .75 * sm(.45, 0, p[:, 2]), 0 * p[:, 0]]), r)
        x += w
    r = quad_grid(m, -5.0, 1.2, .54, 2.95, -.02, 63, 25, "Plaster_Lime", .22)
    m.paint(lambda p, c: np.column_stack([
        np.maximum(.75 * sm(2.2, 2.95, p[:, 2]), .55 * sm(1.1, .54, p[:, 2])),
        .50 * sm(.95, .54, p[:, 2]) * (.45 + .55 * np.sin(p[:, 0] * 2.1)) + .45 * sm(.55, 0, 1.2 - p[:, 0]) * sm(1.7, .6, p[:, 2])
        + .30 * np.exp(-((p[:, 0] + 2.4) / .35) ** 2) * sm(2.0, 2.95, p[:, 2]),
        .5 * sm(.95, .54, p[:, 2]), .55 * sm(2.55, 2.95, p[:, 2])]), r)
    # coping of real tiles
    for side in (-1, 1):
        for i in range(48):
            x = -5.0 + i * .13
            for k in range(3):
                y0, z0 = .10 + side * (.06 + k * .13), 3.22 - k * .075
                ang = np.linspace(math.pi, 2 * math.pi, 7) if i % 2 else np.linspace(math.pi, 0, 7)
                rad, lift = (.075, .0) if i % 2 else (.055, .035)
                a = np.array([[x + rad * math.cos(q) + rng.normal(0, .002), y0, z0 + lift + rad * .8 * math.sin(q)] for q in ang])
                pts = np.stack([a, a + [0, side * .19, -.105]])
                if (side > 0) == (i % 2 == 1):
                    pts = pts[:, ::-1]
                r = m.grid(pts, "Tile_Roof", thickness=.012)
                m.paint(lambda p, c: np.column_stack([.2 + 0 * p[:, 0], .25 + 0 * p[:, 0], np.full(len(p), rng.uniform(0, .55)), 0 * p[:, 0]]), r)
    m.cylinder((-5.05, .10, 3.33), (1.25, .10, 3.33), .085, n=14, mat="Tile_Ridge")
    # timber bay on a stone platform, under a deep eave
    r = m.box((3.2, .6, .17), (3.9, 3.0, .34), "Stone_Step", bevel=.025)
    m.paint(lambda p, c: np.column_stack([.3 + 0 * p[:, 0], .8 * np.exp(-((p[:, 0] - 3.2) / .7) ** 2), .3 * (p[:, 2] < .1), np.full(len(p), .95)]), r)
    r = m.box((3.2, -1.08, .08), (2.4, .34, .16), "Stone_Step", bevel=.025)
    m.paint(lambda p, c: np.column_stack([.3 + 0 * p[:, 0], .85 * np.exp(-((p[:, 0] - 3.2) / .6) ** 2), .5 * (p[:, 2] < .05), np.full(len(p), .8)]), r)
    dry = lambda foot=.34: (lambda p, c: np.column_stack([.55 * sm(foot + .5, foot, p[:, 2]), .6 * np.exp(-((p[:, 2] - 1.35) / .25) ** 2),
                                                          0 * p[:, 0], np.full(len(p), .92)]))
    for x in (1.5, 3.2 - .75, 3.2 + .75, 4.9):
        m.paint(dry(), m.cylinder((x, -.55, .42), (x, -.55, 3.4), .13, .12, 18, "Timber_Dark", rings=14, bulge=.03))
        m.paint(dry(), m.lathe([(.12, .34), (.21, .36), (.22, .42), (.17, .47), (.0, .47)], (x, -.55, 0), "Stone_Ashlar", 20))
    m.paint(dry(), m.beam((1.3, -.55, 3.0), (5.1, -.55, 3.0), .14, .26, "Timber_Dark", .012))
    m.paint(dry(), m.beam((1.3, -.55, 3.45), (5.1, -.55, 3.45), .20, .16, "Timber_Dark", .012))
    for i in range(8):                                             # plank wall behind
        m.paint(dry(), m.box((1.5 + .115 + i * .115 * 1.02, .55, 1.6), (.112, .04, 2.5), "Timber_Worn", bevel=.006))
    for k, x in enumerate((3.2 - .38, 3.2 + .38, 4.45)):           # paper lattice
        w, z0, z1 = (.72, .50, 2.65) if k < 2 else (.84, 1.2, 2.5)
        r = quad_grid(m, x - w / 2, x + w / 2, z0, z1, .58, 9, 17, "Paper_Window", .003)
        m.paint(lambda p, c: np.column_stack([.4 * sm(.9, .5, p[:, 2]), 0 * p[:, 0], 0 * p[:, 0], np.full(len(p), .95)]), r)
        for q in np.linspace(x - w / 2, x + w / 2, 7):
            m.paint(dry(), m.box((q, .55, (z0 + z1) / 2), (.018, .03, z1 - z0), "Timber_Dark", bevel=.003))
        for q in np.linspace(z0, z1, 12):
            m.paint(dry(), m.box((x, .55, q), (w, .026, .016), "Timber_Dark", bevel=.003))
    m.paint(dry(), m.box((4.45, .56, .77), (.9, .06, .84), "Timber_Lacquer", bevel=.01))
    for i in range(30):                                            # eave
        x = 1.25 + i * .137
        for k in range(9):
            ang = np.linspace(math.pi, 2 * math.pi, 7) if i % 2 else np.linspace(math.pi, 0, 7)
            rad, lift = (.078, 0) if i % 2 else (.058, .036)
            y0, z0 = 1.0 - k * .30, 4.35 - k * .115
            a = np.array([[x + rad * math.cos(q), y0, z0 + lift + rad * .8 * math.sin(q)] for q in ang])
            pts = np.stack([a, a + [0, -.36, -.150]])
            if i % 2 == 0:
                pts = pts[:, ::-1]
            r = m.grid(pts, "Tile_Roof", thickness=.012)
            m.paint(lambda p, c: np.column_stack([.15 + 0 * p[:, 0], .3 + 0 * p[:, 0], np.full(len(p), rng.uniform(0, .5)), 0 * p[:, 0]]), r)
    r = m.box((3.2, -.5, 3.70), (4.0, 2.9, .03), "Timber_Dark", np.array([[1, 0, 0], [0, .934, .358], [0, -.358, .934]]).T)
    m.paint(lambda p, c: np.column_stack([.4 + 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0] + 1]), r)
    for i in range(10):
        m.paint(lambda p, c: np.column_stack([.3 + 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0] + 1]),
                m.beam((1.4 + i * .4, .9, 4.10), (1.4 + i * .4, -1.75, 3.10), .07, .09, "Timber_Dark", .008))
    # lanterns, a cloth curtain, jars and a bench of goods
    for x, mat in ((1.95, "Paper_Lantern_Red"), (4.45, "Paper_Lantern")):
        prof = [(.05, -.20), (.13, -.17), (.185, -.09), (.20, 0), (.185, .09), (.13, .17), (.05, .20)]
        m.paint(lambda p, c: np.column_stack([.15 + 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0], 0 * p[:, 0] + .9]), m.lathe(prof, (x, -.95, 2.45), mat, 28))
        for z in (-.21, .21):
            m.lathe([(.0, z - .012), (.058, z - .012), (.058, z + .012), (0, z + .012)], (x, -.95, 2.45), "Timber_Dark", 16, (0, 0, 0, 1))
        m.cylinder((x, -.95, 2.66), (x, -.95, 3.15), .008, n=6, mat="Rope", color=(0, 0, 0, 1))
    xs, zs = np.linspace(-.6, .6, 25), np.linspace(1.15, 2.85, 18)
    p = np.array([[[1.98 * 0 + 3.2 + x * 0 - 1.05 + x * .55, -.42 + .035 * math.sin(x * 17) * (2.9 - z), z] for x in xs] for z in zs])
    r = m.grid(p, "Cloth_Indigo")
    m.paint(lambda p, c: np.column_stack([.2 + 0 * p[:, 0], .2 + 0 * p[:, 0], sm(2.85, 1.15, p[:, 2]), 0 * p[:, 0] + .9]), r)
    jar = [(.10, 0), (.17, .06), (.21, .20), (.19, .34), (.11, .42), (.12, .46), (.10, .46)]
    m.lathe(jar, (4.2, -.95, .34), "Ceramic_Brown", 28, (.2, .2, 0, .8))
    m.lathe([(a * .6, b * .6) for a, b in jar], (4.6, -1.0, .34), "Ceramic_Celadon", 24, (.05, 0, 0, .8))
    m.lathe([(.17, 0), (.20, .16), (.22, .30), (.20, .30)], (1.75, .1, .34), "Wicker", 24, (.2, .2, 0, 1))
    m.lathe([(.0, .27), (.205, .27)][::-1], (1.75, .1, .34), "Food_Mixed", 24, (0, 0, 0, 1))
    # rubble return wall down to the water, tidal mud, gravel and turf strips in front
    ys, zs = np.linspace(-7.0, -13.0, 40), np.linspace(-2.0, .3, 24)
    p = np.array([[[-5.0 + .06 * math.sin(y * 3), y, z] for y in ys[::-1]] for z in zs])
    r = m.grid(p[:, ::-1], "Stone_Rubble", thickness=.3)
    m.paint(lambda p, c: np.column_stack([.3 + 0 * p[:, 0], 0 * p[:, 0], .35 + 0 * p[:, 0], 0 * p[:, 0]]), r)
    for (x0, x1, mat, k) in ((-5, -1.6, "Mud_Tidal", .40), (-1.6, 1.8, "Gravel", .30), (1.8, 5.2, "Turf", .22)):
        xs, ys = np.linspace(x0, x1, 24), np.linspace(-13, -7, 40)
        p = np.array([[[x, y, -.12 + (y + 7) * k * .75 + .04 * math.sin(x * 2 + y)] for x in xs] for y in ys])
        m.grid(p, mat, thickness=.1)
    m.export("Swatch")


def ground():
    """Flat 20 x 20 m sheet with clean vertex colour. Engine planes carry none, which Unreal reads as fully painted."""
    m = Mesh("SM_SwGround")
    a = np.linspace(-10, 10, 21)
    m.grid(np.array([[[x, y, 0] for x in a] for y in a]), "Earth")
    m.export("Swatch")


def blend():
    """Soil sheet painted as the terrain is: gravel to the left, turf to the right, earth between, with wandering edges."""
    m = Mesh("SM_SwBlend")
    a = np.linspace(-8, 8, 41)
    p = np.array([[[x, y, 0] for x in a] for y in a])
    x = p[..., 0].ravel() + .8 * np.sin(p[..., 1].ravel() * .9) + .3 * np.sin(p[..., 1].ravel() * 2.7)
    m.grid(p, "Earth", color=np.stack([0 * x, sm(-1.4, -2.8, x), sm(.8, 2.4, x), 0 * x], 1))
    m.export("Swatch")


kit()
cards()
ground()
blend()
corner()
print("SWATCH MESHES OK")
