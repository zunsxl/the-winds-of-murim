"""Works: galleries, the cargo hoist, the scale, sling gear, awnings, the rill and its well, landing lamps."""
from __future__ import annotations

import json

from tools.shuangjin.arch import roofs
from tools.shuangjin.arch.geo import plate as carved_plate
from tools.shuangjin.infra.kit import *  # noqa: F401,F403

HOIST = dict(at=(41.4, 225.7), toward=(-1.0, -.25))
SCALE = (166.6, 86.4)
WELL = (361.6, 154.6)
WELL_WATER = -1.7  # 2.5 m below the rim
LAMPS = ((197.73, 380.19), (193.50, 376.20))  # either side of the bank walk where it leaves the high street


def truss(m, ax, y, x0, x1, plate, rise, over, shelter=.95):
    """Tie beam on two posts, king post and struts. Ends project as worn tenons."""
    m.beam(ax(x0 - over, y, plate - .17), ax(x1 + over, y, plate - .17), .20, .27, "Timber_Dark", .016, (.18, .1, 0, shelter))
    mid = (x0 + x1) / 2
    m.beam(ax(mid, y, plate), ax(mid, y, plate + rise - .16), .16, .16, "Timber_Dark", .012, (.25, .05, 0, 1))
    for s in (-1, 1):
        m.beam(ax(mid + s * .06, y, plate + rise * .28), ax(mid + s * (x1 - x0) * .30, y, plate + rise * .52), .10, .12, "Timber_Dark", .01, (.25, .05, 0, 1))
        for q in (.055, -.055):
            m.cylinder(ax((x0 if s < 0 else x1), y - .125, plate - .17 + q), ax((x0 if s < 0 else x1), y + .125, plate - .17 + q), .014, .014, 6, "Timber_Worn", color=(.1, .4, 0, shelter))


def drip_drain(m, point, start, end, half, rng):
    """A dished stone strip on the paving, below a tile lip. point(u) is the invert, u in metres along the eave.

    The flags are laid across the whole gallery, so a channel cut below them would be hidden by its own floor."""
    profile = [(-half, -.12), (half, -.12), (half, .020), (half - .006, .026), (half - .016, .026), (half * .48, 0),
               (-half * .48, 0), (-half + .016, .026), (-half + .006, .026), (-half, .020)]
    u = start
    while u < end - .02:
        k = min(rng.uniform(.8, 1.4), end - u)
        if end - u - k < .4:
            k = end - u
        m.sweep(profile, [point(u + .005), point(u + k - .005)], "Stone_Step", color=(.5 + rng.uniform(-.1, .1), .12, .4, 0))
        u += k


def cambered_beam(m, ax, y, half, width, soffit, back, shelter=.95, *, shoulder=None):
    """One curved beam from post to post, its back cut to the roof slope. soffit(x) and back(x) are heights across the walk."""
    b = .014
    xs = np.linspace(-half, half, 25)
    if shoulder is not None:
        # Start the fall to the post exactly at the shoulder. A chord across it cuts into the lane.
        i = np.searchsorted(xs, shoulder)
        xs[i], xs[-1 - i] = shoulder, -shoulder
    ring = []
    for x in xs:
        lo, hi, w = float(soffit(x)), float(back(x)), width / 2
        ring.append(ax(np.full(8, x), y + np.array([-w + b, w - b, w, w, w - b, -w + b, -w, -w]),
                       np.array([lo, lo, lo + b, hi - b, hi, hi, hi - b, lo + b])))
    v, n = np.concatenate(ring), len(xs)
    f = [(k * 8 + q, k * 8 + (q + 1) % 8, k * 8 + 8 + (q + 1) % 8, k * 8 + 8 + q) for k in range(n - 1) for q in range(8)]
    f += [tuple(range(7, -1, -1)), tuple(range(8 * n - 8, 8 * n))]
    p = v[list(f[0])]
    if np.cross(p[1] - p[0], p[2] - p[0])[2] > 0:  # the first strip is the soffit and has to face down
        f = [q[::-1] for q in f]
    m.add(v, f, "Timber_Dark", color=(.18, .1, 0, shelter), grain=ax.f)


WEST_PITCH = 15.0


class WestWalkRoof(roofs.Roof):
    def _purlins(self, m):
        # Plane a flat on the underside of the two low purlins. The upper bearing and roof stay put.
        # At 35 mm above the rafter datum the timber clears even the crown of the paving at the turn.
        first = len(m.v)
        super()._purlins(m)
        for p in m.v[first:]:
            p[:, 2] = np.maximum(p[:, 2], .035)


def gallery_bracket(m, origin, direction, reach, drop):
    """Stepped timber knee. A cutaway arc leaves light below the beam and a through peg locks each end."""
    side = np.cross(direction, st.UP)
    basis = np.stack([direction, st.UP, side], axis=1)
    profile = np.array([(.045, .01), (.045, -.98), (.14, -.98), (.17, -.87), (.17, -.75), (.23, -.70),
                        (.29, -.55), (.38, -.43), (.50, -.34), (.66, -.29), (.75, -.29), (.78, -.19),
                        (.94, -.16), (1., -.09), (1., .01)]) * (reach, drop)
    carved_plate(m, profile, .134, basis, origin, "Timber_Dark", .009, (.19, .11, .02, .9))
    for u, v in ((.125, -.64), (.71, -.12)):
        p = origin + u * reach * direction + v * drop * st.UP
        m.cylinder(p - side * .086, p + side * .086, .022, .022, 9, "Timber_Worn", color=(.18, .48, .02, .92))


def west_walk():
    """Ten posts either side of three clear metres. Open framing, no wall: the slip screen stands behind it."""
    m = Mesh("SM_WestWalkGallery")
    rng = np.random.default_rng(280)
    ax = Axis(280.0, 247.0, 0, 1)  # x runs south, y to the east
    # local: along = south, across = +y is left of travel = east
    ys = np.linspace(.35, 17.65, 5)  # equal 4.33 m bays: the gate falls in the third, and the moon opening shows between posts
    # The drawing allows 4 m from the floor to the ridge. A tie beam under that roof hangs at 2.56 m, so there is none:
    # a cambered beam takes the place of the rafter at each bay line and the purlins are housed in its sides.
    wall = 13.19  # underside of the rafters over the eave beams
    slope = math.tan(math.radians(WEST_PITCH))
    under = lambda x: wall + (1.74 - abs(x)) * slope  # noqa: E731
    plate = wall - .085  # centre of the eave beam
    for index, x in enumerate(ys):
        for s in (-1, 1):
            post(m, ax(x, s * 1.70, 10.0), plate - 10.0, .18, "Timber_Dark", True, ax.r, wear=.4, shelter=.85)
            # Lift the two knees over the bend to clear a load and keep the sight of the round opening.
            for q in (-1, 1):
                if 0 <= index + q < len(ys):
                    opening = min(index, index + q) == 2
                    gallery_bracket(m, ax(x, s * 1.70, plate - .09), ax.f * q,
                                    .73 if opening else .98, .30 if opening else .74)
            m.box(ax(x, s * 1.70, plate - .155), (.28, .26, .16), "Timber_Dark", ax.r, .014, (.16, .16, .03, .91))
    shoulder = 1.52  # over the inner edge of the bearing block, 20 mm outside the clear walk
    for x in ys:
        c = Axis(280.0, 247.0 + x, 1, 0)
        cambered_beam(m, c, 0, 1.90, .16,
                      lambda q: 13.215 + .17 * (1 - min(1., abs(q) / 1.5) ** 2) - .9 * max(0., abs(q) - shoulder),
                      lambda q: under(q) + .085, shoulder=shoulder)
        for s in (-1, 1):  # a bearing block on each post, clear of the 3 m walk
            m.box(c(s * 1.615, 0, plate - .13), (.19, .15, .20), "Timber_Dark", c.r, .02, (.18, .1, 0, .95))
            for q in (.035, -.035):
                m.cylinder(c(s * (1.70 + q), -.10, plate + .02), c(s * (1.70 + q), .10, plate + .02), .012, .012, 6, "Timber_Worn", color=(.1, .4, 0, .95))
    for s in (-1, 1):
        m.beam(ax(.20, s * 1.70, plate), ax(17.80, s * 1.70, plate), .17, .18, "Timber_Dark", .014, (.18, .06, 0, .9))
        # low bench rail on the water side only, broken for the two openings
        if s < 0:
            for a, b in zip(ys, ys[1:]):
                if 8 < a < 12:
                    continue
                # The seat is over four metres long. Tenon the ends into the posts and take its centre on a foot.
                for x, q in ((a, 1), (b, -1)):
                    m.box(ax(x + q * .14, s * 1.70, 10.36), (.36, .24, .10), "Timber_Dark", ax.r, .012, (.19, .24, .04, .81))
                m.box(ax((a + b) / 2, s * 1.70, 10.18), (.21, .235, .45), "Stone_Step", ax.r, .021, (.29, .21, .1, .84))
                m.beam(ax(a + .1, s * 1.68, 10.43), ax(b - .1, s * 1.71, 10.43), .30, .055, "Timber_Worn", .012, (.1, .75, 0, .85))
                m.beam(ax(a + .1, s * 1.70, 10.86), ax(b - .1, s * 1.70, 10.86), .07, .08, "Timber_Worn", .015, (.1, .6, 0, .85))
                for k in np.linspace(a + .5, b - .5, 6):
                    m.beam(ax(k, s * 1.70, 10.45), ax(k, s * 1.72, 10.84), .045, .035, "Timber_Dark", .006, (.2, .15, 0, .85))
    r = Mesh("wwr")
    # Set both gable ends back 18 cm, clearing the court wall coping and keeping the finials inside S247-265.
    # The east lip drips on the walk's side of E282, off the practice floor.
    half = 9.0 - .18 - .12  # the gable overhang adds 12 cm at each end
    WestWalkRoof(-1.74, 1.74, -half, half, 0, form="gable", axis="y", over={"E": .18, "W": .28, "N": .12, "S": .12}, pitch=WEST_PITCH, curve=.0, lift=.02, sag=.01, ridge_h=.12, row=.27, course=.33,
                 age=.55, moss=.6, exposed=True, seed="westwalk").build(r)
    m.merge(r, P(280.0, 256.0, wall), 0)
    for s in (-1, 1):
        # Below the drip of each lip. The invert clears the flags and falls from the gate to the open ends.
        # Leave the open bay and all four metres of ST-26 clear at S259.
        for start, end in ((.05, ys[2]), (14., 17.95)):
            drip_drain(m, lambda u, y=1.93 if s > 0 else -2.03: ax(u, y, 10.015 + .002 * min(u, 18. - u)), start, end, .05 if s > 0 else .08, rng)  # noqa: B023
    st.tint(m, 0, weather(False, .05, 101, grime=.08))
    m.hull_box(P(280, 256, wall + .37), (3.6, 17.64, .5))
    save(m.name, "Works", m, collision="complex")
    top = max(float(np.vstack(m.v)[:, 2].max()), 0)
    print(f"[infra] west walk ridge +{top:.2f}")
    return m.name


