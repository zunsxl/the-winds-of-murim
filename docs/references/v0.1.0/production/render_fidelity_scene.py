"""Combined candidate scene: actual source terrain plus candidate models.

This is a Blender material/scale proof, not the game scene or a runtime test.
Raw images are sampled in shaders; no image pixels are edited.
"""
from pathlib import Path
import bpy,runpy,math,random,json,sys,hashlib,numpy as np
from mathutils import Vector
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';LIB=FID/'library';MESH=FID/'source-preview'
PREPARED='--prepared' in sys.argv;TEX=FID/'prepared'
BASE=runpy.run_path(str(HERE/'render_fidelity_models.py'));load=BASE['load'];masked=BASE['masked']
OUT=FID/('prepared-previews' if PREPARED else 'previews');OUT.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=32 if PREPARED else 24;sc.cycles.use_denoising=False;sc.cycles.transparent_max_bounces=128
sc.view_settings.view_transform='AgX';sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.world.use_nodes=True
world=sc.world.node_tree;sky=world.nodes.new('ShaderNodeTexSky');sky.sky_type='NISHITA';sky.sun_elevation=math.radians(48);sky.sun_rotation=math.radians(125);sky.sun_disc=False
world.links.new(sky.outputs['Color'],world.nodes.get('Background').inputs['Color']);world.nodes.get('Background').inputs['Strength'].default_value=.30
bpy.ops.object.light_add(type='SUN',location=(0,0,200));sun=bpy.context.object;sun.rotation_euler=(math.radians(30),math.radians(-25),math.radians(-30));sun.data.energy=2.6;sun.data.angle=.025
samples=np.load(FID/'scene-samples.npz');xs=samples['x'];ys=samples['y'];z=samples['z'];forest=samples['forest'];water=samples['water'];nx=len(xs);ny=len(ys)
verts=[(x,y,float(z[j,i])) for j,y in enumerate(ys) for i,x in enumerate(xs)]
faces=[(j*nx+i,j*nx+i+1,(j+1)*nx+i+1,(j+1)*nx+i) for j in range(ny-1) for i in range(nx-1)]
data=bpy.data.meshes.new('Delivered terrain sampled at four metres');data.from_pydata(verts,[],faces);data.update()
land=bpy.data.objects.new('Source terrain',data);bpy.context.collection.objects.link(land)
uv=data.uv_layers.new(name='FourMetreTile');attr=data.attributes.new('Forest','FLOAT','POINT')
for i,value in enumerate(forest.ravel()):attr.data[i].value=float(value)
for poly in data.polygons:
    poly.use_smooth=True
    for loop in poly.loop_indices:
        v=data.vertices[data.loops[loop].vertex_index].co;uv.data[loop].uv=(v.x/4,v.y/4)
mat=bpy.data.materials.new('Photographic ground candidate');mat.use_nodes=True;n=mat.node_tree.nodes;l=mat.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.88
attrnode=n.new('ShaderNodeAttribute');attrnode.attribute_name='Forest'
mix=n.new('ShaderNodeMixRGB');l.new(attrnode.outputs['Fac'],mix.inputs[0]);l.new(mix.outputs[0],bs.inputs['Base Color'])
normmix=n.new('ShaderNodeMixRGB');l.new(attrnode.outputs['Fac'],normmix.inputs[0])
for i,asset in enumerate(['leafy_grass','forest_floor']):
    family=['Turf','ForestFloor'][i]
    diffuse=TEX/'Ground'/f'T_{family}_Summer_D.png' if PREPARED else LIB/f'{asset}_Diffuse_1k.png'
    normals=TEX/'Ground'/f'T_{family}_N.png' if PREPARED else LIB/f'{asset}_nor_dx_1k.png'
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(diffuse));l.new(tex.outputs['Color'],mix.inputs[i+1])
    tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(normals));tex.image.colorspace_settings.name='Non-Color';l.new(tex.outputs['Color'],normmix.inputs[i+1])
