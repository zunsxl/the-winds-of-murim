"""Bake a linear self-occlusion map on the original sculpt before simplification."""
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import studio
import survey


def bake(i, size=2048, samples=32):
    scene = studio.setup(samples)
    obj = survey.load(i)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mat = obj.data.materials[0]
    tree = mat.node_tree
    tree.nodes.clear()
    target = tree.nodes.new('ShaderNodeTexImage')
    image = bpy.data.images.new('Occlusion', size, size, float_buffer=False, is_data=True)
    target.image = image
    tree.nodes.active = target
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin_type = 'EXTEND'
    bpy.ops.object.bake(type='AO', margin=12)
    pixels = np.empty((size, size, 4), dtype='f')
    image.pixels.foreach_get(pixels.ravel())
    ao = np.rint(np.clip(pixels[::-1, :, 0], 0., 1.) * 255).astype(np.uint8)
    if np.mean(ao > 30) < .25 or np.std(ao) < 8:
        raise ValueError(f'Empty occlusion bake on resident {i}')
    print('GEOMETRIC AO', i, np.quantile(ao, (.2, .4, .6, .8)))
    np.save(survey.WORK / f'ao_{i:02d}.npy', ao)


if __name__ == '__main__':
    for number in sys.argv[sys.argv.index('--') + 1:]:
        bake(int(number))