GALLERY_POSTS = (206.55, 210.6, 214.8, 219.2, 223.5, 230.6, 235.2, 239.9, 246.35)


def tea_gallery(height):
    """Three roofs stepping down from the teahouse to the court. Wide bays over the lanes at S227 and S243."""
    m = Mesh("SM_TeaGallery")
    rng = np.random.default_rng(292)
    cx, half = 292.5, 2.32
    floor = lambda s: 10.8 - .8 * np.clip((np.asarray(s, float) - 206) / 41.0, 0, 1)  # noqa: E731
    fl = lambda s: float(max(height(cx - 1.6, s), height(cx + 1.6, s), height(cx, s)))  # noqa: E731
    groups = ((204.05, (0, 1, 2, 3), 221.2), (221.2, (4, 5), 232.8), (232.8, (6, 7, 8), 246.95))
    for g, (s0, ids, s1) in enumerate(groups):
        top_floor = max(fl(s) for s in np.linspace(max(204.8, s0), min(s1, 246.6), 12))
        plate = top_floor + 3.42 + .32
        posts = [GALLERY_POSTS[i] for i in ids]
        for s in posts:
            c = Axis(cx, s, 1, 0)
            z = fl(s)
            for q in (-1, 1):
                base = float(height(cx + q * half, s))
                post(m, c(q * half, 0, base), plate - base - .3, .24, "Timber_Dark", True, c.r, wear=.4, shoe_h=.30, shelter=.85)
                m.hull_box(c(q * half, 0, (base + plate) / 2), (.26, .26, plate - base), c.r)
            truss(m, c, 0, -half, half, plate, 1.02, .28)
        deep = .36 if g != 1 else .46
        for q in (-1, 1):
            x = cx + q * half
            m.beam(P(x, s0 + .05, plate + .02), P(x, s1 - .05, plate + .02), .20, .20, "Timber_Dark", .015, (.18, .06, 0, .9))
            for a, b in zip(posts, posts[1:]):
                span = b - a
                if span > 5.5:  # doubled beam over a lane, carried on deep corbels
                    m.beam(P(x, a, plate - .20), P(x, b, plate - .20), .18, .26, "Timber_Dark", .015, (.18, .06, 0, .9))
                reach = min(.85, span * .2)
                for u, d in ((a, 1), (b, -1)):
                    m.beam(P(x, u + d * .08, plate - 1.0), P(x, u + d * reach, plate - (.32 if span > 5.5 else .10)), .10, .13, "Timber_Dark", .012, (.2, .06, 0, .9))
        r = Mesh(f"tgr{g}")
        L = s1 - s0
        n_over = .02 if g == 0 else .16
        roofs.Roof(-half - .04, half + .04, -L / 2 + .16, L / 2 - .16, 0, form="gable", axis="y", over={"E": .60, "W": .60, "N": n_over, "S": .20}, pitch=16.5, curve=.2, lift=.08, sag=.03, ridge_h=.13,
                   row=.29, course=.35, age=.5, moss=.45, exposed=True, seed=f"tea{g}").build(r)
        m.merge(r, P(cx, (s0 + s1) / 2, plate + .08), 0)
        m.hull_box(P(cx, (s0 + s1) / 2, plate + .7), (5.6, L, .5))
    # drip drains each side, open where lanes cross. They fall with the floor.
    for q in (-1, 1):
        e = cx + q * 2.975
        for a, b in ((206.0, 224.3), (230.2, 240.4), (245.9, 246.9)):
            drip_drain(m, lambda x, e=e: P(e, x, float(height(e, x)) + .015), a, b, .09, rng)
    st.tint(m, 0, weather(False, .05, 103, grime=.08))
    save(m.name, "Works", m, collision="complex")
    print(f"[infra] tea gallery ridge +{float(np.vstack(m.v)[:, 2].max()):.2f}")
    return m.name


def block(m, c, r=.17, t=.12, ax=(0, 1, 0)):
    """Rope block: cheeks, sheave and pin."""
    a = np.asarray(ax, float)
    c = np.asarray(c, float)
    m.cylinder(c - a * t * .28, c + a * t * .28, r * .8, r * .8, 14, "Timber_Worn", color=(.3, .5, 0, 0))
    for s in (-1, 1):
        m.cylinder(c + a * s * t * .36, c + a * s * t * .62, r, r * .9, 12, "Timber_Dark", color=(.3, .25, 0, 0))
    m.cylinder(c - a * t * .8, c + a * t * .8, .026, .026, 8, "Iron", color=(.6, .4, 0, 0))


def _hoist_legs(m, ax, g, head):
    """Three legs on dressed footings. Returns their (base, tip)."""
    feet = [(1.6, 3.4), (1.6, -3.4), (-6.6, 0.0)]
    legs = []
    for i, (x, y) in enumerate(feet):
        base = ax(x, y, g + .42)
        side = (.34 if y > 0 else -.34) if y else 0
        tip = ax(head[0] + (.72 if i < 2 else .35), -side * 1.9, head[2] + (1.25 if i < 2 else .55))
        d = tip - base
        n = 9
        pts = np.array([base + d * k / (n - 1) for k in range(n)]) + st.fbm(np.array([[k * .7, i * 5.0, 0] for k in range(n)]), 1, 4)[:, None] * np.array([.05, .05, 0])
        a = np.linspace(0, 2 * math.pi, 14, endpoint=False)
        r0 = .33 if i < 2 else .27
        prof = np.stack([np.cos(a), np.sin(a)], 1) * r0 * (1 + .04 * np.sin(a * 3 + i))[:, None]
        m.sweep(prof, pts, "Timber_Dark", color=(.25, .12, .03, 0), scale=lambda t: 1.0 - .34 * t)
        legs.append((base, tip))
        f = ax(x, y, g)
        rot = ax.r
        # dressed foot block, iron shoe, wedge
        m.box(f + (0, 0, .12), (1.15, 1.15, .62), "Stone_Ashlar", rot, .05, (.4, .15, .2, 0))
        m.box(f + (0, 0, .47), (.72, .72, .16), "Stone_Step", rot, .03, (.4, .3, .1, 0))
        for k in (0.35, 0.62, .95):
            q = base + d / np.linalg.norm(d) * k
            m.lathe([(r0 * 1.0, -.045), (r0 * 1.10, -.04), (r0 * 1.10, .04), (r0 * 1.0, .045)], q, "Iron", 16, (.7, .15, 0, 0))
        m.hull_points([p + ax.r @ np.array([sx, sy, 0]) for p in (f - (0, 0, .3), f + (0, 0, .6)) for sx in (-.6, .6) for sy in (-.6, .6)])
        m.hull_points([base + d * t + ax.r @ np.array([sx, sy, 0]) for t in (0, .3) for sx in (-.27, .27) for sy in (-.27, .27)])
    return legs


