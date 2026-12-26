"""Skin-fitted hair cards and rain-cape fringe on the final character meshes."""
from math import atan2, cos, pi, sin
import random

import bpy
from mathutils import Vector
from mathutils.geometry import barycentric_transform
from mathutils.bvhtree import BVHTree
import numpy as np

from geometry import sample
import studio


# Forehead part, hairline, temple reach, height and dye on each sculpt.
# The guide grid is 1000 units per figure height, centred on the nose at (130,150).
SCALP = {
    4: (131, 91, 39, 53, '302D2C'),
    5: (139, 77, 45, 49, '343232'),
    10: (130, 87, 42, 59, '302927'),
    12: (128, 90, 47, 46, '544F49'),
    13: (129, 91, 42, 54, '41362D'),
    14: (128, 82, 43, 40, 'ABA699'),
    15: (129, 86, 44, 39, '615D58'),
    16: (130, 85, 39, 51, '322F2E'),
    18: (128, 80, 45, 45, '5D5548'),
    21: (130, 78, 45, 26, '271E1C'),
    22: (131, 88, 36, 27, '605D58'),
}
# Dye, lock count, and cross sections down the groom in nose-grid units.
# Each section gives height, centre, half-width and front depth. Follow
# the actual sweep of isolated beard tips instead of the collar behind.
CHIN = {
    3: ('8D897F', 9, ((180, 130, 14, 18), (193, 131, 10, 14), (207, 129, 6, 14),
                      (220, 127, 5, 18), (234, 125, 2, 23), (243, 125, 1, 24))),
    8: ('696561', 9, ((189, 127, 24, 15), (198, 129, 21, 13), (206, 129, 17, 16),
                      (215, 128, 8, 21))),
    9: ('574233', 7, ((179, 126, 11, 12), (192, 128, 10, 12), (208, 127, 8, 17),
                      (221, 126, 4, 21), (230, 126, 1, 24))),
    14: ('B5AFA4', 8, ((178, 128, 15, 17), (193, 128, 16, 12), (209, 128, 12, 14),
                       (222, 127, 5, 16), (234, 126, 1, 23))),
    19: ('AFA899', 10, ((178, 129, 16, 14), (198, 129, 16, 9), (215, 130, 13, 4),
                        (230, 129, 8, 7), (244, 126, 5, 15), (255, 125, 1, 17))),
    22: ('655650', 8, ((181, 128, 19, 12), (196, 130, 18, 12), (216, 129, 12, 17),
                       (232, 128, 7, 19), (245, 126, 1, 21))),
    24: ('484441', 8, ((176, 128, 18, 11), (190, 130, 18, 8), (201, 131, 15, 9),
                       (210, 132, 8, 11), (213, 132, 2, 13))),
}
# Philtrum, turn and outer ends traced on the 256-unit face_sample patch.
# Use separate ends for the two sides: the mouths and whiskers are asymmetric.
MOUSTACHE = {
    6:  (128, 149, 150, (68, 159), (186, 164), '332726'),
    8:  (124, 149, 155, (61, 176), (195, 179), '60574E'),
    9:  (115, 146, 153, (73, 175), (166, 183), '533825'),
    14: (122, 150, 157, (51, 195), (194, 185), 'B9B1A6'),
    19: (123, 148, 158, (61, 202), (185, 197), 'B4AC9F'),
    22: (126, 152, 163, (80, 196), (170, 193), '51423A'),
    24: (123, 143, 148, (63, 182), (184, 179), '403631'),
}


