"""Local Blender sources, packed rigged glTF and Unreal centimetre FBX exports."""
import json
from pathlib import Path
import struct

import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

import studio


def read_binary(path):
    data = path.read_bytes()
    magic, version, length, size, chunk = struct.unpack_from('<4sIII4s', data, 0)
    if (magic, version, length, chunk) != (b'glTF', 2, len(data), b'JSON'):
        raise ValueError(f'Invalid GLB header in {path}')
    doc = json.loads(data[20:20 + size])
    n, label = struct.unpack_from('<I4s', data, 20 + size)
    if label != b'BIN\0' or size + n + 28 != length:
        raise ValueError('Missing glTF binary buffer')
    return doc, bytearray(data[28 + size:])


def write_binary(path, doc, buf):
    buf.extend(b'\0' * (-len(buf) % 4))
    doc['buffers'][0]['byteLength'] = len(buf)
    js = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode('utf8')
    js += b' ' * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as f:
        f.write(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(js) + len(buf), len(js), b'JSON'))
        f.write(js)
        f.write(struct.pack('<I4s', len(buf), b'BIN\0'))
        f.write(buf)


def gltf_local(node):
    if 'matrix' in node:
        return Matrix(np.asarray(node['matrix']).reshape(4, 4).T)
    x, y, z, w = node.get('rotation', (0., 0., 0., 1.))
    return Matrix.LocRotScale(Vector(node.get('translation', (0., 0., 0.))),
                               Quaternion((w, x, y, z)), Vector(node.get('scale', (1., 1., 1.))))


def pose_nodes(doc, arm):
    """Show the fitted pose on open, retaining all original inverse bind matrices."""
    nodes = doc['nodes']
    parent = {kid: n for n, node in enumerate(nodes) for kid in node.get('children', [])}
    old, new = {}, {}
    def initial(index):
        if index not in old:
            p = parent.get(index)
            root = initial(p) if p is not None else Matrix.Identity(4)
            old[index] = root @ gltf_local(nodes[index])
        return old[index]

    convert = Matrix(((1., 0., 0., 0.), (0., 0., 1., 0.), (0., -1., 0., 0.), (0., 0., 0., 1.)))
    matched = set()
    for i, node in enumerate(nodes):
        basis = initial(i)
        key = node.get('name', '')
        if key in arm.data.bones:
            matched.add(key)
            delta = arm.pose.bones[key].matrix @ arm.data.bones[key].matrix_local.inverted()
            new[i] = convert @ delta @ convert.inverted() @ basis
        else:
            new[i] = basis.copy()
    if matched != set(arm.data.bones.keys()):
        raise ValueError('Missing glTF joint nodes')
    for i, node in enumerate(nodes):
        if node.get('name') not in matched:
            continue
        local = new[parent[i]].inverted() @ new[i] if i in parent else new[i]
        loc, rot, scale = local.decompose()
        if max(abs(t - 1.) for t in scale) > 1e-4:
            raise ValueError('Unexpected bone scale in glTF')
        node.pop('matrix', None)
        node.pop('scale', None)
        node['translation'] = list(loc)
        node['rotation'] = [rot.x, rot.y, rot.z, rot.w]


def tangent_frame(doc, data):
    """Keep the final tangent unit length and perpendicular to the exported normal."""
    def stream(index, width):
        accessor = doc['accessors'][index]
        view = doc['bufferViews'][accessor['bufferView']]
        if accessor['componentType'] != 5126:
            raise ValueError('Unexpected tangent basis storage')
        return np.ndarray((accessor['count'], width), '<f4', data,
                          offset=view.get('byteOffset', 0) + accessor.get('byteOffset', 0),
                          strides=(view.get('byteStride', width * 4), 4))
    handled = set()
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            attrs = prim['attributes']
            if attrs['TANGENT'] in handled:
                continue
            handled.add(attrs['TANGENT'])
            n = stream(attrs['NORMAL'], 3).astype('d')
            tangents = stream(attrs['TANGENT'], 4)
            t = tangents[:, :3].astype('d')
            t -= (n * t).sum(axis=1, keepdims=True) * n
            degenerate = np.linalg.norm(t, axis=1) < .0001
            if degenerate.any():
                normals = n[degenerate]
                axis = np.eye(3)[np.argmin(abs(normals), axis=1)]
                t[degenerate] = np.cross(normals, axis)
            tangents[:, :3] = t / np.linalg.norm(t, axis=1, keepdims=True)