def _hoist_head(m, ax, head):
    """Lashings where the legs cross and the iron yoke. Returns the crown and the place of the block that hangs there."""
    crown = ax(head[0], 0, head[2])
    for dz in (-.10, .10, .28):
        coil(m, crown + (0, 0, dz - .15), .52, 3, .035)
    m.beam(crown - ax.l * .62 + (0, 0, -.32), crown + ax.l * .62 + (0, 0, -.32), .18, .20, "Timber_Dark", .015, (.3, .2, 0, 0))
    hook = ax(head[0] + .25, 0, head[2] - 1.05)
    links = [crown + ax.f * .25 + (0, 0, -.42 - .13 * k) for k in range(5)]
    for k, p in enumerate(links):
        t = np.linspace(0, 2 * math.pi, 13)
        u = ax.l if k % 2 else ax.f
        rope(m, p + np.outer(np.cos(t) * .055, u) + np.outer(np.sin(t) * .095, st.UP), .019, "Iron", color=(.6, .3, 0, 0))
    block(m, hook, .26, .22, ax.l)
    return crown, hook


def _windlass(m, ax, g, z):
    """The drum between the back leg and the frame. z is the height of its axle."""
    for y in (-.95, .95):
        m.box(ax(-2.6, y, g + .72), (.26, .22, 1.5), "Timber_Dark", ax.r, .02, (.3, .3, .03, 0), (0, 0, 1))
        for s in (-1, 1):
            m.beam(ax(-2.6 + s * .10, y, g + 1.1), ax(-2.6 + s * .95, y, g + .12), .14, .14, "Timber_Dark", .012, (.3, .12, .03, 0))
        m.beam(ax(-3.7, y, g + .10), ax(-1.5, y, g + .10), .24, .20, "Timber_Dark", .015, (.45, .2, .1, 0))
        m.hull_box(ax(-2.6, y, g + .7), (1.4, .3, 1.5), ax.r)
    m.cylinder(ax(-2.6, -1.35, z), ax(-2.6, 1.35, z), .21, .21, 14, "Timber_Worn", color=(.2, .55, 0, 0))
    a = np.linspace(0, 2 * math.pi * 11, 150)
    rope(m, ax(-2.6 + .24 * np.cos(a), -.58 + a * .0155, z + .24 * np.sin(a)), .030)
    for y in (-1.24, 1.24):
        for q in (.5, .5 + math.pi / 2):
            v = ax.r @ np.array([math.cos(q), 0, math.sin(q)])
            m.cylinder(ax(-2.6, y, z) - v * .85, ax(-2.6, y, z) + v * .85, .033, .028, 8, "Timber_Worn", color=(.1, .75, 0, 0))


def _hoist_falls(m, ax, g, z, hook, low, lead):
    """The ropes from the upper block to the load at low and by way of lead and the snatch block to the drum at z."""
    for s in (-.20, .20):
        rope(m, [hook + ax.f * s, low + ax.f * s * .8], .024)
    snatch = ax(-5.5, 0, g + 1.15)
    rope(m, [hook + ax.f * -.24 + (0, 0, .12), lead], .024)
    rope(m, sag(lead, snatch + (0, 0, .12), .10, 14), .024)
    rope(m, [snatch + (0, 0, -.12), ax(-2.8, .35, z - .12)], .024)
    block(m, snatch, .16, .14, ax.l)


def _guy_lines(m, ax, g, crown):
    """Guy lines to ring bolts, so the head cannot swing."""
    for y in (5.8, -5.8):
        e = ax(-1.5, y, g + .08)
        rope(m, sag(crown + (0, 0, .2), e + (0, 0, .25), .35, 16), .021)
        m.box(e, (.42, .42, .30), "Stone_Ashlar", ax.r, .03, (.35, .3, .1, 0))
        t = np.linspace(0, 2 * math.pi, 15)
        rope(m, e + (0, 0, .24) + np.outer(np.cos(t) * .10, ax.f) + np.outer(np.sin(t) * .10, st.UP), .017, "Iron", color=(.7, .4, 0, 0))


def _hoist_load(rng):
    """The load itself, hung by its hook so the engine may swing it."""
    q = Mesh("SM_HoistLoad")
    block(q, (0, 0, 0), .22, .20)
    hk = np.array([(0, 0, -.2), (0, 0, -.42), (.09, 0, -.55), (.02, 0, -.68), (-.09, 0, -.60)])
    rope(q, hk, .03, "Iron", color=(.5, .5, 0, 0))
    s, h, z0 = .82, 1.25, -1.95 - .55
    for x in (-1, 1):
        for y in (-1, 1):
            rope(q, sag((0, 0, -.62), (x * s * .98, y * s * .98, z0 + h + .02), .02, 5), .020)
            rope(q, [(x * s * 1.02, y * s * 1.02, z0 + h), (x * s * 1.02, y * s * 1.02, z0 - .02), (x * s * .2, y * s * .2, z0 - .05)], .020)
            q.box((x * s * .93, y * s * .93, z0 + h / 2), (.10, .10, h), "Timber_Dark", 0, .01, (.2, .3, 0, 0), (0, 0, 1))
    for k in range(5):
        for a in range(4):
            r = rot_z(90 * a)
            q.box(r @ np.array([0, -s, z0 + .13 + k * .25]), (2 * s - .02, .035, .21), "Timber_Worn", 90 * a, .008, (.2 + rng.uniform(-.1, .12), .25, 0, 0))
    q.box((0, 0, z0 + .03), (2 * s, 2 * s, .05), "Timber_Worn", 0, .01, (.3, .1, 0, 0))
    for y in (-.5, 0, .5):
        q.box((0, y, z0 + h + .02), (2 * s + .04, .46, .045), "Timber_Worn", 0, .01, (.15, .3, 0, 0))
    for zz in (.38, .92):
        t = [(-s - .03, -s - .03), (s + .03, -s - .03), (s + .03, s + .03), (-s - .03, s + .03), (-s - .03, -s - .03)]
        rope(q, [(x, y, z0 + zz) for x, y in t], .015)
    # tag line trailing to the quay
    rope(q, sag((-s, -s, z0 + .1), (-3.0, -1.4, -4.9), .4, 12), .014)
    q.hull_box((0, 0, z0 + h / 2), (2 * s, 2 * s, h))
    st.tint(q, 0, weather(False, .05, 113, grime=.12))
    save(q.name, "Works", q, collision="hulls")


def hoist():
    """The city's crane: two raking legs crossed at the head, one long back leg, a drum windlass and the hanging load."""
    m = Mesh("SM_CargoHoist")
    rng = np.random.default_rng(227)
    ax = Axis(*HOIST["at"], *HOIST["toward"])  # x toward the water, y left
    g = 2.0
    H = 13.4
    head = np.array([5.6, 0, g + H])
    legs = _hoist_legs(m, ax, g, head)
    at = lambda i, t: legs[i][0] + (legs[i][1] - legs[i][0]) * t  # noqa: E731
    # timber landing mat under the hook, so loads never crack the slabs
    planks(m, ax, -.4, 3.7, -2.6, 2.6, g + .085, rng, (.22, .34), .07, "Timber_Worn", across=False, overhang=.12, wear=lambda x, y: .4 * np.exp(-((x - 1.8) / 1.4) ** 2), color=(.3, .2, .04, 0))
    m.hull_box(ax(1.65, 0, g + .045), (4.2, 5.3, .08), ax.r)
    # crossbars between the front legs, pegged and lashed
    for t, w in ((.17, .24), (.42, .21), (.66, .18)):
        a, b = at(0, t), at(1, t)
        d = (b - a) / np.linalg.norm(b - a)
        m.beam(a - d * .55, b + d * .55, w, w * 1.15, "Timber_Dark", .02, (.25, .15, .02, 0))
        for p in (a, b):
            lash(m, p, d, .26, rng)
    m.beam(at(0, .19), at(1, .41), .13, .15, "Timber_Dark", .012, (.25, .1, .02, 0))
    m.beam(at(1, .19), at(0, .41), .13, .15, "Timber_Dark", .012, (.25, .1, .02, 0))
    # ladder pegs up the back leg
    d2 = (legs[2][1] - legs[2][0]) / np.linalg.norm(legs[2][1] - legs[2][0])
    for k in np.arange(1.0, 13.5, .42):
        q = legs[2][0] + d2 * k
        m.cylinder(q - ax.l * .40, q + ax.l * .40, .026, .024, 7, "Timber_Worn", color=(.1, .65, 0, 0))
    crown, hook = _hoist_head(m, ax, head)
    z = g + 1.05
    _windlass(m, ax, g, z)
    load = ax(head[0] + .25, 0, g + 5.1)
    # falls: two parts between blocks, one to a snatch block at the back foot, then the drum
    low = load + (0, 0, 1.95)
    _hoist_falls(m, ax, g, z, hook, low, at(2, .93) - (0, 0, .3))
    _guy_lines(m, ax, g, crown)
    st.tint(m, 0, weather(False, .12, 111, grime=.15))
    save(m.name, "Works", m, collision="hulls")
    _hoist_load(rng)
    return [low[0] + 225, 275 - low[1], low[2], ax.yaw + 11]


