"""Trace the jewelry that is only painted on Hua Yan's skin.

Many links of the waist and forehead chains lie flat in the skin slot, so slot,
relief and colour cannot tell them from the gold spilled beside them. Each
strand is therefore listed by hand from the approved maps and snapped to its
painted centre line. All positions are in millimetres.
"""
import numpy as np
from scipy.spatial import cKDTree

WRAP = 150.    # the waist is unrolled about (0, 10) at this radius
BROW_WIDTH = 2.5
WIDTH = 3.5    # half a strand with its beads and contact shadow

# Waist strands as (arc, height). Arc 0 is the front and grows to her left.
# Each strand runs from the bead or fitting that it hangs on.
WAIST = {
    'right front upper': [(-97, 967), (-80, 959), (-60, 952), (-45, 946), (-33, 943), (-17, 939)],
    'right front lower': [(-99, 961), (-88, 953), (-75, 946), (-60, 939), (-48, 935), (-37, 933), (-17, 930)],
    'left front upper': [(97, 968), (80, 961), (62, 954), (45, 947), (32, 943), (15, 939)],
    'left front lower': [(99, 961), (85, 953), (70, 945), (55, 938), (45, 935), (37, 933), (15, 929)],
    'right drop': [(-103, 959), (-101, 945), (-99, 935), (-96, 920), (-92, 904)],
    'left drop': [(102, 958), (99, 945), (97, 930), (94, 915), (91, 902)],
    'right garment edge': [(-117, 916), (-107, 910), (-97, 904), (-88, 897)],
    'left garment edge': [(114, 918), (105, 910), (95, 903), (90, 898)],
    'right side upper': [(-114, 975), (-130, 984), (-148, 990), (-165, 994), (-185, 998), (-212, 1000), (-240, 998),
                         (-262, 997), (-290, 993), (-320, 987), (-360, 981), (-400, 978), (-440, 978)],
    'left side upper': [(114, 975), (125, 983), (145, 990), (168, 996), (190, 999), (208, 1000), (235, 998),
                        (265, 996), (300, 990), (330, 986), (360, 981), (400, 978), (435, 979)],
    'right side middle': [(-114, 972), (-130, 977), (-146, 983)],
    'left side middle': [(114, 973), (122, 976), (136, 984)],
    'right side lower': [(-114, 969), (-130, 973), (-148, 979), (-165, 982), (-190, 982), (-215, 981), (-240, 979),
                         (-265, 974), (-300, 970), (-335, 969), (-360, 968), (-400, 971), (-435, 973)],
    'left side lower': [(114, 970), (130, 973), (150, 979), (168, 983), (195, 982), (225, 980), (245, 977),
                        (275, 972), (310, 970), (360, 968), (400, 971), (435, 973)],
    'right hip lower': [(-136, 924), (-150, 929), (-160, 934), (-175, 941), (-190, 943), (-215, 944), (-235, 943),
                        (-255, 945)],
    'left hip lower': [(137, 924), (150, 930), (160, 934), (172, 941), (200, 944), (225, 943), (245, 945)],
}
# Beads, clusters and flowers as (arc, height, radius).
FITTINGS = {
    'right hip bead': (-106, 969, 11.5), 'left hip bead': (105, 968, 11.5),
    'front flower': (-1, 934, 17.5), 'front gem': (0, 905, 16.),
    'right hip cluster': (-124, 918, 16.), 'left hip cluster': (125, 918, 16.),
    'right back cluster': (-268, 937, 18.), 'left back cluster': (266, 937, 18.),
    'back flower': (471, 975, 34.),
}
# Forehead strands as (x, height).
BROW = {
    'right forehead': [(-29, 1547), (-21.5, 1540.5), (-11.5, 1535), (-5, 1532), (.8, 1533)],
    'left forehead': [(31, 1548), (26, 1545), (19.6, 1540), (14.6, 1537), (8.3, 1533.5), (.8, 1533)],
    'forehead drop': [(.8, 1533), (.8, 1526), (.4, 1516)],
}
BROW_FITTINGS = {'forehead pearl': (.4, 1519.5, 5.5)}
# The neck cords up to the hair, by side (+1 is her left), as (depth, height).
CORDS = {1: [(-21.4, 1350.3), (-12.9, 1358.6), (-3.6, 1366), (1.7, 1371.7)],
         -1: [(-17.9, 1355), (-7.1, 1361.7), (-.7, 1367.4), (5, 1369.6)]}


def flat(p, brow):
    """Unrolled position of points on the waist, or the front view of the brow."""
    if brow:
        return p[:, [0, 2]].astype(float)
    return np.stack([np.arctan2(p[:, 0], 10.-p[:, 1])*WRAP, p[:, 2]], axis=1)


