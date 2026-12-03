"""Naturalistic geometry revision; original botanical forms and CC0 rock scans.

Run after source_fidelity_assets.py and the baseline source build. No image
content is edited here. The production texture preparation is a separate step.
"""
from pathlib import Path
import runpy,random,math,json,sys
import bpy
import bmesh
from mathutils import Vector
from PIL import Image
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=runpy.run_path(str(HERE/'build_meshes.py'))
Mesh=BASE['Mesh'];reset=BASE['reset'];export=BASE['export'];material=BASE['material'];ART=BASE['ART']
LIB=HERE/'fidelity-candidates/library'

def path(a,b,bend,rng,steps=5):
    a=Vector(a);b=Vector(b);v=b-a
    side=Vector((-v.y,v.x,0)).normalized()*v.length*rng.uniform(-.12,.12)
    return [a.lerp(b,t)+Vector((0,0,-math.sin(math.pi*t)*bend))+side*math.sin(math.pi*t) for t in [i/(steps-1) for i in range(steps)]]

def along(points,f):
    value=max(0,min(1,f))*(len(points)-1);index=min(len(points)-2,int(value))
    return points[index].lerp(points[index+1],value-index)

def trees():
    for kind,h,r in [('Gold',18,7),('Red',16,6),('Blossom',9,5),('Pine',20,4)]:
        for variant in ['A','B']:
            reset();rng=random.Random(f'fidelity-{kind}-{variant}');m=Mesh();pine=kind=='Pine'
            lean=Vector((h*rng.uniform(-.04,.06),h*rng.uniform(-.025,.035),0))
            trunk_top=h*(.99 if pine else .55)
            trunk=[lean*(i/10)**1.2+Vector((math.sin(i*.38)*h*.008,0,trunk_top*i/10)) for i in range(11)]
            trunk_r=[h*.025*(1-i/11)**1.25+.012 for i in range(11)]
            m.limb(trunk,trunk_r,10)
            if pine:
                # Uneven whorls and gently sagging limbs, with naturally smaller
                # branch lengths and needle clusters toward the leader.
                n=43
                for i in range(n):
                    t=.20+.72*(i+rng.uniform(-.35,.35))/(n-1);a=i*2.399+rng.uniform(-.45,.45)
                    o=lean*t+Vector((0,0,h*t));reach=r*(1-t)**.8*rng.uniform(.95,1.5)
                    e=o+Vector((math.cos(a)*reach,math.sin(a)*reach,rng.uniform(-.35,.25)))
                    parent=path(o,e,.35,rng)
                    m.limb(parent,[.10*(1-t),.07*(1-t),.045*(1-t),.02,.008],5)
                    for j in range(5):
                        origin=along(parent,.25+j*.17);aa=a+(-1 if j%2 else 1)*rng.uniform(.45,1.1)
                        tip=origin+Vector((math.cos(aa)*reach*.45,math.sin(aa)*reach*.45,rng.uniform(.05,.35)))
                        twig=path(origin,tip,.10,rng,3);m.limb(twig,[.035,.018,.004],4)
                        for q in range(13):
                            direction=Vector((math.cos(aa+rng.uniform(-.6,.6)),math.sin(aa+rng.uniform(-.6,.6)),rng.uniform(.15,.6)))
                            length=rng.uniform(.75,1.4)
                            c=along(twig,rng.uniform(.15,1))+direction.normalized()*length*.5
                            m.card(c,direction,length*.6,length,rng)
            else:
                # Three uneven scaffold forks, then irregular terminal clusters.
                # Neither branch height nor crown topology follows a ladder.
                forks=[]
                offset=rng.uniform(0,2*math.pi)
                for j in range(3):
                    a=offset+j*2*math.pi/3+rng.uniform(-.25,.25)
                    start=trunk[4+j];end=Vector((math.cos(a)*r*.44,math.sin(a)*r*.44,h*rng.uniform(.68,.86)))+lean
                    pts=path(start,end,h*.05,rng,6)
                    rad=h*.014*rng.uniform(.85,1.1)
                    m.limb(pts,[rad*(1-i/6)**1.4+.009 for i in range(6)],8);forks.append(pts)
                count=65 if kind!='Blossom' else 54
                for i in range(count):
                    a=rng.uniform(0,2*math.pi)
                    if kind=='Blossom' and i%4:a=offset+(i%3)*2*math.pi/3+rng.uniform(-.85,.85)
                    t=rng.uniform(-.7,1)
                    radial=math.sqrt(max(.05,1-t*t))*rng.uniform(.55,1)*r*.83
                    if kind=='Red':radial*=.88+.19*math.cos(3*a+.4)
                    x=math.cos(a)*radial;y=math.sin(a)*radial*(.72 if kind=='Gold' else 1)
                    z=h*(.66+t*(.24 if kind=='Gold' else .20))
                    if i%5==0:
                        # Upper/internal growth closes the previously empty
                        # centre without turning the entire crown into a ball.
                        x*=.30;y*=.30;z=h*rng.uniform(.79,.93)
                    end=Vector((x,y,z))+lean*.6
                    fork=min(forks,key=lambda f:(f[-1]-end).length)
                    start=fork[rng.choice([2,3,4])]
                    primary=path(start,end,h*.035,rng,5)
                    m.limb(primary,[.11,.075,.045,.022,.007],6)
                    for j in range(5):
                        o=along(primary,.50+j*.11)
                        aa=a+rng.uniform(-1.25,1.25);length=rng.uniform(.45,1.15)*(h/18)**.4
                        tip=o+Vector((math.cos(aa)*length,math.sin(aa)*length,rng.uniform(-.2,.5)))
                        twig=path(o,tip,.08,rng,3);m.limb(twig,[.028,.015,.003],4)
                        for q in range(10):
                            direction=Vector((math.cos(aa+rng.uniform(-.8,.8)),math.sin(aa+rng.uniform(-.8,.8)),rng.uniform(.1,.9)))
                            size=rng.uniform(.85,1.5)*(h/18)**.4
                            c=along(twig,rng.uniform(.15,1))+direction.normalized()*size*.5
                            m.card(c,direction,size*.65,size,rng)
            obj=m.object(f'SM_Tree{kind}_{variant}')
            tex=f'T_Tree{kind}_D.png' if pine else f'T_Tree{kind}_Summer_D.png'
            obj.data.materials.append(material(kind,ART/'Trees'/tex,True));export(obj,'Trees',obj.name,h,r)