def lash(m, p, d, r, rng):
    """Turns of rope round a crossing."""
    a = np.linspace(0, 2 * math.pi * 4, 48)
    u = np.cross(d, st.UP)
    u /= np.linalg.norm(u)
    w = np.cross(u, d)
    rope(m, p + np.outer(np.cos(a) * r, u) + np.outer(np.sin(a) * r, w) + np.outer((a / a[-1] - .5) * .22, d), .024, color=(.35, .15, .05, 0))


def scale(height):
    """Covered steelyard in the inspection yard. Two carriers can stand a bale on the pan without leaving cover."""
    m = Mesh("SM_WeighingScale")
    rng = np.random.default_rng(166)
    half, plate = 2.3, 4.0
    for x in (-half, half):
        for y in (-half, half):
            post(m, (x, y, 0), plate - .1, .26, "Timber_Dark", True, 0.0, wear=.45, shoe_h=.34, shelter=.8)
            m.hull_box((x, y, 2), (.3, .3, 4))
            for ex, ey in ((-math.copysign(1, x), 0), (0, -math.copysign(1, y))):
                m.beam((x + ex * .1, y + ey * .1, plate - 1.0), (x + ex * .85, y + ey * .85, plate - .12), .11, .14, "Timber_Dark", .012, (.2, .06, 0, .9))
    for s in (-half, half):
        m.beam((-half - .35, s, plate + .02), (half + .35, s, plate + .02), .22, .30, "Timber_Dark", .016, (.18, .08, 0, .9))
        m.beam((s, -half - .35, plate + .22), (s, half + .35, plate + .22), .20, .24, "Timber_Dark", .016, (.18, .08, 0, .9))
    m.beam((-half, 0, plate + .32), (half, 0, plate + .32), .30, .40, "Timber_Dark", .02, (.2, .08, 0, 1))
    r = roofs.Roof(-half - .02, half + .02, -half, half, plate + .34, form="halfhip", axis="x", over=1.0, pitch=29, curve=.34, lift=.26, sag=.02, age=.45, moss=.4, exposed=True, tiers=2,
                   ridge_kind="curl", seed="scale")
    r.build(m)
    # steelyard: iron-bound beam hung off centre, pan on chains, sliding stone
    fz = plate - .95
    m.cylinder((-.55, 0, plate + .2), (-.55, 0, fz + .12), .024, .024, 8, "Iron", color=(.4, .5, 0, 1))
    m.box((-.55, 0, fz + .06), (.09, .16, .30), "Iron", 0, .01, (.5, .5, 0, 1))
    tilt = math.radians(3.2)
    q = lambda x: np.array([-.55 + x * math.cos(tilt), 0, fz + x * math.sin(tilt)])  # noqa: E731
    m.beam(q(-1.0), q(2.75), .085, .13, "Timber_Lacquer", .015, (.1, .5, 0, 1))
    for x in np.arange(.25, 2.7, .16):
        m.box(q(x) + (0, -.044, .02), (.008, .006, .06), "Bronze", np.eye(3), 0, (.1, .8, 0, 1))
    for x in (-1.0, -.86, .12, 2.68):
        m.box(q(x), (.05, .10, .15), "Bronze", rot_z(0), .006, (.3, .5, 0, 1))
    pan = np.array([-1.5, 0, .30])
    m.box(pan, (1.35, 1.35, .09), "Timber_Worn", 0, .015, (.25, .7, 0, 1))
    for y in (-.55, .55):
        m.box(pan + (0, y, -.07), (1.45, .10, .07), "Iron", 0, .008, (.6, .4, 0, 1))
    for x in (-.62, .62):
        for y in (-.62, .62):
            rope(m, [q(-.93) - (0, 0, .28), pan + (x, y, .04)], .014, "Iron", color=(.5, .5, 0, 1))
    rope(m, [q(-.93), q(-.93) - (0, 0, .3)], .02, "Iron", color=(.5, .5, 0, 1))
    c = q(1.42)
    rope(m, [c + (0, 0, .09), c - (0, 0, .50)], .013, "Rope", color=(.2, .3, 0, 1))
    m.lathe([(.001, -.30), (.12, -.29), (.16, -.20), (.165, -.05), (.12, .05), (.05, .09), (.05, .14), (.001, .15)], c - (0, 0, .64), "Stone_Ashlar", 14, (.2, .6, 0, 1))
    # tally shelf with spare weights, low stone sill for porters
    for y in (1.55,):
        m.box((1.25, y, .86), (1.5, .46, .06), "Timber_Worn", 0, .012, (.12, .6, 0, 1))
        for x in (.62, 1.88):
            m.box((x, y, .43), (.09, .40, .84), "Timber_Dark", 0, .01, (.3, .2, 0, 1), (0, 0, 1))
        for i, x in enumerate((.72, .98, 1.20, 1.38)):
            s = .13 - .022 * i
            m.lathe([(s, 0), (s, s * 1.2), (s * .7, s * 1.5), (.001, s * 1.5)], (x, y, .89), "Iron", 12, (.3, .6, 0, 1))
            t = np.linspace(0, math.pi, 7)
            rope(m, np.stack([x + np.cos(t) * s * .55, np.full(7, y), .89 + s * 1.45 + np.sin(t) * s * .7], 1), .010, "Iron", color=(.3, .7, 0, 1))
    st.tint(m, 0, weather(False, .04, 121, grime=.08))
    save(m.name, "Works", m, collision="hulls")


