"""Fit individually modelled working tools to the dressed surface of each sculpt."""
from collections import defaultdict
from math import cos, pi, sin
import random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import civic
import geometry
import hang
import ornaments
import seats
import studio
import upland
import waterfront
from figure import lerp, step


# Folded straps for large packs and a single baldric for lighter, oblong loads.
# Each pair is a shoulder direction and an attachment point on the load in metres.
CARRIERS = {
    1: (.106, .064, .039, 'hemp:7A6A4B'),
    2: (.101, .033, .024, 'hemp:756149'),
    3: (.048, -.024, .027, 'leather:4A3226'),
    6: (.118, -.004, .032, 'hemp:4F5A5C'),
    7: (.112, .029, .027, 'hemp:39465A'),
    8: (.056, .058, .033, 'hemp:8A6B45'),
    9: (.051, -.045, .031, 'leather:2E2C2A'),
    14: (.027, .051, .028, 'hemp:6E3A2C'),
    15: (.048, -.019, .033, 'leather:6F4A30'),
    16: (.065, -.006, .039, 'leather:3B3129'),
    17: (.062, -.061, .034, 'hemp:7C7350'),
    20: (.056, .024, .042, 'leather:54392A'),
    21: (.062, .018, .026, 'hemp:8C6A5E'),
    23: (.075, -.032, .032, 'hemp:4B4A3E'),
    24: (.05, .029, .037, 'leather:33363A'),
}
# Binding cord, keeper metal, and how far sun and handling have bleached the band.
TRIM = {
    1: ('9A8A62', '7D7A72', .34), 3: ('6B4A33', '9C794A', .20), 6: ('8D9290', '6F726E', .42),
    7: ('7D8698', '9C794A', .30), 8: ('A98A5C', '8F6B45', .36), 9: ('4A4640', 'A88A55', .08),
    14: ('8F5A42', '9C794A', .26), 15: ('8C6440', '8A7048', .28), 16: ('5C4C3E', '77756F', .18),
    17: ('9C9468', '9C794A', .40), 20: ('7A583E', '8E6E45', .46), 21: ('A98A7C', '9C794A', .32),
    23: ('6E6B58', '6D665A', .30), 24: ('4C5157', '6A6D70', .14),
}
SLINGS = {3: 1, 9: -1, 15: -1, 16: -1, 23: -1, 24: 1}
SCALE = {
    2: .91, 4: .91, 5: .84, 6: .97, 7: .855, 8: .965, 10: .82,
    12: .79, 13: .81, 14: .93, 15: .966, 17: .92, 18: .85,
    19: .88, 21: .927, 22: .875, 23: .94, 24: .966,
}


