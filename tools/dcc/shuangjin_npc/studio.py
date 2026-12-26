"""Blender 5.2 mesh/material bridge and neutral inspection studio."""
from array import array
from math import cos, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

from geometry import add, cross, sub


ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin'
STAGE = ROOT / 'Staging' / 'Characters' / 'Shuangjin'
REVIEW = ROOT / 'Saved' / 'ShuangjinNPC'

# One palette per resident. The material library is shared by the whole cast.
MATERIALS = {
    'Ramie': ('cloth hemp cord paper', .17),
    'Damask': ('silk', .152),
    'Timber': ('wood bamboo straw', .192),
    'Hide': ('leather jade ceramic lacquer stone leaf food horn', .111),
    'Bronze': ('brass silver iron', .144),
}
FAMILY = {t: (name, scale) for name, (items, scale) in MATERIALS.items() for t in items.split()}


def material(name):
    label = 'M_SJ_' + name
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    tree = mat.node_tree
    bsdf = tree.nodes.get('Principled BSDF')
    bsdf.location = (340, 160)
    tree.nodes.get('Material Output').location = (720, 160)

    def add_node(kind, x, y):
        node = tree.nodes.new('ShaderNode' + kind)
        node.location = (x, y)
        return node

    def get_texture(suffix, y):
        path = STAGE / 'Textures' / f'T_SJ_{name}_{suffix}.png'
        node = add_node('TexImage', -570, y)
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if suffix != 'D':
            node.image.colorspace_settings.name = 'Non-Color'
        return node.outputs['Color']

    connect = tree.links.new
    diffuse = get_texture('D', 430)
    colour = add_node('VertexColor', -530, 90)
    colour.layer_name = 'Dye'
    blend = add_node('MixRGB', -140, 430)
    blend.blend_type = 'MULTIPLY'
    blend.inputs[0].default_value = 1.
    connect(diffuse, blend.inputs[1])
    connect(colour.outputs['Color'], blend.inputs[2])
    connect(blend.outputs[0], bsdf.inputs['Base Color'])
    split = add_node('SeparateColor', -165, -40)
    connect(get_texture('ORM', -134), split.inputs[0])
    connect(split.outputs[1], bsdf.inputs['Roughness'])
    connect(split.outputs[2], bsdf.inputs['Metallic'])
    normal = add_node('NormalMap', -80, -364)
    connect(get_texture('N', -486), normal.inputs['Color'])
    connect(normal.outputs[0], bsdf.inputs['Normal'])
    if name in ('Ramie', 'Damask'):
        bsdf.inputs['Sheen Weight'].default_value = .13 if name == 'Damask' else .06
    return mat


