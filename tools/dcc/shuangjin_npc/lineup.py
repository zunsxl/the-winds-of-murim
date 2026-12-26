"""One linked Blender scene per district. The packed source files stay editable."""
import argparse
from math import cos, pi, sin
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import studio
from roster import DISTRICTS, PEOPLE


def sweep():
    profile = [(-8., -.001), (1.35, -.001)]
    for n in range(1, 19):
        a = n * pi / 36.
        profile.append((1.35 + sin(a), .999 - cos(a)))
    profile.append((2.35, 6.))
    mesh = bpy.data.meshes.new('Seamless ground')
    v = [(x, y, z) for y, z in profile for x in (-8., 8.)]
    mesh.from_pydata(v, [], [(i, i+1, i+3, i+2) for i in range(0, len(v)-2, 2)])
    for poly in mesh.polygons:
        poly.use_smooth = True
    mat = bpy.data.materials.new('Studio slate')
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (.133, .173, .185, 1.)
    shader.inputs['Roughness'].default_value = .901
    mesh.materials.append(mat)
    return bpy.data.objects.new('Ground', mesh)


def link_person(scene, p, x):
    src = studio.ART / 'rig' / (p.stem + '.blend')
    with bpy.data.libraries.load(str(src), link=True) as (available, use):
        if p.stem not in available.collections:
            raise ValueError('Missing collection ' + p.stem)
        use.collections = [p.stem]
    col, = use.collections
    copy = bpy.data.objects.new(f'{p.i:02d} · {p.role}', None)
    copy.instance_type = 'COLLECTION'
    copy.instance_collection = col
    copy.location = (x, .0, .0)
    copy.empty_display_size = .069
    scene.collection.objects.link(copy)


def build(dest):
    first = studio.setup(28, False)
    stages = [first] + [first.copy() for _ in range(5)]
    floor = sweep()
    for index, (district, scene) in enumerate(zip(DISTRICTS, stages)):
        scene.name = f'D{index + 1} · {district}'
        scene.collection.objects.link(floor)
        for n, person in enumerate(PEOPLE[index * 4:index * 4 + 4]):
            link_person(scene, person, (n - 1.5) * .996)
        studio.rig_lights(scene)
        scene.camera.location = (0., -5.974, 1.57)
        studio.aim(scene.camera, (0., 0., .99))
        scene.camera.data.lens = 49.
        scene.render.resolution_x, scene.render.resolution_y = 2560, 1440
        scene.render.filepath = f'//../../../Saved/ShuangjinNPC/D{index + 1}_'
        for lamp in [o for o in scene.objects if o.type == 'LIGHT']:
            if lamp.name.startswith('Window'):
                lamp.data.size = 3.9
                lamp.data.energy = 527.
            if lamp.name.startswith('Bounce'):
                lamp.location = (0., -2.84, 1.055)
                lamp.data.energy = 71.
                studio.aim(lamp, (0., 0., 1.38))
    bpy.context.window.scene = first
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view = area.spaces.active
                view.overlay.show_overlays = False
                view.shading.type = 'MATERIAL'
                r = view.region_3d
                r.view_distance = 5.94
                r.view_location = (0., 0., .99)
                r.view_rotation = Vector((0., 1., -.1)).to_track_quat('-Z', 'Y')
                r.view_perspective = 'CAMERA'
                r.view_camera_zoom = 13.
    for lib in bpy.data.libraries:
        lib.filepath = '//rig/' + Path(lib.filepath).name
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True, relative_remap=False)


def validate(dest, render):
    bpy.ops.wm.open_mainfile(filepath=str(dest), load_ui=False, use_scripts=False)
    if len(bpy.data.scenes) != 6 or len(bpy.data.libraries) != 24:
        raise RuntimeError('Incomplete district set')
    for i, scene in enumerate(sorted(bpy.data.scenes, key=lambda sc: sc.name)):
        instances = [o for o in scene.objects if o.instance_type == 'COLLECTION']
        if len(instances) != 4 or not scene.camera:
            raise ValueError('Incomplete scene ' + scene.name)
        names = set()
        for obj in instances:
            col = obj.instance_collection
            names.add(col.name)
            location = col.library.filepath.replace('\\', '/')
            if col.is_missing or location != f'//rig/{col.name}.blend':
                raise ValueError(f'Missing relative library {col.name} at {location!r}')
            arm, = [part for part in col.all_objects if part.type == 'ARMATURE']
            if len(arm.data.bones) != 89 or not any(p.name.endswith('_Body') for p in arm.children):
                raise ValueError('Invalid instance ' + col.name)
        if names != {p.stem for p in PEOPLE[4*i:4*i+4]}:
            raise ValueError('District assignment mismatch')
        if render:
            bpy.context.window.scene = scene
            scene.cycles.samples = 24
            scene.render.resolution_percentage = 80
            scene.render.filepath = str(studio.REVIEW / f'district_{i+1}.png')
            bpy.ops.render.render(scene=scene.name, write_still=True)
        print('PASS', scene.name, len(instances), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--render', action='store_true')
    ap.add_argument('--check-only', action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    dest = studio.ART / 'Shuangjin.blend'
    if not args.check_only:
        build(dest)
    validate(dest, args.render)


if __name__ == '__main__':
    main()
