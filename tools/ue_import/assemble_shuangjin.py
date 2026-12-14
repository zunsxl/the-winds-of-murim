"""ARCH-009 · SJ021 single World Partition writer. All coordinates in UE cm.

After ARCH-008 lint, saved readback and real-RHI T-ENG-13/16/28, in a disposable
mirror with *only* the previous city map and its OFPA roots removed:
  project Python: --plan MIRROR/Saved
  editor Template_Default: -ExecutePythonScript=.../assemble_shuangjin.py
  editor L_Shuangjin: -run=WorldPartitionBuilderCommandlet -Builder=PCGWorldPartitionBuilder
    -AllowCommandletRendering -GenerateComponentEditingModeNormal=true -IncludeGraphNames=PCG_Shuangjin_Foliage
  editor L_Shuangjin: -ExecutePythonScript=.../assemble_shuangjin.py -SJLock
  fresh editor L_Shuangjin: -ExecutePythonScript=.../assemble_shuangjin.py -SJPreview
  project Python: --stitch MIRROR/Saved
Use real RHI, -unattended -nop4 -nosound -RenderOffscreen -NoProfile -NonInteractive.
Never delete the source partition or use the editor previews as packaged evidence.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools/dcc')]
import shuangjin_common as sj
import import_shuangjin_assets as batch

MAP = '/Game/Maps/L_Shuangjin'
CITY = '/Game/Environment/Shuangjin/'
PCG = 'PCG_Shuangjin_Foliage'
TERRAIN = ROOT / 'Staging/Terrain'
STAGE = ROOT / 'Staging/City'
SEED = 108021
CELL = 3200
PREVIEWS = Path('Previews/ARCH-009')
LAYERS = ('WharfTimber', 'CanalFlagstone', 'CivicPlinth', 'TeahouseStone', 'TerraceAlley', 'ShrineHeadland')
HEIGHT = 'T_Shuangjin_H16.png'
PHASES = ('Day', 'Rain', 'Snow', 'Night')
CHANNELS = ('lit', 'basecolor', 'worldnormal', 'roughness', 'subsurface')

if batch.ue:
    import unreal as ue
    import assemble_home_valley as shared
    import build_shuangjin_materials_vfx as materials
    from ue_common import save_asset


# Retained plant families: sampling target, crown/ground radius in m, far cull in m.
PLANTS = {
    'Tree_Deciduous_01': (66, 6.8, 700), 'Tree_Deciduous_02': (68, 5.4, 700),
    'Tree_Deciduous_03': (70, 5.6, 700), 'Tree_Pine_01': (67, 5.2, 850), 'Tree_Pine_02': (68, 5.4, 850),
    'Bamboo_Grove_01': (75, 3.6, 550), 'Bamboo_Grove_02': (75, 3.8, 550),
    'Tree_Willow_01': (30, 7.2, 600), 'Tree_Willow_02': (30, 6.4, 600),
    'Rock_Cliff_01': (14, 14, 850), 'Rock_Cliff_02': (15, 10.5, 850),
    'Rock_Boulder_01': (55, 3.4, 450), 'Rock_Boulder_02': (70, 2.6, 450),
    'Rock_Scree_01': (25, 6.5, 400), 'Rock_Scree_02': (28, 5.2, 400),
    'Groundcover_Grass_01': (2250, .85, 95), 'Groundcover_ClearingTurf_01': (1700, .9, 80),
    'Groundcover_Wildflower_01': (480, .75, 110), 'Groundcover_Reed_01': (290, .9, 130),
    'Groundcover_Shrub_01': (340, 1.4, 150), 'Debris_Fern_01': (75, .85, 160),
    'Debris_FallenLog_01': (32, 2.1, 160), 'Debris_GroundStone_01': (90, .95, 160),
    'Debris_CobbleScatter_01': (105, 1.35, 160), 'Aquatic_WaterLily_01': (65, 1.25, 160),
    'Aquatic_SubmergedRush_01': (65, .6, 160),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_hash(path):
    require(not path.is_symlink(), f'Unexpected link: {path.name}')
    return sha256(path.read_bytes()).hexdigest()


def ready():
    return hasattr(batch,'Plan') and all((STAGE/f'Placement_D{d}.json').is_file() for d in range(1,7))


def placements(layout, catalog):
    """Authenticate all pages and replay ARCH-008, including offsets, dry cuts and connectors."""
    require(ready(), 'ARCH-008 required: SJ021 importer and Staging/City/Placement_D1..D6 tables')
    batch.check_placements(catalog)
    result = {}
    for d in range(1, 7):
        result.update((r['id'], r) for r in sj.read_table(STAGE/f'Placement_D{d}.json'))
    expected = batch.Plan(layout, catalog)
    expected.infrastructure()
    # Ground samples are independently checked against H16 when preparing the import.
    samples = {tuple(r['locationCm'][:2]): r['terrainCm'] for r in result.values() if 'seatBoxCm' in r}
    expected.buildings(lambda x, y: samples[x, y])
    expected.dressing()
    # atan2 can differ by one ulp between libc and the Windows editor.
    for key, row in result.items():
        replay = expected.rows[key]
        require(abs(replay['yawDeg'] - row['yawDeg']) < 1e-8, key+' stale placement yaw')
        replay['yawDeg'] = row['yawDeg']
    require(digest(result) == digest(expected.rows), 'Stale placement transforms: rerun ARCH-008 --resolve-plan')
    return result


def groups(rows, catalog):
    """One non-spatial owner per cell, one component per render/collision key."""
    cells = defaultdict(lambda: defaultdict(list))
    for item in rows.values():
        mesh = item['variant']
        stock = catalog[mesh]
        if item['layer'] in ('Vessel', 'Door') or stock['artId'] == 'ART-021':
            continue
        x, y, _ = item['locationCm']
        cell = (math.floor(x / CELL), math.floor(y / CELL))
        key = (mesh, item['materialClass'], item['shelteredInterior'], stock['collision'])
        cells[cell][key].append(item)
    for cell, bins in sorted(cells.items()):
        for index, (key, items) in enumerate(sorted(bins.items())):
            yield cell, f'SJCell_{cell[0]}_{cell[1]}', f'SJBatch_{index}', key, sorted(items, key=lambda r:r['id'])


def mappings(rows, catalog):
    for _, owner, component, _, items in groups(rows, catalog):
        for i, row in enumerate(items):
            yield dict(id=row['id'], actor=owner, component=component, instance=i)
    for key, row in rows.items():
        if row['layer'] == 'Door':
            yield dict(id=key, actor=key, component='PrimaryLeafMesh', instance=None)
        elif row['layer'] == 'Vessel':
            yield dict(id=key, actor=key, component='HullMeshComponent', instance=None)
        elif catalog[row['variant']]['artId'] == 'ART-021':
            yield dict(id=key, actor=key, component='StaticMeshComponent', instance=None)


def patch_height(destination, rows):
    """Cut only the indexed open-work seats. Keep the authored piers and cover fixed."""
    import numpy as np
    from PIL import Image
    with Image.open(TERRAIN/HEIGHT) as source:
        height = np.array(source)
    require(height.shape == (1009,1009) and height.dtype == np.uint16, 'Wrong landscape encoding')
    original = height.copy()
    seats = [r for r in rows.values() if 'seatBoxCm' in r]
    for row in seats:
        x,y,_ = row['locationCm']
        grade = (int(original[504+round(y/100),504+round(x/100)])-32768)*100/128
        require(round(grade,3) == row['terrainCm'], row['id']+' stale pad elevation')
        west,north,east,south,z = row['seatBoxCm']
        # Include every vertex of intersected triangles, not just texel centres.
        left,right = 504+math.floor(west/100), 504+math.ceil(east/100)
        top,bottom = 504+math.floor(north/100), 504+math.ceil(south/100)
        patch = height[top:bottom+1,left:right+1]
        np.minimum(patch, 32768+math.floor(z*128/100), out=patch)
    y,x = np.nonzero(original != height)
    require(np.all((x>249)&(x<739)&(y>224)&(y<784)), 'Landscape change outside city')
    Image.fromarray(height).save(destination)
    print(f'SJ021 Landscape: {len(seats)} open works, {len(x)} lowered vertices, exterior collar unchanged')
    return height


def grade(height, x, y):
    # Match the Landscape diagonal; bilinear height leaves floating roots on steps.
    u,v = x/100+504, y/100+504
    i,j = math.floor(u), math.floor(v)
    a,b = u-i,v-j
    h = height[j,i]*(1-max(a,b)) + height[j+1,i+1]*min(a,b)
    h += height[j,i+1]*max(a-b,0) + height[j+1,i]*max(b-a,0)
    return (float(h)-32768)*100/128


class Exclusions:
    """Conservative world envelopes indexed into the same 32 m cells as the dressing."""
    def __init__(self):
        self.cells = defaultdict(list)

    @staticmethod
    def cells_for(a,b,c,d):
        for i in range(math.floor(a/CELL), math.floor(c/CELL)+1):
            for j in range(math.floor(b/CELL), math.floor(d/CELL)+1):
                yield i,j

    def add(self, points, pad=0):
        x,y = zip(*(p[:2] for p in points))
        box = min(x)-pad,min(y)-pad,max(x)+pad,max(y)+pad
        for cell in self.cells_for(*box):
            self.cells[cell].append(box)

    def occupied(self, x, y, radius):
        for cell in self.cells_for(x-radius,y-radius,x+radius,y+radius):
            for a,b,c,d in self.cells[cell]:
                if a-radius <= x <= c+radius and b-radius <= y <= d+radius:
                    return True
        return False


def reservations(layout, rows, catalog):
    exclude = Exclusions()
    for r in layout['Links']:
        if r['kind'] == 'planting_edge':
            continue
        for a,b in zip(r['pointsCm'],r['pointsCm'][1:]):
            exclude.add((a,b), r['widthCm']/2 + 28)
    for r in layout['Cover']:
        exclude.add((r['boxCm'][:2],r['boxCm'][3:5]), 28)
    for door in layout['Doors']:
        rule = layout['DoorsIndex']['variants'][door['variant']]
        exclude.add([door['locationCm']], rule['clearWidthCm'] + rule['slideDistanceCm'] + 46)
    for r in layout['Berths']:
        exclude.add((r['centerCm'],r['shoreACm'],r['shoreBCm']), 70)
    for scene in sj.read_table(STAGE/'Scenes/Scenes.json'):
        exclude.add((scene['viewCm'],scene['targetCm']), 100)
    for item in rows.values():
        stock = catalog[item['variant']]
        if stock['category'] == 'Street':
            # World-space meshes: exclude individual paved runs, not a district AABB.
            for _,points in batch.geometry(stock)[0]:
                exclude.add(points, 20)
        elif stock['artId'] != 'ART-021' and not item['shelteredInterior']:
            a,b,_,c,d,_ = stock['boundsCm']
            exclude.add([sj.transform_cm((x,y,0), item['locationCm'],item['yawDeg'])
                         for x in (a,c) for y in (b,d)], 80 if item['layer']=='Vessel' else 20)
    return exclude


def planting(layout, rows, catalog, height):
    exclude = reservations(layout, rows, catalog)
    strips = [r['pointsCm'] for r in layout['Links'] if r['kind']=='planting_edge']
    # The rush has a 36 cm skirt below its origin. Sample real shallow margins
    # instead of suspending it above a deep canal bed. Reserve large stones first.
    import numpy as np
    ys,xs = np.nonzero((height > 32768-75) & (height < 32768-10))
    shallows = [((int(i)-504)*100,(int(j)-504)*100) for i,j in zip(xs,ys)
                if 250<i<738 and 225<j<783 and not exclude.occupied((int(i)-504)*100,(int(j)-504)*100,60)]
    woody = Exclusions()
    for key,(limit,metres,_) in sorted(PLANTS.items(),key=lambda pair:-pair[1][1]):
        rng = random.Random(f'{SEED}/{key}')
        water = key.startswith('Aquatic')
        tall = key.startswith(('Tree','Bamboo','Rock'))
        radius = metres * 100
        count = 0
        for attempt in range(limit*80):
            if count == limit:
                break
            x,y = rng.randint(-17200,23400),rng.randint(-27900,27900)
            if 'Rush' in key:
                if not shallows:
                    break
                x,y = shallows.pop(rng.randrange(len(shallows)))
            elif water:
                x = rng.randint(-17800,3400)
                y = rng.choice((-6400,7200)) + rng.choice((-1,1))*rng.randint(380,990)
            elif 'Willow' in key:
                y = rng.choice((-6400,7200)) + rng.choice((-1,1))*rng.randint(850,2200)
            elif key.startswith(('Tree_Pine','Rock')):
                y = rng.randint(16100,27500)
            elif attempt%3 == 0:
                a,b = rng.choice(strips)
                x,y = rng.randint(a[0],b[0]),a[1]+rng.randint(-60,60)
            elif 'Bamboo' in key:
                x = rng.randint(8550,23100)
            if not (-25500+radius < x < 23500-radius and abs(y)<28000-radius):
                continue
            if exclude.occupied(x,y,radius) or woody.occupied(x,y,radius*.55):
                continue
            z = grade(height,x,y)
            if 'Rush' in key:
                z += 32
            elif water:
                if z > -40:
                    continue
                z = 2.5
            else:
                if z < 4 or ('Reed' in key and z>300):
                    continue
                if max(abs(grade(height,x+u,y+v)-z) for u,v in ((30,0),(-30,0),(0,30),(0,-30))) > (12 if tall else 5):
                    continue
                z -= 4 if tall else 1.2
            if tall or water:
                woody.add([(x,y)], radius*.55)
            yield dict(id=f'{key}_{count:04}', family=key, point=[x,y,round(z,2),rng.randrange(360)])
            count += 1
        require(count, 'Empty PCG branch: '+key)


def plan_signature(folder, rows, catalog):
    maps = {p:file_hash(TERRAIN/p) for p in [HEIGHT, *(f'T_Shuangjin_Mask_{k}.png' for k in LAYERS)]}
    # Street hulls and inspection lenses are also PCG exclusions.
    maps.update({k:file_hash(ROOT/r['mesh']) for k,r in catalog.items() if r['category']=='Street'})
    return dict(schemaVersion=1, revision=sj.REVISION, inputs=digest([rows,catalog,maps]),
                scenes=file_hash(STAGE/'Scenes/Scenes.json'),
                height=file_hash(folder/HEIGHT), sites=file_hash(folder/'Sites.json'),
                placement=file_hash(folder/'Instances.json'))


def plan_sites(saved):
    layout,catalog = sj.load_layout(),sj.load_catalog()
    rows = placements(layout,catalog)
    folder = saved/'SJ021'
    folder.mkdir(exist_ok=True, parents=True)
    require(not folder.is_symlink(), 'Linked plan directory')
    marker = folder/'Plan.json'
    marker.unlink(missing_ok=True)
    require((saved/PREVIEWS).resolve()==saved/PREVIEWS, 'Linked preview directory')
    (saved/PREVIEWS/'complete.json').unlink(missing_ok=True)
    require(not (folder/HEIGHT).is_symlink(), 'Linked H16 output')
    height = patch_height(folder/HEIGHT,rows)
    sites = list(planting(layout,rows,catalog,height))
    for name,records in [('Sites',sites),('Instances',list(mappings(rows,catalog)))]:
        path = folder/f'{name}.json'
        for old in folder.glob(name+'_[0-9][0-9][0-9].json'):
            old.unlink()
        sj.write_table(path,records)
        require(sj.read_table(path)==sorted(records,key=lambda r:r['id']),name+' readback mismatch')
    require({r['id'] for r in sj.read_table(folder/'Instances.json')}==rows.keys(), 'Incomplete ID map')
    signature = plan_signature(folder,rows,catalog)
    marker.write_text(json.dumps(signature,sort_keys=True),encoding='utf8')
    print(f'SJ021: {len(rows)} placements, {len(catalog)} designs, {len(sites)} plants/rocks, '
          f'{len(layout["Cover"])} covers, {len(layout["Doors"])} doors, {len(layout["Berths"])} berths')
    print('SJ021 semantic SHA-256:',digest(signature))


def read_plan(saved):
    folder = saved/'SJ021'
    layout,catalog = sj.load_layout(),sj.load_catalog()
    rows = placements(layout,catalog)
    signature = sj.read_json(folder/'Plan.json')
    require(signature == plan_signature(folder,rows,catalog), 'Stale city plan or terrain; rerun --plan')
    require(sj.read_table(folder/'Instances.json') == sorted(mappings(rows,catalog),key=lambda r:r['id']),
            'Stale instance keys')
    sites = defaultdict(list)
    for item in sj.read_table(folder/'Sites.json'):
        sites[item['family']].append(item['point'])
    require(sites.keys()==PLANTS.keys(), 'Incomplete planting plan')
    return layout,catalog,rows,sites,digest(signature)


def load(path):
    asset = ue.EditorAssetLibrary.load_asset(path)
    require(asset, f'Missing {path}')
    return asset


def props(obj, **fields):
    for key, value in fields.items():
        obj.set_editor_property(key, value)


def spawn(cls, label, xyz, yaw=0, folder='Port', tags=(), permanent=True):
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
        cls, ue.Vector(*xyz), ue.Rotator(yaw=yaw))
    require(actor, f'Failed to spawn {label}')
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.tags = list(tags)
    if permanent:
        shared._set_always_loaded(actor)
        require(not actor.get_editor_property('is_spatially_loaded'), label+' must be resident')
    return actor


def cpd(component, dry, index):
    # Set serialized defaults, not the transient SetCustomPrimitiveData runtime copy.
    for i, value in enumerate((*variation(index), float(dry))):
        component.set_default_custom_primitive_data_float(i, value)


def place(mesh, label, pos, yaw=0, folder='Port', *, dry=False, permanent=True, solid=True):
    a = spawn(ue.StaticMeshActor, label, pos, yaw, folder, permanent=permanent)
    comp = a.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
    cpd(comp, dry, label)
    return comp


def new_level(level):
    require(not ue.EditorAssetLibrary.does_asset_exist(MAP), 'Refusing to replace an existing partition')
    require(level.new_level(MAP, is_partitioned_world=True), 'Cannot create WorldPartition map')
    # UE creates sibling assets on initial save. Move both into this map's tree
    # before saving the partition; no dependency on a sibling redirector.
    for suffix in ('Merged', 'Instanced'):
        src = MAP + '_HLODLayer_' + suffix
        dst = MAP + '/HLOD/HLODLayer_' + suffix
        if ue.EditorAssetLibrary.does_asset_exist(src):
            require(ue.EditorAssetLibrary.rename_asset(src, dst), f'Cannot relocate {src}')
            save_asset(load(dst), suffix)
    return ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()


def actors():
    return ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()


def mesh_library():
    _,specs = batch.manifest()
    materials.bind_meshes(specs)  # read-only mode: imported XYZ, collision, slots, LODs and sockets
    meshes = {key:load(item.ue_package_dir+'/'+key) for key,(item,_,_) in specs.items()}
    inherited = {'SM_'+key for key in PLANTS} | {'SM_YunchuanDeltaHorizon','SM_LanternWard_Skyline'}
    spec = (ROOT/'docs/specs/v0.2.1-technical-spec.md').read_text(encoding='utf8')
    for rule in batch.parse_art_contract(spec).deliverables:
        stem = Path(rule.filename).stem
        if stem in inherited:
            meshes[stem] = load(rule.ue_package_dir+'/'+stem)
            shared._mesh_unit_scale(meshes[stem],rule.model_rule.height_m)
            inherited.remove(stem)
    require(not inherited, f'Missing retained mesh contracts: {inherited}')
    return meshes


def check_landscape(snapshot):
    proxies = [a for a in snapshot if isinstance(a, ue.LandscapeStreamingProxy)]
    count = sum(len(p.get_components_by_class(ue.LandscapeComponent)) for p in proxies)
    require(len(proxies)==4 and count==64, f'Landscape: {len(proxies)} proxies, {count} components')
    require(max(p.get_actor_bounds(False)[1].z for p in proxies)>500, 'Flat landscape; enable GPU RHI')
    return proxies


def landscape(world, meshes, rows):
    masks = {k:str(TERRAIN/f'T_Shuangjin_Mask_{k}.png') for k in LAYERS}
    land = ue.MurimLandscapeImportLibrary.import_shuangjin_landscape(
        world, str(ROOT/'Saved/SJ021'/HEIGHT), masks, '/Game/Core/M_MurimShuangjinLandscape', 'MurimTerrain')
    require(land, 'ImportShuangjinLandscape failed')
    rvts = [load('/Game/Core/RVT_Shuangjin_'+key) for key in ('Surface','Height')]
    props(land, runtime_virtual_textures=rvts)
    for rvt in rvts:
        volume = spawn(ue.RuntimeVirtualTextureVolume,rvt.get_name(),(-50400,-50400,-5000))
        volume.set_actor_scale3d(ue.Vector(100800,100800,32000))
        props(volume.get_editor_property('virtual_texture_component'),virtual_texture=rvt)
    for proxy in [land,*check_landscape(actors())]:
        proxy.set_folder_path('Estuary/Landscape')
        shared._set_always_loaded(proxy)
    for key in ('EstuaryWater','CanalNetwork'):
        row = rows[key]
        water = place(meshes[row['variant']],key,row['locationCm'],row['yawDeg'],solid=False)
        mi = water.get_material(0)
        bounds = ue.MaterialEditingLibrary.get_material_instance_vector_parameter_value(mi,'FlowMapBoundsMinMax')
        require((bounds.r,bounds.g,bounds.b,bounds.a)==(-50400,-50400,50400,50400),key+' flow bounds')
        # Same single-sided winding as the ARCH-008 above-water swatch.
        props(water,reverse_culling=True,cast_shadow=False,component_tags=['StaticMeshComponent'])
        water.get_owner().tags = [key]
    for stem,pos in [('SM_YunchuanDeltaHorizon',(0,0,0)),('SM_LanternWard_Skyline',(-120000,0,0))]:
        comp = place(meshes[stem],stem,pos,solid=False)
        props(comp,reverse_culling=stem=='SM_YunchuanDeltaHorizon',cast_shadow=False)


def batch_component(actor, label):
    subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    root = subsystem.k2_gather_subobject_data_for_instance(actor)[0]
    handle,reason = subsystem.add_new_subobject(ue.AddNewSubobjectParams(
        parent_handle=root,new_class=ue.InstancedStaticMeshComponent))
    api = ue.SubobjectDataBlueprintFunctionLibrary
    comp = api.get_associated_object(api.get_data(handle))
    require(comp, f'Cannot create {label}: {reason}')
    props(comp,component_tags=[label])
    comp.set_mobility(ue.ComponentMobility.STATIC)
    return comp


def variation(key):
    rng = random.Random(f'{SEED}/{key}')
    return rng.random(),rng.uniform(.3,.7),rng.random()


def dress(rows, catalog, meshes):
    owners = {}
    for (x,y),owner,label,(name,_,dry,collision),items in groups(rows,catalog):
        if owner not in owners:
            actor = spawn(ue.Actor,owner,(x*CELL,y*CELL,0),folder='Cells',tags=[owner])
            actor.root_component.set_mobility(ue.ComponentMobility.STATIC)
            owners[owner] = actor
        comp = batch_component(owners[owner],label)
        comp.set_static_mesh(meshes[name])
        comp.set_collision_profile_name('NoCollision' if collision=='none' else 'BlockAll')
        if catalog[name]['counted']:
            comp.set_cull_distances(*((3200,4800) if catalog[name]['artId']=='ART-030' else (10500,12000)))
        cpd(comp,dry,owner+label)
        comp.set_num_custom_data_floats(3)
        transforms = [ue.Transform(location=ue.Vector(*r['locationCm']),rotation=ue.Rotator(yaw=r['yawDeg'])) for r in items]
        comp.add_instances(transforms,False,True)
        require(comp.get_instance_count()==len(items), owner+'/'+label)
        for i,r in enumerate(items):
            for slot,value in enumerate(variation(r['id'])):
                require(comp.set_custom_data_value(i,slot,value,i==len(items)-1 and slot==2),r['id'])
    ue.log(f'[SJ9] {len(owners)} resident cell owners')


def cover_records(layout):
    for row in sorted(layout['Cover'],key=lambda r:r['id']):
        lo,hi = row['boxCm'][:3],row['boxCm'][3:]
        yield row,ue.Vector(*lo),ue.Vector(*hi)


def shelter(layout):
    # The native fallback is NotPlaceable. ConvertActors uses World::SpawnActor
    # directly and removes the empty editor owner, unlike viewport placement.
    editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    owner = spawn(ue.Actor,'SJ021_Metadata',(0,0,0))
    editor.convert_actors([owner],ue.MurimCityFallbackDataActor,'')
    actor, = [a for a in actors() if isinstance(a,ue.MurimCityFallbackDataActor)]
    shared._set_always_loaded(actor)
    actor.set_actor_label('SJ021_Fallback')
    boxes,links = [],[]
    for row,lo,hi in cover_records(layout):
        box = ue.MurimCookedCoverBoxRecord()
        props(box,id=row['id'],min_cm=lo,max_cm=hi)
        boxes.append(box)
        volume = spawn(ue.MurimInteriorShelterVolume,'Dry_'+row['id'],((lo+hi)*.5).to_tuple(),
                       folder='Shelters',tags=[shared.TAG_CLEARING_EXCLUDE,row['id']])
        props(volume,building_id=row['ownerId'],fog_suppression_alpha=1.)
        volume.get_component_by_class(ue.BoxComponent).set_box_extent((hi-lo)*.5)
    for row in layout['Links']:
        if row['kind']=='air':
            link = ue.MurimCookedAirLinkRecord()
            props(link,id=row['id'],points_cm=[ue.Vector(*p) for p in row['pointsCm']])
            links.append(link)
    props(actor,data_revision=sj.REVISION,fallback_cover_boxes=boxes,fallback_air_links=links)


def working_door(d, variants, meshes):
    name, variant = d['doorId'], d['variant']
    require(d['initialState'] == 'Closed', name + ' not closed')
    from build_shuangjin_kits import door_mount
    xyz, yaw = door_mount(d, variants)
    a = spawn(ue.MurimDoorActor, name, xyz, yaw, 'Doors', (variant,name), permanent=True)
    w, h = (variants[variant][k] for k in ('clearWidthCm', 'clearHeightCm'))
    props(a, door_id=name, building_id=d['buildingId'], clear_opening_cm=w, hinge_sign=d.get('hingeSign', 1))
    # ARCH-001's plain C++ DoorVariant is not reflected. Retain the manifest
    # variant on the actor for the runtime fix; build the exact closed pose here.
    paired = variant in ('CourtyardGate', 'DoubleHinged')
    sliding = variant == 'SlidingLattice'
    parts = {c.get_name(): c for c in a.get_components_by_class(ue.SceneComponent)}
    mesh = meshes['SM_Door_' + variant + '_01']
    for side in ('Primary', 'Secondary'):
        leaf = parts[side + 'LeafMesh']
        parts[side + 'LeafCollisionBox'].set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if side == 'Secondary':
            pivot = parts['SecondaryLeafPivot']
            pivot.set_visibility(paired, True)
            if not paired:
                continue
            props(pivot, relative_location=ue.Vector(w, 0, 0), relative_rotation=ue.Rotator(yaw=180))
        leaf.set_static_mesh(mesh)
        cpd(leaf, False, name+side)
        leaf.set_visibility(True)
        leaf.set_collision_profile_name('MurimDoorLeaf')
        leaf.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
    center = 0 if sliding else w / 2
    span = w / 2 if paired else w
    slide = variants[variant]['slideDistanceCm']
    for key, cx, rx, ry in (('InteractHitBox', center, w / 2, 28),
                            ('ClearanceZone', center + slide / 2, (w + slide) / 2 + span * .27, 35 if sliding else span + 6)):
        parts[key].set_box_extent(ue.Vector(rx, ry, h / 2))
        props(parts[key], relative_location=ue.Vector(cx, 0, h / 2))
    sill = a.get_actor_transform().transform_location(ue.Vector(center, 0, 0))
    require(math.dist((sill.x, sill.y, sill.z), d['locationCm']) <= 2, name + ' sill misalignment')


def berths(layout, catalog, meshes):
    for berth in layout['Berths']:
        key,name = berth['id'],berth['design']
        stock = catalog[name]
        length,beam,height = stock['spanCm']
        actor = spawn(ue.MurimBerthActor,key,berth['centerCm'],berth['yawDeg'],'Waterfront',
                      ['MurimBerth',key,berth['loadId']])
        actor.assign_hull_mesh(meshes[name])
        actor.configure_berth(key,materials.SETTINGS.index(berth['waterSetting']),length/2,beam/2,height,
                              ue.Vector(*berth['shoreACm']),ue.Vector(*berth['shoreBCm']))
        cpd(actor.get_component_by_class(ue.StaticMeshComponent),False,key)


def foliage(sites):
    graph = shared._new_clean_pcg_graph(PCG)
    builder = shared._PCGBuilder(graph, SEED)
    builder.build_v020_clearing_exclude_node(-1250, -400)
    for i, (key, pts) in enumerate(sorted(sites.items())):
        y = i*350
        source, config = builder.add(ue.PCGCreatePointsSettings, -1000, y)
        points = []
        for j, (x, v, z, yaw) in enumerate(pts):
            loc = ue.Vector(x, v, z)
            pt = shared._pcg_point(loc, ue.Transform(location=loc, rotation=ue.Rotator(yaw=yaw)))
            pt.set_editor_property('seed', SEED + i*10000 + j)
            points.append(pt)
        props(config, points_to_create=points)
        props(source, node_title=key)
        packed = builder.attach_cpd_quad(source, blossom_flag=float(key=='Tree_Deciduous_03'),
                                         snow_lo=0, snow_hi=0, x=-730, y=y)
        family = {'Rock': 'Rocks', 'Debris': 'Debris', 'Aquatic': 'Aquatic'}.get(key.split('_')[0], 'Foliage')
        cull = PLANTS[key][2]*100
        solid = key.startswith(('Tree', 'Bamboo', 'Rock'))
        descriptor = shared._make_mesh_descriptor(
            f'/Game/Environment/Assets/{family}/SM_{key}', use_hism=family in ('Foliage', 'Aquatic'),
            cull_start_cm=int(cull*.85), cull_end_cm=cull, collision_profile='MurimTerrain' if solid else 'NoCollision',
            cast_shadow=solid, cast_contact_shadow=False, wpo_disable_distance_cm=12000 if family != 'Rocks' else 0)
        builder.spawn_meshes(packed, [(descriptor, 1)], x=0, y=y)
    save_asset(graph, PCG)
    volume = spawn(ue.PCGVolume, 'PCGVolume_Shuangjin_Foliage', (0, 0, 8000), permanent=True)
    volume.set_actor_scale3d(ue.Vector(504, 504, 150))
    comp = volume.get_editor_property('pcg_component')
    comp.set_graph(graph)
    props(comp, seed=SEED, generation_trigger=ue.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND, activated=True)
    ue.log(f'[SJ9] {len(sites)} live PCG branches')


def atmosphere():
    def sky_actor(cls, name, z, *tags):
        return spawn(cls, name, (0, 0, z), folder='Sky', tags=tags, permanent=True)

    for night in (False, True):
        tag = shared.TAG_MOON_LIGHT if night else shared.TAG_SUN_LIGHT
        actor = sky_actor(ue.DirectionalLight, tag, 5000, tag)
        comp = actor.light_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.set_actor_rotation(ue.Rotator(pitch=35 if night else -35, yaw=-22 if night else 158), False)
        comp.set_intensity(0 if night else 9.4)
        comp.set_light_color(ue.LinearColor(*((.7, .82, 1, 1) if night else (1, .935, .84, 1))))
        props(comp, atmosphere_sun_light=not night, atmosphere_sun_light_index=int(night),
              cast_shadows=not night, cast_cloud_shadows=not night, cloud_shadow_strength=.34,
              contact_shadow_length=.045, light_source_angle=1.8 if night else .535,
              enable_light_shaft_bloom=not night, bloom_scale=.22, bloom_threshold=.42,
              dynamic_shadow_distance_movable_light=45000, dynamic_shadow_cascades=3)
    sky = sky_actor(ue.SkyAtmosphere, 'EstuarySky', 0).get_component_by_class(ue.SkyAtmosphereComponent)
    props(sky, mie_scattering_scale=.0022, mie_anisotropy=.68, rayleigh_scattering_scale=.036,
          aerial_pespective_view_distance_scale=2.1)  # UE 5.8 reflected spelling
    fill = sky_actor(ue.SkyLight, 'EstuaryBounce', 4200).light_component
    fill.set_mobility(ue.ComponentMobility.MOVABLE)
    props(fill, real_time_capture=True, lower_hemisphere_is_black=False, sky_distance_threshold=40000.,
          indirect_lighting_intensity=1.75)
    fill.set_intensity(.92)
    sphere = load('/Engine/EngineSky/SM_SkySphere')
    for mode, radius in (('Visible', 4500000), ('SkyCapture', 4300000)):
        dome = place(sphere, 'NightSkyDome_' + mode, (0, 0, 0), folder='Sky', permanent=True, solid=False)
        dome.set_material(0, load(shared.LIGHTING_DIR + '/MI_NightSkyDome_' + mode))
        scale = radius / sphere.get_bounds().box_extent.x
        dome.get_owner().set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(dome, cast_shadow=False, affect_distance_field_lighting=False,
              render_in_main_pass=mode=='Visible', visible_in_real_time_sky_captures=mode!='Visible')
    cloud = sky_actor(ue.VolumetricCloud, 'EstuaryClouds', 0).get_component_by_class(ue.VolumetricCloudComponent)
    props(cloud, material=load(shared.LIGHTING_DIR + '/MI_SkyCloud_HomeValley'),
          layer_bottom_altitude=4.6, layer_height=1.6, view_sample_count_scale=.7, reflection_view_sample_count_scale_value=.3)
    bank = load('/Game/VFX/SM_RidgeCloudBank_01')
    shared._mesh_unit_scale(bank, 85.)
    for angle in range(0, 360, 30):
        t = math.radians(angle)
        p = (196000*math.cos(t), 196000*math.sin(t), 19500 + 2800*math.sin(3*t))
        strip = place(bank, f'DeltaCloud_{angle}', p, angle+90, 'Sky', permanent=True, solid=False)
        strip.set_material(0, load('/Game/VFX/MI_RidgeCloud'))
        strip.set_cast_shadow(False)
    shaft = place(load('/Engine/BasicShapes/Cylinder'), shared.TAG_CANOPY_SHAFTS, (-8000, -5200, 1150),
                  folder='Sky', permanent=True, solid=False)
    shaft.get_owner().tags = [shared.TAG_CANOPY_SHAFTS]
    shaft.set_mobility(ue.ComponentMobility.MOVABLE)
    shaft.get_owner().set_actor_scale3d(ue.Vector(1.8, 1.8, 26))
    shaft.set_material(0, load('/Game/VFX/MI_CanopyLightShaft'))
    shaft.set_cast_shadow(False)
    fog = sky_actor(ue.ExponentialHeightFog, 'EstuaryHaze', 650, shared.TAG_HEIGHT_FOG).component
    props(fog, fog_density=.008, fog_height_falloff=.035, start_distance=5000., fog_max_opacity=.54,
          fog_inscattering_luminance=ue.LinearColor(.67, .79, .89, 1.), enable_volumetric_fog=True,
          volumetric_fog_distance=75000., volumetric_fog_extinction_scale=.58)
    for i, (x, y) in enumerate(((-33500, 0), (-6100, -6400), (-5200, 7200), (-94000, 8000))):
        pocket = spawn(ue.LocalFogVolume, f'CanalMist_{i}', (x, y, 80), folder='Sky',
                       tags=[shared.TAG_LOCAL_FOG], permanent=True)
        pocket.set_actor_scale3d(ue.Vector(240 if i in (0, 3) else 75, 110, 7))
        props(pocket.get_component_by_class(ue.LocalFogVolumeComponent), radial_fog_extinction=0.,
              height_fog_extinction=0., height_fog_falloff=1.35, fog_albedo=ue.LinearColor(.76, .84, .92, 1.))
    post = sky_actor(ue.PostProcessVolume, 'HarborACES', 0)
    settings = post.get_editor_property('settings')
    for k, v in dict(auto_exposure_min_brightness=-2.4, auto_exposure_max_brightness=3.1, auto_exposure_bias=.12,
                     auto_exposure_speed_up=20., auto_exposure_speed_down=20., color_grading_intensity=0.,
                     lumen_skylight_leaking=0.,
                     lumen_diffuse_color_boost=1.45, indirect_lighting_intensity=1.9,
                     film_toe=.39, bloom_intensity=.11, bloom_threshold=2.45, vignette_intensity=.1).items():
        settings.set_editor_property('override_' + k, True)
        settings.set_editor_property(k, v)
    props(post, unbound=True, enabled=True, settings=settings)
    fill.recapture_sky()


def effect(name, tag, pos, label=''):
    a = spawn(ue.NiagaraActor, 'NS_' + name + label, pos, folder='VFX', tags=[tag], permanent=True)
    nc = a.niagara_component
    nc.set_asset(load('/Game/VFX/NS_' + name))
    props(nc, auto_activate=False, bounds_scale=8.)


def weather():
    # Runtime pushes the indexed city cover grid before activating these slots.
    for name, tag, pos in (
        ('ValleyMist', shared.TAG_VALLEY_MIST_VFX, (-9400, -6400, 80)),
        ('RainPrecipitation', shared.TAG_RAIN_VFX, (-17200, -1800, 2400)),
        ('SnowPrecipitation', shared.TAG_SNOW_VFX, (-17200, -1800, 1900)),
        ('AutumnLeaves', shared.TAG_AUTUMN_LEAVES_VFX, (-7600, -5400, 920)),
        ('SpringBlossomPetals', shared.TAG_BLOSSOM_PETALS_VFX, (-6900, -5400, 1120)),
        ('SunlitMotes', shared.TAG_SUNLIT_MOTES_VFX, (-15000, -1800, 510)),
        ('Fireflies', shared.TAG_FIREFLIES_VFX, (-7300, 7200, 165)),
        ('WindGustStreaks', shared.TAG_WIND_GUST_VFX, (-17200, -1800, 830)),
    ):
        effect(name, tag, pos)


def local_sources(layout, rows, catalog):
    """Derive only from registered anchors. Don't substitute global weather for source effects."""
    links = {r['id']:r for r in layout['Links']}
    emitted = set()
    districts = layout['DistrictById'] | {f'D{i}':i for i in range(1,7)}
    for row in rows.values():
        key = row['id']
        tags = row['motionIds']
        d = districts[row['ownerId']]
        stock = catalog[row['variant']]
        w = stock['boundsCm'][5]
        sources = []
        if 'M09' in tags:
            for link in links.values():
                if link['kind']=='canal' and stock['category']=='Canal':
                    a,b = link['pointsCm'][-2:]
                    sources.append(('Floaters',[(a[0]+b[0])/2,(a[1]+b[1])/2,2],(180,150,16)))
        if 'W02' in tags:
            sources.append(('Drain',links[row['drainLink']]['pointsCm'][-1],(55,28,35)))
        # Select a representative fitted source of each kind per district.
        for tag,kind,offset,extent in (
            ('M10','Chimney',(0,0,w),(55,55,175)), ('M11','Cooking',(0,0,w),(30,30,95)),
            ('M12','Incense',(0,0,w),(22,22,85)), ('M14','Dust',(0,0,w+50),(65,65,70)),
            # Kit front drip ends and eave spring line: build_shuangjin_kits.shell.
            ('W01','Drip',(0,stock['boundsCm'][1],750),(35,35,190)), ('W03','Splash',(0,0,w),(70,65,40))):
            if tag=='W01' and stock['category']!='Kit':
                continue
            if tag in tags and (d,kind) not in emitted and (tag!='M14' or row['shelteredInterior']):
                sources.append((kind,sj.transform_cm(offset,row['locationCm'],row['yawDeg']),extent))
        for index,(kind,pos,extent) in enumerate(sources):
            emitted.add((d,kind))
            actor = spawn(ue.NiagaraActor,f'{kind}_{key}_{index}',pos,folder='VFX/Sources',tags=[key,'SJ_'+kind])
            comp = actor.niagara_component
            # Runtime must activate these through its phase/condition cache. Never
            # auto-start a storm effect on a clear morning or tick it through pause.
            props(comp,auto_activate=False)
            comp.set_asset(load(materials.MOTION+'NS_SJ_'+kind))
            comp.set_variable_vec3('User.SourceCenter',ue.Vector(*pos))
            comp.set_variable_vec3('User.SourceExtent',ue.Vector(*extent))
            comp.set_variable_float('User.SimulationSpeed',1.)
            comp.set_variable_float('User.SpawnRateScale',1.)
    require({kind for _,kind in emitted}==set(materials.LOCAL),'Missing local source system')


