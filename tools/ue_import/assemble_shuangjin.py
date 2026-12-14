"""ARCH-009 · SJ021 single World Partition writer. All coordinates in UE cm.

Follow the v0.2.1 spec's exact engine sequence in the disposable mirror.
After assembly, verify the relocated HLOD references and move the two generated
L_Shuangjin_HLODLayer_* redirects to Saved/ before PCG. Never remove source maps.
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
    from ue_common import load_or_create_asset, save_asset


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


def placements(layout, catalog):
    """Authenticate pages and replay ARCH-008."""
    batch.check_placements(catalog)
    result = {}
    for d in range(1, 7):
        result.update((r['id'], r) for r in sj.read_table(STAGE/f'Placement_D{d}.json'))
    expected = batch.Plan(layout, catalog)
    expected.infrastructure()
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
    cells = defaultdict(lambda: defaultdict(list))
    for item in rows.values():
        mesh = item['variant']
        stock = catalog[mesh]
        if item['layer'] in ('Vessel', 'Door') or stock['artId'] == 'ART-021':
            continue
        x, y, _ = item['locationCm']
        cell = (math.floor(x / CELL), math.floor(y / CELL), item['layer']=='Rebate')
        key = (mesh, item['materialClass'], item['shelteredInterior'], stock['collision'])
        cells[cell][key].append(item)
    for cell, bins in sorted(cells.items()):
        for index, (key, items) in enumerate(sorted(bins.items())):
            yield cell[:2], f'SJCell_{cell[0]}_{cell[1]}' + ('_Fit' if cell[2] else ''), f'SJBatch_{index}', key, sorted(items, key=lambda r:r['id'])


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


def checked_height(rows):
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(ROOT/'tools/terrain'))
    from generate_shuangjin_terrain import baseline_map, outside
    with Image.open(TERRAIN/HEIGHT) as source:
        height = np.array(source)
    require(height.shape == (1009,1009) and height.dtype == np.uint16, 'Wrong landscape encoding')
    collar = outside('H16', len(height))
    require(np.array_equal(height[collar], baseline_map('H16')[collar]), 'Landscape change outside city')
    seats = [r for r in rows.values() if 'seatBoxCm' in r]
    require(len(seats)==12, 'Incomplete OpenAir seats')
    for row in seats:
        x,y,_ = row['locationCm']
        grade = (int(height[504+round(y/100),504+round(x/100)])-32768)*100/128
        require(round(grade,3) == row['terrainCm'], row['id']+' stale pad elevation')
        west,north,east,south,z = row['seatBoxCm']
        # Include every vertex of intersected triangles, not just texel centres.
        left,right = 504+math.floor(west/100), 504+math.ceil(east/100)
        top,bottom = 504+math.floor(north/100), 504+math.ceil(south/100)
        patch = height[top:bottom+1,left:right+1]
        require(not row['padCutCm'] and patch.max() <= 32768+math.floor(z*128/100), row['id']+' pad obstructed')
    print(f'SJ021 Landscape: {len(seats)} open works, 0 pad cuts, 0 exterior collar deltas')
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
    def __init__(self):
        self.cells = defaultdict(list)

    @staticmethod
    def cells_for(a,b,c,d):
        for i in range(math.floor(a/CELL), math.floor(c/CELL)+1):
            for j in range(math.floor(b/CELL), math.floor(d/CELL)+1):
                yield i,j

    def add(self, points, pad=0, sightline=False):
        x,y = zip(*(p[:2] for p in points))
        box = min(x)-pad,min(y)-pad,max(x)+pad,max(y)+pad
        for cell in self.cells_for(*box):
            self.cells[cell].append((*box,sightline))

    def occupied(self, x, y, radius, sight_pad=0):
        reach = radius + sight_pad
        for cell in self.cells_for(x-reach,y-reach,x+reach,y+reach):
            for a,b,c,d,sightline in self.cells[cell]:
                margin = reach if sightline else radius
                if a-margin <= x <= c+margin and b-margin <= y <= d+margin:
                    return True
        return False


def reservations(layout, rows, catalog):
    exclude = Exclusions()
    for r in layout['Links']:
        if r['kind'] == 'planting_edge':
            continue
        for a,b in zip(r['pointsCm'],r['pointsCm'][1:]):
            exclude.add((a,b), r['widthCm']/2 + 28, sightline=r['kind'] in
                        ('street','lane','alley','stair','promenade','gallery','bridge','landing'))
    for r in layout['Cover']:
        exclude.add((r['boxCm'][:2],r['boxCm'][3:5]), 28)
    for door in layout['Doors']:
        rule = layout['DoorsIndex']['variants'][door['variant']]
        exclude.add([door['locationCm']], rule['clearWidthCm'] + rule['slideDistanceCm'] + 46)
    for r in layout['Berths']:
        exclude.add((r['centerCm'],r['shoreACm'],r['shoreBCm']), 70)
    for scene in sj.read_table(STAGE/'Scenes/Scenes.json'):
        exclude.add((scene['viewCm'],scene['targetCm']), 100, sightline=True)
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


def paving_mask():
    """One landscape vertex of clearance around each of the five hard finishes."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import maximum_filter
    paved = np.zeros((1009,1009), dtype=bool)
    for layer in LAYERS[:-1]:
        with Image.open(TERRAIN/f'T_Shuangjin_Mask_{layer}.png') as mask:
            require(mask.mode=='L' and mask.size==paved.shape, 'Invalid paving mask: '+layer)
            paved |= np.asarray(mask)>96
    return maximum_filter(paved, size=3)