sep=n.new('ShaderNodeSeparateXYZ');l.new(normmix.outputs[0],sep.inputs[0]);inv=n.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;l.new(sep.outputs[1],inv.inputs[1])
comb=n.new('ShaderNodeCombineXYZ');l.new(sep.outputs[0],comb.inputs[0]);l.new(inv.outputs[0],comb.inputs[1]);l.new(sep.outputs[2],comb.inputs[2]);normal=n.new('ShaderNodeNormalMap');l.new(comb.outputs[0],normal.inputs['Color']);l.new(normal.outputs[0],bs.inputs['Normal'])
data.materials.append(mat)
def sample(x,y,key='z'):
    px=max(0,min(nx-1.001,(x-xs[0])/4));py=max(0,min(ny-1.001,(y-ys[0])/4))
    i=int(px);j=int(py);fx=px-i;fy=py-j;a=samples[key]
    return float(a[j,i]*(1-fx)*(1-fy)+a[j,i+1]*fx*(1-fy)+a[j+1,i]*(1-fx)*fy+a[j+1,i+1]*fx*fy)
templates=[]
for kind in ['Gold','Red','Blossom','Pine']:
    for variant in ['A','B']:
        filename=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_Summer_D.png'
        texture=TEX/'Trees'/filename if PREPARED else FID/f'{kind.lower()}-summer-atlas-generated.png'
        ob=load(MESH/'Trees'/f'SM_Tree{kind}_{variant}.fbx',(0,0,-2000),texture);masked(ob);templates.append(ob)
rng=random.Random(807)
for cx,cy in [(450,0),(-420,220)]:
    for x0 in np.arange(cx-220,cx+221,math.sqrt(55)):
        for y0 in np.arange(cy-240,cy+241,math.sqrt(55)):
            x=x0+rng.uniform(-.6,.6);y=y0+rng.uniform(-.6,.6)
            if sample(x,y,'forest')<.5 or sample(x,y,'water')>.02:continue
            h=sample(x,y);weights=[40,30,25,5] if h<40 else ([35,35,5,25] if h<140 else [15,15,0,70])
            kind=rng.choices(range(4),weights)[0];template=templates[kind*2+rng.randrange(2)]
            ob=template.copy();ob.data=template.data;bpy.context.collection.objects.link(ob)
            ob.location=(x,y,h);ob.rotation_euler.z=rng.random()*2*math.pi;ob.scale*=rng.uniform(.85,1.10)
# Scanned rocks fit the delivered slopes; no invented structures or paths.
for i,(kind,asset,size,h) in enumerate([('CliffFace','rock_face_01','2k',30),('Outcrop','rock_face_02','2k',8),('Boulder','rock_07','1k',2)]):
    texture=TEX/'Rock'/f'T_{kind}_D.png' if PREPARED else LIB/f'{asset}_Diffuse_{size}.png'
    template=load(MESH/'Rock'/f'SM_{kind}_A.fbx',(0,0,-2000),texture)
    for j in range(20 if kind=='Boulder' else 7):
        x=rng.uniform(-650,-380) if kind!='Boulder' else rng.uniform(200,550);y=rng.uniform(-450,500)
        if sample(x,y,'water')>.05:continue
        ob=template.copy();ob.data=template.data;bpy.context.collection.objects.link(ob);ob.location=(x,y,sample(x,y)-h*.12);ob.rotation_euler.z=rng.random()*6.28
# Grass clumps use the library's matched photographic colour and separate alpha
# directly in a clipped shader. Their source PNGs remain unchanged.
grass=load(MESH/'Undergrowth/SM_TallGrass.fbx',(0,0,-2000),TEX/'Undergrowth/T_TallGrass_Summer_D.png' if PREPARED else LIB/'grass_medium_01_Diffuse_1k.png')
gmat=grass.data.materials[0];nodes=gmat.node_tree.nodes;links=gmat.node_tree.links;gbs=nodes.get('Principled BSDF')
if PREPARED:masked(grass)
else:
    alpha=nodes.new('ShaderNodeTexImage');alpha.image=bpy.data.images.load(str(LIB/'grass_medium_01_Alpha_1k.png'));alpha.image.colorspace_settings.name='Non-Color'
    clip=nodes.new('ShaderNodeMath');clip.operation='GREATER_THAN';clip.inputs[1].default_value=.5;links.new(alpha.outputs['Color'],clip.inputs[0]);links.new(clip.outputs[0],gbs.inputs['Alpha'])
