"""Sample actual alpha-masked FBX triangles, not only their empty card bounds."""
from pathlib import Path
import bpy,json
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';rows=[]
for kind,height in [('TallGrass',.9),('Shrub',1.6),('Wildflower',.5),('Reed',2)]:
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=str(FID/'source-preview/Undergrowth'/f'SM_{kind}.fbx'),use_anim=False)
    ob=next(o for o in bpy.context.scene.objects if o.type=='MESH');mesh=ob.data
    a=np.asarray(Image.open(FID/'prepared/Undergrowth'/f'T_{kind}_Summer_D.png'))[...,3];uv=mesh.uv_layers.active.data;visible=[]
    for poly in mesh.polygons:
        points=[ob.matrix_world@mesh.vertices[mesh.loops[i].vertex_index].co for i in poly.loop_indices]
        coords=[uv[i].uv for i in poly.loop_indices]
        for i in range(41):
            for j in range(41-i):
                w=[i/40,j/40,1-(i+j)/40];u=sum(c.x*t for c,t in zip(coords,w));v=sum(c.y*t for c,t in zip(coords,w))
                px=max(0,min(1023,int(u*1024)));py=max(0,min(1023,int((1-v)*1024)))
                if a[py,px]>=128:visible.append(sum(p.z*t for p,t in zip(points,w)))
    assert visible
    # Blender imports centimetre FBX into scene metres.
    mesh_height=max((ob.matrix_world@v.co).z for v in mesh.vertices)
    top=max(visible);base=min(visible)
    assert top>=height*.90,(kind,top,height)
    assert base<=height*.08,(kind,base,height)
    rows.append({'kind':kind,'contract_height_m':height,'mesh_height_m':mesh_height,'sampled_alpha_top_m':top,'sampled_alpha_base_m':base,'result':'PASS'})
(FID/'visible-foliage-checks.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows)