def planting(layout, rows, catalog, height):
    exclude = reservations(layout, rows, catalog)
    strips = [r['pointsCm'] for r in layout['Links'] if r['kind']=='planting_edge']
    import numpy as np
    from scipy.ndimage import distance_transform_edt
    paved = paving_mask()
    # Both canal strips are hardscape throughout. Search the remaining estuary
    # banks instead of forcing a willow into paving to keep its branch alive.
    shore = distance_transform_edt(height>32768)
    ys,xs = np.nonzero(~paved & (shore>0) & (shore<=22))
    banks = [((int(i)-504)*100,(int(j)-504)*100) for i,j in zip(xs,ys)
             if 250<i<738 and 225<j<783]
    require(banks, 'No unpaved banks for willows')
    # Seat the 36 cm rush skirt in real shallows.
    ys,xs = np.nonzero((height > 32768-75) & (height < 32768-10))
    shallows = [((int(i)-504)*100,(int(j)-504)*100) for i,j in zip(xs,ys)
                if 250<i<738 and 225<j<783 and not exclude.occupied((int(i)-504)*100,(int(j)-504)*100,60)]
    woody = Exclusions()
    for key,(limit,metres,_) in sorted(PLANTS.items(),key=lambda pair:-pair[1][1]):
        rng = random.Random(f'{SEED}/{key}')
        water = key.startswith('Aquatic')
        canopy = key.startswith(('Tree','Bamboo'))
        tall = canopy or key.startswith('Rock')
        # Reeds use the narrow low bank, not an upland planting bed. The
        # district splats extend underwater; still exclude every paved mesh.
        reed = key=='Groundcover_Reed_01'
        # Loose ground stones and logs also break through the D4 paving.
        needs_bed = canopy or (not reed and key.startswith(('Groundcover','Debris')))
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
                x,y = rng.choice(banks)
            elif key.startswith(('Tree_Pine','Rock')):
                y = rng.randint(16100,27500)
            elif attempt%3 == 0:
                a,b = rng.choice(strips)
                x,y = rng.randint(a[0],b[0]),a[1]+rng.randint(-60,60)
            elif 'Bamboo' in key:
                x = rng.randint(8550,23100)
            if not (-25500+radius < x < 23500-radius and abs(y)<28000-radius):
                continue
            if needs_bed and paved[504+round(y/100),504+round(x/100)]:
                continue
            if exclude.occupied(x,y,radius,120 if canopy else 0) or woody.occupied(x,y,radius*.55):
                continue
            z = grade(height,x,y)
            if 'Rush' in key:
                z += 32
            elif water:
                if z > -40:
                    continue
                z = 2.5
            else:
                if z < 4 or (reed and (z>300 or shore[504+round(y/100),504+round(x/100)]>5)):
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
    maps.update({k:file_hash(batch.import_source(r['mesh'])) for k,r in catalog.items() if r['category']=='Street'})
    return dict(schemaVersion=1, revision=sj.REVISION, inputs=digest([rows,catalog,maps]),
                scenes=file_hash(STAGE/'Scenes/Scenes.json'),
                height=maps[HEIGHT], sites=file_hash(folder/'Sites.json'),
                placement=file_hash(folder/'Instances.json'))


def imported_catalog():
    # Replay ARCH-008 with its authenticated refitted bollards and authored
    # socket order, not the pre-refit, JSON-key-sorted stock catalogue.
    _, meshes = batch.manifest()
    return {name:row for name,(_,_,row) in meshes.items()}


def plan_sites(saved):
    layout,catalog = sj.load_layout(),imported_catalog()
    rows = placements(layout,catalog)
    folder = saved/'SJ021'
    folder.mkdir(exist_ok=True, parents=True)
    require(not folder.is_symlink(), 'Linked plan directory')
    marker = folder/'Plan.json'
    marker.unlink(missing_ok=True)
    require((saved/PREVIEWS).resolve()==saved/PREVIEWS, 'Linked preview directory')
    (saved/PREVIEWS/'complete.json').unlink(missing_ok=True)
    height = checked_height(rows)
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
    layout,catalog = sj.load_layout(),imported_catalog()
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
        world, str(TERRAIN/HEIGHT), masks, '/Game/Core/M_MurimShuangjinLandscape', 'MurimTerrain')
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