for i in range(round(120*160*.6)):
    x=rng.uniform(390,510);y=rng.uniform(-100,60)
    if sample(x,y,'water')>.02 or rng.random()>sample(x,y,'turf'):continue
    ob=grass.copy();ob.data=grass.data;bpy.context.collection.objects.link(ob);ob.location=(x,y,sample(x,y));ob.rotation_euler.z=rng.random()*6.28;ob.scale*=rng.uniform(.6,1)
# Modest preview water, following sampled delivered channel elevation. Runtime
# spline meshing, reflections, foam, flow and weather are not reproduced here.
wv=[];wf=[]
channels=json.loads((HERE.parent/'terrain-production/channel-centrelines.json').read_text())
for channel in channels:
    points=channel['points_north_east_m'];width=channel['width_m'];last=None
    for k,(north,east) in enumerate(points):
        if not (xs[0]+20<east<xs[-1]-20 and ys[0]+20<north<ys[-1]-20):last=None;continue
        prev=points[max(0,k-1)];nxt=points[min(len(points)-1,k+1)]
        tangent=Vector((nxt[1]-prev[1],nxt[0]-prev[0],0)).normalized();side=Vector((-tangent.y,tangent.x,0))*width*.47
        centre=Vector((east,north,sample(east,north)+1.0));s=len(wv);wv.extend([tuple(centre-side),tuple(centre+side)])
        if last is not None:wf.append((last,last+1,s+1,s))
        last=s
wd=bpy.data.meshes.new('Preview water');wd.from_pydata(wv,[],wf);wo=bpy.data.objects.new('Preview water',wd);bpy.context.collection.objects.link(wo)
wm=bpy.data.materials.new('Water approximation');wm.use_nodes=True;wbs=wm.node_tree.nodes.get('Principled BSDF');wbs.inputs['Base Color'].default_value=(.09,.16,.16,1);wbs.inputs['Roughness'].default_value=.13;wbs.inputs['Transmission Weight'].default_value=.45;wbs.inputs['IOR'].default_value=1.333;wd.materials.append(wm)
selected=sys.argv[sys.argv.index('--view')+1] if '--view' in sys.argv else None
inputs={str(p.relative_to(FID)):hashlib.sha256(p.read_bytes()).hexdigest() for p in MESH.rglob('*.fbx')}
if PREPARED:inputs.update({str(p.relative_to(FID)):hashlib.sha256(p.read_bytes()).hexdigest() for p in TEX.rglob('*.png')})
for name,distance,pitch,fx,fy in [('ordinary',300,56.4,450,0),('close',40,45,450,0),('rock-transition',300,56.4,-420,220)]:
    if selected and selected!=name:continue
    if PREPARED and not selected and name=='rock-transition':continue
    focus=Vector((fx,fy,sample(fx,fy)))
    a=math.radians(pitch);location=focus+Vector((0,-distance*math.cos(a),distance*math.sin(a)))
    bpy.ops.object.camera_add(location=location);cam=bpy.context.object;cam.rotation_euler=(focus-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=36/(2*math.tan(math.radians(35)));cam.data.clip_end=10000
    sc.camera=cam;sc.render.filepath=str(OUT/f'combined-{name}-candidate.png');bpy.ops.render.render(write_still=True)
    (OUT/f'combined-{name}-inputs.json').write_text(json.dumps({'status':'diagnostic Blender proof, not runtime acceptance','distance_m':distance,'pitch_degrees':pitch,'mesh_sha256':inputs},indent=2)+'\n')
    bpy.data.objects.remove(cam,do_unlink=True)
