"""Seat a real eyeball behind the measured lids of one person.

Everything is laid out on the frontal chart in its 256 units. A row of lid
points runs from the temple over the upper lid to the nose and back along the
lower lid. The rest of the face tools use the same order.
"""
from dataclasses import dataclass

import numpy as np

import face_chart as fc
from face_chart import step
from face_mesh import Relief, distance, inside, open_loop, strips

SPAN = 24                                   # steps along each lid
COUNT = 2*SPAN
UPPER = np.arange(1, SPAN)                  # points of the upper lid without the corners
LOWER = np.arange(SPAN + 1, COUNT)
CORNEA = 1.4, 1.06                                # radius of the corneal sphere and of its foot, in iris radii
EDGE, LIP = 0, 1                            # rows: the wet inner edge and the outer edge of a lid
IRIS_TILES, SCLERA_TILES = 8, 2


@dataclass
class Eye:
    i: int
    side: int            # 0 on the chart's left, which is the person's right eye
    centre: np.ndarray   # iris centre on the chart
    iris: float
    radius: float
    back: float = 0.     # depth of the globe's centre
    fold: float = 3.5

    @property
    def sign(self):
        """+1 where the chart's right is the nose side."""
        return -1. if self.side else 1.

    @property
    def name(self):
        return fc.SIDES[self.side]

    def globe(self, xy):
        """Depth of the bare sphere, carried on in a straight slope past its shoulder."""
        r = np.linalg.norm(xy - self.centre, axis=-1)
        limit = .92*self.radius
        s = np.minimum(r, limit)
        root = np.sqrt(self.radius**2 - s*s)
        return self.back - root + (r - s)*s/root

    def bulge(self, xy, look=(0., 0.)):
        """Height of the cornea over the globe. A true sphere, so a window mirrors as one small light."""
        round_, foot = CORNEA[0]*self.iris, CORNEA[1]*self.iris
        r = np.minimum(np.linalg.norm(xy - self.centre - look, axis=-1), foot)
        cap = lambda radius: np.sqrt(radius**2 - r*r) - np.sqrt(radius**2 - foot**2)
        h = np.maximum(cap(round_) - cap(self.radius), 0.)
        return h*h/(h + .22)

    def front(self, xy, look=(0., 0.)):
        return self.globe(xy) - self.bulge(xy, look)


def spread():
    """Lid parameter of every loop point, from the temple 0 to the nose 1, and its share of upper lid."""
    k = np.arange(SPAN + 1)/SPAN
    t = .45*k + .55*(.5 - .5*np.cos(np.pi*k))
    t = np.concatenate((t, t[-2:0:-1]))
    upper = np.concatenate(([.5], np.ones(SPAN - 1), [.5], np.zeros(SPAN - 1)))
    for _ in range(2):
        upper = .5*upper + .25*(np.roll(upper, 1) + np.roll(upper, -1))
    return t, upper


T, UP = spread()


def rim(eye):
    """The painted lid line as a closed loop."""
    lx, _, rx, _ = fc.LANDMARKS[eye.i][eye.side]
    x = (lx + rx)*.5 + eye.sign*(T - .5)*(rx - lx)*.932
    zero = np.zeros_like(x)
    _, _, top, bottom, _, _ = fc.contours(eye.i, eye.side, x, zero)
    y = np.where(np.arange(COUNT) <= SPAN, -top, bottom)
    y[[0, SPAN]] = (.5*(bottom - top))[[0, SPAN]]
    return np.stack((x, y), 1)