def light(key,pos,power,radius,*,shadow=False,low=False):
    tag = 'MurimLowTierInteriorFill' if low else 'MurimUrbanLight'
    actor = spawn(ue.PointLight,key,pos,folder='Lighting',tags=[tag,key])
    comp = actor.light_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_cast_shadows(shadow)
    comp.set_intensity(power)
    comp.set_light_color(ue.LinearColor(1.,.79 if low else .62,.58 if low else .32,1.))
    props(comp,attenuation_radius=radius,source_radius=12.,max_draw_distance=6000.,
          indirect_lighting_intensity=1.55,max_distance_fade_range=1500.,volumetric_scattering_intensity=.16)
    comp.set_visibility(False)


def lighting(layout,rows,catalog):
    entries = Counter()
    watts = {1:20.,2:23.,3:17.,4:32.,5:12.,6:18.}
    for row in rows.values():
        stock = catalog[row['variant']]
        if stock['artId']!='ART-028':
            continue
        kind,key = stock['category'],row['id']
        district = layout['DistrictById'][row['ownerId']]
        x,y,z = row['locationCm']
        if kind in ('HearthEmbers','SignalBeacon'):
            flame = 'BeaconFlame' if kind=='SignalBeacon' else 'HearthFlame'
            pos = (x,y,z+stock['spanCm'][2]*(.55 if kind=='SignalBeacon' else .9))
            effect(flame,'Murim'+flame+'Vfx',pos,key)
            if kind=='SignalBeacon':
                light('Fire_'+key,pos,45.,850.,shadow=True)
        if kind=='StreetLantern' and entries[district]==0 and district in (1,2,4):
            light('Entry_'+key,(x,y,z-50),watts[district],620.,shadow=True)
            entries[district] += 1
    # Local fills stay within the clear room box. No unshadowed light through a wall.
    lots = {r['id']:r for r in layout['Lots']}
    fills = Counter()
    for room in layout['Spaces']:
        lot = lots[room['buildingId']]
        d = layout['DistrictById'][lot['id']]
        if room['layout']=='LM_BeaconDeck':
            continue
        a,b,c,x,y,z = room['clearBoxCm']
        center = sj.transform_cm(((a+x)/2,(b+y)/2,(c+z)/2),lot['centerCm'],lot['yawDeg'])
        radius = min(x-a,y-b,z-c)/2-2
        if lot['kind']=='Landmark' or room['floor']==0 or d==4:
            scale = .7+.3*variation(room['id'])[0]
            light('Room_'+room['id'],center,watts[d]*scale,radius)
        if fills[d]<4:
            light('Bounce_'+room['id'],center,18.,radius,low=True)
            fills[d] += 1
    for link in layout['Links']:
        if link['kind']=='canal':
            x,y,z = link['pointsCm'][1]
            capture = spawn(ue.SphereReflectionCapture,link['id'],(x,y,z+200),folder='Lighting')
            props(capture.get_component_by_class(ue.SphereReflectionCaptureComponent),influence_radius=2200.)


