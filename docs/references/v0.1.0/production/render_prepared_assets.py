"""Re-import proofs for prepared material/mesh pairs; not an Unreal test."""
from pathlib import Path
import bpy,runpy,math,json,sys
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';TEX=FID/'prepared';MESH=FID/'source-preview';OUT=FID/'prepared-previews';OUT.mkdir(exist_ok=True)
BASE=runpy.run_path(str(HERE/'render_fidelity_models.py'));load=BASE['load'];scene0=BASE['scene'];render=BASE['render'];masked=BASE['masked']
render.__globals__['OUT']=OUT
if '--albedo-only' in sys.argv:
    OUT=OUT/'albedo-diagnostic';OUT.mkdir(exist_ok=True);render.__globals__['OUT']=OUT
elif '--geometry-normals' in sys.argv:
    OUT=OUT/'geometry-diagnostic';OUT.mkdir(exist_ok=True);render.__globals__['OUT']=OUT
def scene():
    scene0();bpy.context.scene.cycles.use_denoising=False;bpy.context.scene.cycles.samples=64
def material_normal(ob,path):
    if '--geometry-normals' in sys.argv:
        bpy.context.scene.cycles.samples=16
        return
    if '--albedo-only' in sys.argv:
        m=ob.data.materials[0];n=m.node_tree.nodes;l=m.node_tree.links;bs=n.get('Principled BSDF');tex=next(n for n in n if n.type=='TEX_IMAGE')
        l.new(tex.outputs['Color'],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=1
        for link in list(bs.inputs['Base Color'].links):l.remove(link)
        bs.inputs['Base Color'].default_value=(0,0,0,1);bs.inputs['Specular IOR Level'].default_value=0
        bpy.context.scene.cycles.samples=4
        return
    if not path.exists():return
    m=ob.data.materials[0];n=m.node_tree.nodes;l=m.node_tree.links
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path),check_existing=True);tex.image.colorspace_settings.name='Non-Color'
    sep=n.new('ShaderNodeSeparateXYZ');l.new(tex.outputs['Color'],sep.inputs[0])
    inv=n.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;l.new(sep.outputs[1],inv.inputs[1])
    comb=n.new('ShaderNodeCombineXYZ');l.new(sep.outputs[0],comb.inputs[0]);l.new(inv.outputs[0],comb.inputs[1]);l.new(sep.outputs[2],comb.inputs[2])
    normal=n.new('ShaderNodeNormalMap');l.new(comb.outputs[0],normal.inputs['Color']);l.new(normal.outputs[0],n.get('Principled BSDF').inputs['Normal'])
def trees():
    for season in ['Spring','Summer','Autumn','Winter']:
        scene()
        for i,kind in enumerate(['Gold','Red','Blossom','Pine']):
            for j,var in enumerate(['A','B']):
                filename=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_{season}_D.png'
                ob=load(MESH/'Trees'/f'SM_Tree{kind}_{var}.fbx',((i*2+j-3.5)*15,0,0),TEX/'Trees'/filename);masked(ob);material_normal(ob,TEX/'Trees'/f'T_Tree{kind}_N.png')
        render('trees-'+season.lower(),(0,-100,65),(0,0,9),125,(2000,650))
        if season=='Summer':render('trees-top',(0,0,100),(0,0,0),125,(2000,400))
def rocks():
    for kind,h in [('CliffFace',30),('Outcrop',8),('Boulder',2)]:
        if '--kind' in sys.argv and sys.argv[sys.argv.index('--kind')+1]!=kind:continue
        scene()
        spacing=45 if kind=='Outcrop' else 16
        for i in range(4):
            ob=load(MESH/'Rock'/f'SM_{kind}_A.fbx',((i-1.5)*spacing,0,0),TEX/'Rock'/f'T_{kind}_D.png',8/h);ob.rotation_euler.z+=i*math.pi/2;material_normal(ob,TEX/'Rock'/f'T_{kind}_N.png')
        render(kind.lower()+'-orbit',(0,-60,35),(0,0,4),190 if kind=='Outcrop' else 70,(3000,700) if kind=='Outcrop' else (1600,600))
def undergrowth():
    for s in ['Spring','Summer','Autumn','Winter']:
        scene()
        for i,(kind,h) in enumerate([('TallGrass',.9),('Shrub',1.6),('Wildflower',.5),('Reed',2)]):
            if kind=='Wildflower' and s in ['Autumn','Winter']:continue
            ob=load(MESH/'Undergrowth'/f'SM_{kind}.fbx',((i-1.5)*2.5,0,0),TEX/'Undergrowth'/f'T_{kind}_{s}_D.png');masked(ob)
        render('undergrowth-'+s.lower(),(0,-11,6),(0,0,.8),11,(1600,650))
if __name__=='__main__':
    if '--rocks-only' in sys.argv:rocks()
    elif '--under-only' in sys.argv:undergrowth()
    else:trees();undergrowth();rocks()
    report='prepared-rock-roundtrip.json' if '--rocks-only' in sys.argv else 'prepared-undergrowth-roundtrip.json' if '--under-only' in sys.argv else 'prepared-roundtrip.json'
    (FID/report).write_text(json.dumps(BASE['BASE']['CHECKS'],indent=2)+'\n')