def cell_components(world,rows,catalog):
    # Duplicate empty templates by arity to avoid reconstructing dressed bodies.
    editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    template = spawn(ue.Actor,'SJCellTemplate',(0,0,0),folder='Cells')
    template.root_component.set_mobility(ue.ComponentMobility.STATIC)
    cells = defaultdict(list)
    for xy,owner,label,_,_ in groups(rows,catalog):
        cells[owner,xy].append(label)
    components = {}
    size = 0
    for (owner,(x,y)),labels in sorted(cells.items(),key=lambda pair:len(pair[1])):
        while size<len(labels):
            batch_component(template,labels[size])
            size += 1
        actor = editor.duplicate_actor(template,world,ue.Vector(x*CELL,y*CELL,0))
        require(actor and not actor.get_editor_property('is_spatially_loaded'),owner+' not resident')
        actor.set_actor_label(owner)
        actor.tags = [owner]
        for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            tag, = comp.get_editor_property('component_tags')
            components[owner,str(tag)] = comp
        require(all((owner,key) in components for key in labels),owner+' missing cell components')
    require(editor.destroy_actor(template),'Unable to remove cell template')
    ue.log(f'[SJ9] {len(cells)} resident cell owners with {len(components)} ISMs')
    return components


def dress(rows,catalog,meshes,components):
    for _,owner,label,(name,_,dry,collision),items in groups(rows,catalog):
        comp = components.pop((owner,label))
        comp.set_static_mesh(meshes[name])
        comp.set_collision_profile_name('NoCollision' if collision=='none' else 'BlockAll')
        stock = catalog[name]
        if stock['counted']:
            detail = stock['artId']=='ART-030'
            if detail or stock['category'] in ('InteriorLamp','HearthEmbers') or (dry and max(stock['spanCm'])<140):
                comp.set_cast_shadow(False)
            if detail:
                comp.set_cull_distances(2200,3000)
            elif dry and stock['artId']=='ART-026':
                comp.set_cull_distances(4000,5200)
            else:
                comp.set_cull_distances(10500,12000)
        cpd(comp,dry,owner+label)
        comp.set_num_custom_data_floats(3)
        transforms = [ue.Transform(location=ue.Vector(*r['locationCm']),rotation=ue.Rotator(yaw=r['yawDeg'])) for r in items]
        comp.add_instances(transforms,False,True)
        require(comp.get_instance_count()==len(items), owner+'/'+label)
        for i,r in enumerate(items):
            for slot,value in enumerate(variation(r['id'])):
                require(comp.set_custom_data_value(i,slot,value,i==len(items)-1 and slot==2),r['id'])
    require(not components,'Unused ISM components')


def cover_records(layout):
    for row in sorted(layout['Cover'],key=lambda r:r['id']):
        lo,hi = row['boxCm'][:3],row['boxCm'][3:]
        yield row,ue.Vector(*lo),ue.Vector(*hi)


def shelter(layout):
    # ConvertActors supports the NotPlaceable native fallback.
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
    # BeginPlay resolves by ID, falling back to the variant tag.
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


def contact_material():
    import build_materials_vfx as graph
    m = load_or_create_asset(MAP+'/Waterfront', 'M_VFX_BerthContact', ue.Material, ue.MaterialFactoryNew())
    graph._clear_material_expressions(m)
    props(m, blend_mode=ue.BlendMode.BLEND_ADDITIVE, shading_model=ue.MaterialShadingModel.MSM_UNLIT)
    # Restrict glints to the upper cap with world-space breakup.
    args = dict(P=graph._node(m,ue.MaterialExpressionWorldPosition),
                L=graph._node(m,ue.MaterialExpressionLocalPosition),
                T=materials.scalar(m,'ContactPhase',1), Strength=materials.scalar(m,'ContactStrength',0))
    mask = graph._shader_math(m,'Broken contact crests','FLOAT1',args, '''
        float a=T*6.2831853/2.5;
        float b=T*6.2831853/4.;
        float chop=sin(dot(P.xy,float2(.048,.031))+b)+.56*sin(P.y*.14-P.x*.08-a);
        float d=length(L.xy*float2(.021,.023))+.042*chop;
        float band=smoothstep(.74,.89,d)*(1.-smoothstep(.89,1.04,d));
        return step(49.,L.z)*band*smoothstep(-.65,.9,chop)*(.12+.48*Strength);
    ''',-260,120)
    materials.output(mask,ue.MaterialProperty.MP_OPACITY)
    materials.output(graph._const3(m,.30,.49,.45),ue.MaterialProperty.MP_EMISSIVE_COLOR)
    ue.MaterialEditingLibrary.recompile_material(m)
    materials.stats(m)
    save_asset(m,m.get_name())
    return m