def audit_dirty():
    api = ue.EditorLoadingAndSavingUtils
    for package in [*api.get_dirty_map_packages(),*api.get_dirty_content_packages()]:
        path = package.get_path_name()
        require(path==MAP or path.startswith((MAP+'/', '/Game/__ExternalActors__/Maps/L_Shuangjin/',
                                               '/Game/__ExternalObjects__/Maps/L_Shuangjin/')),
                'Foreign dirty package: '+path)


def assemble():
    layout,catalog,rows,sites,signature = read_plan(ROOT/'Saved')
    for root in ('Maps','__ExternalActors__/Maps','__ExternalObjects__/Maps'):
        require(not (ROOT/'Content'/root/'L_Shuangjin').exists(), 'Refusing to overwrite an existing city tree')
    meshes = mesh_library()
    audit_dirty()
    load('/Game/Core/MPC_SJMotion')
    materials.make_grid()  # Reject >32 candidates/cell before touching the map.
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    world = new_level(level)
    landscape(world,meshes,rows)
    shelter(layout)
    dress(rows,catalog,meshes)
    for door in layout['Doors']:
        working_door(door,layout['DoorsIndex']['variants'],meshes)
    berths(layout,catalog,meshes)
    atmosphere()
    weather()
    lighting(layout,rows,catalog)
    local_sources(layout,rows,catalog)
    foliage(sites)
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    audit_dirty()
    require(level.save_current_level(),'Map save failed')
    level.save_all_dirty_levels()
    ue.log(f'[SJ9] Saved {len(actors())} actors, semantic SHA-256: {signature}')
    ue.log_warning('[SJ9] Release requires runtime local-source activation, line rendering and contact probes; '
                   'saved anchors alone are not motion evidence.')


