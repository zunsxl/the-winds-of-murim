"""Local delivery of the original unarmed Peach Vale heroine with face refinements."""
from pathlib import Path
import json
from math import asin, degrees

import bpy
import numpy as np

import deliver
import studio


def materials(doc, buf, person):
    doc['samplers'] = [dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
    doc['textures'],doc['images'] = [],[]
    doc.pop('extensionsRequired',None)
    doc.pop('extensions',None)
    doc['extensionsUsed'] = ['KHR_materials_specular']

    def include(file):
        payload = file.read_bytes()
        buf.extend(bytes(-len(buf)%4))
        view = len(doc['bufferViews'])
        doc['bufferViews'].append(dict(buffer=0,byteLength=len(payload),byteOffset=len(buf)))
        buf.extend(payload)
        index = len(doc['images'])
        doc['images'].append(dict(bufferView=view,mimeType='image/png',name=file.stem))
        doc['textures'].append(dict(sampler=0,source=index))
        return dict(index=index)

    for material in doc['materials']:
        name = material['name']
        material.clear()
        material['name'] = name
        family = name.removeprefix('M_SJ_HuaYan_')
        if family in ('Body','Jewelry','HairCard'):
            stem = studio.STAGE / 'HuaYan' / 'Textures' / ('T_HuaYan_'+family)
        elif name=='M_SJ_Damask':
            stem = studio.STAGE / 'Textures/T_SJ_Damask'
        else:
            raise ValueError('Unexpected material '+name)

        def read(tag):
            return include(stem.with_name(stem.name+'_'+tag+'.png'))

        diffuse,normal,orm = (read(tag) for tag in ('D','N','ORM'))
        material['pbrMetallicRoughness'] = dict(baseColorTexture=diffuse,metallicRoughnessTexture=orm)
        material['normalTexture'] = normal
        material['occlusionTexture'] = dict(**orm,strength=.66)
        if family=='Body':
            normal['scale'] = .65
            material['extensions'] = {'KHR_materials_specular':dict(specularTexture=read('MSK'))}
        if family=='HairCard':
            material.update(doubleSided=True,alphaMode='MASK',alphaCutoff=.315)
    for mesh in doc['meshes']:
        for section in mesh['primitives']:
            required = {'POSITION','NORMAL','TANGENT','TEXCOORD_0','JOINTS_0','WEIGHTS_0'}
            if doc['materials'][section['material']]['name']=='M_SJ_Damask':
                required.add('COLOR_0')
            if not required<=section['attributes'].keys():
                raise ValueError('Missing skin or surface data')


def publish_local(person,arm):
    dest = studio.ART / 'HuaYan'
    dest.mkdir(exist_ok=True,parents=True)
    children = list(arm.children)
    geo = dict()
    for obj in children:
        mesh = obj.data
        mesh.calc_loop_triangles()
        counts = [len([g for g in v.groups if g.weight>0]) for v in mesh.vertices]
        error = max(abs(sum(g.weight for g in v.groups)-1.) for v in mesh.vertices)
        geo[obj.name] = dict(vertices=len(counts),triangles=len(mesh.loop_triangles),
                             weight_count=[min(counts),max(counts)],max_weight_error=round(error,8))
        if min(counts)<1 or max(counts)>4 or error>.0001:
            raise ValueError('Invalid weights '+obj.name)
    total = sum(k['triangles'] for k in geo.values())
    stats = dict(name=person.role,affiliation='Peach Vale',asset=person.stem,
                 triangles=total,height=1.680074,bones=len(arm.data.bones),
                 meshes=geo,source='CHAR_PeachVale_HuaYan/rig/SK_HuaYan.blend')
    extras = dict(character='Hua Yan',region='Peach Vale',metres=stats['height'],
                  source='Original Peach Vale rig and costume with local face refinements')
    deliver.glb(person,arm,folder='HuaYan',packer=materials,extras=extras)
    deliver.blend(person,arm,folder='HuaYan')
    deliver.fbx(person,arm,folder='HuaYan')
    (dest/'summary.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf8')
    print('HUA_YAN',json.dumps(stats),flush=True)


def render_views(scene,reference=False):
    """Use the same camera, floor, exposure and lights as for the rest of the cast."""
    folder = studio.REVIEW / 'review/25'
    folder.mkdir(exist_ok=True,parents=True)
    n = 1440
    scene.cycles.samples = 88
    scene.cycles.adaptive_threshold = .014
    scene.cycles.adaptive_min_samples = 18
    scene.render.filter_size = 1.02
    scene.view_settings.exposure = -.37
    name = 'original.png' if reference else 'portrait.png'
    studio.photo(scene,folder/name,(0.,-.044,1.501),2.,-12.,1.58,n,n,.406)
    if reference:
        return
    from review import detail
    from huayan_build import PERSON
    detail(scene, PERSON, folder/'detail.png')
    bpy.ops.mesh.primitive_plane_add(size=26.,location=(0.,0.,-.0001))
    floor = bpy.context.object
    floor.is_shadow_catcher = True
    floor.name = 'Turntable floor'
    scene.render.use_persistent_data = True
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.samples = 20
    scene.cycles.adaptive_threshold = .041
    scene.cycles.adaptive_min_samples = 6
    scene.render.filter_size = 1.38
    scene.view_settings.exposure = -.1
    for angle in range(0,360,30):
        studio.photo(scene,folder/f'{angle:03d}.png',(0.,0.,1.007),6.,angle,
                     degrees(asin((1.57-1.007)/6.)),n*2//3,n,2.222)
