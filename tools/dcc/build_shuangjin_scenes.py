"""ARCH-012. Resolve the frozen outdoor beats into support-ordered SJ021 recipes.

Positions in each recipe are scene-local, not parent-local. All viewing and
link anchors are world centimetres. Stage from the catalog only; do not open
interior, kit, vessel or other concurrent Group 3 exports.
"""
import argparse
from collections import Counter
from math import ceil, floor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shuangjin_common as sj

OUTPUT = sj.ROOT / 'Staging/City/Scenes/Scenes.json'
TRADE = dict(S='Stall', G='Goods', F='Freight', N='Fishing', A='Amenity', D='Domestic',
             P='Garden', R='Ritual', B='Sign')
TRACE = dict(C='Ceramic', O='Document', M='Meal', T='Textile', I='Personal', H='Medicine')
# One line per consecutive frozen scene ID. Space separates independent stations;
# a colon starts a set of supported objects. Left-to-right is readable from the
# work side. The first entry is the focus; / puts a floor piece across the end.
# These are compositions, not a second inventory or a cycle of random props.
WORK = (
    # Twin-Ford: open tea shipment, twisted line, baskets, spar and sail work.
    (
        'CheckInboundTea S3 F1 A2:G4,O1 /F2',
        'DrySailPatches D3 A1:T1,I2 N4 /N3',
        'BlessFirstCargo R2 F3 A5:G1,C1',
        'SortSparStock N7 F6 A5:I1,O2 N8',
        'UnloadCuringTubs F7 N2 A4 G3 /F4',
        'RestringNet N1 N12 A9:T4,I3 N6',
        'SellSailCloth S4 F8 D2 G6',
        'TeaAtDispatch A6:G5,C2 F9 A3 /F10',
        'TagFishTraps N10 S2:O3,G2 N14 F11',
        'RinseNets N5 D1 D7 /N16',
        'MarkFreightForShrine F12 A10:O4,G7 R3 /F14',
        'SpliceSweeps N11 N20 F15 A13:I4 N9',
    ),
    # Canal Market: covered retail pitches and packing behind the counter.
    (
        'FitSpiceDrawers S6:G8,G11,O5 F16 /A7',
        'OpenStarAnise S1 F5 G12 N18',
        'BindGrainHampers S7 N13 F19 G17',
        'CutIndigoBolts S8 D6 A17:T5,I6',
        'TeaBesideFolio S10:G4,C3,O6 P1 G9',
        'WeighTeaOnAccount S15 F1 A14:O7,G1 /F18',
        'DryBookCloth D11 A5:T8,O8 P2 F20',
        'LayOutVotiveSilk S9 R4 G18 /F21',
        'RepairSilkFrame S11 D10 G24 N15',
        'DecantRice S5 F23 A8 G23 /F22',
        'LashGlazeCrates N17 F24 S14:C4,C5,G15',
        'SortSealedPots S12 G21 G27 A12',
        'WrapSubscription S18:O9,G13,C6 F25 P3',
        'MeasureSashSamples S13 D14 G30 F26',
        'SteamDyeLengths D15 S16 G36 D5',
        'SetOutDriedBuds S19 R6 G29 P4',
    ),
    # Customs: the same open tea grade and the balance, no copied tableau.
    (
        'AssayAtCounter S22:G14,O10,I5 F27 A11',
        'ReconcileTeaManifest A18:G4,C7 F1 G19 F28',
        'NotarizeTea S3 A2:O11,G4 F1 G25 /F29',
        'AirDocumentCovers D19 A9:O12,T9 P5',
        'DispatchVotivePapers R1 F30 A6:O13 G26',
        'RefitCourierChest F13 F31 N19 A15',
        'OpenBondedStock F17 S23 G20 /F32',
        'RebindInspectionNet N21 S2:O14,G31 N22 A16',
    ),
    # Lantern Street: kitchen, hanging linen, calligraphy, service and accounts.
    (
        'ServeNewTea S21 A10:G35,C9,M3 P8',
        'PourFirstWine R10 G33 P6 A20',
        'RefitInnBenches A13:T12,I7 D18 F4 /A19',
        'StackGuestSupplies F16 S17 G37 G39',
        'MendServingSlings N24 D22 A17:T13,I8',
        'SellBoundAlbums S20 G38 P7 A2:O15,I9',
        'DryKitchenLinen D23 D9 A1:M1,C8 G32',
        'CheckKitchenTallies F22 S6:O16,G41,M4 D13',
        'RackWineCloths D7 A14:G45,C10 D17 P9',
        'PrepareFestivalWine R7 D4 A5:G43,M5',
        'RepairStageFrames N23 D2 S10:T16,I10',
        'UnpackInnMeals S24 G44 A18:M6,C11 F8',
    ),
    # Residential: market errands spill into family work, gardens and mending.
    (
        'DeliverPaperBales F2 A1:O17,G46 P10',
        'PatchCarryingNet N5 D8 A5:T17,I11 P11',
        'SetOutSewing D6 A9:T20,G48 D12',
        'SetGardenTea P12 A2:C12,M7 G47 /P13',
        'TallySeedOrder P14 F14 A13:O18,G40',
        'RinseGardenAprons D11 P15 D16 /D1',
        'FamilyOffering R8 P16 A17:M8,C13',
        'PatchLoomFrame D10 N3 D20 G42',
        'DivideNewStores F11 D21 A6:G34,M9',
        'DarnWovenSling D15 N8 A10:T21,I12 D24',
        'ReceiveScrollSeller P17 A14:O19,G28 F18',
        'VisitElders P18 A18:C14,G5,M10 A9',
        'InspectTailoring D18 A5:T24,O20 G22 P19',
        'HangRinsedCloth P20 D19 D5 P21',
        'RenewHomeAltar R9 G16 A13:C15,M11',
        'RepairGardenBench A17:I13,T1 P22 N11 D22',
    ),
    # Shrine: replenishment in stages, incense and processional upkeep.
    (
        'SetVotiveTea R11 A2:G11,C16 R12',
        'CountKitchenGifts F25 A6:O21,M12 G10 P23',
        'WashOfferingBowls D23 A1:C17,C18 D17 R14',
        'ReplenishIncense R13 R15 A10:O22,I14 G1',
        'RefitBellStand R16 N7 F6 P24',
        'UnpackScripture F9 A14:O23,G13 R5 /F28',
        'TieIncenseBundles N12 G6 R7 A9:I15,O24',
        'SellVotivePackets S19 A18:G7,H1 R2 G12',
    ),
)


