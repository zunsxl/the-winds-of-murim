"""Non-shipping fidelity proofs using candidate meshes and raw source materials.

Alpha is clipped in the inspection shader; source images are not modified.
"""
from pathlib import Path
import runpy,bpy,json,math,sys
from mathutils import Vector
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';LIB=FID/'library';MESH=FID/'source-preview'
BASE=runpy.run_path(str(HERE/'render_models.py'));scene=BASE['scene'];load=BASE['load'];render=BASE['render']
OUT=FID/'previews';OUT.mkdir(exist_ok=True);render.__globals__['OUT']=OUT
def masked(ob):
    mat=ob.data.materials[0];nodes=mat.node_tree.nodes;bs=nodes.get('Principled BSDF');tex=next(n for n in nodes if n.type=='TEX_IMAGE')
    test=nodes.new('ShaderNodeMath');test.operation='GREATER_THAN';test.inputs[1].default_value=.5
    mat.node_tree.links.new(tex.outputs['Alpha'],test.inputs[0]);mat.node_tree.links.new(test.outputs[0],bs.inputs['Alpha'])
def trees():
    scene()
    for i,kind in enumerate(['Gold','Red','Blossom','Pine']):
        for j,var in enumerate(['A','B']):
            ob=load(MESH/'Trees'/f'SM_Tree{kind}_{var}.fbx',((i*2+j-3.5)*15,0,0),FID/f'{kind.lower()}-summer-atlas-generated.png');masked(ob)
    render('trees-fidelity-candidate',(0,-100,65),(0,0,9),125,(2000,650))
    render('trees-fidelity-top',(0,0,100),(0,0,0),125,(2000,350))
def rocks():
    scene()
    for i,(kind,asset,h,size) in enumerate([('CliffFace','rock_face_01',30,'2k'),('Outcrop','rock_face_02',8,'2k'),('Boulder','rock_07',2,'1k')]):
        for j,var in enumerate(['A','B']):load(MESH/'Rock'/f'SM_{kind}_{var}.fbx',((i*2+j-2.5)*14,0,0),LIB/f'{asset}_Diffuse_{size}.png',8/h)
    render('rocks-fidelity-candidate',(0,-70,45),(0,0,4),88,(1800,550))
def ranges():
    scene();load(MESH/'Ranges/SM_DistantRanges.fbx',(0,0,0),BASE['ART']/'Ranges/T_DistantRanges_Summer_D.png',.001)
    render('ranges-fidelity-ring',(0,-40,35),(0,0,0),37,(1200,800))
    for yaw in [0,180]:
        bpy.ops.object.camera_add(location=(0,0,1.201));cam=bpy.context.object;cam.data.type='PERSP';cam.data.lens=28;cam.data.clip_end=100
        a=math.radians(yaw);cam.rotation_euler=Vector((math.sin(a),math.cos(a),0)).to_track_quat('-Z','Y').to_euler()
        sc=bpy.context.scene;sc.camera=cam;sc.render.resolution_x=1600;sc.render.resolution_y=600
        sc.render.filepath=str(OUT/f'ranges-fidelity-skyline-{yaw}.png');bpy.ops.render.render(write_still=True);bpy.data.objects.remove(cam,do_unlink=True)
def rock_orbits():
    for kind,asset,h in [('CliffFace','rock_face_01',30),('Outcrop','rock_face_02',8)]:
        scene()
        for i in range(4):
            ob=load(MESH/'Rock'/f'SM_{kind}_A.fbx',((i-1.5)*16,0,0),LIB/f'{asset}_Diffuse_2k.png',8/h);ob.rotation_euler.z+=i*math.pi/2
        render(kind.lower()+'-orbit',(0,-60,35),(0,0,4),70,(1600,600))
if __name__=='__main__':
    if '--ranges-only' in sys.argv:
        ranges();report=FID/'range-roundtrip.json'
    elif '--rocks-only' in sys.argv:
        rocks();rock_orbits()
        report=FID/'rock-roundtrip.json'
    else:
        trees();rocks();rock_orbits();ranges();report=FID/'mesh-roundtrip.json'
    report.write_text(json.dumps(BASE['CHECKS'],indent=2)+'\n')
