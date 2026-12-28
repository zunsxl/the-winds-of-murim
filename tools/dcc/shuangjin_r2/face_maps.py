"""Face chart, head skin and the shared eye, lash and mouth textures. Python 3.12.

`bake(p)` edits the working maps that bake.py copied from the pinned set. All
work happens on the frontal chart of face_chart.py, so a repair is written
once in chart units and lands on every island that shows it. Repairs of one
person are listed in cast/<NN>/face.json.
"""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, grey_closing

import core
import face_chart as fc
import face_eyes
import face_marks
import face_mouth
from face_chart import step

LUMA = np.array((.2126, .7152, .0722))
NECK = 420.                                     # chart height where the work on the throat ends


class Sheet:
    """The texels of one atlas that show the head, with their place on the chart."""
    def __init__(self, p, head, face):
        self.p, self.face = p, face
        self.maps, self.extra = {}, {}
        for tag in core.TAGS:
            with Image.open(core.map_path(p, tag, face)) as im:
                raw = np.asarray(im)
            self.maps[tag] = raw[..., :3].astype('f')
            self.extra[tag] = raw[..., 3] if raw.shape[2] == 4 else None
        self.before = {tag: m.copy() for tag, m in self.maps.items()}
        q = head.to_chart(head.v)
        pick = head.face == face
        if not face:
            mid = q[head.tri].mean(1)
            pick &= (mid[:, 1] < NECK) & (abs(mid[:, 0] - 128.) < 190.) & (mid[:, 2] < 330.)
        self.q, self.uv = q[head.tri[pick]], head.uv[pick]
        self.at = {}
        for size in {m.shape[0] for m in self.maps.values()}:
            place = [[], [], []]
            for j, r, c, w in fc.raster(self.uv*[size, -size] + [-.5, size - .5], size):
                for part, value in zip(place, (r, c, np.einsum('ijk,ij->ik', self.q[j], w))):
                    part.append(value)
            self.at[size] = tuple(map(np.concatenate, place))

    def texels(self, tag):
        """Row, column and chart position of every texel of a map."""
        return self.at[self.maps[tag].shape[0]]

    def edit(self, tag, change):
        """change(colours, x, y, depth) returns the new values of the texels."""
        r, c, q = self.texels(tag)
        m = self.maps[tag]
        m[r, c] = change(m[r, c], *q.T)

    def skin(self, tag='D'):
        """Share of skin or hair at the texels of a map, from the pinned mask."""
        r, c, q = self.texels(tag)
        mask = self.before['MSK']
        scale = mask.shape[0]/self.maps[tag].shape[0]
        return mask[(r*scale).astype(int), (c*scale).astype(int)].sum(1)/255.

    def save(self):
        for tag, m in self.maps.items():
            changed = abs(m - self.before[tag]).max(-1) > .4
            if not changed.any():
                continue
            r, c, _ = self.texels(tag)
            filled = np.zeros(m.shape[:2], bool)
            filled[r, c] = True
            with Image.open(core.map_path(self.p, tag, self.face)) as im:
                raw = np.array(im)
            out = np.rint(m.clip(0, 255)).astype('u1')
            raw[..., :3][changed] = out[changed]
            # Carry a repaired edge into the padding around its island.
            touched = np.zeros_like(filled)
            touched[r, c] = changed[r, c]
            far, (row, col) = distance_transform_edt(~filled, return_indices=True)
            pad = ~filled & (far < 26) & touched[row, col]
            raw[..., :3][pad] = out[row[pad], col[pad]]
            if self.extra[tag] is not None:
                raw[..., 3][changed | pad] = 255
            write(Image.fromarray(raw), core.map_path(self.p, tag, self.face))


