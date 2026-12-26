"""Decode the private, texture-upscaled Tripo source in Blender. No edits to the source."""
from pathlib import Path
from math import radians

import bpy
from mathutils import Matrix
import numpy as np


def main():
    folder = Path(__file__).resolve().parents[3] / 'Saved/ShuangjinNPC/huayan'
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder/'upscale.glb'),merge_vertices=True,
                              import_shading='NORMALS')
    obj, = [item for item in bpy.context.selected_objects if item.type=='MESH']
    mesh = obj.data
    mesh.transform(Matrix.Rotation(radians(-90),4,'Z')@obj.matrix_world)
    v = np.empty((len(mesh.vertices),3),dtype='f')
    tri = np.empty((len(mesh.polygons),3),dtype='i')
    uv = np.empty((len(tri),3,2),dtype='f')
    mesh.vertices.foreach_get('co',v.ravel())
    mesh.loops.foreach_get('vertex_index',tri.ravel())
    mesh.uv_layers.active.uv.foreach_get('vector',uv.ravel())
    if not np.isfinite(v).all() or not np.isfinite(uv).all():
        raise ValueError('Corrupt geometry')
    print('Original source',v.shape,tri.shape,v.min(0),v.max(0))
    np.savez(folder/'upscale.npz',v=v,tri=tri,uv=uv)


if __name__=='__main__':
    main()
