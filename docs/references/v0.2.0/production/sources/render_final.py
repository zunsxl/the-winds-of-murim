from pathlib import Path
import bpy,math,json,sys
from mathutils import Vector
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent.parent
PRE=OUT/'previews';ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'sources/production-architecture.blend'))
scene=bpy.context.scene
for ob in scene.objects:ob.hide_render=True
for im in bpy.data.images:
    if im.source=='FILE':im.reload()
scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.get_devices()
    gpu=False
    for device in prefs.devices:
        device.use=device.type=='OPTIX';gpu=gpu or device.use
    if gpu:scene.cycles.device='GPU';scene.cycles.samples=64;scene.cycles.denoiser='OPTIX'
except Exception:pass
scene.render.threads_mode='FIXED';scene.render.threads=6
scene.render.resolution_x=1440;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.65,.75,.9,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
bpy.ops.object.light_add(type='SUN');sun=bpy.context.object;sun.rotation_euler=(.55,-.4,-.5);sun.data.energy=2.5;sun.data.angle=.14
bpy.ops.object.light_add(type='AREA',location=(20,-25,30));soft=bpy.context.object;soft.data.energy=1800;soft.data.size=20
bpy.ops.object.camera_add();cam=bpy.context.object;cam.data.type='ORTHO';scene.camera=cam
bg=bpy.data.materials.new('Gallery warm neutral');bg.diffuse_color=(.43,.42,.36,1)
bpy.ops.mesh.primitive_plane_add(size=600,location=(0,0,-.01));ground=bpy.context.object;ground.data.materials.append(bg)

def render(names,file,spacing=20,cols=None,bridge=False,poses=None):
    if '--missing-only' in sys.argv and (PRE/file).exists():return
    copies=[];cols=cols or len(names)
    ground.location.z=-4.05 if bridge else -.01
    for i,name in enumerate(names):
        src=bpy.data.objects[name];o=src.copy();o.data=src.data;scene.collection.objects.link(o);o.hide_render=False
        o.location=(-(i//cols)*spacing,(i%cols-(cols-1)/2)*spacing,0)
        if poses:
            o.location,rotation,scale=poses[i];o.rotation_euler[2]=rotation;o.scale=scale
        copies.append(o)
    target=Vector((0,0,3));cam.location=target+Vector((40,-43,34));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();bpy.context.view_layer.update()
    inv=cam.matrix_world.inverted();points=[inv@(o.matrix_world@Vector(v)) for o in copies for v in o.bound_box]
    lo=[min(v[i] for v in points) for i in range(2)];hi=[max(v[i] for v in points) for i in range(2)]
    cam.location+=cam.rotation_euler.to_matrix()@Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,0))
    cam.data.ortho_scale=max(hi[0]-lo[0],(hi[1]-lo[1])*scene.render.resolution_x/scene.render.resolution_y)*1.16
    scene.render.filepath=str(PRE/file);bpy.ops.render.render(write_still=True)
    for o in copies:bpy.data.objects.remove(o,do_unlink=True)
    print('GALLERY_RENDER',file,flush=True)

village=['Dwelling_A','Dwelling_B','Dwelling_C','Storehouse','Workshop','Well','MarketSquare']
sect=['MountainGate','MainHall','TrainingCourt','DisciplesQuarters','EldersResidence']
if '--overview' in sys.argv or '--all' in sys.argv:
    render(['SM_'+n for n in village],'village-overview.png',28,3)
    render(['SM_'+n for n in sect],'sect-overview.png',38,3)
    render(['SM_BridgeEarth_Span','SM_BridgeEarth_End','SM_BridgePaved_Span','SM_BridgePaved_End'],'bridge-modules.png',7,2,True)
if '--overview' not in sys.argv:
    for name in village+sect:
        render(['SM_'+name],name+'.png')
        spacing=10 if name=='Well' else 12 if name.startswith('Dwelling') else 34 if name in ['MainHall','MarketSquare','TrainingCourt'] else 26 if name=='DisciplesQuarters' else 20
        render(['SM_'+name+'_Frame','SM_'+name+'_Roof','SM_'+name],name+'-stages.png',spacing)
    for family in ['Earth','Paved']:
        names=['SM_Bridge'+family+'_End','SM_Bridge'+family+'_Span','SM_Bridge'+family+'_Span','SM_Bridge'+family+'_End']
        # Joins shown at both contracted X-scale extremes; reflected end at left bank.
        for scale in [.75,1.25]:
            half=2*scale
            poses=[((-3*half,0,0),math.pi,(scale,1,1)),((-half,0,0),0,(scale,1,1)),((half,0,0),0,(scale,1,1)),((3*half,0,0),0,(scale,1,1))]
            render(names,'bridge-'+family.lower()+'-join-'+str(scale)+'.png',bridge=True,poses=poses)
    render(['SM_OutlineStake'],'outline-stake.png')
print('RENDER_COMPLETE',flush=True)
