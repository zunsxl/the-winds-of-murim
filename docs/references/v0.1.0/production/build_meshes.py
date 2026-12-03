"""Original static environment models. Run with Blender --background --python.

Exports one triangulated, single-material mesh per binary FBX, in centimetres,
Z-up, with normals and UV0. No rig, animation, lights or cameras are exported.
"""
from pathlib import Path
import math,random,json
import bpy
from mathutils import Vector,noise

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=ROOT/'ArtSource/v0.1.0'
REPORT=[]

def reset():
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system='METRIC'
    bpy.context.scene.unit_settings.scale_length=.01

def material(name,image_path,masked=False):
    m=bpy.data.materials.new(name);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=.85
    tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(image_path),check_existing=True)
    m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    if masked:m.node_tree.links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
    m.diffuse_color=(.25,.34,.16,1) if masked else (.42,.41,.37,1)
    return m

class Mesh:
    def __init__(self):self.verts=[];self.faces=[];self.uv=[]
    def triangle(self,a,b,c,ua,ub,uc):self.faces.append((a,b,c));self.uv.append((ua,ub,uc))
    def quad(self,points,uv):
        i=len(self.verts);self.verts.extend(tuple(v) for v in points)
        self.triangle(i,i+1,i+2,*uv[:3]);self.triangle(i,i+2,i+3,uv[0],uv[2],uv[3])
    def limb(self,points,radii,sides=7):
        points=[Vector(p) for p in points];start=len(self.verts)
        for j,(p,r) in enumerate(zip(points,radii)):
            direction=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
            helper=Vector((0,0,1)) if abs(direction.z)<.9 else Vector((1,0,0))
            u=direction.cross(helper).normalized();v=direction.cross(u).normalized()
            for k in range(sides):
                a=k*2*math.pi/sides
                self.verts.append(tuple(p+r*(u*math.cos(a)+v*math.sin(a))))
        for j in range(len(points)-1):
            for k in range(sides):
                ids=[start+j*sides+k,start+j*sides+(k+1)%sides,start+(j+1)*sides+(k+1)%sides,start+(j+1)*sides+k]
                us=[(.015+.47*k/sides,j/(len(points)-1)),(.015+.47*(k+1)/sides,j/(len(points)-1)),
                    (.015+.47*(k+1)/sides,(j+1)/(len(points)-1)),(.015+.47*k/sides,(j+1)/(len(points)-1))]
                self.triangle(ids[0],ids[1],ids[2],us[0],us[1],us[2]);self.triangle(ids[0],ids[2],ids[3],us[0],us[2],us[3])
        # Closed trunk/branch ends; no open tube silhouettes in winter.
        for j in [0,len(points)-1]:
            centre=len(self.verts);self.verts.append(tuple(points[j]))
            for k in range(sides):
                a=start+j*sides+k;b=start+j*sides+(k+1)%sides
                if j==0:self.triangle(centre,b,a,(.25,.5),(.2,.5),(.3,.5))
                else:self.triangle(centre,a,b,(.25,.5),(.3,.5),(.2,.5))
    def card(self,centre,direction,width,length,rng,tree=True):
        centre=Vector(centre);v=Vector(direction).normalized()
        helper=Vector((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(.2,1)))
        u=v.cross(helper).normalized()*width/2;v*=length/2
        # A slight twist prevents uniform flat canopy reflections.
        n=u.cross(v).normalized()*length*.025
        uv=[(.505,.01),(.995,.01),(.995,.99),(.505,.99)] if tree else [(0,0),(1,0),(1,1),(0,1)]
        self.quad([centre-u-v,centre+u-v,centre+u+v+n,centre-u+v-n],uv)
    def object(self,name):
        data=bpy.data.meshes.new(name);data.from_pydata(self.verts,[],self.faces);data.update()
        layer=data.uv_layers.new(name='UVMap')
        for poly,uv in zip(data.polygons,self.uv):
            poly.use_smooth=True
            for loop,coord in zip(poly.loop_indices,uv):layer.data[loop].uv=coord
        obj=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(obj)
        return obj

def export(obj,folder,name,height_m=None,radius_m=None,preserve_origin=False):
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
    if height_m is not None:
        zs=[v.co.z for v in obj.data.vertices];z0=min(zs);scale=height_m/(max(zs)-z0)
        for v in obj.data.vertices:v.co.z=(v.co.z-z0)*scale
    if not preserve_origin:
        xs=[v.co.x for v in obj.data.vertices];ys=[v.co.y for v in obj.data.vertices]
        centre=Vector(((min(xs)+max(xs))/2,(min(ys)+max(ys))/2,0))
        for v in obj.data.vertices:v.co-=centre
    if radius_m:
        actual=max(math.hypot(v.co.x,v.co.y) for v in obj.data.vertices)
        factor=min(1,radius_m*.985/actual)
        for v in obj.data.vertices:v.co.x*=factor;v.co.y*=factor
    for v in obj.data.vertices:v.co*=100
    obj.data.update()
    dst=ART/folder/(name+'.fbx');dst.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(dst),use_selection=True,object_types={'MESH'},
        axis_forward='Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        use_mesh_modifiers=True,mesh_smooth_type='OFF',use_tspace=False,
        add_leaf_bones=False,bake_anim=False,path_mode='STRIP',embed_textures=False)
    zs=[v.co.z/100 for v in obj.data.vertices]
    REPORT.append({'path':str(dst.relative_to(ROOT)),'vertices':len(obj.data.vertices),
                   'triangles':len(obj.data.polygons),'min_z_m':min(zs),'max_z_m':max(zs),
                   'radius_m':max(math.hypot(v.co.x,v.co.y)/100 for v in obj.data.vertices),
                   'material_slots':len(obj.data.materials),'uv_layers':len(obj.data.uv_layers)})
    print(name,REPORT[-1],flush=True)