def write(image, path):
    """Several people bake at once. Never leave a half written shared file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f'.{os.getpid()}.tmp')
    image.save(temp, 'PNG', compress_level=4)
    os.replace(temp, path)


def view(head, face, body, tag='D', size=2048, turn=0.):
    """The chart as an image, with the depth and the frontmost triangle."""
    return fc.front(head, (face.maps[tag], body.maps[tag]), size, turn)


def lay(sheet, tag, image, before, depth, turn=0.):
    """Write the difference of two chart images to the skin that the chart shows."""
    size = len(image)
    delta = image - before

    def change(rgb, x, y, d):
        x, y, d = fc.turned(np.stack((x, y, d), 1), turn).T
        near = (x > 1) & (x < 255) & (y > 1) & (y < 255)
        out = rgb.copy()
        at = np.stack((x[near], y[near]), 1)*(size/fc.UNITS) - .5
        seen = step(3.2, 1.2, abs(fc.sample(depth, *at.T) - d[near]))
        out[near] += fc.sample(delta, *at.T)*seen[:, None]
        return out
    sheet.edit(tag, change)


def folds(i, sheet, depth, reach=9):
    """Carry visible paint a little way under the folds beside lids and lips.

    The new flat skin there can show texels that lay hidden before, and they hold old shadow and hair.
    """
    boxes = [(min(lx, rx) - 18., (ly + ry)*.5 - 22., max(lx, rx) + 18., (ly + ry)*.5 + 24.)
             for lx, ly, rx, ry in fc.LANDMARKS[i][:2]]
    left, right, heights = fc.LIPS[i][:3]
    boxes.append((left - 20., np.min(heights) - 18., right + 20., np.max(heights) + 22.))
    for tag in ('D', 'N', 'ORM'):
        r, c, q = sheet.texels(tag)
        x, y, d = q.T
        pick = np.zeros(len(q), bool)
        for x0, y0, x1, y1 in boxes:
            pick |= (x > x0) & (x < x1) & (y > y0) & (y < y1) & (d < 100.)
        if not pick.any():
            continue
        r, c, q = r[pick], c[pick], q[pick]
        behind = q[:, 2] - fc.sample(depth, *(q[:, :2]*(len(depth)/fc.UNITS) - .5).T)
        seen, lost = behind < .35, behind > .35
        m = sheet.maps[tag]
        open_ = np.ones(m.shape[:2], bool)
        open_[r[seen], c[seen]] = False
        place = np.zeros((*m.shape[:2], 2), 'f')
        place[r, c] = q[:, :2]
        far, (row, col) = distance_transform_edt(open_, return_indices=True)
        a, b = r[lost], c[lost]
        row, col = row[a, b], col[a, b]
        near = (far[a, b] < reach*len(m)/2048.) & (np.linalg.norm(place[row, col] - place[a, b], axis=1) < 3.5)
        m[a[near], b[near]] = m[row[near], col[near]]


def tone(sheet, gain):
    """Shift the hue of all head skin a little, for a face that is greyer than the hands. The neck takes less."""
    def change(rgb, x, y, d):
        r, c, _ = sheet.texels('D')
        mask = sheet.before['MSK'][..., 0]/255.
        k = mask.shape[0]/sheet.maps['D'].shape[0]
        skin = step(1.10, 1.30, (rgb[:, 0] + 6.)/(rgb[:, 2] + 6.))
        skin *= step(.02, .10, mask[(r*k).astype(int), (c*k).astype(int)])
        return rgb*(1. + (gain - 1.)*(skin*step(300., 232., y))[:, None])
    sheet.edit('D', change)


def cheek_tone(p, chart, depth):
    """The usual skin colour of the cheeks, clear of eyes, lips and beard."""
    k = len(chart)/fc.UNITS
    y, x = (np.indices(chart.shape[:2]) + .5)/k
    eyes = np.mean([(ly + ry)*.5 for _, ly, _, ry in fc.LANDMARKS[p.i][:2]])
    side = abs(x - 128.)
    skin = (chart[..., 0] > 70.) & (chart[..., 0] > chart[..., 2]*1.15) & (depth < 1e8)
    return np.median(chart[skin & (y > eyes + 22.) & (y < eyes + 60.) & (side > 22.) & (side < 62.)], 0)


def throat(sheet, cheek, amount, collar=0.):
    """Bring a throat that was painted glowing orange back to the hue of the cheeks. Light and dark stay.

    Only what is clearly more orange than the cheeks changes, so a warm neck stays warm. The first pass
    also let the skin mask fade below the chin. Skin counts in full there now, or it would shade like cloth.
    `collar` is how far a thin dark line that was painted on the skin along a pale collar is lifted, up to 1.
    """
    strength = lambda rgb: (rgb[:, 0] - rgb[:, 2])/np.maximum(rgb[:, 0], 1.)
    hue = lambda rgb: (rgb[:, 1] - rgb[:, 2])/np.maximum(rgb[:, 0] - rgb[:, 2], 1.)     # 0 red, 1 yellow, skin near .3
    usual = strength(cheek[None])[0]
    low = lambda y, d: step(224., 250., y + .3*(d - 70.).clip(0., 120.))*step(NECK, NECK - 60., y)
    size = {tag: sheet.maps[tag].shape[0] for tag in ('D', 'MSK')}
    near = gaussian_filter(sheet.before['MSK'][..., 0]/255., size['MSK']/400.)          # the rim where skin meets a collar

    def look(image, tag, source):
        """An image at the texels of another map."""
        r, c, _ = sheet.texels(tag)
        k = size[source]/size[tag]
        return image[(r*k).astype(int), (c*k).astype(int)]

    def change(rgb, x, y, d):
        over, tint = strength(rgb) - usual, hue(rgb)
        rim = step(.02, .08, look(near, 'D', 'MSK'))*step(.10, .20, tint)*step(.52, .44, tint)*step(.10, .16, over)
        skin = np.maximum(step(.08, .24, sheet.skin())*step(.60, .50, tint), rim)
        share = amount*np.maximum(over - .04, 0.)/np.maximum(over, .04)*low(y, d)*skin
        return rgb + (cheek*(rgb@LUMA/(cheek@LUMA))[:, None] - rgb)*share[:, None]
    sheet.edit('D', change)

    if collar:
        light = sheet.maps['D']@LUMA
        full = gaussian_filter(grey_closing(light, 2*(size['D']//700) + 1), size['D']/3000.)

        def lift(rgb, x, y, d):
            r, c, _ = sheet.texels('D')
            gain = (full[r, c]/np.maximum(light[r, c], 1.)).clip(1., 1.8)
            skin = step(.02, .08, look(near, 'D', 'MSK'))*step(.36, .44, strength(rgb))*step(.60, .50, hue(rgb))
            share = collar*low(y, d)*skin
            out = rgb*(1. + (gain - 1.)*share)[:, None]
            # A lifted shadow would glow, so it also takes the hue of the cheeks, a little paler.
            calm = cheek + (cheek@LUMA - cheek)*.12
            return out + (calm*(out@LUMA/(calm@LUMA))[:, None] - out)*(share*step(1.03, 1.2, gain))[:, None]
        sheet.edit('D', lift)

    def mask(m, x, y, d):
        rgb = look(sheet.before['D'], 'MSK', 'D')
        # Cloth is 0 in the mask. Skin in deep shade keeps a trace there and its brown hue.
        shade = step(.005, .03, m[:, 0]/255.)*step(.18, .24, hue(rgb))*step(.44, .50, strength(rgb))
        skin = np.maximum(step(.10, .26, m[:, 0]/255.)*step(.18, .28, strength(rgb)), shade)
        skin *= step(.3, .1, m[:, 2]/255.)*step(.60, .50, hue(rgb))
        ochre = step(.52, .62, hue(rgb))*step(.35, .45, strength(rgb))      # a scarf that the first pass took for skin
        m = m.copy()
        m[:, 0] += (np.maximum(255.*skin - m[:, 0], 0.) - m[:, 0]*ochre)*step(180., 200., y)*step(NECK, NECK - 60., y)
        return m
    sheet.edit('MSK', mask)


def open_eyes(i, sheet, chart):
    """Turn the painted eye into the wet edge of the lids. The eyeball itself is a mesh now."""
    clean = core.settings(i, 'face').get('upper_lid')
    tones = []
    for side in range(2):
        lx, ly, rx, ry = fc.LANDMARKS[i][side]
        x = np.linspace(lx + 8., rx - 8., 24)
        _, _, _, bottom, _, _ = fc.contours(i, side, x, 0*x)
        k = len(chart)/fc.UNITS
        tones.append(np.median(np.concatenate([fc.sample(chart, x*k, (bottom + e)*k) for e in (3., 4.5, 6.)]), 0))

    def place(x, y):
        """Depth inside the painted opening and the side of each texel."""
        best, top_, low_, tone = np.full(len(x), -9.), np.zeros(len(x)), np.zeros(len(x)), np.zeros((len(x), 3))
        for side in range(2):
            lx, ly, rx, ry = fc.LANDMARKS[i][side]
            near = (x > lx - 3) & (x < rx + 3) & (abs(y - (ly + ry)/2) < 16)
            t, _, top, bottom, _, _ = fc.contours(i, side, x[near], y[near])
            ids = np.flatnonzero(near)
            best[ids], top_[ids], low_[ids] = np.where((t > 0) & (t < 1), np.minimum(top, bottom), -9.), top, bottom
            tone[ids] = tones[side]
        return best, top_, low_, tone

    def crease(x, y):
        """Remove painted pupil and glints that would travel with a closing lid."""
        weight = np.zeros(len(x))
        for side, width in enumerate(clean):
            if not width:
                continue
            lx, ly, rx, ry = fc.LANDMARKS[i][side]
            near = (x > lx - 3) & (x < rx + 3) & (abs(y - (ly + ry)/2) < 16)
            t, _, top, low, _, _ = fc.contours(i, side, x[near], y[near])
            # Taper at both corners. Keep the lower rim and the fold above
            # the lid intact, including on a narrow or strongly sloped eye.
            weight[near] = (step(-.025, .06, t)*step(1.025, .94, t)*step(.25, 1.8, low)*
                            step(-width-1., -width+.4, top)*step(1.4, .15, top))
        return weight

    def colour(rgb, x, y, d):
        rim, top, low, tone = place(x, y)
        wet = tone*[1.05, .80, .74]
        inner = tone*[.72, .44, .40]
        target = wet + (inner - wet)*step(.5, 2.6, low)[:, None]*step(.3, 1.4, top)[:, None]
        target += (tone*[.50, .34, .31] - target)*step(2.2, .2, top)[:, None]*step(.6, 2., low)[:, None]
        result = rgb + (target - rgb)*step(-.35, .45, rim)[:, None]
        if clean:
            tint = tone*(.41 + .17*step(-.2, -3., top))[:, None]*[1., .84, .79]
            result += (tint - result)*crease(x, y)[:, None]
        return result
    sheet.edit('D', colour)

    def flat(n, x, y, d):
        rim = place(x, y)[0]
        weight = step(-.6, .5, rim)
        if clean:
            weight = np.maximum(weight, .94*crease(x, y))
        return n + ([127.5, 127.5, 255.] - n)*weight[:, None]
    sheet.edit('N', flat)

    def gloss(orm, x, y, d):
        rim = place(x, y)[0]
        orm = orm.copy()
        orm[:, 1] += (80. - orm[:, 1])*step(-1.7, -.5, rim)*.55
        orm[:, 1] += (92. - orm[:, 1])*step(-.35, .45, rim)
        if clean:
            orm[:, 1] += (138. - orm[:, 1])*crease(x, y)
        for cx, cy, wide, high in core.settings(i, 'face').get('dry', ()):     # wet paint left outside lids that were narrowed
            orm[:, 1] += (138. - orm[:, 1]).clip(0.)*step(1.25, .85, np.hypot((x - cx)/wide, (y - cy)/high))
        near = rim > -8.
        orm[near, 2] = 0.
        return orm
    sheet.edit('ORM', gloss)

    def mask(m, x, y, d):
        inside = step(-3., -1.6, place(x, y)[0])
        m = m.copy()
        m[:, 0] += (255. - m[:, 0])*inside
        m[:, 1] *= 1. - inside
        if clean:
            m += ([255., 0., 0.] - m)*crease(x, y)[:, None]
        return m
    sheet.edit('MSK', mask)


def ripple(shape, seed, width):
    """Smooth noise around one feature size, in texels, with unit spread."""
    raw = np.random.default_rng(seed).normal(size=shape).astype('f')
    out = gaussian_filter(raw, width) - gaussian_filter(raw, width*2.)
    return out/out.std()


def relief(p, sheet, settings):
    """Pores, lip creases and sheen for close-ups. Only the normal and roughness maps change, never the colour.

    "pores" in face.json scales all of it: about .5 for smooth skin, 1 as a rule and 1.4 for weathered skin.
    """
    amount = settings.get('pores', 1.)
    r, c, q = sheet.texels('N')
    x, y, d = q.T
    size = sheet.maps['N'].shape[0]
    mask = sheet.before['MSK']
    scale = mask.shape[0]/size
    skin, eye, hair = (mask[(r*scale).astype(int), (c*scale).astype(int)]/255.).T
    skin = step(.75, .98, skin)*step(.3, .05, hair)*step(.2, .02, eye)*step(105., 70., d)
    line = face_mouth.line(p.i, settings)
    k = face_mouth.scale(p.i)
    centre, half = line.mean(0), np.ptp(line[:, 0])*.5
    lips = np.exp(-(((x - centre[0])/(half*1.02))**4 + ((y - centre[1])/(6.2*k))**4))
    lids = sum(np.exp(-((x - (lx + rx)*.5)/(rx - lx)/.62)**4 - ((y - (ly + ry)*.5)/(8.5*k))**4)
               for lx, ly, rx, ry in fc.LANDMARKS[p.i][:2])
    bump = lambda cx, cy, w, h: np.exp(-((x - cx)/w)**2 - ((y - cy)/h)**2)
    eyes = np.mean([(ly + ry)*.5 for _, ly, _, ry in fc.LANDMARKS[p.i][:2]])
    nose = bump(128., 128., 17.*k/1.4, 24.*k/1.4)
    cheeks = bump(128. - 36.*k/1.4, eyes + 40., 22., 24.) + bump(128. + 36.*k/1.4, eyes + 40., 22., 24.)
    brow = bump(128., eyes - 34., 44., 18.)
    # Height in texels: pits where the noise dips, finer grain between them.
    small, wide, grain = (ripple((size, size), 7300 + 10*p.i + n, w) for n, w in enumerate((1.15, 2.1, .7)))
    pits = -np.maximum(0., -small - .55) - .8*np.maximum(0., -wide - .75)
    place = np.zeros((3, size, size), 'f')
    place[0, r, c] = skin*(.42 + .75*nose + .50*cheeks + .22*brow)*(1. - .8*lids.clip(0., 1.))*(1. - lips)
    place[1, r, c] = skin*lips
    # Creases run down the lips, a little bent and of uneven strength.
    rng = np.random.default_rng(7900 + p.i)
    knots = rng.normal(size=4096)
    at = (x + 1.2*np.sin(y*.45 + .06*x) + 400.)*1.15/k*1.4
    j = at.astype(int)
    f = step(0., 1., at - j)
    place[2, r, c] = np.minimum(0., knots[j % 4096]*(1. - f) + knots[(j + 1) % 4096]*f)
    tall = amount*place[0]*(.85*pits + .10*grain) + (.35 + .65*amount)*place[1]*(1.1*place[2] + .10*small)
    tall = gaussian_filter(tall, .5)
    down, right = np.gradient(tall)

    def tilt(n, *_):
        v = n/127.5 - 1.
        v[:, 0] -= .62*right[r, c]
        v[:, 1] += .62*down[r, c]                                       # green points up the texture
        v[:, 2] = np.maximum(v[:, 2], .05)
        return (v/np.linalg.norm(v, axis=1, keepdims=True) + 1.)*127.5
    sheet.edit('N', tilt)

    def gloss(orm, *_):
        orm = orm.copy()
        sheen = skin*(.10*nose + .055*cheeks.clip(0., 1.) + .045*brow) + .12*skin*lips
        rough = -sheen + amount*.06*place[0, r, c]*(-pits[r, c]).clip(0., 2.5)
        orm[:, 1] = (orm[:, 1] + 255.*rough).clip(70., 250.)
        return orm
    if sheet.maps['ORM'].shape[0] == size:
        sheet.edit('ORM', gloss)


def bake(p):
    settings = core.settings(p.i, 'face')
    head = fc.pinned(p)
    face, body = Sheet(p, head, True), Sheet(p, head, False)
    # Marks on the side of the head name the angle they are seen from.
    for turn in sorted({m.get('view', 0.) for m in settings.get('marks', ())}, key=abs):
        chart, depth, _ = view(head, face, body, turn=turn)
        # Cloth is 0 in the mask, also where its colour is close to skin.
        skin = step(.02, .10, view(head, face, body, 'MSK', turn=turn)[0][..., 0]/255.)
        fixed = face_marks.apply(chart, settings, depth, turn, skin)
        for sheet in (face, body):
            lay(sheet, 'D', fixed, chart, depth, turn)
        if any(m['do'] == 'flat' and m.get('view', 0.) == turn for m in settings['marks']):
            slopes = view(head, face, body, 'N', turn=turn)[0]
            for sheet in (face, body):
                lay(sheet, 'N', face_marks.flatten(slopes, settings, turn, skin), slopes, depth, turn)
        if any(m['do'] == 'skin' and m.get('view', 0.) == turn for m in settings['marks']):
            mask = view(head, face, body, 'MSK', turn=turn)[0]
            for sheet in (face, body):
                lay(sheet, 'MSK', face_marks.masked(mask, settings, turn), mask, depth, turn)
    if 'tone' in settings:
        for sheet in (face, body):
            tone(sheet, np.array(settings['tone'], 'f'))
    chart, depth, _ = view(head, face, body)
    for sheet in (face, body):
        throat(sheet, cheek_tone(p, chart, depth), settings.get('throat', .8), settings.get('collar', 0.))
    relief(p, face, settings)
    for sheet in (face, body):
        folds(p.i, sheet, depth)
    open_eyes(p.i, face, view(head, face, body)[0])
    face.save()
    body.save()
    shared()


# Shared textures -------------------------------------------------------------------------------

def disc(size):
    a = (np.arange(size) + .5)/size - .5
    x, y = np.meshgrid(a, a)
    return np.hypot(x, y)*2., np.arctan2(-y, x), x, y


def ring_noise(rng, angle, count):
    knots = rng.uniform(-1., 1., count)
    q = (angle/(2*np.pi)*count) % count
    j = q.astype(int)
    w = step(0., 1., q - j)
    return knots[j % count]*(1. - w) + knots[(j + 1) % count]*w


def iris(size, number):
    """Neutral fibres around a dark pupil. The mesh tints them with the person's own colour."""
    rng = np.random.default_rng(4100 + number)
    r, a, _, _ = disc(size)
    r = r/.94
    a = a + .05*ring_noise(rng, a, 11)*step(.3, .9, r)
    collar = .52 + .04*ring_noise(rng, a, 21) + .02*ring_noise(rng, a, 47)
    fibre = .5*ring_noise(rng, a + .10*(r - .6), 83) + .3*ring_noise(rng, a - .07*(r - .6), 151)
    bundle = ring_noise(rng, a + .12*(r - .5), 31)
    spoke = ring_noise(rng, a - .08*(r - .6), 19)
    crypt = np.maximum(0., ring_noise(rng, a + .3, 17))*np.exp(-((r - .68)/.10)**2)
    # Broad spokes carry the pattern at portrait distance and fine fibres carry it up close.
    value = .66 + .17*fibre*step(.34, .5, r) + (.17*bundle + .13*spoke)*step(.4, .58, r)
    value += .34*np.exp(-((r - collar)/.055)**2)*(.75 + .45*fibre + .25*bundle)
    value -= .30*crypt
    value *= 1. - .22*np.exp(-((r - .82)/.06)**2)*(1. + ring_noise(rng, a, 13))
    value = value.clip(.10, 1.25)
    warm = step(.80, .42, r)
    rgb = value[..., None]*(1. + warm[..., None]*np.array((.22, .06, -.16)))
    rgb *= (1. - .80*step(.80, .955, r + .02*fibre))[..., None]             # limbal ring
    pupil = .355 + .008*ring_noise(rng, a, 19)
    rgb *= step(pupil - .015, pupil + .03, r)[..., None]
    rgb += (np.array((.46, .41, .385)) - rgb)*step(.95, 1.03, r)[..., None]     # runs into the white
    return (255.*.88*rgb).clip(1, 250)