def undergrowth():
    for kind,h,budget,r in [('TallGrass',.9,60,.75),('Shrub',1.6,400,.80),('Wildflower',.5,40,.75),('Reed',2,80,.65)]:
        reset();rng=random.Random('fidelity-'+kind);m=Mesh()
        if kind=='Shrub':
            # 398 triangles: a rooted woody scaffold and 85 attached sprays.
            # The earlier card-only bush floated above its empty mesh bounds.
            m.limb([(0,0,0),(.035,0,.38),(0,.025,.82)],[.032,.023,.009],6)
            branches=[]
            for i in range(8):
                a=i*2.399+rng.uniform(-.35,.35);start=Vector((0,0,rng.uniform(.16,.60)))
                end=Vector((math.cos(a)*r*.68,math.sin(a)*r*.68,rng.uniform(.55,1.1)))
                points=path(start,end,.06,rng,3);m.limb(points,[.017,.010,.003],4);branches.append(points)
            stem_triangles=len(m.uv)
            prepared=HERE/'fidelity-candidates/prepared/Undergrowth/T_Shrub_Summer_D.png'
            a=np.asarray(Image.open(prepared));yy,xx=np.where((a[...,3]>250)&(np.indices(a.shape[:2])[0]>a.shape[0]*.80))
            p=len(xx)//2;u=(xx[p]+.5)/a.shape[1];v=1-(yy[p]+.5)/a.shape[0]
            m.uv=[((u-.0001,v-.0001),(u+.0001,v-.0001),(u,v+.0001)) for _ in m.uv]
            for i in range(85):
                branch=branches[i%8];root=along(branch,rng.uniform(.25,1));direction=(branch[-1]-branch[0]).normalized()+Vector((rng.uniform(-.3,.3),rng.uniform(-.3,.3),.5))
                size=rng.uniform(.35,.70);m.card(root+direction.normalized()*size*.5,direction,size*.65,size,rng,False)
        else:
            count=budget//4
            for i in range(count):
                a=rng.uniform(0,2*math.pi);rad=math.sqrt(rng.random())*r*.70
                base=Vector((math.cos(a)*rad,math.sin(a)*rad,0))
                ch=h*rng.uniform(.6,1);width=ch*(1.3 if kind=='TallGrass' else .25 if kind=='Reed' else .45)
                facing=rng.random()*math.pi;side=Vector((math.cos(facing),math.sin(facing),0))*width*.5
                bend=Vector((math.cos(a),math.sin(a),0))*ch*rng.uniform(.10,.35)
                centres=[base,base+Vector((0,0,ch*.55))+bend*.20,base+Vector((0,0,ch))+bend]
                for j in range(2):
                    # Four triangles per bent card; exact budget retained.
                    s0=side*(1-j*.12);s1=side*(1-(j+1)*.12)
                    m.quad([centres[j]-s0,centres[j]+s0,centres[j+1]+s1,centres[j+1]-s1],[(0,j/2),(1,j/2),(1,(j+1)/2),(0,(j+1)/2)])
        prepared=HERE/'fidelity-candidates/prepared/Undergrowth'/f'T_{kind}_Summer_D.png'
        if prepared.exists():
            a=np.asarray(Image.open(prepared));yy,xx=np.where(a[...,3]>=128)
            u0=min(xx)/a.shape[1];u1=(max(xx)+1)/a.shape[1]
            v0=1-(max(yy)+1)/a.shape[0];v1=1-min(yy)/a.shape[0]
            start=stem_triangles if kind=='Shrub' else 0
            m.uv=m.uv[:start]+[tuple((u0+u*(u1-u0),v0+v*(v1-v0)) for u,v in tri) for tri in m.uv[start:]]
        obj=m.object('SM_'+kind);obj.data.materials.append(material(kind,ART/'Undergrowth'/f'T_{kind}_Summer_D.png',True))
        export(obj,'Undergrowth',obj.name,h,r)