def region(s, brow):
    """The skin and jewelry texels that the strands are listed on."""
    x, y, z = s.p.T
    if brow:
        return (z > 1505.) & (z < 1560.) & (abs(x) < 45.) & (y < -86.) & (s.mat < 2)
    return (z > 850.) & (z < 1015.) & (abs(x) < 190.) & (s.mat != 2) & ((y < 58.) | (z < 985.))


def ink(rgb, metal, skin):
    """How strongly each texel is drawn: gold, or unlike the skin beside it."""
    return np.maximum(metal > 60, (abs(rgb-skin).max(1)/60.).clip(0., 1.))


def walk(path, step=.5):
    """Points and unit normals every half millimetre along a listed strand."""
    path = np.asarray(path, dtype=float)
    leg = np.r_[0., np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    t = np.linspace(0., leg[-1], int(leg[-1]/step)+2)
    line = np.stack([np.interp(t, leg, c) for c in path.T], axis=1)
    way = np.gradient(line, axis=0)
    way /= np.hypot(*way.T)[:, None]
    return line, np.stack([-way[:, 1], way[:, 0]], axis=1)


def snap(line, normal, tree, score, reach=2.5):
    """Move a line sideways onto the darkest and brightest run of links."""
    offset = np.arange(-reach, reach+.01, .25)
    seats = line[:, None]+normal[:, None]*offset[None, :, None]
    near = tree.query(seats.reshape(-1, 2), k=12, workers=8)[1]
    cost = 1.-score[near].mean(1).reshape(len(line), -1)+.02*abs(offset)
    total, back = cost.copy(), np.zeros(cost.shape, dtype=int)
    bend = .6*abs(offset[:, None]-offset)
    for i in range(1, len(line)):
        paths = total[i-1]+bend
        back[i] = paths.argmin(1)
        total[i] += paths.min(1)
    pick = np.empty(len(line), dtype=int)
    pick[-1] = total[-1].argmin()
    for i in range(len(line)-1, 0, -1):
        pick[i-1] = back[i, pick[i]]
    return line+normal*offset[pick][:, None]


def trace(s, maps, skin, brow=False):
    """Centre line of every strand on the surface, from the approved maps."""
    use = np.flatnonzero(region(s, brow))
    seat = flat(s.p[use], brow)
    score = ink(maps['D'][use].astype(float), maps['ORM'][use, 2], skin[use])
    # The unrolled back meets itself at the ends, so repeat it past both.
    if not brow:
        turn = np.array([2.*np.pi*WRAP, 0.])
        seat = np.vstack([seat-turn, seat, seat+turn])
        score, use = np.tile(score, 3), np.tile(use, 3)
    tree = cKDTree(seat)
    out = {}
    for name, path in (BROW if brow else WAIST).items():
        line = snap(*walk(path), tree, score)
        out[name] = s.p[use[tree.query(line, workers=8)[1]]].astype(float)
    return out


def fitting(s, brow=False):
    """Texels inside the outline of a bead, cluster or flower."""
    use = region(s, brow)
    seat = flat(s.p, brow)
    out = np.zeros(len(use), dtype=bool)
    for x, z, r in (BROW_FITTINGS if brow else FITTINGS).values():
        gap = abs(seat[:, 0]-x)
        gap = gap if brow else np.minimum(gap, 2.*np.pi*WRAP-gap)
        out |= np.hypot(gap, seat[:, 1]-z) < r
    return out & use


def beside(s, lines, brow=False):
    """Texels in the width of any strand, on it or on the skin behind it.

    The drops hang clear of the skin, so also measure on the unrolled view.
    """
    width = BROW_WIDTH if brow else WIDTH
    line = np.vstack(list(lines.values()))
    out = np.zeros(len(s.p), dtype=bool)
    for a, b in ((line, s.p), (flat(line, brow), flat(s.p, brow))):
        out |= np.isfinite(cKDTree(a).query(b, distance_upper_bound=width, workers=8)[0])
    return out & (region(s, brow) | (s.mat == 3))


def cords(s):
    """Texels of the two neck cords, from the side view."""
    out = np.zeros(len(s.p), dtype=bool)
    for side, path in CORDS.items():
        zone = np.flatnonzero((s.p[:, 0]*side > 35.) & (s.p[:, 0]*side < 80.) & (s.mat == 0)
                              & (abs(s.p[:, 2]-1360.) < 20.) & (abs(s.p[:, 1]) < 30.))
        gap = cKDTree(walk(path)[0]).query(s.p[zone, 1:], distance_upper_bound=3., workers=8)[0]
        out[zone[np.isfinite(gap)]] = True
    return out


def breaks(s, line, drawn):
    """Longest stretch of a strand, in millimetres, without a drawn link."""
    reach = cKDTree(s.p[drawn]).query(line, workers=8)[0] < .8
    step = np.r_[0., np.linalg.norm(np.diff(line, axis=0), axis=1)]
    worst = run = 0.
    for hit, d in zip(reach, step):
        run = 0. if hit else run+d
        worst = max(worst, run)
    return worst