def sclera(size, number):
    """The white: warm grey, pinker to the sides, with fine vessels."""
    rng = np.random.default_rng(5200 + number)
    r, a, x, y = disc(size)
    r = r/.98
    base = np.array(((168., 155., 145.), (160., 144., 128.))[number])
    noise = gaussian_filter(rng.normal(size=(size, size)), 40)
    noise /= noise.std()
    rgb = np.broadcast_to(base, (size, size, 3)) + 3.*noise[..., None]
    pink = np.array((196., 138., 122.))
    rgb = rgb + (pink - rgb)*(step(.30, .72, r)*(.42 + .12*number))[..., None]
    ink = np.zeros((size, size))
    for _ in range((46, 90)[number]):
        angle = rng.choice((0., np.pi)) + rng.normal(0., .62)
        at = np.array((np.cos(angle), -np.sin(angle)))*.40
        head = angle + np.pi + rng.normal(0., .3)
        width = rng.uniform(.5, 1.)
        for k in range(rng.integers(90, 230)):
            head += rng.normal(0., .13)
            at = at + np.array((np.cos(head), -np.sin(head)))*.0011
            if np.hypot(*at) < .115:
                break
            c, l = ((at + .5)*size).astype(int)
            if 1 < c < size-2 and 1 < l < size-2:
                ink[l-1:l+2, c-1:c+2] += width*(1. - k/260.)
    ink = gaussian_filter(ink, 1.1)
    ink = np.tanh(ink*.30)*(.34, .50)[number]
    rgb = rgb + (np.array((172., 74., 62.)) - rgb)*ink[..., None]
    rgb = rgb*(1. - .42*step(.245, .165, r))[..., None]                      # soft shade at the limbus
    return rgb.clip(0, 255)