def rocks():
    for kind,height,subdiv in [('CliffFace',30,5),('Outcrop',8,5),('Boulder',2,4)]:
        for variant in ['A','B']:
            reset();bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv,radius=1)
            obj=bpy.context.object;obj.name=f'SM_{kind}_{variant}'
            offset=Vector((1.3,4.8,2.4)) if variant=='A' else Vector((8.7,2.2,5.1))
            for v in obj.data.vertices:
                p=v.co.copy()
                if kind!='Boulder':
                    # Weathered, jointed rock masses rather than scaled spheres.
                    cube=p/max(abs(c) for c in p)
                    p=p.lerp(cube,.72 if kind=='CliffFace' else .48)
                n=noise.fractal(p*3+offset,1,2,4)
                strata=math.sin(p.z*14+noise.noise(p*2+offset)*2)*.035
                p*=1+n*.19+strata
                if kind=='CliffFace':p.x*=1.4;p.y*=.40;p.z*=1.0
                elif kind=='Outcrop':p.x*=1.2;p.y*=.8;p.z*=.8
                else:p.x*=1.25;p.y*=.9;p.z*=.7
                v.co=p
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.012)
            bpy.ops.object.mode_set(mode='OBJECT')
            for p in obj.data.polygons:p.use_smooth=True
            obj.data.materials.append(material(kind,ART/'Rock'/f'T_{kind}_D.png'))
            # Set the requested dimensions before final normalization.
            z=max(v.co.z for v in obj.data.vertices)-min(v.co.z for v in obj.data.vertices)
            for v in obj.data.vertices:v.co*=height/z
            export(obj,'Rock',obj.name,height)

