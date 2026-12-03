"""Check candidate FBX files against the existing contract without claiming
texture readiness or runtime acceptance. Uses the repository's binary parser.
"""
from pathlib import Path
import sys,json,dataclasses,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];FID=HERE/'fidelity-candidates'
sys.path.insert(0,str(ROOT/'quality-gates'))
from gates.art_quality_gate import inspect_fbx,parse_art_contract
contract=parse_art_contract((ROOT/'docs/specs/v0.1.0-technical.md').read_text());records=[]
for d in contract.deliverables:
    if d.kind!='model':continue
    path=FID/'source-preview'/Path(d.rel_path).relative_to('ArtSource/v0.1.0');a=inspect_fbx(path);r=d.model_rule
    assert a.valid and a.is_binary and a.mesh_count==1 and a.material_count==1 and a.non_tri_polygon_count==0 and a.has_normals and a.has_uv0,str(path)
    assert a.up_axis==2 and a.unit_scale_factor==1 and not any([a.has_rig_or_anim,a.has_camera,a.has_light])
    assert min(a.uv_min)>=0 and max(a.uv_max)<=1
    assert a.triangle_count<=r.max_triangles,(path,a.triangle_count,r.max_triangles)
    if r.max_radius_m:assert a.max_radius_m<=r.max_radius_m
    assert abs(a.max_up_m-r.height_m)<=r.height_m*.1
    records.append({'art_id':d.art_id,'file':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'inspection':dataclasses.asdict(a)})
(FID/'model-checks.json').write_text(json.dumps({'status':'PASS','scope':'19 candidate FBX source files only; no texture, visual or runtime acceptance','models':records},indent=2)+'\n')
print('19 candidate FBX contract checks passed.')
