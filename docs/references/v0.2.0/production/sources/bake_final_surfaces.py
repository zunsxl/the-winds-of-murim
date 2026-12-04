"""Author and bake original tiled materials from preserved paint sources and shader fields."""
from pathlib import Path
import bpy,json
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent.parent
ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0';SRC=OUT/'sources'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=1;scene.render.threads_mode='FIXED';scene.render.threads=4
scene.render.bake.margin=0;scene.view_settings.view_transform='Standard'
bpy.ops.mesh.primitive_plane_add(size=2);ob=bpy.context.object
def socket(value):return hasattr(value,'node')
for folder,stem,kind in [('Terraces','Terrace','masonry'),('Terraces','Footing','rough'),('Roads','RoadPaved','paving'),('Roads','RoadSteps','steps'),('Roads','RoadEarth','earth'),('Stages','MarkedOutline','earth')]:
    m=bpy.data.materials.new(stem+' authored surface');m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;n.clear()
    def calc(op,a,b=0):
        node=n.new('ShaderNodeMath');node.operation=op
        for i,v in enumerate([a,b]):
            if socket(v):l.new(v,node.inputs[i])
            else:node.inputs[i].default_value=v
        return node.outputs[0]
    def vector(x,y,z=0):
        node=n.new('ShaderNodeCombineXYZ')
        for i,v in enumerate([x,y,z]):
            if socket(v):l.new(v,node.inputs[i])
            else:node.inputs[i].default_value=v
        return node.outputs[0]
    def mix(a,b,f):
        node=n.new('ShaderNodeMixRGB');node.blend_type='MIX'
        for i,v in enumerate([f,a,b]):
            if socket(v):l.new(v,node.inputs[i])
            else:node.inputs[i].default_value=v
        return node.outputs[0]
    def ramp(value,lo,hi):
        node=n.new('ShaderNodeMapRange');node.clamp=True;node.interpolation_type='SMOOTHERSTEP';l.new(value,node.inputs['Value']);node.inputs['From Min'].default_value=lo;node.inputs['From Max'].default_value=hi
        return node.outputs[0]
    texco=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');l.new(texco.outputs['UV'],sep.inputs[0]);u,v=sep.outputs[0],sep.outputs[1]
    # Mirrored periodic sample coordinates; no source-image cropping or repainting.
    mu=calc('PINGPONG',calc('MULTIPLY',u,2),1);mv=calc('PINGPONG',calc('MULTIPLY',v,2),1)
    paint=n.new('ShaderNodeTexImage');paint.image=bpy.data.images.load(str(SRC/('material-atlas-paint.png' if kind=='earth' else 'stone-paint.png')),check_existing=True)
    if kind=='earth':l.new(vector(calc('ADD',calc('MULTIPLY',mu,.24),.755),calc('ADD',calc('MULTIPLY',mv,.48),.01)),paint.inputs['Vector'])
    else:l.new(vector(mu,mv),paint.inputs['Vector'])
    noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=110;noise.inputs['Detail'].default_value=3.8;l.new(vector(mu,mv),noise.inputs['Vector'])
    edge=calc('MINIMUM',calc('MINIMUM',u,calc('SUBTRACT',1,u)),calc('MINIMUM',v,calc('SUBTRACT',1,v)))
    safe=ramp(edge,.002,.012)
    if kind!='earth':
        cx,cy=(6,5) if kind=='rough' else (6,4) if kind=='paving' else (5,4) if kind=='steps' else (7,5)
        yy=calc('MULTIPLY',v,cy);row=calc('FLOOR',yy);shift=calc('MULTIPLY',calc('MODULO',row,2),.5)
        xx=calc('ADD',calc('MULTIPLY',u,cx),shift)
        fx=calc('FRACT',xx);fy=calc('FRACT',yy)
        dist=calc('MINIMUM',calc('MINIMUM',fx,calc('SUBTRACT',1,fx)),calc('MINIMUM',fy,calc('SUBTRACT',1,fy)))
        if kind=='rough':dist=calc('ADD',dist,calc('MULTIPLY',calc('SUBTRACT',noise.outputs['Fac'],.5),.04))
        mortar=ramp(dist,.014,.05 if kind=='rough' else .032)
        cell=n.new('ShaderNodeTexWhiteNoise');l.new(vector(calc('FLOOR',xx),row),cell.inputs[0])
        tone=mix((.52,.48,.40,1),(1,1,.97,1),cell.outputs['Value'])
        mul=n.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.38;l.new(paint.outputs['Color'],mul.inputs[1]);l.new(tone,mul.inputs[2])
        colour=mix((.12,.112,.09,1),mul.outputs[0],mortar)
        height=calc('ADD',calc('MULTIPLY',mortar,.7),calc('MULTIPLY',noise.outputs['Fac'],.045))
        border=(.12,.112,.09,1)
    else:
        colour=paint.outputs['Color'];height=calc('MULTIPLY',noise.outputs['Fac'],.12);border=(.28,.19,.105,1)
    colour=mix(border,colour,safe);height=calc('MULTIPLY',height,safe)
    alpha=1
    if stem in ['RoadEarth','RoadPaved']:
        alpha=ramp(calc('MINIMUM',v,calc('SUBTRACT',1,v)),.012,.123)
    emission=n.new('ShaderNodeEmission');l.new(colour,emission.inputs[0])
    output=n.new('ShaderNodeOutputMaterial');l.new(emission.outputs[0],output.inputs[0])
    target=n.new('ShaderNodeTexImage');ob.data.materials.clear();ob.data.materials.append(m);n.active=target
    d=bpy.data.images.new(stem+' colour',1024,1024,alpha=stem in ['RoadEarth','RoadPaved']);target.image=d
    bpy.ops.object.bake(type='EMIT')
    # Alpha is another authored shader field, baked separately and assigned to the colour target.
    if socket(alpha):
        mask=bpy.data.images.new(stem+' edge opacity',1024,1024,alpha=False);target.image=mask;l.new(alpha,emission.inputs[0]);bpy.ops.object.bake(type='EMIT')
        import numpy as np
        pixels=np.empty(1024*1024*4,dtype=np.float32);maskpix=np.empty_like(pixels);d.pixels.foreach_get(pixels);mask.pixels.foreach_get(maskpix)
        pixels[3::4]=maskpix[0::4];d.pixels.foreach_set(pixels)
    d.filepath_raw=str(ART/folder/('T_'+stem+'_D.png'));d.file_format='PNG';d.save()
    normal=bpy.data.images.new(stem+' normal',1024,1024,alpha=False);normal.colorspace_settings.name='Non-Color';target.image=normal
    bs=n.new('ShaderNodeBsdfPrincipled');bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.5;bump.inputs['Distance'].default_value=.035
    l.new(height,bump.inputs['Height']);l.new(bump.outputs[0],bs.inputs['Normal']);l.new(bs.outputs[0],output.inputs[0]);bpy.ops.object.bake(type='NORMAL')
    normal.filepath_raw=str(ART/folder/('T_'+stem+'_N.png'));normal.file_format='PNG';normal.save()
    print('BAKED',stem,flush=True)
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'surface-material-authoring.blend'));bpy.ops.file.make_paths_relative();bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'surface-material-authoring.blend'))