def yard_gear():
    """Small repeated pieces for the wharf yards."""
    rng = np.random.default_rng(88)
    m = Mesh("SM_SlingRack")  # nets, slings and spreader bars on a drying frame
    for x in (-1.5, 1.5):
        for s in (-1, 1):
            m.beam((x, s * .55, 0), (x, 0, 2.15), .11, .11, "Timber_Dark", .01, (.25, .15, .03, 0))
        m.beam((x, -.36, .75), (x, .36, .75), .07, .09, "Timber_Dark", .008, (.2, .1, 0, 0))
    m.cylinder((-1.85, 0, 2.17), (1.85, 0, 2.17), .06, .055, 9, "Timber_Worn", color=(.15, .55, 0, 0))
    for i, x in enumerate((-1.15, -.72, -.05, .42, 1.05)):
        drop = (1.35, 1.1, 1.55, .95, 1.25)[i]
        for k in range(3):
            w = .10 + .03 * k
            t = np.linspace(0, math.pi * 2, 24)
            p = np.stack([x + (k - 1) * .035 + .02 * np.sin(t * 2), .085 * np.cos(t) + .01 * k, 2.2 - drop / 2 - .02 * k + (drop / 2 + .03) * np.sin(t)], 1)
            rope(m, p, .016 + .003 * (i % 2), strands=0, color=(.3 + .1 * (i % 3), .2, .03, 0))
    m.beam((-1.2, .75, .06), (1.3, .62, .06), .10, .10, "Timber_Worn", .012, (.3, .5, .05, 0))
    m.hull_box((0, 0, 1.1), (3.4, .9, 2.2))
    save(m.name, "Works", m, collision="hulls")
    m = Mesh("SM_CargoSkids")  # greased runners and a dunnage stack
    for y in (-.45, .45):
        m.beam((-2.4, y, .10), (2.4, y + .05, .10), .20, .20, "Timber_Worn", .018, (.35, .6, .04, 0))
    for x in (-1.9, 0.1, 1.8):
        m.beam((x, -.8, .05), (x + .06, .85, .05), .14, .10, "Timber_Dark", .012, (.4, .2, .08, 0))
    for i in range(3):
        for k in range(3):
            m.beam((2.75 + .22 * k + rng.uniform(-.02, .02), -.7, .07 + .14 * i), (2.75 + .22 * k + rng.uniform(-.05, .05), .72, .07 + .14 * i), .17, .11, "Timber_Worn", .012, (.3 + rng.uniform(-.1, .1), .2, .06, 0))
    m.hull_box((0, 0, .1), (4.8, 1.1, .2))
    m.hull_box((2.97, 0, .22), (.7, 1.5, .44))
    save(m.name, "Works", m, collision="hulls")
    m = Mesh("SM_Capstan")  # upright winch for warping hulls to the quay
    m.lathe([(.62, -.05), (.62, .16), (.50, .22), (.36, .24)], (0, 0, 0), "Stone_Ashlar", 18, (.35, .2, .2, 0))
    m.lathe([(.30, .22), (.31, .34), (.20, .50), (.18, .82), (.23, 1.0), (.29, 1.06), (.29, 1.24), (.23, 1.30), (.001, 1.31)], (0, 0, 0), "Timber_Worn", 16, (.2, .55, 0, 0))
    a = np.linspace(0, 2 * math.pi * 5, 74)
    rope(m, np.stack([.215 * np.cos(a), .215 * np.sin(a), .54 + a * .0082], 1), .024)
    for k in range(2):
        d = np.array([math.cos(.4 + k * math.pi / 2), math.sin(.4 + k * math.pi / 2), 0])
        m.cylinder(-d * 1.35 + (0, 0, 1.15), d * 1.35 + (0, 0, 1.15), .034, .034, 8, "Timber_Pale", color=(.1, .7, 0, 0))
    m.hull_box((0, 0, .65), (.65, .65, 1.3))
    save(m.name, "Works", m, collision="hulls")
    m = Mesh("SM_Bollard")  # stone mooring post, grooved by hawsers
    m.lathe([(.24, -.3), (.24, .30), (.205, .38), (.195, .46), (.21, .54), (.245, .60), (.25, .72), (.20, .80), (.10, .835), (.001, .84)], (0, 0, 0), "Stone_Ashlar", 14, (.35, .4, .15, 0))
    m.hull_box((0, 0, .4), (.46, .46, .8))
    coil(m, (0, 0, .36), .205, 3, .022)
    p = np.array([(.23, 0, .40), (.36, .12, .16), (.52, .30, .03), (.85, .42, .024), (1.05, .15, .024), (.8, -.1, .024), (.55, .1, .03), (.7, .38, .05)])
    t = np.linspace(0, 7, 40)
    rope(m, np.stack([np.interp(t, np.arange(8), p[:, k]) for k in range(3)], 1), .022)
    save(m.name, "Works", m, collision="hulls")


def grate():
    """Pierced stone cover for the street drains, polished by feet, with leaf litter caught at one end."""
    m, rng = Mesh("SM_DrainGrate"), np.random.default_rng(31)
    for y in (-.315, .315):
        m.box((0, y, -.02), (.34, .10, .09), "Stone_Step", 0, .014, (.4, .5, .2, 0))
    for x in (-.135, .135):
        m.box((x, 0, -.02), (.07, .54, .09), "Stone_Step", 0, .012, (.4, .5, .2, 0))
    for y in np.linspace(-.21, .21, 4):
        m.box((0, y, -.018), (.21, .062, .075), "Stone_Step", rng.uniform(-1.5, 1.5), .012, (.35, .6, .1, 0))
    m.box((0, 0, -.075), (.24, .54, .02), "Ink_Black", 0, 0, (1, 0, 0, 0))
    save(m.name, "Works", m, collision="none")


def awnings():
    """Free-standing trade awnings: bamboo and pole frames under oiled cloth. Cloth is dry-side painted below."""
    for name, w, d, cloth, seed in (("SM_AwningFrame_A", 4.4, 2.6, "Cloth_Flax", 1), ("SM_AwningFrame_B", 3.2, 2.2, "Cloth_Ochre", 2), ("SM_AwningFrame_C", 5.6, 3.0, "Cloth_Sail", 3)):
        m, rng = Mesh(name), np.random.default_rng(seed)
        hb, hf = 2.75, 2.28
        n = 3 if w > 5 else 2
        for i in range(n):
            x = -w / 2 + w * i / (n - 1)
            for y, h in ((d / 2, hb), (-d / 2, hf)):
                m.lathe([(.15, -.05), (.15, .10), (.10, .14), (.001, .14)], (x, y, 0), "Stone_Rubble", 9, (.4, .1, .25, 0))
                m.cylinder((x, y, .10), (x + rng.uniform(-.03, .03), y, h), .052, .042, 9, "Timber_Worn", color=(.2, .3, .04, .5), rings=2, bulge=.03)
                m.hull_box((x, y, h / 2), (.14, .14, h))
            m.cylinder((x, d / 2 + .12, hb - .02), (x, -d / 2 - .42, hf - .10), .034, .03, 8, "Bamboo", color=(.2, .2, .04, .8))
            m.beam((x, d / 2, hb - .75), (x, d / 2 - .62, hb - .16), .045, .05, "Timber_Worn", .006, (.2, .1, .02, .7))
        for y, h in ((d / 2, hb), (-d / 2, hf)):
            m.cylinder((-w / 2 - .25, y, h + .02), (w / 2 + .25, y, h + .02), .036, .034, 8, "Bamboo", color=(.2, .25, .04, .7))
            for i in range(n):
                coil(m, (-w / 2 + w * i / (n - 1), y, h - .06), .045, 3, .010)
        nx, ny = 34, 20
        X, Y = np.meshgrid(np.linspace(-w / 2 - .22, w / 2 + .22, nx), np.linspace(-d / 2 - .42, d / 2 + .14, ny))
        T = (Y + d / 2 + .42) / (d + .56)
        Z = hf - .06 + (hb - hf + .16) * T
        bay = np.abs(np.sin(np.pi * (X + w / 2) / (w / (n - 1))))
        Z = Z - .11 * bay * np.sin(np.pi * T) ** .7 + .014 * st.noise(np.stack([X, Y], -1), 3.2, seed)
        lip = np.clip((.10 - T) / .10, 0, 1)
        Z = Z - .17 * lip * (1 + .15 * np.sin(X * 9))
        ids = m.grid(np.stack([X, Y, Z], -1), cloth, (.3, .06, .05, 0), thickness=.010)
        k = len(m.v[-1]) // 2
        hang(m, ids, .35 * np.clip(bay * np.sin(np.pi * T) + lip, 0, 1))
        m.c[-1][k:, 3] = 1.0  # underside stays dry
        m.c[-1][:k, 0] += .3 * st.smooth(.2, .7, st.fbm(np.stack([X, Y], -1).reshape(-1, 2), 1.1, seed))[:k]
        x0 = rng.uniform(-w * .3, w * .1)
        P2 = (np.abs(X[0] - x0) < .5)
        cols = np.flatnonzero(P2)
        g = np.stack([X, Y, Z + .016], -1)[6:13][:, cols]
        m.grid(g, "Cloth_Flax" if cloth != "Cloth_Flax" else "Cloth_Indigo", (.4, .05, .03, 0), thickness=.004)
        save(name, "Works", m, collision="hulls")