def outward(loop):
    d = np.roll(loop, -1, 0) - np.roll(loop, 1, 0)
    n = np.stack((d[:, 1], -d[:, 0]), 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    if ((loop - loop.mean(0))*n).sum() < 0:
        n = -n
    for _ in range(2):
        n = n + .5*(np.roll(n, 1, 0) + np.roll(n, -1, 0))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n


def measure(i, settings):
    """Both eyes before they know their depth."""
    lm = fc.LANDMARKS[i][:2]
    half = np.mean([(k[2] - k[0])*.5 for k in lm])
    radius = half*settings.get('globe', 1.16)
    eyes = []
    for side in range(2):
        _, _, _, _, u, v = fc.contours(i, side, np.zeros(1), np.zeros(1))
        iris = fc.LIDS[i][2]*1.055
        centre = np.array((-u[0], -v[0]))*iris
        if 'aperture' in settings:
            fit = settings['aperture'][side]
            centre += (fit.get('across', 0.), fit.get('down', 0.))
        eyes.append(Eye(i, side, centre, iris*settings.get('iris_size', .955),
                        radius, fold=fc.LIDS[i][1]))
    return eyes


def rows(eye, reach=1.):
    """Offsets of the lid rows from the painted line: inner edge, outer edge, lid, crease, socket.

    `reach` shortens the way above the crease, for a brow that must not be touched.
    """
    f = eye.fold
    upper = np.array((-.45, .15, 1., .62*f, f + .1, *(f + .1 + reach*np.array((1.1, 2.7, 4.9, 7.5)))))
    lower = np.array((.1, 1.55, 2.4, 3.5, 4.8, 6.2, 7.8, 9.7, 11.8))
    return upper[:, None]*UP + lower[:, None]*(1. - UP)


THICK = 1.15                                # units of lid in front of the globe


def fitted(rings, loop, fit):
    """Reseat the painted lid without scaling the globe, iris or tear duct.

    Width changes about the midpoint between the corners. Height changes
    about the line joining them, so a sloping eye keeps its original slant.
    The inner two rows travel together. The movement falls to zero at the
    socket, leaving the brow, temple and cheek in place.
    """
    temple, inner = loop[[0, SPAN]]
    offset = loop - (temple + T[:, None]*(inner - temple))
    offset[:, 0] = loop[:, 0] - (temple[0] + inner[0])*.5
    delta = offset*(fit.get('wide', 1.) - 1., fit.get('high', 1.) - 1.)
    delta += (fit.get('across', 0.), fit.get('down', 0.))
    gap = np.linalg.norm(rings - rings[LIP], axis=2)
    gap[:LIP] = 0.
    changed = rings + delta*step(1., 0., gap/gap[-1])[..., None]
    # A fold at a corner can be invisible head-on and open up on a blink.
    tri = strips(len(rings), COUNT)

    def area(points):
        a, b, c = points.reshape(-1, 2)[tri].transpose(1, 0, 2)
        return (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1]) - (b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0])

    if (area(changed)*area(rings) <= 0.).any():
        raise ValueError('Lid adjustment folds the skin between the wet edge and socket')
    return changed


def cut(head, skin, eye, settings):
    """Open one lid. Returns the ring vertices."""
    loop = rim(eye)
    n = outward(loop)
    reach = settings.get('lid_reach', 1.)
    off = rows(eye, reach[eye.side] if isinstance(reach, list) else reach)
    rings = loop + off[..., None]*n
    low, high = rings.min((0, 1)) - 16., rings.max((0, 1)) + 16.
    tilt = settings.get('globe_in', 0.)

    def depth(front, rings, base):
        mid = abs(T - .5) < .30
        near = mid & (UP < .1)
        far = mid & (UP > .9)
        root = lambda row, pick: np.median(base[row, pick] + THICK - (eye.globe(rings[row, pick]) - eye.back))
        eye.back = 0.
        a, b = root(4, near), root(6, far)
        eye.back = .62*a + .38*b + tilt
        # The painted opening can lie in a fold far behind the lids. Do not let it pull the rim in.
        # The outer rows stay, because they join the old skin where a temple falls away.
        base[:6] = np.minimum(base[:6], base[6] + 3.6)
        soft = base
        for _ in range(3):
            soft = .5*soft + .25*(np.roll(soft, 1, 1) + np.roll(soft, -1, 1))
        base = base + (soft - base)*step(len(base) - 1., 3., np.arange(len(base)))[:, None]
        lid = eye.front(rings) - THICK
        lid[EDGE] = eye.front(rings[EDGE]) - .10
        # Keep each corner where the face had it. The caruncle fills the gap behind the inner one.
        nose, temple = .55*step(.87, 1., T), .12*step(.10, 0., T)
        corner = np.maximum(nose, temple)
        skin_w = np.array((0., 0., .04, .14, .40, .72, .94, 1., 1.))[:, None]*UP \
            + np.array((0., 0., .12, .38, .72, .92, 1., 1., 1.))[:, None]*(1. - UP)
        keep = skin_w + (1. - skin_w)*corner
        out = lid + (base - lid)*keep
        out[4] += .35*UP*(1. - corner)      # the crease itself
        out[EDGE] += .5*corner
        # Towards both corners spread the change over all rows, so that no groove rings the eye.
        fall = step(1., 0., (np.arange(len(rings)) - LIP).clip(0)/(len(rings) - 1. - LIP))[:, None]
        soft = base + (out[LIP] - base[LIP])*fall
        side = np.maximum(step(.24, .03, T), step(.78, .97, T))
        out[LIP:] += (soft - out)[LIP:]*side
        # Never let the skin sink into the globe.
        hold = eye.front(rings) - .10 - .9*step(EDGE, LIP, np.arange(len(rings)))[:, None]
        return np.minimum(out, hold)

    form = fitted(rings, loop, settings['aperture'][eye.side]) if 'aperture' in settings else rings
    ids = open_loop(head, skin, rings, depth, (*low, *high), window=settings.get('window', (-16., 30.)), form=form)
    lining(head, skin, eye, ids, loop, n)
    return ids


