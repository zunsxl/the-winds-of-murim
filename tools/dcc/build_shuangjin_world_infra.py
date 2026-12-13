"""SJ021 streets, canal, estuary and working quay. All dimensions in cm.

Blender -b --factory-startup --python-exit-code 1 -P this.py [-- --render]
Run build_shuangjin_vessels.py the same way, then project Python this.py --compose.
Only the frozen layout, catalog, terrain and Designer sources are inputs.
"""
import argparse
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shuangjin_common as sj

ROOT = sj.ROOT
PREVIEWS = ROOT / 'Saved/Previews/DCC'  # inherited foliage builder
SHEETS = ROOT / 'Saved/Previews/ARCH-007'
VIEWS = ('eye', 'quarter', 'back', 'roof', 'inside', 'silhouette')
WORLD = ('Streets', 'Water', 'Waterfront')


def compose():
    from PIL import Image, ImageDraw
    catalog = sj.load_catalog()
    for folder in (*WORLD, 'Vessels'):
        names = [k for k, r in catalog.items() if Path(r['mesh']).parent.name == folder]
        for start in range(0, len(names), 6):
            group = names[start:start+6]
            index = Image.new('RGB', (1536, 278*len(group)), '#262626')
            draw = ImageDraw.Draw(index)
            for i, name in enumerate(group):
                sheet = Image.new('RGB', (1024, 1024), '#b7bec6')
                with Image.open(SHEETS / f'{name}_cycles.png') as image:
                    for j, view in enumerate(VIEWS):
                        x,y = (j%2)*512, round(j//2*1024/3)
                        tile = image.crop((x+2,y+2,x+510,y+339))
                        color = (8,9,10) if view=='silhouette' else tile.convert('RGB')
                        sheet.paste(color,(x+2,y+2,x+510,y+339),tile.getchannel('A'))
                        small = sheet.crop((x,y,x+512,y+341)).resize((256,171),Image.Resampling.LANCZOS)
                        index.paste(small,(j*256,i*278+32))
                sheet.save(SHEETS / f'{name}.png')
                draw.text((8, i*278+258), name, font_size=16, fill='#ffe7b8')
            index.save(SHEETS / f'{folder}_{start//6+1}.jpg', quality=94)
        print(f'{folder}: {len(names)} sheets / {len(names)*len(VIEWS)} views')


if __name__ == '__main__' and sys.argv[1:] == ['--compose']:
    compose()
    sys.exit(0)

import bpy
import numpy as np
from mathutils import Vector
import common_fbx as fbx
from common_fbx import stable_fbx_metadata  # shared with the foliage and kit pipelines

WOOD = 'WharfTimberWrap'
STONE = 'CanalMasonryWrap'
PAVE = 'StoneWrap'
TILE = 'RoofTileWrap'
SIDES = (-1, 1)
CORNERS = ((-1,-1), (1,-1), (1,1), (-1,1))


def cell(slot, column, row):
    """4x4 plate in image coordinates; keep dilated gutters outside the island."""
    pad = 16.5 / 2048
    return slot, (column/4+pad, row/4+pad, (column+1)/4-pad, (row+1)/4-pad)


PEG = cell('JoineryClamp', 1, 0)
BRONZE = cell('JoineryClamp', 1, 1)
MOSS = cell('ContactClamp', 1, 2)
STEP = cell('ContactClamp', 0, 2)


def section(x, y, width, bottom, top):
    return [(x,y+i*width/2,z) for i,z in ((-1,bottom),(1,bottom),(1,top),(-1,top))]


def box_points(center, size):
    x,y,z = center
    a,b,c = size
    return [(x+i*a/2,y+j*b/2,z+k*c/2) for k in SIDES for i,j in CORNERS]


class PortMesh:
    """Indexed sweeps. CCW sections look toward their base from the tip."""
    def __init__(self, row):
        self.row = row
        self.name = row['variant']
        self.variant = int(self.name[-2:]) if self.name[-2:].isdigit() else 0
        self.verts, self.faces, self.uvs, self.indices = [], [], [], []
        self.hulls, self.wind = [], {}
        self.eye = self.inside = None

    def points(self, coords):
        first = len(self.verts)
        self.verts.extend(map(Vector, coords))
        return list(range(first, len(self.verts)))

    def face(self, ids, material, uv=None):
        slot, rect = material if isinstance(material, tuple) else (material, None)
        if uv is None:
            pts = [self.verts[i] for i in ids]
            normal = (pts[1]-pts[0]).cross(pts[2]-pts[0])
            u,v = ((1,2),(0,2),(0,1))[max(range(3), key=lambda i: abs(normal[i]))]
            # Dominant plane projection bounds stretch by sqrt(3) on flat faces.
            du = max(p[u] for p in pts)-min(p[u] for p in pts)
            dv = max(p[v] for p in pts)-min(p[v] for p in pts)
            if slot == WOOD and du > dv:
                u,v = v,u
            if rect:
                a,b,c,d = rect
                x,y = min(p[u] for p in pts),min(p[v] for p in pts)
                scale = min((c-a)/du, (d-b)/dv, .004)
                uv = [((a+c)/2+(p[u]-x-du/2)*scale, 1-(b+d)/2+(p[v]-y-dv/2)*scale) for p in pts]
            else:
                uv = [(p[u]*.0024,p[v]*.0024) for p in pts]
        self.faces.append(ids)
        self.uvs.extend(uv)
        self.indices.append(self.row['slots'].index(slot))

    def loft(self, rings, mat, *, cap=None):
        rows = [self.points(ring) for ring in rings]
        self.face(rows[0][::-1], cap or mat)
        self.face(rows[-1], cap or mat)
        for a,b in zip(rows,rows[1:]):
            for j in range(len(a)):
                self.face([a[j-1],a[j],b[j],b[j-1]],mat)
        return rows

    def block(self, center, size):
        self.hulls.append(box_points(center, size))

    def box(self, mat, center, size, bevel=0, *, solid=False, cap=None):
        if min(size) <= 0:
            raise ValueError(f'{self.name}: invalid beam {size}')
        if solid:
            self.block(center,size)
        if not bevel:
            p = box_points(center,size)
            self.loft((p[:4],p[4:]),mat,cap=cap)
            return
        x,y,z = center
        a,b,c = (v/2 for v in size)
        s = min(bevel,.42*min(a,b,c))
        rings = []
        for dz,inset in ((-c,s),(-c+s,0),(c-s,0),(c,s)):
            w,h,r = a-inset,b-inset,s-inset*.5
            rings.append([(x+i,y+j,z+dz) for i,j in ((-w+r,-h),(w-r,-h),(w,-h+r),(w,h-r),
                                                       (w-r,h),(-w+r,h),(-w,h-r),(-w,-h+r))])
        self.loft(rings,mat,cap=cap)

    def beam(self, mat, a, b, thickness, *, solid=False):
        a,b = Vector(a),Vector(b)
        rot = (b-a).to_track_quat('Z','Y')
        w,h = thickness if isinstance(thickness,tuple) else (thickness,thickness)
        profile = [rot @ Vector((i*w/2,j*h/2,0)) for i,j in CORNERS]
        rings = [[p+d for d in profile] for p in (a,b)]
        self.loft(rings,mat)
        if solid:
            self.hulls.append(rings[0]+rings[1])

    def tube(self, mat, path, radius, sides=8, *, cap=None):
        path = list(map(Vector,path))
        rings, right = [], None
        for i,p in enumerate(path):
            axis = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            right = axis.orthogonal().normalized() if right is None else (right-axis*axis.dot(right)).normalized()
            up = axis.cross(right)
            r = radius[i] if isinstance(radius,(list,tuple)) else radius
            rings.append([p+r*(math.cos(t)*right+math.sin(t)*up) for t in (j*math.tau/sides for j in range(sides))])
        return self.loft(rings,mat,cap=cap)

    def create(self, *, preview=False):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        fbx.ensure_materials(obj, self.row['slots'])
        mesh.polygons.foreach_set('material_index', np.asarray(self.indices, dtype=np.int32))
        uv = mesh.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.array(self.uvs, dtype=np.float32).ravel())
        if self.wind:
            weights = mesh.color_attributes.new(name='WindWeights', type='FLOAT_COLOR', domain='POINT')
            for i,w in enumerate(weights.data):
                w.color = self.wind.get(i,(0,0,0,1))
        if mesh.validate():
            raise ValueError(f'{self.name}: invalid geometry')
        mesh.update()
        if preview:
            return obj
        for i,pts in enumerate(self.hulls,1):
            name = f"{self.row['collision']}_{self.name}_{i:02}"
            if self.row['collision']=='UCX':
                hull = fbx.create_convex_collision_from_points(name,[Vector(p)/100 for p in pts])
            else:
                data = bpy.data.meshes.new(name)
                data.from_pydata(pts,[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
                hull = bpy.data.objects.new(name,data)
                bpy.context.collection.objects.link(hull)
            hull.hide_render = True
        return obj


def terrain():
    image = bpy.data.images.load(str(ROOT/'Staging/Terrain/T_Shuangjin_H16.png'))
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.empty(1009*1009*4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    return (np.rint(pixels.reshape(1009,1009,4)[::-1,:,0]*65535)-32768)*(100/128)


def water(m, heights):
    # A single connected 1 m inland union rather than overlapping ribbons.
    # Both sheets carry identical world UV and identical metre edges at the cut.
    seam = sj.SEAM_X_CM//100
    if m.row['category']=='Canal':
        wet = heights[432:588,504+seam:544] <= 15
        cells = wet[:-1,:-1] | wet[1:,:-1] | wet[:-1,1:] | wet[1:,1:]
        points = {}
        for j,i in np.argwhere(cells):
            face = []
            for x,y in ((i,j),(i+1,j),(i+1,j+1),(i,j+1)):
                if (x,y) not in points:
                    points[x,y] = m.points([((x+seam)*100,(y-72)*100,0)])[0]
                face.append(points[x,y])
            m.face(face,'WaterWrap',[(m.verts[p].x*.003,m.verts[p].y*.003) for p in face])
        x,y = -10400,-6200
    else:
        # Grade offshore cells to the preserved vista. Do not split the seam
        # where dry land covers the grid, or leave long fans across the berths.
        west, north, _, east, south, _ = m.row['boundsCm']
        xs = [*np.linspace(west,-32000,39)[:-1],*range(-32000,seam*100+1,125)]
        ys = [*range(north,-30000,5000),*range(-30000,30000,100),*range(30000,south+1,5000)]
        prev = None
        for y in ys:
            extra = list(range(seam*100+500, east+1,500)) if abs(y)>=10000 else []
            row = m.points((x,y,0) for x in xs+extra)
            if prev:
                for i in range(min(len(row),len(prev))-1):
                    face = [prev[i],prev[i+1],row[i+1],row[i]]
                    m.face(face,'WaterWrap',[(m.verts[p].x*.003,m.verts[p].y*.003) for p in face])
            prev = row
        x,y = -19100,-1800
    m.eye = ((x,y,175),(x+480,y+90,0))
    m.inside = ((-14000,-6080,185),(x,-6200,0))


def newel(m,x,y,base,top,stone=False):
    mat = STONE if stone else WOOD
    size = 28 if stone else 19
    m.box(mat,(x,y,(base+top-12)/2),(size,size,top-base-12),1.7)
    m.box(mat,(x,y,top-7),(size+6,size+6,14),2.8)
    m.box(BRONZE if not stone else STONE,(x,y,top-20),(size+2,size+2,5),.8)
    m.box(mat,(x,y,base+9),(size+5,size+5,23),1)


def railing(m, xs, y, level, height, stone=False):
    mat = STONE if stone else WOOD
    for x in xs:
        newel(m,x,y,level(x),level(x)+height,stone)
    for a,b in zip(xs,xs[1:]):
        za,zb = level(a),level(b)
        m.block(((a+b)/2,y,(za+zb+height)/2),(b-a,24,height))
        for dz in (19,height-22):
            m.beam(mat,(a,y,za+dz),(b,y,zb+dz),(17,12))
        if stone:
            m.loft([section(x,y,13,level(x)+19,level(x)+height-22) for x in (a,b)],STONE)
            for side in SIDES:
                for dz in (29,height-32):
                    m.beam(STONE,(a,y+side*7,za+dz),(b,y+side*7,zb+dz),5)
                for x in (a+23,b-23):
                    m.box(STONE,(x,y+side*7,level(x)+height/2),(6,6,height-62),.7)
        else:
            n = max(3,round((b-a)/19))
            for i in range(1,n):
                x = a+(b-a)*i/n
                m.box(WOOD,(x,y,za+(zb-za)*i/n+height/2),(6,8,height-42))


def pile(m,x,y,top):
    m.tube(WOOD,[(x,y,-340),(x,y,top-9),(x,y,top)],(19,18,16),12,cap=PEG)
    for dz in (14,21,28):
        m.tube(BRONZE if dz==21 else WOOD,[(x,y,top-dz-4),(x,y,top-dz)],20,12)
    m.block((x,y,(top-340)/2),(36,36,top+340))


def bridge(m):
    length,width,_ = m.row['spanCm']
    start = m.row['sockets']['Approach'][2]
    center = length/2
    stone = m.row['category']=='StoneArch'
    n = m.variant
    crown = start+220
    flat = 100+22*n
    def level(x):
        return crown-220*max(0,abs(x-center)-flat)/(center-flat)
    if stone:
        radius = center*(.65+.036*n)
        def soffit(x):
            return (crown-85)*math.sqrt(max(0,1-((x-center)/radius)**2))
        arc = [center-radius*math.cos(math.pi*i/40) for i in range(41)]
        nodes = sorted(set([0,*arc,center-flat,center+flat,length]))
        m.loft([section(x,0,width-38,soffit(x),level(x)-13) for x in nodes],STONE)
        for a,b in zip(nodes,nodes[1:]):
            bottom = min(soffit(a),soffit(b))
            top = max(level(a),level(b))-12
            m.block(((a+b)/2,0,(top+bottom)/2),(b-a,width-38,top-bottom))
        for side in SIDES:
            x = center+side*(center+radius)/2
            m.box(STONE,(x,0,-164),(center-radius,width,352),3,solid=True)
            for z in (12,48):
                m.box(STONE,(x,0,z),(center-radius,width-4,36),2)
            # Individually dressed radial voussoirs with an outer drip course.
            for i in range(40):
                for low,high,depth in ((0,42,29),(42,51,35)):
                    rings = []
                    for j in (i+.013,i+.987):
                        t = math.pi*j/40
                        rings.append([(center-(radius+r)*math.cos(t),side*(width-depth)/2+dy*depth/2,
                                       (crown-85+r)*math.sin(t)) for r,dy in ((low,-1),(low,1),(high,1),(high,-1))])
                    m.loft(rings,STONE)
    else:
        for key,(x,y,z) in m.row['sockets'].items():
            if key.startswith('Pile'):
                pile(m,x,y,level(x)+38)
                # Seat the knee in the *uphill* stringer, not the pile datum.
                seat = x+math.copysign(185+25*n,center-x)
                m.beam(WOOD,(x,y,97),(seat,y,level(seat)-29),20)
                if y>0:
                    m.box(WOOD,(x,0,level(x)-66),(36,width,32),1.5,solid=True)
        for side in SIDES:
            x = center+side*(center-68)
            m.box(STONE,(x,0,(start-355)/2),(136,width,325+start),2,solid=True)
            for y in (side*68,side*(width/2-34)):
                for a,b in zip((0,center-flat,center+flat),(center-flat,center+flat,length)):
                    m.loft([section(u,y,23,level(u)-52,level(u)-12) for u in (a,b)],WOOD)
    for side in SIDES:
        count = 4+n%3
        xs = list(np.linspace(20,center-flat,count+1))+list(np.linspace(center+flat,length-20,count+1))
        y = side*(width/2-22)
        railing(m,xs,y,level,120,stone)
        # Continuous raking kerb seats the panels and closes the tread returns.
        m.loft([section(x,y,40,level(x)-36,level(x)+17) for x in (0,center-flat,center+flat,length)],
               STONE if stone else WOOD)
        if not stone:
            for a,b in zip(xs,xs[1:]):
                m.beam(WOOD,(a,side*168,level(a)-27),(b,side*168,level(b)-27),28)
        for x in (xs[0],xs[-1]):
            m.box(WOOD if stone else BRONZE,(x,side*(width/2-22),level(x)+86),(32,33,8),1,cap=PEG)
    count = 14+n
    for i in range(2*count+1):
        j = min(i,2*count-i)
        run = (center-flat)/count
        x = (i+.5)*run if i<count else length-(j+.5)*run if i>count else center
        z = start+j*220/count
        span = run if j<count else 2*flat
        m.box(STONE if stone else WOOD,(x,0,z-14),(span,width-48,28),1,solid=True)
    m.eye = ((-155,-75,start+175),(470,25,level(470)+40))
    m.inside = ((center,-480,162),(center+130,100,280))


def timber_deck(m):
    length,width,_ = m.row['spanCm']
    start,end = (m.row['sockets'][k][2] for k in ('Approach','Exit'))
    freight = m.row['category']=='FreightPier'
    n = m.variant
    middle = length*(.22+.065*n)
    steps = 1 if freight else math.ceil((start-end)/16)
    run = 32 if freight else min(37,(length-410)/steps)
    def level(x):
        return start-(start-end)*max(0,min(steps,round((x-middle)/run+steps/2)))/steps
    cuts = [0,*[middle+run*(i-steps/2+.5) for i in range(steps)],length]
    for a,b in zip(cuts,cuts[1:]):
        z = level((a+b)/2)
        m.box(WOOD,((a+b)/2,0,z-19),(b-a,width-44,24))
        m.block(((a+b)/2,0,z-21),(b-a,width,42))
        boards = max(1,round((b-a)/(25+2*n)))
        for i in range(boards):
            x = a+(b-a)*(i+.5)/boards
            m.box(WOOD,(x,0,z-4),((b-a)/boards-.25,width-40,8),.55)
        for side in SIDES:
            m.box(WOOD,((a+b)/2,side*(width/2-10),z-17),(b-a,20,32),1.2)
            m.box(WOOD,((a+b)/2,side*(width/2-49),z-44),(b-a,25,29),1)
    m.box(STONE,(36,0,(start-380)/2),(72,width-12,start+300),2,solid=True)
    stations = []
    for key,(x,y,z) in m.row['sockets'].items():
        if key.startswith('Pile'):
            pile(m,x,y,level(x)+56+6*(n%2))
            if y>0:
                stations.append(x)
                m.box(WOOD,(x,0,level(x)-67),(31,width,22),1)
    if freight:
        for side in SIDES:
            y = side*(width/2-35)
            for a,b in zip(stations,stations[1:]):
                x = (a+b)/2
                pile(m,x,y,level(x)-29)
                for u,v in ((a,x),(b,x)):
                    m.beam(WOOD,(u,y,-25),(v,y,level(v)-50),19)
            # Freight openings alternate; high rubbing rail stops short of the load bay.
            bay = (n+(side>0))%2
            a,b = stations[bay:bay+2]
            railing(m,np.linspace(a+46,b-46,4+n%2),y,level,98)
    else:
        side = -1 if n%2 else 1
        railing(m,[57,middle-steps*run/2],side*(width/2-22),level,104)
        for k in range(n):
            x = length-38-k*48
            m.box(WOOD,(x,0,end-47),(19,width-20,32),1)
    for side in SIDES:
        newel(m,23,side*(width/2-23),start,start+120)
        m.block((23,side*(width/2-23),start+60),(22,22,120))
    m.eye = ((-90,65,start+175),(420,0,end+15))
    m.inside = ((length+240,-250,110),(length-240,0,64))


def masonry(m):
    length,width,_ = m.row['spanCm']
    start,end = (m.row['sockets'][k][2] for k in ('Approach','Exit'))
    n = m.variant
    if m.row['category']=='WaterStair':
        count = math.ceil((start-end)/17)
        run = length/(count+1)
        for i in range(count+1):
            z = start+(end-start)*i/count
            x = run*(i+.5)
            m.box(STONE,(x,0,(z-360)/2),(run,width-48,z+320))
            # One box per course includes both split capstones above the core.
            m.block((x,0,(z-340)/2),(run,width-48,z+340))
            joint = (-1)**i*(18+6*n)
            for a,b in ((-126,joint),(joint,126)):
                m.box(STONE,(x,(a+b)/2,z-11),(run,b-a-.3,22),1.5)
            for side in SIDES:
                rise = 13 if n!=2 or side==1 else (start-z)*.65+16
                m.box(STONE,(x,side*138,(z+rise-340)/2),(run,24,z+rise+340),1.2,solid=True)
        for side in SIDES:
            newel(m,18,side*132,start,start+120,True)
            m.box(WOOD,(18,side*132,start+85),(30,31,5),.8,cap=BRONZE)
            m.block((18,side*132,start+60),(28,28,120))
        m.eye = ((length+215,-125,175),(length/2,0,start*.48))
        m.inside = ((-60,0,start+175),(length,0,20))
        return
    m.box(STONE,(length/2,0,(start-360)/2),(length,width-35,start+320))
    m.block((length/2,0,(start-340)/2),(length,width-10,start+340))
    count = math.ceil(length/(125+8*n))
    for side in SIDES:
        courses = math.ceil((start+100)/43)
        h = (start+100)/courses
        for i in range(courses):
            edges = [0,*[length*(j+.32*(-1)**i)/count for j in range(1,count)],length]
            for a,b in zip(edges,edges[1:]):
                m.box(STONE,((a+b)/2,side*175,start-20-(i+.5)*h),(b-a-.4,21,h-.35),1.3)
        for j in range(n%3,count,6+n):
            x = (j+.5)*length/count
            m.box(STONE,(x,side*175,(start-128)/2),(56,30,start+86),2)
            m.box(WOOD,(x,side*169,start+20),(28,28,54),2,cap=PEG)
    for j in range(count):
        m.box(STONE,((j+.5)*length/count,0,start-11),(length/count-.25,width,22),1.4)
    side = 1 if n in (1,3) else -1
    for j in range(0,count-3,7+n):
        railing(m,np.linspace((j+.4)*length/count,(j+3.6)*length/count,4),side*162,lambda x:start,120,n>2)
    m.eye = ((-60,45,start+175),(540,0,start))
    m.inside = ((415,-540,175),(590,0,60))


def shed(m):
    length,width,top = m.row['spanCm']
    n = m.variant
    bays = n+1
    for side in SIDES:
        y = side*193
        for x in np.linspace(-268,268,bays+1):
            m.box(STONE,(x,y,20),(50,50,40),4)
            m.tube(WOOD,[(x,y,34),(x,y,350)],(17,14),12)
            m.block((x,y,175),(36,36,350))
            for z,w in ((318,37),(335,54),(352,79)):
                m.box(WOOD,(x,y,z),(w,w*.8,18),1.6,cap=PEG)
            for sign in SIDES:
                m.beam(WOOD,(x,y,276),(x+sign*65,y,348),13)
            if side>0:
                m.box(WOOD,(x,0,358),(18,475,22),1.3)
        m.box(WOOD,(0,y,367),(654,24,24),1.5)
    m.box(WOOD,(0,0,top-50),(658,24,32),2)
    for x in np.linspace(-265,265,bays+1):
        m.box(WOOD,(x,0,(top+306)/2),(19,23,top-414),1)
        for side in SIDES:
            m.beam(WOOD,(x,0,top-56),(x,side*126,367),14)
    # Concave tile beds, exposed rafter ends, jointed rolls and lifted corners.
    def roof(x,y):
        return 381+(top-410)*(1-abs(y)/265)**1.65+26*(abs(x)/345)**5
    for side in SIDES:
        ys = [side*j*53 for j in range(6)]
        for a,b in zip(ys,ys[1:]):
            low,high = sorted((a,b))
            m.loft([[(x,y,roof(x,y)+dz) for y,dz in ((low,-9),(high,-9),(high,0),(low,0))]
                    for x in np.linspace(-345,345,17)],TILE)
            m.beam(TILE,(0,a,roof(0,a)-5),(0,b,roof(0,b)-5),(680,12),solid=True)
        for i,x in enumerate(np.linspace(-334,334,45)):
            m.tube(TILE,[(x,y*.98,roof(x,y*.98)) for y in ys],5,8)
            if i%2==0:
                for a,b in zip(ys,ys[1:]):
                    m.beam(WOOD,(x,a,roof(x,a)-14),(x,b,roof(x,b)-14),11)
    m.tube(TILE,[(x,0,top-10-26*(1-(abs(x)/345)**5)) for x in np.linspace(-345,345,29)],10,12)
    m.eye = ((-640,-210,175),(0,0,255))
    m.inside = ((-262,65,175),(75,0,360))


def port(m):
    family = m.row['category']
    if family in ('StoneArch','TimberBridge'):
        bridge(m)
    elif family in ('FreightPier','Landing'):
        timber_deck(m)
    elif family in ('Embankment','WaterStair'):
        masonry(m)
    elif family=='BoatShed':
        shed(m)
    else:
        raise ValueError(family)


def grade(h,x,y):
    return float(h[504+round(y/100),504+round(x/100)])


def front_steps(m,lot,h):
    """Local sill at the leading edge, aligned even for rotated return bays."""
    x,y,z = m.row['sockets']['Sill_'+lot['id']]
    dx,dy = sj.transform_cm((0,-1,0),(0,0,0),lot['yawDeg'])[:2]
    def step(u,v,top,width,run,depth,mat,solid=False):
        center = (x+u*dx-v*dy,y+u*dy+v*dx,top-depth/2)
        size = (run,width,depth) if dx else (width,run,depth)
        m.box(mat,center,size,1.2,solid=solid)
    delta = z-grade(h,x+dx*182,y+dy*182)
    count = min(5,max(1,round(abs(delta)/16)))
    rise = max(-17,min(17,delta/count))
    for i in range(count+1):
        run = 66 if i==0 else 34
        u = 33 if not i else 49+i*34
        top = z-i*rise
        step(u,0,top,266,run,31,PAVE,True)
        for s in SIDES:
            step(u,s*141,top+4,18,run,40,STONE)
    step(34,0,z+.35,110,38,1.25,cell('ContactClamp',1,1))
    if not m.eye:
        m.eye = ((x+340*dx-80*dy,y+340*dy+80*dx,z+175),(x,y,z))


def bollards(m,low):
    for key,(x,y,z) in m.row['sockets'].items():
        if 'Bollard' not in key:
            continue
        # Actual shore pins, not floating line endpoints. The tide bands and
        # double turns are integral to the piles, not separate counted props.
        m.tube(WOOD,[(x,y,low),(x,y,z+21),(x,y,z+26)],(18,15,12),10)
        m.block((x,y,(low+z+25)/2),(32,32,z+25-low))
        for dz in (-6,0,6):
            m.tube(cell('ContactClamp',3,1),[(x,y,z+dz-3),(x,y,z+dz+3)],18,12)
        m.tube(cell('ContactClamp',0,3),[(x,y,-29),(x,y,25)],18.3,12)


def paving(m,links,lots,h):
    left,north,bottom,right,south,top = m.row['boundsCm']
    footprints = [sj.footprint_bounds(r) for r in lots]
    for link in links:
        if link['kind'] not in ('street','lane'):
            continue
        main = link['kind']=='street'
        x0,y,_ = link['pointsCm'][0]
        x1 = link['pointsCm'][1][0]
        # The Twin-Ford link shadows the shipping lane. Carry the dry walk on
        # its bank, never seal the marked channel with a through-slab.
        if main and link['ownerId']=='D1':
            y -= 1270
        width = link['widthCm']
        if not main:
            y = max(north+width/2,y-120)
        a0,b0 = max(left,x0-240),min(right,x1+240)
        cuts = np.linspace(a0,b0,math.ceil((b0-a0)/150)+1)
        previous = None
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            x = (a+b)/2
            ground = grade(h,x,y)
            if (ground<max(45,bottom+15) or ground>top-9 or
                    any(a<r and b>l and y-width/2<s and y+width/2>t for l,t,r,s in footprints)):
                previous = None
                continue
            z = min(top-9,ground+5)
            # Resolve steep terrace changes as short full-width stair flights.
            # The subgrade follows the lower side so a landing never floats.
            toe = min(grade(h,x,y+d*width/2) for d in SIDES)
            depth = min(z-bottom,max(95,z-toe+22))
            if previous is not None and abs(previous-z)>18:
                steps = min(5,math.ceil(abs(previous-z)/17))
                run = (b-a)/steps
                for k in range(steps):
                    tread = previous+(z-previous)*(k+1)/steps
                    base = max(bottom,min(z,previous,toe)-36)
                    m.box(PAVE,(a+(k+.5)*run,y,(tread+base)/2),
                          (run,width,tread-base),solid=True)
                previous = z
                continue
            previous = z
            m.block((x,y,z-depth/2),(b-a,width,depth))
            m.box(STONE,(x,y,z-(depth+10)/2),(b-a,width,max(2,depth-10)))
            # Broad stretchers and a gutter broken at transverse scuppers.
            rows = 5 if main else 3
            for j in range(rows):
                v = y-width/2+width*(j+.5)/rows
                m.box(PAVE,(x,v,z-6),(b-a-.45,width/rows-.4,12),.85)
            if main:
                m.box(STONE,(x,y-220,z+1),(b-a-.6,39,5),.8)
                if i%4==1:
                    for k in range(6):
                        m.box(WOOD,(a+13+23*k,y-220,z+3),(12,35,5),.6)
                if i%7 not in (0,1):
                    m.box(STONE,(x,y+254,z-3),(b-a-.3,26,22),1,cap=MOSS if i%5==0 else STONE)
                if not m.inside:
                    m.inside = ((x-235,y-128,z+175),(x+200,y-135,z))


def street(m,layout,h):
    district = m.name.split('_')[2]
    links = [r for r in layout['Links'] if r['ownerId']==district]
    lots = [r for r in layout['Lots'] if r['districtId'].startswith(district+'_')]
    left,north,low,right,south,top = m.row['boundsCm']
    paving(m,links,lots,h)
    for lot in lots:
        if lot['kind']!='OpenAir':
            front_steps(m,lot,h)
        else:
            x,y,z = lot['centerCm']
            m.box(STONE,(x,y,z-63),(610,455,126),2,solid=True)
            # Timber bents under the open works on an uneven bank; open voids
            # are deliberate. The landscape does not fill OpenAir lots.
            for side in SIDES:
                v = y+side*193
                for u in (x-268,x,x+268):
                    toe = max(low,grade(h,u,v)-42)
                    if toe<z-126:
                        m.box(WOOD,(u,v,(z-115+toe)/2),(40,40,z-115-toe),2,solid=True)
                        m.box(STONE,(u,v,toe+31),(62,62,62),2)
                        if toe<z-280:
                            m.beam(WOOD,(u,v,z-274),(u+(114 if u<=x else -114),v,z-116),20)
            for i in range(14):
                m.box(WOOD,(x-273+42*i,y,z+.2),(41.6,442,4),.6)
            if district not in ('D1','D6'):
                base = min(z-76,max(low,grade(h,x,y+338)-24))
                m.box(PAVE,(x,y+338,(z+base)/2),(320,244,z-base),1,solid=True,cap=STEP)
    bollards(m,low)
    # Return walls at the head of the upper court; foundation toe on the
    # lowest terrace reaches the keyed depth even on the steep inland grades.
    high = max(lots,key=lambda r:r['centerCm'][2])
    x,y,z = high['centerCm']
    y = sj.footprint_bounds(high)[3]+55
    m.box(STONE,(x,y,z-34),(451,63,120),2,solid=True)
    for side in SIDES:
        newel(m,x+side*201,y,z+8,top,True)
        m.block((x+side*201,y,z+55),(29,29,110))
    m.box(WOOD,(x,y,z+74),(412,14,14),1.5)
    for i in range(-9,10):
        m.box(WOOD,(x+i*20,y,z+45),(6,7,47))
    if low>=0:
        lowest = min(lots,key=lambda r:r['centerCm'][2])
        x,y,z = lowest['centerCm']
        x = sj.footprint_bounds(lowest)[0]-24
        m.box(STONE,(x,y,(low+z)/2),(48,382,z-low),2,solid=True)
    # Quay stairs, bridges and loading aprons need a real land-side return.
    for link in links:
        if link['kind'] in ('bridge','landing','stair'):
            a,b = link['pointsCm']
            for (x,y,z),other in ([(a,b),(b,a)] if link['kind']=='bridge' else [(a,b)]):
                dx,dy = (int(np.sign(v-u)) if abs(v-u)>200 else 0 for u,v in zip((x,y),other))
                width = link['widthCm']
                m.box(PAVE,(x-dx*110,y-dy*110,z-46),(220,width,92) if dx else (width,220,92),1,solid=True)
    # End returns: cap the outer finger, canal corners and turning courts.
    if district=='D1':
        y = next(r['pointsCm'][1][1] for r in links if r['design']=='SM_Port_FreightPier_03')
        m.box(WOOD,(left+120,y,144),(240,510,32),1,solid=True)
        for side in SIDES:
            pile_top = 230
            m.box(WOOD,(left+30,y+side*215,(low+pile_top)/2),(34,34,pile_top-low),2,solid=True)
    pins = [v for k,v in m.row['sockets'].items() if 'Bollard' in k]
    if pins:
        for axis,limit,sign in ((0,left,-1),(0,right,1),(1,north,-1),(1,south,1)):
            pin = max(pins,key=lambda p:sign*p[axis])
            if abs(pin[axis]-limit)==240:
                x,y,z = pin
                m.box(WOOD,(x+(120*sign if not axis else 0),y+(120*sign if axis else 0),z-54),
                      (176,240,26) if axis else (240,176,26),1,solid=True)
                x,y = (x,y+203*sign) if axis else (x+203*sign,y)
                m.box(WOOD,(x,y,(low+z-47)/2),(23,23,z-47-low),1,solid=True)


def build_world(m,layout,h):
    if m.row['artId']=='ART-020':
        street(m,layout,h)
    elif m.row['artId']=='ART-021':
        water(m,h)
    else:
        port(m)


def preview_material(mat):
    slot = mat.name.removeprefix('MI_').split('_Clamp')[0].removesuffix('_Wrap')
    shader = mat.node_tree.nodes['Principled BSDF']
    if shader.inputs['Base Color'].is_linked:
        return
    if slot=='WaterWrap':
        shader.inputs['Base Color'].default_value = (.035,.16,.128,1)
        shader.inputs['Roughness'].default_value = .21
        return
    textures = {WOOD:'Waterfront/T_Waterfront_WharfTimber',STONE:'Waterfront/T_Waterfront_CanalMasonry',
                TILE:'Architecture/T_Arch_RoofClayTile',PAVE:'Architecture/T_Arch_StoneAshlar',
                'VesselsCanvasClamp':'Props/T_Props_VesselsCanvas','JoineryClamp':'Detail/T_SJ_Joinery',
                'ContactClamp':'Detail/T_SJ_Contact','TradeClamp':'Detail/T_SJ_Trade'}
    if slot in textures:
        path = ROOT/'ArtSource/Concepts_2D/Shuangjin'/(textures[slot]+'_D.png')
    else:
        slot = slot.replace('Foliage_Willow','Leaf_Willow')
        path = ROOT/'Staging/Textures/Foliage'/f'T_{slot}_D.png'
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(path),check_existing=True)
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    if slot.startswith('Leaf_'):
        mat.node_tree.links.new(tex.outputs['Alpha'],shader.inputs['Alpha'])


def sheet_camera(scene,camera,views,radius):
    """Six physical camera rays in a single 1024² CPU Cycles/OIDN pass.

    Avoid six BVH/texture uploads per asset. The last cell is orthographic;
    compose uses the coverage of that exact pass for the silhouette.
    """
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'
    camera.rotation_euler = (math.pi,0,0)
    lens = camera.data
    lens.type = 'CUSTOM'
    text = bpy.data.texts.new('SJ021_sheet.osl')
    text.write('''shader camera(output point position=0.0, output vector direction=0.0,
                                output color throughput=1.0) {
        vector st = camera_shader_raster_position()*vector(2,3,0);
        float s = (fmod(st.x,1.0)-0.5)*1.5;
        float t = fmod(st.y,1.0)-0.5;
        int tile = int(floor(st.x))+2*(2-int(floor(st.y)));
    ''')
    def vec(p):
        return f'vector({p.x:.8f},{-p.y:.8f},{p.z:.8f})'
    for i,label in enumerate(VIEWS):
        pos,target = map(Vector,views[label])
        forward = (target-pos).normalized()
        rot = forward.to_track_quat('-Z','Y')
        right,up = rot @ Vector((1,0,0)),rot @ Vector((0,1,0))
        text.write(f'''if (tile == {i}) {{
            position = point({vec(pos)});
            direction = {vec(forward)};
            vector plane = s*{vec(right)} + t*{vec(up)};
        ''')
        if label=='silhouette':
            text.write(f'position += {2.12*radius:.6f} * plane;')
        else:
            text.write('direction = normalize(direction + 1.18 * plane);')
        text.write('}\n')
    text.write('}\n')
    lens.custom_shader = text
    with bpy.context.temp_override(camera=lens,object=camera):
        if bpy.ops.object.camera_custom_update()!={'FINISHED'} or not lens.custom_bytecode:
            raise RuntimeError('Cannot compile Cycles sheet camera')


def render(obj, family, samples, asset=None):
    scene = bpy.context.scene
    fbx.configure_cycles_oidn(scene,samples=samples,res_x=1024,res_y=1024,prefer_gpu=False)
    scene.cycles.denoising_use_gpu = False
    scene.cycles.max_bounces = 2
    scene.render.use_persistent_data = True
    scene.render.image_settings.compression = 5
    for mat in obj.data.materials:
        preview_material(mat)
    if not scene.camera:
        scene.world = bpy.data.worlds.new('Overcast')
        scene.world.use_nodes = True
        scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.63,.72,.85,1)
        key = bpy.data.objects.new('Key',bpy.data.lights.new('Key','SUN'))
        key.data.energy,key.data.angle = 3.8,.15
        scene.collection.objects.link(key)
        key.rotation_euler = (.74,-.32,.9)
        lens = bpy.data.cameras.new('StreetCam')
        lens.clip_end,lens.clip_start,lens.angle = 4000000,1,math.radians(65)
        camera = bpy.data.objects.new('StreetCam',lens)
        scene.collection.objects.link(camera)
        scene.camera = camera
    camera = scene.camera
    lens = camera.data
    bpy.context.view_layer.update()
    corners = list(map(Vector,obj.bound_box))
    center = sum(corners,Vector())/8
    radius = max((v-center).length for v in corners)
    views = {'eye':((center.x+.22*radius,center.y-max(2.08*radius,160),175),center),
             'quarter':(center+Vector((1.25,-1.75,1.07))*radius,center),
             'back':(center+Vector((-1.28,1.84,-.69))*radius,center),
             'roof':(center+Vector((-.38,-.63,2.01))*radius,center),
             'silhouette':(center+Vector((0,-3,.18))*radius,center)}
    if asset:
        views['eye'] = asset.eye
        views['inside'] = asset.inside or asset.eye
        if family in ('Water','Streets'):
            views['silhouette'] = (center+Vector((0,0,3))*radius,center)
    else:
        del views['back']
        views['three-quarter'] = views.pop('quarter')
        views['rooftop'] = views.pop('roof')
    directory = SHEETS if asset else PREVIEWS
    directory.mkdir(parents=True,exist_ok=True)
    if asset:
        sheet_camera(scene,camera,views,radius)
        scene.render.filepath = str(directory/f'{obj.name}_cycles.png')
        bpy.ops.render.render(write_still=True)
        return
    for label in ('eye','three-quarter','rooftop','silhouette'):
        pos,focus = map(Vector,views[label])
        if label=='silhouette':
            lens.type,lens.ortho_scale = 'ORTHO',radius*2.12
            for mat in obj.data.materials:
                tree = mat.node_tree
                shader = tree.nodes['Principled BSDF']
                color = shader.inputs['Base Color']
                if color.links:
                    tree.links.remove(color.links[0])
                color.default_value = (.002,.002,.002,1)
                shader.inputs['Specular IOR Level'].default_value = 0
        camera.location = pos
        camera.rotation_euler = (focus-pos).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(directory/f'{obj.name}_{label}.png')
        bpy.ops.render.render(write_still=True)


def run(builder,folders):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--render',action='store_true')
    parser.add_argument('--preview-only',action='store_true',help='reuse the CPU scene without writing FBX')
    parser.add_argument('--samples',type=int,default=2)
    args = parser.parse_args([s for s in fbx.parse_script_args() if s not in ('-NoProfile','-NonInteractive')])
    layout = sj.load_layout()
    catalog = {k:r for k,r in sj.load_catalog().items() if Path(r['mesh']).parent.name in folders}
    if args.only and not set(args.only)<=catalog.keys():
        raise ValueError('Unknown or unowned model')
    heights = terrain() if 'Streets' in folders else None
    count = 0
    for name,row in catalog.items():
        if args.only and name not in args.only:
            continue
        if not args.preview_only or count==0:
            fbx.reset_scene_cm()
        asset = PortMesh(row)
        builder(asset,layout,heights)
        obj = asset.create(preview=args.preview_only)
        if not args.preview_only:
            fbx.export_shuangjin_fbx(row)
        print(f'[SJ021] {name}: {len(obj.data.loop_triangles)} triangles, {len(asset.hulls)} hulls',flush=True)
        count += 1
        if args.render or args.preview_only:
            render(obj,Path(row['mesh']).parent.name,args.samples,asset)
        if args.preview_only:
            bpy.data.meshes.remove(obj.data,do_unlink=True)
    if not args.only:
        actual = {p.stem for folder in folders for p in (ROOT/'Staging/Meshes/Shuangjin'/folder).glob('*.fbx')}
        if actual!=catalog.keys():
            raise ValueError(f'Unexpected inventory: {actual^catalog.keys()}')
    action = 'previewed' if args.preview_only else 'exported'
    print(f'SJ021: {count} models {action}',flush=True)


if __name__=='__main__':
    run(build_world,WORLD)
