"""Render actual round-tripped FBX source models, not concept illustrations.

Blender-only inspection evidence; it does not emulate Unreal's materials,
Nanite, weather or working-camera acceptance tests.
"""
from pathlib import Path
import bpy,math,json,sys
from mathutils import Vector

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3];ART=ROOT/'ArtSource/v0.1.0'
OUT=HERE/'previews';OUT.mkdir(exist_ok=True)
CHECKS=[]

def scene():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    sc=bpy.context.scene;sc.unit_settings.scale_length=1
    sc.render.engine='CYCLES';sc.cycles.samples=24
    sc.cycles.use_denoising=False
    sc.cycles.transparent_max_bounces=256
    sc.world.color=(.35,.35,.35)
    sc.view_settings.view_transform='AgX'
    sc.render.image_settings.file_format='PNG'
    sc.render.film_transparent=False
    for loc,power,size in [((-25,-20,45),45000,30),((25,15,30),30000,25)]:
        bpy.ops.object.light_add(type='AREA',location=loc)
        ob=bpy.context.object;ob.data.energy=power;ob.data.shape='DISK';ob.data.size=size
        ob.rotation_euler=(Vector((0,0,0))-ob.location).to_track_quat('-Z','Y').to_euler()

def load(path,location=(0,0,0),texture=None,scale=1):
    before=set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(path),use_anim=False)
    objs=list(set(bpy.context.scene.objects)-before)
    meshes=[o for o in objs if o.type=='MESH']
    assert len(meshes)==1 and len(objs)==1,(path,[(o.name,o.type) for o in objs])
    ob=meshes[0];data=ob.data
    world=[ob.matrix_world@v.co for v in data.vertices]
    mins=[min(v[a] for v in world) for a in range(3)];maxs=[max(v[a] for v in world) for a in range(3)]
    CHECKS.append({'file':str(path.relative_to(ROOT)),'object_types':[o.type for o in objs],
                   'triangles':len(data.polygons),'all_faces_triangles':all(len(p.vertices)==3 for p in data.polygons),
                   'bounds_m':[mins,maxs],'materials':len(data.materials),
                   'uv_min':min(min(u.uv) for u in data.uv_layers[0].data),
                   'uv_max':max(max(u.uv) for u in data.uv_layers[0].data)})
    # Import respects the FBX centimetre scale; geometry is now Blender metres.
    ob.location+=Vector(location);ob.scale*=scale
    mat=bpy.data.materials.new(ob.name+' inspection');mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.85
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(texture),check_existing=True)
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    mat.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    bs.inputs['Specular IOR Level'].default_value=.22
    # A mild leaf transmission approximation only for inspection, not runtime.
    if '/Trees/' in str(path):bs.inputs['Subsurface Weight'].default_value=.05
    data.materials.clear();data.materials.append(mat)
    return ob

def render(name,location,target,ortho,res):
    bpy.ops.object.camera_add(location=location)
    cam=bpy.context.object;cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO';cam.data.ortho_scale=ortho
    sc=bpy.context.scene;sc.camera=cam;sc.render.resolution_x=res[0];sc.render.resolution_y=res[1];sc.render.resolution_percentage=100
    sc.render.filepath=str(OUT/(name+'.png'));bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam,do_unlink=True)

def trees(seasons=None):
    for season in seasons or ['Summer','Autumn','Winter','Spring']:
        scene()
        for i,kind in enumerate(['Gold','Red','Blossom','Pine']):
            for j,var in enumerate(['A','B']):
                tex=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_{season}_D.png'
                load(ART/'Trees'/f'SM_Tree{kind}_{var}.fbx',((i*2+j-3.5)*15,0,0),ART/'Trees'/tex)
        render('trees-'+season.lower(),(0,-100,65),(0,0,9),125,(2000,650))
        if season=='Summer':render('trees-top',(0,0,100),(0,0,0),125,(2000,350))

def rocks():
    scene()
    for i,kind in enumerate(['CliffFace','Outcrop','Boulder']):
        h={'CliffFace':30,'Outcrop':8,'Boulder':2}[kind]
        for j,var in enumerate(['A','B']):
            load(ART/'Rock'/f'SM_{kind}_{var}.fbx',((i*2+j-2.5)*14,0,0),ART/'Rock'/f'T_{kind}_D.png',8/h)
    render('rocks-normalized-heights',(0,-70,45),(0,0,4),88,(1800,550))

def undergrowth():
    for season in ['Summer','Winter']:
        scene()
        for i,kind in enumerate(['TallGrass','Shrub','Wildflower','Reed']):
            s='Summer' if kind=='Wildflower' else season
            load(ART/'Undergrowth'/f'SM_{kind}.fbx',((i-1.5)*3,0,0),ART/'Undergrowth'/f'T_{kind}_{s}_D.png')
        render('undergrowth-'+season.lower(),(0,-10,5),(0,0,.7),12,(1500,550))

def ranges():
    scene()
    load(ART/'Ranges'/'SM_DistantRanges.fbx',(0,0,0),ART/'Ranges'/'T_DistantRanges_Summer_D.png',.001)
    render('ranges-ring',(0,-40,35),(0,0,0),37,(1200,800))
    for yaw in [0,180]:
        bpy.ops.object.camera_add(location=(0,0,1.201))
        cam=bpy.context.object;cam.data.type='PERSP';cam.data.lens=28;cam.data.clip_end=100
        a=math.radians(yaw)
        cam.rotation_euler=Vector((math.sin(a),math.cos(a),0)).to_track_quat('-Z','Y').to_euler()
        sc=bpy.context.scene;sc.camera=cam;sc.render.resolution_x=1600;sc.render.resolution_y=600
        sc.render.filepath=str(OUT/f'ranges-skyline-{yaw}.png');bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam,do_unlink=True)

def distance_trees():
    scene()
    for i,kind in enumerate(['Gold','Red','Blossom','Pine']):
        for j,var in enumerate(['A','B']):
            tex=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_Summer_D.png'
            load(ART/'Trees'/f'SM_Tree{kind}_{var}.fbx',((i*2+j-3.5)*15,0,0),ART/'Trees'/tex)
    for pitch in [56.4,90]:
        a=math.radians(pitch);bpy.ops.object.camera_add(location=(0,-300*math.cos(a),300*math.sin(a)))
        cam=bpy.context.object
        cam.rotation_euler=(0,0,0) if pitch==90 else (-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type='PERSP';cam.data.sensor_width=36;cam.data.lens=36/(2*math.tan(math.radians(35)))
        sc=bpy.context.scene;sc.camera=cam;sc.render.resolution_x=1920;sc.render.resolution_y=1080
        sc.render.filepath=str(OUT/f'trees-300m-{pitch}.png');bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam,do_unlink=True)

if __name__=='__main__':
    if '--distance-only' in sys.argv:distance_trees()
    elif '--winter-only' in sys.argv:trees(['Winter'])
    else:
        trees();rocks();undergrowth();ranges();distance_trees()
        unique={r['file']:r for r in CHECKS}
        (HERE/'mesh-roundtrip.json').write_text(json.dumps(list(unique.values()),indent=2)+'\n')
