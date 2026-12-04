"""Art authoring: curved ceramic roofs, detailed timber construction and stonework.
All meshes use one shared material atlas, within the existing v0.2.0 contract.
"""
from pathlib import Path
import bpy, math, random, json, sys
from mathutils import Vector
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent.parent;ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0';PRE=OUT/'previews'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.01
TILE,WOOD,PLASTER,STONE,RED,RAW,PAVING,EARTH=range(8)
rng=random.Random(771)
REPORT=[];OBJECTS=[]
def mat(family):
    m=bpy.data.materials.new(family+' / baked material');m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links
    bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.78
    for s in ['D','N']:
        tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(ART/family/('T_'+family+'Kit_'+s+'.png')),check_existing=True)
        if s=='D':l.new(tex.outputs['Color'],bs.inputs['Base Color'])
        else:
            tex.image.colorspace_settings.name='Non-Color';normal=n.new('ShaderNodeNormalMap');normal.inputs['Strength'].default_value=.32;l.new(tex.outputs['Color'],normal.inputs['Color']);l.new(normal.outputs['Normal'],bs.inputs['Normal'])
    return m
MATS={f:mat(f) for f in ['Village','Sect']}
class Mesh:
    def __init__(self):self.v=[];self.f=[];self.uv=[];self.smooth=[]
    def face(self,points,material,uv=None,smooth=False):
        start=len(self.v);self.v.extend(tuple(p) for p in points)
        if uv is None:uv=[(0,0),(1,0),(1,1),(0,1)][:len(points)]
        if material in [WOOD,RAW,RED,PLASTER]:su,sv=1,1;ou,ov=0,0
        else:su=sv=rng.uniform(.16,.40);ou=rng.uniform(0,1-su);ov=rng.uniform(0,1-sv)
        u0=material%4/4+.008;v0=1-(material//4+1)/2+.008
        uv=[(u0+(ou+u*su)*.234,v0+(ov+v*sv)*.484) for u,v in uv]
        for i in range(1,len(points)-1):self.f.append((start,start+i,start+i+1));self.uv.append((uv[0],uv[i],uv[i+1]));self.smooth.append(smooth)
    def box(self,c,s,mat=WOOD):
        x,y,z=c;a,b,h=[i/2 for i in s]
        v=[(x-a,y-b,z-h),(x+a,y-b,z-h),(x+a,y+b,z-h),(x-a,y+b,z-h),(x-a,y-b,z+h),(x+a,y-b,z+h),(x+a,y+b,z+h),(x-a,y+b,z+h)]
        for ids in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:self.face([v[i] for i in ids],mat)
    def stone(self,c,s,mat=STONE,bevel=.035):
        x,y,z=c;a,b,h=[v/2 for v in s];bevel=min(bevel,a*.3,b*.3,h*.3)
        # Bevelled square footprint with narrow upper and lower edge bevels.
        outlines=[]
        for zz,inset in [(z-h,bevel),(z-h+bevel,0),(z+h-bevel,0),(z+h,bevel)]:
            aa=a-inset;bb=b-inset;k=bevel
            outlines.append([(x-aa+k,y-bb,zz),(x+aa-k,y-bb,zz),(x+aa,y-bb+k,zz),(x+aa,y+bb-k,zz),(x+aa-k,y+bb,zz),(x-aa+k,y+bb,zz),(x-aa,y+bb-k,zz),(x-aa,y-bb+k,zz)])
        self.face(list(reversed(outlines[0])),mat,[(.5+.5*math.cos(i*math.pi/4),.5+.5*math.sin(i*math.pi/4)) for i in range(8)])
        self.face(outlines[-1],mat,[(.5+.5*math.cos(i*math.pi/4),.5+.5*math.sin(i*math.pi/4)) for i in range(8)])
        for a,b in zip(outlines,outlines[1:]):
            for i in range(8):j=(i+1)%8;self.face([a[i],a[j],b[j],b[i]],mat)
    def beam(self,a,b,width,mat=WOOD,sides=4):
        a=Vector(a);b=Vector(b);axis=(b-a).normalized();u=axis.cross(Vector((0,0,1)))
        if u.length<.1:u=axis.cross(Vector((0,1,0)))
        u.normalize();v=axis.cross(u).normalized();r=width/2 if sides>4 else width/math.sqrt(2)
        rings=[]
        for p in [a,b]:rings.append([p+r*(u*math.cos((i/sides)*math.tau+math.pi/4)+v*math.sin((i/sides)*math.tau+math.pi/4)) for i in range(sides)])
        for i in range(sides):j=(i+1)%sides;self.face([rings[0][i],rings[0][j],rings[1][j],rings[1][i]],mat,smooth=sides>4)
        uv=[(.5+.45*math.cos(i*math.tau/sides),.5+.45*math.sin(i*math.tau/sides)) for i in range(sides)]
        self.face(list(reversed(rings[0])),mat,uv);self.face(rings[1],mat,uv)
    def object(self,name,family):
        me=bpy.data.meshes.new(name);me.from_pydata(self.v,[],self.f);me.update();uv=me.uv_layers.new(name='UV0')
        for poly,coords,sm in zip(me.polygons,self.uv,self.smooth):
            poly.use_smooth=sm
            for loop,co in zip(poly.loop_indices,coords):uv.data[loop].uv=co
        ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.data.materials.append(MATS[family]);return ob

def plinth(m,x,y,d,w,h,sect):
    m.box((x,y,(h-.6)/2),(d-.05,w-.05,h+.6),STONE)
    rows=max(2,round(h/(.36 if sect else .27)));rh=h/rows
    for row in range(rows):
        for axis,span in [(0,w),(1,d)]:
            count=max(3,round(span/(1.0 if sect else .65)))+(row%2);step=span/count
            for j in range(count):
                q=-span/2+(j+.5)*step
                for sign in [-1,1]:
                    c=(x+sign*(d/2-.05),y+q,(row+.5)*rh) if axis==0 else (x+q,y+sign*(w/2-.05),(row+.5)*rh)
                    s=(.15,step-.03,rh-.025) if axis==0 else (step-.03,.15,rh-.025)
                    if sect:m.stone(c,s,bevel=.018)
                    else:m.stone(c,s,STONE,bevel=.018)
    # Small floor slabs keep material grain at a believable physical scale.
    fx=max(2,round(d/.95));fy=max(2,round(w/.95))
    for ix in range(fx):
        for iy in range(fy):
            xa=x-d/2+ix*d/fx;xb=x-d/2+(ix+1)*d/fx
            ya=y-w/2+iy*w/fy;yb=y-w/2+(iy+1)*w/fy
            m.face([(xa,ya,h+.008),(xb,ya,h+.008),(xb,yb,h+.008),(xa,yb,h+.008)],PAVING)
    # Separate capstones along the perimeter, readable at the management distance.
    for yy in [-w/2+.13,w/2-.13]:m.box((x,y+yy,h+.04),(d,.28,.10),PAVING)
    for xx in [-d/2+.13,d/2-.13]:m.box((x+xx,y,h+.04),(.28,w-.56,.10),PAVING)

def steps(m,front,y,width,h,run):
    count=max(2,round(h/.19));tread=run/count
    for i in range(count):
        top=h*(count-i)/count
        m.stone((front+(i+.5)*tread,y,top/2),(tread-.012,width,top),bevel=.025)

def roof(m,c,d,w,eave,rise,hip=False,sect=False,course=.43,tilewidth=.32):
    x0,y0=c;hd=d/2;hw=w/2;ridgehalf=max(.5,hw-hd*.80) if hip else hw
    def z(x,y):
        q=abs(x)/hd
        if hip:q=max(q,max(0,abs(y)-ridgehalf)/(hw-ridgehalf))
        q=min(1,q)
        curve=(1-q)**1.48
        corner=.23*(abs(x)/hd)**7*(abs(y)/hw)**8 if sect else 0
        return eave+rise*curve+(.27 if sect else .12)*q**8+corner
    nx=max(10,2*round(d/course/2));ny=max(12,round(w/tilewidth))
    # Closed timber backing, curved in longitudinal sections.
    for ix in range(nx):
        xa=-hd+d*ix/nx;xb=-hd+d*(ix+1)/nx
        for jy in range(0,ny,2):
            ya=-hw+w*jy/ny;yb=min(hw,-hw+w*(jy+2)/ny)
            p=[(x0+xa,y0+ya,z(xa,ya)-.10),(x0+xb,y0+ya,z(xb,ya)-.10),(x0+xb,y0+yb,z(xb,yb)-.10),(x0+xa,y0+yb,z(xa,yb)-.10)]
            m.face(list(reversed(p)),WOOD)
    # Lay each roof plane in its own downhill direction, including hip ends.
    def topface(p):
        if (Vector(p[1])-Vector(p[0])).cross(Vector(p[2])-Vector(p[0])).z<0:p=list(reversed(p))
        m.face(p,TILE,smooth=True)
    planes=[(0,-1),(0,1)]+([(1,-1),(1,1)] if hip else [])
    for axis,sign in planes:
        length=hd if axis==0 else hw-ridgehalf
        rows=max(3,round(length/course))
        for row in range(rows):
            sa=row/rows;sb=(row+1)/rows
            maxspan=(ridgehalf+(hw-ridgehalf)*sb if hip else hw) if axis==0 else hd*sb
            count=max(2,round(2*maxspan/tilewidth))
            def pos(q,t,lift):
                if axis==0:
                    xx=sign*hd*q;yy=t*((ridgehalf+(hw-ridgehalf)*q) if hip else hw)
                else:
                    xx=t*hd*q;yy=sign*(ridgehalf+(hw-ridgehalf)*q)
                return (x0+xx,y0+yy,z(xx,yy)+lift)
            for col in range(count):
                ta=-1+2*col/count;tb=-1+2*(col+1)/count
                for k in range(3):
                    u=k/3;v=(k+1)/3;tc=ta+(tb-ta)*u;td=ta+(tb-ta)*v
                    ba=.04*math.sin(math.pi*u);bb=.04*math.sin(math.pi*v)
                    p=[pos(sa,tc,ba+.008),pos(sb,tc,ba+.035),pos(sb,td,bb+.035),pos(sa,td,bb+.008)]
                    # The first triangular tile at the hip apex has a collapsed inner edge.
                    if axis==1 and row==0:topface([p[0],p[1],p[2]])
                    else:topface(p)
                    m.face([p[1],p[2],(p[2][0],p[2][1],p[2][2]-.035),(p[1][0],p[1][1],p[1][2]-.035)],TILE)
                    if k==0:m.face([p[0],(p[0][0],p[0][1],p[0][2]-.026),(p[1][0],p[1][1],p[1][2]-.026),p[1]],TILE)
    # Rounded ridge caps, segmented rather than a featureless straight bar.
    count=max(2,round(ridgehalf*2/.42))
    for i in range(count):
        ya=-ridgehalf+2*ridgehalf*i/count;yb=-ridgehalf+2*ridgehalf*(i+1)/count
        m.beam((x0,y0+ya,eave+rise+.105),(x0,y0+yb,eave+rise+.105),.24 if sect else .18,TILE,8)
    if hip:
        for sy in [-1,1]:
            for sx in [-1,1]:
                for j in range(8):
                    a=j/8;b=(j+1)/8
                    xa=sx*hd*a;ya=sy*(ridgehalf+(hw-ridgehalf)*a);xb=sx*hd*b;yb=sy*(ridgehalf+(hw-ridgehalf)*b)
                    m.beam((x0+xa,y0+ya,z(xa,ya)+.08),(x0+xb,y0+yb,z(xb,yb)+.08),.16,TILE,6)
    else:
        for sy in [-1,1]:
            for ix in range(nx):
                a=-hd+d*ix/nx;b=-hd+d*(ix+1)/nx
                m.beam((x0+a,y0+sy*hw,z(a,sy*hw)-.08),(x0+b,y0+sy*hw,z(b,sy*hw)-.08),.14,WOOD)
    for sx in [-1,1]:
        m.beam((x0+sx*hd,y0-hw,z(sx*hd,-hw)-.08),(x0+sx*hd,y0+hw,z(sx*hd,hw)-.08),.14,WOOD)
        for j in range(ny//2):
            yy=-hw+(j+.5)*w/(ny//2)
            m.beam((x0+sx*hd*.73,y0+yy,z(sx*hd*.73,yy)-.15),(x0+sx*hd*.99,y0+yy,z(sx*hd*.99,yy)-.14),.09,WOOD,6)

def lattice(m,x,y,z,w,h,door=False,sect=False):
    # Recessed panel and physically separate stiles; no painted faux lattice.
    m.box((x-.055,y,z),(.08,w,h),WOOD)
    for yy in [y-w/2,y+w/2]:m.box((x+.03,yy,z),(.14,.10,h+.12),WOOD)
    for zz in [z-h/2,z+h/2]:m.box((x+.035,y,zz),(.14,w+.12,.10),WOOD)
    if door:
        for j in range(5):m.box((x+.02,y-w/2+(j+.5)*w/5,z-h*.18),(.09,w/5-.012,h*.60),WOOD)
        zh=z+h*.28;hh=h*.36
        for j in range(1,6):m.box((x+.09,y-w/2+j*w/6,zh),(.075,.025,hh),WOOD)
        for j in range(1,4):m.box((x+.10,y,zh-hh/2+j*hh/4),(.08,w,.025),WOOD)
        m.box((x+.12,y-w*.15,z-.15),(.10,.045,.22),WOOD)
    else:
        nx=max(4,int(w/.17));nz=max(4,int(h/.20))
        for j in range(1,nx):m.box((x+.09,y-w/2+j*w/nx,z),(.07,.025,h),WOOD)
        for j in range(1,nz):m.box((x+.10,y,z-h/2+j*h/nz),(.07,w,.025),WOOD)
    if sect:
        for yy in [y-w*.34,y+w*.34]:m.box((x+.1,yy,z-h*.25),(.06,.04,h*.35),RED)

def column(m,x,y,base,top,sect=False,width=.25):
    if sect:
        m.stone((x,y,base+.18),(.75,.75,.36),PAVING,.06)
        m.beam((x,y,base+.32),(x,y,top),width,RED,12)
        # A restrained corbel stack and arms, not arbitrary ornament.
        for i in range(3):
            m.box((x,y,top-.14+i*.15),(width*(1.8+i*.55),width*(1.8+i*.55),.14),WOOD)
        for sy in [-1,1]:m.beam((x,y,top-.65),(x,y+sy*.8,top-.10),.14,WOOD)
    else:
        m.stone((x,y,base+.09),(.35,.35,.18),STONE,.025)
        m.beam((x,y,base+.16),(x,y,top),width,WOOD,8)

def house(m,c,d,w,h,stage=3,sect=False,porch=True,open_front=False,hip=False,all_doors=False):
    x,y=c;base=.65 if not sect else 1.35
    roofD=d*.94;roofW=w*.96;roofX=x-d*.025
    ev=h*.56;rise=h-ev-.25
    back=x-d*.35;front=x+d*.16;bodyw=w*.80
    platformfront=x+d*.34;platformback=x-d*.39
    plinth(m,(platformfront+platformback)/2,y,platformfront-platformback,bodyw+.6,base,sect)
    bays=3 if w<10 else 5 if w<20 else 7
    bay=bodyw/bays
    colfront=x+d*.31 if porch else front
    for yy in [y-bodyw/2+bay*j for j in range(bays+1)]:
        column(m,colfront,yy,base,ev-.24,sect,.50 if sect else .22)
        m.beam((back,yy,base),(back,yy,ev-.15),.32 if sect else .18,WOOD)
    m.beam((colfront,y-bodyw/2,ev-.14),(colfront,y+bodyw/2,ev-.14),.34 if sect else .19,WOOD)
    m.beam((back,y-bodyw/2,ev-.14),(back,y+bodyw/2,ev-.14),.30 if sect else .18,WOOD)
    for yy in [y-bodyw/2,y+bodyw/2]:m.beam((back,yy,ev-.14),(colfront,yy,ev-.14),.28 if sect else .17,WOOD)
    if stage==1:
        ys=[y-bodyw/2+bay*j for j in range(bays+1)]
        ridgehalf=max(.5,roofW/2-roofD*.4)
        def peak(yy):
            q=min(1,max(0,abs(yy-y)-ridgehalf)/(roofW/2-ridgehalf)) if hip else 0
            return ev+rise*(1-q)**1.48-.15
        for yy in ys:
            m.beam((roofX-roofD*.40,yy,ev-.10),(roofX+roofD*.40,yy,ev-.10),.20,RAW)
            for sx in [-1,1]:m.beam((roofX+sx*roofD*.40,yy,ev),(roofX,yy,peak(yy)),.15,RAW)
        for ya,yb in zip(ys,ys[1:]):m.beam((roofX,ya,peak(ya)),(roofX,yb,peak(yb)),.18,RAW)
        if hip:
            for sx in [-1,1]:
                for sy in [-1,1]:m.beam((roofX,y+sy*ridgehalf,ev+rise-.15),(roofX+sx*roofD*.4,y+sy*bodyw/2,ev),.15,RAW)
        m.beam((colfront,y-bodyw/2,base),(colfront,y-bodyw*.15,ev-.3),.14,RAW)
    else:
        walltop=ev-.28
        # Wall panels each keep sensible texture density and weathering scale.
        for j in range(bays):
            yy=y-bodyw/2+(j+.5)*bay
            m.box((back,yy,(base+walltop)/2),(.18,bay-.10,walltop-base),PLASTER)
            if stage==3 and not open_front:
                m.box((front,yy,(base+walltop)/2),(.16,bay-.10,walltop-base),PLASTER)
                isdoor=all_doors or j==bays//2 or (sect and bays>=5 and abs(j-bays//2)==1)
                lattice(m,front+.12,yy,base+(walltop-base)*(.44 if isdoor else .58),bay*.64,(walltop-base)*(.86 if isdoor else .48),isdoor,sect)
            m.beam((back,y-bodyw/2+j*bay,base),(back,y-bodyw/2+j*bay,walltop),.13,WOOD)
            if stage==3:m.beam((front+.12,y-bodyw/2+j*bay,base),(front+.12,y-bodyw/2+j*bay,walltop),.15,RED if sect else WOOD)
        for yy in [y-bodyw/2,y+bodyw/2]:
            wh=(walltop-base)*(.65 if stage==2 else 1)
            m.box(((back+front)/2,yy,base+wh/2),(front-back,.16,wh),PLASTER)
            if not hip and stage==3:
                p=[(back,yy,walltop),(front,yy,walltop),(roofX,yy,ev+rise-.15)]
                if yy>y:p.reverse()
                m.face(p,PLASTER,[(0,0),(1,0),(.5,1)])
                for xx in [back,front]:m.beam((xx,yy,walltop),(roofX,yy,ev+rise-.15),.12,WOOD)
        roof(m,(roofX,y),roofD,roofW,ev,rise,hip,sect,course=.62 if sect else .48,tilewidth=.43 if sect else .34)
        if stage==2:
            for zz in [base+.8,base+1.6]:m.beam((colfront+.12,y-bodyw/2,zz),(colfront+.12,y+bodyw/2,zz),.12,RAW)
            m.beam((colfront+.12,y-bodyw/2,base),(colfront+.12,y,ev-.6),.13,RAW)
    if stage==3:
        steps(m,platformfront+.01,y,min(w*.33,7.8),base,min(d*.14,2.2))
        # Open porch floorboards on village buildings, stone slabs on formal ones.
        span=platformfront-front;count=max(3,int(bodyw/.35))
        for j in range(count):m.box(((front+platformfront)/2,y-bodyw/2+(j+.5)*bodyw/count,base+.09),(span-.06,bodyw/count-.015,.055),PAVING if sect else WOOD)
    return m

def export(ob,folder,w,d,h,budget,radius,stage=3):
    coords=[tuple(v.co) for v in ob.data.vertices]
    maxz=max(v[2] for v in coords)
    if maxz>h:
        for v in ob.data.vertices:
            if v.co.z>0:v.co.z*=h/maxz
    bbox=[[min(v.co[i] for v in ob.data.vertices),max(v.co[i] for v in ob.data.vertices)] for i in range(3)]
    report={'file':folder+'/'+ob.name+'.fbx','triangles':len(ob.data.polygons),'bounds_m':bbox,'radius_m':max(math.hypot(v.co.x,v.co.y) for v in ob.data.vertices),'limits':{'width':w,'depth':d,'height':h,'budget':budget,'radius':radius,'stage':stage},'material_slots':len(ob.data.materials),'uv_layers':len(ob.data.uv_layers)}
    assert report['triangles']<=budget,(ob.name,report['triangles'],budget)
    assert bbox[0][0]>=-d/2-.001 and bbox[0][1]<=d/2+.001,(ob.name,'depth',bbox[0])
    assert bbox[1][0]>=-w/2-.001 and bbox[1][1]<=w/2+.001,(ob.name,'width',bbox[1])
    assert report['radius_m']<=radius+.001,(ob.name,'radius')
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    for v in ob.data.vertices:v.co*=100
    path=ART/folder/(ob.name+'.fbx');path.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},axis_forward='Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
    for v in ob.data.vertices:v.co/=100
    REPORT.append(report);OBJECTS.append(ob);ob.hide_render=True

# Loaded after the shared architectural authoring primitives.
CATALOG=[('Dwelling_A',9,7,6.5,False,25000,5.7),('Dwelling_B',9,7,6.5,False,25000,5.7),('Dwelling_C',9,7,6.5,False,25000,5.7),('Storehouse',12,8,8,False,30000,7.3),('Workshop',12,9,7,False,30000,7.5),('Well',5,5,4,False,8000,3.6),('MarketSquare',24,20,5,False,40000,15.7),('MountainGate',14,6,10,True,40000,7.7),('MainHall',28,18,14,True,80000,16.7),('TrainingCourt',26,20,5,True,40000,16.5),('DisciplesQuarters',22,10,8,True,60000,12.1),('EldersResidence',16,12,9,True,60000,10)]

def merge(m,part,dx=0,dy=0,turn=False):
    start=len(m.v)
    m.v.extend((y+dx,-x+dy,z) if turn else (x+dx,y+dy,z) for x,y,z in part.v)
    m.f.extend(tuple(start+i for i in face) for face in part.f);m.uv.extend(part.uv);m.smooth.extend(part.smooth)

def ring(m,x,y,outer,inner,z0,z1,material=STONE,n=24):
    for i in range(n):
        a=i*math.tau/n;b=(i+1)*math.tau/n
        v=[(x+r*math.cos(t),y+r*math.sin(t),z) for z in [z0,z1] for r in [inner,outer] for t in [a,b]]
        for ids in [(2,3,7,6),(1,0,4,5),(4,6,7,5),(0,1,3,2)]:m.face([v[k] for k in ids],material)

def shelter(m,x,y,d,w,h,stage,sect=False):
    base=.24;plinth(m,x,y,d*.75,w*.81,base,False)
    ev=h*.67
    for xx in [-d*.32,d*.32]:
        for yy in [-w*.34,w*.34]:column(m,x+xx,y+yy,base,ev-.12,sect,.27 if sect else .18)
    for xx in [-d*.32,d*.32]:m.beam((x+xx,y-w*.36,ev),(x+xx,y+w*.36,ev),.20,WOOD)
    for yy in [-w*.34,0,w*.34]:
        m.beam((x-d*.37,y+yy,ev-.05),(x+d*.37,y+yy,ev-.05),.20,RAW if stage==1 else WOOD)
        def rz(xx):
            q=abs(xx)/(d/2)
            if sect:
                rh=max(.5,w/2-d*.4);q=max(q,max(0,abs(yy)-rh)/(w/2-rh))
            return ev+(h-ev-.22)*(1-q)**1.48+(.27 if sect else .12)*q**8-.20
        for i in range(12):
            xa=-d*.37+i*d*.74/12;xb=-d*.37+(i+1)*d*.74/12
            m.beam((x+xa,y+yy,rz(xa)),(x+xb,y+yy,rz(xb)),.14,RAW if stage==1 else WOOD)
    if stage>=2:roof(m,(x,y),d,w,ev,h-ev-.22,sect,sect,course=.52,tilewidth=.38)
    if stage==2:m.beam((x+d*.32,y-w*.34,base),(x+d*.32,y+w*.34,ev-.25),.12,RAW)
    if stage==3:steps(m,x+d*.375,y,w*.5,base,.55)

def courtyard_paving(m,d,w,z,stage):
    nx=max(2,round(d/1.4));ny=max(2,round(w/1.4))
    for i in range(nx):
        for j in range(ny):
            if stage==2 and (i+j)%4==0:continue
            m.box((-d/2+(i+.5)*d/nx,-w/2+(j+.5)*w/ny,z), (d/nx-.025,w/ny-.025,.09),PAVING)

def building(name,w,d,h,sect,stage):
    m=Mesh()
    if name=='Dwelling_B':
        house(m,(-.65,-1.35),d*.75,w*.60,h*.98,stage)
        house(m,(.95,2.25),d*.47,w*.43,h*.65,stage)
    elif name=='Dwelling_C':
        house(m,(-.52,0),d*.75,w*.94,h*.98,stage)
        part=Mesh();house(part,(0,0),w*.36,d*.40,h*.64,stage)
        merge(m,part,dx=d*.27,turn=True)
    elif name=='EldersResidence':
        house(m,(-.7,-1.3),d*.77,w*.75,h*.98,stage,True,True,False,True)
        house(m,(d*.24,w*.31),d*.40,w*.32,h*.65,stage,True,True,False,True)
    elif name=='Well':
        m.beam((0,0,-.6),(0,0,.12),3.25,STONE,24)
        for row in range(2 if stage<3 else 3):
            ring(m,0,0,1.12,.79,.12+row*.25,.12+(row+1)*.25-.012)
        if stage==3:ring(m,0,0,1.20,.75,.87,1.04,PAVING)
        for yy in [-1.56,1.56]:column(m,0,yy,.12,2.88,False,.20)
        m.beam((0,-1.68,2.86),(0,1.68,2.86),.20,WOOD)
        for yy in [-1.5,1.5]:
            m.beam((-1.5,yy,2.88),(1.5,yy,2.88),.20,WOOD)
            m.beam((0,yy,2.88),(0,yy,3.7),.17,WOOD)
            m.beam((-1.5,yy,2.9),(0,yy,3.7),.13,RAW if stage==1 else WOOD)
            m.beam((0,yy,3.7),(1.5,yy,2.9),.13,RAW if stage==1 else WOOD)
        if stage>=2:roof(m,(0,0),3.9,4.25,2.96,.84,False,False,course=.4,tilewidth=.30)
        if stage==2:m.beam((.12,-1.56,.24),(.12,1.56,2.4),.14,RAW)
        if stage==3:
            m.beam((0,-1.6,1.9),(0,1.6,1.9),.15,WOOD,12)
            m.beam((0,-.27,1.9),(0,.27,1.9),.36,WOOD,16)
            m.beam((0,-1.68,1.9),(0,-1.68,1.55),.10,WOOD,8)
            m.beam((0,-1.68,1.55),(.35,-1.68,1.55),.10,WOOD,8)
    elif name=='MountainGate':
        plinth(m,0,0,d*.65,w*.80,.46,True)
        for yy in [-w*.29,w*.29]:column(m,0,yy,.46,6.65,True,.72)
        for zz in [5.9,6.65]:m.beam((0,-w*.35,zz),(0,w*.35,zz),.42,WOOD)
        for yy in [-w*.29,w*.29]:
            for sy in [-1,1]:m.beam((0,yy,5.5),(0,yy+sy*1.25,6.55),.22,WOOD)
        if stage>=2:roof(m,(0,0),d*.91,w*.94,6.8,2.97,True,True,course=.5,tilewidth=.36)
        else:
            for yy in [-w*.30,0,w*.30]:
                m.beam((-d*.35,yy,6.72),(d*.35,yy,6.72),.22,RAW)
                m.beam((0,yy,6.65),(0,yy,9.6),.22,RAW)
                m.beam((-d*.35,yy,6.8),(0,yy,9.6),.18,RAW)
                m.beam((0,yy,9.6),(d*.35,yy,6.8),.18,RAW)
        if stage==3:
            steps(m,d*.325+.01,0,w*.43,.46,.9)
            m.box((.26,0,6.12),(.15,w*.20,.66),WOOD)
        elif stage==2:m.beam((.45,-w*.29,.5),(.45,w*.29,5.7),.15,RAW)
    elif name in ['MarketSquare','TrainingCourt']:
        m.box((0,0,-.24),(d*.94,w*.94,.72),PAVING if sect else EARTH)
        for i in range(16):
            for j in range(20):
                xa=-d*.47+i*d*.94/16;xb=-d*.47+(i+1)*d*.94/16
                ya=-w*.47+j*w*.94/20;yb=-w*.47+(j+1)*w*.94/20
                m.face([(xa,ya,.125),(xb,ya,.125),(xb,yb,.125),(xa,yb,.125)],STONE if sect else EARTH)
        if sect:
            if stage>=2:courtyard_paving(m,d*.88,w*.88,.17,stage)
            shelter(m,d*.31,0,d*.25,w*.30,h*.98,stage,True)
            if stage==3:
                for yy in [-w*.44,w*.44]:
                    for j in range(12):m.stone((-d*.40+(j+.5)*d*.8/12,yy,.28),(d*.8/12-.025,.32,.30),PAVING)
        else:
            for yy in [-w*.33,w*.33]:shelter(m,-d*.24,yy,d*.32,w*.27,h*.98,stage)
            if stage==3:
                for yy in [-w*.44,w*.44]:
                    for j in range(8):m.stone((d*.18+(j-3.5)*.65,yy,.19),(.63,.32,.23),STONE)
    else:
        house(m,(0,0),d*.97,w*.98,h*.98,stage,sect,True,name=='Workshop',sect,all_doors=name=='DisciplesQuarters')
        if name=='Storehouse' and stage==3:
            for yy in [-w*.35,w*.35]:m.beam((d*.18,yy,.7),(d*.18,yy,3.8),.23,WOOD)
    ob=m.object('SM_'+name+('_Frame' if stage==1 else '_Roof' if stage==2 else ''),'Sect' if sect else 'Village')
    return ob

for name,w,d,h,sect,budget,radius in CATALOG:
    for stage in [1,2,3]:
        rng.seed(771+sum(map(ord,name))*5+stage)
        ob=building(name,w,d,h,sect,stage)
        export(ob,'Stages' if stage<3 else 'Sect' if sect else 'Village',w,d,h,budget,radius,stage)

# Export infrastructure with its separately contracted limits.
def export_small(ob,folder,limits):
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    coords=[tuple(v.co) for v in ob.data.vertices]
    report={'file':folder+'/'+ob.name+'.fbx','triangles':len(ob.data.polygons),'bounds_m':[[min(v[i] for v in coords),max(v[i] for v in coords)] for i in range(3)],'radius_m':max(math.hypot(v[0],v[1]) for v in coords),'material_slots':1,'uv_layers':1,'limits':limits}
    assert report['triangles']<=limits['budget'],report
    for v in ob.data.vertices:v.co*=100
    bpy.ops.export_scene.fbx(filepath=str(ART/folder/(ob.name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
    for v in ob.data.vertices:v.co/=100
    REPORT.append(report);OBJECTS.append(ob);ob.hide_render=True

m=Mesh();m.box((0,0,.1),(.13,.13,1.4),RAW)
export_small(m.object('SM_OutlineStake','Village'),'Stages',{'height':.8,'budget':300,'stage':3})

for family in ['BridgeEarth','BridgePaved']:
    material=bpy.data.materials.new(family);material.use_nodes=True
    n=material.node_tree.nodes;l=material.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Roughness'].default_value=.78
    for suffix in ['D','N']:
        t=n.new('ShaderNodeTexImage');t.image=bpy.data.images.load(str(ART/'Bridges'/('T_'+family+'_'+suffix+'.png')))
        if suffix=='D':l.new(t.outputs['Color'],bs.inputs['Base Color'])
        else:
            t.image.colorspace_settings.name='Non-Color';nn=n.new('ShaderNodeNormalMap');nn.inputs['Strength'].default_value=.32;l.new(t.outputs['Color'],nn.inputs['Color']);l.new(nn.outputs[0],bs.inputs['Normal'])
    MATS[family]=material

def bridge(earth,end):
    m=Mesh();mat=WOOD if earth else PAVING
    def z(x):return -.3*(x+2) if end else 0
    # Separate deck boards or dressed slabs, bevelled edges and continuous underside.
    count=16 if earth else 8
    for i in range(count):
        xa=-2+i*4/count;xb=-2+(i+1)*4/count
        for j in range(1 if earth else 3):
            ya=-2+j*4/(1 if earth else 3);yb=-2+(j+1)*4/(1 if earth else 3)
            p=Mesh();p.stone(((xa+xb)/2,(ya+yb)/2,-.11),(xb-xa-.008,yb-ya-.008,.22),mat,.015)
            p.v=[(x,y,zz+z(x)) for x,y,zz in p.v];merge(m,p)
    for yy in [-1.8,1.8]:
        for xx in [-1.86,0,1.86]:
            m.stone((xx,yy,z(xx)+.58),(.23,.27,1.16),mat,.025)
            m.stone((xx,yy,z(xx)+1.15),(.29,.31,.10),mat,.018)
        for hh in [.46,1.04]:m.beam((-2,yy,z(-2)+hh),(2,yy,z(2)+hh),.13 if earth else .18,mat)
        for xx in [-1.5,1.5]:
            m.box((xx,yy,(-4+z(xx)-.22)/2),(.30 if earth else .46,.32 if earth else .50,4+z(xx)-.22),mat)
        if earth:
            m.beam((-1.5,yy,-2.6),(1.5,yy,z(1.5)-.32),.16,WOOD)
            m.beam((1.5,yy,-2.6),(-1.5,yy,z(-1.5)-.32),.16,WOOD)
        else:
            for xx in [-1.5,1.5]:m.stone((xx,yy,-3.85),(.68,.38,.30),PAVING)
    for yy in [-1.35,1.35]:m.beam((-2,yy,z(-2)-.22),(2,yy,z(2)-.22),.24,mat)
    m.v=[(max(-2,min(2,x)),max(-2,min(2,y)),zz) for x,y,zz in m.v]
    ob=m.object('SM_Bridge'+('Earth' if earth else 'Paved')+('_End' if end else '_Span'),'BridgeEarth' if earth else 'BridgePaved')
    export_small(ob,'Bridges',{'height':1.2,'budget':6000,'radius':3.1,'bridge':True})
for earth in [True,False]:
    for end in [False,True]:bridge(earth,end)

(OUT/'sources/mesh-build-report.json').write_text(json.dumps(REPORT,indent=2))
# Save geometry before rendering so render iterations do not rebuild exports.
for i,ob in enumerate(OBJECTS):
    ob.location=(-(i//3)*38,(i%3)*40,0);ob.hide_render=False
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'sources/production-architecture.blend'))
bpy.ops.file.make_paths_relative();bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'sources/production-architecture.blend'))
print('BUILT',len(REPORT),'source meshes')