def check_transform(xf,row):
    delta = (xf.rotation.rotator().yaw-row['yawDeg']+180)%360-180
    require(math.dist(xf.translation.to_tuple(),row['locationCm'])<=.1 and abs(delta)<.01
            and math.dist(xf.scale3d.to_tuple(),(1,1,1))<.0001,row['id']+' transform mismatch')


def verify_cells(snapshot,rows,catalog):
    actual = {}
    for actor in snapshot:
        for tag in actor.tags:
            if not str(tag).startswith('SJCell_'):
                continue
            for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
                label, = comp.get_editor_property('component_tags')
                key = str(tag),str(label)
                require(key not in actual,'Duplicate '+str(key))
                actual[key] = comp
    total = 0
    for _,owner,label,(name,_,dry,collision),items in groups(rows,catalog):
        comp = actual.pop((owner,label))
        data = comp.get_editor_property('custom_primitive_data').get_editor_property('data')
        custom = comp.get_editor_property('per_instance_sm_custom_data')
        profile = 'NoCollision' if collision=='none' else 'BlockAll'
        require(comp.get_editor_property('static_mesh').get_name()==name and len(data)>=4 and data[3]==float(dry)
                and comp.get_instance_count()==len(items) and len(custom)==3*len(items)
                and str(comp.get_collision_profile_name())==profile,owner+'/'+label+' binding mismatch')
        for i,item in enumerate(items):
            check_transform(comp.get_instance_transform(i,world_space=True),item)
            require(math.dist(tuple(custom[3*i+j] for j in range(3)),variation(item['id']))<.00001,item['id'])
        total += len(items)
    require(not actual,'Stale instance groups')
    ue.log(f'[SJ9] {total} saved instances verified')


