"""Open the lacquer sample caddy on the tea factor's left palm."""

import bmesh
import numpy as np

import rig_gear
import rig_skin


def apply(ctx):
    """Replace the flat top under the lifted lid with a rolled brass lip and a deep lining."""
    if ctx.p.i != 5:
        raise ValueError('Expected the packed R2 tea factor')
    bones = [bone.name for bone in ctx.arm.data.bones]
    gear, = rig_skin.gather(ctx, bones, ('Equipment',))
    names = rig_gear.piece_names(gear)
    vessel = np.flatnonzero(names == 'belt_r/Lacquer sample caddy')
    brass = np.flatnonzero(names == 'belt_r/Spun brass rim')
    if len(vessel) != 120 or len(brass) != 240:
        raise ValueError('Expected the original held caddy and both brass bands')

    # Six turned rows in bind space, from foot to shoulder. The lid belongs
    # to the other hand. The separate sealed tin on the sash stays intact.
    rows = vessel.reshape(6, 20)
    centre = gear.v[rows[-1]].mean(axis=0)
    axis = centre - gear.v[rows[0]].mean(axis=0)
    axis /= np.linalg.norm(axis)
    radial = gear.v[rows[-1]] - centre
    radial /= np.linalg.norm(radial, axis=1, keepdims=True)
    mesh = gear.obj.data
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        shoulder = [bm.verts[int(i)] for i in rows[-1]]
        band = bm.verts[int(brass[-1])]
        metal = band.link_faces[0].material_index
        lacquer = shoulder[0].link_faces[0].material_index
        dye = bm.verts.layers.float_color['Dye']
        gold = np.array(band[dye])
        red = np.array(shoulder[0][dye])
        cap = [f for f in bm.faces if all(v in shoulder for v in f.verts)]
        if len(cap) != 18:
            raise ValueError('Expected a triangulated twenty-sided cap')
        bmesh.ops.delete(bm, geom=cap, context='FACES')
        uvs = list(bm.loops.layers.uv.values())
        deform = bm.verts.layers.deform.active
        tags = [bm.verts.layers.int[key] for key in ('Piece', 'Held')]

        def vertex(co, colour, light):
            point = bm.verts.new(co)
            for tag in tags:
                point[tag] = shoulder[0][tag]
            for joint, weight in shoulder[0][deform].items():
                point[deform][joint] = weight
            point[dye] = (*colour[:3] * light, colour[3])
            return point

        def triangle(vertices, coords, material, smooth=True):
            face = bm.faces.new(vertices)
            face.material_index = material
            face.smooth = smooth
            for loop, uv in zip(face.loops, coords):
                for layer in uvs:
                    loop[layer].uv = uv

        # Radius and height above the original shoulder in mm. Fold the
        # metal over the rim, leaving a narrow dark reveal below the roll.
        # Keep the complete turned solid under LOD1's 600-triangle limit.
        profile = [
            (29.2, 1.1, lacquer, red, .68),
            (30.5, 1.7, metal, gold, .90),
            (30.5, 4.0, metal, gold, 1.04),
            (29.5, 5.0, metal, gold, 1.20),
            (26.8, 5.0, metal, gold, 1.10),
            (25.8, 3.9, metal, gold, .65),
            (25.8, 0.0, lacquer, red, .27),
            (26.8, -63., lacquer, red, .14),
            (24.8, -67., lacquer, red, .10),
        ]
        previous, r, z, t = shoulder, 29.4, 0., 0.
        for radius, height, material, colour, light in profile:
            ring = [vertex(centre + .001 * (radius * direction + height * axis), colour, light)
                    for direction in radial]
            # Unwrap along the circumference and the length of the turned profile.
            end = t + .01 * np.hypot(radius - r, height - z)
            for i in range(20):
                j = (i + 1) % 20
                u, v = i * .09, (i + 1) * .09
                triangle((previous[i], previous[j], ring[j]), ((u, t), (v, t), (v, end)), material)
                triangle((previous[i], ring[j], ring[i]), ((u, t), (v, end), (u, end)), material)
            previous, r, z, t = ring, radius, height, end

        floor = vertex(centre + .001 * z * axis, red, .10)
        angles = np.arange(20) * (2 * np.pi / 20)
        disk = .5 + .01 * r * np.column_stack((np.cos(angles), np.sin(angles)))
        for i in range(20):
            j = (i + 1) % 20
            triangle((previous[i], previous[j], floor), (disk[i], disk[j], (.5, .5)), lacquer, False)
        bm.normal_update()
        bm.to_mesh(mesh)
        mesh.update()
    finally:
        bm.free()
