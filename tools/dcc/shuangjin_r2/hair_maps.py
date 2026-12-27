"""Paint the skin and scalp under the hair cards into the working maps. Python 3.12.

bake.py calls bake(p) after the face and surface steps. It changes only texels
of the hair forms in hair_groom.py, plus a soft band of a few millimetres at the
hairline. Where a clay lock was flattened, the skin beside it is carried across.
Where hair stays, the shell becomes a dark scalp that only shows between strands.
"""
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter
from scipy.sparse import diags
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

import core
import face_chart
import hair_chart
import hair_groom
from finish import raster
from skin_tone import _NARES as NOSTRILS  # centre X, centre Y and width in the frontal chart


def across(body, value, sources, unknown):
    """Carry vertex values smoothly over a gap. Vertices in neither set are ignored."""
    use = np.flatnonzero(sources | unknown)
    at = np.full(len(body.v), -1)
    at[use] = np.arange(len(use))
    graph = body.graph[use][:, use]
    lap = diags(np.asarray(graph.sum(1)).ravel()+1e-6)-graph
    inner, outer = at[np.flatnonzero(unknown)], at[np.flatnonzero(sources)]
    rhs = -(lap[inner][:, outer] @ value[sources]) + 1e-6*value[sources].mean(0)
    out, solve = value.copy(), splu(lap[inner][:, inner].tocsc())
    out[unknown] = np.stack([solve.solve(rhs[:, k]) for k in range(rhs.shape[1])], 1)
    return out


def on_brow(spec, v):
    """The painted brows. Their paint stays, whatever else is cleaned around them."""
    out = np.zeros(len(v), bool)
    for brow in spec.get('brows', []):
        if brow.get('kind', 'brow') == 'brow':
            line = np.asarray(brow['line'], 'd')
            line = line[np.argsort(line[:, 0])]
            middle, tall = (np.interp(v[:, 0], line[:, 0], line[:, k]) for k in (1, 2))
            # The cards may end before the thin tip of the paint does.
            out |= (v[:, 0] > line[0, 0]-8.) & (v[:, 0] < line[-1, 0]+8.) & (abs(v[:, 2]-middle) < .5*tall+1.5) & (v[:, 1] < 85.)
    return out


def open_face(i, height, p):
    """1 on the nostrils with their rims and on the lips of a person, 0 a few millimetres away.

    No cleaning of old hair paint may touch them. The first pass measured both for everybody.
    p are places on the pinned face in millimetres from the tip of the nose.
    """
    unit = height*face_chart.WINDOW/face_chart.UNITS*1000.
    x, y, front = p[:, 0]/unit+128., 128.-p[:, 2]/unit, p[:, 1] < 48.
    out = np.zeros(len(p))
    for cx, cy, wide, _ in NOSTRILS[i-1]:
        r = np.hypot((x-cx)/(wide*1.1+1.), (y-cy)/(2.6+.16*wide))
        out = np.maximum(out, hair_groom.ease((1.75-r)/.4))
    # Between them the nose ends where the clay falls back to the lip. Its underside keeps its shadow.
    (ax, ay, *_), (bx, by, *_) = sorted(n[:4] for n in NOSTRILS[i-1])
    under = hair_groom.ease(np.minimum(x-ax, bx-x)/2.+1.)*hair_groom.ease((13.-p[:, 1])/3.)
    out = np.maximum(out, under*(y > (ay+by)/2.-8.))
    left, right, seam, above, below, _ = face_chart.LIPS[i]
    line = np.interp(x, np.linspace(left, right, len(seam)), seam)
    full = np.sqrt(np.maximum(0., 1.-((x-(left+right)/2.)/((right-left)*.49))**2))
    # Soft on all sides, or the corners of the mouth would end in a step.
    beyond = np.hypot(np.maximum(np.maximum(line-above*full-y, y-line-below*full), 0.), 1.2*np.maximum(np.maximum(left-x, x-right), 0.))
    out = np.maximum(out, hair_groom.ease((4.5-beyond)/4.5))
    return out*front