def verify_dynamic(snapshot,layout,rows):
    doors = {r['doorId']:r for r in layout['Doors']}
    berths_by_id = {r['id']:r for r in layout['Berths']}
    for actor in snapshot:
        if isinstance(actor,ue.MurimDoorActor):
            key = actor.get_editor_property('door_id')
            door = doors.pop(key)
            require(door['variant'] in actor.tags and door['buildingId']==actor.get_editor_property('building_id')
                    and actor.get_editor_property('hinge_sign')==door['hingeSign'],key)
            count = 1+int(door['variant'] in ('DoubleHinged','CourtyardGate'))
            profile = 'MurimDoorLeaf'
        elif isinstance(actor,ue.MurimBerthActor):
            key = actor.get_editor_property('berth_id')
            berth = berths_by_id.pop(key)
            for side in ('a','b'):
                p = actor.get_editor_property(f'shore_anchor_{side}_world_cm')
                require(math.dist(p.to_tuple(),berth['shore'+side.upper()+'Cm'])<=1,key+' displaced line')
            box = actor.get_component_by_class(ue.BoxComponent)
            require(str(box.get_collision_profile_name())=='BlockAll',key+' envelope')
            count,profile = 1,'NoCollision'
        else:
            continue
        check_transform(actor.get_actor_transform(),rows[key])
        comps = [c for c in actor.get_components_by_class(ue.StaticMeshComponent) if c.get_editor_property('static_mesh')]
        require(len(comps)==count and all(c.get_editor_property('static_mesh').get_name()==rows[key]['variant']
                and str(c.get_collision_profile_name())==profile for c in comps),key+' bad leaves/hull')
    require(not doors and not berths_by_id,'Missing resident doors or berths')
    sources = set()
    for actor in snapshot:
        if isinstance(actor,ue.NiagaraActor):
            asset = actor.niagara_component.get_asset()
            require(asset, 'Empty Niagara actor')
            if asset.get_path_name().startswith(materials.MOTION):
                sources.add(asset.get_name())
    require(sources=={'NS_SJ_'+kind for kind in materials.LOCAL},'Incomplete local emitter bindings')