def pack_materials(doc, buf, person):
    """Map the shared dye attributes and ORM packing explicitly to glTF 2.0."""
    folder = studio.STAGE / 'Textures'
    skin = {person.key, person.key + '_Face'}
    doc['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}]
    doc['textures'] = []
    doc['images'] = []
    doc.pop('extensionsUsed', None)
    doc.pop('extensionsRequired', None)
    doc.pop('extensions', None)

    def include(path):
        content = path.read_bytes()
        buf.extend(b'\0' * (-len(buf) % 4))
        view = len(doc['bufferViews'])
        doc['bufferViews'].append({'buffer': 0, 'byteLength': len(content), 'byteOffset': len(buf)})
        buf.extend(content)
        image = len(doc['images'])
        doc['images'].append({'bufferView': view, 'mimeType': 'image/png', 'name': path.stem})
        doc['textures'].append({'sampler': 0, 'source': image})
        return {'index': image}

    for mat in doc['materials']:
        name = mat['name']
        family = name.removeprefix('M_SJ_')
        folder0 = folder / person.key if family in skin else folder
        mat.clear()
        mat['name'] = name
        pbr = mat['pbrMetallicRoughness'] = {}
        if family == 'Fibres':
            mat.update({'doubleSided': True, 'alphaMode': 'MASK', 'alphaCutoff': .32})
            pbr.update({'roughnessFactor': .46, 'metallicFactor': 0.,
                        'baseColorTexture': include(folder / 'T_SJ_Fibres_DA.png')})
            continue
        diffuse, normal, orm = [include(folder0 / f'T_SJ_{family}_{tag}.png')
                                for tag in ('D', 'N', 'ORM')]
        pbr.update({'baseColorTexture': diffuse, 'metallicRoughnessTexture': orm})
        mat['normalTexture'] = normal
        mat['occlusionTexture'] = {**orm, 'strength': .68}
        mat['doubleSided'] = family not in skin
        if family == person.key + '_Face':
            doc['extensionsUsed'] = ['KHR_materials_specular']
            spec = include(folder0 / f'T_SJ_{family}_MSK.png')
            mat['extensions'] = {'KHR_materials_specular': {
                'specularFactor': .606, 'specularTexture': spec}}
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            family = doc['materials'][prim['material']]['name'].removeprefix('M_SJ_')
            need = {'POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0'}
            if family not in skin:
                need.add('COLOR_0')
            if not need <= prim['attributes'].keys():
                raise ValueError(f'Missing attributes for {family} {need - prim["attributes"].keys()}')


def choose(arm):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = arm
    for obj in [arm, *arm.children]:
        obj.select_set(True)


def glb(person, arm, folder='GLB', packer=pack_materials, extras=None):
    path = studio.STAGE / folder / (person.stem + '.glb')
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = studio.REVIEW / (person.stem + '_export.glb')
    choose(arm)
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=str(tmp), export_format='GLB', use_selection=True, export_image_format='NONE',
        export_skins=True, export_animations=False, export_yup=True, export_apply=False,
        export_tangents=True, export_normals=True, export_texcoords=True, export_vertex_color='ACTIVE',
        export_all_vertex_colors=False, export_rest_position_armature=True, export_leaf_bone=False,
        export_armature_object_remove=True, export_influence_nb=4, export_all_influences=False)
    if result != {'FINISHED'}:
        raise RuntimeError('glTF export failed')
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    doc, buf = read_binary(tmp)
    pose_nodes(doc, arm)
    tangent_frame(doc, buf)
    packer(doc, buf, person)
    doc['asset']['extras'] = extras or {'resident': person.role, 'district': f'D{person.district}',
                              'metres': person.height, 'source': 'Tripo Studio MCP and local Blender finishing'}
    write_binary(path, doc, buf)
    print('GLB', person.stem, len(doc['images']), 'images', len(doc['skins']), 'skins')


def blend(person, arm, folder='rig'):
    """Use relative file references plus a complete packed copy for offline editing."""
    folder = studio.ART / folder
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / (person.stem + '.blend')
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.object.select_all(action='DESELECT')
    for image in bpy.data.images:
        if image.source == 'FILE' and image.users and not image.packed_file:
            image.pack()
        if image.filepath and image.source == 'FILE':
            image.filepath_raw = bpy.path.relpath(bpy.path.abspath(image.filepath), start=str(folder))
    bpy.context.preferences.filepaths.save_version = 0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view = area.spaces.active
                view.shading.type = 'MATERIAL'
                view.overlay.show_overlays = False
                r = view.region_3d
                r.view_rotation = Vector((.28, 1., -.1)).to_track_quat('-Z', 'Y')
                r.view_location = (0., 0., person.height * .5)
                r.view_distance = person.height * 1.69
                r.view_perspective = 'PERSP'
    arm['district'] = f'D{person.district}' if isinstance(person.district, int) else person.district
    arm['occupation'] = person.role
    arm['height_m'] = person.height
    if bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True, relative_remap=False) != {'FINISHED'}:
        raise RuntimeError('Blend save failed')


def fbx(person, arm, folder='FBX'):
    """Write centimetres into both the skeleton and the skin, avoiding a scaled root."""
    path = studio.STAGE / folder / (person.stem + '.fbx')
    path.parent.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    choose(arm)
    arm.data.pose_position = 'REST'
    pieces = [arm, *arm.children]
    try:
        for obj in pieces:
            obj.data.transform(Matrix.Scale(100., 4))
        scene.unit_settings.scale_length = .01
        bpy.context.view_layer.update()
        result = bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={'ARMATURE', 'MESH'},
            apply_unit_scale=True, apply_scale_options='FBX_SCALE_NONE', axis_forward='-Z',
            axis_up='Y', use_space_transform=True, bake_space_transform=False,
            use_mesh_modifiers=True, use_triangles=True, mesh_smooth_type='FACE',
            colors_type='LINEAR', prioritize_active_color=True,
            add_leaf_bones=False, use_armature_deform_only=False, bake_anim=False,
            path_mode='RELATIVE', embed_textures=False)
        if result != {'FINISHED'}:
            raise RuntimeError('FBX export failed')
        from fbx_pose import refine
        refine(path, len(arm.children))
    finally:
        for obj in pieces:
            obj.data.transform(Matrix.Scale(.01, 4))
        scene.unit_settings.scale_length = 1.
        arm.data.pose_position = 'POSE'
        bpy.context.view_layer.update()


def deliver(person, arm):
    glb(person, arm)
    blend(person, arm)
    fbx(person, arm)
