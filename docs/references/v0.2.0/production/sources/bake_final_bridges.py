"""Bake authored eight-region Blender materials into the contractual shared atlas.
The original paint sources are preserved verbatim alongside the material-authoring scene.
"""
from pathlib import Path
import bpy, shutil
ROOT=Path(__file__).resolve().parent.parent;OUT=Path(__file__).resolve().parent.parent;SRC=OUT/'sources';ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=1;scene.render.threads_mode='FIXED';scene.render.threads=6
scene.view_settings.view_transform='Standard';scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
verts=[];faces=[]
for i in range(8):
    x=i%4;y=1-i//4;k=len(verts);verts.extend([(x,y,0),(x+1,y,0),(x+1,y+1,0),(x,y+1,0)]);faces.append((k,k+1,k+2,k+3))
mesh=bpy.data.meshes.new('Material authoring plane');mesh.from_pydata(verts,[],faces);mesh.update();ob=bpy.data.objects.new('Atlas',mesh);scene.collection.objects.link(ob)
srcuv=mesh.uv_layers.new(name='SourceUV');bakeuv=mesh.uv_layers.new(name='BakeUV')
materials=[]
for i,p in enumerate(mesh.polygons):
    x=i%4;y=1-i//4
    for loop,uv in zip(p.loop_indices,[(0,0),(1,0),(1,1),(0,1)]):srcuv.data[loop].uv=uv;bakeuv.data[loop].uv=((x+uv[0])/4,(y+uv[1])/2)
    name=['tile','timber','plaster','stone','lacquer','raw','paving','earth'][i]
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;n.clear();out=n.new('ShaderNodeOutputMaterial');tex=n.new('ShaderNodeTexImage')
    imagepath=SRC/(name+'-paint.png');dedicated=imagepath.exists()
    tex.image=bpy.data.images.load(str(imagepath if dedicated else SRC/'material-atlas-paint.png'),check_existing=True);tex.extension='EXTEND'
    uv=n.new('ShaderNodeUVMap');uv.uv_map='SourceUV'
    if dedicated:l.new(uv.outputs[0],tex.inputs['Vector'])
    else:
        scale=n.new('ShaderNodeVectorMath');scale.operation='MULTIPLY_ADD';scale.inputs[1].default_value=(.25,.5,1);scale.inputs[2].default_value=(x/4,y/2,0);l.new(uv.outputs[0],scale.inputs[0]);l.new(scale.outputs[0],tex.inputs['Vector'])
    emission=n.new('ShaderNodeEmission');l.new(tex.outputs['Color'],emission.inputs['Color']);l.new(emission.outputs[0],out.inputs[0])
    target=n.new('ShaderNodeTexImage');target.name='Bake target';n.active=target;materials.append((m,tex,out,emission,target));mesh.materials.append(m);p.material_index=i
mesh.uv_layers.active_index=1;bpy.context.view_layer.objects.active=ob;ob.select_set(True)
scene.render.bake.margin=0;scene.render.bake.use_clear=True
target=bpy.data.images.new('Shared colour atlas',width=2048,height=2048,alpha=False);target.colorspace_settings.name='sRGB'
for m,tex,out,emission,node in materials:node.image=target;m.node_tree.nodes.active=node
bpy.ops.object.bake(type='EMIT');target.filepath_raw=str(ART/'Bridges/T_BridgeEarth_D.png');target.file_format='PNG';target.save()
shutil.copy2(ART/'Bridges/T_BridgeEarth_D.png',ART/'Bridges/T_BridgePaved_D.png')
normal=bpy.data.images.new('Shared tangent normal',width=2048,height=2048,alpha=False);normal.colorspace_settings.name='Non-Color'
for m,tex,out,emission,node in materials:
    n=m.node_tree.nodes;l=m.node_tree.links;bs=n.new('ShaderNodeBsdfPrincipled');bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.008
    l.new(tex.outputs['Color'],bs.inputs['Base Color']);l.new(tex.outputs['Color'],bump.inputs['Height']);l.new(bump.outputs[0],bs.inputs['Normal']);l.new(bs.outputs[0],out.inputs[0]);node.image=normal;n.active=node
scene.render.bake.normal_space='TANGENT';bpy.ops.object.bake(type='NORMAL');normal.filepath_raw=str(ART/'Bridges/T_BridgeEarth_N.png');normal.file_format='PNG';normal.save();shutil.copy2(ART/'Bridges/T_BridgeEarth_N.png',ART/'Bridges/T_BridgePaved_N.png')
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'bridge-material-authoring.blend'));bpy.ops.file.make_paths_relative();bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'bridge-material-authoring.blend'))
print('Baked contractual 2048 RGB D/N atlases from original material paint sources.')