def verify_cover(snapshot,layout):
    fallback, = [a for a in snapshot if isinstance(a,ue.MurimCityFallbackDataActor)]
    require(fallback.get_editor_property('data_revision')==sj.REVISION,'Wrong fallback revision')
    links = {r['id']:r['pointsCm'] for r in layout['Links'] if r['kind']=='air'}
    for link in fallback.get_editor_property('fallback_air_links'):
        require([list(p.to_tuple()) for p in link.points_cm]==links.pop(link.id),'Displaced fallback air link')
    volumes = [a for a in snapshot if isinstance(a,ue.MurimInteriorShelterVolume)]
    by_id = {str(a.tags[1]):a for a in volumes}
    require(not links and len(by_id)==len(volumes)==len(layout['Cover']),'Missing air links or cover')
    for (row,lo,hi),box in zip(cover_records(layout),fallback.get_editor_property('fallback_cover_boxes'),strict=True):
        a = by_id.pop(row['id'])
        extent = a.get_component_by_class(ue.BoxComponent).get_scaled_box_extent()
        require(box.id==row['id'] and box.min_cm==lo and box.max_cm==hi and a.get_actor_location()==(lo+hi)*.5
                and extent==(hi-lo)*.5 and a.get_editor_property('building_id')==row['ownerId'],row['id'])