def berths(layout, catalog, meshes):
    contact = contact_material()
    cord = load(CITY+'Waterfront/MI_SJ_CoastalBank_WharfTimberWrap_Exposed')
    for berth in layout['Berths']:
        key,name = berth['id'],berth['design']
        stock = catalog[name]
        length,beam,height = stock['spanCm']
        actor = spawn(ue.MurimBerthActor,key,berth['centerCm'],berth['yawDeg'],'Waterfront',
                      ['MurimBerth',key,berth['loadId']])
        actor.assign_hull_mesh(meshes[name])
        actor.configure_berth(key,materials.SETTINGS.index(berth['waterSetting']),length/2,beam/2,height,
                              ue.Vector(*berth['shoreACm']),ue.Vector(*berth['shoreBCm']))
        cpd(actor.get_editor_property('hull_mesh_component'),False,key)
        for side in ('a','b'):
            actor.get_editor_property(f'mooring_line_{side}_mesh').set_material(0,cord)
        actor.get_editor_property('water_disturbance_collar').set_material(0,contact)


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
    sky_actor(ue.PostProcessVolume, 'HarborACES', 0)
    fill.recapture_sky()


def calibrate(snapshot):
    # Reduce detached contact shadows, retain dark-room detail through openings
    # without unshadowed directional fills or artificial skylight leaks.
    sun, = [a for a in snapshot if shared.TAG_SUN_LIGHT in a.tags]
    sun.modify()
    props(sun.light_component,shadow_bias=.21,shadow_slope_bias=.26)
    post, = [a for a in snapshot if isinstance(a,ue.PostProcessVolume)]
    post.modify()
    settings = post.get_editor_property('settings')
    for k, v in dict(auto_exposure_min_brightness=-.85, auto_exposure_max_brightness=3.1, auto_exposure_bias=.12,
                     auto_exposure_speed_up=20., auto_exposure_speed_down=20., color_grading_intensity=0.,
                     lumen_skylight_leaking=0.,local_exposure_shadow_contrast_scale=.31,
                     color_gamma_shadows=ue.Vector4(1.,1.,1.,1.15),
                     local_exposure_highlight_contrast_scale=.8,
                     lumen_diffuse_color_boost=1.6, indirect_lighting_intensity=2.4,
                     film_toe=.39, bloom_intensity=.11, bloom_threshold=2.45, vignette_intensity=.1).items():
        settings.set_editor_property('override_' + k, True)
        settings.set_editor_property(k, v)
    props(post, unbound=True, enabled=True, settings=settings)


def effect(name, tag, pos, label=''):
    a = spawn(ue.NiagaraActor, 'NS_' + name + label, pos, folder='VFX', tags=[tag], permanent=True)
    nc = a.niagara_component
    nc.set_asset(load('/Game/VFX/NS_' + name))
    props(nc, auto_activate=False, bounds_scale=2. if name in ('HearthFlame','BeaconFlame') else 8.)


def weather():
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
            # The runtime phase/condition cache controls activation.
            props(comp,auto_activate=False,bounds_scale=2.)
            comp.set_asset(load(materials.MOTION+'NS_SJ_'+kind))
            comp.set_variable_vec3('User.SourceCenter',ue.Vector(*pos))
            comp.set_variable_vec3('User.SourceExtent',ue.Vector(*extent))
            comp.set_variable_float('User.SimulationSpeed',1.)
            comp.set_variable_float('User.SpawnRateScale',1.)
    require({kind for _,kind in emitted}==set(materials.LOCAL),'Missing local source system')


# SJ021 frontage schedule: power, radius, hanging shop bays, outdoor work scenes.
# Resolve owners to placed fixtures (including the ten D4 dining frontages),
# never to lot centroids. Most wharf lanterns are on the western freight row.
STREET_POOLS = {
    1: (22.,560.,(1,5,9,13,17,21,25,29,30,31),()),
    2: (25.,560.,(),(1,2,3,5,6,7,9,11,13,14,15,16)),
    3: (18.,520.,(1,),(1,2,4,5,7,8)),
    4: (44.,680.,(1,5,6,9,10,13,17,18,21,23,25,26,29,33),(1,2,3,4,5,6,7,8,9,11)),
    5: (10.,440.,(3,39),(1,9,15)),
    6: (16.,500.,(3,),(1,3,5,7)),
}
SHADOW_BAYS = {'BLD_D1_029','SCN_D2_01','SCN_D3_01','BLD_D4_001','BLD_D4_033','SCN_D4_05','SCN_D6_07'}
# Ground-floor kitchens, dining rooms and workshops. Every live fire also
# receives a fitted room pool; other ember fixtures retain their emissive mesh.
HEARTH_BAYS = {1:(5,31),2:(6,38),3:(11,21),4:(25,26),5:(7,55),6:(3,14)}
FEATURED_ROOMS = {'BLD_D1_017_Sp_01','BLD_D2_050_Sp_01','BLD_D3_001_Sp_01',
                  'BLD_D4_027_Sp_01','BLD_D4_023_Sp_02','BLD_D4_024_Sp_02',
                  'BLD_D4_028_Sp_02','BLD_D5_001_Sp_01'}


def street_bays():
    bays = {}
    for d,(power,radius,shops,scenes) in STREET_POOLS.items():
        bays.update({f'BLD_D{d}_{i:03}':(power,radius) for i in shops})
        bays.update({f'SCN_D{d}_{i:02}':(power,radius) for i in scenes})
    return bays