def vertex_fields(p, data, lumps, spec):
    body = hair_groom.Body(p.i)
    body.rgb = body.colours(pinned=False)
    region = data['region'] > 0
    wide = body.rings(region, 2)
    lump = np.zeros(len(region), bool)
    for k, name in enumerate(data['names']):
        lump |= (data['region'] == k+1) & (name in lumps)
    # Old paint shades the skin further out beside a removed lock.
    if lump.any():
        wide |= body.away(data['new'].astype('d'), lump, 12.) < 6.
    msk = hair_chart.textures(p, 'MSK', False)
    body_rgb = body.rgb
    red = _vertex(body, msk)[:, 0]
    skin = (red > 120) & (np.ptp(body_rgb, axis=1) > 22.)
    place, outlines = data['new'].astype('d'), spec.get('mend', [])
    mend = hair_groom.pick(place, outlines) & body.rings(skin, 2)
    mend = (mend | hair_groom.pick(place, [o for o in outlines if o.get('all')])) & ~region
    guard = body.rings(on_brow(spec, place), 1) | hair_groom.pick(data['old'].astype('d'), spec.get('guard'))
    mend &= ~body.rings(on_brow(spec, place), 1)
    unknown = region | (wide & skin) | mend
    sources = body.rings(wide | mend, 3) & ~wide & ~mend & skin
    # Forms with no skin beside them, such as a bun, keep a neutral value.
    carried = across(body, body_rgb, sources, unknown) if sources.any() else body_rgb
    near = body.away(data['new'].astype('d'), region, 12.)
    band = np.exp(-(near/2.6)**2)
    blend = max((s.get('blend', 0.) for s in spec.get('masses', [])+spec.get('lumps', [])), default=0.)
    if blend:
        faded = [s['name'] for s in spec.get('masses', [])+spec.get('lumps', []) if s.get('blend')]
        own = np.isin(data['region'], [k+1 for k, name in enumerate(data['names']) if name in faded])
        band = np.maximum(band, hair_groom.ease(1.6-body.away(data['new'].astype('d'), own, 30.)/blend))
    if lump.any():
        band = np.maximum(band, 1.-hair_groom.ease((body.away(data['new'].astype('d'), lump, 14.)-3.)/8.))
    band = np.where(region, 1., band*body.rings(skin, 1)*~guard)
    # Regions meet cloth with a hard edge and skin with a soft one.
    # Beyond that, only grey paint darker than the skin around it goes: old hair on an ear or jaw.
    stray = np.zeros(len(region))
    if lump.any():
        far = body.away(data['new'].astype('d'), lump, 30.)
        stray = np.where(mend, 1., (1.-hair_groom.ease((far-14.)/14.))*body.rings(skin, 1)*~guard)
        gap = unknown | ((far < 28.) & (body_rgb.mean(1) < 95.))
        level = across(body, body_rgb, body.rings(gap, 3) & ~gap & skin, gap) if sources.any() else body_rgb
        carried = np.where((stray > 0)[:, None] & ~unknown[:, None], level, carried)
    # Against a hat or collar the scalp stays dark to the edge and the cloth keeps its paint.
    cloth, cover = ~region & ~body.rings(skin, 1) & ~mend, data['cover'].astype('d')
    place = data['new'].astype('d')
    under = body.away(place, cloth, 30.) < body.away(place, ~region & ~cloth, 30.)
    cover = np.where(cloth | (region & under & (cover > 0.)), 1., cover)
    return body, carried, band, cover, stray, mend.astype('d'), cloth.astype('d')


def _vertex(body, maps):
    slot = np.repeat(body.mesh['slot'], 3)
    uv = body.mesh['uv']
    uv = (.8*uv+.2*uv.mean(1, keepdims=True)).reshape(-1, 2)
    rgb = hair_chart.lookup(maps, slot, uv)
    count = np.maximum(np.bincount(body.tri.ravel(), minlength=len(body.v)), 1)
    return np.stack([np.bincount(body.tri.ravel(), rgb[:, k], len(body.v)) for k in range(3)], 1)/count[:, None]


def charted(body, face, size, painted, low, high):
    """Texels of the triangles that keep their paint, inside a box of rows and columns."""
    out = np.zeros((size, size), bool)
    uv = body.mesh['uv'][(body.mesh['slot'] == int(face)) & ~painted]*[size, -size]+[-.5, size-.5]
    near = ((uv.max(1) >= low[::-1]) & (uv.min(1) <= high[::-1])).all(1)
    for _, r, c, _ in raster(uv[near].astype('d'), size):
        out[r, c] = True
    return out


def dye(spec):
    c = hair_groom.linear(spec['dye'])*spec.get('scalp', .32)
    return np.where(c > .0031308, 1.055*c**(1/2.4)-.055, 12.92*c)*255.