class Fittings:
    def __init__(self, f, obj):
        self.f = f
        self.p = f.p
        self.h = f.p.height
        self.i = f.p.i
        self.scale = SCALE.get(self.i, 1.)
        self.sash = f.p.waist * self.h
        self.c = Vector(f.chest * self.h)
        self.w = Vector(f.bones['spine_01'][1] * self.h)
        self.v = f.v * self.h
        self.body = obj
        self.tree = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())

    def lowered(self, arm, body, pose):
        """Fit a loaded carrier to the shoulder in its normal working position."""
        pose(arm, self.f)
        dg = bpy.context.evaluated_depsgraph_get()
        obj = body.evaluated_get(dg)
        joint = arm.pose.bones['spine_04']
        inverse = joint.bone.matrix_local @ joint.matrix.inverted()
        v = np.empty((len(obj.data.vertices), 3), dtype='f')
        obj.data.vertices.foreach_get('co', v.ravel())
        mat = np.asarray(inverse)
        v = v @ mat[:3, :3].T + mat[:3, 3]
        tri = np.empty((len(obj.data.loop_triangles), 3), dtype='i')
        obj.data.loop_triangles.foreach_get('vertices', tri.ravel())
        if self.i == 20:
            # The raised hand rests on top of the harness. Trace the strap on
            # the vest before the hand comes across it.
            rest = np.empty_like(v)
            body.data.vertices.foreach_get('co', rest.ravel())
            tri = tri[(rest[tri,0] > -.352).all(axis=1)]
        self.shoulders = BVHTree.FromPolygons(v.tolist(), tri.tolist(), all_triangles=True)
        for bone in arm.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()

    def waist(self, key):
        side = 1 if key.endswith('_l') else -1
        angle = {4: .72, 5: .337, 10: .757, 11: .655, 12: .854,
                 13: .756, 18: .81, 19: .773, 22: .81}.get(self.i, .704)
        # Hang the attendant's bell in the opening between the draped cuffs.
        if self.i == 22 and key == 'belt_r':
            angle = 0.
        at_hip = key.startswith('hip')
        angle = side * (pi * .5 if at_hip else angle)
        axis = Vector((sin(angle), -cos(angle), 0.))
        mid = Vector((self.w.x, self.w.y, self.sash))
        hit = self.tree.ray_cast(mid, axis, .36)[0]
        if hit is None:
            raise ValueError(f'No belt surface on {self.i}')
        # A stiff frog leans slightly outwards to clear the pleats below the belt.
        tilt = -.13 if not at_hip else -.068
        mat = Matrix.Rotation(angle, 3, 'Z') @ Matrix.Rotation(tilt, 3, 'X')
        return hit + axis * .002, mat

    def pack(self):
        x, y, z = self.v.T
        p = self.p
        top = p.shoulder * self.h
        z0 = top - {1: .127, 2: .155, 6: .165, 14: .122, 15: .118,
                    20: .144, 21: .195, 24: .136}.get(p.i, .139)
        inside = (abs(x - self.c.x) < .108) & (z > z0 - .189) & (z < z0 + .113)
        # Rest the interior battens against the high points of the folded jacket.
        limit = float(np.quantile(y[inside], .988)) - .003
        return Vector((self.c.x, limit, z0)), Matrix.Identity(3)

    def strap(self, m, origin, side):
        m.anchor('harness')
        radius, lift, width, mat = CARRIERS[self.i]
        width *= self.scale
        one = self.i in SLINGS
        # From the sash, over the shoulder, and down to the pack. Sample the
        # dressed surface, then fair the path to bridge small wrinkles.
        shoulder = self.p.shoulder * self.h
        top = shoulder - .043
        x0 = self.w.x + side * (-.104 if one else .091)
        offset = {1: .128, 3: .141, 6: .12, 7: .112, 8: .148, 9: .126,
                  14: .132, 15: .111, 16: .123, 17: .123, 20: .129, 21: .12,
                  23: .131, 24: .134}[self.i]
        x1 = self.c.x + side * offset
        target = origin + Vector((side * radius, .015, lift)) * self.scale
        if self.i == 7:
            # Seat the webbing inside the folded crown of the dyer's yoke.
            target = origin + Vector((side * radius, .028, .066)) * self.scale
            width = .030 * self.scale
        centres = []
        for j in range(14):
            t = j / 14
            x = lerp(x0, x1, t) + side * (.004 if one else -.013) * sin(t * pi)
            z = lerp(self.sash - .008, top, t)
            tree = self.shoulders if j > 7 else self.tree
            pt = tree.ray_cast((x, -.55, z), (0., 1., 0.), .68)[0]
            if pt is None:
                pt = Vector((x, self.w.y - .121, z))
            centres.append(pt + Vector((0., -.006 if j else .003, 0.)))
        for j in range(18):
            a = pi * j / 17
            d = Vector((0., -cos(a), sin(a)))
            mid = Vector((x1, self.c.y, top))
            # Trace from inside the shoulder so a broad brim or a stray
            # ornament cannot lift the strap off the surface.
            hit = self.shoulders.ray_cast(mid, d, .20)[0]
            if self.i == 21 and j >= 12:
                # The braid overlaps this shoulder. Find the blouse from
                # behind instead of taking the first interior crossing.
                hit = self.shoulders.ray_cast(mid + d * .22, -d, .22)[0]
            if hit is None:
                hit = self.shoulders.ray_cast(mid + d * .185, -d, .194)[0]
            if hit is None:
                hit = mid + .095 * d
            centres.append(hit + d * .0037)
        if (target - centres[-1]).length > .01:
            centres.extend([centres[-1].lerp(target, k / 5.) for k in range(1, 6)])
        path = np.array(centres)
        for _ in range(4):
            path[1:-1] = .25 * (path[2:] + path[:-2]) + .5 * path[1:-1]
        # A flat path through the centre of a strap can bury its edge in a
        # lapel. Project both edges after smoothing and clear the higher one.
        tilt = np.zeros(len(path))
        for _ in range(2):
            extra = np.zeros_like(path)
            for j in range(1, min(32, len(path) - 1)):
                centre = Vector(path[j])
                tangent = Vector(path[j + 1] - path[j - 1]).normalized()
                norm = Vector((1., 0., 0.)).cross(tangent).normalized()
                lateral = tangent.cross(norm).normalized()
                tree = self.shoulders if j > 7 else self.tree
                distances = []
                for k in (-.501, 0., .501):
                    q = centre + lateral * (width * k)
                    hit = tree.ray_cast(q + norm * .039, -norm, .064)[0]
                    d = 0.
                    if hit is not None and (self.i not in (6, 17) or hit.z < shoulder + self.h * .055):
                        d = (hit - q).dot(norm) + .0034
                    distances.append(d)
                a, centre_d, b = distances
                tilt[j] = np.clip((b - a) / width, -.6, .6)
                offset = max(centre_d, (a + b) * .5, max(a, b) - width * .273)
                extra[j] = np.array(norm) * np.clip(offset, -.006, .016)
            extra[1:-1] = .164 * (extra[:-2] + extra[2:]) + .758 * extra[1:-1]
            path += extra
        for _ in range(3):
            tilt[1:-1] = .25 * (tilt[:-2] + tilt[2:]) + .5 * tilt[1:-1]
        # Double the arc sampling only after fitting. A continuous binding
        # avoids sharp mitres along the shoulder without softening its edges.
        path = np.asarray(geometry.sample(path.tolist(), 2 * len(path) - 1))
        tilt = np.interp(np.arange(len(path)) * .5, np.arange(len(tilt)), tilt)
        path[1:-1] = .18 * (path[2:] + path[:-2]) + .64 * path[1:-1]
        # Check the finished width, including the flare and roll, against
        # narrow lapels and the rear folds between the shoulder and load.
        # Keep the sash and pack anchors fixed. Spread local corrections
        # along the band without smoothing it back through a high point.
        def clear_folds(start, stop, face):
            lift = np.zeros(len(path))
            for sample in range(2 * start, 2 * stop - 1):
                j = sample // 2
                end = j + sample % 2
                centre = Vector((path[j] + path[end]) * .5)
                t = Vector(path[j + 1] - path[j - 1]).normalized()
                n = Vector((1., 0., 0.)).cross(t).normalized()
                u = (t.cross(n) + n * float(tilt[j])).normalized()
                half = .5 * width * (1. + .113 * sin(pi * j / len(path)))
                tree = self.shoulders if j > 14 else self.tree
                for k in (-1., -.67, -.33, 0., .33, .67, 1.):
                    q = centre + u * (half * k)
                    hit = tree.ray_cast((q.x, face * .51, q.z), (0., -face, 0.), .55)[0]
                    if hit is not None:
                        depth = face * (hit.y - q.y) + .003
                        lift[j] = max(lift[j], depth)
                        lift[end] = max(lift[end], depth)
            # A loose sleeve or a hand can cross in front of the belt.
            lift = np.minimum(lift, .012 if face < 0 else .036)
            for _ in range(4):
                lift[1:-1] = np.maximum(lift[1:-1], .46 * (lift[:-2] + lift[2:]))
            path[:, 1] += face * lift

        if self.i in (1, 20, 23):
            clear_folds(4, 27, -1.)
        if self.i in (7, 17, 21):
            clear_folds(54, len(path) - 1, 1.)
        # A slightly convex section catches a narrow line of sky on each edge.
        rows, rims, frames = [], [[], []], []
        for j in range(len(path)):
            centre = Vector(path[j])
            tangent = Vector(path[min(j + 1, len(path) - 1)] - path[max(0, j - 1)]).normalized()
            outward = Vector((1., 0., 0.)).cross(tangent).normalized()
            across = tangent.cross(outward).normalized()
            across = (across + outward * float(tilt[j])).normalized()
            outward = across.cross(tangent).normalized()
            centre += outward * .00155
            w = .5 * width * (1. + .113 * sin(pi * j / len(path)))
            def at(u, h):
                return tuple(centre + across * (w * u) + outward * h)
            rows.append([at(-1., -.002), at(-1., .001), at(-.801, .0032), at(0., .004),
                         at(.801, .0032), at(1., .001), at(1., -.002), at(0., -.003)])
            for edge, u in zip(rims, (-.828, .828)):
                edge.append(at(u, .0032))
            frames.append((centre, tangent, outward, across))
        cord, metal, faded = TRIM[self.i]
        cord, metal = 'cord:' + cord, 'brass:' + metal
        band = m.grid('Shoulder webbing', mat, rows, closed=True, caps=True)
        self.wear(band, len(rows), faded, side)
        for edge in rims:
            m.tube('Bound edge', cord, edge, .00128, 5)
        mid, t, norm, u = frames[14]
        def place(x, y, z):
            return tuple(mid + u * x + norm * y + t * z)
        w = width * .618
        if self.i in (1, 3, 6, 8, 9, 15, 16, 20, 23, 24):
            m.tube('Bent bronze keeper', metal,
                   [place(b * w, .005, a * .012) for b, a in
                    [(-.82, 1), (.82, 1), (1, .72), (1, -.72),
                     (.82, -1), (-.82, -1), (-1, -.72), (-1, .72)]],
                   .00245, 7, closed=True)
            m.tube('Keeper bar', metal,
                   [place(-w, .004, 0.), place(w, .004, 0.)], .0024, 7)
            m.tube('Tongue', metal,
                   [place(0., .005, -.001), place(0., .007, -.014)], .00194, 7)

    def wear(self, band, count, faded, side):
        """Bleach a strap over the shoulder and darken it where hands and packs rub."""
        rng = np.random.default_rng(907 * self.i + side)
        t = np.linspace(0., 1., count)
        noise = rng.standard_normal((2, 24))
        long, fine = (np.interp(t * r, np.arange(24), n) for r, n in zip((9., 23.), noise))
        sun = np.exp(-((t - .42) / .17) ** 2)
        grime = step(.22, .02, t) + .7 * step(.72, .98, t)
        light = 1. + faded * (.75 * sun + .22 * long) - .26 * grime + .05 * fine
        # The rounded edges scuff pale first. The inside keeps its dye.
        edge = np.array([.95, 1.12, 1.03, 1., 1.03, 1.12, .95, .9])
        tint = []
        for k in range(len(band.verts)):
            j = min(k // 8, count - 1)
            v = float(np.clip(light[j] * (1. + (edge[k % 8] - 1.) * (.5 + faded)), .55, 1.6))
            tint.append((v, v * (1. - .02 * sun[j]), v * (1. - .07 * faded * sun[j] - .05 * grime[j])))
        band.tint = tint

    def mantle(self, m):
        """Overlap two courses of narrow, split reeds on the pilot's rain cape."""
        rng = random.Random(2719)
        m.anchor('cape')
        at = hang.skin(self.f, self.body)
        dyes = ('B48A51', 'AE8047', '886834', 'BB985D', '957042', 'C09F68')
        body = hang.dress(self.f, self.body)
        self.reeds = {}
        for face in (-1, 1):
            for s in (-1, 1):
                for layer, n in enumerate((19, 14)):
                    for j in range(n):
                        # The cape folds when the arms drop from the bind pose.
                        # Redraw a reed that would sink into it.
                        rows, held, least = None, None, 24.
                        for attempt in range(7):
                            trial = self.reed(rng, face, s, layer, (j + rng.random()) / n, j)
                            if trial is None or hang.neck(self.f, at(self.tree, trial[0][3])) > .12:
                                continue
                            ids, left = hang.cling(body, self.tree, at, [p for row in trial for p in row], least)
                            if ids is not None:
                                rows, held, least = trial, ids, left
                            if least < 1.5:
                                break
                        if rows is not None:
                            part = m.grid('Split reed', 'straw:' + rng.choice(dyes), rows, closed=True,
                                          caps=True, reverse=True, smooth=False)
                            self.reeds[id(part)] = held

    def reed(self, rng, face, s, layer, along, j):
        spread = .03 if face > 0 else .009
        x = (spread + along * (.153 - spread)) if not layer else .097 + .095 * along
        top = (.815 - .034 * along if not layer else .742) + rng.uniform(-.016, .008)
        height = rng.uniform(.047, .084) if not layer else rng.uniform(.057, .105)
        lean = (rng.uniform(.014, .039) if not layer else rng.uniform(-.012, .009))
        width = rng.uniform(.0015, .00386)
        rows, last = [], None
        for k in range(7):
            t = k / 6.
            u = self.h * s * (x + t * lean + .0012 * sin(5. * t + j))
            z = self.h * (top - height * t)
            pos = self.tree.ray_cast((u, face * .52, z), (0., -face, 0.), .54)[0]
            if pos is None or (last is not None and abs(pos.y - last) > .034):
                if last is None:
                    return None
                depth = last + face * .001
            else:
                depth = pos.y
            last = depth
            depth += face * (.0021 + .0036 * t ** 2)
            span = width * (.766 + .263 * sin(pi * t) - .69 * t ** 4)
            # A diamond-shaped cross section catches a fine broken highlight.
            rows.append([(u - span, depth, z), (u, depth - .00076, z),
                         (u + span, depth, z), (u, depth + .00076, z)])
        return rows

    def construct(self):
        model = geometry.Model()
        (waterfront if self.i <= 8 else civic if self.i <= 16 else upland).build(model, self.i)
        slots = defaultdict(list)
        for part in model.parts:
            slots[part.anchor].append(part)
        self.hooks = {}
        for key, parts in slots.items():
            origin, basis = self.pack() if key == 'back' else self.waist(key)
            if key != 'back':
                self.hooks[key] = origin, basis
                model.anchor(key)
                parts.extend(hang.thong(model, parts))
            for part in parts:
                part.verts = [tuple(origin + basis @ (Vector(v) * self.scale)) for v in part.verts]
            if key == 'back':
                seats.lean(self, parts)
                seats.fit(self, model, parts)
            if key == 'back' and self.i != 2:
                sides = [SLINGS[self.i]] if self.i in SLINGS else [-1, 1]
                for side in sides:
                    self.strap(model, origin, side)
        if self.i == 2:
            self.mantle(model)
        ornaments.build(self, model)
        return model.parts


def fit(arm, f, obj, collection, bind, pose):
    fittings = Fittings(f, obj)
    if f.p.i in CARRIERS and f.p.i != 2:
        fittings.lowered(arm, obj, pose)
    parts = fittings.construct()
    body = obj
    obj = studio.mesh_object(f.p.stem + '_Equipment', parts, f.p, collection)
    ids = np.zeros((len(obj.data.vertices), 4), dtype=np.int32)
    weights = np.zeros_like(ids)
    held = hang.bind(fittings, f, body, parts, fittings.hooks)
    start = 0
    for part in parts:
        block = slice(start, start + len(part.verts))
        if id(part) in held:
            ids[block], weights[block] = held[id(part)]
        else:
            if part.anchor != 'head':
                raise ValueError(f'No influence for {part.name} on {f.p.stem}')
            ids[block, 0] = f.ids['head']
        start = block.stop
    weights[:, 0] = 1024 - weights[:, 1:].sum(axis=1)
    bind(obj, arm, f, ids, weights)
