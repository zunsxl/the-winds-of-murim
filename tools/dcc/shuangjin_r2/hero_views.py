"""Matched Blender views of Hua Yan. The cameras, light and exposure are those of the first pass.

    python -B slot.py blender hero_views.py -- --pinned --views portrait face --folder before
    python -B slot.py blender hero_views.py -- --views portrait hair_back --folder build
    python -B slot.py blender hero_views.py -- --views upper0 upper180 --move reach crouch --folder moves
    python -B slot.py blender hero_views.py -- --views turn45 --pose blink:blink=1 laugh:smile=.8,jaw=.4 --folder faces

`ear_l` and `ear_r` are the regression test beside each earring. `--bald` hides every hair.
"""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import hero_core as hc
import studio

HAIR = {'hair': (-31., 5.), 'hair_side': (79., 7.), 'hair_back': (-156., 12.)}
NAMES = ('portrait', 'face', *HAIR, 'nape', 'nape_r', 'ends', 'ear_l', 'ear_r', 'eyes', 'eye_l', 'eye_r', 'lid_l', 'lid_r', 'chest', 'turn<degrees>', 'far<metres>', 'whole<degrees>', 'upper<degrees>')
HAIR_SLOTS = ('M_SJ_HuaYan_HairCard', 'M_SJ_Damask', 'M_SJ2_HuaYan_Hair')


def open_scene(path):
    studio.setup()
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    device()
    return bpy.context.scene


def device():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    if prefs.compute_device_type != 'NONE':
        bpy.context.scene.cycles.device = 'GPU'


def quality(scene, samples, exposure, sharp=1.):
    c = scene.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, .014
    c.adaptive_min_samples = min(16, samples)
    c.transparent_max_bounces = 32
    c.use_denoising = True
    scene.render.use_persistent_data = True
    scene.render.film_transparent = True
    scene.render.image_settings.compression = 10
    scene.render.filter_size = sharp
    scene.view_settings.exposure = exposure


def strip_light(on):
    """The tall lamp that the first pass used for its hair views only."""
    lamp = bpy.data.objects.get('Silk bounce')
    if lamp is None:
        source = bpy.data.lights.new('Silk bounce', 'AREA')
        source.shape, source.size, source.size_y = 'RECTANGLE', .53, 1.55
        source.energy, source.color = 48., (.78, .87, 1.)
        lamp = bpy.data.objects.new('Silk bounce', source)
        bpy.context.scene.collection.objects.link(lamp)
        target = Vector((0., -.019, 1.489))
        lamp.location = target + Vector((-1.34, 1.42, .41))
        studio.aim(lamp, target)
    lamp.hide_render = not on