def bake(p):
    if not core.settings(p.i, 'hair'):
        return
    path = hair_groom.path(p.i)
    if not path.is_file():
        hair_groom.solve(p.i)
    with np.load(path) as f:
        data = {k: f[k] for k in f.files}
    spec = core.settings(p.i, 'hair')
    lumps = [s['name'] for s in spec.get('masses', [])+spec.get('lumps', []) if 'keep' in s]
    body, carried, band, cover, stray, mend, cloth = vertex_fields(p, data, lumps, spec)
    dark = np.tile(dye(spec), (len(body.v), 1))
    for k, name in enumerate(data['names']):
        part = next((s for s in spec.get('masses', [])+spec.get('lumps', []) if s['name'] == name), {})
        if 'dye' in part:
            dark[data['region'] == k+1] = dye({'dye': part['dye'], 'scalp': part.get('scalp', spec.get('scalp', .32))})
    rng = np.random.default_rng([811, p.i])
    grain = gaussian_filter(rng.standard_normal((512, 512), 'f'), .8)
    grain = grain/grain.std()
    touched = ((band > .02) | (stray > .02))[body.tri].any(1)
    place = data['old'].astype('d')
    for face in (False, True):
        chart = touched & (body.mesh['slot'] == int(face))
        if not chart.any():
            continue
        tri, uv = body.tri[chart], body.mesh['uv'][chart]
        ready = {}
        for tag in core.TAGS:
            where = core.map_path(p, tag, face)
            im = Image.open(where)
            pixels = np.asarray(im).copy()
            size = len(pixels)
            if size not in ready:
                ready[size] = texels(body, face, tri, uv, size, chart)
            j, r, c, w, pad, source = ready[size]
            mix = lambda f: np.einsum('ij...,ij->i...', f[tri[j]], w)
            b, h = np.clip(mix(band)*(1.-2.*mix(cloth)), 0, 1), np.clip(mix(cover), 0, 1)
            fine = grain[r % 512, c % 512]
            h = np.clip(h+.10*fine*(4.*h*(1.-h)), 0, 1)
            old = pixels[r, c].astype('f')
            if tag != 'D':
                b = np.maximum(b, np.clip(mix(mend), 0, 1))
            if tag == 'D':
                level = mix(carried).mean(1)
                grey = (1.-hair_groom.ease((np.ptp(old[:, :3], axis=1)-20.)/16.))
                dim = old[:, :3].mean(1)/np.maximum(level, 1.)
                # In a mend outline any mark is old hair. Elsewhere it has to be dark and grey.
                lost = np.maximum(mix(stray)*grey*hair_groom.ease((.86-dim)/.16), mix(mend)*hair_groom.ease((abs(1.-dim)-.03)/.08))
                b = np.maximum(b, lost)
                skin = mix(carried)*(1.+.022*fine[:, None])
                new = skin+(mix(dark)*(1.+.12*fine[:, None])-skin)*h[:, None]
            elif tag == 'N':
                new = np.tile(np.array([[127.5, 127.5, 255.]], 'f'), (len(r), 1))
            elif tag == 'ORM':
                # The scalp is matte and in shade, or it would shine pale through a gap in the hair.
                new = np.stack([255.-150.*h, 150.+100.*h, 0.*h], 1)
            else:
                new = old.copy()
                new[:, 0], new[:, 1], new[:, 2] = 255.*(1.-h), 0., 255.*h
            b = (b*(1.-open_face(p.i, p.height, mix(place))))[:, None]
            pixels[r, c] = np.rint(np.clip(old*(1.-b)+new*b, 0, 255)).astype('uint8')
            pixels[pad] = pixels[source]
            Image.fromarray(pixels, im.mode).save(where)


def texels(body, face, tri, uv, size, painted):
    """Texels under some triangles, and the gutter beside them with its nearest source.

    A texel that also lies under a triangle that keeps its paint is left alone. At that border nothing is painted anyway.
    """
    parts = list(raster(uv*[size, -size]+[-.5, size-.5], size))
    j, r, c, w = (np.concatenate([q[k] for q in parts]) for k in range(4))
    reach = max(2, 6*size//2048)
    low = np.maximum([r.min()-2*reach, c.min()-2*reach], 0)
    high = np.array([r.max()+2*reach+1, c.max()+2*reach+1])
    kept = charted(body, face, size, painted, low, high)
    free = ~kept[r, c]
    j, r, c, w = j[free], r[free], c[free], w[free]
    done = np.zeros((size, size), bool)
    done[r, c] = True
    # The gutter stops half way to a piece that keeps its paint, or it would draw a line along that edge.
    box = np.s_[low[0]:high[0], low[1]:high[1]]
    mine, other = done[box], kept[box]
    near = binary_dilation(mine, iterations=reach) & ~mine & ~other
    if other.any():
        near &= distance_transform_edt(~mine) <= distance_transform_edt(~other)
    y, x = np.nonzero(near)
    y, x = y+low[0], x+low[1]
    _, k = cKDTree(np.stack([r, c], 1)).query(np.stack([y, x], 1))
    return j, r, c, w.astype('f'), (y, x), (r[k], c[k])


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Repaint the working maps in place, for tests. bake.py is the real entry.')
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    for number in ap.parse_args().ids:
        bake(core.person(number))