# Preferred pitch (metres, yaw) and interrupted task pulled forward from
# the work counter. The seed lot remains the supplier, not the sales pitch.
PITCHES = (
    ((-157,-147,-90,'F4 N2'),(-159,-128,-90,'F8 N6'),(-158,-214,-90,'F1 N8'),
     (-159,-173,-90,'F12 N4'),(-159,-137,-90,'F16 N10'),(-151,-86,180,'F3 N18'),
     (-136,-78,180,'F5 N2'),(-150,-107,-90,'F1 N20'),(-154,-18,-90,'N4 F12'),
     (-149,36,-90,'N2 F7'),(-159,-230,-90,'F3 N6'),(-138,115,-90,'F8 N14')),
    ((-62,-50,180,'S1 F4'),(-43,-50,180,'A2:G9,O3'),(-36,-50,180,'A6:G17,C2'),
     (-29,-42,90,'S13 G35'),(-62,-77,0,'S9 F4'),(-44,-78,180,'S5 G17'),
     (-14,-81,180,'S17 F6'),(12,-48,180,'G12 F5'),(-30,-12,90,'S21 G1'),
     (-52,12,0,'G11 F3'),(-4,11,0,'G3 F16'),(17,12,0,'A10:G7,C8'),
     (-34,59,180,'S13 F12'),(-63,61,180,'G18 F2'),(-43,86,0,'G5 F8'),(-4,87,0,'S9 F1')),
    ((-12,-195,-90,'S3 F1'),(-26,-202,90,'S15 F4'),(-8,-206,180,'F4 G1'),
     (-33,-190,0,'S3 F1'),(-54,-191,0,'S15 F1'),(2,-199,180,'S3 A2:G4,O6'),
     (17,-195,0,'S15 A6:O9,G4'),(37,-205,-90,'S3 F1')),
    ((74,-108,-90,'A6:C1,C2,M3 P2'),(75,-91,-90,'A2:M5,C1 A5'),(75,-73,-90,'A10:C3,M2 P5'),
     (86,-106,0,'A6:C4,M4 P8'),(90,-42,90,'A6:C2,M6 P4'),(98,-48,180,'A14:C8,M1 P10'),
     (103,-10,180,'A1 P2'),(86,12,0,'A2:C1,M2 P6'),(117,12,180,'A5 P8'),
     (130,0,180,'A10:C2,M8 P4'),(89,8,-90,'A18:M6,C5 P6'),(124,69,180,'A1 P3')),
    ((173,-119,180,'D3 P6'),(186,-118,0,'D7 D4'),(186,-100,0,'D11 P1'),
     (198,-117,180,'D15 D1'),(168,-98,0,'D19 D13'),(173,-80,0,'A1:T4,I11'),
     (170,-54,0,'D3 D1'),(208,-55,0,'D7 P10'),(172,-67,180,'D11 P15'),
     (208,-65,180,'P1 D1'),(172,-27,0,'D15 P1'),(213,-27,0,'D19 D9'),
     (165,4,180,'D23 D12'),(216,8,0,'D1 A5:T4,I2'),(168,40,180,'P9 D11'),(169,62,180,'P4 D19')),
    ((-69,198,180,'R6 R3'),(-85,196,0,'R11 R10'),(-51,193,0,'R7 R2'),(-44,212,-90,'R4 R14'),
     (-75,212,180,'R6 R11'),(-32,212,180,'R10 R8'),(-68,225,0,'R6 R3'),(-37,225,0,'R12 R14')),
)