def _rill_line(raw, zone):
    """The surveyed line in short lengths, so a crossing covers only the lane. Level drops stay on open ground."""
    line = [raw[0]]
    for a, b in zip(raw, raw[1:]):
        n = max(1, round(float(np.linalg.norm(b[:2] - a[:2])) / .75))
        cut = [a + (b - a) * np.array([k / n, k / n, 0]) for k in range(1, n + 1)]
        if a[2] - b[2] > .16:
            open_ = [k for k, q in enumerate(cut) if zone(*((q[:2] + (cut[k - 1] if k else a)[:2]) / 2)) not in (3, 4)]
            at = open_[len(open_) // 2] if open_ else n - 1
        else:
            at = None
        for k, q in enumerate(cut):
            q = q.copy()
            q[2] = (b[2] if k >= at else a[2]) if at is not None else a[2] + (b[2] - a[2]) * (k + 1) / n
            line.append(q)
    return np.array(line)


def _beside_lanes(line, streets):
    """Where the survey runs the rill along a street, keep the water open beside the kerb and leave the lane clear."""
    from tools.shuangjin.infra.streets import Strip
    ways = [(Strip(t["points"], t["width"]), np.array(t["points"], float)[:, :2]) for t in streets]
    moved = line.copy()
    for k in range(1, len(line) - 1):
        p = line[k, :2]
        go = line[k + 1, :2] - line[k - 1, :2]
        go /= max(np.linalg.norm(go), 1e-6)
        for reg, pts in ways:
            s = float(reg.sdf(p[None])[0])
            if s > .5:
                continue
            seg = min(range(len(pts) - 1), key=lambda i: abs(float(Strip(pts[i:i + 2], .01).sdf(p[None])[0])))
            along = pts[seg + 1] - pts[seg]
            along /= max(np.linalg.norm(along), 1e-6)
            if abs(along @ go) > .85:
                off = p - pts[seg] - along * float((p - pts[seg]) @ along)
                n = off / np.linalg.norm(off) if np.linalg.norm(off) > .05 else np.array([-along[1], along[0]])
                moved[k, :2] = p + n * (.55 - s)
                break
    return moved


def _water_level(line, height):
    """(line, buried): the line in lengths of .8 m at the level of the water, and where that has to run in a culvert."""
    # The water stands above the highest ground across its channel and never climbs: dips are carried on a low wall.
    fine = [line[0]]
    for p, q in zip(line, line[1:]):  # follow the ground closely, so the trough is no taller than it must be
        n = max(1, math.ceil(math.dist(p[:2], q[:2]) / .8))
        fine += [p + (q - p) * k / n for k in range(1, n + 1)]
    line = np.array(fine)
    go = np.gradient(line[:, :2], axis=0)
    go /= np.maximum(np.linalg.norm(go, axis=1, keepdims=True), 1e-9)
    side = np.stack([-go[:, 1], go[:, 0]], 1)
    across = np.array([[np.asarray(height(*(line[:, :2] + side * o + go * f).T), float) for o in (-.26, -.13, 0, .13, .26)] for f in (-.4, 0, .4)])
    top = across.max((0, 1))
    level = np.minimum.accumulate(np.minimum(np.maximum.accumulate(top[::-1])[::-1], top + .40)) + .03
    buried = (level < top + .02) | (top - across.min((0, 1)) > .6)  # it also goes under where a wall drops beside it.
    # the bank rises above the water here: it runs on in a culvert and comes out lower down
    line[:, 2] = level
    return line, buried


def _trough(m, wet, rng, p, d, height, run, w, lane, tight):
    """One even length of the rill: the water, its bed and, in open ground, a lip of stones on both sides.

    run: (from, to, water level at both) along d from p. w: half width of the water. tight: beside a house the lips are narrow."""
    a, b, ha, hb = run
    ax, side = Axis(p[0], p[1], *d), np.array([-d[1], d[0]])
    if lane:
        ha, hb = min(ha, float(height(*(p[:2] + d * a))) - .22), min(hb, float(height(*(p[:2] + d * b))) - .22)
    zf = lambda u: ha + (hb - ha) * (u - a) / max(b - a, 1e-6)  # noqa: E731
    wet.grid(np.array([ax(np.array([a, (a + b) / 2, b]), y, np.array([zf(a), zf((a + b) / 2), zf(b)]) + .004 * math.sin(y * 20)) for y in np.linspace(-w - .02, w + .02, 5)]), "Water", (.1, 0, 0, 0))
    m.grid(np.array([ax(np.array([a, b]), y, np.array([zf(a), zf(b)]) - .14) for y in (-w - .05, 0, w + .05)]), "Stone_Rubble", (.8, 0, .7, 0))
    if lane:
        return
    u = a
    while u < b - .02:
        k = min(rng.uniform(.5, 1.05), b - u)
        if b - u - k < .3:
            k = b - u
        for s in (-1, 1):
            j = rng.uniform(-.012, .015)
            out = (.13 if tight else .24) + rng.uniform(-.02, .03)
            lip = .10 + j
            quad = [ax(u + .008, s * w, zf(u) + lip), ax(u + k - .008, s * w, zf(u + k) + lip), ax(u + k - .008, s * (w + out), zf(u + k) + lip + .015), ax(u + .008, s * (w + out), zf(u) + lip + .015)]
            quad = quad if s > 0 else quad[::-1]
            low = min(float(height(*(p[:2] + d * g_ + side * s * (w + out)))) for g_ in (u, u + k))
            st.slabs(m, np.array([quad]), max(.5, zf(u) + lip - low + .25), "Stone_Rubble" if rng.random() < .6 else "Stone_Step", (2, 1), arris=(.02,), drop=(.016, 0), color=(.4, .12, .4, 0), vary=.12, seed=int(rng.integers(1e6)), rough=.009, broken=.25)
        u += k


def _cover_slabs(m, rng, p, d, L, height, zone, w):
    """Slabs over L metres of the rill where a lane crosses, pierced by one drain slot."""
    ax = Axis(p[0], p[1], *d)
    u = 0.0
    while u < L - .02:
        k = min(rng.uniform(.55, .8), L - u)
        if L - u - k < .3:
            k = L - u
        e = p[:2] + d * (u + k / 2)
        if zone(*e) in (3, 4, 5):
            h = float(height(*e)) + .012
            st.slabs(m, np.array([ax([u + .006, u + k - .006, u + k - .006, u + .006], [-w - .22, -w - .22, w + .22, w + .22], h)]), .16, "Stone_Step", (2, 3), color=(.3, .4, .12, 0), seed=int(rng.integers(1e6)))
        u += k


def _short_fall(m, wet, ax, xs, zt, z1, w):
    """The water falls from zt to z1 at xs over a sill between two stones."""
    f = zt - z1
    t = np.linspace(0, 1, 9)
    sheet_ = np.array([ax(xs + .02 + .26 * math.sqrt(max(f, .05)) * t ** .7 * (1 + .06 * math.sin(y * 31)), y * (1 - .10 * t), zt + .012 - f * t ** 1.8) for y in np.linspace(-w + .02, w - .02, 9)])
    wet.grid(sheet_, "Water", (0, .6, 0, 0))
    wet.grid(sheet_[::-1] - (0, 0, .004), "Water", (0, .6, 0, 0))
    m.box(ax(xs - .06, 0, zt - .10), (.22, 2 * w + .5, .20), "Stone_Step", ax.r, .025, (.5, .2, .6, 0))
    for s in (-1, 1):
        m.box(ax(xs + .02, s * (w + .17), zt - f / 2 + .02), (.34, .26, f + .34), "Stone_Rubble", ax.r, .035, (.45, .1, .6, 0))


def _settling_basin(m, wet, end, height):
    """Where the rill reaches the well court. Returns its overflow."""
    e, s, _ = end
    ax = Axis(e + .1, s, -1, 0)
    z = float(height(e - .6, s))
    for a in range(4):
        r = ax.r @ rot_z(90 * a)
        m.box(ax(0.75, 0, z + .16) + r @ np.array([0, .72, 0]), (1.72, .26, .52), "Stone_Ashlar", r, .035, (.4, .35, .35, 0))
    wet.grid(np.array([ax(np.array([.12, 1.38]), y, z + .26) for y in (-.62, 0, .62)]), "Water", (.05, 0, 0, 0))
    m.grid(np.array([ax(np.array([.12, 1.38]), y, z - .02) for y in (-.62, 0, .62)]), "Stone_Rubble", (.8, 0, .7, 0))
    m.hull_box(ax(.75, 0, z + .2), (1.7, 1.7, .5))
    return [e - .2, s, z + .26]


def rill(c, height):
    """Stone irrigation rill: lipped channel, sheeted water, short falls into catch basins, slabs where lanes cross."""
    m, wet = Mesh("SM_OrchardRill"), Mesh("SM_OrchardRill_Water")  # water is its own mesh: its material cannot be Nanite
    rng = np.random.default_rng(147)
    from tools.shuangjin.infra.streets import Rect, grad
    from tools.shuangjin.survey import ground
    zone = lambda e, s: int(ground.zone(np.array([e]), np.array([s]))[0])  # noqa: E731
    line = _rill_line(np.array(c["rill"]["line"], float), zone)
    line = _beside_lanes(line, c["streets"])
    lots = [Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"]) for l in c["lots"]]
    for q in line:
        for r in lots:
            s = float(r.sdf(q[None, :2])[0])
            if s < .62:
                q[:2] += grad(r, q[:2]) * (.62 - s)
    line, buried = _water_level(line, height)
    falls = []
    w = .25
    for i, (p, q) in enumerate(zip(line, line[1:])):
        d = q[:2] - p[:2]
        L = float(np.linalg.norm(d))
        d /= L
        ax = Axis(p[0], p[1], *d)
        if buried[i] or buried[i + 1]:
            continue
        z0 = p[2] + .05  # a low trough standing on the soil, so the ground mesh never hides the water
        z1 = q[2] + .05
        mid = (p + q) / 2
        zones = [zone(*(p[:2] + d * L * t)) for t in (.1, .3, .5, .7, .9)]
        side = np.array([-d[1], d[0]])
        lane = any(z in (3, 4) for z in zones) or any(zone(*(mid[:2] + side * k)) in (3, 4) for k in (-.42, .42))
        fall = p[2] - q[2] if p[2] - q[2] > .16 else 0.0
        step = L - min(.55, L * .6) if fall else L
        tight = min(float(r.sdf(mid[None, :2])[0]) for r in lots) < .75
        zb = z0 - .02 if fall else z1
        ends = [(0.0, step, z0, zb)] + ([(step, L, z1 + .01, z1)] if fall else [])
        for run in ends:
            _trough(m, wet, rng, p, d, height, run, w, lane, tight)
        if lane:
            _cover_slabs(m, rng, p, d, L, height, zone, w)
        if fall and not lane:
            _short_fall(m, wet, ax, step, max(zb, z1 + .05), z1, w)
            falls.append([float(v) for v in (*(p[:2] + d * (step + .3)), z1)])
    falls.append(_settling_basin(m, wet, line[-1], height))
    st.tint(m, 0, lambda p_, c_: np.concatenate([c_[:, :2], np.clip(c_[:, 2:3] + .25 * st.smooth(-.1, .5, st.fbm(p_, 1.3, 9))[:, None], 0, 1), c_[:, 3:]], 1))
    save(m.name, "Works", m, collision="complex")
    save(wet.name, "Works", wet, nanite=False, collision="none")
    return [m.name, falls]


def well():
    m, rng = Mesh("SM_VillageWell"), np.random.default_rng(361)
    # two courses of curved kerb and a worn rim
    for tier, (r0, z0, z1, n) in enumerate(((.98, -.05, .34, 9), (.94, .345, .66, 8))):
        for k in range(n):
            a0, a1 = 2 * math.pi * (k + .5 * tier) / n + .008, 2 * math.pi * (k + 1 + .5 * tier) / n - .008
            t = np.linspace(a0, a1, 5)
            j = rng.uniform(-.012, .012)
            lo = np.stack([(r0 + j) * np.cos(t), (r0 + j) * np.sin(t), np.full(5, z0)], 1)
            hi = np.stack([(r0 + j - .02) * np.cos(t[::-1]), (r0 + j - .02) * np.sin(t[::-1]), np.full(5, z1)], 1)
            mid = (a0 + a1) / 2
            st.blocks(m, np.vstack([lo, hi])[None], normals=np.array([[math.cos(mid), math.sin(mid), 0]]), depth=.10, mat="Stone_Rubble", dome=.02, rough=.012, color=(.4, .1, .4, 0), seed=k + tier * 20)
    for k in range(7):
        a0, a1 = 2 * math.pi * k / 7 + .01, 2 * math.pi * (k + 1) / 7 - .01
        t = np.linspace(a0, a1, 6)
        ring_ = np.vstack([np.stack([.66 * np.cos(t), .66 * np.sin(t), np.full(6, .80)], 1)[::-1], np.stack([1.02 * np.cos(t), 1.02 * np.sin(t), np.full(6, .79)], 1)])
        st.blocks(m, ring_[None], depth=.15, mat="Stone_Step", normals=np.array([[0, 0, 1.0]]), dome=.004, rough=.006, color=(.2, .55, .15, 0), seed=40 + k)
    a = np.linspace(0, 2 * math.pi, 25)
    m.grid(np.array([np.stack([.67 * np.cos(a), .67 * np.sin(a), np.full(25, z)], 1) for z in (.72, -.2, -1.2, -3.2)]), "Stone_Rubble", (.75, 0, .8, .3))
    wet = Mesh("SM_VillageWell_Water")
    wet.grid(np.array([np.stack([r * np.cos(a), r * np.sin(a), np.full(25, WELL_WATER)], 1) for r in (.68, .34, .01)]), "Water", (.2, 0, 0, .3))
    save(wet.name, "Works", wet, nanite=False, collision="none")
    # frame, roller with worn grooves, crank, rope and pail
    for y in (-1.22, 1.22):
        m.box((0, y, 1.05), (.17, .17, 2.4), "Timber_Dark", rot_z(rng.uniform(-3, 3)), .015, (.3, .3, .08, 0), (0, 0, 1))
        m.box((0, y, .05), (.42, .42, .26), "Stone_Rubble", 0, .04, (.4, .15, .4, 0))
        m.beam((-.42, y, .12), (-.05, y, .85), .09, .10, "Timber_Dark", .01, (.3, .1, .1, 0))
        m.beam((.42, y, .12), (.05, y, .85), .09, .10, "Timber_Dark", .01, (.3, .1, .1, 0))
    m.beam((0, -1.55, 2.24), (0, 1.55, 2.24), .15, .16, "Timber_Dark", .015, (.2, .15, .1, 0))
    m.cylinder((0, -1.30, 1.72), (0, 1.52, 1.72), .10, .10, 12, "Timber_Worn", color=(.15, .6, 0, 0), rings=6)
    m.beam((0, 1.50, 1.72), (.36, 1.50, 1.60), .06, .06, "Timber_Worn", .01, (.1, .7, 0, 0))
    m.cylinder((.34, 1.48, 1.61), (.34, 1.76, 1.61), .024, .024, 8, "Timber_Worn", color=(.05, .85, 0, 0))
    t = np.linspace(0, 2 * math.pi * 7, 90)
    rope(m, np.stack([.12 * np.cos(t), -.25 + t * .0095, 1.72 + .12 * np.sin(t)], 1), .013)
    rope(m, [(.12, -.1, 1.72), (.14, -.1, 1.02)], .013)
    pail(m, (.14, -.1, .55), .17, .30)
    pail(m, (1.36, .55, .0), .17, .30)
    m.hull_points([(1.03 * math.cos(k), 1.03 * math.sin(k), z) for k in np.linspace(0, 2 * math.pi, 10, endpoint=False) for z in (-.1, .8)])
    for y in (-1.22, 1.22):
        m.hull_box((0, y, 1.1), (.2, .2, 2.4))
    save(m.name, "Works", m, collision="hulls")


def pail(m, c, r, h):
    c = np.asarray(c, float)
    n = 13
    for k in range(n):
        a = 2 * math.pi * (k + .5) / n
        rot = rot_z(math.degrees(a) + 90)
        m.box(c + (r * math.cos(a), r * math.sin(a), h / 2), (2 * math.pi * r / n - .003, .016, h), "Timber_Worn", rot, .003, (.35, .3, .08, 0), (0, 0, 1))
    m.cylinder(c + (0, 0, .02), c + (0, 0, .035), r, r, 13, "Timber_Dark", color=(.7, 0, .1, 0))
    for z in (.06, h - .07):
        m.lathe([(r + .008, z - .014), (r + .015, z - .014), (r + .015, z + .014), (r + .008, z + .014)], c, "Bamboo", 14, (.3, .3, 0, 0))
    t = np.linspace(0, math.pi, 11)
    rope(m, np.stack([c[0] + np.cos(t) * r, np.full(11, c[1]), c[2] + h - .04 + np.sin(t) * r * 1.15], 1), .010)


def lamp_post():
    """Landing lamp: stone foot, tapered post, arm and hood with one red paper lantern. Built once, set as a pair."""
    m, rng = Mesh("SM_LandingLamp"), np.random.default_rng(12)
    m.box((0, 0, .10), (.62, .62, .5), "Stone_Ashlar", 0, .045, (.4, .2, .3, 0))
    m.box((0, 0, .40), (.44, .44, .18), "Stone_Ashlar", 0, .04, (.3, .3, .2, 0))
    m.box((0, 0, 1.9), (.17, .17, 3.0), "Timber_Dark", 0, .02, (.2, .25, .04, 0), (0, 0, 1))
    m.beam((0, .12, 3.10), (0, -.92, 3.18), .11, .13, "Timber_Dark", .014, (.2, .15, .03, .4))
    m.beam((0, -.05, 2.62), (0, -.58, 3.09), .075, .09, "Timber_Dark", .01, (.2, .1, .03, .3))
    r = roofs.Roof(-.36, .36, -.46, .46, 0, form="gable", axis="y", over={"E": .16, "W": .16, "N": .14, "S": .14}, pitch=30, curve=.2, lift=.04, sag=0, row=.17, course=.18, age=.4, moss=.5, exposed=False, seed="lamp")
    q = Mesh("hood")
    r.build(q, hulls=False)
    m.merge(q, (0, -.44, 3.42))
    m.beam((0, -.95, 3.36), (0, .1, 3.36), .10, .08, "Timber_Dark", .01, (.2, .1, 0, .9))
    lantern(m, (0, -.68, 2.62), .20, .52)
    m.hull_box((0, 0, 1.6), (.4, .4, 3.4))
    m.sockets = {"Light": ((0, -.68, 2.62), 0)}
    save(m.name, "Works", m, collision="hulls")


def lantern(m, c, r, h, mat="Paper_Lantern_Red"):
    c = np.asarray(c, float)
    rows = 15
    prof = []
    for k in range(rows):
        t = k / (rows - 1)
        rr = r * (.55 + .45 * math.sin(math.pi * (.08 + .84 * t)) ** .7)
        prof.append((rr - (.006 if k % 2 else 0), h * (t - .5)))
    m.lathe(prof, c, mat, 20, (.12, .05, 0, .5))
    for s in (-1, 1):
        m.lathe([(r * .60, -.02), (r * .62, -.02), (r * .62, .025), (r * .30, .03), (.001, .03)] if s > 0 else [(.001, -.03), (r * .30, -.03), (r * .62, -.025), (r * .62, .02), (r * .60, .02)], c + (0, 0, s * h * .52), "Timber_Lacquer", 16, (.2, .2, 0, .7))
    rope(m, [c + (0, 0, h * .54), c + (0, 0, h * .54 + .30)], .008, "Iron")
    for k in range(9):
        a = 2 * math.pi * k / 9
        m.cylinder(c + (.03 * math.cos(a), .03 * math.sin(a), -h * .55), c + (.045 * math.cos(a), .045 * math.sin(a), -h * .55 - .24), .006, .004, 4, "Cloth_Ochre", color=(.3, 0, 0, .4))


def build():
    from tools.shuangjin.survey import ground
    c = frame.load_city()
    names = [west_walk(), tea_gallery(ground.height)]
    load = hoist()
    scale(ground.height)
    yard_gear()
    awnings()
    grate()
    r, falls = rill(c, ground.height)
    well()
    lamp_post()
    names += ["SM_CargoHoist", r]
    frame.write_json(CACHE / "works.json", {"names": names, "load": [round(float(v), 3) for v in load], "falls": [[round(v, 3) for v in f] for f in falls]})


def _state():
    f = CACHE / "works.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


def _free_spots(c, height):
    """Awning stands beside courts and lanes, tested against every street, building and each other."""
    from tools.shuangjin.infra.streets import Rect, Strip
    ways = [Strip(t["points"], t["width"]) for t in c["streets"]]
    lots = [Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"], [max(.3, (l["eaves"][k] or 0)) for k in "NSEW"]) for l in c["lots"]]
    doors = np.array([[l["te"], l["ts"]] for l in c["lots"]])
    size = {"A": (4.8, 3.2), "B": (3.6, 2.8), "C": (6.1, 3.6)}
    out = []
    want = [("A", 149.8, 259.3, 0), ("B", 162.3, 258.6, 90), ("A", 163.0, 248.0, 90), ("C", 201.5, 262.5, 90), ("A", 203.2, 250.6, 90), ("B", 192.0, 264.0, 0), ("B", 170.2, 319.0, 162),
            ("C", 72.0, 233.0, 0), ("A", 84.5, 221.0, -18), ("C", 59.0, 266.5, -60), ("A", 66.0, 303.0, 10), ("B", 146.0, 97.5, 0), ("B", 312.0, 268.5, 90), ("A", 306.5, 277.0, 200), ("B", 236.5, 384.0, 60),
            ("B", 281.0, 214.8, 0), ("A", 351.8, 148.8, 90)]
    for kind, e, s, yaw in want:
        w, d = size[kind]
        for r, k in [(0, 0)] + [(r, k) for r in (.8, 1.6, 2.6, 3.8) for k in range(10)]:
            p = np.array([e + r * math.cos(k * .628), s + r * math.sin(k * .628)])
            a = math.radians(yaw)
            u, v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
            q = np.array([p + u * x * w / 2 + v * y * d / 2 for x in (-1, 0, 1) for y in (-1, 0, 1)])
            hh = height(q[:, 0], q[:, 1])
            if min(t.sdf(q).min() for t in ways) > .25 and min(t.sdf(q).min() for t in lots) > .35 and np.ptp(hh) < .25 and np.linalg.norm(doors - p, axis=1).min() > 2.6 and \
                    all(math.dist(p, o[1:3]) > 5 for o in out) and min(math.dist(p, x) for x in (SCALE, WELL)) > 4.5:
                out.append((kind, *p, yaw, float(hh.mean())))
                break
    return out


def rows():
    s = _state()
    if s is None:
        return []
    from tools.shuangjin.survey import ground
    c = frame.load_city()
    out = [city_row(n) for n in s["names"]]
    e, so, h, yaw = s["load"]
    out.append(row("SM_HoistLoad", e, so, h, yaw, owner="Hoist"))
    H = lambda a, b: float(ground.height(a, b))  # noqa: E731
    out.append(row("SM_WeighingScale", *SCALE, H(*SCALE), 0, owner="Inspection"))
    out.append(row("SM_VillageWell", *WELL, H(*WELL), 24, owner="Well"))
    out.append(row("SM_VillageWell_Water", *WELL, H(*WELL), 24, owner="Well", shadow=False, solid=False))
    out.append(city_row("SM_OrchardRill_Water", owner="Orchard rill", shadow=False, solid=False))
    for i, (a, b) in enumerate(LAMPS):
        o = LAMPS[1 - i]
        yaw = math.degrees(math.atan2(o[1] - b, o[0] - a)) - 90  # arms reach over the way, toward each other
        out.append(row("SM_LandingLamp", a, b, H(a, b), yaw, owner="South landing"))
    for name, a, b, y in (("SM_SlingRack", 70.6, 221.4, 0), ("SM_CargoSkids", 63.5, 229.4, 12), ("SM_CargoSkids", 58.6, 286.4, 74), ("SM_SlingRack", 58.4, 301.6, 75), ("SM_Capstan", 47.4, 252.4, 0),
                          ("SM_Capstan", 58.2, 306.8, 0), ("SM_SlingRack", 104.0, 319.9, 40), ("SM_Capstan", 206.2, 266.0, 0)):
        out.append(row(name, a, b, H(a, b), y, owner="Wharf yard"))
    for a, b in ((38.6, 233.6), (33.2, 246.4), (36.2, 254.4), (50.2, 267.0), (57.2, 283.2), (50.0, 305.6), (62.0, 310.4), (70.4, 310.6), (49.4, 212.6), (60.6, 204.6), (207.0, 246.8), (209.8, 256.4), (209.6, 270.6), (206.2, 283.4),
                 (186.0, 312.0), (143.4, 328.8), (124.6, 332.0)):
        out.append(row("SM_Bollard", a, b, H(a, b), (a * 37 + b * 11) % 360, owner="Quay"))
    for k, a, b, y, z in _free_spots(c, ground.height):
        out.append(row(f"SM_AwningFrame_{k}", a, b, z, y, owner="Awning"))
    return out


def lights():
    out = []
    for i, (a, b) in enumerate(LAMPS):
        o = LAMPS[1 - i]
        d = np.subtract(o, (a, b)) / math.dist(o, (a, b))
        from tools.shuangjin.survey import ground
        z = float(ground.height(a, b))
        out.append({"at": [round(v, 1) for v in frame.ue(a + d[0] * .68, b + d[1] * .68, z + 2.62)], "kind": "Street", "lumens": 620, "radius": 750, "kelvin": 2150, "shadow": i == 0, "owner": "South landing", "sourceRadius": 16})
    return out


def effects():
    s = _state()
    if s is None:
        return []
    out = [{"kind": "Splash", "at": [round(v, 1) for v in frame.ue(*f)], "extent": 35, "owner": "Orchard rill"} for f in s["falls"]]
    for e in (278.02, 281.98):
        out.append({"kind": "Drip", "at": [round(v, 1) for v in frame.ue(e, 256, 12.75)], "extent": [10, 900, 10], "owner": "West walk"})
    for e in (289.55, 295.45):
        for a, b, z in ((204.8, 221.2, 14.3), (221.2, 232.8, 14.0), (232.8, 246.9, 13.7)):
            out.append({"kind": "Drip", "at": [round(v, 1) for v in frame.ue(e, (a + b) / 2, z)], "extent": [10, round((b - a) * 50), 10], "owner": "Tea gallery"})
    return out