def material():
    mat = bpy.data.materials.new('M_SJ_Fibres')
    mat.use_nodes = True
    t = mat.node_tree
    shader = t.nodes.get('Principled BSDF')
    shader.location = (350, 200)
    t.nodes.get('Material Output').location = (750, 200)
    link = t.links.new
    image = t.nodes.new('ShaderNodeTexImage')
    image.location = (-520, -120)
    filename = studio.STAGE / 'Textures' / 'T_SJ_Fibres_DA.png'
    image.image = bpy.data.images.load(str(filename), check_existing=True)
    colour = t.nodes.new('ShaderNodeVertexColor')
    colour.location = (-515, 229)
    colour.layer_name = 'Dye'
    shade = t.nodes.new('ShaderNodeMixRGB')
    shade.location = (-75, 186)
    shade.blend_type = 'MULTIPLY'
    shade.inputs[0].default_value = 1.
    link(image.outputs[0], shade.inputs[1])
    link(colour.outputs[0], shade.inputs[2])
    link(shade.outputs[0], shader.inputs['Base Color'])
    link(image.outputs[1], shader.inputs['Alpha'])
    shader.inputs['Roughness'].default_value = .46
    shader.inputs['Specular IOR Level'].default_value = .265
    tangent = t.nodes.new('ShaderNodeTangent')
    tangent.direction_type = 'UV_MAP'
    tangent.uv_map = 'UVMap'
    tangent.location = (-114, -384)
    link(tangent.outputs['Tangent'], shader.inputs['Tangent'])
    shader.inputs['Anisotropic'].default_value = .42
    shader.inputs['Anisotropic Rotation'].default_value = .25
    mat.use_backface_culling = False
    return mat


