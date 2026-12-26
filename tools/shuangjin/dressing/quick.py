"""Small numpy review renderer, so props and rooms can be judged while Blender is busy with another builder.

It rasterises meshkit geometry with a sun, a shadow map, screen-space occlusion and a few point lights. The stand-in
tones come from common/preview.py. Final review plates still go through Blender (review.py).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from tools.shuangjin.common.meshkit import Mesh, rot_z
from tools.shuangjin.common.preview import TONES

GLOW = {"Paper_Lantern": 2.6, "Paper_Lantern_Red": 2.2, "Ember": 4.0}


def _tri(poly: np.ndarray) -> list[tuple[int, int, int]]:
    """Fan for convex rings, ear clipping for the few concave caps."""
    n = len(poly)
    if n == 3:
        return [(0, 1, 2)]
    if n == 4:
        return [(0, 1, 2), (0, 2, 3)]
    nrm = np.zeros(3)
    for i in range(n):
        nrm += np.cross(poly[i], poly[(i + 1) % n])
    idx, out, guard = list(range(n)), [], 0
    while len(idx) > 3 and guard < 4 * n:
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            pa, pb, pc = poly[a], poly[b], poly[c]
            if np.cross(pb - pa, pc - pb) @ nrm <= 0:
                continue
            inside = False
            for q in idx:
                if q in (a, b, c):
                    continue
                p = poly[q]
                if min(np.cross(pb - pa, p - pa) @ nrm, np.cross(pc - pb, p - pb) @ nrm, np.cross(pa - pc, p - pc) @ nrm) > 0:
                    inside = True
                    break
            if not inside:
                out.append((a, b, c))
                idx.pop(k)
                break
        else:
            idx.pop(0)
        guard += 1
    out.append(tuple(idx[:3]))
    return out


class Tris:
    """Triangle soup of one mesh: positions (m, 3, 3), smooth normals, tone and glow per triangle, grime and wear."""

    def __init__(self, mesh: Mesh):
        v, c = np.vstack(mesh.v), np.clip(np.vstack(mesh.c), 0, 1)
        t, tone, glow = [], [], []
        for f, m in zip(mesh.faces, mesh.fmat):
            slot = mesh.slots[m]
            fan = _tri(v[list(f)]) if len(f) > 4 else ([(0, 1, 2)] if len(f) == 3 else [(0, 1, 2), (0, 2, 3)])
            for a in fan:
                t.append((f[a[0]], f[a[1]], f[a[2]]))
                tone.append(TONES.get(slot, (.06, .1, .03)))
                glow.append(GLOW.get(slot, 0.0))
        t = np.asarray(t)
        self.p = v[t]
        self.c = c[t].mean(1)
        self.tone, self.glow = np.asarray(tone, float), np.asarray(glow, float)
        fn = np.cross(self.p[:, 1] - self.p[:, 0], self.p[:, 2] - self.p[:, 0])
        acc = np.zeros_like(v)
        for k in range(3):
            np.add.at(acc, t[:, k], fn)
        acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
        fu = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        vn = acc[t]
        sharp = np.einsum("ijk,ik->ij", vn, fu) < math.cos(math.radians(38))
        self.n = np.where(sharp[..., None], fu[:, None, :], vn)


class Scene:
    def __init__(self):
        self.parts: list[tuple] = []

    def add(self, tris: Tris, at=(0, 0, 0), yaw: float = 0.0, scale=1.0) -> None:
        """yaw is clockwise degrees, matching the placement tables."""
        r = rot_z(-yaw)
        s = np.asarray(scale if not np.isscalar(scale) else (scale,) * 3, float)
        self.parts.append(((tris.p * s) @ r.T + np.asarray(at, float), (tris.n / s) @ r.T, tris.tone, tris.glow, tris.c))

    def slab(self, centre, size, mat: str = "Stone_Paver") -> None:
        m = Mesh("slab")
        m.box(centre, size, mat)
        self.add(Tris(m))

    def pack(self):
        return [np.concatenate([p[i] for p in self.parts]) for i in range(5)]


def _raster(sx, sy, iz, w, h):
    """z-buffer over triangles in pixel space. Returns depth key (1/z, larger is nearer), triangle id, barycentrics."""
    zb = np.zeros(w * h)
    ids = np.full(w * h, -1, np.int64)
    ba = np.zeros((w * h, 2))
    x0 = np.clip(np.floor(sx.min(1)), 0, w).astype(int)
    x1 = np.clip(np.ceil(sx.max(1)) + 1, 0, w).astype(int)
    y0 = np.clip(np.floor(sy.min(1)), 0, h).astype(int)
    y1 = np.clip(np.ceil(sy.max(1)) + 1, 0, h).astype(int)
    area = (sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0])
    ok = (x1 > x0) & (y1 > y0) & (np.abs(area) > 1e-9)
    side = np.maximum(x1 - x0, y1 - y0)

    def put(px, py, t):
        a = area[t]
        X, Y = px + .5, py + .5
        w1 = ((X - sx[t, 0]) * (sy[t, 2] - sy[t, 0]) - (sx[t, 2] - sx[t, 0]) * (Y - sy[t, 0])) / a
        w2 = ((sx[t, 1] - sx[t, 0]) * (Y - sy[t, 0]) - (X - sx[t, 0]) * (sy[t, 1] - sy[t, 0])) / a
        keep = (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
        if not keep.any():
            return
        px, py, t, w1, w2 = px[keep], py[keep], t[keep], w1[keep], w2[keep]
        z = iz[t, 0] * (1 - w1 - w2) + iz[t, 1] * w1 + iz[t, 2] * w2
        k = py * w + px
        o = np.argsort(z, kind="stable")
        k, z, t, w1, w2 = k[o], z[o], t[o], w1[o], w2[o]
        last = np.unique(k[::-1], return_index=True)
        sel = len(k) - 1 - last[1]
        kk = last[0]
        better = z[sel] > zb[kk]
        kk, sel = kk[better], sel[better]
        zb[kk], ids[kk], ba[kk, 0], ba[kk, 1] = z[sel], t[sel], w1[sel], w2[sel]

    lo = 0
    for s in (2, 4, 8, 16, 32, 64):
        cls = np.nonzero(ok & (side > lo) & (side <= s))[0]
        lo = s
        gy, gx = np.mgrid[0:s, 0:s]
        for i in range(0, len(cls), max(1, 4_000_000 // (s * s))):
            t = cls[i:i + max(1, 4_000_000 // (s * s))]
            px, py = x0[t][:, None] + gx.ravel(), y0[t][:, None] + gy.ravel()
            tt = np.repeat(t[:, None], s * s, 1)
            m = (px < x1[t][:, None]) & (py < y1[t][:, None])
            put(px[m], py[m], tt[m])
    for t in np.nonzero(ok & (side > 64))[0]:
        gy, gx = np.mgrid[y0[t]:y1[t], x0[t]:x1[t]]
        put(gx.ravel(), gy.ravel(), np.full(gx.size, t))
    return zb, ids, ba


def _clip(p, extra, near):
    """Clip triangles in view space (z forward) against the near plane. extra: arrays indexed per triangle/vertex."""
    n_in = (p[:, :, 2] > near).sum(1)
    keep = n_in == 3
    out = [p[keep]]
    src = [np.nonzero(keep)[0]]
    for t in np.nonzero((n_in > 0) & (n_in < 3))[0]:
        poly = []
        for i in range(3):
            a, b = p[t, i], p[t, (i + 1) % 3]
            if a[2] > near:
                poly.append(a)
            if (a[2] > near) != (b[2] > near):
                poly.append(a + (b - a) * (near - a[2]) / (b[2] - a[2]) + np.array([0, 0, 1e-6]))
        for i in range(1, len(poly) - 1):
            out.append(np.array([[poly[0], poly[i], poly[i + 1]]]))
            src.append(np.array([t]))
    return np.concatenate(out), np.concatenate(src)


def render(scene: Scene, out, eye, target, fov: float = 60.0, size=(1280, 720), sun=(48, 140), sun_power=2.6, sky=1.0,
           lights=(), exposure=1.0, sky_colour=(.62, .7, .8), shadow_span: float | None = None, ss: int = 1, smap: int = 2048) -> Path:
    """sun = (elevation, compass azimuth the light comes FROM, 0 north, 90 east). lights = [(xyz, rgb power, radius)]."""
    P, N, tone, glow, col = scene.pack()
    w, h = size[0] * ss, size[1] * ss
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = (target - eye) / np.linalg.norm(target - eye)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    V = (P - eye) @ np.stack([r, u, f], 1)
    foc = (w / 2) / math.tan(math.radians(fov) / 2)
    cv, src = _clip(V, None, .05)
    iz = 1 / cv[:, :, 2]
    zb, ids, ba = _raster(w / 2 + cv[:, :, 0] * foc * iz, h / 2 - cv[:, :, 1] * foc * iz, iz, w, h)
    hit = ids >= 0
    img = np.tile(np.asarray(sky_colour, float) * .9 * sky, (w * h, 1))
    t = src[ids[hit]]
    yy, xx = np.divmod(np.nonzero(hit)[0], w)
    z = 1 / zb[hit]
    pos = eye + np.stack([(xx + .5 - w / 2) / foc * z, (h / 2 - yy - .5) / foc * z, z], 1) @ np.stack([r, u, f])
    # barycentrics back on the source triangle for smooth normals
    a, b, c = P[t, 0], P[t, 1], P[t, 2]
    e1, e2, d = b - a, c - a, pos - a
    d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
    q1, q2 = (d * e1).sum(1), (d * e2).sum(1)
    den = np.maximum(d11 * d22 - d12 * d12, 1e-18)
    b1, b2 = (d22 * q1 - d12 * q2) / den, (d11 * q2 - d12 * q1) / den
    nn = N[t, 0] * (1 - b1 - b2)[:, None] + N[t, 1] * b1[:, None] + N[t, 2] * b2[:, None]
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
    nn[(nn * (pos - eye)).sum(1) > 0] *= -1
    alb = tone[t] * (1 - .55 * col[t, 0:1]) * (1 + .5 * col[t, 1:2])
    alb = alb * (1 - .5 * col[t, 2:3]) + np.array([.05, .08, .02]) * .5 * col[t, 2:3]
    # sun with shadow map
    el, az = math.radians(sun[0]), math.radians(sun[1])
    L = np.array([math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el)])
    lr = np.cross([0, 0, 1.0], L)
    lr /= np.linalg.norm(lr)
    lu = np.cross(L, lr)
    lb = np.stack([lr, lu, L], 1)
    S = smap
    mid = pos.mean(0) if shadow_span is None else target
    span = shadow_span or float(np.percentile(np.linalg.norm(pos - mid, axis=1), 97)) * 2.2 + .5
    q = (P - mid) @ lb
    zs, ids_s, _ = _raster(q[:, :, 0] / span * S + S / 2, q[:, :, 1] / span * S + S / 2, q[:, :, 2] + 1000, S, S)
    pq = (pos + nn * span / S * 2 - mid) @ lb
    lit = np.zeros(len(pos))
    for ox, oy in ((-.7, -.4), (.4, -.7), (.7, .4), (-.4, .7)):
        ix = np.clip((pq[:, 0] / span * S + S / 2 + ox).astype(int), 0, S - 1)
        iy = np.clip((pq[:, 1] / span * S + S / 2 + oy).astype(int), 0, S - 1)
        lit += (pq[:, 2] + 1000 + span / S * 2.5 > zs[iy * S + ix]) / 4
    diff = np.maximum((nn * L).sum(1), 0) * lit
    # sky occlusion: vertical shadow test plus screen-space AO
    depth = np.full(w * h, np.inf)
    depth[hit] = z
    D = depth.reshape(h, w)
    ao = np.zeros(len(pos))
    rng = np.random.default_rng(4)
    taps = 20
    for i in range(taps):
        ang, rad = rng.random() * 2 * math.pi + i, (.04, .12, .3, .7)[i % 4]
        pr = rad * foc / z
        X = np.clip(xx + pr * math.cos(ang) * (.4 + .6 * rng.random()), 0, w - 1).astype(int)
        Y = np.clip(yy + pr * math.sin(ang), 0, h - 1).astype(int)
        dd = D[Y, X]
        o = np.stack([(X + .5 - w / 2) / foc * dd, (h / 2 - Y - .5) / foc * dd, dd], 1)
        o = np.where(np.isfinite(o), o, 1e6) @ np.stack([r, u, f]) + eye - pos
        ln = np.linalg.norm(o, axis=1) + 1e-6
        ao += np.clip((o * nn).sum(1) / ln - .12, 0, 1) * (ln < rad * 2.5)
    ao = np.clip(1 - 2.6 * ao / taps, .12, 1)
    hemi = (.62 + .38 * nn[:, 2])[:, None] * np.asarray(sky_colour) * sky
    rad = diff[:, None] * np.array([1, .93, .82]) * sun_power + hemi * ao[:, None]
    for lp, power, radius in lights:
        d = np.asarray(lp, float) - pos
        ln = np.linalg.norm(d, axis=1)
        fall = np.clip(1 - (ln / radius) ** 4, 0, 1) ** 2 / (ln * ln + .05)
        rad += (np.maximum((d * nn).sum(1) / np.maximum(ln, 1e-6), 0) * .85 + .15)[:, None] * fall[:, None] * ao[:, None] \
            * np.asarray(power, float)
    c = alb * rad + tone[t] * glow[t][:, None]
    img[hit] = c
    img = img * exposure
    img = np.clip(img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14), 0, 1)
    img = np.where(img < .0031308, img * 12.92, 1.055 * img ** (1 / 2.4) - .055)
    im = Image.fromarray((img.reshape(h, w, 3) * 255).astype(np.uint8))
    if ss > 1:
        im = im.resize(size, Image.LANCZOS)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    return out
