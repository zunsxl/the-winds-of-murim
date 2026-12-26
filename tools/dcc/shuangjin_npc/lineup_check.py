"""Read-only Blender 5.2 check of the saved Shuangjin district scenes."""
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
from roster import DISTRICTS, PEOPLE

ART = HERE.parents[2] / 'ArtSource/Characters/Shuangjin'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def resident(obj, person):
    stem = person.stem
    col = obj.instance_collection
    require(col and col.library and col.name == stem and not col.hide_render
            and not obj.hide_render, f'Bad collection instance for {stem}')
    path = col.library.filepath.replace('\\', '/')
    require(path == f'//rig/{stem}.blend' and Path(bpy.path.abspath(path)).is_file(),
            f'Broken library for {stem} at {path}')
    rigs = [o for o in col.all_objects if o.type == 'ARMATURE']
    require(len(rigs) == 1 and len(rigs[0].data.bones) == 89, f'Invalid rig for {stem}')
    arm = rigs[0]
    require(arm.get('district') == f'D{person.district}' and arm.get('occupation') == person.role,
            f'Roster mismatch for {stem}')
    body = col.all_objects.get(stem + '_Body')
    require(body and body.type == 'MESH' and body.parent == arm and len(body.data.polygons)
            and any(m.type == 'ARMATURE' and m.object == arm for m in body.modifiers),
            f'Missing or unbound body for {stem}')


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ART / 'Shuangjin.blend'), load_ui=False, use_scripts=False)
    missing = [item.name_full for item in bpy.data.user_map() if item.is_missing]
    require(not missing, f'Unresolved linked data {missing}')
    require(len(bpy.data.scenes) == len(DISTRICTS) == 6 and len(bpy.data.libraries) == 24,
            'Expected six scenes and 24 libraries')
    seen = set()
    for i, district in enumerate(DISTRICTS, 1):
        name = f'D{i} \u00b7 {district}'
        scene = bpy.data.scenes.get(name)
        require(scene and scene.camera, f'Missing scene or camera for {name}')
        people = [p for p in PEOPLE if p.district == i]
        copies = [o for o in scene.objects if o.instance_type == 'COLLECTION']
        require(len(copies) == len(people) == 4, f'Wrong instance count in {name}')
        for person in people:
            label = f'{person.i:02d} \u00b7 {person.role}'
            obj = scene.objects.get(label)
            require(obj in copies and person.stem not in seen, f'Bad assignment for {label} in {name}')
            resident(obj, person)
            seen.add(person.stem)
        print('PASS', name, ', '.join(p.key for p in people), flush=True)
    require(len(seen) == len(PEOPLE) == 24, 'Incomplete roster')
    for mat in bpy.data.materials:
        if mat.node_tree:
            for node in mat.node_tree.nodes:
                if node.type == 'TEX_IMAGE':
                    require(node.image, f'Missing image on {mat.name_full}')
    images = [im for im in bpy.data.images if im.users and im.source == 'FILE']
    require(images, 'No linked textures')
    for im in images:
        path = bpy.path.abspath(im.filepath, library=im.library)
        require(im.packed_file or Path(path).is_file(), f'Missing texture {im.name_full} at {path}')
    print(f'PASS Shuangjin, 6 districts, {len(seen)} residents, {len(images)} resolved images')


if __name__ == '__main__':
    main()