def light(key,pos,power,radius,*,shadow=False,low=False,room=False):
    tag = 'MurimLowTierInteriorFill' if low else 'MurimUrbanLight'
    actor = spawn(ue.PointLight,key,pos,folder='Lighting',tags=[tag,key])
    comp = actor.light_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_cast_shadows(shadow)
    comp.set_intensity(power)
    comp.set_light_color(ue.LinearColor(1.,.79 if low else .64,.58 if low else .30,1.))
    distance,fade = (2400.,600.) if low else (2600.,600.) if room else (4200.,1000.)
    props(comp,attenuation_radius=radius,source_radius=12.,max_draw_distance=distance,
          indirect_lighting_intensity=1.45,max_distance_fade_range=fade,volumetric_scattering_intensity=.16)
    comp.set_visibility(False)


def lighting(layout,rows,catalog):
    bays = street_bays()
    hearths = {f'BLD_D{d}_{i:03}' for d,indices in HEARTH_BAYS.items() for i in indices}
    lots = {r['id']:r for r in layout['Lots']}
    featured = set(FEATURED_ROOMS)
    watts = {1:20.,2:23.,3:17.,4:32.,5:12.,6:18.}
    for row in rows.values():
        stock = catalog[row['variant']]
        if stock['artId']!='ART-028':
            continue
        kind,key = stock['category'],row['id']
        owner = row['ownerId']
        x,y,z = row['locationCm']
        if kind=='StreetLantern' and owner in bays:
            light('Entry_'+key,(x,y,z-45),*bays.pop(owner),shadow=owner in SHADOW_BAYS)
        elif kind=='SignalBeacon':
            tower = owner=='LM_HarborShrine'
            pos = (x,y,z+stock['spanCm'][2]*.55)
            effect('BeaconFlame','MurimBeaconFlameVfx',pos,key)
            light('Fire_'+key,pos,55. if tower else 22.,950. if tower else 560.,shadow=tower)
        elif kind=='HearthEmbers' and (owner in hearths or lots[owner]['kind']=='Landmark'):
            hearths.discard(owner)
            featured.add(row['spaceId'])
            effect('HearthFlame','MurimHearthFlameVfx',(x,y,z+stock['spanCm'][2]*.9),key)
    require(not bays and not hearths, f'Missing street/hearth fixtures: {bays}, {hearths}')
    # Local fills stay within the clear room box. No unshadowed light through a wall.
    fills = Counter()
    for room in layout['Spaces']:
        lot = lots[room['buildingId']]
        d = layout['DistrictById'][lot['id']]
        if room['layout']=='LM_BeaconDeck':
            continue
        a,b,c,x,y,z = room['clearBoxCm']
        center = sj.transform_cm(((a+x)/2,(b+y)/2,(c+z)/2),lot['centerCm'],lot['yawDeg'])
        radius = min(x-a,y-b,z-c)/2-4
        if lot['kind']=='Landmark' or room['id'] in featured:
            featured.discard(room['id'])
            scale = .7+.3*variation(room['id'])[0]
            light('Room_'+room['id'],center,watts[d]*scale,radius,room=True)
        if fills[d]<4:
            light('Bounce_'+room['id'],center,18.,radius,low=True)
            fills[d] += 1
    require(not featured, f'Missing rooms: {featured}')
    for link in layout['Links']:
        if link['kind']=='canal':
            x,y,z = link['pointsCm'][1]
            capture = spawn(ue.SphereReflectionCapture,link['id'],(x,y,z+200),folder='Lighting')
            props(capture.get_component_by_class(ue.SphereReflectionCaptureComponent),influence_radius=2200.)


def foreign_dirty():
    api = ue.EditorLoadingAndSavingUtils
    paths = {p.get_path_name() for p in [*api.get_dirty_map_packages(),*api.get_dirty_content_packages()]}
    return {p for p in paths if p!=MAP and not p.startswith((MAP+'/', '/Game/__ExternalActors__/Maps/L_Shuangjin/',
                                                             '/Game/__ExternalObjects__/Maps/L_Shuangjin/'))}


def audit_dirty(on_load=frozenset()):
    unexpected = foreign_dirty()-on_load
    require(not unexpected,'Foreign dirty packages: '+str(sorted(unexpected)))


def assemble():
    layout,catalog,rows,sites,signature = read_plan(ROOT/'Saved')
    for root in ('Maps','__ExternalActors__/Maps','__ExternalObjects__/Maps'):
        require(not (ROOT/'Content'/root/'L_Shuangjin').exists(), 'Refusing to overwrite an existing city tree')
    audit_dirty()
    load('/Game/Core/MPC_SJMotion')
    batch.make_grid()  # Reject >32 candidates/cell before touching the map.
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    world = new_level(level)
    components = cell_components(world,rows,catalog)
    meshes = mesh_library()
    landscape(world,meshes,rows)
    shelter(layout)
    dress(rows,catalog,meshes,components)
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