def eye_atlas(size=2048):
    half, quarter = size//2, size//4
    out = np.zeros((size, size, 3))
    for k in range(face_eyes.SCLERA_TILES):
        out[:half, k*half:(k + 1)*half] = sclera(half, k)
    for k in range(face_eyes.IRIS_TILES):
        row, col = half + quarter*(k//4), quarter*(k % 4)
        out[row:row + quarter, col:col + quarter] = iris(quarter, k)
    # Flesh for the inner corner, in the free space where the four discs meet.
    rng = np.random.default_rng(9)
    y, x = np.mgrid[:size, :size]
    r = np.hypot(x - half, y - half)/size
    noise = gaussian_filter(rng.normal(size=(size, size)), 5)
    noise /= noise.std()
    flesh = np.array((186., 122., 108.)) + 5.*noise[..., None]*np.array((.6, 1., 1.))
    return out + (flesh - out)*step(.0605, .057, r)[..., None]


def lash_atlas(width=1024, height=1024):
    """Eight clumps of lashes, roots at the bottom of each tile, drawn four times larger."""
    rng = np.random.default_rng(77)
    alpha = np.zeros((height, width))
    w, h = width//4, height//2
    rows = np.arange(h)
    s = 1. - (rows + .5)/h                      # 0 at the root
    for tile in range(8):
        cover = np.zeros((h, w))
        number = rng.integers(3, 6)
        focus = rng.uniform(.38, .62)
        for k in range(number):
            root = .16 + .68*(k + rng.uniform(.25, .75))/number
            reach = rng.uniform(.62, .97)
            t = s/reach
            x = root + (focus - root)*rng.uniform(.25, .75)*t**1.4 + rng.normal(0., .05)*t*t
            half = np.where(t < 1., rng.uniform(5.2, 7.)*(1. - t).clip(0, 1)**.62 + .5, 0.)
            d = abs(np.arange(w)[None] + .5 - x[:, None]*w)
            cover = np.maximum(cover, (half[:, None] - d + .5).clip(0., 1.)*(t < 1.)[:, None])
        cover[-6:] *= np.linspace(1., .5, 6)[:, None]
        row, col = tile//4, tile % 4
        top = height - (row + 1)*h
        alpha[top:top + h, col*w:(col + 1)*w] = cover
    out = np.empty((height, width, 4))
    out[..., :3] = (30., 21., 17.)
    out[..., 3] = alpha*255.
    return out


def mouth_atlas(size=1024):
    """Enamel, gum, tongue and lining, a quarter each. Returns colour and ORM."""
    rng = np.random.default_rng(31)
    half = size//2
    v, u = np.mgrid[:half, :half]/(half - 1.)            # v runs down each quarter
    noise = lambda width: (lambda n: n/n.std())(gaussian_filter(rng.normal(size=(half, half)), width, mode='wrap'))
    blend = lambda stops, colours: np.stack([np.interp(v, stops, c) for c in np.array(colours, 'd').T], -1)
    # Teeth: warm at the neck, a little clearer at the biting edge, stained between neighbours.
    enamel = blend((0., .14, .5, .88, 1.), ((198., 152., 112.), (228., 192., 154.), (246., 220., 190.), (240., 218., 194.),
                                            (214., 196., 176.)))
    cell = abs(((u - .04)/.92*6.) % 1. - .5)*2.
    enamel *= (1. - .16*step(.72, 1., cell) + .010*noise(9) + .008*noise(2))[..., None]
    gum = blend((0., .25, 1.), ((196., 112., 104.), (178., 92., 88.), (140., 58., 58.)))*(1. + .03*noise(3))[..., None]
    groove = np.exp(-((((u*1.) % 1.) - .25)/.03)**2)
    tongue = blend((0., 1.), ((200., 115., 108.), (165., 86., 84.)))*(1. + .055*noise(1.6) - .12*groove)[..., None]
    lining = blend((0., .18, .5, 1.), ((172., 92., 84.), (166., 78., 74.), (132., 50., 50.), (90., 30., 30.)))
    lining *= (1. + .03*noise(5))[..., None]
    colour = np.vstack((np.hstack((enamel, gum)), np.hstack((tongue, lining))))
    rough = np.vstack((np.hstack((np.full((half, half), 66.), 92. + 10.*noise(2))),
                       np.hstack((128. + 14.*noise(1.6), np.full((half, half), 84.)))))
    return colour, np.dstack((np.full((size, size), 255.), rough, np.zeros((size, size))))


def shared(force=False):
    """Write the shared textures once. They depend on this file alone."""
    jobs = {'Eye_D': eye_atlas, 'Lash_DA': lash_atlas, 'Mouth_D': lambda: mouth_atlas()[0],
            'Mouth_ORM': lambda: mouth_atlas()[1]}
    stamp = os.path.getmtime(__file__)
    for name, make in jobs.items():
        path = core.MAPS / f'T_SJ2_{name}.png'
        if force or not path.exists() or path.stat().st_mtime < stamp:
            write(Image.fromarray(np.rint(make().clip(0, 255)).astype('u1')), path)


if __name__ == '__main__':
    shared(True)