def linear(colour):
    def channel(s):
        c = int(s, 16) / 255
        return ((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92
    return tuple(channel(colour[j:j + 2]) for j in (0, 2, 4))


def face_uvs(part, face, scale):
    # Preserve loops along tubes and panels. Project their planar endcaps, and
    # freeform hardware without pattern coordinates, onto the dominant plane.
    if part.uvs and len(face) <= 4:
        uv = [part.uvs[i] for i in face]
        if any(part.repeat):
            pu, pv = part.repeat
            if pu and max(p[0] for p in uv) - min(p[0] for p in uv) > .5 * pu:
                uv = [(u + pu if u < .5 * pu else u, v) for u, v in uv]
            if pv and max(p[1] for p in uv) - min(p[1] for p in uv) > .5 * pv:
                uv = [(u, v + pv if v < .5 * pv else v) for u, v in uv]
        area = sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(uv, uv[1:] + uv[:1]))
        if abs(area) > 1e-15:
            return [(u / scale, v / scale) for u, v in uv]
    pts = [part.verts[i] for i in face]
    n = cross(sub(pts[1], pts[0]), sub(pts[-1], pts[0]))
    a = max(range(3), key=lambda i: abs(n[i]))
    i, j = (a + 1) % 3, (a + 2) % 3
    if n[a] < 0:
        i, j = j, i
    return [(pt[i] / scale, pt[j] / scale) for pt in pts]


def mesh_object(name, parts, person, collection):
    verts, faces, slots = [], [], []
    indices, smooth = array('i'), array('b')
    colours, uv = array('f'), array('f')
    palette = person.palette
    for part in parts:
        m, hex_value = palette.get(part.mat, part.mat).split(':')
        slot, scale = FAMILY[m]
        if slot not in slots:
            slots.append(slot)
        idx = slots.index(slot)
        start = len(verts)
        verts.extend(part.verts)
        base = linear(hex_value)
        for face in part.faces:
            faces.append(tuple(i + start for i in face))
            smooth.append(part.smooth and len(face) <= 4)
            indices.append(idx)
            for u, v in face_uvs(part, face, scale):
                uv.extend((u, v))
        for i in range(len(part.verts)):
            tint = part.tint[i] if part.tint is not None else (1., 1., 1.)
            colours.extend((min(c * t, 1.) for c, t in zip(base, tint)))
            colours.append(1.)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for slot in slots:
        mesh.materials.append(material(slot))
    mesh.polygons.foreach_set('material_index', indices)
    mesh.polygons.foreach_set('use_smooth', smooth)
    mesh.uv_layers.new(name='UVMap').uv.foreach_set('vector', uv)
    dye = mesh.color_attributes.new('Dye', 'FLOAT_COLOR', 'POINT')
    dye.data.foreach_set('color', colours)
    mesh.color_attributes.active_color = dye
    if mesh.validate(verbose=True, clean_customdata=False):
        raise ValueError('Unexpected topology correction for ' + name)
    mesh.update()
    # The glTF tangent generator requires triangles or quads. Resolve planar
    # n-gon lids once here, so all formats receive the same diagonals.
    if any(len(p.vertices) > 4 for p in mesh.polygons):
        import bmesh
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.triangulate(bm, faces=[poly for poly in bm.faces if len(poly.verts) > 4])
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def setup(samples=20, transparent=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL'):
        try:
            prefs.compute_device_type = kind
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        if any(device.type == kind for device in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == kind
            scene.cycles.device = 'GPU'
            break
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Overcast')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (.34, .41, .51, 1)
    bg.inputs[1].default_value = .32
    return scene


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def rig_lights(scene, origin=(0, 0, 1.22)):
    def area(name, xyz, size, energy, colour, y_scale=1):
        data = bpy.data.lights.new(name, 'AREA')
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = add(xyz, origin)
        data.shape, data.size, data.size_y = 'RECTANGLE', size, size * y_scale
        data.energy = energy
        data.color = colour
        aim(obj, origin)
    area('Window', (-2.97, -2.76, 2.55), 2.7, 465, (1., .89, .75), 1.34)
    area('Sky', (2.2, -2.5, 1.14), 2.72, 121, (.69, .83, 1.), 1.4)
    area('High side light', (1.58, 2.34, 2.33), 2.25, 513, (1., .846, .63), .61)
    area('Bounce', (-.1, -2.4, -1.52), 2.7, 32, (.91, .72, .58))
    camera = bpy.data.objects.new('Inspection', bpy.data.cameras.new('Inspection'))
    scene.collection.objects.link(camera)
    camera.data.clip_start = .018
    camera.data.clip_end = 200.
    scene.camera = camera


def photo(scene, filename, target, distance, azimuth, elevation, width, height, span):
    camera = scene.camera
    a, e = radians(azimuth), radians(elevation)
    camera.location = add(target, (distance * sin(a) * cos(e), -distance * cos(a) * cos(e),
                                   distance * sin(e)))
    aim(camera, target)
    camera.data.lens = distance * camera.data.sensor_width / span
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = str(filename)
    bpy.ops.render.render(write_still=True)


def resident_material(person, facial=False):
    """One body atlas and a higher-density chart for the face."""
    key = person.key + ('_Face' if facial else '')
    mat = bpy.data.materials.new('M_SJ_' + key)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get('Principled BSDF')
    shader.location = (350, 170)
    tree.nodes.get('Material Output').location = (730, 170)
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    def image(tag, y):
        file = STAGE / 'Textures' / person.key / f'T_SJ_{key}_{tag}.png'
        tex = node('TexImage', -640, y)
        tex.image = bpy.data.images.load(str(file), check_existing=True)
        if tag != 'D':
            tex.image.colorspace_settings.name = 'Non-Color'
        if tag == 'MSK':
            tex.image.alpha_mode = 'CHANNEL_PACKED'
        tex.label = tag
        return tex.outputs[0]

    link(image('D', 470), shader.inputs['Base Color'])
    packing = node('SeparateColor', -240, 80)
    link(image('ORM', 100), packing.inputs[0])
    link(packing.outputs[1], shader.inputs['Roughness'])
    link(packing.outputs[2], shader.inputs['Metallic'])
    normal = node('NormalMap', -137, -243)
    link(image('N', -253), normal.inputs['Color'])
    link(normal.outputs[0], shader.inputs['Normal'])
    mask = node('SeparateColor', -240, -639)
    link(image('MSK', -621), mask.inputs[0])
    mask.label = 'Skin / eye / hair'
    sub = node('Math', 15, -688)
    sub.operation = 'MULTIPLY'
    sub.inputs[1].default_value = .156
    shader.inputs['Subsurface Scale'].default_value = .00142
    shader.inputs['Subsurface Radius'].default_value = (1., .39, .23)
    link(mask.outputs[0], sub.inputs[0])
    link(sub.outputs[0], shader.inputs['Subsurface Weight'])
    glaze = node('Math', 15, -906)
    glaze.operation = 'MULTIPLY'
    glaze.inputs[1].default_value = .038 if facial else .13
    link(mask.outputs[1], glaze.inputs[0])
    link(glaze.outputs[0], shader.inputs['Coat Weight'])
    shader.inputs['Coat Roughness'].default_value = .124 if facial else .232
    shader.inputs['Specular IOR Level'].default_value = .303
    if facial:
        # Preserve a dark iris under broad sky reflections. The alpha channel
        # of the mask carries the equivalent scale in the portable GLB.
        wet = node('Math', 16, -448)
        wet.operation = 'MULTIPLY_ADD'
        wet.inputs[1].default_value = -.358
        wet.inputs[2].default_value = .303
        wet.use_clamp = True
        link(mask.outputs[1], wet.inputs[0])
        link(wet.outputs[0], shader.inputs['Specular IOR Level'])
    return mat
