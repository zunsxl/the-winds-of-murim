"""Photograph the actual packed figures from 6 m and 2 m. Run in Blender 5.2."""
import argparse
import math
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import studio
from roster import PEOPLE


def set_scene(person, samples):
    src = studio.ART / 'rig' / (person.stem + '.blend')
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, 'denoising_use_gpu'):
        scene.cycles.denoising_use_gpu = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .051
    scene.cycles.adaptive_min_samples = min(6, samples)
    scene.cycles.transparent_max_bounces = 12
    scene.render.use_persistent_data = True
    scene.render.image_settings.compression = 12
    scene.render.film_transparent = True
    studio.rig_lights(scene)
    # Low, cool light caught off the water under the three large brims.
    fill = bpy.data.objects['Bounce']
    fill.location = (-.43, -2.29, .956)
    fill.data.color = (.825, .912, 1.)
    fill.data.energy = 74 if person.i in (2, 6, 17) else 33
    studio.aim(fill, (0., 0., 1.516))
    bpy.ops.mesh.primitive_plane_add(size=26., location=(0., 0., -.0001))
    floor = bpy.context.object
    floor.is_shadow_catcher = True
    floor.name = 'Shadow'
    return scene


def detail(scene, person, dest, size=1600, samples=88):
    """Frame the posed face itself with the 2 m inspection camera."""
    from mathutils import Vector
    from figure import Figure
    import numpy as np
    if person.i == 25:
        target = (0., -.097, 1.477)
        angle, span = -5., .221
    else:
        with np.load(studio.REVIEW / f'fit_{person.i:02d}.npz') as points:
            figure = Figure(person, points['v'])
        arm = next(o for o in scene.objects if o.type == 'ARMATURE')
        head = arm.pose.bones['head']
        nose = Vector(figure.nose * person.height)
        target = arm.matrix_world @ head.matrix @ head.bone.matrix_local.inverted() @ nose
        target += Vector((0., .030, .004))
        angle = 0.
        span = person.height * .142
    scene.cycles.samples = samples
    scene.cycles.adaptive_min_samples = min(28, samples)
    scene.cycles.adaptive_threshold = .009
    scene.render.filter_size = .96
    scene.view_settings.exposure = -.37 if person.i == 25 else -.24
    studio.photo(scene, dest, target, 2., angle, 1.2, size, size, span)


def shoot(person, args):
    folder = studio.REVIEW / args.folder / f'{person.i:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    scene = None
    for angle in args.angles:
        name = 'detail' if angle == 998 else 'portrait' if angle == 999 else f'{angle % 360:03d}'
        dest = folder / (name + '.png')
        if dest.exists() and not args.force:
            continue
        if scene is None:
            scene = set_scene(person, args.samples)
        if angle == 998:
            detail(scene, person, dest, args.detail_pixels, args.detail_samples)
        elif angle == 999:
            # Keep the top of the coiffure in frame, including tall official caps.
            wide = person.i in (2, 6, 17)
            span = max(.627, .348 * person.height) + (.081 if wide else 0.)
            h = person.height + .038 - span * .5
            a = {2: -12, 3: 21, 4: 19, 5: -19, 6: 11, 8: -19, 9: 14,
                 10: -21, 11: 17, 12: -15, 13: -18, 14: 19, 15: -20,
                 16: 14, 17: 9, 18: 17, 19: -17, 20: 19, 21: -16,
                 22: 17, 23: -21, 24: 19}.get(person.i, -16)
            size = args.pixels
            scene.cycles.samples = max(64, round(args.samples * 2.5))
            scene.cycles.adaptive_threshold = .016
            scene.cycles.adaptive_min_samples = 16
            scene.render.filter_size = 1.08
            # Keep bright cheeks off the shoulder of the tone curve.
            scene.view_settings.exposure = -.24
            # Allow the watchman's scabbard to clear the side of his portrait.
            x = .029 if person.i == 24 else 0.
            studio.photo(scene, dest, (x, 0., h), 2., a, 1.6, size, size, span)
        else:
            # Identical field of view, standing scale and eye height across the cast.
            pixels = args.pixels
            centre = 1.007
            elevation = math.degrees(math.asin((1.57 - centre) / 6.))
            scene.cycles.samples = args.samples
            scene.cycles.adaptive_threshold = .051
            scene.cycles.adaptive_min_samples = min(6, args.samples)
            scene.render.filter_size = 1.5
            scene.view_settings.exposure = 0.
            studio.photo(scene, dest, (0., 0., centre), 6., angle, elevation,
                         round(pixels * 2 / 3), pixels, 2.222)
    print('REVIEW', person.stem, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ids', type=int, nargs='+', default=list(range(1, 25)))
    parser.add_argument('--angles', type=int, nargs='+', default=[0, 999, 998, 150] +
                        [i for i in range(30, 360, 30) if i != 150])
    parser.add_argument('--folder', default='review')
    parser.add_argument('--pixels', type=int, default=1440)
    parser.add_argument('--detail-pixels', type=int, default=1600)
    parser.add_argument('--detail-samples', type=int, default=88)
    parser.add_argument('--samples', type=int, default=22)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--previous', type=Path, help='Archived art folder for matched close-ups only')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    studio.setup()
    if args.previous:
        studio.ART = args.previous.resolve(strict=True)
        args.folder = 'pre_focus/review'
        args.angles = [998]
        if 25 in args.ids:
            from huayan_build import PERSON
            src = studio.ART / 'HuaYan' / (PERSON.stem + '.blend')
            bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
            target = studio.REVIEW / args.folder / '25'
            target.mkdir(exist_ok=True, parents=True)
            detail(bpy.context.scene, PERSON, target / 'detail.png')
            args.ids.remove(25)
    for i in args.ids:
        shoot(PEOPLE[i - 1], args)


if __name__ == '__main__':
    main()