def verify_saved(lock=False):
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    require(world.get_path_name().split('.')[0]==MAP, 'Reopen the city partition first')
    layout,catalog,rows,sites,signature = read_plan(ROOT/'Saved')
    snapshot = list(actors())
    for actor in snapshot:
        if isinstance(actor,(ue.MurimDoorActor,ue.MurimBerthActor,ue.MurimCityFallbackDataActor,
                             ue.MurimInteriorShelterVolume,ue.PCGVolume)) or any(
                str(t).startswith('SJCell_') for t in actor.tags):
            require(not actor.get_editor_property('is_spatially_loaded'),actor.get_name()+' not resident')
    check_landscape(snapshot)
    verify_cells(snapshot,rows,catalog)
    verify_dynamic(snapshot,layout,rows)
    verify_cover(snapshot,layout)
    water = [a for a in snapshot if any(str(t) in ('EstuaryWater','CanalNetwork') for t in a.tags)]
    require(len(water)==2 and {str(a.tags[0]) for a in water}=={'EstuaryWater','CanalNetwork'},'Missing water sheets')
    for actor in water:
        key = str(actor.tags[0])
        check_transform(actor.get_actor_transform(),rows[key])
        comp = actor.static_mesh_component
        require(comp.get_editor_property('static_mesh').get_name()==rows[key]['variant']
                and comp.get_editor_property('reverse_culling') and not comp.get_editor_property('cast_shadow'),key)
    lights = [a for a in snapshot if 'MurimUrbanLight' in a.tags]
    count = sum(a.light_component.get_editor_property('cast_shadows') for a in lights)
    fills = sum('MurimLowTierInteriorFill' in a.tags for a in snapshot)
    require(0<count<=8 and 0<fills<=24,f'Urban shadow/fill count {count}/{fills}')
    volume, = [a for a in snapshot if isinstance(a,ue.PCGVolume)]
    expected = Counter(('SM_'+key,round(x,1),round(y,1),round(z,1))
                       for key,points in sites.items() for x,y,z,_ in points)
    actual = Counter((mesh.get_name(),*(round(v,1) for v in xf.translation.to_tuple()))
                     for mesh,xf in shared._instances(volume))
    require(expected==actual,f'PCG mismatch missing={(expected-actual).total()} extra={(actual-expected).total()}')
    pcg = volume.get_editor_property('pcg_component')
    if lock:
        volume.modify()
        props(pcg,activated=False)
        audit_dirty()
        require(ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level(),'Cannot lock generated foliage')
    else:
        require(not pcg.get_editor_property('activated'),'Run -SJLock before preview')
    ue.log(f'[SJ9] Reopened {len(rows)} placements; {actual.total()} PCG points; semantic SHA-256: {signature}')
    return signature


