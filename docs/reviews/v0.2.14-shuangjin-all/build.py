"""Run with project Python, then Blender -b -t 2 --python build.py to render the review plates."""
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CACHE = ROOT/'Saved/Previews/ARCH-021'
sys.path[:0] = [str(ROOT/'tools/dcc'), str(ROOT/'tools/art')]
import shuangjin_common as sj

HEROES = ('BlackMarketDen', 'PortGuildhall', 'MartialHall', 'MarketArcade_11')
BASE = HERE.with_name(HERE.name+'-proposal')/'images/baseline'


def prepare():
    CACHE.mkdir(parents=True,exist_ok=True)
    (HERE/'images').mkdir(exist_ok=True)
    from PIL import Image
    with Image.open(ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as image:
        np.save(CACHE/'ground.npy',(np.asarray(image,'f')-32768)/128)
    from lint_art import inspect_fbx_extended
    from regions.shuangjin import iter_districts
    layout = sj.load_layout()
    data = dict(cameras={}, lots=[], links=[])
    for district, module in iter_districts():
        cameras = module.collect_cycles_cameras()
        for path in sorted(BASE.glob(district.upper()+'_*.jpg')):
            shutil.copyfile(path, HERE/'images'/path.name)
            data['cameras'][path.stem] = cameras[path.stem]
    assert len(data['cameras']) == 12
    for lot in layout['Lots']:
        if lot['kind'] == 'OpenAir':
            continue
        d = layout['DistrictById'][lot['id']]
        new = lot['kind'] == 'Modular' and int(lot['id'][-3:]) > (53,97,36,52,110,19)[d-1]
        data['lots'].append([lot['id'], d, *lot['centerCm'][:2], lot['yawDeg'],
                             *lot['footprintCm'][0], new])
    for link in layout['Links']:
        if link['kind'] != 'air':
            data['links'].append([link['kind'], [p[:2] for p in link['pointsCm']]])
    (HERE/'city.js').write_text('const city='+json.dumps(data,separators=(',',':'))+';\n', encoding='utf8', newline='\n')
    for key,row in sj.load_catalog().items():
        path = ROOT/row['mesh']
        if path.is_symlink():
            raise ValueError(key)
        mesh = inspect_fbx_extended(path)
        np.savez(CACHE/(key+'.npz'), vertices=np.asarray(mesh.render_verts_m,'f'),
                 faces=np.asarray(mesh.render_polys,'i'), slots=np.asarray(mesh.poly_material_indices,'i'))
    print('Prepared',len(data['lots']),'lots and',len(data['cameras']),'cameras')


def render():
    import bpy
    from mathutils import Vector
    from regions.shuangjin import iter_districts

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use = device.type == 'OPTIX'
    if any(d.use for d in prefs.devices):
        scene.cycles.device = 'GPU'
    scene.cycles.samples = 6
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 91
    scene.world = bpy.data.worlds.new('Sky')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get('Background')
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    def place(name, data, xyz=(0,0,0)):
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = xyz
        return obj

    camera = place('Review', bpy.data.cameras.new('Lens'))
    scene.camera = camera
    camera.data.clip_end = 1500
    sun = place('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.angle = .14
    catalog = sj.load_catalog()
    palette = {'Roof': '495566', 'Plaster':'e2d6bc', 'Lattice':'643728', 'Stone':'aea798',
               'Masonry':'948e81', 'Flagstone':'b9af9f', 'Contact':'948477', 'Cloth':'ac5940',
               'Emissive':'ffab52', 'Lantern':'af3624', 'Ceramic':'749792', 'Bamboo':'6c7856',
               'Canvas':'dbc299', 'Bronze':'a88652', 'Water':'537d80', 'Textiles':'86695e'}
    materials, meshes = {}, {}

    def material(slot):
        if slot not in materials:
            color = next((v for k,v in palette.items() if k in slot),'936345')
            rgb = tuple((i/255)**2.2 for i in bytes.fromhex(color))
            mat = materials[slot] = bpy.data.materials.new(slot)
            mat.diffuse_color = (*rgb,1)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get('Principled BSDF')
            bsdf.inputs['Base Color'].default_value = (*rgb,1)
            bsdf.inputs['Roughness'].default_value = .72
            if 'Emissive' in slot:
                bsdf.inputs['Emission Color'].default_value = (*rgb,1)
        return materials[slot]

    def instance(key, xyz=(0,0,0), yaw=0):
        if key not in meshes:
            mesh = meshes[key] = bpy.data.meshes.new(key)
            with np.load(CACHE/(key+'.npz')) as buf:
                mesh.from_pydata(buf['vertices'].tolist(), [], buf['faces'].tolist())
                for slot in catalog[key]['slots']:
                    mesh.materials.append(material(slot))
                if buf['slots'].size:
                    mesh.polygons.foreach_set('material_index',buf['slots'])
                mesh.update()
        obj = place(key, meshes[key], xyz)
        obj.rotation_euler.z = math.radians(yaw)
        return obj

    def shot(name, eye, aim, lens, phase=0):
        camera.location = eye
        camera.rotation_euler = (Vector(aim)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = lens
        sky.inputs[0].default_value = ((.61,.76,.94,1),(.58,.39,.39,1),(.12,.21,.42,1))[phase]
        sky.inputs[1].default_value = (.85,.62,.32)[phase]
        sun.rotation_euler = (.45, (.65,1.26,.66)[phase], -.48)
        sun.data.energy = (3.1, 4, .43)[phase]
        sun.data.color = ((1,.88,.71),(1,.53,.23),(.42,.58,1))[phase]
        for slot, mat in materials.items():
            if 'Emissive' in slot:
                mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = (0,3,8)[phase]
        scene.render.filepath = str(HERE/'images'/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)

    scene.render.resolution_x = scene.render.resolution_y = 1024
    bpy.ops.mesh.primitive_plane_add(size=1200)
    plane = bpy.context.object
    plane.data.materials.append(material('Stone'))
    for hero in HEROES:
        keys = ['SM_Conn_'+hero] if hero == HEROES[-1] else ['SM_Landmark_'+hero+k for k in ('_Ext','_Int')]
        objects = [instance(key) for key in keys]
        w,d,h = [n/100 for n in catalog[keys[0]]['spanCm']]
        radius = math.hypot(w,d)*1.53
        for i in range(12):
            angle = 2*math.pi*i/12
            shot(hero+f'-{i}', (radius*math.sin(angle),-radius*math.cos(angle),h*.45+radius*.31),
                 (0,0,h*.43), 44)
        for obj in objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(plane,do_unlink=True)


    scene.render.resolution_x, scene.render.resolution_y = 1280,720
    height = np.load(CACHE/'ground.npy')
    coords = range(-320,321,2)
    verts = [(x,y,height[504+y,504+x]) for y in coords for x in coords]
    n = len(coords)
    faces = [(i,i+1,i+n+1,i+n) for i in range(n*(n-1)) if i%n != n-1]
    ground = bpy.data.meshes.new('Banks')
    ground.from_pydata(verts,[],faces)
    ground.materials.append(material('Stone'))
    place('Banks',ground)
    bpy.ops.mesh.primitive_plane_add(size=1300)
    bpy.context.object.data.materials.append(material('Water'))
    rows = [row for d in range(1,7) for row in sj.read_table(ROOT/f'Staging/City/Placement_D{d}.json')]
    for district,module in iter_districts():
        cameras = module.collect_cycles_cameras()
        for path in sorted(BASE.glob(district.upper()+'_*.jpg')):
            name = path.stem
            view = cameras[name]
            eye,aim = (Vector(view[k])*.01 for k in ('locationCm','targetCm'))
            forward = (aim-eye).normalized()
            objects = []
            for r in rows:
                pos = Vector(r['locationCm'])*.01
                key = r['variant']
                span = max(catalog[key]['spanCm'])*.01
                delta = pos-eye
                if span < 80 and (delta.length > min(285,65+span*25)
                                  or delta.dot(forward)+span < delta.length*.62):
                    continue
                if r['shelteredInterior'] and delta.length > 55:
                    continue
                objects.append(instance(key,pos,r['yawDeg']))
            for phase in range(3):
                shot(name+f'-{phase}',eye,aim,view['lensMm'],phase)
            for obj in objects:
                bpy.data.objects.remove(obj,do_unlink=True)


if __name__ == '__main__':
    if 'bpy' in sys.modules:
        render()
    else:
        prepare()
