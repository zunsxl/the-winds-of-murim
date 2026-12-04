import bpy,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; OUT=Path(__file__).resolve().parent.parent; P=OUT/'sources'; ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0'
reports=json.loads((P/'mesh-build-report.json').read_text());checks=[]
for r in reports:
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system='METRIC';bpy.context.scene.unit_settings.scale_length=1
    bpy.ops.import_scene.fbx(filepath=str(ART/r['file']),use_custom_normals=True)
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH'];errors=[]
    if len(meshes)!=1:errors.append('mesh count')
    else:
        ob=meshes[0];coords=[ob.matrix_world@v.co for v in ob.data.vertices]
        bounds=[[min(v[i] for v in coords),max(v[i] for v in coords)] for i in range(3)]
        if max(abs(bounds[i][j]-r['bounds_m'][i][j]) for i in range(3) for j in range(2))>.002:errors.append('metre dimensions after import')
        if len(ob.data.materials)!=1:errors.append('material count')
        if len(ob.data.uv_layers)!=1:errors.append('UV layer count')
        else:
            if any(not(-.0001<=n<=1.0001) for uv in ob.data.uv_layers[0].data for n in uv.uv):errors.append('UV outside unit square')
        if any(len(p.vertices)!=3 for p in ob.data.polygons):errors.append('non-triangle face')
        if any(p.area<1e-12 for p in ob.data.polygons):errors.append('degenerate face')
        if ob.animation_data or ob.parent:errors.append('rig/animation/parent')
        if ob.location.length>.001:errors.append('origin displaced')
        if any(not math.isfinite(c) for v in coords for c in v):errors.append('nonfinite coordinate')
    checks.append({'file':r['file'],'pass':not errors,'errors':errors})
(P/'fbx-roundtrip.json').write_text(json.dumps({'status':'PASS' if all(c['pass'] for c in checks) else 'FAIL','checks':checks,'scope':'Blender binary FBX reimport; Unreal import remains pending.'},indent=2))
print('ROUNDTRIP',json.dumps([c for c in checks if not c['pass']]))
