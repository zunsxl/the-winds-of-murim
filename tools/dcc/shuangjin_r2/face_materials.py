"""Blender surfaces for the eyes, lashes and mouth, and the working maps on the body.

They serve our own review renders. Unreal binds its materials by slot name.
"""
import bpy

import core


def image(path, data=False):
    im = bpy.data.images.load(str(path), check_existing=True)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _new(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    return mat, tree, tree.nodes['Principled BSDF'], tree.nodes['Material Output']


def _texture(tree, name, y=300, data=False):
    node = tree.nodes.new('ShaderNodeTexImage')
    node.location = (-700, y)
    node.image = image(core.MAPS / f'T_SJ2_{name}.png', data)
    return node


def _dyed(tree, colour):
    dye = tree.nodes.new('ShaderNodeVertexColor')
    dye.layer_name = 'Dye'
    dye.location = (-700, 0)
    mix = tree.nodes.new('ShaderNodeMix')
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.location = (-350, 200)
    mix.inputs['Factor'].default_value = 1.
    tree.links.new(colour, mix.inputs[6])
    tree.links.new(dye.outputs[0], mix.inputs[7])
    return mix.outputs[2]


def eye():
    mat, tree, shader, _ = _new('M_SJ2_Eye')
    tree.links.new(_dyed(tree, _texture(tree, 'Eye_D').outputs[0]), shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value = .42
    shader.inputs['Specular IOR Level'].default_value = .12
    shader.inputs['Subsurface Weight'].default_value = .10
    shader.inputs['Subsurface Radius'].default_value = (1., .4, .25)
    shader.inputs['Subsurface Scale'].default_value = .0009
    return mat


def wet():
    """A clear front surface. Dye alpha is the shade under the lids and Dye RGB what light it lets by."""
    mat, tree, shader, out = _new('M_SJ2_EyeWet')
    tree.nodes.remove(shader)
    dye = tree.nodes.new('ShaderNodeVertexColor')
    dye.layer_name = 'Dye'
    tint = tree.nodes.new('ShaderNodeMix')
    tint.data_type = 'RGBA'
    tint.inputs[6].default_value = (1., 1., 1., 1.)
    clear = tree.nodes.new('ShaderNodeBsdfTransparent')
    gloss = tree.nodes.new('ShaderNodeBsdfGlossy')
    gloss.inputs['Roughness'].default_value = .07
    edge = tree.nodes.new('ShaderNodeFresnel')
    edge.inputs['IOR'].default_value = 1.376
    # Lids and lashes block reflections too.
    block = tree.nodes.new('ShaderNodeMath')
    block.operation, block.inputs[1].default_value, block.inputs[2].default_value = 'MULTIPLY_ADD', -.6, 1.
    part = tree.nodes.new('ShaderNodeMath')
    part.operation = 'MULTIPLY'
    # Cheeks, clothes and ground hide what a level or falling reflection would show. The rising part is raised
    # because the lamps of the review studio are far larger and dimmer than a sun or a lantern.
    way = tree.nodes.new('ShaderNodeTexCoord')
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    rise = tree.nodes.new('ShaderNodeMapRange')
    rise.interpolation_type = 'SMOOTHSTEP'
    for name, value in (('From Min', .16), ('From Max', .46), ('To Min', .07), ('To Max', 3.2)):
        rise.inputs[name].default_value = value
    lift = tree.nodes.new('ShaderNodeMath')
    lift.operation = 'MULTIPLY'
    rim = tree.nodes.new('ShaderNodeMath')      # in profile the lashes and lid hide most of the sky
    rim.operation, rim.inputs[1].default_value = 'MINIMUM', .034
    mix = tree.nodes.new('ShaderNodeMixShader')
    for a, b in ((dye.outputs[1], tint.inputs['Factor']), (dye.outputs[0], tint.inputs[7]),
                 (tint.outputs[2], clear.inputs[0]), (dye.outputs[1], block.inputs[0]), (block.outputs[0], part.inputs[0]),
                 (edge.outputs[0], rim.inputs[0]), (rim.outputs[0], part.inputs[1]), (way.outputs['Reflection'], split.inputs[0]),
                 (split.outputs[2], rise.inputs['Value']), (part.outputs[0], lift.inputs[0]),
                 (rise.outputs['Result'], lift.inputs[1]), (lift.outputs[0], mix.inputs[0]),
                 (clear.outputs[0], mix.inputs[1]), (gloss.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs[0])):
        tree.links.new(a, b)
    return mat


def lash():
    mat, tree, shader, _ = _new('M_SJ2_Lash')
    tex = _texture(tree, 'Lash_DA')
    tree.links.new(_dyed(tree, tex.outputs[0]), shader.inputs['Base Color'])
    tree.links.new(tex.outputs[1], shader.inputs['Alpha'])
    shader.inputs['Roughness'].default_value = .55
    shader.inputs['Specular IOR Level'].default_value = .2
    return mat


def mouth():
    mat, tree, shader, _ = _new('M_SJ2_Mouth')
    tree.links.new(_dyed(tree, _texture(tree, 'Mouth_D').outputs[0]), shader.inputs['Base Color'])
    split = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(_texture(tree, 'Mouth_ORM', -300, True).outputs[0], split.inputs[0])
    tree.links.new(split.outputs[1], shader.inputs['Roughness'])
    shader.inputs['Subsurface Weight'].default_value = .18
    shader.inputs['Subsurface Radius'].default_value = (1., .35, .2)
    shader.inputs['Subsurface Scale'].default_value = .0016
    return mat


MAKE = {'Eye': eye, 'EyeWet': wet, 'Lash': lash, 'Mouth': mouth}


def map_file(p, tag, facial):
    """The working map, or the pinned one for a person whose maps are not baked yet."""
    path = core.map_path(p, tag, facial)
    return path if path.is_file() else core.PINNED_STAGE/'Textures'/p.key/f"T_SJ_{p.key}{'_Face' if facial else ''}_{tag}.png"


def get(p, slot):
    return bpy.data.materials.get('M_SJ2_' + slot) or MAKE[slot]()


def bind_body(ctx):
    """Give the body its contract names and the working maps. Surface may replace both later."""
    for mat, facial in zip(ctx.body.data.materials, (False, True)):
        mat.name = f"M_SJ2_{ctx.p.key}{'_Face' if facial else ''}"
        for node in mat.node_tree.nodes:
            if node.type != 'TEX_IMAGE' or not node.image:
                continue
            tag = node.image.name.split('.')[0].rsplit('_', 1)[-1]
            path = map_file(ctx.p, tag, facial)
            if path.is_file():
                fresh = image(path, tag != 'D')
                if tag == 'MSK':
                    fresh.alpha_mode = 'CHANNEL_PACKED'
                node.image = fresh