def tree(kind,variant,height,radius):
    reset();rng=random.Random(f'{kind}-{variant}-murim');m=Mesh()
    h=height;pine=kind=='Pine'
    # Distinct silhouettes: upright rounded gold, spreading red, low blossom,
    # and tiered conical pine. Branches remain visible in winter atlases.
    lean={'Gold':.035,'Red':.085,'Blossom':.10,'Pine':.025}[kind]
    trunk=[];radii=[]
    for i in range(17):
        t=i/16
        trunk.append(Vector((math.sin(t*2.4)*h*lean,math.sin(t*3)*h*lean*.5,t*h*.94)))
        radii.append(max(.025,h*(.026*(1-t)**1.4+.001)))
    m.limb(trunk,radii,10)
    count={'Pine':48,'Gold':42,'Red':36,'Blossom':30}[kind]
    for i in range(count):
        t=(.22+.72*(i//6)/7) if pine else .31+.64*i/(count-1)
        angle=(i%6)*2*math.pi/6+(i//6)*.53 if pine else i*2.399+rng.uniform(-.35,.35)
        if kind=='Blossom':angle=(i%3)*2*math.pi/3+rng.uniform(-.40,.40)
        start=Vector((math.sin(t*2.4)*h*lean,math.sin(t*3)*h*lean*.5,t*h*.94))
        if pine:reach=radius*(1-t)**.8*1.50
        else:
            crown=math.sqrt(max(.015,1-((t-.58)/.40)**2))
            reach=radius*crown*rng.uniform(.70,.88)
            if kind=='Red':reach*=.85+.25*math.cos(3*angle+.3)
            if kind=='Blossom':reach*=.88
        direction=Vector((math.cos(angle),math.sin(angle),.09 if pine else .36))
        end=start+direction*reach
        points=[start,start+direction*reach*.3+Vector((0,0,-.15)),start+direction*reach*.7,end]
        m.limb(points,[h*.009*(1-t),h*.007*(1-t),h*.004*(1-t),.018],5 if pine else 6)
        for j in range(3):
            f=.25+j*.32;origin=start+(end-start)*f
            a=angle+(-1 if j%2 else 1)*rng.uniform(.45,.85)
            length=reach*rng.uniform(.38,.60)
            tip=origin+Vector((math.cos(a)*length,math.sin(a)*length,length*(.1 if pine else .5)))
            m.limb([origin,origin*.45+tip*.55+Vector((0,0,.12)),tip],[.075 if not pine else .045,.035,.009],4 if pine else 5)
            for k in range(4):
                a2=a+rng.uniform(-.9,.9);o=origin.lerp(tip,.16+.25*k)
                end2=o+Vector((math.cos(a2)*length*.42,math.sin(a2)*length*.42,length*.20))
                m.limb([o,o.lerp(end2,.55),end2],[.025,.014,.004],3 if pine else 4)
                for leafnum in range(9 if not pine else 10):
                    c=o.lerp(end2,rng.uniform(.35,1.15))+Vector((rng.uniform(-.3,.3),rng.uniform(-.3,.3),rng.uniform(-.2,.25)))
                    d=Vector((math.cos(a2+rng.uniform(-1,1)),math.sin(a2+rng.uniform(-1,1)),rng.uniform(.2,.85)))
                    length_card=(1.35 if pine else 1.55)*(h/18)**.45*rng.uniform(.7,1.2)
                    m.card(c,d,length_card*.70,length_card,rng)
    if kind=='Gold':
        # An oval crown contrasts with the red tree's broad three-lobed canopy.
        m.verts=[(x,y*.72,z) for x,y,z in m.verts]
    obj=m.object(f'SM_Tree{kind}_{variant}')
    texture=f'T_Tree{kind}_D.png' if pine else f'T_Tree{kind}_Summer_D.png'
    obj.data.materials.append(material(kind,ART/'Trees'/texture,True))
    export(obj,'Trees',obj.name,height,radius)

def undergrowth():
    for kind,height,cards,radius in [('TallGrass',.9,30,.75),('Shrub',1.6,100,.8),('Wildflower',.5,20,.75),('Reed',2,40,.65)]:
        reset();m=Mesh();rng=random.Random(kind)
        for i in range(cards):
            angle=rng.random()*2*math.pi;r=math.sqrt(rng.random())*radius*.7
            base=Vector((math.cos(angle)*r,math.sin(angle)*r,0))
            ch=height*rng.uniform(.55,1);w=ch*(.35 if kind!='Shrub' else .65)
            a=rng.random()*math.pi;side=Vector((math.cos(a),math.sin(a),0))*w/2
            tip=base+Vector((math.cos(angle)*ch*.22,math.sin(angle)*ch*.22,ch))
            m.quad([base-side,base+side,tip+side*.8,tip-side*.8],[(0,0),(1,0),(1,1),(0,1)])
        obj=m.object('SM_'+kind)
        obj.data.materials.append(material(kind,ART/'Undergrowth'/f'T_{kind}_Summer_D.png',True))
        export(obj,'Undergrowth',obj.name,height,radius)

def ranges():
    reset();m=Mesh();segments=640
    # Keep the exported float32 vertices inside the strict radius cap; one
    # centimetre of clearance avoids a sub-millimetre rounding overshoot.
    radii=[3600,3800]+[4200+i*(15999.99-4200)/58 for i in range(59)]
    peaks=[]
    for k in range(segments+1):
        a=2*math.pi*k/segments
        peaks.append(1750+110*math.sin(5*a)+70*math.cos(11*a)+45*math.sin(23*a))
    lo=min(peaks);hi=max(peaks);peaks=[1550+(p-lo)/(hi-lo)*450 for p in peaks]
    for j,r in enumerate(radii):
        for k in range(segments+1):
            a=2*math.pi*k/segments
            if j==0:z=-30
            elif j==1:z=80
            else:
                t=min(1,max(0,(r-3800)/(15000-3800)))
                z=80+(peaks[k]-80)*t**1.45
                z+=math.sin(a*17+r/750)*min(45,(r-3800)/35)*(1-t)
                z=max(80,z)
            m.verts.append((math.cos(a)*r,math.sin(a)*r,z))
    stride=segments+1
    for j in range(len(radii)-1):
        for k in range(segments):
            ids=[j*stride+k,j*stride+k+1,(j+1)*stride+k+1,(j+1)*stride+k]
            uv=[(k/segments,j/(len(radii)-1)),((k+1)/segments,j/(len(radii)-1)),
                ((k+1)/segments,(j+1)/(len(radii)-1)),(k/segments,(j+1)/(len(radii)-1))]
            m.triangle(ids[0],ids[2],ids[1],uv[0],uv[2],uv[1]);m.triangle(ids[0],ids[3],ids[2],uv[0],uv[3],uv[2])
    obj=m.object('SM_DistantRanges')
    obj.data.materials.append(material('DistantRanges',ART/'Ranges'/'T_DistantRanges_Summer_D.png'))
    export(obj,'Ranges',obj.name,preserve_origin=True)

if __name__=='__main__':
    rocks()
    for kind,h,r in [('Gold',18,7),('Red',16,6),('Blossom',9,5),('Pine',20,4)]:
        for variant in ['A','B']:tree(kind,variant,h,r)
    undergrowth();ranges()
    (HERE/'mesh-export.json').write_text(json.dumps(REPORT,indent=2)+'\n')
