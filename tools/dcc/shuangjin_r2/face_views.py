"""Read a packed R2 rig and compare its stance, rest shape and fully closed lids.

    python -B slot.py blender face_views.py -- --ids 13 17 --folder faces

Cycles close-ups at 2 m. Each manifest records the rig and image hashes, lens,
framing and pose. Shape and armature changes live only in the open session.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core
import hero_core
import hero_views
import studio
import views


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def blink():
    """Close both lids together, including the parts that follow the face."""
    found = set()
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or obj.data.shape_keys is None:
            continue
        keys = obj.data.shape_keys
        keys.animation_data_clear()
        for key in keys.key_blocks[1:]:
            closed = key.name in ('eyeBlinkLeft', 'eyeBlinkRight')
            key.value = float(closed)
            if closed and obj.name.endswith('_Body'):
                found.add(key.name)
    if len(found) != 2:
        raise ValueError('The body needs both blink shapes')
    bpy.context.view_layer.update()


def shoot(i, rigs, folder, samples, pixels):
    hero = i == len(core.PEOPLE) + 1
    stem = hero_core.STEM if hero else core.stem(core.person(i))
    path = rigs / f'{stem}.blend'
    out = folder / f'{i:02d}'
    out.mkdir(parents=True, exist_ok=True)
    if hero:
        scene = hero_views.open_scene(path)
        arm = next(o for o in scene.objects if o.type == 'ARMATURE')
        hero_views.quality(scene, samples, -.37, .96)
        centre, span = Vector((0., -.115, 1.477)), .209
    else:
        ctx = core.open_person(i, path)
        scene, arm = views.lights(ctx, samples), ctx.arm
        scene.view_settings.exposure = -.24
        bpy.context.view_layer.update()
        centre, span = views.nose(ctx) + Vector((0., .03, .006)), ctx.p.height*.127
    scene.render.engine = 'CYCLES'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces = 5, 2
    if bpy.context.preferences.addons['cycles'].preferences.compute_device_type == 'OPTIX':
        scene.cycles.denoiser = 'OPTIX'
    evidence = dict(asset=stem, sha256=digest(path), renderer=bpy.app.version_string,
                    samples=samples, pixels=pixels, exposure=scene.view_settings.exposure)

    def photo(name, angle):
        image = out / f'{name}.png'
        studio.photo(scene, image, centre, 2., angle, 0., pixels, pixels, span)
        evidence[name] = dict(camera=list(scene.camera.location), target=list(centre),
                              lens=scene.camera.data.lens, angle=angle, span=span,
                              pose=arm.data.pose_position, sha256=digest(image))

    photo('acting', 0.)
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    if not hero:
        centre = views.nose(ctx) + Vector((0., .03, .006))
    photo('level', 0.)
    photo('angle', -31.)
    blink()
    centre, span = centre + Vector((0., 0., .027)), .147
    photo('blink', 0.)
    photo('blink_angle', -29.)
    (out / 'survey.json').write_text(json.dumps(evidence, indent=1) + '\n', encoding='utf-8', newline='\n')
    print('FACE VIEWS', stem, evidence['sha256'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids', type=int, nargs='+', choices=range(1, 26), default=range(1, 26))
    parser.add_argument('--rigs', type=Path, default=core.ART / 'rig')
    parser.add_argument('--folder', default='faces')
    parser.add_argument('--samples', type=int, default=48)
    parser.add_argument('--pixels', type=int, default=1080)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    folder = (core.REVIEW / args.folder).resolve()
    if not folder.is_relative_to(core.REVIEW.resolve()):
        parser.error('Choose a folder under the local review directory')
    studio.setup()
    for i in args.ids:
        shoot(i, args.rigs.resolve(), folder, args.samples, args.pixels)


if __name__ == '__main__':
    main()