def views():
    scenes = sj.read_table(STAGE/'Scenes/Scenes.json')
    for d in range(1,7):
        scene = next(r for r in scenes if r['district']==d)
        yield f'D{d}',scene['viewCm'],scene['targetCm']


def preview_frames(out):
    import build_materials_vfx as graph
    editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    require(world.get_name()=='L_Shuangjin','Load the assembled partition')
    signature = verify_saved()
    sky, = [a.light_component for a in actors() if isinstance(a,ue.SkyLight)]
    sun, = [a for a in actors() if shared.TAG_SUN_LIGHT in a.tags]
    lights = [a.light_component for a in actors() if 'MurimUrbanLight' in a.tags]
    gbuffer = graph._build_gbuffer_pp_materials()
    grid = materials.make_grid()
    subsystem = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    camera = spawn(ue.SceneCapture2D,'Inspect',(0,0,0),permanent=False)
    cap = camera.capture_component2d
    rt = ue.RenderingLibrary.create_render_target2d(world,1280,720,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    graph._configure_preview_capture(cap,rt,75.)
    mpc = load(graph.MPC_PATH)
    settings = cap.get_editor_property('post_process_settings')
    props(settings,override_dynamic_global_illumination_method=True,
          dynamic_global_illumination_method=ue.DynamicGlobalIlluminationMethod.LUMEN,
          override_reflection_method=True,reflection_method=ue.ReflectionMethod.LUMEN)
    props(cap,post_process_settings=settings)
    hashes = {}
    for phase in PHASES:
        night,rain,snow = (float(phase==p) for p in ('Night','Rain','Snow'))
        sun.set_actor_rotation(ue.Rotator(pitch=-37.,yaw=-29.),False)
        sun.light_component.set_intensity(.15 if night else 5. if rain or snow else 9.4)
        for light_component in lights:
            light_component.set_visibility(bool(night))
        graph._set_mpc_state(world,mpc,dict(TimeOfDay01=(23 if night else 16)/24,WindTime=2.,
                             UrbanLightWeight=night,RainIntensity=rain,Wetness=rain,PuddleFill=rain,
                             SnowIntensity=snow,SnowCover=snow,FrostLevel=snow,SpringBlossomWeight=1.-snow),
                             {'SunDirection':(*(-sun.get_actor_forward_vector()).to_tuple(),0.)})
        sky.recapture_sky()
        for key,origin,target in views():
            loc = ue.Vector(*origin)
            rotation = ue.MathLibrary.find_look_at_rotation(loc,ue.Vector(*target))
            camera.set_actor_location_and_rotation(loc,rotation,False,True)
            editor.set_level_viewport_camera_info(loc,rotation)
            particles = None
            if rain or snow:
                pos = (origin[0],origin[1],origin[2]+(2000 if rain else 1500))
                particles = materials.preview_particles(world,subsystem,phase+'Precipitation',pos,grid)
            for _ in range(120):
                yield
            for channel in CHANNELS:
                post = None if channel=='lit' else gbuffer[channel]
                graph._apply_pp_blendable(cap,post)
                for _ in range(48 if post is None else 6):
                    cap.capture_scene()
                    yield
                name = f'{key}_{phase}_{channel}.png'
                ue.RenderingLibrary.export_render_target(world,rt,str(out),name)
                hashes[name] = file_hash(out/name)
                graph._apply_pp_blendable(cap,None,post)
            if particles:
                subsystem.destroy_actor(particles)
    subsystem.destroy_actor(camera)
    marker = dict(schemaVersion=1,signature=signature,tiles=hashes)
    (out/'complete.json').write_text(json.dumps(marker,sort_keys=True),encoding='ascii')


def stitch(saved):
    from PIL import Image
    folder = saved/PREVIEWS
    marker = sj.read_json(folder/'complete.json')
    require(marker['schemaVersion']==1 and marker['signature']==read_plan(saved)[-1],'Stale preview')
    out = ROOT/'Saved'/PREVIEWS
    out.mkdir(exist_ok=True,parents=True)
    for phase in PHASES:
        for channel in CHANNELS:
            sheet = Image.new('RGB',(2560,2160))
            for i,(key,_,_) in enumerate(views()):
                name = f'{key}_{phase}_{channel}.png'
                require(file_hash(folder/name)==marker['tiles'].pop(name), name+' modified')
                with Image.open(folder/name) as tile:
                    require(tile.size==(1280,720),name+' invalid dimensions')
                    if channel=='lit':
                        lo,hi = tile.convert('L').getextrema()
                        require(hi>lo,name+' blank frame')
                    sheet.paste(tile.convert('RGB'),(1280*(i%2),720*(i//2)))
            sheet.save(out/f'SJ021_{phase}_{channel}.png')
    require(not marker['tiles'],'Unexpected preview outputs')


if __name__=='__main__':
    if not batch.ue:
        if len(sys.argv)!=3 or sys.argv[1] not in ('--plan','--stitch'):
            raise SystemExit('Use --plan or --stitch with MIRROR/Saved')
        if not ready():
            print('BLOCKED: ARCH-008 required: SJ021 importer and Staging/City/Placement_D1..D6 tables')
            raise SystemExit(2)
        saved = Path(sys.argv[2]).absolute()
        require(saved.name=='Saved' and saved.resolve()==saved,'Expected a non-linked Saved directory')
        (plan_sites if sys.argv[1]=='--plan' else stitch)(saved)
    elif '-SJLock' in ue.SystemLibrary.get_command_line():
        verify_saved(lock=True)
    elif '-SJPreview' in ue.SystemLibrary.get_command_line():
        out = ROOT/'Saved'/PREVIEWS
        out.mkdir(exist_ok=True,parents=True)
        (out/'complete.json').unlink(missing_ok=True)
        for key,_,_ in views():
            for phase in PHASES:
                for channel in CHANNELS:
                    (out/f'{key}_{phase}_{channel}.png').unlink(missing_ok=True)
        materials.run_preview(preview_frames(out))
    else:
        assemble()