def lining(head, skin, eye, ids, loop, n):
    """Turn the wet edge back behind the globe so no angle shows a hole."""
    edge = head.to_chart(skin.v[ids[EDGE]])
    back = edge[:, :2] + 2.6*n
    q = np.column_stack((back, np.maximum(eye.globe(back) + 1., edge[:, 2] + 1.2)))
    new = skin.add(head.to_world(q), skin.w[ids[EDGE]])
    grid = np.vstack((new, ids[EDGE]))
    strip = strips(2, COUNT)
    if eye.side == 0:
        pass
    # Texture: a narrow band just inside the painted opening, which the maps paint as wet skin.
    half = np.minimum(1.4, .45*np.linalg.norm(loop - loop[(COUNT - np.arange(COUNT)) % COUNT], axis=1) + .1)
    sheet = np.vstack((edge[:, :2] - half[:, None]*n, edge[:, :2]))
    front = eye.sheet
    a, b, c = sheet[strip].transpose(1, 0, 2)
    turn = ((b - a)[:, 0]*(c - a)[:, 1] - (b - a)[:, 1]*(c - a)[:, 0]).sum()
    if turn > 0:
        strip = strip[:, ::-1]
    uv, mat = front.texture(sheet, strip)
    skin.replace(np.zeros(len(skin.tri), bool), grid.ravel()[strip], uv, mat)
    eye.back_ids = new


class Cover:
    """Keeps the globe under the skin wherever a brow or temple falls away steeply."""
    def __init__(self, front, loop):
        self.skin, self.loop = Relief(front), loop

    def __call__(self, q):
        q = q.copy()
        xy = q[:, :2]
        gap = np.where(inside(self.loop, xy), 0., distance(self.loop, xy))
        push = gap > 2.
        deep = self.skin.deepest(xy[push])
        # The globe has long triangles. Away from the lid each point also clears the creases between it and the next.
        for reach in (3., 4.5):
            deep = np.maximum(deep, np.where(gap[push] > 2. + reach, self.skin.deepest(xy[push], reach), -1e9))
        q[push, 2] = np.maximum(q[push, 2], deep + 1.4*step(2., 7., gap[push]))
        return q


def polar(eye, angles, spokes=32):
    """Chart points on a sphere around the line of sight, rows of equal angle."""
    phi = 2.*np.pi*np.arange(spokes)/spokes
    r = eye.radius*np.sin(angles)[:, None]
    q = np.stack((eye.centre[0] + r*np.cos(phi), eye.centre[1] + r*np.sin(phi),
                  np.broadcast_to(eye.back - eye.radius*np.cos(angles)[:, None], (len(angles), spokes))), -1)
    return q, phi