def shoot(names, folder, samples=64, pixels=1440):
    scene = bpy.context.scene
    out = core.REVIEW / folder / '25'
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        dest = out / f'{name}.png'
        strip_light(name in HAIR or name in ('nape', 'nape_r', 'ends'))
        if name == 'portrait':
            quality(scene, samples, -.24, 1.08)
            studio.photo(scene, dest, (0., 0., 1.6801 + .038 - .627*.5), 2., -16., 1.6, pixels, pixels, .627)
        elif name == 'face':
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (0., -.097, 1.477), 2., -5., 1.2, 1600, 1600, .221)
        elif name.startswith('turn'):
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (0., -.06, 1.477), 2., float(name[4:] or 0), 1.2, pixels, pixels, .24)
        elif name.startswith('whole'):                   # the full figure from the first pass's camera, wide enough for a stride
            quality(scene, samples, -.24)
            studio.photo(scene, dest, (0., 0., .838), 6., float(name[5:] or 0), 7., round(pixels*.8), pixels, 1.94)
        elif name.startswith('upper'):                   # from the waist up, where hero_ease.py changes her skin
            quality(scene, samples, -.24)
            studio.photo(scene, dest, (0., 0., 1.355), 6., float(name[5:] or 0), 4., pixels, pixels, .82)
        elif name.startswith('far'):                     # as sharp as in play: 3 mm a pixel at 5 m
            quality(scene, samples, -.24)
            away = float(name[3:])
            studio.photo(scene, dest, (0., -.02, 1.38), away, -16., 2., 480, 480, 480*.0006*away)
        elif name in HAIR:
            quality(scene, samples, -.36)
            studio.photo(scene, dest, (0., -.019, 1.489), 2., *HAIR[name], pixels, pixels, .428)
        elif name == 'nape':
            quality(scene, samples, -.36)
            studio.photo(scene, dest, (0., .05, 1.30), 2., 180., 6., pixels, round(pixels*1.3), .42)
        elif name == 'nape_r':                          # behind her right, where the player's camera stands
            quality(scene, samples, -.36)
            studio.photo(scene, dest, (-.045, .05, 1.455), 2., -150., 8., pixels, pixels, .19)
        elif name == 'ends':
            quality(scene, samples, -.36)
            studio.photo(scene, dest, (0., .05, 1.12), 2., 180., 4., pixels, pixels, .42)
        elif name in ('ear_l', 'ear_r'):
            side = 1. if name[-1] == 'l' else -1.
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (.062*side, -.05, 1.452), 2., 52.*side, 2., pixels, pixels, .135)
        elif name in ('eye_l', 'eye_r'):
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (.0305 if name[-1] == 'l' else -.0305, -.10, 1.4925), 2., -5., 1.2, 1200, 600, .038)
        elif name in ('lid_l', 'lid_r'):                 # the inner half of a lower lid
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (.0245 if name[-1] == 'l' else -.0245, -.10, 1.4865), 2., 0., 1.2, 1400, 700, .0175)
        elif name == 'eyes':
            quality(scene, samples, -.37, .96)
            studio.photo(scene, dest, (0., -.10, 1.507), 2., -5., 1.2, 1600, 800, .125)
        elif name == 'chest':
            quality(scene, samples, -.24)
            studio.photo(scene, dest, (0., -.06, 1.372), 2., -8., 4., pixels, round(pixels*.55), .30)
        else:
            raise ValueError(f'Unknown view {name}. Use {NAMES}')
        print('VIEW', name, dest, flush=True)


def act(poses, views, folder, samples=32, pixels=1080):
    """Shoot the views in each pose, name:shape=value,shape=value, into a folder of its own. Ends at rest."""
    import hero_pose
    for pose in poses:
        name, _, values = pose.partition(':')
        hero_pose.shapes(dict((k, float(v)) for k, v in (p.split('=') for p in values.split(','))) if values else {})
        shoot(views, f'{folder}/{name}', samples, pixels)
    hero_pose.shapes({})


def bald():
    """Hide strands and the moulded hair, so that jaw, ear and neck show."""
    for obj in [o for o in bpy.data.objects if o.type == 'MESH']:
        if obj.name.endswith(('_Hair', '_Strands', 'HuaYan_Lashes')):
            obj.hide_render = True
    body = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name in ('BodyClean', hc.STEM + '_Body'))
    mask = hc.hair_faces(body)
    clear = bpy.data.materials.new('Hidden')
    clear.use_nodes = True
    tree = clear.node_tree
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], tree.nodes['Material Output'].inputs[0])
    slots = np.empty(len(body.data.polygons), 'i')
    body.data.polygons.foreach_get('material_index', slots)
    body.data.materials.append(clear)
    slots[mask] = len(body.data.materials) - 1
    body.data.polygons.foreach_set('material_index', slots)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--views', nargs='+', default=['portrait'])
    ap.add_argument('--folder', default='hero')
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--pixels', type=int, default=1440)
    ap.add_argument('--pinned', action='store_true', help='Show the approved source')
    ap.add_argument('--bald', action='store_true')
    ap.add_argument('--scene', type=Path, default=hc.HERE / 'stage' / '25.blend')
    ap.add_argument('--pose', nargs='*', default=[], help='Poses as name:shape=value,shape=value')
    ap.add_argument('--move', nargs='*', default=[], help='Working poses of hero_check.py')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    open_scene(hc.SOURCE if args.pinned else args.scene)
    if args.bald:
        bald()
    if args.move:
        import hero_act
        import hero_check
        ctx = hero_act.open_stage(args.scene)
        device()
        for name in args.move:
            hero_check.strike(ctx, name)
            shoot(args.views, f'{args.folder}/{name}', args.samples, args.pixels)
    elif args.pose:
        act(args.pose, args.views, args.folder, args.samples, args.pixels)
    else:
        shoot(args.views, args.folder, args.samples, args.pixels)


if __name__ == '__main__':
    main()
