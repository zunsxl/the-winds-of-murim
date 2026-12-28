"""Part the lips along the measured line and model what lies behind them.

Loop points run from the chart's left corner over the upper lip to the right
corner and back along the lower lip. Sizes of the teeth are in millimetres of
an average adult and scale with the person's iris.
"""
import numpy as np

import face_chart as fc
from face_chart import step
from face_mesh import Relief, open_loop, strips

SPAN = 30
COUNT = 2*SPAN
ROLL, SEAM = 0, 1                       # rows: the hidden inner turn of the lip and its visible edge
UPPER_ROWS = np.array((0., .30, .95, 2.1, 3.6, 5.4, 7.8, 10.8))
LOWER_ROWS = np.array((0., .30, .95, 2.2, 4.2, 6.8, 9.8, 13.))
TEETH = (8.6, 6.7, 7.7, 7.0, 6.8, 10.2)  # widths from the middle outwards
LOWER_TEETH = (5.4, 6.0, 6.9, 7.1, 7.2, 11.)
IRIS_MM = 5.9


def spread():
    k = np.arange(SPAN + 1)/SPAN
    t = .5*k + .5*(.5 - .5*np.cos(np.pi*k))
    upper = np.concatenate(([.5], np.ones(SPAN - 1), [.5], np.zeros(SPAN - 1)))
    for _ in range(2):
        upper = .5*upper + .25*(np.roll(upper, 1) + np.roll(upper, -1))
    return np.concatenate((t, t[-2:0:-1])), upper


T, UP = spread()


def scale(i):
    """Chart units per millimetre of an average adult, from the measured iris."""
    return fc.LIDS[i][2]/IRIS_MM


def contact(i, settings, t):
    """Chart points of the closed lips from 0, the chart's left corner, to 1.

    "lips" in face.json moves the ends of the cut, for a corner that lies buried under a moustache.
    A parted smile may need its own measured upper edge opposite the lower one.
    """
    if 'upper_lip' in settings:
        edge = np.array(settings['upper_lip'], 'd')
        x = edge[0, 0] + (edge[-1, 0] - edge[0, 0])*t
        return x, np.interp(x, *edge.T)
    left, right, heights = fc.LIPS[i][:3]
    a, b = settings['lips'] if 'lips' in settings else (left, right)
    x = a + (b - a)*t
    return x, fc.contact(heights, (x - left)/(right - left))


def line(i, settings=()):
    """The closed lip line. It opens only where the person shows teeth at rest."""
    x, y = contact(i, settings, T)
    if 'parted' in settings:            # chart points of the lower lip under a toothy smile
        bite = np.array(settings['parted'], 'd')
        low = np.interp(x, *bite.T)
        inside = step(bite[0, 0] - 1., bite[0, 0] + 5., x)*step(bite[-1, 0] + 1., bite[-1, 0] - 5., x)
        y = y + np.where(np.arange(COUNT) > SPAN, np.maximum(low - y, 0.)*inside, 0.)
    return np.stack((x, y), 1)