def tile(kind, number):
    """Corner and size of a tile in the eye atlas: two whites above eight irises."""
    if kind == 'sclera':
        return np.array((.5*number, .5)), .5
    return np.array((.25*(number % 4), .25*(1 - number//4))), .25


def ball(eye, iris_tile=0, sclera_tile=0, spokes=32):
    """The opaque eye: a sunken iris inside the white. Returns chart points, faces, UV and an iris flag."""
    lim = np.arcsin(eye.iris/eye.radius)
    share = np.array((.0, .17, .33, .42, .55, .70, .84, .95, 1.))
    white = np.concatenate(([lim], lim + (np.radians(112.) - lim)*np.array((.045, .11, .22, .36, .52, .70, .86, 1.))))
    q_iris, phi = polar(eye, np.arcsin(share*eye.iris/eye.radius), spokes)
    plane = eye.back - eye.radius*np.cos(lim)
    # A shallow bowl that dips towards the pupil, close to what a real cornea shows after bending the light.
    q_iris[..., 2] = plane + (.55*step(1., .80, share) + .35*step(.80, .40, share) + .9*step(.40, .25, share))[:, None]
    q_white, _ = polar(eye, white, spokes)
    q = np.concatenate((q_iris, q_white))
    faces = np.concatenate((strips(len(share), spokes), strips(len(white), spokes) + len(share)*spokes))
    ring = np.concatenate((share*.47, .49*white/np.radians(112.)))
    corner, size = np.empty((len(q), 2)), np.empty(len(q))
    for rows_, kind, number in ((slice(0, len(share)), 'iris', iris_tile), (slice(len(share), None), 'sclera', sclera_tile)):
        corner[rows_], size[rows_] = tile(kind, number)
    uv = corner[:, None] + size[:, None, None]*(.5 + ring[:, None, None]*np.stack((np.cos(phi), -np.sin(phi)), -1))
    flag = np.repeat(np.arange(len(q)) < len(share), spokes)
    q, uv = q.reshape(-1, 3), uv.reshape(-1, 2)
    a, b, c = q[faces, :].transpose(1, 0, 2)
    solid = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-9
    faces = faces[solid]
    return q, orient(q, faces, eye), uv, flag


def orient(q, faces, eye):
    """Turn faces away from the centre of the globe. The chart is the world turned about X, so the same side is out."""
    a, b, c = q[faces].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    out = (a + b + c)/3. - np.array((*eye.centre, eye.back))
    wrong = (normal*out).sum(1) < 0
    faces = faces.copy()
    faces[wrong] = faces[wrong][:, ::-1]
    return faces


def film(eye, edge, spokes=40):
    """The clear front of the eye: cornea and tear film, with the shade that the lids cast on it.

    The film stays put when the eye turns and only its bulge travels, so the
    shade can rest under the lids. Returns the strength of that shade as well.
    """
    lim = np.arcsin(eye.iris/eye.radius)
    angles = np.concatenate((lim*np.array((0., .16, .32, .48, .64, .78, .90, 1., 1.12)),
                             np.linspace(1.25*lim, np.radians(80.), 9)))
    q, phi = polar(eye, angles, spokes)
    q[..., 2] -= eye.bulge(q[..., :2]) + .05
    ring = angles/angles[-1]
    uv = .5 + .23*ring[:, None, None]*np.stack((np.cos(phi), -np.sin(phi)), -1)
    faces = strips(len(angles), spokes)
    q, uv = q.reshape(-1, 3), uv.reshape(-1, 2)
    a, b, c = q[faces].transpose(1, 0, 2)
    faces = faces[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-9]
    xy = q[:, :2]
    loop = edge[:, :2]
    span = np.ptp(loop[:, 1])
    order = np.argsort(loop[:SPAN + 1, 0])
    top = np.interp(xy[:, 0], loop[:SPAN + 1, 0][order], loop[:SPAN + 1, 1][order])
    low_ids = np.arange(SPAN, COUNT + 1) % COUNT
    order = np.argsort(loop[low_ids, 0])
    low = np.interp(xy[:, 0], loop[low_ids, 0][order], loop[low_ids, 1][order])
    along = (xy[:, 0] - loop[:, 0].min())/np.ptp(loop[:, 0])
    shade = .80*step(.70*span, -.04*span, xy[:, 1] - top)
    shade = 1. - (1. - shade)*(1. - .30*step(.22*span, -.02*span, low - xy[:, 1]))
    along = along if eye.side else 1. - along            # 0 at the nose, 1 at the temple
    # The caruncle shows beside the white at the nose, so that end stays lighter.
    shade = 1. - (1. - shade)*(1. - np.maximum(.46*step(.26, .06, along), .80*step(.72, .98, along)))
    return q, orient(q, faces, eye), uv, shade


def tear(eye, edge, lip):
    """A thin bead of water where the lower lid meets the eye. Rows from the lid to the globe."""
    loop = np.arange(SPAN - 1, COUNT + 2) % COUNT
    e, o = edge[loop], lip[loop]
    n = (o - e)[:, :2]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    thin = np.minimum(1., .25 + 1.6*np.minimum(np.arange(len(loop)), len(loop) - 1 - np.arange(len(loop)))/6.)[:, None]
    a = e + (o - e)*.30*thin
    a[:, 2] -= .03
    b = e.copy()
    b[:, :2] -= .22*n*thin
    b[:, 2] = np.minimum(b[:, 2], eye.front(b[:, :2])) - .20*thin[:, 0]
    c = e.copy()
    c[:, :2] -= .75*n*thin
    c[:, 2] = eye.front(c[:, :2]) - .055
    q = np.stack((a, b, c))
    along = np.linspace(0., 1., len(loop))
    uv = np.stack(np.broadcast_arrays(.02 + .96*along[None], np.array((.99, .97, .95))[:, None]), -1)
    return q.reshape(-1, 3), strips(3, len(loop), closed=False), uv.reshape(-1, 2), loop


def caruncle(eye, edge):
    """The moist corner by the nose, between the inner edges of both lids and the globe.

    Returns its blend from the white, 0, to flesh, 1, and the light left beside the lids as well.
    """
    first = SPAN - 4
    upper, lower = np.arange(first, SPAN + 1), np.arange(COUNT - first, SPAN - 1, -1)
    across = np.linspace(0., 1., 7)
    a, b = edge[upper], edge[lower]
    q = a[None] + (b - a)[None]*across[:, None, None]
    s = (T[upper] - T[first])/(1. - T[first])           # 0 on the white, 1 in the corner
    lid = q[..., 2]
    ball_ = eye.globe(q[..., :2])
    round_ = 4.*across*(1. - across)
    body = ball_ - .02 + (lid + .5 - ball_)*step(.1, .9, s)[None]
    body -= round_[:, None]*.75*np.exp(-((s - .62)/.22)**2)[None]
    body[:, 0] = ball_[:, 0] + .5
    q[..., 2] = np.maximum(np.minimum(body, ball_ + .5), lid - .2)
    uv = .5 + .074*np.stack(np.broadcast_arrays(s[None] - .5, across[:, None] - .5), -1)
    rim = (2.*across - 1.)[:, None]**2                  # 1 against the lids
    blend = step(.05, .95, s[None] + .22*(1. - rim)*np.sin(np.pi*s)[None] - .12*rim)
    blend = np.stack((blend, 1. - .5*rim**2*np.ones_like(s)[None]), -1)
    return q.reshape(-1, 3), strips(len(across), len(upper), closed=False), uv.reshape(-1, 2), upper, lower, blend.reshape(-1, 2)


def lashes(eye, edge, lip, seed, length, count=34, curl=.8, lower=True):
    """Clumps of lashes on narrow cards. Returns points, faces, UV and the lid position of every point."""
    rng = np.random.default_rng(seed)
    points, faces, uvs, roots = [], [], [], []
    centre = np.array((*eye.centre, eye.back))
    rowsets = [(True, count, length, 1.)] + ([(False, count*2//5, length*.38, .6)] if lower else [])
    for upper, number, size, width in rowsets:
        for k in range(number):
            along = (k + rng.uniform(.2, .8))/number
            t = .035 + (.86 if upper else .62)*along + (0. if upper else .06)
            pos = np.interp(t, T[:SPAN + 1], np.arange(SPAN + 1.))
            pos = pos if upper else COUNT - pos
            j = int(pos) % COUNT
            w, j2 = pos - int(pos), (j + 1) % COUNT
            at = lambda row: row[j]*(1. - w) + row[j2]*w
            root = at(edge)*.35 + at(lip)*.65
            side = at(np.roll(lip, -1, 0)) - at(np.roll(lip, 1, 0))
            side /= np.linalg.norm(side)
            out = root - centre
            out /= np.linalg.norm(out)
            up = np.array((0., -1., 0.)) if upper else np.array((0., 1., 0.))
            fan = eye.sign*(-(1. - t)*.75 + .30*t + .12) + rng.normal(0., .10)
            grow = size*(.62 + .55*np.sin(np.pi*np.clip(.12 + .80*(1. - t), 0., 1.)))*rng.uniform(.82, 1.12)
            start = out*.95 + up*(-.10 if upper else .45) + np.array((fan*.55, 0., 0.))
            s = np.linspace(0., 1., 5)[:, None]
            bend = up*curl*(1. if upper else .35)
            line = root + grow*(start*s + (bend + np.array((fan*.35, 0., 0.)))*s*s*.62)
            half = width*rng.uniform(1.0, 1.4)
            turn = side + out*rng.normal(0., .16)
            strip = np.concatenate((line - turn*half, line + turn*half*1.05))
            variant = rng.integers(0, 8)
            u0, v0 = (variant % 4)/4., (variant//4)/2.
            u = np.repeat((u0 + .008, u0 + .242), len(s))
            v = v0 + .01 + .48*np.tile(s[:, 0], 2)
            flip = rng.random() < .5
            uvs.append(np.stack((u[::-1] if flip else u, np.tile(v[:len(s)], 2)), 1))
            f = strips(2, len(s), closed=False)
            faces.append(f + sum(map(len, points)))
            points.append(strip)
            roots.append(np.column_stack((np.full(2*len(s), pos), np.tile(s[:, 0], 2), np.full(2*len(s), upper))))
    return np.vstack(points), np.vstack(faces), np.vstack(uvs), np.vstack(roots)
