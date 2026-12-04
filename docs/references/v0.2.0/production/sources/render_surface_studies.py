from pathlib import Path
source=Path(__file__).with_name('render_final.py').read_text()
exec(source[:source.index("village=['Dwelling_A'")])
def surface_material(folder,stem):
    m=bpy.data.materials.new(stem+' gallery study');m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.82
    for suffix in ['D','N']:
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(ART/folder/('T_'+stem+'_'+suffix+'.png')))
        if suffix=='D':l.new(t.outputs['Color'],bs.inputs['Base Color']);l.new(t.outputs['Alpha'],bs.inputs['Alpha'])
        else:
            t.image.colorspace_settings.name='Non-Color';nn=n.new('ShaderNodeNormalMap');nn.inputs['Strength'].default_value=.6;l.new(t.outputs['Color'],nn.inputs['Color']);l.new(nn.outputs[0],bs.inputs['Normal'])
    return m
names=[]
for folder,stem in [('Terraces','Terrace'),('Terraces','Footing'),('Roads','RoadEarth'),('Roads','RoadPaved'),('Roads','RoadSteps'),('Stages','MarkedOutline')]:
    mat=surface_material(folder,stem)
    if folder=='Terraces':
        bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,1));ob=bpy.context.object;ob.scale=(4,5,2)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        bevel=ob.modifiers.new('Presentation block bevel','BEVEL');bevel.width=.045;bevel.segments=2;bpy.context.view_layer.objects.active=ob;bpy.ops.object.modifier_apply(modifier=bevel.name)
    elif stem=='RoadSteps':
        steps=[]
        for i in range(6):
            bpy.ops.mesh.primitive_cube_add(size=1,location=(-2.5+i,0,(i+1)*.12));part=bpy.context.object;part.scale=(1,4,(i+1)*.24);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);steps.append(part)
        bpy.ops.object.select_all(action='DESELECT')
        for part in steps:part.select_set(True)
        bpy.context.view_layer.objects.active=steps[0];bpy.ops.object.join();ob=bpy.context.object
        # Preserve the shape while placing its source origin at the presentation origin.
        scene.cursor.location=(0,0,0);bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    else:
        bpy.ops.mesh.primitive_plane_add(size=2,location=(0,0,.025));ob=bpy.context.object;ob.scale=(3,2,1);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        for loop in ob.data.uv_layers[0].data:loop.uv.x*=2
    if folder=='Terraces' or stem=='RoadSteps':
        uv=ob.data.uv_layers[0]
        for face in ob.data.polygons:
            normal=face.normal;axis=max(range(3),key=lambda i:abs(normal[i]));a,b=[i for i in range(3) if i!=axis]
            for loopid in face.loop_indices:
                point=ob.data.vertices[ob.data.loops[loopid].vertex_index].co
                uv.data[loopid].uv=(point[a]/3+.5,point[b]/3+.5)
    ob.name='Study_'+stem;ob.data.materials.append(mat);ob.hide_render=True;names.append(ob.name)
render(names,'surface-material-studies.png',spacing=8,cols=3)
print('SURFACE_STUDIES_COMPLETE')