class Groom:
    def __init__(self, f, body):
        self.f = f
        self.i = f.p.i
        self.origin = f.nose * f.p.height
        self.unit = f.p.height / 1000.
        self.follow = set()
        self.rng = random.Random(1569 * self.i)
        self.tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
        self.verts, self.uv, self.tint, self.faces, self.skin = [], [], [], [], []

    def project(self, point):
        u, v = point
        x = self.origin[0] + (u - 130) * self.unit
        z = self.origin[2] + (150 - v) * self.unit
        loc = self.tree.ray_cast((x, -.64, z), (0., 1., 0.), 1.24)[0]
        return [x, loc.y if loc else None, z]

    def sweep(self, guide, width, dye, lane=0, steps=11, feather=0., key='head'):
        path = sample(guide, steps)
        projected = [self.project(pt) for pt in path]
        # Reject a missed root, then carry a tip beyond the silhouette without
        # snapping it down onto the collar behind the lock.
        if projected[0][1] is None:
            return
        depth = [projected[0][1]]
        last = projected[0][1]
        delta = 0.
        for x, d, z in projected[1:]:
            if lane == 1 and (d is None or abs(d - last) > .016):
                break
            if d is None or abs(d - last) > .024:
                d = last + delta * .45
            delta = d - last
            depth.append(d)
            last = d
        steps = len(depth)
        if steps < 5:
            return
        rows = []
        for j in range(steps):
            row = []
            t = j / (steps - 1)
            a, b = path[max(j-1, 0)], path[min(j+1, steps-1)]
            tangent = Vector((b[0]-a[0], b[1]-a[1])).normalized()
            # Ease the tips into the sculpt even where masked alpha clips.
            taper = 1. - .411*t*t if lane == 3 else .52 + .48*sin(pi*t) - .31*t*t
            span = width * .5 * taper
            for k in range(3):
                u, v = path[j]
                side = k - 1
                pos = self.project((u + side * span * tangent.y, v - side * span * tangent.x))
                if pos[1] is None or abs(pos[1] - depth[j]) > .012:
                    pos[1] = depth[j]
                loft = .00095 + .00109 * sin(t * pi) - .00065 * abs(side)
                if lane != 3:
                    loft *= .25 + .55*sin(t*pi)
                pos[1] -= loft + feather * t * t
                row.append(pos)
            rows.append(row)
        if lane != 3:
            # Keep rail depth changes continuous at sharp carved ridges.
            rail = np.asarray(rows)
            h = rail[:, :, 1]
            middle = h[:, 1].copy()
            slope = np.clip(.5*(h[:, 2]-h[:, 0]), -.0045, .0045)
            for _ in range(2):
                slope[1:-1] = .25*(slope[:-2] + 2*slope[1:-1] + slope[2:])
            middle[1:-1] += np.clip(.24*(middle[:-2]+middle[2:]-2*middle[1:-1]), -.0009,.0009)
            h[:] = middle[:,None]+np.column_stack((-slope+.00031, np.zeros(steps), slope+.00031))
            rows = rail
        self.ribbon(rows, dye, lane, key)

    def ribbon(self, rows, dye, lane, key='head'):
        """Three rails per card, matching the shared fibre atlas."""
        start = len(self.verts)
        gain = self.rng.uniform(.71, 1.27)
        colour = studio.linear(dye)
        # Offset the weave within its lane, leaving margin for mip filtering.
        drift = .017*sin(start*.631) if lane != 3 else 0.
        for j, row in enumerate(rows):
            t = j / (len(rows) - 1)
            for k, point in enumerate(row):
                self.verts.append(tuple(point))
                self.uv.append(((lane + .038 + drift + .462*k) * .25, t))
                self.tint.extend([min(c * gain * (.76 + .54*t), 1.) for c in colour] + [1.])
                self.skin.append(self.f.ids[key])
                p = start + 3*j + k
                if j and k:
                    self.faces.append((p - 4, p - 1, p, p - 3))

    def rolled_crown(self, guide, d, dye):
        # The bun is behind the hairline on these two sculpts. Cast inward
        # around the skull instead of extending missed frontal rays vertically.
        axis_y = self.origin[1] + (71 if self.i == 5 else 59)*self.unit
        axis_z = self.origin[2] + 42*self.unit
        # Pull temple rails inward before the skull narrows into the side locks.
        guide = [(130 + (x - 130)*(1 - .32*d*d), v) for x, v in guide]
        _, y, z = self.project(guide[0])
        if y is None:
            return
        start = atan2(z - axis_z, axis_y - y)
        end = 1.51 - .52*d*d
        rows = []
        for j, (u, _) in enumerate(sample(guide, 17)):
            t = j / 16
            angle = start + t*(end - start)
            radial = Vector((0., -cos(angle), sin(angle)))
            row = []
            for side in (-1, 0, 1):
                span = 4.2*(.51 + .49*sin(pi*t) - .26*t*t)
                x = self.origin[0] + (u - 130 - side*span)*self.unit
                axis = Vector((x, axis_y, axis_z))
                hit = self.tree.ray_cast(axis + radial*.25, -radial, .25)[0]
                if hit is None:
                    return
                lift = .00055 + .0012*sin(pi*t) - .00038*abs(side)
                row.append(hit + radial*lift)
            rows.append(row)
        self.ribbon(rows, dye, 1)

    def crown(self):
        u, line, width, rise, dye = SCALP[self.i]
        front = self.i in (4, 14, 15, 16, 22)
        for side in (-1, 1):
            # Side-parted and wrapped styles flow across the temples.
            # Tall frontal fans on these cuts visibly crossed the sculpt.
            lateral = self.i in (5, 12, 13, 15, 18, 21)
            count = 3 if lateral else 6
            for n in range(count):
                d = (n + .3) / (10.5 if lateral else 8.4)
                x = u + side * (3. + d * (width - 2.))
                y = line + (22. if front else 36.) * d ** 3.1 - 4. * sin(pi * d)
                y += self.rng.uniform(-2., 1.9)
                peak = line - rise * (.92 - .366 * d)
                if self.i == 21:
                    peak = line - rise * .73 + 33. * d ** 2
                guide = [(x, y + 2.7),
                         (x + side * (3.2 + d * 4.), .768 * y + .232 * peak),
                         (u + side * width * (.135 + d * .895), .485 * y + .515 * peak),
                         (u + side * width * (.102 + .48 * d), peak)]
                if self.i in (5, 10):
                    self.rolled_crown(guide, d, dye)
                else:
                    width0 = 2.5 if self.i in (21,22) else 4.7 if lateral else 6.3
                    self.sweep(guide, width0, dye, lane=1, steps=10 if self.i in (21,22) else 15)

    def long_beard(self):
        dye, locks, profile = CHIN[self.i]
        heights, centres, widths, depths = zip(*profile)
        length = heights[-1] - heights[0]
        # Independent seed so changes to the crown can't move the chin roots.
        rng = random.Random(11731 + self.i)
        for n in range(locks):
            s = 2*(n + rng.uniform(.25, .75))/locks - 1
            edge = abs(s)
            root = heights[0] + edge*(16 if self.i == 19 else 6) + rng.uniform(-2., 2.)
            tip = heights[-1] - length*(.20*edge**2 + rng.uniform(.01, .08))
            bow = rng.uniform(-1.5, 1.5)
            spread = min(3.8, widths[0]*1.5/locks) * rng.uniform(.8, 1.1)
            # Break a few fine fibres away from their parent lock. They
            # share its bend at the skin, then take a shorter, finer arc.
            for wisp in range(1 + n % 2):
                end = tip - wisp * length * rng.uniform(.06, .23)
                drift = wisp * rng.choice((-1., 1.)) * rng.uniform(1.2, 2.3)
                steps = max(8, round((end-root)/4.) + 2)
                rows = []
                for j in range(steps):
                    t = j/(steps-1)
                    h = root + t*(end-root)
                    centre = np.interp(h, heights, centres)
                    width = np.interp(h, heights, widths)
                    ridge = np.interp(h, heights, depths)
                    u = centre + s*width + bow*sin(2*pi*t)*sin(pi*t) + drift*(.3 + t)
                    half = spread*(.43 if wisp else 1.)*(.46 + .61*sin(pi*t) - .34*t*t)
                    row = []
                    for side in (-1, 0, 1):
                        x = u + side*half
                        pos = self.project((x, h))
                        # Seat the root on the actual chin. Past the crest,
                        # let the measured profile limit how far a ray can
                        # follow a shoulder or neck behind the free fringe.
                        limit = self.origin[1] + self.unit*(ridge + (10 - 4*t)*edge**2 + 1.)
                        if j:
                            prev = rows[-1][side+1][1]
                            depth = min(pos[1], limit) if pos[1] is not None else limit
                            pos[1] = np.clip(depth, prev - .006, prev + .006)
                        elif pos[1] is None:
                            break
                        lift = .00018 + (.0015 + .0007*wisp)*sin(t*pi) + .001*t*t
                        pos[1] -= lift*(1 - .28*abs(side))
                        row.append(pos)
                    if len(row) != 3:
                        break
                    # A rail can miss the narrow tip while its centre still hits.
                    span = 1.15*half*self.unit
                    for rail in (row[0], row[2]):
                        rail[1] = np.clip(rail[1], row[1][1] - span, row[1][1] + span)
                    rows.append(row)
                if len(rows) == steps:
                    self.ribbon(rows, dye, 0 if wisp else 2)

    def upper_lip(self):
        # Short hairs grow down from the philtrum, the outer ones fan out
        # and follow the cheek. Keep the parted roots off the nostrils.
        mid, root, turn, left, right, dye = MOUSTACHE[self.i]
        rng = random.Random(3043 + self.i)
        for end, bottom in (left, right):
            dx = end - mid
            inner = turn + (4 if self.i in (9, 22, 24) else 8)
            for n, spread in enumerate((.07, .32, .62, .91)):
                start = mid + dx*(.03 + .32*spread)
                finish = mid + dx*(.29 + .77*spread)
                rise = root + rng.uniform(-.5, 1.5)
                tip = inner + (bottom - inner)*spread**2.6
                for wisp in range(1 + n % 2):
                    # Tuck the short secondary fan under the main tuft.
                    offset = wisp*rng.uniform(1., 2.5)
                    reach = (finish-start)*(1 - .12*wisp)
                    guide = [(start, rise + offset),
                             (start + .32*reach, rise + .56*(turn-rise) + 2. + offset),
                             (start + .78*reach, turn + .39*(tip-turn) + offset),
                             (start + reach, tip + rng.uniform(-1., 1.))]
                    path = [(130 + (u-128)*110/256, 150 + (v-128)*110/256)
                            for u, v in guide]
                    width = rng.uniform(1.4, 2.) if wisp else rng.uniform(3.3, 4.6)
                    if n == 3:
                        width *= .56 if self.i == 24 else .79
                    self.sweep(path, width, dye, 0 if wisp else 2, 7+n, .0006 + .0006*wisp)

    def facial(self):
        if self.i in CHIN:
            self.long_beard()
        if self.i in MOUSTACHE:
            self.upper_lip()

    def rain_fringe(self):
        for s in (-1, 1):
            for k in range(24):
                d = k / 23.
                x = 130. + s * (14. + 97. * d)
                y = 218. - 18. * sin(d * pi) + self.rng.uniform(-7., 4.)
                x0 = 130. + s * (12. + d * 60.)
                l = self.rng.uniform(29., 71.)
                dx = s * self.rng.uniform(9., 37.)
                guide = [(x0, y - 11.), (x, y + 7.), (x + .64 * dx, y + .563 * l),
                         (x + dx, y + l)]
                dye = self.rng.choice(['B4884D', '926436', 'CFAF6F', 'B78A49', 'D8B478'])
                self.sweep(guide, self.rng.uniform(6., 11.), dye, 3, 9, .008, key='spine_05')

    def build(self):
        if self.i in SCALP:
            self.crown()
        self.facial()
        if self.i == 2:
            import hang
            hang.fringe(self)
        import hair_flow, nape, tail_flow, temple_wisps
        hair_flow.add(self)
        tail_flow.add(self)
        nape.add(self)
        temple_wisps.add(self)

    def weights(self, body):
        """Transfer blended body weights to locks crossing the moving neck."""
        groups = np.zeros((len(self.skin), 4), dtype='i')
        groups[:, 0] = self.skin
        weights = np.zeros_like(groups)
        weights[:, 0] = 1024
        axes = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))
        mesh = body.data
        joint = [self.f.ids[group.name] for group in body.vertex_groups]
        for k in self.follow:
            co, _, face, _ = self.tree.find_nearest(Vector(self.verts[k]))
            points = [mesh.vertices[p] for p in mesh.polygons[face].vertices]
            factors = barycentric_transform(co, *(v.co for v in points), *axes)
            by_joint = {}
            for amount, point in zip(factors, points):
                for group in point.groups:
                    b = joint[group.group]
                    by_joint[b] = by_joint.get(b, 0.) + max(0.,amount)*group.weight
            keep = sorted(by_joint, key=by_joint.get, reverse=True)[:4]
            total = sum(by_joint[b] for b in keep)
            if not total:
                continue
            groups[k,:len(keep)] = keep
            weights[k,:len(keep)] = [round(by_joint[b]*1024./total) for b in keep]
            weights[k,0] += 1024-int(weights[k].sum())
        return groups, weights


def fit(arm, f, body, collection, bind):
    cards = Groom(f, body)
    cards.build()
    if not cards.faces:
        return
    label = f.p.stem + '_Fibres'
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(cards.verts, [], cards.faces)
    mesh.materials.append(material())
    mesh.polygons.foreach_set('use_smooth', np.ones(len(cards.faces), dtype=bool))
    dye = mesh.color_attributes.new('Dye', 'FLOAT_COLOR', 'POINT')
    dye.data.foreach_set('color', np.array(cards.tint, dtype='f'))
    mesh.color_attributes.active_color = dye
    loops = np.array(cards.uv, dtype='f')[np.array(cards.faces)]
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', loops.ravel())
    mesh.update()
    obj = bpy.data.objects.new(label, mesh)
    collection.objects.link(obj)
    bind(obj, arm, f, *cards.weights(body))