def outward(loop):
    round_ = loop + np.stack((np.zeros(COUNT), np.where(np.arange(COUNT) <= SPAN, -1., 1.)*5.*np.sqrt(4.*T*(1.-T))), 1)
    d = np.roll(round_, -1, 0) - np.roll(round_, 1, 0)
    n = np.stack((d[:, 1], -d[:, 0]), 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    for _ in range(2):
        n = n + .5*(np.roll(n, 1, 0) + np.roll(n, -1, 0))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
    return n


def cut(head, skin, i, settings):
    """Part the lips. Returns the ring vertices, the lining rows in chart units and the skin before the cut."""
    loop = line(i, settings)
    n = outward(loop)
    rings = loop + (UPPER_ROWS[:, None]*UP + LOWER_ROWS[:, None]*(1. - UP))[..., None]*n
    # The hidden turns of both lips overlap a little, so that no gap shines through a closed mouth.
    rings[ROLL] -= .9*(step(0., .10, T)*step(1., .90, T))[:, None]*n
    low, high = rings.min((0, 1)) - 26., rings.max((0, 1)) + 26.
    kept = {}

    def depth(front, rings, base):
        middle = step(0., .10, T)*step(1., .90, T)
        # Smooth along the lips, but leave the outer rows and the corners on the old surface.
        soft = base
        for _ in range(2):
            soft = .5*soft + .25*(np.roll(soft, 1, 1) + np.roll(soft, -1, 1))
        base = base + (soft - base)*step(len(base) - 2., 2., np.arange(len(base)))[:, None]*(.25 + .75*middle)
        # Next to the seam the chart may show the other lip hanging over. Each lip turns back towards it.
        for r in range(4, 0, -1):
            base[r] += np.maximum(base[r + 1] - .12 - base[r], 0.)*middle
        out = base.copy()
        turn = base[2] + .15 + 1.25*middle
        # Both lips turn in to the same depth, so an overhanging one gets an underside.
        out[ROLL] = np.maximum(turn, turn[-np.arange(COUNT)])
        out[SEAM] = base[2] + .04 + .20*middle
        kept['rows'], kept['skin'] = lining(front, loop, n, out[ROLL], i), Relief(front)
        return out

    ids = open_loop(head, skin, rings, depth, (*low, *high), window=settings.get('mouth_window', (-18., 30.)), pitch=4.)
    return ids, kept['rows'], kept['skin']


def lining(front, loop, n, edge, i):
    """Rows of the inner cheek and lips, from the turned edge back to the throat."""
    centre = loop.mean(0)
    rows = [np.column_stack((loop, edge))]
    low, high = front.box[:2] + np.full(2, 2.), front.box[2:] - np.full(2, 2.)
    half, k, relief = np.ptp(loop[:, 0])*.5, scale(i), Relief(front)
    # Out along the lip normal, back in depth, half width in millimetres, and the least skin in front of it.
    for out, back, wide, cover in ((.5, 2.2, 0., .8), (3.4, 5.4, 0., 3.), (8., 11., 25., 6.), (13., 22., 32., 8.),
                                   (11., 42., 32., 9.), (5., 62., 15., 9.)):
        narrow = max(wide*k/half, 1.) if back < 50. else wide*k/half
        side = 1. - .7*np.maximum(step(.12, 0., T), step(.88, 1., T))*step(12., 4., back)
        row, open_ = np.zeros((COUNT, 3)), np.ones(COUNT, bool)
        # Hollow cheeks and a slim jaw leave less room, so pull such points in until the skin covers them.
        for pull in (1., .92, .84, .76, .68, .60, .52):
            xy = centre + ((loop - centre)*(narrow, 1.) + n*out*np.array((0. if wide else 1., 1.))*side[:, None])*pull
            reach = relief.deepest(xy.clip(low, high), 2.5) if cover > 1. else front.surface(xy.clip(low, high))[0]
            reach = np.where(reach < -1e8, 150., reach)         # beside the face there is no skin at all
            row[open_] = np.column_stack((xy, np.maximum(edge + back, reach + cover)))[open_]
            open_ &= reach + cover > edge + back + 5.
            if back < 8. or not open_.any():
                break
        rows.append(row)
    end = rows[-1].copy()
    end[:] = end.mean(0) + (0., 0., 4.)
    rows.append(end)
    return np.stack(rows)


def settle(shift, lips, kin):
    """Keep a closed mouth together when fitting a sculpted moustache.

    Nearest-surface transfers can put the upper and lower lip on opposite
    sides of a fold. Give the seam and its turn one displacement, sampled
    from both lips. Fade into the cheek and down the inner lining. Teeth,
    gums and tongue keep their own anchors.
    """
    edge = shift[lips]
    cover = edge[SEAM:SEAM+3].mean(0)
    cover = (cover + cover[-np.arange(COUNT)])*.5
    for _ in range(2):
        cover = .5*cover + .25*(np.roll(cover, -1, 0) + np.roll(cover, 1, 0))
    blend = np.array((1., 1., .93, .68, .34, .1, 0., 0.))[:, None, None]
    shift[lips] = edge + (cover - edge)*blend
    # A paint seam may have split a lip edge. Keep each inserted point on it.
    moving = set(lips.ravel())
    for child, a, b, share in kin:
        child, a, b = int(child), int(a), int(b)
        if min(child, a, b) >= 0 and (a in moving or b in moving):
            shift[child] = (1. - share)*shift[a] + share*shift[b]
            moving.add(child)
    follow = np.array((1., 1., .95, .72, .38, .12, 0., 0.))[:, None, None]
    return (cover*follow).reshape(-1, 3)


def arch(widths, half, reach):
    """Centre, direction and width of each tooth of one side on an ellipse, in millimetres."""
    phi = np.linspace(0., np.radians(88.), 400)
    x, d = half*np.sin(phi), reach*(1. - np.cos(phi))
    s = np.concatenate(([0.], np.cumsum(np.hypot(np.diff(x), np.diff(d)))))
    middle = np.cumsum(widths) - np.array(widths)*.5
    at = np.interp(middle, s, phi)
    tangent = np.stack((half*np.cos(at), reach*np.sin(at)), 1)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    return np.stack((half*np.sin(at), reach*(1. - np.cos(at))), 1), tangent


def tooth(width, height, thick, kind, sides=10):
    """One tooth: rows of a rounded section from the neck, 0, to the biting edge. x across, y along, z outwards."""
    a = 2.*np.pi*(np.arange(sides) + .5)/sides
    cx, cz = np.sign(np.cos(a))*abs(np.cos(a))**.55, np.sign(np.sin(a))*abs(np.sin(a))**.75
    wide = np.array((.74, .88, .99, 1., .95, .80))
    deep = np.array((.95, 1., .92, .70, .42, .22)) if kind < 3 else np.array((.9, 1., 1.02, 1., .92, .62))
    along = np.array((0., .18, .45, .72, .94, 1.))
    if kind == 2:
        wide[-1] = .42
    lean = np.array((-.10, .0, .06, .02, -.06, -.10))*thick
    q = np.stack((np.outer(wide*width*.5*.97, cx), np.broadcast_to((along*height)[:, None], (6, sides)),
                  np.outer(deep*thick*.5, cz) + lean[:, None]), -1)
    tip = np.array((0., height*(1.0 if kind != 2 else 1.05), lean[-1]))
    faces = strips(6, sides)
    last = 5*sides
    cap = np.stack((np.full(sides, 6*sides), last + np.arange(sides), last + (np.arange(sides) + 1) % sides), 1)
    uv = np.stack((np.broadcast_to(np.arange(sides)/sides, (6, sides)), np.broadcast_to(along[:, None], (6, sides))), -1)
    return (np.vstack((q.reshape(-1, 3), tip)), np.vstack((faces, cap)),
            np.vstack((uv.reshape(-1, 2), (.5, 1.))))


def teeth(k, upper, seed):
    """A row of twelve teeth and its gum. Millimetres scaled by k. y grows towards the biting edge."""
    rng = np.random.default_rng(seed)
    widths = TEETH if upper else LOWER_TEETH
    half, reach = (25.5, 36.) if upper else (23.5, 34.)
    centre, tangent = arch(widths, half, reach)
    heights = (10.2, 9.0, 10.2, 8.6, 8.2, 7.4) if upper else (8.6, 8.8, 10., 8.8, 8.2, 7.2)
    points, faces, uvs, back = [], [], [], []
    for side in (-1., 1.):
        for j, width in enumerate(widths):
            q, f, uv = tooth(width, heights[j]*rng.uniform(.96, 1.03), (6.4, 6.0, 7.2, 8., 8.4, 9.8)[j], j)
            turn = rng.normal(0., .05)
            q[:, 0] += turn*q[:, 2]
            q[:, 1] += (heights[0] - heights[j]) + rng.normal(0., .15)       # biting edges line up
            t = tangent[j]*(side, 1.)
            out = np.array((t[1]*side, -t[0]*side))                           # towards the lips
            xz = centre[j]*(side, 1.) + q[:, :1]*t*side + q[:, 2:]*out - out*2.6
            faces.append(f + sum(map(len, points)))
            points.append(np.stack((xz[:, 0], q[:, 1], xz[:, 1]), 1))
            uvs.append(np.stack((.02 + .46*(j + uv[:, 0]*.9)/6., .985 - .47*uv[:, 1]), 1))
            back.append(np.full(len(q), centre[j, 1]))
    n_teeth = sum(map(len, points))
    phi = np.radians(np.linspace(-88., 88., 37))
    ridge = np.stack((half*np.sin(phi), reach*(1. - np.cos(phi))), 1)
    out = np.stack((reach*np.sin(phi)*0. + half*0. + np.sin(phi), -np.cos(phi)), 1)
    bumps = .5 + .5*np.cos(np.linspace(-88., 88., 37)*.42)
    rows = []
    for y, z in ((2.4, .7), (.6, 1.5), (-2.4, 1.6), (-6.5, .4), (-7.5, -4.), (-2., -8.), (2.2, -6.6)):
        xz = ridge + out*(z - 2.6)
        rows.append(np.stack((xz[:, 0], np.full(37, y) + (y > 2.)*bumps*.0, xz[:, 1]), 1))
    gum = np.stack(rows)
    faces.append(strips(len(rows), 37, closed=False) + n_teeth)
    points.append(gum.reshape(-1, 3))
    uvs.append(np.stack(np.broadcast_arrays(.52 + .46*np.linspace(0., 1., 37)[None],
                                            .98 - .46*np.linspace(0., 1., len(rows))[:, None]), -1).reshape(-1, 2))
    back.append(np.tile(ridge[:, 1], len(rows)))
    return np.vstack(points)*k, np.vstack(faces), np.vstack(uvs), np.concatenate(back)


def tongue(k, length=46., width=19.):
    """A flattened tube from the throat to the tip. x across, y down, z back from the front teeth."""
    s = np.linspace(0., 1., 13)
    a = 2.*np.pi*np.arange(14)/14
    half = width*np.sqrt(np.maximum(0., 1. - np.maximum(0., (s - .62)/.385)**2.2))*(.86 + .14*np.sin(np.pi*s))
    thick = 7.5*(1. - .55*s)*np.sqrt(np.maximum(.02, 1. - s**7))
    top = 1.5 + 3.*(1. - s)**2 - 5.*np.sin(np.pi*s)*.55
    x = half[:, None]*np.cos(a)
    y = top[:, None] + thick[:, None] - thick[:, None]*np.sin(a)
    y += 1.4*np.exp(-(x/2.2)**2)*(np.sin(a) > .5)*np.sin(np.pi*s)[:, None]
    z = np.broadcast_to((length*(1. - s))[:, None], x.shape)
    q = np.stack((x, y, z), -1)*k
    uv = np.stack(np.broadcast_arrays(.02 + .46*np.arange(14)[None]/14., .02 + .46*s[:, None]), -1)
    return q.reshape(-1, 3), strips(13, 14), uv.reshape(-1, 2), (length*(1. - s))[:, None].repeat(14, 1).ravel()


class Arch:
    """Where the teeth stand: an ellipse seen from above, fitted behind the closed lips."""
    def __init__(self, i, rows, skin, settings):
        self.k = k = scale(i)
        edge = rows[0]
        self.centre = np.array(((edge[0, 0] + edge[SPAN, 0])*.5, np.interp(.5, T[:SPAN + 1], edge[:SPAN + 1, 1])))
        x, y = np.meshgrid(np.linspace(-21., 21., 29)*k, np.linspace(-8., 9., 12)*k)
        xy = np.stack((x.ravel(), y.ravel()), 1) + self.centre
        self.front = 0.
        room = skin.deepest(xy) - self.depth(xy[:, 0])
        self.front = room[room > -1e8].max() + settings.get('teeth_in', 2.2)*k

    def depth(self, x):
        """Foremost point of the teeth at a chart x."""
        s = (abs(x - self.centre[0])/(25.5*self.k)).clip(0., .995)
        return self.front + 36.*self.k*(1. - np.sqrt(1. - s*s))

    def cover(self, x):
        """Where skin has to lie to clear the teeth. The molars stand further out than the line of the arch."""
        s = (abs(x - self.centre[0])/(29.4*self.k)).clip(0., .995)
        return self.front - 1.3*self.k + 36.*self.k*(1. - np.sqrt(1. - s*s))


def interior(i, rows, skin, settings):
    """All parts behind the lips in chart units with their dye and how they follow the jaw."""
    place = Arch(i, rows, skin, settings)
    k, centre, front = place.k, place.centre, place.front
    drop = settings.get('teeth_drop', 1.6)*k
    points, faces, uvs, dyes, jaw, follow, kinds = [], [], [], [], [], [], []

    def add(q, f, uv, dye, w, lip, kind):
        faces.append(f + sum(map(len, points)))
        points.append(q)
        uvs.append(uv)
        dyes.append(np.broadcast_to(dye, (len(q), 3)))
        jaw.append(np.broadcast_to(w, len(q)).astype('d'))
        follow.append(np.broadcast_to(lip, len(q)).astype('d'))
        kinds.append(np.full(len(q), kind))

    count = rows.shape[0]
    shade = np.array((1., .95, .86, .74, .58, .44, .32, .24))[:count]
    uv = np.stack(np.broadcast_arrays(.52 + .46*(np.arange(COUNT + 1) % COUNT)[None, :COUNT]/COUNT,
                                      .48 - .46*np.linspace(0., 1., count)[:, None]), -1)
    lip = np.array((1., 1., 1., .85, .4, .1, 0., 0.))[:count]
    # The last row is one point, so its strip is a fan: the first half of the triangles only.
    sheet = np.vstack((strips(count - 1, COUNT), strips(count, COUNT)[(count - 2)*COUNT:(count - 1)*COUNT]))
    add(rows.reshape(-1, 3), sheet, uv.reshape(-1, 2), np.repeat(shade, COUNT)[:, None]*np.ones(3),
        np.nan, np.repeat(lip, COUNT), 0)
    enamel = np.array(settings.get('enamel', (.86, .78, .70)))
    for upper in (True, False):
        q, f, uv, back = teeth(k, upper, 60 + 2*i + upper)
        size = (10.2 if upper else 8.6)*k
        if upper:
            y = centre[1] + drop - size + q[:, 1]
        else:
            y = centre[1] + drop - settings.get('overbite', 1.7)*k + size - q[:, 1]
        chart = np.stack((centre[0] + q[:, 0], y, front + (0. if upper else 2.3*k) + q[:, 2]), 1)
        gum = uv[:, 0] > .5
        chart[gum, 2] = np.maximum(chart[gum, 2], skin.deepest(chart[gum, :2]) + 2.*k)
        dark = np.interp(back, (0., 10., 24., 40.), (1., .90, .60, .34))[:, None]
        add(chart, f, uv, dark*np.where(gum[:, None], 1., enamel), 0. if upper else 1., 0., 1 if upper else 2)
    q, f, uv, back = tongue(k)
    low = centre[1] + drop - settings.get('overbite', 1.7)*k
    chart = np.stack((centre[0] + q[:, 0], low + 2.4*k + q[:, 1], front + 7.5*k + q[:, 2]), 1)
    add(chart, f, uv, np.interp(back, (0., 14., 44.), (1., .82, .30))[:, None], 1., 0., 3)
    points[-1][:, 2] = np.maximum(points[-1][:, 2], skin.deepest(points[-1][:, :2]) + 3.*k)
    q, f = np.vstack(points), np.vstack(faces)
    kinds = np.concatenate(kinds)
    return dict(q=q, faces=wind(q, f, kinds, rows), uv=np.vstack(uvs), dye=np.vstack(dyes), jaw=np.concatenate(jaw),
                follow=np.concatenate(follow), kind=kinds, k=k, arch=place)


def wind(q, faces, kinds, rows):
    """Teeth and tongue face outwards, the lining faces the space inside the mouth."""
    a, b, c = q[faces].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    middle = (a + b + c)/3.
    kind = kinds[faces[:, 0]]
    out = np.zeros_like(middle)
    axis = np.array((rows[0][:, 0].mean(), rows[0][:, 1].mean(), 0.))
    out[kind == 0] = ((axis + (0., 0., 1.)*middle) - middle)[kind == 0]
    flip = (normal*out).sum(1) < 0
    flip[kind == 0] = flip[kind == 0].mean() > .5          # the lining is one sheet and keeps one side
    # Each closed part keeps one winding. Its signed volume tells which way it faces.
    # Measure it from the middle of the part, because teeth and gums are open at the neck.
    parts = _parts(faces, len(q))
    label = parts[faces[:, 0]]
    count = np.maximum(np.bincount(label, minlength=parts.max() + 1), 1)
    heart = np.stack([np.bincount(label, middle[:, k], parts.max() + 1)/count for k in range(3)], 1)[label]
    volume = np.bincount(label, ((a - heart)*np.cross(b - heart, c - heart)).sum(1), parts.max() + 1)
    solid = kind != 0
    flip[solid] = volume[label[solid]] < 0
    faces = faces.copy()
    faces[flip] = faces[flip][:, ::-1]
    return faces


def _parts(faces, count):
    mark = np.arange(count)
    while True:
        low = mark[faces].min(1)
        new = mark.copy()
        for k in range(3):
            np.minimum.at(new, faces[:, k], low)
        new = new[new]
        if (new == mark).all():
            return np.unique(mark, return_inverse=True)[1]
        mark = new