def variant(token):
    letter, number = token[0], int(token[1:])
    prefix, category = ('Trade',TRADE[letter]) if letter in TRADE else ('Trace',TRACE[letter])
    return f'SM_{prefix}_{category}_{number:02}'


def angle(degrees):
    return (degrees+180)%360-180


def append_item(items, key, model, pose, support=None):
    x,y,z,yaw = pose
    layer = 'Incidental' if model.startswith('SM_Trace_') else 'Functional' if items else 'Primary'
    items.append(dict(id=f'{key}_Item_{len(items)}', variant=model, offsetCm=[x,y,z], yawDeg=yaw,
                      supportId=support or 'Ground', layer=layer))


def tabletop(items, scene_id, models, catalog):
    support = items[-1]
    w,d,h = catalog[support['variant']]['spanCm']
    # Only the clear counters and public trestles have a full-width Top.
    category, number = support['variant'].split('_')[2:]
    if not (category=='Stall' and int(number)%4==2 or category=='Amenity' and int(number)%4 in (1,2)):
        raise ValueError('not a work surface')
    x,y,_ = support['offsetCm']
    spans = [catalog[name]['spanCm'][:2] for name in models]
    used = sum(a for a,b in spans)+6*(len(spans)-1)
    if used>w-6 or max(b for a,b in spans)>d-6:
        raise ValueError(f'{scene_id} support overflow')
    cursor = x-used//2
    for i,(name,(a,b)) in enumerate(zip(models,spans,strict=True)):
        dy = (-1 if i%2 else 1)*min(9,(d-b-6)//2)
        append_item(items,scene_id,name,(cursor+a//2,y+dy,h,0),support['id'])
        cursor += a+6


def compose(key, recipe, catalog):
    """Lay out each independent task on the work apron, heads facing the viewer."""
    task,*tokens = recipe.split()
    def station(token):
        body,_,extras = token.lstrip('/').partition(':')
        name = variant(body)
        w,d,_ = catalog[name]['spanCm']
        across = token.startswith('/')
        if across:
            w,d = d,w
        return name,w,d,90 if across else 0,[variant(s) for s in extras.split(',') if s]
    district,number = int(key[5]),int(key[-2:])
    *_,front = PITCHES[district-1][number-1]
    stations = list(map(station,tokens))
    near = list(map(station,front.split()))
    # High awnings belong behind the open counter, not over the viewing line.
    if any(catalog[s[0]]['spanCm'][2]>200 for s in near):
        stations,near = near,stations
    widths = [sum(s[1]+14 for s in row)-14 for row in (stations,near)]
    width = max(widths)+26
    depth = 12
    items = []
    for index,row in enumerate((stations,near)):
        left = -width//2+12
        cursor = left if (index+number)%2 else width//2-12-widths[index]
        longest = max(s[2] for s in row)
        for name,w,d,yaw,extras in row:
            y = depth+ceil(d/2)+round((longest-d)*(.85 if index else .25))
            append_item(items,key,name,(cursor+ceil(w/2),-y,0,yaw))
            if extras:
                tabletop(items,key,extras,catalog)
            cursor += w+14
        depth += longest+24
    return task,items,(width,depth)


def rect(point, w, d, yaw):
    x,y,_ = point
    if yaw%180:
        w,d = d,w
    return (x-w/2,y-d/2,x+w/2,y+d/2)


def overlaps(a,b,margin=0):
    return (a[0]<b[2]+margin and a[1]<b[3]+margin and b[0]<a[2]+margin and b[1]<a[3]+margin)


def reservations(layout):
    occupied = [(x-70,y-70,u+70,v+70) for x,y,u,v in map(sj.footprint_bounds,layout['Lots'])]
    for door in layout['Doors']:
        # Conservative reserved approach and full swing, including adjacent lots.
        occupied.append(rect(door['locationCm'],456,450,door['yawDeg']))
    routes = []
    for link in layout['Links']:
        if link['kind'] in ('air','roof'):
            continue
        radius = link['widthCm']/2+45
        for a,b in zip(link['pointsCm'],link['pointsCm'][1:]):
            target = routes if link['kind'] in ('street','lane','planting_edge','drainage') else occupied
            target.append((min(a[0],b[0])-radius,min(a[1],b[1])-radius,
                           max(a[0],b[0])+radius,max(a[1],b[1])+radius))
    return occupied,routes


def place(key, pitch, size, occupied, heights, bounds):
    """Find the nearest level bench facing a clear 2m aisle. A viewpoint can
    share a street, but a pad or its support must never occupy the route.
    """
    width,depth = size
    x,y,yaw,_ = pitch
    west,north,low,east,south,high = bounds
    obstacles,routes = occupied
    shifts = sorted(((i,j) for i in range(-25,26) for j in range(-25,26)),
                    key=lambda p: p[0]**2+p[1]**2)
    for i,j in shifts:
        center = (100*x+i*50,100*y+j*50,0)
        box = rect(center,width,depth,yaw)
        a,b,c,d = box
        if (a<west or b<north or c>east or d>south or any(overlaps(box,r,12) for r in routes)
                or any(overlaps(box,r,12) for r in obstacles)):
            continue
        patch = heights[504+floor(b/100):505+ceil(d/100),504+floor(a/100):505+ceil(c/100)]
        top = ceil(float(patch.max()))+5
        if top>high or patch.min()<max(45,low+15,top-27):
            continue
        anchor = sj.transform_cm((0,depth//2,top),center,yaw)
        aisle = rect(sj.transform_cm((0,-depth-100,0),anchor,yaw),width,200,yaw)
        if any(overlaps(aisle,r) for r in obstacles):
            continue
        obstacles.extend((box,aisle))
        return anchor,yaw
    raise ValueError(f'{key}: no clear street bench near {pitch}')


def resolve(seed, context, occupied):
    catalog,lots,links,districts,heights = context
    key = seed['id']
    district, number = districts[key],int(key[-2:])
    lot,link = lots[seed['lotId']],links[seed['linkId']]
    if districts[lot['id']]!=district or districts[link['id']]!=district or link['kind']!='street':
        raise ValueError(f'{key}: invalid approach')
    task,items,size = compose(key,WORK[district-1][number-1],catalog)
    bounds = catalog[f'SM_Street_D{district}_Connections']['boundsCm']
    pitch = PITCHES[district-1][number-1]
    width,depth = size
    # Reserve a return at the right edge for a street-integral hanging bracket.
    size = (width+100,depth)
    anchor,yaw = place(key,pitch,size,occupied,heights,bounds)
    for item in items:
        item['offsetCm'][0] -= 50
    rise = min(bounds[5]-28-anchor[2],320 if district==4 else 270)
    if rise>=196:
        append_item(items,key,f'SM_Light_StreetLantern_{1+number%4:02}',
                    (size[0]//2-49,48-depth,rise,0))
        items[-1]['layer'] = 'Fixture'
        if district==4 and rise>=250:
            sign = 'SM_Trade_Sign_06' if 'Wine' in task else 'SM_Trade_Sign_01'
            append_item(items,key,sign,(size[0]//2-49,102-depth,rise-78,0))
            items[-1]['layer'] = 'Fixture'
    else:
        rise = 0
    for item in items:
        world = sj.transform_cm(item['offsetCm'],anchor,yaw)
        item['offsetCm'] = list(map(round,sj.local_cm(world,seed['centerCm'],seed['yawDeg'])))
        item['yawDeg'] = angle(yaw+item['yawDeg']-seed['yawDeg'])
    # The long district spine is a route reference, not the camera position.
    # Project onto its real segment and supply a near-view anchor at the host.
    a,b = link['pointsCm']
    if a[1:]!=b[1:] or a[0]>=b[0]:
        raise ValueError('expected the frozen eastbound district spine')
    approach = [min(b[0],max(a[0],round(anchor[0]))),*a[1:]]
    eye = sj.transform_cm((0,-size[1]-190,170),anchor,yaw)
    eye[2] = round(float(heights[504+round(eye[1]/100),504+round(eye[0]/100)]))+175
    focus = sj.transform_cm((0,-size[1]//2,88),anchor,yaw)
    return dict(seed,task=task,adjacentUse=lot['use'],district=district,items=items,
                workAnchorCm=list(map(round,anchor)),workYawDeg=yaw,apronCm=list(size),bracketCm=rise,
                approachCm=approach,viewCm=list(map(round,eye)),targetCm=list(map(round,focus)))


def validate(rows, catalog):
    """Check contact planes and clear work surfaces before publishing any shard."""
    placed = set()
    for row in rows:
        ground = row['workAnchorCm'][2]-row['centerCm'][2]
        levels = {'Ground': ground}
        if not 6<=len(row['items'])<=14:
            raise ValueError(f"{row['id']}: expected 6..14 items")
        occupied = []
        for item in row['items']:
            stock = catalog[item['variant']]
            w,d,h = stock['spanCm']
            x,y,z = item['offsetCm']
            support = levels.get(item['supportId'])
            if stock['pivot']=='Suspension':
                support = ground + row['bracketCm'] - (78 if stock['category']=='Sign' else 0)
            if item['id'] in placed or support != z:
                raise ValueError(f"{item['id']}: detached or repeated item")
            if stock['pivot']=='Suspension':
                z -= h
            bounds = rect((x,y,z),w,d,item['yawDeg'])
            if any(lo < z+h and z < hi and overlaps(bounds,box) for lo,hi,box in occupied):
                raise ValueError(f"{item['id']}: occupied work surface")
            occupied.append((z,z+h,bounds))
            levels[item['id']] = z+h
            placed.add(item['id'])
    # Wall signs remain on the built architecture. Lamp arms are integral
    # to the corresponding street, at the registered apron height.
    expected = {k for k in catalog if k.startswith('SM_Trade_') and catalog[k]['pivot']=='BottomCenter'}
    used = {i['variant'] for r in rows for i in r['items']}
    if not expected <= used:
        raise ValueError(f'Unassigned freestanding trades: {sorted(expected-used)}')


def shipment_preview(scene, catalog):
    """True-scale district pitch with its actual apron, lamp and incidentals."""
    import bpy
    from math import radians
    from mathutils import Vector
    import build_shuangjin_doors_props as stock
    import build_shuangjin_details as detail
    import build_shuangjin_world_infra as infra

    stock.fbx.reset_scene_cm()
    view = bpy.context.scene
    stock.fbx.configure_cycles_oidn(view, samples=4, prefer_gpu=False)
    view.cycles.max_bounces = 2
    view.cycles.denoising_use_gpu = False
    view.world = bpy.data.worlds.new('Quay')
    view.world.use_nodes = True
    view.world.node_tree.nodes.get('Background').inputs[0].default_value = (.57,.6,.66,1)
    stock.preview_stock()
    pad = infra.PortMesh(catalog[f"SM_Street_D{scene['district']}_Connections"])
    infra.apron(pad,scene)
    for mat in pad.create(preview=True).data.materials:
        infra.preview_material(mat)
    for item in scene['items']:
        row = catalog[item['variant']]
        if row['artId']=='ART-030':
            obj = detail.instance(detail.make(row).mesh())
        else:
            obj = stock.model(row,preview=True)
        obj.location = sj.transform_cm(item['offsetCm'],scene['centerCm'],scene['yawDeg'])
        obj.rotation_euler.z = radians(item['yawDeg']+scene['yawDeg'])
    detail.shade()
    x,y,z = scene['workAnchorCm']
    bpy.ops.mesh.primitive_plane_add(size=4000,location=(x,y,z-12))
    bpy.ops.object.light_add(type='SUN', rotation=(.62,-.4,0))
    sun = bpy.context.object.data
    sun.energy, sun.angle = 2.6,.18
    eye,target = (Vector(scene[k]) for k in ('viewCm','targetCm'))
    eye += Vector(sj.transform_cm((0,-190,0),(0,0,0),scene['workYawDeg']))
    eye.z = z+175
    target.z += 22
    bpy.ops.object.camera_add(location=eye)
    camera = view.camera = bpy.context.object
    camera.rotation_euler = (target-eye).to_track_quat('-Z','Y').to_euler()
    camera.data.angle = radians(75)
    camera.data.clip_end = 3000
    stock.PREVIEW.mkdir(parents=True,exist_ok=True)
    view.render.filepath = str(stock.PREVIEW/(scene['id']+'_'+scene['task']+'.png'))
    bpy.ops.render.render(write_still=True)


def plans(layout, heights):
    """Shared derivation for both street supports and placement recipes."""
    lots,links = ({r['id']:r for r in layout[k]} for k in ('Lots','Links'))
    context = sj.load_catalog(),lots,links,layout['DistrictById'],heights
    occupied = reservations(layout)
    rows = [resolve(s,context,occupied) for s in layout['Scenes']]
    counts = Counter(r['district'] for r in rows)
    if tuple(counts[i] for i in range(1,7))!=(12,16,8,12,16,8) or len({r['task'] for r in rows})!=72:
        raise ValueError('scene coverage mismatch')
    validate(rows,context[0])
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    args = parser.parse_args([a for a in argv if a not in ('-NoProfile','-NonInteractive')])
    if args.preview:
        from build_shuangjin_world_infra import terrain
        heights = terrain()
    else:
        import numpy as np
        from PIL import Image
        with Image.open(sj.ROOT/'Staging/Terrain/T_Shuangjin_H16.png') as im:
            heights = (np.asarray(im,dtype=np.float32)-32768)*(100/128)
    rows = plans(sj.load_layout(),heights)
    if args.preview:
        catalog = sj.load_catalog()
        for scene in rows:
            if scene['id'].endswith('_01') or scene['id']=='SCN_D5_02':
                shipment_preview(scene,catalog)
        return
    pages = sj.write_table(OUTPUT,rows)
    if sj.read_table(OUTPUT)!=rows:
        raise ValueError('scene readback mismatch')
    print(f'SJ021: {len(rows)} scenes, 12/16/8/12/16/8, {sum(len(r["items"]) for r in rows)} items, {pages} pages')


if __name__=='__main__':
    main()