def verify_berth(actor,berth,stock):
    key = berth['id']
    length,beam,height = stock['spanCm']
    for field,value in (('water_setting_index',materials.SETTINGS.index(berth['waterSetting'])),
                        ('half_length_cm',length/2),('half_beam_cm',beam/2),('hull_height_cm',height)):
        require(actor.get_editor_property(field)==value,key+' '+field)
    box = actor.get_component_by_class(ue.BoxComponent)
    require(str(box.get_collision_profile_name())=='BlockAll',key+' envelope')
    hull = actor.get_editor_property('hull_mesh_component')
    collar = actor.get_editor_property('water_disturbance_collar')
    require(hull.static_mesh.get_name()==berth['design'] and collar.get_material(0).get_name()=='M_VFX_BerthContact',key)
    parts = [hull,collar]
    for side in ('a','b'):
        line = actor.get_editor_property(f'mooring_line_{side}_mesh')
        parts.append(line)
        count = line.get_instance_count()
        require(count>0 and line.is_visible(),key+' missing line '+side)
        start = line.get_instance_transform(0,world_space=True).transform_location(ue.Vector(0,0,-50))
        end = line.get_instance_transform(count-1,world_space=True).transform_location(ue.Vector(0,0,50))
        socket = hull.get_socket_location('Line'+side.upper())
        require((start-socket).length()<=1 and math.dist(end.to_tuple(),berth['shore'+side.upper()+'Cm'])<=1,
                key+' displaced line '+side)
    require(all(c.get_collision_enabled()==ue.CollisionEnabled.NO_COLLISION for c in parts),key+' moving collision')


def verify_dynamic(snapshot,layout,rows,catalog):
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
            check_transform(actor.get_actor_transform(),rows[key])
            verify_berth(actor,berth,catalog[berth['design']])
            continue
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
                comp = actor.niagara_component
                name = asset.get_name()
                center,valid = comp.get_variable_vec3('User.SourceCenter')
                extent,has_extent = comp.get_variable_vec3('User.SourceExtent')
                require(name[3:] in actor.tags and valid and has_extent and min(extent.to_tuple())>0
                        and math.dist(center.to_tuple(),actor.get_actor_location().to_tuple())<.1
                        and not comp.get_editor_property('auto_activate'),name+' invalid source binding')
                sources.add(name)
    require(sources=={'NS_SJ_'+kind for kind in materials.LOCAL},'Incomplete local emitter bindings')
    ue.log(f'[SJ9] {len(layout["Doors"])} doors, {len(layout["Berths"])} hulls with paired lines and collars, '
           f'{len(sources)} local Niagara systems with source bindings')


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


def retired_meshes():
    """Migration set is a contract difference, never a wildcard over Content."""
    def packages(version):
        text = (ROOT/f'docs/specs/{version}-technical-spec.md').read_text(encoding='utf8')
        return {r.ue_package_dir+'/'+Path(r.filename).stem for r in batch.parse_art_contract(text).deliverables
                if r.rel_path.startswith('Staging/Meshes/Shuangjin/') and r.ue_package_dir.startswith(CITY)}
    obsolete = packages('v0.2.0') - packages('v0.2.1')
    require(len(obsolete)==37 and not any(p in name for name in obsolete for p in batch.PROTECTED),
            'Unexpected city package migration')
    return sorted(obsolete)


def migrate_packages(lock):
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.wait_for_completion()
    api = ue.EditorAssetLibrary
    pending = [p for p in retired_meshes() if api.does_asset_exist(p)]
    require(lock or not pending, 'Retired meshes still present')
    for path in pending:
        refs = api.find_package_referencers_for_asset(path,False)
        require(not refs and isinstance(load(path),ue.StaticMesh),f'{path} cannot retire: {refs}')
    for path in pending:
        require(api.delete_asset(path), 'Cannot retire '+path)
    for root in (CITY.rstrip('/'),MAP):
        for data in registry.get_assets_by_path(root,recursive=True):
            require(not data.is_redirector(), 'Unexpected redirector '+str(data.package_name))
    ue.log(f'[SJ9] Retired {len(pending)} unreferenced meshes; 0 city redirects')


def lining(name,rule):
    # ARCH-006 swept stop schedule, reflected as a pair by rotating the full
    # symmetric rebate. Five collision members, never a box across the opening.
    from build_shuangjin_kits import corners,reveals
    path = MAP+'/Doors/'+name
    if ue.EditorAssetLibrary.does_asset_exist(path):
        return load(path)
    data = ue.DynamicMesh()
    boxes = []
    for x,y,z,w,d,h,_ in reveals({'hingeSign':-1},rule):
        xf = ue.Transform(location=ue.Vector(x,y,z))
        ue.GeometryScript_Primitives.append_box(data,ue.GeometryScriptPrimitiveOptions(),xf,w,d,h)
        boxes.append(('UBX',corners(x,y,z+h/2,w,d,h)))
    uv = ue.Transform()
    uv.scale3d = ue.Vector(400,400,400)
    api = ue.GeometryScript_UVs
    project, = [k for k in dir(api) if k.replace('_','')=='setmeshuvsfromboxprojection']
    getattr(api,project)(data,0,uv,ue.GeometryScriptMeshSelection())
    opts = ue.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_tangents=True)
    mesh,status = ue.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(data,path,opts)
    require(status==ue.GeometryScriptOutcomePins.SUCCESS,name)
    wood = load(CITY+'Architecture/MI_SJ_Architecture_TimberWrap')
    mesh.set_material(0,wood)
    require(mesh.get_material(0)==wood,name+' timber')
    batch.import_boxes(mesh,boxes)
    save_asset(mesh,name)
    return mesh