def rocks():
    for kind,asset,h,limit,size in [('CliffFace','boulder_01',30,60000,'2k'),('Outcrop','rock_09',8,30000,'2k'),('Boulder','rock_07',2,8000,'1k')]:
        for variant in ['A','B']:
            reset();bpy.ops.import_scene.fbx(filepath=str(LIB/f'{asset}_fbx_{size}.fbx'),use_anim=False)
            meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
            # Library FBXs include overlapping LOD meshes. Retain exactly the
            # highest-detail source before budget reduction; never join LODs.
            best=max(meshes,key=lambda o:len(o.data.polygons))
            for ob in meshes:
                if ob!=best:bpy.data.objects.remove(ob,do_unlink=True)
            meshes=[best]
            bpy.ops.object.select_all(action='DESELECT')
            for ob in meshes:ob.select_set(True)
            bpy.context.view_layer.objects.active=meshes[0];obj=meshes[0]
            bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
            if kind=='CliffFace':
                for v in obj.data.vertices:v.co.x*=.80;v.co.y*=.60
            mod=obj.modifiers.new('Contract triangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=mod.name)
            if len(obj.data.polygons)>limit:
                mod=obj.modifiers.new('Contract budget','DECIMATE');mod.ratio=limit*.92/len(obj.data.polygons);mod.use_collapse_triangulate=True
                bpy.ops.object.modifier_apply(modifier=mod.name)
                mod=obj.modifiers.new('Final triangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=mod.name)
            # Moderate geometric variation preserves each scan's texture UVs.
            if variant=='B':
                a=.63
                for v in obj.data.vertices:
                    x,y,z=v.co;v.co=(x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a),z)
                    v.co.x*=.88;v.co.y*=1.08
            zrange=max(v.co.z for v in obj.data.vertices)-min(v.co.z for v in obj.data.vertices)
            for v in obj.data.vertices:v.co*=h/zrange
            obj.name=f'SM_{kind}_{variant}';obj.data.materials.clear()
            texture=HERE/'fidelity-candidates/prepared/Rock'/f'T_{kind}_D.png'
            obj.data.materials.append(material(kind,texture if texture.exists() else LIB/f'{asset}_Diffuse_{size}.png'))
            for face in obj.data.polygons:
                face.material_index=0;face.use_smooth=True
            # Recompute split normals after form changes and decimation;
            # imported custom normals describe the undeformed scan topology.
            obj.data.normals_split_custom_set([(0,0,0)]*len(obj.data.loops))
            assert len(obj.data.polygons)<=limit,(kind,len(obj.data.polygons),limit)
            bm=bmesh.new();bm.from_mesh(obj.data)
            assert not any(e.is_boundary for e in bm.edges),(kind,'unclosed scan boundary')
            bm.free()
            export(obj,'Rock',obj.name,h)

def ranges():
    reset();m=Mesh();segments=640;radii=[3600,3800]+[4200+i*(15999.99-4200)/58 for i in range(59)]
    rng=random.Random('eroded-range-massifs')
    # Independent, unequally spaced massifs. Asymmetric shoulders and nested
    # smaller spurs avoid the repeated triangular-wave peak profile.
    def field(count):
        features=[(rng.uniform(0,2*math.pi),rng.uniform(.035,.23),rng.uniform(.45,1),rng.uniform(.55,1.8)) for _ in range(count)]
        def value(a):
            total=0
            for centre,width,amplitude,skew in features:
                d=(a-centre+math.pi)%(2*math.pi)-math.pi
                shoulder=width*(skew if d<0 else 1/skew)
                total+=amplitude*math.exp(-abs(d/shoulder)**1.45)
            return total
        samples=[value(k*2*math.pi/segments) for k in range(segments+1)]
        lo=min(samples);span=max(samples)-lo
        return [(v-lo)/span for v in samples]
    far_shape=field(49);middle_shape=field(37);near_shape=field(29);bends=field(17)
    raw=[.80*far_shape[k]+.20*middle_shape[k] for k in range(segments+1)]
    lo=min(raw);hi=max(raw);peaks=[1550+450*(v-lo)/(hi-lo) for v in raw]
    for j,r in enumerate(radii):
        for k in range(segments+1):
            a=2*math.pi*k/segments
            if j==0:z=-30
            elif j==1:z=80
            else:
                t=(r-3800)/(15999.99-3800);floor=80+300*t**1.2
                c1=5700+2400*bends[k]+700*near_shape[k]
                c2=8500+3200*near_shape[k]+600*middle_shape[k]
                c3=13700+1800*middle_shape[k]
                first=floor+(180+610*near_shape[k])*math.exp(-abs((r-c1)/(600+1050*middle_shape[k]))**1.65)
                middle=floor+(350+800*middle_shape[k])*math.exp(-abs((r-c2)/(800+950*bends[k]))**1.55)
                far=floor+(peaks[k]-floor)*math.exp(-abs((r-c3)/(1100+1000*near_shape[k]))**1.7)
                z=max(floor,first,middle,far)
                # The outer skyline remains a closed 1,550–2,000 m envelope;
                # recessed gullies and staggered inner ridges add real depth.
                if r>=14500:
                    q=min(1,(r-14500)/(15999.99-14500));z=max(z,80+(peaks[k]-80)*q)
                z=min(2000,max(80,z))
            m.verts.append((math.cos(a)*r,math.sin(a)*r,z))
    stride=segments+1
    for j in range(len(radii)-1):
        for k in range(segments):
            ids=[j*stride+k,j*stride+k+1,(j+1)*stride+k+1,(j+1)*stride+k]
            uv=[(k/segments,j/60),((k+1)/segments,j/60),((k+1)/segments,(j+1)/60),(k/segments,(j+1)/60)]
            m.triangle(ids[0],ids[2],ids[1],uv[0],uv[2],uv[1]);m.triangle(ids[0],ids[3],ids[2],uv[0],uv[3],uv[2])
    obj=m.object('SM_DistantRanges');obj.data.materials.append(material('Ranges',ART/'Ranges/T_DistantRanges_Summer_D.png'))
    export(obj,'Ranges',obj.name,preserve_origin=True)

if __name__=='__main__':
    candidate='--candidate-only' in sys.argv
    if candidate:export.__globals__['ART']=HERE/'fidelity-candidates/source-preview'
    report='fidelity-candidates/mesh-export.json' if candidate else 'mesh-export.json'
    selected=sys.argv[sys.argv.index('--only')+1] if '--only' in sys.argv else None
    if selected:
        BASE['REPORT'].extend(row for row in json.loads((HERE/report).read_text()) if Path(row['path']).parent.name!=selected)
        {'Trees':trees,'Undergrowth':undergrowth,'Rock':rocks,'Ranges':ranges}[selected]()
    else:trees();undergrowth();rocks();ranges()
    (HERE/report).write_text(json.dumps(BASE['REPORT'],indent=2)+'\n')
