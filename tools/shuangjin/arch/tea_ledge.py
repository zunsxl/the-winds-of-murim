"""The tea seller's weighing ledge under the west window of D4-10, built into that one shell.

Coordinates are those of the house builder: the street front faces -y, the floor is 0 and the ground below the window
lies at -0.45. The boards end at y -4.99 and the eave drips at y -5.70. Everything here stays between the two.
"""
from __future__ import annotations

import numpy as np

from tools.shuangjin.arch.joinery import DARK, WORN

IRON, PAPER, LEAF, STONE = "Iron", "Paper_Plain", "Earth", "Stone_Step"
WALL, DRIP = -4.99, -5.70
LEFT, RIGHT, TOP = -4.02, -2.76, .50  # the broom stands east of it, against the corner post
FRONT = WALL - .44
SCALE = np.array([-3.03, -5.285])
# From the ridge the counter is seen from the west, from the street from the east. Turned 62 degrees off the wall the two
# pans stand clear of each other in both.
TURN = np.radians(62)
ARM = .205
# Alpha 1 keeps rain and snow off. The clean, bare edge of worn timber takes red near 0 and green above .9.
BARE, HAND, OLD = (.0, .985, 0, 1), (.10, .72, 0, 1), (.30, .16, 0, 1)
CLEAN, CREASE, HERB = (.02, .10, 0, 1), (.22, .06, 0, 1), (.62, .0, .05, 1)
METAL, RUBBED = (.12, .50, 0, 1), (.04, .86, 0, 1)


def _turn(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


def _ledge(m):
    """Two boards on wall brackets. The seller's edge is scrubbed white and rounded by sleeves."""
    mid, width = (LEFT + RIGHT) / 2, RIGHT - LEFT
    for k, (y, w) in enumerate(((WALL - .113, .222), (WALL - .331, .214))):
        m.box((mid + (.006 if k else 0), y, TOP - .021), (width, w - .003, .042), WORN, 0, .008, HAND if not k else (.03, .90, 0, 1))
    # A proud lip. Its hollow is where coins and packets have been drawn across for years.
    s = np.linspace(LEFT - .012, RIGHT + .012, 25)
    dip = .009 * np.exp(-((s + 3.22) / .19) ** 2) + .003 * np.exp(-((s + 3.72) / .12) ** 2)
    ring = [(-.026, -.024), (.020, -.024), (.026, -.014), (.026, .012), (.017, .022), (-.020, .022), (-.026, .014)]
    pts, faces, n = [], [], len(ring)
    for u, d in zip(s, dip):
        pts += [(u, FRONT + b, TOP - .020 + c - (d if c > 0 else 0)) for b, c in ring]
    for i in range(len(s) - 1):
        faces += [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for j in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(len(pts) - n, len(pts)))]
    pts = np.array(pts)
    m.add(pts, _outward(pts, faces, n), WORN, color=BARE, grain=(1, 0, 0))
    m.box((mid, WALL - .018, TOP - .075), (width - .10, .036, .066), DARK, 0, .005, OLD)
    for x in (LEFT + .17, mid, RIGHT - .17):
        m.box((x, WALL - .026, .285), (.075, .052, .42), DARK, 0, .006, OLD)
        m.box((x, WALL - .215, TOP - .071), (.060, .375, .058), DARK, 0, .006, OLD)
        m.beam((x, WALL - .040, .115), (x, WALL - .350, TOP - .098), .046, .056, WORN, .006, (.20, .42, 0, 1))
        for z in (.135, .41):
            m.cylinder((x, WALL - .051, z), (x, WALL - .060, z), .010, .008, 7, IRON, color=METAL)


def _outward(p, faces, n):
    """Wind a prism's faces away from its own axis."""
    out = []
    for f in faces:
        q = p[list(f)]
        ring = f[0] // n * n
        axis = p[ring:ring + n].mean(0)
        a = np.cross(q[1] - q[0], q[2] - q[0])
        way = q.mean(0) - axis if len(f) == 4 else q.mean(0) - p.mean(0)
        out.append(f if a @ way > 0 else tuple(reversed(f)))
    return out