def fit_stops(world,layout,catalog,snapshot,lock):
    lots = {r['id'] for r in layout['Lots'] if r['kind']=='Modular'}
    trim = {}
    for d in layout['Doors']:
        if d['buildingId'] not in lots:
            continue
        name = 'SM_Rebate_'+d['variant']
        dry = d['hingeSign']<0 or d['variant']=='SlidingLattice'
        catalog[name] = dict(artId='ART-024',collision='UBX',counted=False)
        key = d['doorId']+'_Fit'
        trim[key] = dict(id=key,layer='Rebate',materialClass='Timber',variant=name,shelteredInterior=dry,
                         locationCm=d['locationCm'],yawDeg=d['yawDeg']+(0 if dry else 180))
    if lock and not any(str(t).endswith('_Fit') for a in snapshot for t in a.tags):
        meshes = {'SM_Rebate_'+k:lining('SM_Rebate_'+k,v) for k,v in layout['DoorsIndex']['variants'].items()}
        dress(trim,catalog,meshes,cell_components(world,trim,catalog))
    return trim


def verify_saved(lock=False):
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    require(world.get_path_name().split('.')[0]==MAP, 'Reopen the city partition first')
    layout,catalog,rows,sites,signature = read_plan(ROOT/'Saved')
    trim = fit_stops(world,layout,catalog,actors(),lock)
    snapshot = list(actors())
    for actor in snapshot:
        if isinstance(actor,(ue.MurimDoorActor,ue.MurimBerthActor,ue.MurimCityFallbackDataActor,
                             ue.MurimInteriorShelterVolume,ue.PCGVolume)) or any(
                str(t).startswith('SJCell_') for t in actor.tags):
            require(not actor.get_editor_property('is_spatially_loaded'),actor.get_name()+' not resident')
    check_landscape(snapshot)
    ue.log('[SJ9] ALandscape: 4 proxies, 64 components')
    verify_cells(snapshot,rows|trim,catalog)
    verify_dynamic(snapshot,layout,rows,catalog)
    verify_cover(snapshot,layout)
    # Floaters carry the CanalNetwork owner tag too; only mesh actors are sheets.
    water = [a for a in snapshot if isinstance(a,ue.StaticMeshActor)
             and any(str(t) in ('EstuaryWater','CanalNetwork') for t in a.tags)]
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
    pools = Counter(str(a.tags[1]).split('_')[0] for a in lights)
    flames = Counter(a.niagara_component.get_asset().get_name() for a in snapshot if isinstance(a,ue.NiagaraActor))
    require(pools['Entry']==len(street_bays()) and pools['Fire']==flames['NS_BeaconFlame']==5
            and 40<=pools['Room']<=55 and 10<=flames['NS_HearthFlame']<=14, 'Incomplete lighting schedule')
    ue.log(f"[SJ9] Street/room/beacon pools {pools['Entry']}/{pools['Room']}/{pools['Fire']}; "
           f"shadows/fills {count}/{fills}; live hearths {flames['NS_HearthFlame']}")
    volume, = [a for a in snapshot if isinstance(a,ue.PCGVolume)]
    # Compare directly, not via unstable .05 rounding ties.
    expected = sorted(('SM_'+key,x,y,z) for key,points in sites.items() for x,y,z,_ in points)
    actual = sorted((mesh.get_name(),*xf.translation.to_tuple()) for mesh,xf in shared._instances(volume))
    worst = 0.
    for planned,placed in zip(expected,actual,strict=True):
        error = math.dist(planned[1:],placed[1:])
        require(planned[0]==placed[0] and error<=.01,f'PCG mismatch: {planned} vs {placed}')
        worst = max(worst,error)
    ue.log(f'[SJ9] Max PCG displacement {worst:.6f} cm')
    pcg = volume.get_editor_property('pcg_component')
    if lock:
        # Niagara can mark systems dirty on PostLoad. Never save them: lock only
        # the current level/OFPA, rejecting any new foreign write from this step.
        on_load = foreign_dirty()
        ue.log('[SJ9] Excluded PostLoad packages: '+str(sorted(on_load)))
        calibrate(snapshot)
        if pcg.get_editor_property('activated'):
            volume.modify()
            props(pcg,activated=False)
        audit_dirty(on_load)
        require(ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level(),'Cannot lock generated foliage')
    else:
        require(not pcg.get_editor_property('activated'),'Run -SJLock before preview')
    migrate_packages(lock)
    ue.log(f'[SJ9] Reopened {len(rows)} placements; {len(actual)} PCG points; semantic SHA-256: {signature}')
    return signature


