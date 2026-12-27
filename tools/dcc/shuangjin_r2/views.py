"""Matched Blender views of an open person. They find faults and cannot pass a character.

Cameras follow review.py and hair_views.py of the first pass. Also runs alone:
    python -B slot.py blender views.py -- --pinned --ids 24 --views portrait --folder before
"""
import argparse
from math import asin, degrees
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import studio

PORTRAIT = {2: -12, 3: 21, 4: 19, 5: -19, 6: 11, 8: -19, 9: 14, 10: -21, 11: 17, 12: -15, 13: -18,
            14: 19, 15: -20, 16: 14, 17: 9, 18: 17, 19: -17, 20: 19, 21: -16, 22: 17, 23: -21, 24: 19}
HAIR = {'hair': (-31., 5.), 'hair_side': (79., 7.), 'hair_back': (-156., 12.)}
MIRROR = (7, 10, 13, 18, 23, 24)
BRIMS = (2, 6, 17)
NAMES = ('portrait', 'face', *HAIR, 'hand_l', 'hand_r', 'torso', 'torso_back', 'legs', 'full', 'turn')


def lights(ctx, samples):
    scene = ctx.scene
    if scene.camera is None or 'Inspection' not in bpy.data.objects:
        studio.rig_lights(scene)
        fill = bpy.data.objects['Bounce']
        fill.location = (-.43, -2.29, .956)
        fill.data.color = (.825, .912, 1.)
        fill.data.energy = 74 if ctx.p.i in BRIMS else 33
        studio.aim(fill, (0., 0., 1.516))
        bpy.ops.mesh.primitive_plane_add(size=26., location=(0., 0., -.0001))
        bpy.context.object.is_shadow_catcher = True
        bpy.context.object.name = 'Shadow'
    c = scene.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, .02
    c.use_denoising, c.transparent_max_bounces = True, 32
    scene.render.use_persistent_data = True
    scene.render.film_transparent = True
    prefs = bpy.context.preferences.addons['cycles'].preferences
    if prefs.compute_device_type != 'NONE':
        c.device = 'GPU'
    return scene


def nose(ctx):
    """The posed tip of the nose: the foremost face vertex near the midline."""
    mesh = ctx.body.data
    ids = np.unique([v for poly in mesh.polygons if poly.material_index == 1 for v in poly.vertices])
    v = core.vertices(ctx.body)[ids]
    middle = np.median(v[:, 0])
    near = v[abs(v[:, 0] - middle) < .018]
    low, high = np.quantile(v[:, 2], (.3, .75))
    band = near[(near[:, 2] > low) & (near[:, 2] < high)]
    tip = Vector(band[np.argmin(band[:, 1])])
    head = ctx.arm.pose.bones['head']
    return ctx.arm.matrix_world @ head.matrix @ head.bone.matrix_local.inverted() @ tip


def shoot(ctx, names, folder='build', samples=48, pixels=1440):
    p, scene = ctx.p, lights(ctx, samples)
    out = core.REVIEW / folder / f'{p.i:02d}'
    out.mkdir(parents=True, exist_ok=True)
    bpy.context.view_layer.update()
    tip = nose(ctx)
    for name in names:
        dest = out / f'{name}.png'
        scene.view_settings.exposure = -.24
        if name == 'portrait':
            span = max(.627, .348 * p.height) + (.081 if p.i in BRIMS else 0.)
            target = (.029 if p.i == 24 else 0., 0., p.height + .038 - span * .5)
            studio.photo(scene, dest, target, 2., PORTRAIT.get(p.i, -16), 1.6, pixels, pixels, span)
        elif name == 'face':
            studio.photo(scene, dest, tip + Vector((0., .03, .004)), 2., 0., 1.2, pixels, pixels, p.height * .142)
        elif name in HAIR:
            scene.view_settings.exposure = -.15
            angle, elevation = HAIR[name]
            if p.i in MIRROR and name != 'hair_back':
                angle *= -1
            if p.i in BRIMS:
                elevation = {'hair': -3., 'hair_side': -1., 'hair_back': 1.}[name]
            top = p.height + .036
            base = tip.z - (.224 if p.i in (3, 19) else .152 if p.i in (9, 14, 22, 24) else .125)
            span = max(top - base, .555 if p.i in BRIMS else 0.)
            studio.photo(scene, dest, (tip.x, tip.y + .105, (base + top) * .5), 2., angle, elevation,
                         pixels, pixels, span)
        elif name in ('hand_l', 'hand_r'):
            bone = ctx.arm.pose.bones['middle_01' + name[-2:]]
            angle = 35. if name == 'hand_l' else -35.
            studio.photo(scene, dest, ctx.arm.matrix_world @ bone.head, 2., angle, 6., pixels, pixels, .34)
        elif name in ('torso', 'torso_back', 'legs'):
            height = p.height * (.27 if name == 'legs' else .66)
            studio.photo(scene, dest, (0., 0., height), 2., 155. if name == 'torso_back' else -14.,
                         3., pixels, pixels, p.height * .52)
        elif name in ('full', 'turn') or name.isdigit():
            scene.view_settings.exposure = 0.
            angles = range(0, 360, 30) if name == 'turn' else (0, 150) if name == 'full' else (int(name),)
            for angle in angles:
                studio.photo(scene, out / f'{angle:03d}.png', (0., 0., 1.007), 6., angle,
                             degrees(asin((1.57 - 1.007) / 6.)), round(pixels * 2 / 3), pixels, 2.222)
        else:
            raise ValueError(f'Unknown view {name}. Use {NAMES} or an angle')
        print('VIEW', p.i, name, dest, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    ap.add_argument('--views', nargs='+', default=['portrait'])
    ap.add_argument('--folder', default='build')
    ap.add_argument('--samples', type=int, default=48)
    ap.add_argument('--pixels', type=int, default=1440)
    ap.add_argument('--pinned', action='store_true', help='Show the untouched reference rigs')
    ap.add_argument('--scene', type=Path, default=core.SCENES)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    studio.setup()
    for i in args.ids:
        ctx = core.open_person(i, None if args.pinned else args.scene / f'{i:02d}.blend')
        shoot(ctx, args.views, args.folder, args.samples, args.pixels)


if __name__ == '__main__':
    main()
