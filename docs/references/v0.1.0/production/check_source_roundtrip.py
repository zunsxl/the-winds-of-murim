"""Re-import the promoted FBXs and verify the actual delivered source bytes."""
from pathlib import Path
import bpy,bmesh,json,hashlib,math
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3]
records=json.loads((HERE/'source-manifest.json').read_text())['assets'];rows=[]
for record in records:
    p=ROOT/record['path']
    if p.suffix!='.fbx':continue
    assert hashlib.sha256(p.read_bytes()).hexdigest()==record['sha256']
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=str(p),use_anim=False)
    objects=list(bpy.context.scene.objects);assert len(objects)==1 and objects[0].type=='MESH',p
    ob=objects[0];data=ob.data;world=[ob.matrix_world@v.co for v in data.vertices]
    assert len(data.materials)==1 and len(data.uv_layers)==1 and all(len(poly.vertices)==3 for poly in data.polygons),p
    uv=[tuple(v.uv) for v in data.uv_layers[0].data];assert all(-1e-5<=c<=1.00001 for v in uv for c in v),p
    bm=bmesh.new();bm.from_mesh(data);boundary=sum(e.is_boundary for e in bm.edges);nonmanifold=sum(not e.is_manifold for e in bm.edges);bm.free()
    if p.parent.name=='Rock':assert boundary==nonmanifold==0,p
    rows.append({'file':record['path'],'sha256':record['sha256'],'object_types':['MESH'],'triangles':len(data.polygons),
        'all_faces_triangles':True,'materials':len(data.materials),'uv_layers':len(data.uv_layers),'uv_min':min(min(v) for v in uv),'uv_max':max(max(v) for v in uv),
        'bounds_m':[[min(v[a] for v in world) for a in range(3)],[max(v[a] for v in world) for a in range(3)]],
        'boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'closed_rock_check':'PASS' if p.parent.name=='Rock' else 'Not required for foliage/range surfaces'})
assert len(rows)==19
(HERE/'mesh-roundtrip.json').write_text(json.dumps(rows,indent=2)+'\n')
print('19 promoted FBX files independently re-imported; six closed rocks verified')