def views():
    scenes = sj.read_table(STAGE/'Scenes/Scenes.json')
    for d in range(1,7):
        scene = next(r for r in scenes if r['district']==d)
        yield f'D{d}',scene['viewCm'],scene['targetCm']
    yield 'Berth',(-15550,-6120,192),(-15000,-5710,50)
    yield 'Arch',(-1800,-1050,180),(-1740,-250,220)
    yield 'Gate',(-6430,-27420,642),(-6310,-26799,640)
    yield 'Gallery',(8450,-13950,830),(8000,-13560,1060)
    yield 'Study',(16255,-26520,1465),(16057,-26384,1385)
    yield 'Beacon',(-5570,22340,4570),(-5876,22060,4460)


def preview_frames(out):
    import build_materials_vfx as graph
    editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    require(world.get_name()=='L_Shuangjin','Load the assembled partition')
    signature = verify_saved()
    sky, = [a.light_component for a in actors() if isinstance(a,ue.SkyLight)]
    sun, = [a for a in actors() if shared.TAG_SUN_LIGHT in a.tags]
    moon, = [a for a in actors() if shared.TAG_MOON_LIGHT in a.tags]
    fog, = [a.component for a in actors() if shared.TAG_HEIGHT_FOG in a.tags]
    lights = [a.light_component for a in actors() if 'MurimUrbanLight' in a.tags]
    flames = [a.niagara_component for a in actors() if 'MurimHearthFlameVfx' in a.tags or 'MurimBeaconFlameVfx' in a.tags]
    gbuffer = graph._build_gbuffer_pp_materials()
    grid = batch.make_grid()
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
        # Drive both the sky dome MPC and the emitters: leaving the sun above
        # the horizon feeds a daytime capture back into the night skylight.
        sun.set_actor_rotation(ue.Rotator(pitch=30. if night else -37.,yaw=-29.),False)
        moon.set_actor_rotation(ue.Rotator(pitch=-30. if night else 37.,yaw=151.),False)
        sun.light_component.set_intensity(0. if night else 5. if rain or snow else 9.4)
        moon.light_component.set_intensity(.56*night)
        moon.light_component.set_light_color(ue.LinearColor(.76,.85,1.,1.))
        sky.set_intensity(.14 if night else .92)
        sky.set_light_color(ue.LinearColor(*((.34,.44,.66,1.) if night else (1.,1.,1.,1.))))
        if night:
            props(fog,fog_density=.0028,start_distance=18000.,fog_max_opacity=.36,
                  fog_inscattering_luminance=ue.LinearColor(.085,.092,.110,1.))
        props(settings,override_auto_exposure_min_brightness=True,auto_exposure_min_brightness=-.40 if night else -.65,
              override_auto_exposure_max_brightness=True,auto_exposure_max_brightness=3.1 if night else 2.15,
              override_indirect_lighting_intensity=True,indirect_lighting_intensity=.90 if night else 2.20,
              override_film_toe=True,film_toe=.39 if night else .24)
        props(cap,post_process_settings=settings)
        for light_component in lights:
            light_component.set_visibility(bool(night))
        season = int(rain+2*night+3*snow)
        tint = ((1.12,1.18,.68,1.),(.84,1.02,.72,1.),(1.3,.64,.24,1.),(.78,.76,.66,1.))[season]
        graph._set_mpc_state(world,mpc,dict(TimeOfDay01=(23 if night else 16)/24,WindTime=2.,
                             SeasonIndex=season,DeciduousBareness=snow,WarmFloraActivity=1.-snow,
                             RainIntensity=rain,Wetness=rain,PuddleFill=rain,SnowIntensity=snow,
                             SnowCover=snow,FrostLevel=snow,SpringBlossomWeight=float(season==0)),
                             {'SunDirection':(*(-sun.get_actor_forward_vector()).to_tuple(),0.),
                              'MoonDirection':(*(-moon.get_actor_forward_vector()).to_tuple(),0.),
                              'SeasonalFoliageTint':tint})
        # Not part of the legacy valley helper's scalar list.
        library = getattr(ue,'MaterialLibrary',getattr(ue,'KismetMaterialLibrary',None))
        library.set_scalar_parameter_value(world,mpc,'UrbanLightWeight',night)
        # Editor worlds have no gameplay subsystem to activate the placed fires.
        if night:
            for comp in flames:
                comp.set_variable_float('User.UrbanLightWeight',night)
                comp.set_variable_float('User.SpawnRateScale',1.)
                comp.set_variable_float('User.SimulationSpeed',1.)
                comp.activate(True)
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
            sheet = Image.new('RGB',(2560,4320))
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