def _packet(m, at, size, yaw, tie=DARK):
    """A square of tea folded into paper. The flaps stand up a little and a dark cord crosses it."""
    r = _turn(np.radians(yaw))
    w, h = size
    c = np.array(at, float) + (0, 0, h / 2)
    m.box(c, (w, w * .92, h), PAPER, r, .009, CLEAN)
    m.box(c + r @ (0, 0, h / 2 + .002), (w * .46, w * .80, .005), PAPER, r, .002, CREASE)
    for size_ in ((.0065, w * .92 + .007, h + .012), (w + .007, .0065, h + .012)):
        m.box(c, size_, tie, r, 0, OLD)
    m.box(c + r @ (0, 0, h / 2 + .009), (.026, .014, .012), tie, r, .003, OLD)


def _heap(m, at, rx, ry, h, yaw=0., rows=5, n=18):
    """Loose leaf poured from a scoop: a leaning cone with a broken surface."""
    rng = np.random.default_rng(410)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = _turn(np.radians(yaw))
    p = []
    for k in range(rows):
        t = 1 - k / rows
        rim = t * (1 + rng.uniform(-.09, .09, n))
        z = h * (1 - t) ** .85 + rng.uniform(-.006, .006, n) * (k > 0)
        p.append(np.column_stack([rx * rim * np.cos(a) + .10 * rx * (1 - t), ry * rim * np.sin(a), z]))
    p = np.vstack([*p, [[.10 * rx, 0, h]]]) @ r.T + at
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rows - 1) for i in range(n)]
    f += [((rows - 1) * n + i, (rows - 1) * n + (i + 1) % n, rows * n) for i in range(n)]
    m.add(p, f, LEAF, color=HERB)


def _tray(m, at, yaw):
    """The day's tea stands open in a splayed measuring box, with the scoop left in it."""
    r, o = _turn(np.radians(yaw)), np.array(at, float)
    lx, ly, h = .165, .125, .105
    m.box(o + (0, 0, .008), (2 * lx - .02, 2 * ly - .02, .016), WORN, r, .003, HAND)
    for s in (-1, 1):
        for a, b, along in ((0, s * ly, 2 * lx + .032), (s * lx, 0, 2 * ly - .010)):
            wide = (along, .016, h) if b else (.016, along, h)
            m.box(o + r @ (a, b, h / 2), wide, WORN, r, .004, BARE)
    _heap(m, o + (0, 0, .062), lx - .012, ly - .012, .115, yaw)
    # Scoop: a split of pale bamboo root, dug in up to its shoulder.
    d = r @ np.array([-.55, .30, .78])
    d /= np.linalg.norm(d)
    p = o + r @ (.03, .0, .135)
    m.cylinder(p, p + d * .175, .010, .013, 9, WORN, color=BARE)
    m.cylinder(p - d * .055, p + d * .010, .034, .026, 11, WORN, color=(.02, .93, 0, 1))


def _pan(m, joint, drop, radius):
    """Shallow dish with a rolled lip, hung on three cords. Returns the centre of its floor."""
    up = np.array([0, 0, 1.])
    c = joint - drop * up
    n = 20
    a = np.arange(n) * (2 * np.pi / n)
    ring = np.column_stack((np.cos(a), np.sin(a), np.zeros(n)))
    profile = [(.60, 0), (.93, .013), (1., .024), (.97, .029), (.90, .024), (.57, .007)]
    p = np.vstack([c + radius * r * ring + z * up for r, z in profile])
    last = len(p) - n
    f = [(k + i, k + (i + 1) % n, k + (i + 1) % n + n, k + i + n) for k in range(0, last, n) for i in range(n)]
    f += [tuple(reversed(range(n))), tuple(range(last, last + n))]
    m.add(p, f, WORN, color=BARE)
    for k in (1, 8, 14):
        m.cylinder(joint - .012 * up, c + .955 * radius * ring[k] + .026 * up, .0032, .0032, 5, WORN, False, RUBBED)
    return c + .008 * up


