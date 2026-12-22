"""Editor-only Shuangjin inspection and camera handoff. No playtest inputs are written.

Run assemble_shuangjin.py -SJHandoff on a locked partition. Distances in cm.
The editor sweep is a preflight, not a replacement for the packaged lens audit.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import shuangjin_common as sj

# Standing on the approach (not inside a closed portal). The exterior 5B is
# deliberately independent of the tea service composition inside PT-17.
BOARDS = {
    '1B': ('020-B','Day',(7790,-5730,870),(9110,-7100,1202)),
    '2A': ('021-A','Day',(-19100,-1570,340),(-16800,-80,279)),
    '3A': ('033-A','Day',(18840,-17270,1845),(19350,-17965,1870)),
    '4B': ('027-B','Day',(-5190,121,444),(-2700,133,442)),
    '5B': ('024-B','Day',(473,8873,524),(309,9383,492)),
    '6A': ('025-A','Day',(-4700,26360,2580),(-5400,22750,3370)),
    '7A': ('008-A','Night',(7740,320,913),(7730,-1900,953)),
    '8A': ('009-A','Rain',(947,7850,509),(-1080,7910,447)),
}

# Local eye/target in the finished floor frame. Keep the central lane open
# and look into the room rather than back at the inner sliding leaf.
HALLS = {
    'lm-blackmarket':('LM_BlackMarketDen',(-48,-116,167),(428,294,108)),
    'lm-warehouse':('LM_CanalWarehouse',(18,-121,180),(475,359,310)),
    'lm-customs':('LM_CustomsHouse',(-90,113,170),(-483,307,162)),
    'lm-guildhall':('LM_PortGuildhall',(36,-95,174),(-34,620,144)),
    'lm-teahouse':('LM_GrandTeahouse',(-308,-140,168),(-4,442,263)),
    'lm-martial':('LM_MartialHall',(12,125,176),(651,612,149)),
    'lm-shrine':('LM_HarborShrine',(-59,-94,171),(-218,650,178)),
    'mod-shop-tea':('BLD_D4_014',(0,-264,162),(156,29,110)),
    'mod-study-bed':('BLD_D1_002',(-62,15,171),(334,82,98)),
    'mod-kitchen-loft':('BLD_D1_005',(-119,67,169),(329,-43,92)),
    # v0.2.12/v0.2.14 LM_CanalWarehouse 4-hall interior (loading angled across veranda freight) & D2 modular counters
    'lm-warehouse-loading':('LM_CanalWarehouse',(-310,-760,172),(290,-560,128)),
    'lm-warehouse-storage':('LM_CanalWarehouse',(-360,-220,175),(340,220,165)),
    'lm-warehouse-hoist':('LM_CanalWarehouse',(340,100,180),(680,400,285)),
    'lm-warehouse-upper':('LM_CanalWarehouse',(-360,-80,565),(340,260,545)),
    'mod-d2-indigo':('BLD_D2_088',(-130,140,162),(155,-230,108)),
    'mod-d2-dumpling':('BLD_D2_089',(-130,145,162),(160,-240,108)),
    'mod-d2-porcelain':('BLD_D2_091',(-180,-160,162),(140,120,108)),
    'mod-d2-brocade':('BLD_D2_092',(180,120,162),(-160,-240,108)),
    'mod-d2-noodle':('BLD_D2_094',(190,110,162),(-160,-210,108)),
    'mod-d2-courier':('BLD_D2_096',(-210,-220,162),(160,130,108)),
    'mod-d2-065-silk':('BLD_D2_065',(170,120,162),(-160,-230,108)),
    # v0.2.13 repaired & new D5 residential / workshop interiors
    'mod-d5-045':('BLD_D5_045',(0,-160,164),(120,140,115)),
    'mod-d5-049':('BLD_D5_049',(0,-130,164),(100,110,115)),
    'mod-d5-057':('BLD_D5_057',(0,-160,164),(120,140,115)),
    'mod-d5-093':('BLD_D5_093',(0,-130,164),(100,110,115)),
    'mod-d5-094':('BLD_D5_094',(0,-160,164),(120,140,115)),
    'mod-d5-098':('BLD_D5_098',(0,-160,164),(120,140,115)),
    'mod-d5-103':('BLD_D5_103',(0,-160,164),(120,140,115)),
    'mod-d5-104':('BLD_D5_104',(0,-160,164),(120,140,115)),
    'mod-d5-108':('BLD_D5_108',(0,-160,164),(120,140,115)),
    'mod-d5-110':('BLD_D5_110',(0,-120,164),(95,105,115)),
    # v0.2.14 rebuilt 3 landmarks (BlackMarketDen, PortGuildhall, MartialHall) & D1/D3/D4/D6 5B commercial shops
    'lm-blackmarket-dock':('LM_BlackMarketDen',(-140,-640,168),(150,-390,120)),
    'lm-blackmarket-alcoves':('LM_BlackMarketDen',(-640,160,168),(-310,440,120)),
    'lm-blackmarket-private':('LM_BlackMarketDen',(160,50,508),(480,320,460)),
    'lm-guildhall-court':('LM_PortGuildhall',(-310,-900,172),(300,-610,130)),
    'lm-guildhall-council':('LM_PortGuildhall',(-330,-20,592),(330,380,560)),
    'lm-guildhall-admin':('LM_PortGuildhall',(400,-230,590),(720,80,540)),
    'lm-martial-court':('LM_MartialHall',(-330,-860,172),(320,-570,130)),
    'lm-martial-ancestral':('LM_MartialHall',(-230,90,612),(230,430,580)),
    'lm-martial-changing':('LM_MartialHall',(-760,50,168),(-470,310,125)),
    'mod-d1-054-wharf':('BLD_D1_054',(150,90,162),(-140,-170,108)),
    'mod-d3-037-tea':('BLD_D3_037',(190,110,162),(-170,-210,108)),
    'mod-d3-039-courier':('BLD_D3_039',(190,110,162),(-170,-210,108)),
    'mod-d3-040-broker':('BLD_D3_040',(0,-240,162),(0,180,112)),
    'mod-d3-051-vault':('BLD_D3_051',(190,110,162),(-170,-210,108)),
    'mod-d3-055-terminus':('BLD_D3_055',(0,25,160),(182,-268,96)),
    'mod-d3-056-assay':('BLD_D3_056',(190,110,162),(-170,-210,108)),
    'mod-d4-053-lantern':('BLD_D4_053',(190,110,162),(-170,-210,108)),
    'mod-d6-023-ridge':('BLD_D6_023',(190,110,162),(-170,-210,108)),
}

# v0.2.12/v0.2.14 D2 SubZone_A..SubZone_E, LM_CanalWarehouse gantry, protected-route & weather-exposure framing views
D2_SUBZONE_VIEWS = (
    ('PT-30-d2-subzone-a-day','Day',(-4400,-1200,455),(-3700,-2400,420)),
    ('PT-30-d2-subzone-b-day','Day',(-2350,-12450,560),(-2200,-10350,860)),
    ('PT-30-d2-warehouse-gantry-day','Day',(-1450,-5650,740),(-1850,-9050,1240)),
    ('PT-30-d2-subzone-c-day','Day',(4450,1800,635),(5200,3450,620)),
    ('PT-30-d2-subzone-d-day','Day',(3950,9600,560),(3950,11350,530)),
    ('PT-30-d2-subzone-e-day','Day',(800,14650,780),(2150,14650,760)),
    ('PT-30-d2-subzone-a-dusk','Dusk',(-4100,2100,460),(-3750,3150,430)),
    ('PT-30-d2-subzone-b-night','Night',(-3900,-9350,455),(-4500,-9350,480)),
    ('PT-30-d2-subzone-e-night','Night',(1150,14650,790),(2150,14650,780)),
    ('PT-30-d2-protected-bazaar','Day',(-5050,140,450),(-3275,140,450)),
    ('PT-30-d2-protected-indigo','Day',(-5500,650,445),(-5500,-400,435)),
    ('PT-09-d2-water-stairs-rain','Rain',(-2200,-7650,490),(-2200,-7100,180)),
    ('PT-09-d2-pavilion-snow','Snow',(1250,14650,790),(2150,14650,760)),
    ('PT-19-d2-boatshed-rain','Rain',(-6420,-5920,195),(-5780,-5620,45)),
    ('PT-19-d2-pavilion-rain','Rain',(1920,14790,815),(2320,14250,625)),
    ('PT-19-d1-boatshed01-pilings','Day',(-18150,-19500,165),(-16750,-19500,-15)),
    ('PT-19-d1-boatshed03-pilings','Day',(-17600,5400,165),(-16208,5400,-15)),
    ('PT-19-d2-boatshed01-pilings','Day',(-7350,-5800,165),(-6200,-5800,-15)),
    ('PT-19-d2-boatshed02-pilings','Day',(-7350,7700,165),(-6200,7700,-15)),
)

# v0.2.13 D5 SubZone_A..SubZone_D, cloisters/balustrade/moon-gate-2, protected HUB_D5_01 & weather views
D5_SUBZONE_VIEWS = (
    ('PT-30-d5-subzone-a-day','Day',(16850,-26420,1510),(18050,-27050,1560)),
    ('PT-30-d5-subzone-b-day','Day',(19550,-10450,1945),(19380,-8200,1965)),
    ('PT-30-d5-subzone-c-day','Day',(19250,1600,2115),(19150,400,2065)),
    ('PT-30-d5-subzone-c-moongate2-day','Day',(19100,4450,2160),(20450,4450,2130)),
    ('PT-30-d5-subzone-d-day','Day',(18550,14250,2100),(17950,14520,1945)),
    ('PT-30-d5-subzone-a-dusk','Dusk',(18840,-17270,1845),(19350,-17965,1870)),
    ('PT-30-d5-subzone-c-night','Night',(19200,1550,2115),(19300,300,2080)),
    ('PT-30-d5-subzone-d-night','Night',(19600,14280,2310),(20650,14350,2330)),
    ('PT-30-d5-protected-lower-well','Day',(16420,-13800,1600),(16550,-12600,1570)),
    ('PT-30-d5-protected-d4-seam','Day',(15350,-10400,1640),(16600,-10400,1620)),
    ('PT-09-d5-cross-stairs-rain','Rain',(17200,-10400,1690),(18400,-10400,1710)),
    ('PT-09-d5-overlook-balustrade-snow','Snow',(18600,14250,2105),(17950,14520,1950)),
    ('PT-19-d5-cloister-079-rain','Rain',(19320,200,2095),(19050,1150,2060)),
    ('PT-19-d5-cloister-083-rain','Rain',(20650,14350,2335),(19600,14300,2260)),
)

# v0.2.14 all-six-district expansion, rebuilt 3 landmarks & relocated CONN_D5_053 framing views
V0214_CITYWIDE_VIEWS = (
    ('PT-30-d1-subzone-a-day','Day',(-14200,-26400,390),(-12800,-26400,390)),
    ('PT-30-d1-blackmarket-ext-day','Day',(-13450,9100,480),(-11800,10500,580)),
    ('PT-30-d1-subzone-c-night','Night',(-13450,9100,480),(-11800,10500,580)),
    ('PT-30-d3-subzone-a-day','Day',(-1350,-20600,740),(-1350,-22800,740)),
    ('PT-30-d3-guildhall-ext-day','Day',(1800,-24200,860),(1800,-21400,1060)),
    ('PT-30-d3-subzone-b-night','Night',(2600,-24200,820),(1800,-21400,980)),
    ('PT-30-d4-subzone-a-day','Day',(8400,-3400,910),(9600,-2600,910)),
    ('PT-30-d4-subzone-b-dusk','Dusk',(9200,1450,980),(12400,1450,1060)),
    ('PT-30-d4-martialhall-ext-day','Day',(8400,9200,1080),(11000,9200,1340)),
    ('PT-30-d5-well-relocated-day','Day',(18760,1440,2118),(18525,1710,2017)),
    ('PT-30-d6-subzone-b-day','Day',(-12200,20600,2560),(-9200,23200,2540)),
    ('PT-30-d6-subzone-c-day','Day',(9200,19800,2720),(13200,20600,2720)),
    ('PT-30-d6-subzone-c-night','Night',(14200,20400,2760),(17600,22400,2760)),
)


# v0.2.16 D3 Guild & Maritime Customs Quarter proof cameras (C01-C10) & environmental witnesses (ENV_*)
V0216_D3_VIEWS = (
    ('PT-30-d3-c01-guildwest-northbound','Day',(-1350,-18200,705),(-1350,-19200,653)),
    ('PT-30-d3-c02-guildwest-southbound','Day',(-1350,-23800,710),(-1350,-22800,640)),
    ('PT-30-d3-c03-bld040-doorway','Day',(-1180,-21415,725),(-190,-21415,586)),
    ('PT-30-d3-c04-bld039-courier','Day',(-1520,-21400,690),(-2513,-21400,568)),
    ('PT-30-d3-c05-customs-transfer','Day',(-1580,-18800,700),(-2284,-19504,613)),
    ('PT-30-d3-c06-protected-customs','Day',(-4171,-17200,670),(-4171,-18199,618)),
    ('PT-30-d3-c07-probe203-paifang','Day',(3100,-25100,775),(4098,-25100,705)),
    ('PT-30-d3-c08-silver-exchange','Day',(2200,-24500,780),(2061,-23510,745)),
    ('PT-30-d3-c09-guildeast-gap','Day',(5400,-24400,810),(5400,-23402,740)),
    ('PT-30-d3-c10-east-terrace','Day',(12800,-18600,910),(13703,-18179,823)),
    ('PT-09-d3-env-guildwest-arcade-rain','Rain',(-1820,-19850,685),(-2805,-19850,511)),
    ('PT-09-d3-env-silver-arcade-rain','Rain',(3150,-23200,765),(4135,-23200,591)),
    ('PT-09-d3-env-eastcliff-snow','Snow',(13500,-18500,940),(14318.653,-17926.773,974.899)),
    ('PT-09-d3-env-westbank-snow','Snow',(-6100,-22550,580),(-6992.539,-22966.198,406.352)),
    ('PT-08-d3-env-guildwest-night','Night',(-1350,-20600,710),(-1350,-21599,675)),
)


def views(layout):
    lots = {lot['id']:lot for lot in layout['Lots']}
    def local(key,eye,target):
        lot = lots[key]
        return tuple(sj.transform_cm(point,lot['centerCm'],lot['yawDeg']) for point in (eye,target))
    for name,(_,phase,eye,aim) in BOARDS.items():
        yield name,phase,eye,aim
    for name,(key,eye,aim) in HALLS.items():
        yield 'PT-17-'+name,'Day',*local(key,eye,aim)
    yield 'PT-06-lantern-ward-vista','Day',(-17550,-3420,1550),(-119000,0,1320)
    yield 'PT-06-rooftop-skyline','Day',(14050,-4610,2890),(-9300,880,920)
    yield 'PT-06-signal-tower-lookout','Day',*local('LM_HarborShrine',(744,516,2178),(8700,4600,1540))
    yield 'PT-08-night-lantern-street','Night',(7745,-1160,891),(7935,1080,948)
    yield 'PT-08-night-interior-hearth','Night',*local('BLD_D1_005',(-12,-150,161),(347,-157,55))
    yield 'PT-08-night-harbor-beacon','Night',(-5160,22195,4715),(-5850,22075,4460)
    yield 'PT-09-snow','Snow',(-5260,-530,1250),(-3275,126,754)
    yield 'PT-09-rain','Rain',(-540,7735,496),(-2260,7600,438)
    # Complement the complete crown and stone curb with a water-level view
    # of the lily bed below the parapet; repeat both through the four seasons.
    yield 'PT-10-tree-pit','Day',(-1750,7050,540),(0,6160,827)
    yield 'PT-10-canal-margin','Day',(-1560,7170,301),(-290,6370,333)
    # A no-interaction bay and reverse, plus the working teahouse approach.
    for phase in ('Rain','Snow'):
        for label,eye,aim in [('dry',(-40,-56,164),(47,-530,44)),
                              ('reverse',(62,-763,174),(-22,-154,126))]:
            yield f'PT-19-{phase.lower()}-threshold-{label}',phase,*local('BLD_D2_065',eye,aim)
        yield f'PT-19-{phase.lower()}-arcade',phase,(24,8210,523),(-623,7743,380)
    yield 'PT-19-working-approach','Rain',*local('LM_GrandTeahouse',(0,-730,168),(0,-1220,92))
    yield 'PT-19-working-reverse','Rain',*local('LM_GrandTeahouse',(0,-1382,173),(0,-804,94))
    for name,phase,eye,aim in D2_SUBZONE_VIEWS:
        yield name,phase,eye,aim
    for name,phase,eye,aim in D5_SUBZONE_VIEWS:
        yield name,phase,eye,aim
    for name,phase,eye,aim in V0214_CITYWIDE_VIEWS:
        yield name,phase,eye,aim
    for name,phase,eye,aim in V0216_D3_VIEWS:
        yield name,phase,eye,aim


def pose(eye, aim):
    x,y,z = (b-a for a,b in zip(eye,aim,strict=True))
    return dict(op='set_camera_pose', x=eye[0],y=eye[1],z=eye[2],
                yaw=round(math.degrees(math.atan2(y,x)),4),
                pitch=round(math.degrees(math.atan2(z,math.hypot(x,y))),4))


def trace(world, start, end, radius=0):
    import unreal as ue
    args = (world,ue.Vector(*start),ue.Vector(*end))
    options = ('MurimGhostCamera',False,[],ue.DrawDebugTrace.NONE,True)
    if radius:
        hit = ue.SystemLibrary.sphere_trace_single_by_profile(*args,radius,*options)
    else:
        hit = ue.SystemLibrary.line_trace_single_by_profile(*args,*options)
    if hit is None:
        return None
    # UE exposes FHitResult's native break function on the Python struct.
    result = hit.to_tuple()
    if not result[0]:
        return None
    actor = result[9]
    component = result[10]
    mesh = component.get_editor_property('static_mesh') if isinstance(component,ue.StaticMeshComponent) else None
    return dict(distanceCm=round(result[3],2),actor=actor.get_actor_label() if actor else '',
                mesh=mesh.get_name() if mesh else '')


# One known blocking surface per district. The initial editor tick can hit
# bare landscape through every instanced street, even after transforms and
# mesh profiles have been read back. Probe the middle of each tread or deck.
GROUND_PROBES = (
    ((-18098,-1600,160), 'SM_Port_FreightPier_03'),
    ((180,8260,354), 'SM_Street_D2_Connections'),
    ((-4200,-18402,499), 'SM_Street_D3_Connections'),
    ((9650,-6380,766), 'SM_Conn_MasonryRetain_10'),
    ((19671,-17118,1760), 'SM_Street_D5_Connections'),
    ((-4853,24917,2401), 'SM_Street_D6_Connections'),
)


def wait_for_collision(world, max_frames=600):
    """Yield to the editor until two successive ticks see the installed streets."""
    stable = 0
    for frame in range(max_frames):
        missing = {}
        for (x,y,z),mesh in GROUND_PROBES:
            hit = trace(world,(x,y,z+100),(x,y,z-60))
            if not hit or hit['mesh']!=mesh or abs(hit['distanceCm']-100)>1:
                missing[mesh] = hit
        stable = 0 if missing else stable+1
        if stable==2:
            print(f'SJ handoff: collision ready in all six districts after {frame} ticks')
            return
        yield
    raise RuntimeError(f'Unstable street collision after {max_frames} ticks. Last misses: {missing}')


def preflight(world, eye, aim):
    vector = [(b-a)/math.dist(eye,aim) for a,b in zip(eye,aim)]
    def along(distance):
        return [a+distance*v for a,v in zip(eye,vector)]
    sphere = trace(world,eye,along(.1),28.)
    line = trace(world,along(30),along(300))
    return dict(sphere28=sphere,forward300=line,clear=sphere is None and line is None)


def board_schedule():
    """Pair each prescribed output with its own camera, not with a step index."""
    plan = sj.read_json(sj.ROOT/'tests/playtest/scripts/PT-30.json')
    schedule = {}
    camera = None
    for step in plan['steps']:
        if step['op']=='set_camera_pose':
            camera = step
        elif step['op']=='capture_parity_board':
            board = step['boardFile']
            if board in schedule or not camera or camera['subjectId']!=step['subjectId']:
                raise ValueError('Ambiguous parity camera: '+board)
            schedule[board] = (camera,step['output'])
            camera = None
        elif step['op']=='capture_screenshot':
            camera = None
    if set(schedule)!={f'ART-{art}.png' for art,_,_,_ in BOARDS.values()}:
        raise ValueError('Incomplete PT-30 board schedule')
    return schedule


def camera_handoff(world, layout, signature):
    records = {}
    schedule = board_schedule()
    for key,state,eye,aim in views(layout):
        camera = pose(eye,aim)
        record = dict(state=state,editorEyeCm=eye,aimCm=aim,pose=camera,
                      editorYawPitchDeg=[camera['yaw'],camera['pitch']],
                      editorTrace=preflight(world,eye,aim))
        if key in BOARDS:
            board = 'ART-'+BOARDS[key][0]+'.png'
            original,output = schedule[board]
            camera['subjectId'] = original['subjectId']
            record.update(boardFile=board,tile=f'{key}_{state}_lit.png',output=output,
                          preCalibrationPose=original,hour={'Day':11,'Dusk':18,'Night':23,'Rain':12,'Snow':12}[state],
                          weather=state if state in ('Rain','Snow') else 'Clear')
        if key.startswith('PT-17-'):
            record['buildingId'] = HALLS[key[6:]][0]
        records[key] = record
    clear = sum(r['editorTrace']['clear'] for r in records.values())
    print(f'SJ handoff: {clear}/{len(records)} clear at 28 cm and forward 30–300 cm')
    if clear!=len(records):
        blocked = {k:v['editorTrace'] for k,v in records.items() if not v['editorTrace']['clear']}
        raise RuntimeError(f'Blocked camera handoff: {blocked}')
    return dict(schemaVersion=1,signature=signature,views=records,
                note='Editor inspection only. Recheck final framing, lens and movement in the packaged build. '
                     'Repeat PT-10 in all four seasons. PT-19 working approach requires opening '
                     'LM_GrandTeahouse_Door_01 before the crossing.')


ROUTES = {
    1: ('WharfQuayCenter','InlandMarketLane'),
    2: ('SouthCanalNorthBank','NorthCanalSouthBank'),
    3: ('CustomsAvenue','GuildhallPromenade'),
    4: ('LanternStreetWest','TeahouseRidgeLane'),
    5: ('MidTerraceHutong','UpperRidgeHutong'),
    6: ('EastRidgeVillage','WestHeadlandTerrace'),
}


def route_samples(link):
    points = list(link['pointsCm'])
    if link['id']=='LNK_D6_WestHeadlandTerrace':
        # Turn into the votive market and join the processional centreline.
        points += [[-6600,25350,2400],[-5350,26200,2400],[-4550,25850,2400],
                   [-4900,24650,2400],[-5180,23720,2400]]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        steps = math.ceil(math.dist(a,b)/145)
        yaw = math.atan2(b[1]-a[1],b[0]-a[0])
        for j in range(0 if i==0 else 1,steps+1):
            yield tuple(p+(q-p)*j/steps for p,q in zip(a,b)),yaw


def route_grades(layout, grade):
    """The D5 dressed runs follow the higher of the spline and H16 bench.

    Persist the same elevation envelope used for the visible street, not a
    straight line through the earthwork between two distant link endpoints.
    """
    links = {r['id']:r for r in layout['Links']}
    return {key:[round(max(z,grade(x,y)),2) for (x,y,z),_ in route_samples(links[key])]
            for district,names in ROUTES.items() for key in (f'LNK_D{district}_{name}' for name in names)}


def clear_path(world, link, grades):
    """Bounded lateral search around each graded spline; never jump a blocked segment."""
    best = []
    paths = []
    for ((x,y,_),yaw),z in zip(route_samples(link),grades,strict=True):
        candidates = []
        for lateral in (0,48,-48,96,-96,144,-144,192,-192):
            if abs(lateral)+32>link['widthCm']/2:
                continue
            for lift in (0,32):
                pos = (round(x-lateral*math.sin(yaw),2),round(y+lateral*math.cos(yaw),2),round(z+172+lift,2))
                penalty = abs(lateral)*.04 + lift*.09
                if not paths:
                    if trace(world,pos,(pos[0],pos[1],pos[2]+.1),32.) is None:
                        candidates.append((penalty,[pos]))
                    continue
                for cost,chain in sorted(paths,key=lambda p:p[0]+math.dist(p[1][-1],pos)):
                    previous = chain[-1]
                    if math.dist(previous,pos)>215 or trace(world,previous,pos,32.) is not None:
                        continue
                    candidates.append((cost+math.dist(previous,pos)+penalty,chain+[pos]))
                    break
        paths = sorted(candidates)[:6]
        if paths and len(paths[0][1])>len(best):
            best = paths[0][1]
    return best


def route_handoff(world,layout,signature,grades):
    links = {r['id']:r for r in layout['Links']}
    routes = []
    for district,names in ROUTES.items():
        for letter,name in zip('AB',names,strict=True):
            key = f'PT-21-D{district}-route{letter}'
            link = links[f'LNK_D{district}_{name}']
            points = clear_path(world,link,grades[link['id']])
            if len(points)<2:
                raise RuntimeError(key+' has no clear segment')
            distance = sum(math.dist(a,b) for a,b in zip(points,points[1:]))
            if distance<10000:
                raise RuntimeError(f'{key}: only {distance/100:.2f} m of continuous swept path')
            duration = max(46.,distance/235.)
            print(f'SJ handoff: {key}: {len(points)} points, {distance/100:.2f} m')
            routes.append(dict(route=key,linkId=link['id'],pointsCm=points,
                               startPose=pose(points[0],points[1]),distanceM=round(distance/100,3),
                               suggestedDurationSec=round(duration,3),editorSweepRadiusCm=32,
                               meetsDistance=distance>=10000,completed=False))
    return dict(schemaVersion=1,signature=signature,routes=routes,
                note='Editor-cleared piecewise linear centre paths, not recorded takes. No packaged completion '
                     'is asserted. Recheck smoothed corners, route variation and speed in the final build.')


def export(world, layout, signature, saved: Path):
    out = saved/'Previews/REM1-TA-WORLD-VISUALS'
    out.mkdir(exist_ok=True,parents=True)
    if out.resolve()!=out:
        raise ValueError('Linked preview directory')
    source = sj.read_json(saved/'SJ022/HandoffGrades.json')
    if source['signature']!=signature:
        raise ValueError('Stale approach elevations: run --plan')
    # Do not publish one half of a handoff if the other failed preflight.
    cameras = camera_handoff(world,layout,signature)
    routes = route_handoff(world,layout,signature,source['grades'])
    for kind,data in (('camera',cameras),('route',routes)):
        path = out/f'ARCH-011-{kind}-handoff.json'
        payload = json.dumps(data,indent=2,allow_nan=False)+'\n'
        path.write_text(payload,encoding='utf8',newline='\n')
