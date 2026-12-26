"""Numpy rasteriser for quick form checks while Blender is queued: z-buffer, sun shadow map, screen-space occlusion.

  softview.render([Mesh..], "Saved/Previews/arch/x.png", eye, target, lens=65)
Judges silhouette, proportion, gaps and value grouping. Final looks still go through common/preview.py.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]


def tones():
    src = (ROOT / "tools/shuangjin/common/preview.py").read_text(encoding="utf-8")
    return eval(re.search(r"TONES = (\{.*?\n\})", src, re.S).group(1))  # noqa: S307 (own source, avoids importing bpy)


def soup(meshes):
    P, C, S = [], [], []
    T = tones()
    for m in meshes:
        v, c = np.vstack(m.v), np.clip(np.vstack(m.c), 0, 1)
        base = np.array([T.get(s, (.06, .1, .03)) for s in m.slots])
        plaster = np.array([s.startswith("Plaster") for s in m.slots])
        by = {}
        for f, k in zip(m.faces, m.fmat):
            by.setdefault(len(f), ([], []))
            by[len(f)][0].append(f)
            by[len(f)][1].append(k)
        for n, (f, k) in by.items():
            f, k = np.array(f), np.array(k)
            for i in range(1, n - 1):
                t = f[:, [0, i, i + 1]]
                P.append(v[t])
                C.append(c[t])
                S.append(np.column_stack([base[k], plaster[k]]))
    return np.concatenate(P), np.concatenate(C), np.concatenate(S)


def raster(xy, z, w, h):
    """xy (n, 3, 2) pixels, z (n, 3) smaller is nearer (linear in screen space). Returns triangle id and barycentrics per pixel."""
    zb, ib = np.full(w * h, np.inf), np.full(w * h, -1, np.int64)
    bc = np.zeros((w * h, 2), np.float32)
    lo, hi = np.floor(xy.min(1)), np.ceil(xy.max(1))
    d = (xy[:, 1, 0] - xy[:, 0, 0]) * (xy[:, 2, 1] - xy[:, 0, 1]) - (xy[:, 2, 0] - xy[:, 0, 0]) * (xy[:, 1, 1] - xy[:, 0, 1])
    ok = (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < w) & (lo[:, 1] < h) & (np.abs(d) > 1e-9)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [w, h])
    size = np.maximum(hi - lo, 1).max(1)
    order = np.nonzero(ok)[0]
    cls = np.ceil(np.log2(size[order])).astype(int)
    for k in np.unique(cls):
        ids = order[cls == k]
        s = 2 ** k
        gx, gy = np.meshgrid(np.arange(s), np.arange(s))
        gx, gy = gx.ravel(), gy.ravel()
        step = max(1, int(2e6 / (s * s))) if s < 256 else 1
        for a in range(0, len(ids), step):
            i = ids[a:a + step]
            if s >= 256:   # exact box for the few large ones
                gx, gy = (g.ravel() for g in np.meshgrid(np.arange(hi[i[0], 0] - lo[i[0], 0]), np.arange(hi[i[0], 1] - lo[i[0], 1])))
            X, Y = lo[i, 0:1] + gx, lo[i, 1:2] + gy
            px, py = X + .5, Y + .5
            A, B, Cc = xy[i, 0], xy[i, 1], xy[i, 2]
            u = ((px - A[:, 0:1]) * (Cc[:, 1:2] - A[:, 1:2]) - (Cc[:, 0:1] - A[:, 0:1]) * (py - A[:, 1:2])) / d[i, None]
            v = ((B[:, 0:1] - A[:, 0:1]) * (py - A[:, 1:2]) - (px - A[:, 0:1]) * (B[:, 1:2] - A[:, 1:2])) / d[i, None]
            r, c = np.nonzero((u >= 0) & (v >= 0) & (u + v <= 1) & (X < w) & (Y < h))
            if not len(r):
                continue
            uu, vv = u[r, c], v[r, c]
            t = i[r]
            zz = z[t, 0] * (1 - uu - vv) + z[t, 1] * uu + z[t, 2] * vv
            q = (Y[r, c] * w + X[r, c]).astype(np.int64)
            o = np.lexsort((zz, q))
            q, zz, t, uu, vv = q[o], zz[o], t[o], uu[o], vv[o]
            f = np.concatenate([[True], q[1:] != q[:-1]])
            q, zz, t, uu, vv = q[f], zz[f], t[f], uu[f], vv[f]
            n = zz < zb[q]
            zb[q[n]], ib[q[n]] = zz[n], t[n]
            bc[q[n], 0], bc[q[n], 1] = uu[n], vv[n]
    return zb, ib, bc


def render(meshes, out, eye, target, lens=65.0, size=(1280, 720), sun=(48, 35), ss=1.25, sky=(.62, .68, .74), data=None, cull=True, expose=False):
    """cull drops faces seen from behind, as the engine's one-sided materials do. expose paints them magenta instead."""
    cull = cull and not expose
    from PIL import Image
    P, C, S = data or soup(meshes)
    allP = P
    w, h = int(size[0] * ss), int(size[1] * ss)
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    q = P - eye
    cam = np.stack([q @ r, q @ u, q @ f], -1)
    keep = cam[..., 2].min(1) > .12
    if cull:
        keep &= np.sum(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) * (P[:, 0] - eye), 1) < 0
    P, C, S, cam = P[keep], C[keep], S[keep], cam[keep]
    k = w / 2 / math.tan(math.radians(lens) / 2)
    xy = np.stack([w / 2 + cam[..., 0] / cam[..., 2] * k, h / 2 - cam[..., 1] / cam[..., 2] * k], -1)
    zb, ib, bc = raster(xy, -1 / cam[..., 2], w, h)
    hit = np.nonzero(ib >= 0)[0]
    t = ib[hit]
    b = np.column_stack([1 - bc[hit].sum(1), bc[hit]]) / cam[t][..., 2]
    b /= b.sum(1, keepdims=True)
    pos = np.einsum("ij,ijk->ik", b, P[t])
    col = np.einsum("ij,ijk->ik", b, C[t])
    n = np.cross(P[t, 1] - P[t, 0], P[t, 2] - P[t, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    back = np.sum(n * (pos - eye), 1) > 0
    n[back] *= -1
    # sun shadow
    el, az = math.radians(sun[0]), math.radians(sun[1])
    L = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    a = np.cross(L, [0, 0, 1.0])
    a /= np.linalg.norm(a)
    b2 = np.cross(a, L)
    c0 = pos[np.linalg.norm(pos - eye, axis=1) < 60].mean(0) if len(pos) else eye
    R, N = min(45.0, 8 + np.percentile(np.linalg.norm(pos - c0, axis=1), 97)), 1800
    sp = np.stack([(allP - c0) @ a, (allP - c0) @ b2, -(allP - c0) @ L], -1)
    zs, _, _ = raster(np.stack([(sp[..., 0] / R + 1) * N / 2, (sp[..., 1] / R + 1) * N / 2], -1), sp[..., 2], N, N)
    e = pos + n * .03
    X, Y = (((e - c0) @ a) / R + 1) * N / 2, (((e - c0) @ b2) / R + 1) * N / 2
    inn = (X > 1) & (Y > 1) & (X < N - 2) & (Y < N - 2)
    lit = np.ones(len(e))
    ze = -(e - c0) @ L
    acc = np.zeros(int(inn.sum()))
    for dx, dy in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1)):
        acc += ze[inn] < zs[((Y[inn] + dy).astype(int)) * N + (X[inn] + dx).astype(int)] + .04
    lit[inn] = acc / 5
    lam = np.clip(n @ L, 0, 1) * lit
    # colour
    base = S[t, :3].copy()
    worn = np.where(S[t, 3:4] > 0, [[.17, .15, .125]], np.minimum(1, base * 1.9 + .015))
    for ch, tgt, g in ((0, base * .3, .8), (1, worn, .75), (2, np.array([[.055, .075, .02]]), .75)):
        m = col[:, ch:ch + 1] * g
        base = base * (1 - m) + tgt * m
    if expose:
        base[back] = (4.0, 0, 2.5)
    amb = (.36 + .26 * n[:, 2:3]) * np.array([[.85, .95, 1.1]])
    rgb = np.full((w * h, 3), sky)
    depth = np.full(w * h, 1e3)
    depth[hit] = np.linalg.norm(pos - eye, axis=1)
    D = depth.reshape(h, w)
    occ = np.zeros((h, w))
    rng = np.random.default_rng(1)
    for i in range(12):
        th, rr = rng.random() * 6.283, .06 + .5 * rng.random()
        off = np.clip(rr * k / D, 1, 90)
        yy, xx = np.mgrid[0:h, 0:w]
        dq = D - D[np.clip(yy + off * math.sin(th), 0, h - 1).astype(int), np.clip(xx + off * math.cos(th), 0, w - 1).astype(int)]
        occ += ((dq > .03) * np.clip(1.4 - dq, 0, 1))
    ao = np.clip(1.15 - occ / 12 * 1.6, .15, 1).ravel()[hit][:, None]
    rgb[hit] = base * (amb * ao * 1.5 + lam[:, None] * np.array([[1.25, 1.15, 1.0]]) * 1.5)
    img = rgb.reshape(h, w, 3)
    img = 1 - np.exp(-img * 1.9)
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    o = ROOT / out
    o.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((img * 255).astype(np.uint8)).resize(size, Image.LANCZOS).save(o)