def _balance(m):
    """A standing balance at work: a packet of tea against the iron measure, the beam a finger off level."""
    up = np.array([0, 0, 1.])
    foot = np.array([*SCALE, TOP])
    along = np.array([np.cos(TURN), np.sin(TURN), 0])
    r = _turn(TURN)
    pin = r @ np.array([0, 1., 0])
    m.box(foot + (0, 0, .018), (.250, .130, .036), DARK, r, .008, (.18, .40, 0, 1))
    m.box(foot + (0, 0, .044), (.130, .090, .020), DARK, r, .006, (.18, .40, 0, 1))
    head = foot + .620 * up
    m.cylinder(foot + .050 * up, foot + .575 * up, .017, .013, 12, WORN, color=(.02, .95, 0, 1))
    m.cylinder(foot + .300 * up, foot + .325 * up, .023, .023, 12, WORN, color=HAND)
    for s in (-1, 1):
        o = foot + .560 * up + s * .016 * pin
        m.beam(o, o + .092 * up, .009, .022, IRON, .002, RUBBED, up=along)
    m.cylinder(head - .026 * pin, head + .026 * pin, .0085, n=10, mat=IRON, color=RUBBED)
    lean = np.array([0, 0, -.017])
    ends = [head + s * (ARM * along + lean) for s in (-1, 1)]
    # The beam swells at the pin. The pointer below it hangs almost true.
    m.beam(ends[0], head, .017, .024, WORN, .004, BARE)
    m.beam(head, ends[1], .017, .024, WORN, .004, BARE)
    m.box(head, (.070, .021, .036), WORN, r, .005, BARE)
    m.beam(head - .012 * up, head - .125 * up + .010 * along, .004, .010, IRON, 0, RUBBED, up=pin)
    pans = []
    for joint in ends:
        m.cylinder(joint - .015 * pin, joint + .015 * pin, .0085, n=8, mat=IRON, color=RUBBED)
        pans.append(_pan(m, joint, .400, .088))
    # Street side: tea. Wall side: the measure, a ringed iron weight with a small one on its shoulder.
    front, back = (pans[1], pans[0]) if pans[1][1] < pans[0][1] else pans
    _packet(m, front, (.108, .082), 20)
    m.cylinder(back, back + .046 * up, .043, .036, 14, IRON, color=RUBBED)
    m.cylinder(back + .046 * up, back + .062 * up, .014, .018, 10, IRON, color=RUBBED)


def _weights(m):
    """The stone kin weight with its iron ring, and the smaller iron ones in order beside it."""
    o = np.array([-3.315, -5.355, TOP])
    m.cylinder(o, o + (0, 0, .070), .058, .055, 16, STONE, color=(.10, .55, 0, 1))
    m.cylinder(o + (0, 0, .070), o + (0, 0, .092), .055, .032, 16, STONE, color=(.06, .75, 0, 1))
    m.cylinder(o + (0, 0, .090), o + (0, 0, .116), .009, .012, 8, IRON, color=RUBBED)
    for k, (dx, r) in enumerate(((.100, .029), (.158, .023), (.205, .018))):
        p = o + (dx, .020 - .010 * k, 0)
        m.cylinder(p, p + (0, 0, 1.25 * r), r, .84 * r, 12, IRON, color=RUBBED)
        m.cylinder(p + (0, 0, 1.25 * r), p + (0, 0, 1.75 * r), .30 * r, .42 * r, 8, IRON, color=RUBBED)


def build(m):
    """Fit the ledge and the work on it. No collision: it takes the place of a balance that had none."""
    _ledge(m)
    # A clean sheet under the work, turned down over the seller's edge.
    x = np.linspace(-3.62, -3.20, 7)
    y = np.array([WALL - .09, WALL - .25, FRONT - .024, FRONT - .031, FRONT - .033])
    z = np.array([.0022, .0022, .0040, -.022, -.085])
    p = np.array([[(u + .010 * np.sin(5 * v), v, TOP + w + (.004 * np.sin(23 * u) if j == 4 else 0)) for u in x] for j, (v, w) in enumerate(zip(y, z))])
    m.grid(p[::-1], PAPER, CLEAN, .0016)
    _tray(m, (-3.47, WALL - .205, TOP + .003), 6)
    _balance(m)
    _weights(m)
    # Finished packets, tied for customers, stacked at the end where they are handed over.
    q, w, h = np.array([-3.835, WALL - .165, TOP]), .128, .088
    for k, (dx, dy, dz, yaw) in enumerate(((-.070, .055, 0, 3), (.066, .060, 0, -4), (-.066, -.075, 0, -2), (.072, -.070, 0, 5),
                                           (-.055, -.010, 1, -6), (.076, -.004, 1, 2), (.008, .004, 2, 9))):
        _packet(m, q + (dx, dy, dz * (h + .006)), (w, h), yaw)
    _packet(m, (-3.655, FRONT + .115, TOP + .004), (w, h), 24)
